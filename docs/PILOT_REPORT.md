# Pilot report: sub-005, session 1

Date: 2026-11-18. Environment: Python 3.11.6, MNE 1.5.1, scikit-learn 1.3.1, pyprep 0.4.2,
autoreject 0.4.2, python-picard 0.7 (same versions as the original study). Hardware: Apple M4 Max,
16 cores, 48 GB RAM.

## Outcome in one sentence

Starting from the raw BrainVision recording, our re-implementation reproduces the authors' intermediate
files and their published decoding curve for this participant **exactly** (differences at
floating-point precision), and it takes 2 minutes per session instead of the 10 minutes reported
for the original cluster set-up.

## Stage-by-stage checks against the authors' released files

| Checkpoint | What was compared | Result |
| --- | --- | --- |
| Attention selection | Triggers recorded / kept, rater agreement | 402 recorded, 241 kept, Dice 0.929; identical to `characteristics.json` |
| Interim continuous data (250 Hz) | Events (sample, code), channel names/types, montage, raw signal | Events identical; 31 EEG + 2 EOG channels identical; positions differ by < 10 nm; signal max abs diff 3.6e-16 V |
| ICA | Number of EOG components removed | 3 (ours) vs 3 (theirs) |
| PREP robust reference | Bad channels before interpolation | Same 10 channels (C4, CP3, CP5, FC4, Fz, P7, T7, T8, TP9, TP10); F3 flagged after interpolation in both |
| Autoreject | Interpolation pattern | 35.9 % of channel×epoch cells interpolated, 0 epochs dropped (by design) |
| Processed epochs | 241 epochs × 31 channels × 351 samples; trial membership of the 5 balanced chunks; per-trial signal | Identical trial sets in every chunk; per-trial correlation 1.000 (min 1.000); RMS 32.84 µV in both; evoked max abs diff ≈ 1e-5 µV |
| Decoding | Our decoder on their epochs; our decoder on our epochs; published `timeresolved.csv` | All three curves identical (max abs diff 5.6e-17; r = 1.000) |

Figure: `results/decoding/sub-005_pilot_comparison.png`. QC figures: `results/qc/sub-005_ses-001/`.

Why the match is exact: the authors fixed every random seed (ICA 97, PREP 42, autoreject 11, chunk
split 22/21), we use the same library versions, and liblinear logistic regression with unshuffled
stratified folds is deterministic. The pipeline is therefore fully specified by the public code and data.

## What this participant's data look like (for interpretation)

- 402 face presentations in about 16 minutes; the infant was judged to be looking at the screen on
  241 of them (60 %). The remaining 161 markers are discarded before anything else happens.
- Raw traces show the usual infant picture: large slow drifts and movement bursts, especially at the
  temporal electrodes (T7, T8, TP9, TP10), which PREP later flags as bad and interpolates.
- ICA found three components strongly correlated with the vertical/horizontal EOG channels
  (correlations about 0.8); removing them takes out blinks and saccades.
- Autoreject interpolated 36 % of channel×epoch cells. That is a lot and is a direct consequence of the
  authors' choice to never drop a trial; it is worth noting as a limitation in the write-up.
- The single-participant decoding curve is noisy (peak 63 % *before* stimulus onset, mean 50.3 % after
  onset). This is expected with 200 trials and is exactly what the authors obtained; the published
  effect emerges only when averaging across 38 participants.

## Benchmark and scaling estimate

| Step (sub-005, 402 trials, 16 min recording) | Seconds |
| --- | --- |
| Load, attention alignment, resample | 0.7 |
| Band-pass filter | 2.0 |
| ICA (Picard, 20 components) | 26.1 |
| PREP robust reference with RANSAC | 54.6 |
| Epoching | 0.1 |
| Autoreject | 28.2 |
| Balancing and chunking | 0.1 |
| **Preprocessing total** | **118** |
| Decoding, 3 contrasts, 10-fold, 351 time points | 10.2 |

Projection for the full sample (69 sessions, 38 participants): about 2.3 h of preprocessing if run
one session at a time, roughly 40 minutes with four sessions in parallel; decoding for everyone in
under 10 minutes; the 10,000-permutation group test in seconds. Disk: extracting the whole archive
needs 4 GB, interim and processed outputs about 3 GB more. Current free space is 25 GB.

## Deviations from the paper text (none from the code)

- Epochs span −400 to +1000 ms (code), while the paper describes a 200 ms baseline window; baseline
  correction does use −200 to 0 ms in both.
- The paper says the physical EOG channel was removed; in the code the channel named `VM` (renamed
  `Fp1`) is dropped and `VP` (renamed `Fp2`) is kept as an EEG channel. We follow the code, which is
  what produced the published results.

## Next step

Stage 4: extract all 69 sessions, run preprocessing in parallel, decode all 38 participants, implement
the sign-flip cluster-mass test in Python (checking it against the authors' R implementation on their
own `timeresolved.csv`), and produce the Figure 1A reproduction.
