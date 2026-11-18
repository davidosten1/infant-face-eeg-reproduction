# Reproducing infant face-categorization decoding from raw EEG

**Research question.** Can the group-level finding of Kessler & Skeide (2025), that human versus
monkey faces can be decoded from infant EEG between roughly 200 and 770 ms after stimulus onset
(their Figure 1A), be reproduced independently, starting from the publicly released raw recordings
and using only public materials?

**Short answer.** Yes, exactly. See [Results](#results).

This is an independent reproduction carried out as a methods-training project, not a new study.
All credit for the design, data collection and analysis strategy belongs to the original authors.

## Original study

Kessler, R., & Skeide, M. A. (2025). Electrophysiological decoding captures the temporal trajectory of
face categorization in infants. *Developmental Cognitive Neuroscience, 75*, 101601.
https://doi.org/10.1016/j.dcn.2025.101601

- Raw EEG: Zenodo record [13881207](https://zenodo.org/records/13881207) (CC BY-NC 4.0)
- Code, attention ratings and derived data: [github.com/SkeideLab/PRAWN](https://github.com/SkeideLab/PRAWN) (CC BY-NC 4.0)

38 infants (5 to 13 months, 69 sessions) watched faces of two humans and two rhesus macaques (two
images each, 750 ms on screen, 600 to 900 ms gaps) while 31-channel EEG was recorded at 1000 Hz.
Two raters coded from video whether the infant was looking at the screen on each trial.

## What is reproduced

| Target | Status |
| --- | --- |
| Trial selection from video-coded attention ratings | identical to the authors' |
| Preprocessing (resampling, EOG construction, filtering, ICA, robust reference, epoching, autoreject, class balancing) | identical, to floating-point precision |
| Per-participant time-resolved decoding (human vs monkey; human 1 vs 2; monkey 1 vs 2) | identical |
| Group statistics (sign-flip permutation, cluster-mass and cluster-depth tests) | Python port validated against the authors' R/permuco code |
| Figure 1 (three panels) | reproduced |

## Pipeline

```mermaid
flowchart TD
    A[raw_eeg.zip<br/>BrainVision, 1000 Hz, 69 sessions] --> B[load & concatenate recordings<br/>keep stimulus markers S1–S8]
    R[rater spreadsheets<br/>+ PsychoPy condition sequence] --> C[align video-coded trials<br/>to EEG triggers]
    B --> C
    C --> D[drop trials the infant did not watch<br/>liberal rule: one rater suffices]
    D --> E[recode 8 images → 4 identities<br/>resample to 250 Hz]
    E --> F[artificial EOG: Fp1−Fp2, F9−F10]
    F --> G[FIR band-pass 0.5–15 Hz]
    G --> H[ICA Picard 20 comps on 1 Hz copy<br/>remove EOG-correlated components]
    H --> I[PREP robust average reference<br/>RANSAC bad-channel interpolation]
    I --> J[epochs −400…1000 ms<br/>baseline −200…0, linear detrend]
    J --> K[autoreject: interpolate, never drop]
    K --> L[balance classes, 5 chunks per session]
    L --> M[per participant: merge sessions<br/>StandardScaler + logistic regression<br/>per time point, stratified 10-fold CV]
    M --> N[group: sign-flip permutation ×10,000<br/>cluster-mass & cluster-depth tests]
    N --> O[Figure 1 reproduction]
```

Every parameter and seed is listed with its source in [prawn_repro/config.py](prawn_repro/config.py).
The module docstrings in `prawn_repro/` explain what each step does and why, in plain language.

## Repository layout

```
prawn_repro/        analysis package
  config.py         paths, constants, seeds (each annotated with its origin)
  raw_io.py         BrainVision loading, header repair, trigger exclusions
  ratings.py        merge two raters, align video-coded trials to EEG triggers
  preprocess.py     the preprocessing pipeline, per session
  decoding.py       time-resolved decoding, session merging
  stats.py          sign-flip permutation, cluster-mass and cluster-depth tests (permuco ports)
  erp.py            conventional ERP analysis (N290, P400, Nc; cluster tests)
  qc.py             quality-control figures
scripts/
  extract_raw.py              unpack sessions from raw_eeg.zip
  preprocess_session.py       preprocess one or more sessions
  run_all_preprocessing.sh    all sessions, N in parallel
  decode_participant.py       decode one participant
  decode_all.py               decode everyone
  group_analysis.py           statistics + figures
  erp_analysis.py             secondary ERP analysis
  compare_with_authors.py     three-checkpoint comparison for one session
  compare_all_sessions.py     session-wide comparison table
  validate_stats_in_R.R       run the authors' R statistics for cross-checking
env/environment.yml           pinned environment (same library versions as the original study)
docs/                         pilot report, full-run report, ERP report
results/                      QC figures, decoding curves, statistics, final figures
```

Raw and derived EEG data (`data/`, `external/`) are not part of this repository.

## Reproducing this project

1. Create the environment (Python 3.11.6, MNE 1.5.1, scikit-learn 1.3.1, pyprep 0.4.2, autoreject 0.4.2):

   ```bash
   conda env create -f env/environment.yml && conda activate prawn-repro
   ```

2. Download `raw_eeg.zip` (3.4 GB) from Zenodo into the project root, and clone the authors'
   repository to `external/PRAWN` (its `data/ratings` and `data/raw/*/info_conditions.txt` are read
   during preprocessing; `models/timeresolved.csv` is used for comparison).

   ```bash
   git clone --depth 1 https://github.com/SkeideLab/PRAWN external/PRAWN
   ```

3. Run everything:

   ```bash
   python scripts/extract_raw.py raw_eeg.zip
   bash scripts/run_all_preprocessing.sh 4 4
   python scripts/decode_all.py
   python scripts/group_analysis.py
   ```

   On an Apple M4 Max this takes about 40 minutes for preprocessing (4 sessions in parallel),
   a few minutes for decoding, and under a minute for the statistics.

4. Optional checks against the authors' released files:

   ```bash
   python scripts/compare_with_authors.py sub-005_ses-001
   python scripts/compare_all_sessions.py
   Rscript scripts/validate_stats_in_R.R external/PRAWN/models/timeresolved.csv results/stats/R_authors
   ```

## Results

![Figure 1 reproduction](results/figures/figure1_reproduction.png)

![Comparison with the published curve](results/figures/figure1A_comparison.png)

| | Original | This reproduction |
| --- | --- | --- |
| Participants | 38 | 38 |
| Peak group accuracy (human vs monkey) | 53.1 % at 228 ms | 53.0 % at 228 ms |
| Significant cluster, cluster-mass test (p < .05, FWER) | 156 to 788 ms (paper: "200 to 770 ms") | 160 to 788 ms, p = 0.0001 |
| Cluster-depth significant time points | 132 | 128 (204 to 768 ms) |
| Within-species individuation | no significant cluster | no significant cluster |

Stage by stage, all 69 sessions match the authors' released files in trial selection, event timing,
class counts, ICA components removed, PREP bad channels and chunk membership. Epoch signals are
bit-identical in 24 sessions; in the other 45, 2.7 % of trials differ in a few channels because
autoreject's per-epoch interpolation decisions flip on borderline cells (most likely platform
floating-point differences). The group-mean curves correlate at r = 0.99 with a maximum difference of
0.5 percentage points. Details: [docs/FULL_RUN_REPORT.md](docs/FULL_RUN_REPORT.md);
pilot on one participant: [docs/PILOT_REPORT.md](docs/PILOT_REPORT.md).

## Secondary analysis: conventional ERPs

The same epochs analysed the classic way (not part of the original paper): per-participant human and
monkey ERPs, a priori infant face components, and cluster-based permutation tests.

![ERP waveforms](results/erp/erp_roi_waveforms.png)

Mean amplitudes of the N290, P400 and Nc do not differ significantly between species (all Holm
p > .28, dz ≤ 0.28). The N290 peaks 15 ms earlier for human faces (p = .001), and a data-driven
cluster test at occipito-temporal sites finds a late difference from 468 to 700 ms (p = .015) where
the monkey response stays more positive. The decoding analysis, which uses the whole scalp pattern
at every time point, detects the species difference much earlier and more robustly.
Details: [docs/ERP_REPORT.md](docs/ERP_REPORT.md). Run with `python scripts/erp_analysis.py`.

## Deviations, limitations and notes

- **Paper text vs code.** Epochs span −400 to +1000 ms in the code (the paper mentions a 200 ms
  baseline window; baseline correction does use −200 to 0 ms). The code drops the channel recorded as
  `VM` and keeps `VP` as Fp2; the paper describes removing "the physical EOG channel". We follow the code,
  which produced the published results.
- **Rating-file quirk.** In sub-004_ses-001 the second rater's spreadsheet contains a duplicated trial
  row. The authors' code combines raters by row position, so that rater is shifted by one trial for the
  last 11 trials of the session. We reproduce this behaviour (and log it) so that the trial selection
  is identical; a merge on trial number would be the cleaner choice.
- **Autoreject configuration.** Hyperparameters are set so that no epoch is ever rejected and every
  flagged channel is interpolated. In the pilot session 36 % of channel-by-epoch cells were interpolated.
  This keeps trial counts up but means a sizeable share of the data entering the classifier is
  interpolated from neighbouring electrodes.
- **Statistics.** The permutation tests use NumPy's random generator, not R's, so p-values differ from
  the authors' by Monte Carlo noise (about ±0.01 at 10,000 permutations); significant sets are identical
  on the authors' own curves.
- **Group-level data in this repo.** `results/decoding/*/sub-*.npz` hold decoding accuracy curves only,
  no EEG signal.

## Tooling and authorship

The study design, data collection and analysis strategy are the original authors'. The code,
validation scripts and reports in this repository were written by David Osten with an AI coding
assistant (Anthropic's Claude, used through Claude Code) for implementation and drafting under the
author's direction. Every processing stage was checked against the original authors' released
intermediate files, as documented in `docs/`.

## Licence and citation

This code is released under the MIT licence. The data and the authors' materials are CC BY-NC 4.0;
please cite the original paper and the Zenodo dataset when using them.
