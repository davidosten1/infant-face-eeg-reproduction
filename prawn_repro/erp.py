"""Conventional ERP comparison of human versus monkey faces.

Why do this as well as decoding?
--------------------------------
Decoding asks "is there *any* pattern that separates the two conditions?".
An event-related potential (ERP) analysis asks the classic, more specific
question: at the electrodes and latencies where infant face-sensitive
components are known to occur, is the average voltage different for human
and monkey faces? Averaging many trials cancels activity unrelated to the
stimulus and leaves the stimulus-locked response.

Components tested (a priori windows and sites from the infant face-ERP
literature, e.g. de Haan, Pascalis & Johnson 2002; Halit, de Haan & Johnson 2003):

- **N290** – negative deflection over occipito-temporal sites around 290 ms,
  the infant precursor of the adult N170 face component. Window 250–350 ms.
- **P400** – positive deflection at the same sites, window 350–550 ms.
- **Nc** – fronto-central negativity linked to attention, window 400–800 ms.

Data: the preprocessed epochs (−400 … 1000 ms, 0.5–15 Hz, robust average
reference, autoreject-interpolated), all attended trials of all sessions of a
participant, with human and monkey trial counts equalised per participant.
"""
from __future__ import annotations

import warnings
from pathlib import Path

import mne
import numpy as np
import pandas as pd
from scipy import stats

from . import config

warnings.filterwarnings("ignore", message=".*not chronologically ordered.*", category=RuntimeWarning)

ROIS = {
    "occipito-temporal": ["P7", "P8", "O1", "O2"],
    "fronto-central": ["Fz", "F3", "F4", "FC3", "FC4", "C3", "C4"],
}
COMPONENTS = {
    # name: (roi, tmin_s, tmax_s, expected polarity)
    "N290": ("occipito-temporal", 0.250, 0.350, "negative"),
    "P400": ("occipito-temporal", 0.350, 0.550, "positive"),
    "Nc": ("fronto-central", 0.400, 0.800, "negative"),
}
HUMAN, MONKEY = ["human1", "human2"], ["monkey1", "monkey2"]


def participant_sessions(processed_root: Path = config.PROCESSED_DIR) -> dict[str, list[Path]]:
    out: dict[str, list[Path]] = {}
    for f in sorted(processed_root.glob("sub-*_ses-*/all_trials-epo.fif")):
        out.setdefault(f.parent.name[:7], []).append(f)
    return out


def participant_evokeds(files: list[Path], seed: int = 0) -> tuple[mne.Evoked, mne.Evoked, dict]:
    """Human and monkey ERPs for one participant (sessions pooled, counts equalised)."""
    mne.set_log_level("ERROR")
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    epochs = mne.concatenate_epochs([mne.read_epochs(f, verbose=False) for f in files], verbose=False)
    n_before = {"human": len(epochs[HUMAN]), "monkey": len(epochs[MONKEY])}
    # equalize_event_counts drops trials from the larger class so that the two
    # ERPs have the same signal-to-noise ratio (it keeps the temporally
    # best-matched trials; deterministic)
    epochs.equalize_event_counts([HUMAN, MONKEY], method="mintime")
    human, monkey = epochs[HUMAN].average(), epochs[MONKEY].average()
    info = {"n_trials_before": n_before, "n_trials_per_condition": int(human.nave), "n_sessions": len(files)}
    return human, monkey, info


def roi_timecourse(evoked: mne.Evoked, roi: str) -> np.ndarray:
    return evoked.copy().pick(ROIS[roi]).data.mean(axis=0)


def mean_amplitude(evoked: mne.Evoked, roi: str, tmin: float, tmax: float) -> float:
    tc = roi_timecourse(evoked, roi)
    m = (evoked.times >= tmin) & (evoked.times <= tmax)
    return float(tc[m].mean())


def peak_latency(evoked: mne.Evoked, roi: str, tmin: float, tmax: float, polarity: str) -> float:
    tc = roi_timecourse(evoked, roi)
    m = (evoked.times >= tmin) & (evoked.times <= tmax)
    idx = np.flatnonzero(m)
    k = idx[np.argmin(tc[m])] if polarity == "negative" else idx[np.argmax(tc[m])]
    return float(evoked.times[k])


def component_table(humans: list[mne.Evoked], monkeys: list[mne.Evoked], subjects: list[str]) -> pd.DataFrame:
    rows = []
    for s, h, mk in zip(subjects, humans, monkeys):
        for name, (roi, t0, t1, pol) in COMPONENTS.items():
            rows.append({"subject": s, "component": name,
                         "human_uV": mean_amplitude(h, roi, t0, t1) * 1e6,
                         "monkey_uV": mean_amplitude(mk, roi, t0, t1) * 1e6,
                         "human_peak_ms": peak_latency(h, roi, t0, t1, pol) * 1000,
                         "monkey_peak_ms": peak_latency(mk, roi, t0, t1, pol) * 1000})
    return pd.DataFrame(rows)


def paired_tests(table: pd.DataFrame) -> pd.DataFrame:
    """Paired t-tests human vs monkey per component, with Cohen's dz and Holm correction."""
    out = []
    for name in COMPONENTS:
        d = table[table.component == name]
        diff = d.human_uV.values - d.monkey_uV.values
        t, p = stats.ttest_rel(d.human_uV, d.monkey_uV)
        ci = stats.t.interval(0.95, len(diff) - 1, loc=diff.mean(), scale=stats.sem(diff))
        lat_t, lat_p = stats.ttest_rel(d.human_peak_ms, d.monkey_peak_ms)
        out.append({"component": name, "n": len(diff),
                    "human_uV": d.human_uV.mean(), "monkey_uV": d.monkey_uV.mean(),
                    "diff_uV": diff.mean(), "ci95_low": ci[0], "ci95_high": ci[1],
                    "t": t, "p": p, "dz": diff.mean() / diff.std(ddof=1),
                    "human_peak_ms": d.human_peak_ms.mean(), "monkey_peak_ms": d.monkey_peak_ms.mean(),
                    "latency_t": lat_t, "latency_p": lat_p})
    df = pd.DataFrame(out)
    # Holm step-down over the three amplitude tests
    order = np.argsort(df.p.values)
    holm = np.empty(len(df))
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, df.p.values[i] * (len(df) - rank))
        holm[i] = min(running, 1.0)
    df["p_holm"] = holm
    return df


def roi_cluster_test(humans, monkeys, roi: str, tmin: float = 0.0, n_perm: int = 10_000, seed: int = 1) -> dict:
    """Cluster-based permutation test (two-sided) of the human − monkey difference
    time course at one ROI, across participants (MNE's one-sample cluster test
    on paired differences; cluster-forming threshold t at p = .05)."""
    times = humans[0].times
    m = times >= tmin
    X = np.array([roi_timecourse(h, roi) - roi_timecourse(k, roi) for h, k in zip(humans, monkeys)])[:, m] * 1e6
    thr = stats.t.ppf(1 - 0.025, len(X) - 1)
    t_obs, clusters, p_vals, _ = mne.stats.permutation_cluster_1samp_test(
        X, threshold=thr, n_permutations=n_perm, tail=0, seed=seed, out_type="mask", verbose=False)
    masks = []
    for c in clusters:  # MNE may return a boolean mask or a tuple holding a slice
        mask = np.zeros(X.shape[1], bool)
        mask[c] = True
        masks.append(mask)
    sig = [(float(times[m][c][0]), float(times[m][c][-1]), float(p), float(X[:, c].mean()))
           for c, p in zip(masks, p_vals) if p < 0.05]
    return {"times": times[m], "t_obs": t_obs, "diff_mean": X.mean(0), "diff_sem": X.std(0, ddof=1) / np.sqrt(len(X)),
            "clusters": [(c, float(p)) for c, p in zip(masks, p_vals)], "significant": sig}


def spatiotemporal_cluster_test(humans, monkeys, tmin: float = 0.0, n_perm: int = 5_000, seed: int = 1) -> dict:
    """Exploratory: cluster test over all channels × time (0–1000 ms)."""
    info = humans[0].info
    adjacency, ch_names = mne.channels.find_ch_adjacency(info, ch_type="eeg")
    times = humans[0].times
    m = times >= tmin
    X = np.array([(h.data - k.data)[:, m].T for h, k in zip(humans, monkeys)]) * 1e6  # n_sub × times × chans
    thr = stats.t.ppf(1 - 0.025, len(X) - 1)
    t_obs, clusters, p_vals, _ = mne.stats.spatio_temporal_cluster_1samp_test(
        X, threshold=thr, n_permutations=n_perm, tail=0, adjacency=adjacency, seed=seed, out_type="mask",
        n_jobs=-1, verbose=False)
    sig = []
    for c, p in zip(clusters, p_vals):
        if p < 0.05:
            t_idx, ch_idx = np.nonzero(c)
            sig.append({"p": float(p), "tmin_ms": float(times[m][t_idx.min()] * 1000),
                        "tmax_ms": float(times[m][t_idx.max()] * 1000),
                        "channels": sorted({ch_names[i] for i in ch_idx}),
                        "mean_diff_uV": float(X[:, c].mean())})
    return {"times": times[m], "ch_names": ch_names, "t_obs": t_obs, "significant": sig, "n_clusters": len(clusters)}
