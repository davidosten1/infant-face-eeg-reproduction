"""Loading raw BrainVision sessions.

A session folder may hold one recording or several (the EEG software was
restarted after technical problems). Recordings are concatenated in sorted
filename order, exactly as in the authors' ``load_raw_data``.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import mne
import numpy as np

from . import config


def fix_brainvision_header(vhdr: Path) -> None:
    """Point a .vhdr/.vmrk pair at the .eeg/.vmrk files that actually sit next to it.

    BrainVision headers store the original file names. Several sessions in the
    public archive were renamed after recording (e.g. ``PRAWN_sub-0086.vhdr`` for
    sub-044), so the stored names no longer exist and MNE would fail. We rewrite
    the two reference lines in place, inside our extracted working copy only.
    """
    vhdr = Path(vhdr)
    stem = vhdr.stem
    text = vhdr.read_text(encoding="utf-8", errors="replace")
    new = re.sub(r"^DataFile=.*$", f"DataFile={stem}.eeg", text, flags=re.M)
    new = re.sub(r"^MarkerFile=.*$", f"MarkerFile={stem}.vmrk", new, flags=re.M)
    if new != text:
        vhdr.write_text(new, encoding="utf-8")
    vmrk = vhdr.with_suffix(".vmrk")
    if vmrk.exists():
        text = vmrk.read_text(encoding="utf-8", errors="replace")
        new = re.sub(r"^DataFile=.*$", f"DataFile={stem}.eeg", text, flags=re.M)
        if new != text:
            vmrk.write_text(new, encoding="utf-8")


def list_recordings(session: str) -> list[Path]:
    folder = config.RAW_DIR / session
    files = sorted(folder.glob("*.vhdr"))
    if not files:
        raise FileNotFoundError(f"No .vhdr files in {folder}")
    return files


def read_trigger_exclusions(session: str) -> dict | None:
    """``info.json`` lists stimulus triggers to drop at the start/end of a session
    (e.g. the experiment was started twice). Present for 5 sessions."""
    path = config.RAW_DIR / session / "info.json"
    if not path.exists():
        path = config.CONDITIONS_DIR / session / "info.json"
    if path.exists():
        return json.loads(path.read_text())
    return None


def _keep_only_stimulus_annotations(raw: mne.io.BaseRaw) -> None:
    drop = [i for i, d in enumerate(raw.annotations.description) if d not in config.STIMULUS_MARKERS]
    raw.annotations.delete(drop)


def _apply_trigger_exclusions(raw: mne.io.BaseRaw, info: dict | None) -> None:
    if not info:
        return
    n_begin, n_end = info.get("exclude_triggers_begin", 0), info.get("exclude_triggers_end", 0)
    if n_begin:
        raw.annotations.delete(np.arange(n_begin))
    if n_end:
        n = len(raw.annotations)
        raw.annotations.delete(np.arange(n - n_end, n))


def load_session(session: str, verbose: bool = False) -> mne.io.BaseRaw:
    """Load (and if needed concatenate) all recordings of one session.

    Returns a preloaded Raw at the native 1000 Hz whose annotations are *only*
    the stimulus markers S1-S8, after applying any ``info.json`` exclusions.
    """
    files = list_recordings(session)
    raws = []
    for f in files:
        fix_brainvision_header(f)
        raws.append(mne.io.read_raw_brainvision(f, misc="auto", scale=1.0, preload=True, verbose=verbose))
    raw = raws[0]
    if len(raws) > 1:
        raw.append(raws[1:])  # adds BAD boundary / EDGE annotations, removed below
    _keep_only_stimulus_annotations(raw)
    _apply_trigger_exclusions(raw, read_trigger_exclusions(session))
    return raw


def stimulus_code_sequence(session: str) -> list[list[int]]:
    """Per recording file: the sequence of stimulus codes (1-8) actually recorded.

    Used to align the EEG with the video-coded trial list. Mirrors the loop in
    the authors' ``load_raw_trigger_rating_matching``: non-stimulus markers are
    dropped first, then ``info.json`` exclusions are applied *per file*.
    """
    info = read_trigger_exclusions(session)
    out = []
    for f in list_recordings(session):
        fix_brainvision_header(f)
        raw = mne.io.read_raw_brainvision(f, misc="auto", scale=1.0, preload=False, verbose=False)
        _keep_only_stimulus_annotations(raw)
        _apply_trigger_exclusions(raw, info)
        out.append([config.MARKER_TO_CODE[d] for d in raw.annotations.description])
    return out
