# Robustness analysis: does the result depend on the analysis choices?

Date: 2026-11-30. Same 38 infants and 69 sessions as the main analysis.

The main analysis reproduces the authors' choices exactly. This analysis asks whether the central
result, decodable face category from about 160 to 790 ms, depends on those choices. Each variant
changes exactly one decision and reruns everything downstream of it; the group statistics are the
same sign-flip cluster-mass test as in the main analysis (10,000 permutations, threshold 1 % above
chance). Variants are selected with the environment variable `PRAWN_VARIANT` (see
`prawn_repro/config.py`) and write to their own `data/interim_<variant>` and
`data/processed_<variant>` folders, so the main results are never overwritten.

## The variants

| Variant | What changes | Why it matters |
| --- | --- | --- |
| Attention: both raters must agree | Trials are kept only if both video raters judged the infant to be looking (the authors keep a trial if either rater did). 60 % of presentations are kept instead of 71 %; one session (sub-036, session 1) falls below 20 trials per face and is excluded, but that infant has a second session. | Tests whether including the trials that only one rater considered attended affects the result. |
| Autoreject with hyperparameter search | Autoreject chooses how many channels to interpolate and when to reject a whole epoch, by its usual cross-validated search (`n_interpolate` 1 to 16, `consensus` 0 to 1), instead of being forced to repair everything and reject nothing. 22.7 % of attended epochs are rejected (per-session median 23 %, up to 72 %); the median share of interpolated channel-by-epoch cells falls from 26 % to 12 %. Nine sessions drop below 20 trials per face, all from infants with a second session. | Tests whether the authors' choice of interpolating heavily rather than discarding noisy epochs inflates or distorts the result. |
| Plain average reference | The PREP step is skipped: no bad-channel detection or interpolation, just an ordinary average reference. Autoreject then repairs more cells (for the pilot session 42 % instead of 36 %). | Tests whether the result depends on the robust referencing and the interpolation of channels PREP flagged (a median of 6 per session). |
| Classifier: shrinkage LDA | Linear discriminant analysis with automatic shrinkage replaces logistic regression; everything else, including standardisation and the folds, is unchanged. | Tests whether the result is specific to one linear classifier. |
| Cross-validation: shuffled folds | The 10 stratified folds are formed from randomly shuffled trials (five different seeds, curves averaged) instead of the authors' fixed, unshuffled folds. | Tests whether the particular fold assignment matters. |

Trials per infant entering decoding (median, range): main 382 (140 to 626); conservative rule
320 (132 to 576); autoreject search 280 (100 to 496); the other variants use the main epochs.

## Results

![Group curves under all variants](../results/robustness/robustness_curves.png)

| Variant | n | Peak | Mean 0–1 s | Largest significant cluster | p | Other clusters (p < .05) | Individuation clusters | r with main curve |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Main analysis (authors' choices) | 38 | 53.0 % at 228 ms | 51.52 % | 160–788 ms | 0.0001 | none (924–1000 ms, p = .072) | 0 | 1.000 |
| Attention: both raters must agree | 38 | 53.9 % at 964 ms | 51.61 % | 212–744 ms | 0.0002 | 884–1000 ms, p = .026 | 0 | 0.773 |
| Autoreject with hyperparameter search | 38 | 54.0 % at 964 ms | 51.52 % | 300–688 ms | 0.0003 | 892–1000 ms, p = .014 | 0 | 0.810 |
| Plain average reference | 38 | 53.1 % at 476 ms | 51.45 % | 180–756 ms | 0.0001 | none (936–1000 ms, p = .069) | 0 | 0.910 |
| Classifier: shrinkage LDA | 38 | 53.2 % at 232 ms | 51.76 % | 144–832 ms | 0.0001 | none | 0 | 0.950 |
| Cross-validation: shuffled folds | 38 | 52.7 % at 224 ms | 51.43 % | 156–784 ms | 0.0001 | none (920–1000 ms, p = .064) | 0 | 0.972 |

Full table: `results/robustness/robustness_table.csv`; per-variant statistics in
`results/stats/summary_<variant>.json` and `group_inter_<variant>.csv`.

## What this shows

**The central finding holds under every variant.** In all six analyses there is one large
significant cluster covering roughly 200 to 700 ms with p ≤ 0.0003, the group mean peaks between
52.7 % and 54.0 %, and neither individuation contrast produces any significant cluster. The two
decoding-only variants barely move the curve (r = 0.95 and 0.97 with the main curve; the LDA
cluster is slightly wider, 144 to 832 ms).

**The cluster boundaries are not robust, and should not be read as the onset and offset of
categorisation.** The main cluster starts at 144, 156, 160, 180, 212 or 300 ms depending on the
variant, and ends between 688 and 832 ms. The start moves later in exactly the variants that
reduce the number of trials (conservative attention rule, autoreject rejection), which is what one
expects: the early part of the effect is the weakest, and with fewer trials per infant the
single-infant curves are noisier, so the group mean falls below the 1 % cluster-forming threshold
there. This is a statement about power, not about when the brain starts to distinguish the faces.
The paper's own phrasing, "most time points between 200 and 770 ms", is the appropriate level of
precision.

**A late effect near the end of the epoch appears in the two lower-trial variants.** With the
conservative rule and with autoreject rejection, a second cluster from about 890 ms to the end of the
epoch at 1000 ms becomes significant (p = .026 and .014), and the overall peak accuracy moves to
964 ms. The same late rise is present in every variant, including the main analysis, where it is
not significant (p = .064 to .12). Two cautions apply. The epochs end at 1000 ms, so this cluster is
cut off by the epoch edge and the filter's edge effects can contribute there. And it emerges in the
variants with fewer trials, where the overall noise level is higher, so it is as plausibly a
fluctuation that happens to cross the threshold as a real late effect. It would need a longer epoch
and an independent dataset to be taken seriously.

**The interpolation-heavy autoreject configuration does not create the effect.** Letting autoreject
reject 23 % of epochs and interpolate far less leaves the result intact (300 to 688 ms, p = .0003),
with a slightly higher peak. The authors' choice to keep every trial therefore buys sensitivity at
the cluster's edges rather than manufacturing the effect.

**The PREP referencing step is not essential either.** With a plain average reference and no
channel repair before epoching, the cluster is 180 to 756 ms at p = .0001 and the curve correlates
at 0.91 with the main one.

## Limitations of this analysis

- Each variant changes one choice; combinations were not tested, and other choices (filter band,
  ICA settings, epoch length, the 1 % cluster threshold) were left at the authors' values.
- The variants that reject trials were analysed with the authors' inclusion rule applied before
  rejection, as in their pipeline; nine sessions (autoreject variant) and one session
  (conservative rule) end up below 20 trials per face. All affected infants have a second session,
  so no participant was lost, but those sessions contribute fewer trials than the rule intends.
- The shuffled-fold variant averages five random fold assignments; the spread across seeds was not
  analysed separately.
- These are all re-analyses of the same 38 infants. They show that the result does not hinge on
  the analysis decisions tested, not that it would replicate in new participants.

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

The same three commands with `autoreject_default` or `average_reference`. The decoding-only
variants run on the main epochs:

```bash
python scripts/decode_all.py --tag main_lda --classifier lda
```

```bash
python scripts/decode_all.py --tag main_cvshuffle --cv-seeds 1 2 3 4 5
```

followed by `group_analysis.py --tag` for each, and finally:

```bash
python scripts/robustness_summary.py
```

On the development machine the three preprocessing variants took about 20, 35 and 50 minutes
(average reference, conservative rule, autoreject search) with four sessions in parallel.
