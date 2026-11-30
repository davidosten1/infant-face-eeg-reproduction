"""Paths and analysis constants.

Every constant that mirrors a choice in the original pipeline carries a comment
pointing to where it comes from (paper section or file in SkeideLab/PRAWN).
"""
from __future__ import annotations

import os as _os
from pathlib import Path

# ------------------------------------------------------------------- variants
# The main analysis reproduces the authors' choices. A robustness variant changes
# exactly one of those choices and writes to its own interim/processed folders.
# Select with the environment variable PRAWN_VARIANT (default "main").
VARIANTS = {
    "main": {},
    "conservative_rating": {"RATING_VERSION": "conservative"},   # both raters must agree
    "autoreject_default": {"AUTOREJECT_MODE": "search"},         # may reject whole epochs
    "average_reference": {"REFERENCE_MODE": "average"},          # plain average, no PREP repair
}
VARIANT = _os.environ.get("PRAWN_VARIANT", "main")
if VARIANT not in VARIANTS:
    raise ValueError(f"unknown PRAWN_VARIANT {VARIANT!r}; choose from {sorted(VARIANTS)}")
_SUFFIX = "" if VARIANT == "main" else f"_{VARIANT}"

# --------------------------------------------------------------------------- paths
PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"                          # extracted BrainVision folders, one per session
INTERIM_DIR = DATA_DIR / f"interim{_SUFFIX}"        # cleaned continuous data + events (250 Hz)
PROCESSED_DIR = DATA_DIR / f"processed{_SUFFIX}"    # epochs ready for decoding
RESULTS_DIR = PROJECT_DIR / "results"
QC_DIR = RESULTS_DIR / f"qc{_SUFFIX}"
DECODING_DIR = RESULTS_DIR / "decoding"
SAVE_INTERIM_RAW = VARIANT == "main"                # variants keep only epochs, to save disk

# Authors' repository (cloned locally; not redistributed). We read the attention
# ratings and the PsychoPy condition files from it.
PRAWN_DIR = PROJECT_DIR / "external" / "PRAWN"
RATINGS_DIR = PRAWN_DIR / "data" / "ratings"
CONDITIONS_DIR = PRAWN_DIR / "data" / "raw"
PUBLISHED_CURVES = PRAWN_DIR / "models" / "timeresolved.csv"

# ----------------------------------------------------------------- experiment facts
# BrainVision marker -> stimulus. Codes 1-4 are the two human identities (two
# images each), 5-8 the two monkey identities. Source: utils.py
# process_annotations_and_events(); confirmed in the raw .vmrk files.
MARKER_TO_CONDITION = {
    "Stimulus/S  1": "human1", "Stimulus/S  2": "human1",
    "Stimulus/S  3": "human2", "Stimulus/S  4": "human2",
    "Stimulus/S  5": "monkey1", "Stimulus/S  6": "monkey1",
    "Stimulus/S  7": "monkey2", "Stimulus/S  8": "monkey2",
}
STIMULUS_MARKERS = tuple(MARKER_TO_CONDITION)
MARKER_TO_CODE = {m: int(m.split("S")[-1]) for m in STIMULUS_MARKERS}  # "Stimulus/S  3" -> 3
CONDITIONS = ("human1", "human2", "monkey1", "monkey2")
# MNE assigns these ids to non-numeric annotation labels in sorted order; the
# authors' saved event_id.npy uses exactly these values.
EVENT_ID = {"human1": 10001, "human2": 10002, "monkey1": 10003, "monkey2": 10004}
STIMULUS_DURATION_S = 0.75  # paper, Experimental design

# The two channels named VP/VM in the raw files are the periocular electrodes.
# The authors rename VP -> Fp2 (kept as EEG) and VM -> Fp1 (the physical EOG on
# the cheek, later dropped). Source: preprocess.py lines 103-124.
PERIOCULAR_RENAME = {"VP": "Fp2", "VM": "Fp1"}
EOG_PAIRS = {"eyeV": ("Fp1", "Fp2"), "eyeH": ("F9", "F10")}  # new = first - second
DROP_AFTER_EOG = ["Fp1"]

# ----------------------------------------------------------- preprocessing choices
RESAMPLE_HZ = 250.0                     # paper, Data preprocessing
BANDPASS_HZ = (0.5, 15.0)               # FIR, firwin
ICA_HIGHPASS_HZ = 1.0                   # ICA fitted on a 1 Hz high-passed copy
ICA_N_COMPONENTS = 20
ICA_METHOD = "picard"
ICA_RANDOM_STATE = 97                   # utils.py ica_eog_emg()
PREP_RANDOM_STATE = 42                  # utils.py robust_average_PREP()
PREP_MAX_ITERATIONS = 4
EPOCH_TMIN, EPOCH_TMAX = -0.4, 1.0      # preprocess.py (paper text says -0.2; code uses -0.4)
BASELINE = (-0.2, 0.0)
AUTOREJECT_RANDOM_STATE = 11
N_CHUNKS = 5                            # balanced storage chunks (preprocess.py cv = 5)
CHUNK_PERMUTATION_SEED = 22             # utils.py train_test_split_epochs_kfcv()
CHUNK_SAMPLE_SEED = 21
MIN_TRIALS_PER_CONDITION = 20           # config.py min_trials
RATING_VERSION = "liberal"              # one rater sufficient (config.py rating_version)
AUTOREJECT_MODE = "interpolate_all"     # authors: n_interpolate = consensus = n_channels, never drop
REFERENCE_MODE = "prep"                 # authors: PREP robust average with RANSAC interpolation

# apply the selected variant's overrides
globals().update(VARIANTS[VARIANT])

# Threads per session for filter/ICA/autoreject. -1 = all cores (fine for one
# session); set PRAWN_N_JOBS=4 when running several sessions in parallel.
N_JOBS = int(_os.environ.get("PRAWN_N_JOBS", "-1"))

# ------------------------------------------------------------------ decoding choices
CV_FOLDS = 10                           # paper, stratified 10-fold
SCORING = "balanced_accuracy"           # single_timeresolved_merge.py slider()
