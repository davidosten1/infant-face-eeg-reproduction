#!/usr/bin/env python
"""Compare our outputs for one session/participant with the authors' released files.

Three checkpoints:
  1. interim  – events (sample, code) and channel set after attention selection + resampling
  2. processed – balanced epochs: trial identity, and signal similarity per trial
  3. decoding – our curve (our preprocessing) vs our curve on their epochs vs published

Usage: python scripts/compare_with_authors.py sub-005_ses-001
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import mne  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prawn_repro import config  # noqa: E402

warnings.filterwarnings("ignore", category=RuntimeWarning)
mne.set_log_level("ERROR")


def compare_interim(session: str) -> None:
    print("\n--- checkpoint 1: interim (after attention selection, resampling) ---")
    ours = config.INTERIM_DIR / session
    theirs = config.PRAWN_DIR / "data" / "interim" / session
    ev_o, ev_t = np.load(ours / "events.npy"), np.load(theirs / "events.npy")
    print(f"n events: ours {len(ev_o)}, theirs {len(ev_t)}")
    if ev_o.shape == ev_t.shape:
        print(f"identical event samples: {(ev_o[:, 0] == ev_t[:, 0]).all()}, identical codes: {(ev_o[:, 2] == ev_t[:, 2]).all()}")
        d = ev_o[:, 0] - ev_t[:, 0]
        print(f"sample offset ours-theirs: min {d.min()} max {d.max()}")
    co, ct = json.loads((ours / "event_counts.json").read_text()), json.loads((theirs / "event_counts.json").read_text())
    print(f"event counts ours {co}\n             theirs {ct}")
    ro = mne.io.read_raw_fif(ours / "raw.fif", preload=False)
    rt = mne.io.read_raw_fif(theirs / "raw.fif", preload=False)
    print(f"channels ours ({len(ro.ch_names)}): {ro.ch_names}")
    print(f"channels theirs ({len(rt.ch_names)}): {rt.ch_names}")
    print(f"sfreq ours {ro.info['sfreq']} theirs {rt.info['sfreq']}; n_times ours {ro.n_times} theirs {rt.n_times}")
    print(f"types ours {dict(zip(*np.unique(ro.get_channel_types(), return_counts=True)))} "
          f"theirs {dict(zip(*np.unique(rt.get_channel_types(), return_counts=True)))}")
    if ro.ch_names == rt.ch_names and ro.n_times == rt.n_times:
        xo = ro.get_data(picks="eeg", start=0, stop=int(60 * ro.info["sfreq"]))
        xt = rt.get_data(picks="eeg", start=0, stop=int(60 * rt.info["sfreq"]))
        r = [np.corrcoef(a, b)[0, 1] for a, b in zip(xo, xt)]
        print(f"per-channel correlation over first 60 s: min {min(r):.4f} median {np.median(r):.4f}")
    chars = json.loads((theirs / "characteristics.json").read_text())
    rep = json.loads((ours / "report.json").read_text())
    print(f"rater Dice ours {rep['rater_dice']:.4f} theirs {chars['ratings']['soerensen_dice']:.4f}")
    print(f"trials before/after video coding theirs {chars['n_trials']}; ours {rep['n_triggers_recorded']}/{rep['n_trials_attended']}")
    print(f"ICA EOG components: ours {rep['ica_n_eog_components']} theirs {chars['ICA EOG n components']}")
    print(f"PREP bad_all before: ours {sorted(rep['prep_bad_before'].get('bad_all', []))}\n"
          f"                     theirs {sorted(chars['robust average']['noisy_channels_before_interpolation']['bad_all'])}")


def _load_all(processed: Path) -> mne.Epochs:
    files = sorted(processed.glob("250Hz_chunk*-epo.fif"))
    return mne.concatenate_epochs([mne.read_epochs(f) for f in files])


def compare_processed(session: str) -> None:
    print("\n--- checkpoint 2: processed epochs ---")
    eo = _load_all(config.PROCESSED_DIR / session)
    et = _load_all(config.PRAWN_DIR / "data" / "processed" / session)
    print(f"n epochs (all chunks incl. rest): ours {len(eo)}, theirs {len(et)}; "
          f"shape ours {eo.get_data().shape} theirs {et.get_data().shape}")
    print(f"times identical: {np.allclose(eo.times, et.times)}; channels identical: {eo.ch_names == et.ch_names}")
    so, st = set(eo.events[:, 0]), set(et.events[:, 0])
    print(f"trial onsets in common: {len(so & st)} of ours {len(so)} / theirs {len(st)}")
    # per-chunk composition
    for i in range(config.N_CHUNKS):
        a = mne.read_epochs(config.PROCESSED_DIR / session / f"250Hz_chunk{i}-epo.fif")
        b = mne.read_epochs(config.PRAWN_DIR / "data" / "processed" / session / f"250Hz_chunk{i}-epo.fif")
        same = set(a.events[:, 0]) == set(b.events[:, 0])
        print(f"  chunk{i}: ours {len(a)} theirs {len(b)} same trial set: {same}")
    # signal similarity for shared trials
    common = sorted(so & st)
    if common and eo.ch_names == et.ch_names:
        io = {s: k for k, s in enumerate(eo.events[:, 0])}
        it = {s: k for k, s in enumerate(et.events[:, 0])}
        xo, xt = eo.get_data(), et.get_data()
        rs = [np.corrcoef(xo[io[s]].ravel(), xt[it[s]].ravel())[0, 1] for s in common]
        rms_o = np.sqrt((xo ** 2).mean()); rms_t = np.sqrt((xt ** 2).mean())
        print(f"per-trial correlation (ours vs theirs, all channels×times): median {np.median(rs):.3f}, "
              f"5th pct {np.percentile(rs, 5):.3f}, min {min(rs):.3f}")
        print(f"RMS amplitude ours {rms_o * 1e6:.2f} µV, theirs {rms_t * 1e6:.2f} µV")
        # the authors' epochs carry numeric event names ("10001"), ours carry labels
        for c, code in config.EVENT_ID.items():
            a = xo[eo.events[:, 2] == code].mean(0)
            b = xt[et.events[:, 2] == code].mean(0)
            print(f"  evoked {c}: corr {np.corrcoef(a.ravel(), b.ravel())[0, 1]:.4f}, max abs diff {np.abs(a - b).max() * 1e6:.3g} µV")


def compare_decoding(subject: str, session: str) -> None:
    print("\n--- checkpoint 3: decoding curves ---")
    times = np.linspace(config.EPOCH_TMIN, config.EPOCH_TMAX, 351)
    pub = pd.read_csv(config.PUBLISHED_CURVES)
    pub = pub[pub.species == "inter"][subject].values
    curves = {"published (authors)": pub}
    for tag, label in [("authors_epochs", "our decoder on authors' epochs"), ("ours", "our full pipeline")]:
        f = config.DECODING_DIR / tag / f"{subject}.npz"
        if f.exists():
            curves[label] = np.load(f)["inter"]
    for k, v in curves.items():
        print(f"{k:34s} mean 0-1 s {v[times >= 0].mean():.3f}  peak {v.max():.3f} @ {times[v.argmax()] * 1000:.0f} ms"
              f"  corr with published {np.corrcoef(v, pub)[0, 1]:.3f}")
    fig, ax = plt.subplots(figsize=(9, 4))
    for k, v in curves.items():
        ax.plot(times * 1000, v, label=k, lw=1.2 if "published" not in k else 2.2, alpha=0.9)
    ax.axhline(0.5, ls="--", c="k", lw=0.8); ax.axvline(0, ls="--", c="k", lw=0.8)
    ax.set(xlabel="time (ms)", ylabel="balanced accuracy", title=f"{subject}: human vs monkey, time-resolved decoding")
    ax.legend(); fig.tight_layout()
    out = config.DECODING_DIR / f"{subject}_pilot_comparison.png"
    fig.savefig(out, dpi=130); plt.close(fig)
    print(f"figure: {out}")


if __name__ == "__main__":
    session = sys.argv[1] if len(sys.argv) > 1 else "sub-005_ses-001"
    subject = session[:7]
    compare_interim(session)
    compare_processed(session)
    compare_decoding(subject, session)
