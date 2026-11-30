#!/usr/bin/env python
"""Time-resolved decoding for every participant with processed data (sessions merged).

Usage: python scripts/decode_all.py [--n-workers 8] [--tag ours] [--processed-root data/processed]
                                    [--classifier logreg|lda] [--cv-seeds 1 2 3 4 5]

The processed root defaults to the folder of the selected PRAWN_VARIANT (see
prawn_repro/config.py). ``--cv-seeds`` shuffles the cross-validation folds with
each seed and averages the resulting curves (the authors' folds are unshuffled).
"""
from __future__ import annotations

import argparse
import sys
import time
import traceback
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prawn_repro import config  # noqa: E402

CONTRASTS = ["inter", "intra_human", "intra_monkey"]


def _one(subject: str, dirs: list[Path], out: Path, classifier: str, cv_seeds) -> tuple[str, float, dict | str]:
    import mne
    from prawn_repro.decoding import decode_participant
    mne.set_log_level("ERROR")
    t0 = time.perf_counter()
    try:
        res = decode_participant(dirs, contrasts=CONTRASTS, n_jobs=1, classifier=classifier, cv_seeds=cv_seeds)
    except Exception:  # noqa: BLE001 - report and continue with the other participants
        return subject, time.perf_counter() - t0, traceback.format_exc().strip().splitlines()[-1]
    np.savez(out / f"{subject}.npz", **res)
    return subject, time.perf_counter() - t0, {c: int(res[f"{c}_n"]) for c in CONTRASTS}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n-workers", type=int, default=8)
    p.add_argument("--tag", default="ours")
    p.add_argument("--processed-root", type=Path, default=config.PROCESSED_DIR)
    p.add_argument("--classifier", default="logreg", choices=["logreg", "lda"])
    p.add_argument("--cv-seeds", type=int, nargs="*", default=None)
    args = p.parse_args()
    cv_seeds = tuple(args.cv_seeds) if args.cv_seeds else (None,)
    out = config.DECODING_DIR / args.tag
    out.mkdir(parents=True, exist_ok=True)
    sessions = sorted(d for d in args.processed_root.glob("sub-*_ses-*") if (d / "250Hz_chunk4-epo.fif").exists())
    by_sub: dict[str, list[Path]] = {}
    for d in sessions:
        by_sub.setdefault(d.name[:7], []).append(d)
    print(f"{len(sessions)} sessions, {len(by_sub)} participants from {args.processed_root} -> {out} "
          f"(classifier={args.classifier}, cv_seeds={cv_seeds})")
    t0 = time.perf_counter()
    results = Parallel(n_jobs=args.n_workers)(delayed(_one)(s, dirs, out, args.classifier, cv_seeds)
                                              for s, dirs in sorted(by_sub.items()))
    failed = []
    for s, dt, n in results:
        if isinstance(n, str):
            failed.append(s); print(f"  {s}: FAILED {n}")
        else:
            print(f"  {s}: {dt:5.1f} s  trials {n}")
    print(f"total {time.perf_counter() - t0:.0f} s; {len(by_sub) - len(failed)} decoded, {len(failed)} failed {failed}")


if __name__ == "__main__":
    main()
