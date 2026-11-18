#!/usr/bin/env python
"""Session-wide comparison of our preprocessing with the authors' released files.

For every session with a report.json: events (sample + code), class counts, ICA
component count, PREP bad channels, and (if the authors' processed epochs are
available) the trial sets of the five balanced chunks and the per-trial signal
correlation. Writes results/stats/session_comparison.csv.

Usage: python scripts/compare_all_sessions.py [--authors-processed <dir>]
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import mne
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prawn_repro import config  # noqa: E402

warnings.filterwarnings("ignore", category=RuntimeWarning)
mne.set_log_level("ERROR")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--authors-processed", type=Path, default=config.PRAWN_DIR / "data" / "processed")
    args = p.parse_args()
    rows = []
    for rep_file in sorted(config.INTERIM_DIR.glob("sub-*/report.json")):
        s = rep_file.parent.name
        rep = json.loads(rep_file.read_text())
        theirs = config.PRAWN_DIR / "data" / "interim" / s
        row = {"session": s, "included": rep["included"], "n_attended": rep["n_trials_attended"],
               "rating_anomaly": rep.get("rating_anomaly", ""), "total_s": rep["timings_s"].get("total")}
        if not theirs.exists():
            row["authors_interim"] = False
            rows.append(row); continue
        row["authors_interim"] = True
        ev_o, ev_t = np.load(rep_file.parent / "events.npy"), np.load(theirs / "events.npy")
        row["events_identical"] = bool(ev_o.shape == ev_t.shape and (ev_o == ev_t).all())
        row["n_events_ours"], row["n_events_theirs"] = len(ev_o), len(ev_t)
        chars = json.loads((theirs / "characteristics.json").read_text())
        row["counts_identical"] = rep["event_counts"] == chars.get("event_counts")
        row["ica_ours"], row["ica_theirs"] = rep["ica_n_eog_components"], chars.get("ICA EOG n components")
        ra = chars.get("robust average")
        theirs_bad = sorted(ra["noisy_channels_before_interpolation"]["bad_all"]) if isinstance(ra, dict) else None
        ours_bad = sorted(rep["prep_bad_before"].get("bad_all", [])) if not rep["prep_fallback_average"] else None
        row["prep_bad_identical"] = (ours_bad == theirs_bad) if (ours_bad is not None and theirs_bad is not None) else None
        row["prep_fallback_ours"] = rep["prep_fallback_average"]
        row["prep_fallback_theirs"] = not isinstance(ra, dict)
        ap = args.authors_processed / s
        if rep["included"] and ap.exists() and (ap / "250Hz_chunk4-epo.fif").exists():
            same_sets, corrs = [], []
            for i in range(config.N_CHUNKS):
                a = mne.read_epochs(config.PROCESSED_DIR / s / f"250Hz_chunk{i}-epo.fif")
                b = mne.read_epochs(ap / f"250Hz_chunk{i}-epo.fif")
                same_sets.append(set(a.events[:, 0]) == set(b.events[:, 0]))
                if same_sets[-1]:
                    ia = np.argsort(a.events[:, 0]); ib = np.argsort(b.events[:, 0])
                    xa, xb = a.get_data()[ia], b.get_data()[ib]
                    corrs += [np.corrcoef(u.ravel(), v.ravel())[0, 1] for u, v in zip(xa, xb)]
            row["chunks_same_trials"] = all(same_sets)
            corrs = np.array(corrs)
            row["n_trials_compared"] = int(len(corrs))
            # NaN correlation = zero-variance epoch in both (identical all-zero data); count as identical
            row["n_trials_differing"] = int((~(np.nan_to_num(corrs, nan=1.0) > 0.999)).sum())
            row["min_trial_corr"] = float(np.nanmin(corrs)) if len(corrs) else np.nan
            row["median_trial_corr"] = float(np.nanmedian(corrs)) if len(corrs) else np.nan
        rows.append(row)
    df = pd.DataFrame(rows)
    out = config.RESULTS_DIR / "stats" / "session_comparison.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(df.drop(columns=["rating_anomaly"]).to_string(index=False))
    print(f"\n{len(df)} sessions; events identical: {df.events_identical.sum()}; counts identical: {df.counts_identical.sum()}; "
          f"PREP bads identical: {df.prep_bad_identical.sum()} (None={df.prep_bad_identical.isna().sum()}); "
          f"chunks same trials: {df.get('chunks_same_trials', pd.Series(dtype=bool)).sum()}")
    if "n_trials_differing" in df:
        nd, nt = int(df.n_trials_differing.sum()), int(df.n_trials_compared.sum())
        print(f"trials with non-identical signal: {nd} of {nt} ({100 * nd / nt:.2f} %) in "
              f"{int((df.n_trials_differing > 0).sum())} sessions; sessions fully identical: {int((df.n_trials_differing == 0).sum())}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
