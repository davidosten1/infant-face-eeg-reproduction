# Full-sample reproduction report

Date: 2026-11-18. 69 sessions from 38 infants, processed from the raw BrainVision recordings with
the pipeline in `prawn_repro/`, same library versions as the original study.

## Main result: Figure 1A is reproduced

![Figure 1 reproduction](../results/figures/figure1_reproduction.png)

![Comparison with the published curve](../results/figures/figure1A_comparison.png)

| Quantity | Original (from the authors' released curves) | This reproduction |
| --- | --- | --- |
| Participants | 38 | 38 |
| Group-mean accuracy, 0 to 1000 ms | 51.5 % | 51.5 % |
| Peak accuracy | 53.05 % at 228 ms | 52.98 % at 228 ms |
| Significant cluster (cluster-mass, p < .05 FWER) | 156 to 788 ms, mass 3.29, p = 0.0001 | 160 to 788 ms, mass 3.22, p = 0.0001 |
| Cluster-depth significant time points | 132 | 128 (204 to 768 ms) |
| Human face individuation | no cluster | no cluster |
| Monkey face individuation | no cluster | no cluster |
| Correlation of group-mean curves (face categorization) | | r = 0.992, max difference 0.5 percentage points |

The paper reports significant decoding "for most time points between 200 and 770 ms". Our
cluster-mass window starts one sample (4 ms) later than the one computed from the authors' own
curves and otherwise coincides; the depth-test window (204 to 768 ms) matches the paper's wording.
The within-species contrasts are at chance in both, as reported.

Statistics: sign-flip permutation across participants (10,000 permutations), cluster-forming threshold
1 % above chance, one-sided cluster-mass and cluster-depth tests, ports of the `permuco` R functions
used by the authors. The Python ports were checked against R/permuco on the authors' released curves:
identical significant sets for the mass test (159 points) and the depth test (132 points), p-values
within Monte Carlo noise (±0.012).

## How close is the reproduction at each stage?

All 69 sessions were compared with the authors' released intermediate files
(`results/stats/session_comparison.csv`).

| Stage | Sessions identical to the authors' |
| --- | --- |
| Trial alignment with video ratings, trial selection, event samples and codes | 69 / 69 |
| Trial counts per class | 69 / 69 |
| Number of ICA components removed | 69 / 69 |
| PREP bad channels before interpolation | 69 / 69 |
| Trial membership of the five balanced chunks | 69 / 69 |
| Epoch signal identical for every trial | 24 / 69 |

In the remaining 45 sessions, 401 of 14,932 trials (2.7 %) differ from the authors' epochs. In each
such trial the difference is confined to a handful of channels (typically 3 to 15 of 31) and is
exactly zero elsewhere, which is the footprint of autoreject's per-epoch channel decisions: a
borderline channel-by-epoch cell is interpolated in one run and not in the other. Everything upstream
of autoreject is bit-identical, and re-running a divergent session alone with different thread
settings reproduces our own output exactly, so the cause is not parallel execution on our side. The
most likely explanation is platform-dependent floating-point behaviour in autoreject's threshold
estimation (the authors ran on a Linux x86 cluster; we ran on macOS ARM). These flips are why the
per-participant curves correlate 0.98 (median; range 0.87 to 1.00) with the published ones instead
of 1.00, and they are far too small to affect the group result.

Seven trials of sub-002_ses-001 contain all-zero data in both our epochs and the authors'. They
originate from the raw recording and survive preprocessing unchanged in both pipelines; autoreject
does not drop them because it was configured never to drop trials.

## Data quirks handled (all documented in code)

| Session | Quirk | Handling |
| --- | --- | --- |
| sub-001_ses-001 | 5 recordings, the first a 5-second false start with no stimuli | empty recording contributes no trials; the other four align at planned trials 1 to 534 |
| sub-004_ses-001 | second rater's sheet has a duplicated trial row (445) | raters combined by row position, as in the authors' code; the second rater is shifted by one for the last 11 trials |
| sub-024_ses-002, sub-026_ses-002 | second rater coded 1 to 2 fewer trials | missing ratings treated as absent, so the liberal rule follows the first rater there |
| sub-025_ses-001 | second rater coded 229 of 404 trials | same |
| sub-044_ses-001 | 47 blank trailing rows in one rating sheet | rows without a trial number dropped |
| sub-032_ses-002 | folder contains a nested recording of excluded participant sub-037 | ignored (non-recursive file search, as in the authors' loader) |
| 5 sessions | `info.json` listing triggers to drop at start/end | applied before alignment |

For every session, our per-trial attention decision was compared with the authors' released
`*_analyzed_merged.xlsx`; there were no mismatches.

## Compute

| Step | This machine (Apple M4 Max, 16 cores) |
| --- | --- |
| Preprocessing, 69 sessions, 4 in parallel with 4 threads each | 28 minutes (45 to 185 s per session) |
| Decoding, 38 participants, 3 contrasts, 8 in parallel | 73 seconds |
| Group statistics, 3 contrasts, 10,000 permutations | about 10 seconds |

## Interpretation for a reader new to EEG decoding

Each participant contributed one curve: how well a linear classifier could tell human from monkey
faces from the voltage pattern across 31 electrodes at each moment after the face appeared. Single
infants' curves are noisy (chance is 50 %, and individual curves swing between 40 and 65 %), but when
38 curves are averaged a clear plateau appears: from about 160 ms until about 790 ms the classifier is
right 52 to 53 % of the time, consistently across infants. That is a small effect in absolute terms,
which is normal for single-trial infant EEG, but the permutation test shows that a run of this size
and duration essentially never arises when the sign of each infant's curve is randomly flipped
(p = 0.0001). The same classifier cannot tell the two human faces apart, nor the two monkey faces,
which means the signal reflects the species category rather than low-level image features of a
specific picture.

## Limitations

- This is a computational reproduction: same data, independently re-implemented pipeline. It tests
  whether the published analysis is fully specified and executable from public materials, not whether
  the effect replicates in new infants.
- Autoreject was configured never to drop trials; across sessions 7 to 36 % of channel-by-epoch cells
  were interpolated. The classifier therefore partly sees interpolated data.
- The attention ratings and condition sequences come from the authors' repository, not from Zenodo.
  Without them, trial selection could not be reproduced.
- The permutation p-values differ from the authors' by Monte Carlo noise (NumPy versus R random
  streams); the significant sets do not.
