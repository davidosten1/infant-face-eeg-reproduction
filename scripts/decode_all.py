#!/usr/bin/env python
"""Time-resolved decoding for every participant with processed data (sessions merged).

Usage: python scripts/decode_all.py [--n-workers 8] [--tag ours] [--processed-root data/processed]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prawn_repro import config  # noqa: E402

CONTRASTS = ["inter", "intra_human", "intra_monkey"]


def _one(subject: str, dirs: list[Path], out: Path) -> tuple[str, float, dict]:
    import mne
    from prawn_repro.decoding import decode_participant
    mne.set_log_level("ERROR")
    t0 = time.perf_counter()
    res = decode_participant(dirs, contrasts=CONTRASTS, n_jobs=1)
    np.savez(out / f"{subject}.npz", **res)
    return subject, time.perf_counter() - t0, {c: int(res[f"{c}_n"]) for c in CONTRASTS}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n-workers", type=int, default=8)
    p.add_argument("--tag", default="ours")
    p.add_argument("--processed-root", type=Path, default=config.PROCESSED_DIR)
    args = p.parse_args()
    out = config.DECODING_DIR / args.tag
    out.mkdir(parents=True, exist_ok=True)
    sessions = sorted(d for d in args.processed_root.glob("sub-*_ses-*") if (d / "250Hz_chunk4-epo.fif").exists())
    by_sub: dict[str, list[Path]] = {}
    for d in sessions:
        by_sub.setdefault(d.name[:7], []).append(d)
    print(f"{len(sessions)} sessions, {len(by_sub)} participants -> {out}")
    t0 = time.perf_counter()
    results = Parallel(n_jobs=args.n_workers)(delayed(_one)(s, dirs, out) for s, dirs in sorted(by_sub.items()))
    for s, dt, n in results:
        print(f"  {s}: {dt:5.1f} s  trials {n}")
    print(f"total {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    main()
