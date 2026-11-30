"""Time-resolved decoding (human vs. monkey), per participant.

How it works, in plain terms
----------------------------
For every time point after face onset (−400 … 1000 ms, 351 samples at 250 Hz)
we ask: can a simple linear classifier tell, from the voltage pattern across
the 30 electrodes at *that instant*, whether the infant was looking at a human
or a monkey face? We train on 90% of trials and test on the held-out 10%,
rotate ten times (stratified 10-fold cross-validation), and average test
accuracy. Standardisation of each electrode is fitted inside each training fold,
so no information from test trials leaks into training. The result is one
accuracy-versus-time curve per participant; 50% is chance.

Session merging follows the authors: a participant with two sessions
contributes the balanced chunks of both, concatenated chunk-by-chunk.
"""
from __future__ import annotations

import warnings
from pathlib import Path

import mne

# Chunks are stored shuffled by design (balanced random split), so merging them
# yields non-chronological events; MNE warns about it harmlessly.
warnings.filterwarnings("ignore", message=".*not chronologically ordered.*", category=RuntimeWarning)
import numpy as np
from mne.decoding import SlidingEstimator, cross_val_multiscore
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import config

CONTRASTS = {
    "inter": ({10001: 0, 10002: 0, 10003: 1, 10004: 1}),          # human vs monkey
    "intra_human": ({10001: 0, 10002: 1}),                        # human 1 vs human 2
    "intra_monkey": ({10003: 0, 10004: 1}),                       # monkey 1 vs monkey 2
}


def _chunk_files(processed_dir: Path) -> list[Path]:
    files = sorted(processed_dir.glob("250Hz_chunk[0-9]-epo.fif"))
    if len(files) != config.N_CHUNKS:
        raise FileNotFoundError(f"expected {config.N_CHUNKS} chunk files in {processed_dir}, found {len(files)}")
    return files


def _first_n_per_condition(epochs: mne.Epochs, n: int) -> mne.Epochs:
    parts = []
    for code in np.unique(epochs.events[:, 2]):
        sub = epochs[epochs.events[:, 2] == code]
        ids = list(sub.metadata.trial_id.unique()[:n])
        parts.append(sub[f"trial_id in {ids}"])
    return mne.concatenate_epochs(parts, verbose=False)


def load_participant_epochs(session_dirs: list[Path]) -> mne.Epochs:
    """Load and merge the balanced chunks of 1 or 2 sessions.

    Mirrors ``load_and_prepare_chunks(_merge)`` with
    ``trials_per_cond_per_chunk = int(max_epochs / 5)`` where ``max_epochs`` is
    the sum over sessions of the smallest class count. For a single session with
    e.g. 51 trials per class this keeps 10 per class per chunk (50 per class).
    """
    per_session_min = []
    for d in session_dirs:
        counts = _read_counts(d)
        per_session_min.append(min(counts.values()))
    max_epochs = sum(per_session_min)
    n_per_chunk = int(max_epochs / config.N_CHUNKS)
    all_files = [_chunk_files(d) for d in session_dirs]
    merged = []
    for i in range(config.N_CHUNKS):
        chunk = mne.concatenate_epochs([mne.read_epochs(f[i], verbose=False) for f in all_files], verbose=False)
        chunk.metadata["inner_chunk_id"] = i
        merged.append(_first_n_per_condition(chunk, n_per_chunk))
    return mne.concatenate_epochs(merged, verbose=False)


def _read_counts(processed_dir: Path) -> dict:
    import json
    # ours: data/processed/<ses> -> data/interim/<ses>; same layout in the authors' repo
    interim = processed_dir.parents[1] / "interim" / processed_dir.name / "event_counts.json"
    if interim.exists():
        return json.loads(interim.read_text())
    # fall back to counting in the chunks + rest
    files = sorted(processed_dir.glob("250Hz_chunk*-epo.fif"))
    ev = np.concatenate([mne.read_epochs(f, verbose=False).events[:, 2] for f in files])
    return {str(k): int(v) for k, v in zip(*np.unique(ev, return_counts=True))}


def make_xy(epochs: mne.Epochs, contrast: str) -> tuple[np.ndarray, np.ndarray]:
    mapping = CONTRASTS[contrast]
    keep = np.isin(epochs.events[:, 2], list(mapping))
    ep = epochs[keep]
    X = ep.get_data(picks="eeg")
    y = np.array([mapping[c] for c in ep.events[:, 2]])
    return X, y


def make_classifier(name: str = "logreg"):
    """The authors' classifier (regularised logistic regression) or, for the
    robustness check, shrinkage linear discriminant analysis."""
    if name == "logreg":
        clf = LogisticRegression(solver="liblinear", class_weight="balanced")
    elif name == "lda":
        from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
        clf = LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto")
    else:
        raise ValueError(f"unknown classifier {name!r}")
    return make_pipeline(StandardScaler(), clf)


def sliding_logreg_scores(X: np.ndarray, y: np.ndarray, n_jobs: int = 1, classifier: str = "logreg",
                          cv_seed: int | None = None) -> np.ndarray:
    """Per-time-point balanced accuracy, averaged over stratified 10-fold CV.

    ``cv_seed=None`` reproduces the authors' folds (unshuffled StratifiedKFold);
    an integer shuffles trials into folds with that seed (robustness check)."""
    from sklearn.model_selection import StratifiedKFold
    clf = make_classifier(classifier)
    slider = SlidingEstimator(clf, n_jobs=n_jobs, scoring=config.SCORING, verbose=False)
    cv = config.CV_FOLDS if cv_seed is None else StratifiedKFold(config.CV_FOLDS, shuffle=True, random_state=cv_seed)
    scores = cross_val_multiscore(slider, X, y, cv=cv, n_jobs=1, verbose=False)
    return scores.mean(axis=0)


def decode_participant(session_dirs: list[Path], contrasts=("inter",), n_jobs: int = 1,
                       classifier: str = "logreg", cv_seeds: tuple[int | None, ...] = (None,)) -> dict:
    """One accuracy curve per contrast. With several ``cv_seeds`` the curves of the
    shuffled-fold runs are averaged."""
    epochs = load_participant_epochs(session_dirs)
    out = {"times": epochs.times, "n_trials": len(epochs)}
    for c in contrasts:
        X, y = make_xy(epochs, c)
        curves = [sliding_logreg_scores(X, y, n_jobs=n_jobs, classifier=classifier, cv_seed=s) for s in cv_seeds]
        out[c] = np.mean(curves, axis=0)
        out[f"{c}_n"] = len(y)
    return out
