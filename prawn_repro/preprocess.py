"""Preprocessing of one session, following Kessler & Skeide (2025).

The steps and their purpose:

1. **Attention selection** – drop stimulus markers for trials the infant did not
   look at (video ratings), so epochs only contain seen faces.
2. **Montage** – tell MNE where each electrode sits on the head (needed for
   interpolation and for the robust-reference step).
3. **Condition labels** – collapse the 8 image codes into 4 identities.
4. **Resample to 250 Hz** – the signal of interest is below 15 Hz, so 1000 Hz is
   wasteful; 250 Hz keeps everything we need and makes later steps 4x faster.
5. **Artificial EOG channels** – differences between electrodes above/below and
   left/right of the eyes amplify eye movements and cancel brain signal, giving
   a clean reference for finding eye artefacts.
6. **Band-pass 0.5–15 Hz** – removes slow drifts (sweat, electrode movement)
   and fast noise (muscle, line noise); infant ERPs live in this band.
7. **ICA eye-artefact removal** – unmix the EEG into 20 statistically
   independent components, find the ones that track the EOG channels, and
   remove them.
8. **Robust average reference (PREP)** – re-express every channel relative to
   the mean of all *good* channels, detecting and interpolating bad channels
   first so they do not pollute the average.
9. **Epoching** – cut −400 to +1000 ms around each face onset, baseline-correct
   with the 200 ms before onset, linearly detrend.
10. **Autoreject** – per-epoch, per-channel detection of residual artefacts,
    fixed by interpolation instead of dropping trials (trials are precious).
11. **Balancing and chunking** – equal numbers of trials for the four identities,
    stored in 5 balanced chunks (the authors' storage format).

Parameters are in :mod:`prawn_repro.config`; every seed matches the original.
"""
from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

import mne
import numpy as np
import pandas as pd
import pyprep
from autoreject import AutoReject
from mne.preprocessing import ICA

from . import config
from .ratings import (RATING_ANOMALIES, align_ratings_to_eeg, attended_mask, compare_with_authors_merged,
                      dice, load_rater_files)
from .raw_io import load_session


@dataclass
class SessionReport:
    session: str
    timings_s: dict = field(default_factory=dict)
    n_triggers_recorded: int = 0
    n_trials_attended: int = 0
    rater_dice: float = float("nan")
    rating_anomaly: str = ""
    authors_merged_check: dict = field(default_factory=dict)
    event_counts: dict = field(default_factory=dict)
    included: bool = False
    ica_n_eog_components: int = 0
    ica_eog_components: list = field(default_factory=list)
    prep_bad_before: dict = field(default_factory=dict)
    prep_bad_after: dict = field(default_factory=dict)
    prep_fallback_average: bool = False
    autoreject_frac_interpolated: float = float("nan")
    autoreject_n_bad_epochs: int = 0
    n_per_condition_balanced: int = 0
    chunk_sizes: list = field(default_factory=list)

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2, default=str))


class _Timer:
    def __init__(self, report: SessionReport, name: str):
        self.report, self.name = report, name

    def __enter__(self):
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.report.timings_s[self.name] = round(time.perf_counter() - self.t0, 2)


# --------------------------------------------------------------------- part I

def select_attended_trials(raw: mne.io.BaseRaw, session: str, report: SessionReport) -> pd.DataFrame:
    aligned = align_ratings_to_eeg(session)
    if len(aligned) != len(raw.annotations):
        raise RuntimeError(
            f"{session}: {len(aligned)} aligned ratings vs {len(raw.annotations)} EEG stimulus markers")
    codes_eeg = [config.MARKER_TO_CODE[d] for d in raw.annotations.description]
    if not (np.array(codes_eeg) == aligned["condition"].values).all():
        raise RuntimeError(f"{session}: condition codes disagree between ratings alignment and EEG markers")
    keep = attended_mask(aligned)
    raw.annotations.delete(np.where(~keep)[0])
    ratings, _ = load_rater_files(session)
    report.rater_dice = dice(ratings.fixation_rater_A.values, ratings.fixation_rater_B.values)
    report.rating_anomaly = RATING_ANOMALIES.get(session, "")
    report.authors_merged_check = compare_with_authors_merged(session, aligned)
    report.n_triggers_recorded = len(aligned)
    report.n_trials_attended = int(keep.sum())
    return aligned


def set_montage_and_labels(raw: mne.io.BaseRaw) -> tuple[np.ndarray, dict]:
    raw.rename_channels(config.PERIOCULAR_RENAME)
    raw.set_montage("standard_1020", match_case=True, on_missing="raise")
    desc = raw.annotations.description
    raw.annotations.description = np.array([config.MARKER_TO_CONDITION.get(d, d) for d in desc])
    raw.annotations.duration = np.full(len(raw.annotations), config.STIMULUS_DURATION_S)
    events, event_id = mne.events_from_annotations(raw, event_id=config.EVENT_ID, verbose=False)
    return events, event_id


def add_eog_channels(raw: mne.io.BaseRaw) -> mne.io.BaseRaw:
    new = raw.copy()
    for name, (c1, c2) in config.EOG_PAIRS.items():
        data = raw.get_data(picks=[c1]) - raw.get_data(picks=[c2])
        info = mne.create_info([name], raw.info["sfreq"], ch_types="eog")
        new.add_channels([mne.io.RawArray(data, info, verbose=False)], force_update_info=True)
    new.drop_channels(config.DROP_AFTER_EOG)
    return new


def run_part1(session: str, report: SessionReport, out_dir: Path) -> tuple[mne.io.BaseRaw, np.ndarray, dict]:
    with _Timer(report, "load_raw"):
        raw = load_session(session)
    with _Timer(report, "attention_selection"):
        aligned = select_attended_trials(raw, session, report)
        aligned.to_csv(out_dir / "aligned_ratings.csv", index=False)
    with _Timer(report, "montage_labels_resample"):
        events, event_id = set_montage_and_labels(raw)
        raw, events = raw.resample(config.RESAMPLE_HZ, events=events, verbose=False)
        raw = add_eog_channels(raw)
    counts = {k: int((events[:, 2] == v).sum()) for k, v in event_id.items()}
    report.event_counts = counts
    report.included = min(counts.values()) >= config.MIN_TRIALS_PER_CONDITION
    np.save(out_dir / "events.npy", events)
    (out_dir / "event_id.json").write_text(json.dumps(event_id))
    (out_dir / "event_counts.json").write_text(json.dumps(counts))
    if config.SAVE_INTERIM_RAW:
        raw.save(out_dir / "raw.fif", overwrite=True, verbose=False)
    return raw, events, event_id


# -------------------------------------------------------------------- part II

def bandpass(raw: mne.io.BaseRaw) -> mne.io.BaseRaw:
    lo, hi = config.BANDPASS_HZ
    return raw.copy().filter(l_freq=lo, h_freq=hi, method="fir", fir_design="firwin",
                             skip_by_annotation="EDGE boundary", n_jobs=config.N_JOBS, verbose=False)


def remove_eog_ica(raw: mne.io.BaseRaw, report: SessionReport) -> tuple[mne.io.BaseRaw, ICA, np.ndarray]:
    """Fit ICA on a 1 Hz high-passed copy, flag components correlated with the
    EOG channels, and remove them from ``raw`` (the 0.5–15 Hz data)."""
    filt = raw.copy().filter(l_freq=config.ICA_HIGHPASS_HZ, h_freq=None, n_jobs=config.N_JOBS, verbose=False)
    ica = ICA(n_components=config.ICA_N_COMPONENTS, max_iter="auto", method=config.ICA_METHOD,
              random_state=config.ICA_RANDOM_STATE, verbose=False)
    ica.fit(filt, verbose=False)
    indices, scores = ica.find_bads_eog(raw, verbose=False)
    ica.exclude = list(indices)
    report.ica_n_eog_components = len(indices)
    report.ica_eog_components = [int(i) for i in indices]
    cleaned = raw.copy()
    ica.apply(cleaned, verbose=False)
    return cleaned, ica, np.asarray(scores)


def robust_average_reference(raw: mne.io.BaseRaw, report: SessionReport) -> mne.io.BaseRaw:
    """PREP robust referencing (bad-channel detection with RANSAC, interpolation,
    then average reference). Falls back to RANSAC-free PREP, then to a plain
    average reference, exactly like the original code."""
    prep_params = {"ref_chs": "eeg", "reref_chs": "eeg", "line_freqs": [],
                   "max_iterations": config.PREP_MAX_ITERATIONS}
    eog = raw.copy().pick_types(eeg=False, eog=True)

    if config.REFERENCE_MODE == "average":
        # robustness variant: plain average reference, no bad-channel detection or repair
        out = raw.copy().pick_types(eeg=True).set_eeg_reference("average", projection=False, verbose=False)
        report.prep_fallback_average = True
        out.add_channels([eog], force_update_info=True)
        return out

    def _run(ransac: bool):
        prep = pyprep.PrepPipeline(raw.copy(), prep_params=prep_params, montage=raw.get_montage(),
                                   ransac=ransac, channel_wise=True, max_chunk_size=None,
                                   random_state=config.PREP_RANDOM_STATE, filter_kwargs=None,
                                   matlab_strict=False)
        prep.fit()
        return prep

    try:
        try:
            prep = _run(ransac=True)
        except OSError:
            prep = _run(ransac=False)
        out = prep.raw_eeg.copy()
        out.info["bads"] = []  # bad channels were interpolated; keep them all
        report.prep_bad_before = prep.noisy_channels_before_interpolation
        report.prep_bad_after = prep.noisy_channels_after_interpolation
    except Exception as err:  # noqa: BLE001 - mirror the authors' broad fallback
        print(f"PREP failed ({err!r}); using plain average reference")
        out = raw.copy().pick_types(eeg=True).set_eeg_reference("average", projection=False, verbose=False)
        report.prep_fallback_average = True
    out.add_channels([eog], force_update_info=True)
    return out


def make_epochs(raw: mne.io.BaseRaw, events: np.ndarray, event_id: dict) -> mne.Epochs:
    epochs = mne.Epochs(raw.copy().pick_types(eeg=True), events, event_id=event_id,
                        tmin=config.EPOCH_TMIN, tmax=config.EPOCH_TMAX, baseline=config.BASELINE,
                        detrend=1, proj=False, reject_by_annotation=False, preload=True, verbose=False)
    epochs.metadata = pd.DataFrame({"trial_id": np.arange(len(epochs))})
    return epochs


def autoreject_interpolate(epochs: mne.Epochs, report: SessionReport):
    """Autoreject configured so that no epoch is ever dropped: with
    ``consensus`` and ``n_interpolate`` both set to the channel count, every
    channel flagged bad in an epoch is interpolated."""
    n_ch = len(epochs.ch_names)
    if config.AUTOREJECT_MODE == "search":
        # robustness variant: let autoreject choose how many channels to interpolate and
        # when to reject an epoch (its usual cross-validated hyperparameter search)
        ar = AutoReject(n_interpolate=[1, 4, 8, 16], consensus=np.linspace(0, 1.0, 11),
                        random_state=config.AUTOREJECT_RANDOM_STATE, n_jobs=config.N_JOBS, verbose=False)
    else:
        ar = AutoReject(n_interpolate=[n_ch], consensus=[n_ch], random_state=config.AUTOREJECT_RANDOM_STATE,
                        n_jobs=config.N_JOBS, verbose=False)
    ar.fit(epochs)
    epochs_ar, log = ar.transform(epochs, return_log=True)
    report.autoreject_frac_interpolated = float((log.labels == 2).mean())
    report.autoreject_n_bad_epochs = int(log.bad_epochs.sum())
    return epochs_ar, log


def _split_approximate(x: int, n: int) -> list[int]:
    if x < n:
        raise ValueError("fewer trials than chunks")
    base, extra = divmod(x, n)
    sizes = [base + 1 if i >= n - extra else base for i in range(n)]
    return sorted(sizes, reverse=True)


def balance_and_chunk(epochs: mne.Epochs, report: SessionReport) -> tuple[list[mne.Epochs], mne.Epochs | None]:
    """Port of the authors' ``train_test_split_epochs_kfcv`` (same seeds, same
    order of random calls) so that the retained trials are identical."""
    counts = {k: int((epochs.events[:, 2] == v).sum()) for k, v in epochs.event_id.items()}
    n_min = min(counts.values())
    sizes = _split_approximate(n_min, config.N_CHUNKS)
    np.random.seed(config.CHUNK_PERMUTATION_SEED)
    epochs = epochs[np.random.permutation(len(epochs))]
    chosen, rest = [], []
    for cond in counts:
        random.seed(config.CHUNK_SAMPLE_SEED)
        idx = random.sample(range(counts[cond]), n_min)
        chosen.append(idx)
        rest.append([i for i in range(counts[cond]) if i not in idx])
    chunks = []
    for s, size in enumerate(sizes):
        start = sum(sizes[:s])
        parts = [epochs[cond][chosen[c][start:start + size]] for c, cond in enumerate(counts)]
        chunks.append(mne.concatenate_epochs(parts, verbose=False))
    rest_parts = [epochs[cond][r] for cond, r in zip(counts, rest) if len(r)]
    rest_chunk = mne.concatenate_epochs(rest_parts, verbose=False) if rest_parts else None
    report.n_per_condition_balanced = n_min
    report.chunk_sizes = sizes
    return chunks, rest_chunk


def run_part2(raw: mne.io.BaseRaw, events: np.ndarray, event_id: dict, report: SessionReport,
              out_dir: Path, qc_dir: Path | None = None):
    from . import qc  # local import keeps matplotlib optional for part 1

    with _Timer(report, "bandpass"):
        raw_f = bandpass(raw)
    with _Timer(report, "ica"):
        raw_ica, ica, scores = remove_eog_ica(raw_f, report)
    if qc_dir:
        qc.plot_ica(ica, raw_f, scores, qc_dir)
    with _Timer(report, "prep_reference"):
        raw_ref = robust_average_reference(raw_ica, report)
    with _Timer(report, "epoching"):
        epochs = make_epochs(raw_ref, events, event_id)
    with _Timer(report, "autoreject"):
        epochs_ar, log = autoreject_interpolate(epochs, report)
    if qc_dir:
        qc.plot_autoreject(log, qc_dir)
        qc.plot_evokeds(epochs_ar, qc_dir)
    with _Timer(report, "balance_chunk"):
        chunks, rest = balance_and_chunk(epochs_ar, report)
    for i, ch in enumerate(chunks):
        ch.save(out_dir / f"250Hz_chunk{i}-epo.fif", overwrite=True, verbose=False)
    if rest is not None:
        rest.save(out_dir / "250Hz_chunkrest-epo.fif", overwrite=True, verbose=False)
    epochs_ar.save(out_dir / "all_trials-epo.fif", overwrite=True, verbose=False)
    return epochs_ar


def preprocess_session(session: str, make_qc: bool = True) -> SessionReport:
    interim = config.INTERIM_DIR / session
    processed = config.PROCESSED_DIR / session
    qc_dir = config.QC_DIR / session if make_qc else None
    for d in (interim, processed, qc_dir):
        if d:
            d.mkdir(parents=True, exist_ok=True)
    report = SessionReport(session=session)
    t0 = time.perf_counter()
    raw, events, event_id = run_part1(session, report, interim)
    if qc_dir:
        from . import qc
        qc.plot_raw_overview(raw, events, event_id, qc_dir)
    if not report.included:
        print(f"{session}: EXCLUDED, fewer than {config.MIN_TRIALS_PER_CONDITION} trials in a condition: {report.event_counts}")
        (interim / "EXCLUDE").touch()
        report.save(interim / "report.json")
        return report
    (interim / "INCLUDE").touch()
    run_part2(raw, events, event_id, report, processed, qc_dir)
    report.timings_s["total"] = round(time.perf_counter() - t0, 2)
    report.save(interim / "report.json")
    return report
