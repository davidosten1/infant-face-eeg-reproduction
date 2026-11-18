#!/usr/bin/env python
"""Time-resolved decoding for one participant (all available sessions merged).

Usage:
    python scripts/decode_participant.py sub-005 [--contrasts inter intra_human intra_monkey]
                                                 [--processed-root data/processed] [--tag ours]

``--processed-root`` can point at the authors' released epochs
(external/PRAWN/data/processed) to run our decoder on their preprocessing.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mne  # noqa: E402

from prawn_repro import config  # noqa: E402
from prawn_repro.decoding import decode_participant  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("subject")
    p.add_argument("--contrasts", nargs="+", default=["inter"])
    p.add_argument("--processed-root", type=Path, default=config.PROCESSED_DIR)
    p.add_argument("--tag", default="ours")
    p.add_argument("--n-jobs", type=int, default=1)
    args = p.parse_args()
    mne.set_log_level("ERROR")

    dirs = sorted(d for d in args.processed_root.glob(f"{args.subject}_ses-*") if any(d.glob("250Hz_chunk0-epo.fif")))
    if not dirs:
        sys.exit(f"no processed sessions for {args.subject} under {args.processed_root}")
    print(f"{args.subject}: sessions {[d.name for d in dirs]}")
    t0 = time.perf_counter()
    res = decode_participant(dirs, contrasts=args.contrasts, n_jobs=args.n_jobs)
    dt = time.perf_counter() - t0
    out = config.DECODING_DIR / args.tag
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / f"{args.subject}.npz", **res)
    for c in args.contrasts:
        s = res[c]
        t = res["times"]
        print(f"  {c}: n={res[f'{c}_n']}  mean acc 0-1 s = {s[t >= 0].mean():.3f}, "
              f"peak {s.max():.3f} at {t[s.argmax()] * 1000:.0f} ms")
    print(f"  decoding time: {dt:.1f} s -> saved {out / (args.subject + '.npz')}")


if __name__ == "__main__":
    main()
