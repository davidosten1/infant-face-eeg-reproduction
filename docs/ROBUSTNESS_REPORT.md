# Robustness: does the result depend on the analysis choices?

The main analysis reproduces the authors' choices exactly, which means it also inherits every one of
those choices. On 30 November 2026 I reran the analysis with one decision changed at a time, to see
whether the central result, decodable face category from about 160 to 790 ms, depends on any of
them. Each variant is selected with the environment variable `PRAWN_VARIANT` (see
`prawn_repro/config.py`) and writes to its own `data/interim_<variant>` and
`data/processed_<variant>` folders, so the main results are never overwritten. The group statistics
are the same sign-flip cluster-mass test as in the main analysis (10,000 permutations, cluster-forming
threshold 1% above chance).

## The variants

| Variant | What changes | What it tests |
| --- | --- | --- |
| Both raters must agree | A trial is kept only if both video raters judged the infant to be looking; the authors keep it if either did. 60% of presentations are kept instead of 71%. One session (sub-036, session 1) falls below 20 trials per face and is excluded, but that infant has a second session. | Whether the trials that only one rater considered attended affect the result. |
| Autoreject may reject epochs | Autoreject chooses how many channels to interpolate and when to reject an epoch, using its usual cross-validated search (`n_interpolate` 1 to 16, `consensus` 0 to 1), instead of being told to repair everything and reject nothing. It rejects 22.7% of attended epochs (per-session median 23%, up to 72%), and the median share of interpolated channel-by-epoch cells drops from 26% to 12%. Nine sessions end up below 20 trials per face; all belong to infants with a second session. | Whether the authors' decision to keep every trial by heavy interpolation inflates or distorts the result. |
| Plain average reference | The PREP step is skipped: no bad-channel detection or interpolation, just an ordinary average reference. Autoreject then has more to repair (42% instead of 36% of cells in the pilot session). | Whether the result depends on robust referencing and on interpolating the channels PREP flags (a median of 6 per session). |
| Shrinkage LDA classifier | Linear discriminant analysis with automatic shrinkage replaces logistic regression; standardisation and the folds are unchanged. | Whether the result is specific to one linear classifier. |
| Shuffled cross-validation folds | The 10 stratified folds are formed from randomly shuffled trials, with five different seeds and the curves averaged, instead of the authors' fixed, unshuffled folds. | Whether the particular fold assignment matters. |

Trials per infant entering the decoding (median and range): main analysis 382 (140 to 626); both
raters must agree 320 (132 to 576); autoreject may reject 280 (100 to 496). The other variants use
the main epochs.

## Results

![Group curves under all variants](../results/robustness/robustness_curves.png)

| Variant | n | Peak | Mean 0 to 1 s | Largest significant cluster | p | Other clusters (p < .05) | Individuation clusters | r with main curve |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Main analysis (authors' choices) | 38 | 53.0% at 228 ms | 51.52% | 160 to 788 ms | 0.0001 | none (924 to 1000 ms, p = .072) | 0 | 1.000 |
| Both raters must agree | 38 | 53.9% at 964 ms | 51.61% | 212 to 744 ms | 0.0002 | 884 to 1000 ms, p = .026 | 0 | 0.773 |
| Autoreject may reject epochs | 38 | 54.0% at 964 ms | 51.52% | 300 to 688 ms | 0.0003 | 892 to 1000 ms, p = .014 | 0 | 0.810 |
| Plain average reference | 38 | 53.1% at 476 ms | 51.45% | 180 to 756 ms | 0.0001 | none (936 to 1000 ms, p = .069) | 0 | 0.910 |
| Shrinkage LDA classifier | 38 | 53.2% at 232 ms | 51.76% | 144 to 832 ms | 0.0001 | none | 0 | 0.950 |
| Shuffled cross-validation folds | 38 | 52.7% at 224 ms | 51.43% | 156 to 784 ms | 0.0001 | none (920 to 1000 ms, p = .064) | 0 | 0.972 |

The full table is in `results/robustness/robustness_table.csv`, and the statistics for each variant
are in `results/stats/summary_<variant>.json` and `group_inter_<variant>.csv`.

## What I take from this

The central finding holds under every variant. All six analyses give one large significant cluster
covering roughly 200 to 700 ms with p ≤ 0.0003, a peak between 52.7% and 54.0%, and no significant
cluster for either individuation contrast. The two decoding-only variants barely move the curve
(r = 0.95 and 0.97 with the main curve); the LDA cluster is slightly wider, 144 to 832 ms.

The cluster boundaries, on the other hand, are not robust, and should not be read as the onset and
offset of categorisation. The main cluster starts at 144, 156, 160, 180, 212 or 300 ms depending on
the variant, and ends between 688 and 832 ms. The start moves later in exactly the variants that
reduce the number of trials, which is what one would expect: the early part of the effect is the
weakest, and with fewer trials per infant the individual curves are noisier, so the group mean dips
below the 1% threshold there. This is a matter of statistical power, not of when the brain starts to
distinguish the faces. The paper's own phrasing, "most time points between 200 and 770 ms", is about
the right level of precision.

A late effect near the end of the epoch appears in the two lower-trial variants. With the stricter
attention rule and with autoreject rejecting epochs, a second cluster from about 890 ms to the end of
the epoch at 1000 ms becomes significant (p = .026 and .014), and the overall peak moves to 964 ms.
The same late rise is present in every variant, including the main analysis, where it is not
significant (p between .06 and .12). I would be cautious about it for two reasons: the epochs end at
1000 ms, so the cluster is cut off by the epoch edge, where filter edge effects can also play a role;
and it reaches significance only in the noisier variants, which makes a fluctuation that happens to
cross the threshold at least as plausible as a real late effect. It would take a longer epoch and
independent data to take it seriously.

Two of the authors' more debatable choices turn out not to drive the result. Letting autoreject
reject 23% of epochs and interpolate far less leaves the result intact (300 to 688 ms, p = .0003),
with a slightly higher peak, so keeping every trial buys sensitivity at the edges of the cluster
rather than manufacturing the effect. And skipping the PREP step entirely gives a cluster from 180 to
756 ms at p = .0001, with a curve that correlates at 0.91 with the main one.

## Limitations

- Each variant changes one choice; I did not test combinations, and other choices (the filter band,
  the ICA settings, the epoch length, the 1% cluster threshold) were left at the authors' values.
- In the variants that discard trials, the authors' inclusion rule (at least 20 trials per face) was
  applied before the discarding, as in their pipeline, so some sessions end up below it: nine in the
  autoreject variant and one with the stricter attention rule. All of those infants have a second
  session, so no participant was lost, but those sessions contribute fewer trials than the rule
  intends.
- The shuffled-fold variant averages five random fold assignments; I did not look at the spread
  across seeds.
- All of this re-analyses the same 38 infants. It shows that the result does not hinge on the
  decisions I varied, not that it would replicate in new participants.

## Reproducing this analysis

```bash
PRAWN_VARIANT=conservative_rating bash scripts/run_all_preprocessing.sh 4 3
```

```bash
PRAWN_VARIANT=conservative_rating python scripts/decode_all.py --tag conservative_rating
```

```bash
python scripts/group_analysis.py --tag conservative_rating
```

The same three commands with `autoreject_default` or `average_reference` run the other two
preprocessing variants. The decoding-only variants run on the main epochs:

```bash
python scripts/decode_all.py --tag main_lda --classifier lda
```

```bash
python scripts/decode_all.py --tag main_cvshuffle --cv-seeds 1 2 3 4 5
```

followed by `python scripts/group_analysis.py --tag <tag>` for each, and finally:

```bash
python scripts/robustness_summary.py
```

On my laptop the three preprocessing variants took about 20, 35 and 50 minutes (average reference,
stricter attention rule, autoreject search) with four sessions in parallel.
