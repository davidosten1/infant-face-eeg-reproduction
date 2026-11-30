# Full-sample reproduction

Run on 18 November 2026: all 69 sessions from the 38 infants, processed from the raw BrainVision
recordings with the pipeline in `prawn_repro/`, using the same library versions as the original
study. The README explains the analysis and the result in plain language; this report records the
numbers and the stage-by-stage comparison with the authors' released files.

## The main result

![Figure 1 reproduction](../results/figures/figure1_reproduction.png)

![Comparison with the published curve](../results/figures/figure1A_comparison.png)

| Quantity | Original (computed from the authors' released curves) | This reproduction |
| --- | --- | --- |
| Participants | 38 | 38 |
| Group-mean accuracy, 0 to 1000 ms | 51.5% | 51.5% |
| Peak accuracy | 53.05% at 228 ms | 52.98% at 228 ms |
| Significant cluster (cluster-mass test, p < .05, corrected) | 156 to 788 ms, mass 3.29, p = 0.0001 | 160 to 788 ms, mass 3.22, p = 0.0001 |
| Cluster-depth significant time points | 132 | 128 (204 to 768 ms) |
| Human face individuation | no cluster | no cluster |
| Monkey face individuation | no cluster | no cluster |
| Correlation of the group-mean curves (face categorisation) | | r = 0.992, largest difference 0.5 percentage points |

The paper reports significant decoding "for most time points between 200 and 770 ms". My
cluster-mass window starts one sample (4 ms) later than the one computed from the authors' own
curves and otherwise coincides with it, and the cluster-depth window (204 to 768 ms) matches the
paper's wording. The two individuation contrasts are at chance in both analyses, as the paper
reports.

The group statistics are a sign-flip permutation test across participants (10,000 permutations)
with a cluster-forming threshold of 1% above chance, followed by one-sided cluster-mass and
cluster-depth tests. I ported both tests from the `permuco` R package the authors used and checked
them against R on the authors' released curves: the sets of significant time points were identical
for the mass test (159 points) and the depth test (132 points), and the p-values agreed to within
the random noise of two different permutation streams (about 0.01).

## How close the reproduction is at each stage

I compared all 69 sessions with the authors' released intermediate files
(`results/stats/session_comparison.csv`).

| Stage | Sessions identical to the authors' |
| --- | --- |
| Alignment with the video ratings, trial selection, event samples and codes | 69 of 69 |
| Trial counts per face | 69 of 69 |
| Number of ICA components removed | 69 of 69 |
| Channels flagged by PREP before interpolation | 69 of 69 |
| Assignment of trials to the five balanced chunks | 69 of 69 |
| Epoch signal identical for every trial | 24 of 69 |

In the other 45 sessions, 401 of 14,932 trials (2.7%) differ from the authors' epochs. In each such
trial the difference is confined to a few channels (typically 3 to 15 of the 31) and is exactly zero
elsewhere. That pattern is the footprint of autoreject's per-epoch channel decisions: a channel
segment close to the threshold is interpolated in one run and left as it is in the other. Everything
before autoreject is identical to the last bit, and re-running one of the divergent sessions on my
machine with different thread settings reproduces my own output exactly, so the cause is not
parallel execution on my side. The most likely explanation is that autoreject's threshold search
involves floating-point computations whose last digits differ between the authors' Linux cluster and
my ARM-based Mac, so that a few borderline cells fall on the other side of the threshold. These flips
are why the per-participant curves correlate with the published ones at a median of 0.98 (range 0.87
to 1.00) rather than 1.00. They are far too small to affect the group result.

One oddity worth recording: seven trials of sub-002, session 1, contain all-zero data in both my
epochs and the authors'. They come from the raw recording and pass through both pipelines unchanged;
autoreject does not remove them because it was configured never to drop a trial.

## Irregularities in the data and how I handled them

| Session | Irregularity | Handling |
| --- | --- | --- |
| sub-001, session 1 | five recordings, the first a 5-second false start with no stimuli | the empty recording contributes no trials; the other four align with planned trials 1 to 534 |
| sub-004, session 1 | the second rater's spreadsheet repeats trial 445 | raters combined by row position, as in the authors' code, so the second rater is shifted by one trial for the last 11 trials |
| sub-024, session 2 and sub-026, session 2 | the second rater coded one or two fewer trials | missing ratings treated as absent, so the liberal rule follows the first rater there |
| sub-025, session 1 | the second rater coded 229 of 404 trials | same |
| sub-044, session 1 | 47 blank trailing rows in one rating sheet | rows without a trial number dropped |
| sub-032, session 2 | the folder contains a nested recording of excluded participant sub-037 | ignored, as the authors' loader does not search subfolders |
| five sessions | an `info.json` listing triggers to drop at the start or end | applied before the alignment |

Each of these is handled in code with a comment. For every session, I compared my per-trial attention
decision with the authors' released `*_analyzed_merged.xlsx` file; there were no mismatches.

## Compute

| Step | Time on an Apple M4 Max (16 cores) |
| --- | --- |
| Preprocessing, 69 sessions, four in parallel with four threads each | 28 minutes (45 to 185 s per session) |
| Decoding, 38 participants, three contrasts, eight in parallel | 73 seconds |
| Group statistics, three contrasts, 10,000 permutations | about 10 seconds |

## Limitations

- This is a computational reproduction: the same data, with the pipeline re-implemented
  independently. It tests whether the published analysis is fully specified and can be executed from
  the public materials, not whether the effect would appear in new infants. The robustness report
  looks at how much the result depends on the analysis choices.
- Autoreject was configured never to drop a trial. Across sessions, between 9% and 74% of
  channel-by-epoch cells were interpolated (median 26%), so part of what the classifier sees is
  reconstructed from neighbouring electrodes.
- The attention ratings and the planned stimulus sequences come from the authors' GitHub repository,
  not from the Zenodo archive. Without them the trial selection could not have been reproduced.
- The permutation p-values differ from the authors' by the random noise of different permutation
  streams; the sets of significant time points do not.
