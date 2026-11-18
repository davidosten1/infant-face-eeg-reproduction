"""Attention ratings: merge two raters and align them with the EEG triggers.

What this step does, in plain terms
-----------------------------------
Infants do not always look at the screen. Two research assistants watched the
session video and, for every stimulus presentation ("trial"), wrote down 1 if
the infant's gaze was on the screen and 0 otherwise. Trials rated 0 are not
usable, because the brain response to a face the infant never saw is just
noise. The original paper keeps a trial if at least one rater marked it as
attended ("liberal" rule).

The video coders numbered trials from the *first stimulus the experiment
program showed*. The EEG recorder may have started a little later or been
restarted, so the EEG trigger sequence can be a sub-sequence of the full
experiment. The experiment program also saved the planned stimulus sequence
(``info_conditions.txt``). We therefore slide the recorded trigger sequence
along the planned sequence until it matches, which tells us which video-coded
trial each EEG trigger corresponds to.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .raw_io import stimulus_code_sequence

# session -> description of any irregularity met while reading the rating files
RATING_ANOMALIES: dict[str, str] = {}


def load_rater_files(session: str) -> tuple[pd.DataFrame, list[int]]:
    files = sorted((config.RATINGS_DIR / session).glob("*_coded_*.xlsx"))
    if len(files) != 2:
        raise RuntimeError(f"{session}: expected exactly 2 rater files, found {len(files)}: {files}")
    rater_ids = [int(re.findall(r"coded_(\d+)\.", f.name)[0]) for f in files]
    a = pd.read_excel(files[0], usecols=[0, 1]); a.columns = ["trial", "A"]
    b = pd.read_excel(files[1], usecols=[0, 1]); b.columns = ["trial", "B"]
    # some sheets carry blank trailing rows (e.g. sub-044_ses-001); older pandas trimmed them
    a = a.dropna(subset=["trial"]).reset_index(drop=True)
    b = b.dropna(subset=["trial"]).reset_index(drop=True)
    if not (np.diff(a.trial.values) == 1).all():
        raise RuntimeError(f"{session}: trial numbers in rating file are not consecutive")
    # The authors combine the two raters *by row position* (``dfr['B'] = dfr2['fixation']``),
    # which silently truncates a longer second file. One session (sub-004_ses-001) has a
    # duplicated trial row in the second rater's file; we keep the authors' behaviour so
    # the trial selection is identical, but record the anomaly.
    n = len(a)
    if len(b) != n or not (a.trial.values == b.trial.values[:n]).all():
        RATING_ANOMALIES[session] = (f"rater files differ: {len(a)} vs {len(b)} rows; "
                                     f"second rater aligned by row position (authors' behaviour)")
        print(f"WARNING {session}: {RATING_ANOMALIES[session]}")
    rater_b = np.full(n, np.nan)
    rater_b[:min(n, len(b))] = pd.to_numeric(b.B.values[:n], errors="coerce")
    df = pd.DataFrame({
        "trial": a.trial.astype(int),
        "fixation_rater_A": a.A.astype(int),
        "fixation_rater_B": rater_b,  # NaN where the second rater coded fewer trials
    })
    # pandas max/min skip NaN, so a trial coded by one rater only follows that rater
    df["fixation_liberal"] = df[["fixation_rater_A", "fixation_rater_B"]].max(axis=1).astype(int)
    df["fixation_conservative"] = df[["fixation_rater_A", "fixation_rater_B"]].min(axis=1).astype(int)
    return df, rater_ids


def dice(a: np.ndarray, b: np.ndarray) -> float:
    """Sørensen–Dice agreement between two binary rating vectors (trials rated by both)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = ~np.isnan(a) & ~np.isnan(b)
    a, b = a[ok], b[ok]
    return float(2 * np.sum(a * b) / (np.sum(a) + np.sum(b)))


def compare_with_authors_merged(session: str, aligned: pd.DataFrame) -> dict:
    """Check our aligned attention decisions against the authors' released
    ``*_analyzed_merged.xlsx`` for the same session (if present)."""
    path = config.RATINGS_DIR / session / f"{session}_analyzed_merged.xlsx"
    if not path.exists():
        return {"available": False}
    theirs = pd.read_excel(path)
    out = {"available": True, "n_ours": int(len(aligned)), "n_theirs": int(len(theirs))}
    if len(theirs) == len(aligned):
        out["n_mismatch_liberal"] = int((theirs["fixation_liberal"].values != aligned["fixation_liberal"].values).sum())
        out["n_mismatch_condition"] = int((theirs["condition"].values != aligned["condition"].values).sum())
    return out


def load_planned_conditions(session: str) -> list[int]:
    path = config.CONDITIONS_DIR / session / "info_conditions.txt"
    line = Path(path).read_text().splitlines()[0]
    return [int(x) for x in line.split(",") if x.strip()]


def align_ratings_to_eeg(session: str) -> pd.DataFrame:
    """Return one row per *recorded* EEG stimulus trigger with its attention rating.

    Follows the authors' ``load_raw_trigger_rating_matching``: extend the rated
    trial list with a buffer of unrated trials (the EEG may have run longer than
    the video coding), attach the planned condition codes, then find where each
    recording's trigger sequence matches. Trials recorded but never rated are
    treated as not attended (0). Up to 5 trailing triggers may be dropped when an
    exact match fails, as in the original code.
    """
    ratings, _ = load_rater_files(session)
    planned = load_planned_conditions(session)

    max_conditions = 640 if session == "sub-001_ses-001" else 480
    n_buffer = 20 if len(ratings) < max_conditions - 20 else max_conditions - len(planned)
    n_ext = len(ratings) + n_buffer
    ext = pd.concat([ratings, pd.DataFrame(np.nan, index=range(len(ratings), n_ext), columns=ratings.columns)],
                    ignore_index=True)
    ext["trial"] = np.arange(1, n_ext + 1)
    planned = planned[:n_ext]
    if len(planned) != n_ext:
        raise RuntimeError(f"{session}: planned condition list ({len(planned)}) shorter than needed ({n_ext})")
    ext["condition"] = planned

    sequences = stimulus_code_sequence(session)
    for j, seq in enumerate(sequences):
        col = f"eeg_file_{j + 1}"
        ext[col] = False
        if len(seq) == 0:  # recording without any stimulus (e.g. sub-001's 5-s false start)
            continue
        matched = _match(ext["condition"].tolist(), seq)
        if matched is None:
            for dismiss in range(1, 6):
                matched = _match(ext["condition"].tolist(), seq[:-dismiss])
                if matched is not None:
                    print(f"{session}: file {j + 1} matched after dismissing last {dismiss} trigger(s)")
                    break
        if matched is None:
            raise RuntimeError(f"{session}: could not align EEG file {j + 1} with the planned sequence")
        start, length = matched
        ext.loc[start:start + length - 1, col] = True

    eeg_cols = [c for c in ext.columns if c.startswith("eeg_file_")]
    keep = ext[eeg_cols].any(axis=1)
    ext = ext[keep].copy()
    fix_cols = [c for c in ext.columns if c.startswith("fixation_")]
    ext[fix_cols] = ext[fix_cols].fillna(0).astype(int)
    ext = ext.reset_index(drop=True)
    return ext


def _match(haystack: list[int], needle: list[int]) -> tuple[int, int] | None:
    n = len(needle)
    if n == 0:
        return None
    for i in range(len(haystack) - n + 1):
        if haystack[i:i + n] == needle:
            return i, n
    return None


def attended_mask(aligned: pd.DataFrame, version: str = config.RATING_VERSION) -> np.ndarray:
    return aligned[f"fixation_{version}"].values.astype(bool)
