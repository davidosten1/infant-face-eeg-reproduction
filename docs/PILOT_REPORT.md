# Pilot: one session from start to finish

Before processing the whole sample, I ran one session through the complete pipeline and compared
the output with the authors' released files at every stage. I chose sub-005, session 1, because it is
a single clean recording (one file, 402 face presentations, about 16 minutes) and because the
authors released their intermediate results for it, so each step could be checked rather than only
the final curve.

Run on 18 November 2026 with Python 3.11.6, MNE 1.5.1, scikit-learn 1.3.1, pyprep 0.4.2,
autoreject 0.4.2 and python-picard 0.7, the same versions the original study used, on an Apple M4
Max laptop.

## Outcome

Starting from the raw BrainVision recording, my implementation reproduced the authors' intermediate
files and their published decoding curve for this session to within floating-point precision, and it
took about two minutes per session rather than the ten minutes the authors report for their computing
cluster.

## Stage-by-stage comparison with the authors' files

| Checkpoint | What I compared | Result |
| --- | --- | --- |
| Attention selection | Triggers recorded and kept, rater agreement | 402 recorded, 241 kept, Dice 0.929; identical to the authors' `characteristics.json` |
| Continuous data after resampling (250 Hz) | Events (sample, code), channel names and types, electrode positions, the signal itself | Events identical; 31 EEG + 2 EOG channels identical; positions differ by less than 10 nm; largest signal difference 3.6e-16 V |
| ICA | Number of eye-related components removed | 3 in both |
| PREP robust reference | Channels flagged as bad before interpolation | The same 10 channels (C4, CP3, CP5, FC4, Fz, P7, T7, T8, TP9, TP10); F3 flagged after interpolation in both |
| Autoreject | Interpolation pattern | 35.9% of channel-by-epoch cells interpolated, no epochs dropped (by design) |
| Processed epochs | 241 epochs × 31 channels × 351 samples; which trials ended up in each of the five balanced chunks; the per-trial signal | Identical trial sets in every chunk; per-trial correlation 1.000 for every trial; RMS 32.84 µV in both; averaged responses differ by about 1e-5 µV |
| Decoding | My decoder on their epochs; my decoder on my epochs; their published `timeresolved.csv` | All three curves identical (largest difference 5.6e-17; r = 1.000) |

Figure: `results/decoding/sub-005_pilot_comparison.png`. Quality-control figures for this session are
in `results/qc/sub-005_ses-001/`.

The match is exact because the authors fixed every random seed (ICA 97, PREP 42, autoreject 11, the
chunk split 22 and 21), I used the same library versions, and logistic regression with unshuffled
stratified folds is deterministic. In other words, the pipeline is fully specified by the public code
and data. As it turned out later, this exactness does not hold on every session (see the full-run
report), but the pilot established that nothing in my implementation differed from theirs.

## What this session's data look like

- 402 face presentations in about 16 minutes; the raters judged the infant to be looking at the
  screen on 241 of them (60%). The other 161 are discarded before anything else happens.
- The raw traces show the usual infant picture: large slow drifts and bursts of movement artefact,
  especially at the temporal electrodes (T7, T8, TP9, TP10), which PREP later flags and interpolates.
- ICA found three components strongly correlated with the eye-movement channels (correlations around
  0.8); removing them takes out blinks and saccades.
- Autoreject interpolated 36% of channel-by-epoch cells. That is a lot, and it follows directly from
  the authors' decision never to drop a trial. I note it as a limitation in the README.
- The single-participant decoding curve is noisy: its highest value, 63%, falls before the face even
  appears, and the mean after onset is 50.3%. With 200 trials this is expected, and it is exactly what
  the authors obtained for this infant. The published effect only appears when the 38 curves are
  averaged.

## Timings

| Step (sub-005, 402 trials, 16-minute recording) | Seconds |
| --- | --- |
| Loading, attention alignment, resampling | 0.7 |
| Band-pass filter | 2.0 |
| ICA (Picard, 20 components) | 26.1 |
| PREP robust reference with RANSAC | 54.6 |
| Epoching | 0.1 |
| Autoreject | 28.2 |
| Balancing and chunking | 0.1 |
| Preprocessing in total | 118 |
| Decoding, three contrasts, 10-fold cross-validation, 351 time points | 10.2 |

From these numbers I estimated about 40 minutes of preprocessing for the full sample with four
sessions in parallel, a few minutes of decoding, and seconds for the permutation test. The full run
took 28 minutes, 73 seconds and about 10 seconds respectively.

## Where the paper and the code differ

- The code cuts epochs from 400 ms before the face to 1000 ms after it, while the paper describes a
  200 ms baseline window; baseline correction uses the 200 ms before onset in both.
- The paper says the physical EOG channel was removed. In the code, the channel recorded as `VM`
  (renamed `Fp1`) is dropped and `VP` (renamed `Fp2`) is kept as an EEG channel. I followed the
  code, since that is what produced the published results.
