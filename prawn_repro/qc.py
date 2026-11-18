"""Quality-control figures saved per session."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import mne  # noqa: E402
import numpy as np  # noqa: E402


def plot_raw_overview(raw: mne.io.BaseRaw, events: np.ndarray, event_id: dict, out: Path) -> None:
    fig = raw.compute_psd(fmax=60, picks="eeg", verbose=False).plot(show=False)
    fig.suptitle("PSD of attended-trial raw data (250 Hz, unfiltered)")
    fig.savefig(out / "01_psd_raw.png", dpi=120); plt.close(fig)

    fig = mne.viz.plot_events(events, event_id=event_id, sfreq=raw.info["sfreq"],
                              first_samp=raw.first_samp, show=False)
    fig.savefig(out / "02_events.png", dpi=120); plt.close(fig)

    fig = raw.plot(duration=20, start=max(0, events[0, 0] / raw.info["sfreq"] - 2), n_channels=32,
                   scalings=dict(eeg=100e-6, eog=200e-6), show=False, show_scrollbars=False)
    fig.savefig(out / "03_raw_traces_20s.png", dpi=120); plt.close(fig)


def plot_ica(ica, raw_filt, scores: np.ndarray, out: Path) -> None:
    fig = ica.plot_scores(scores, title="IC correlation with EOG channels (flagged in red)", show=False)
    figs = fig if isinstance(fig, list) else [fig]
    for i, f in enumerate(figs):
        f.savefig(out / f"04_ica_eog_scores_{i}.png", dpi=120); plt.close(f)
    figs = ica.plot_components(show=False)
    figs = figs if isinstance(figs, list) else [figs]
    for i, f in enumerate(figs):
        f.savefig(out / f"05_ica_components_{i}.png", dpi=120); plt.close(f)
    if ica.exclude:
        figs = ica.plot_properties(raw_filt, picks=ica.exclude, show=False, verbose=False)
        for comp, f in zip(ica.exclude, figs):
            f.savefig(out / f"06_ica_excluded_ic{comp:02d}.png", dpi=120); plt.close(f)


def plot_autoreject(log, out: Path) -> None:
    fig = log.plot("horizontal", show=False)
    fig.suptitle("Autoreject: interpolated channel×epoch cells (no epochs dropped)")
    fig.savefig(out / "07_autoreject_log.png", dpi=120); plt.close(fig)


def plot_evokeds(epochs: mne.Epochs, out: Path) -> None:
    human = epochs["human1", "human2"].average()
    monkey = epochs["monkey1", "monkey2"].average()
    fig = mne.viz.plot_compare_evokeds({"human": human, "monkey": monkey}, picks=["O1", "O2", "Oz", "P7", "P8"],
                                       combine="mean", show=False, title="Occipito-temporal ERP, human vs monkey")
    (fig[0] if isinstance(fig, list) else fig).savefig(out / "08_erp_human_vs_monkey.png", dpi=120)
    plt.close("all")
    fig = human.plot_joint(times=[0.17, 0.29, 0.45, 0.7], title="Human faces, grand average", show=False)
    fig.savefig(out / "09_evoked_human_joint.png", dpi=120); plt.close(fig)
    fig = monkey.plot_joint(times=[0.17, 0.29, 0.45, 0.7], title="Monkey faces, grand average", show=False)
    fig.savefig(out / "10_evoked_monkey_joint.png", dpi=120); plt.close(fig)
