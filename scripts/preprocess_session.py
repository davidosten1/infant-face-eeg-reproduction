#!/usr/bin/env python
"""Preprocess one or more sessions.

Usage:
    python scripts/preprocess_session.py sub-005_ses-001 [sub-006_ses-001 ...] [--no-qc]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mne  # noqa: E402

from prawn_repro.preprocess import preprocess_session  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sessions", nargs="+")
    p.add_argument("--no-qc", action="store_true", help="skip QC figures")
    args = p.parse_args()
    mne.set_log_level("ERROR")
    for s in args.sessions:
        rep = preprocess_session(s, make_qc=not args.no_qc)
        print(f"\n=== {s} ===")
        print(f"recorded triggers {rep.n_triggers_recorded}, attended {rep.n_trials_attended}, "
              f"rater Dice {rep.rater_dice:.3f}")
        print(f"event counts {rep.event_counts}  included={rep.included}")
        if rep.included:
            print(f"ICA EOG components removed: {rep.ica_n_eog_components} {rep.ica_eog_components}")
            print(f"PREP bad before: {rep.prep_bad_before.get('bad_all')}  after: {rep.prep_bad_after.get('bad_all')}"
                  f"  fallback={rep.prep_fallback_average}")
            print(f"autoreject: {rep.autoreject_frac_interpolated:.3%} cells interpolated, "
                  f"{rep.autoreject_n_bad_epochs} epochs flagged")
            print(f"balanced to {rep.n_per_condition_balanced}/condition, chunk sizes {rep.chunk_sizes}")
        print("timings (s):", rep.timings_s)


if __name__ == "__main__":
    main()
