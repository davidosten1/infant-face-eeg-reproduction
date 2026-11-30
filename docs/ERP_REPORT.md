# Additional analysis: event-related potentials for human and monkey faces

This analysis was not part of the original study. I added it on 18 November 2026, after the
decoding reproduction was complete, to see whether the species difference that the classifier detects
between about 160 and 790 ms is also visible in the classic infant face components, and to compare
what the two kinds of analysis reveal. It uses the same 38 infants and the same preprocessed epochs
as the decoding (0.5 to 15 Hz, robust average reference, autoreject-interpolated, −400 to 1000 ms,
baseline-corrected on the 200 ms before onset).

## What I did

For each infant I pooled all attended trials from both sessions, equalised the number of human-face
and monkey-face trials (median 200 per condition, range 83 to 329), and averaged each set into one
waveform per condition. I then measured three components in time windows and at electrode sites
chosen beforehand from the infant face-ERP literature (de Haan et al., 2002; Halit et al., 2003):

| Component | Electrodes | Window | Measures |
| --- | --- | --- | --- |
| N290 | P7, P8, O1, O2 | 250 to 350 ms | mean amplitude; latency of the most negative point |
| P400 | P7, P8, O1, O2 | 350 to 550 ms | mean amplitude; latency of the most positive point |
| Nc | Fz, F3, F4, FC3, FC4, C3, C4 | 400 to 800 ms | mean amplitude; latency of the most negative point |

The tests were paired t-tests across infants for the mean amplitudes, Holm-corrected over the three
components, with Cohen's dz as the effect size; paired t-tests for the peak latencies; and two
data-driven cluster-based permutation tests of the human-minus-monkey difference wave (10,000
permutations, two-sided, cluster-forming threshold at t for p = .05): one on the time course of each
electrode group, and an exploratory one over all 31 channels and all time points from 0 to 1000 ms.

## Results

![ROI waveforms](../results/erp/erp_roi_waveforms.png)

![Topographies](../results/erp/erp_topomaps.png)

![Per-participant effects](../results/erp/erp_component_effects.png)

| Component | Human | Monkey | Difference [95% CI] | t(37) | p (Holm) | dz | Peak latency, human vs monkey |
| --- | --- | --- | --- | --- | --- | --- | --- |
| N290 | 3.65 µV | 4.27 µV | −0.62 [−1.87, +0.63] | −1.00 | .32 (.42) | −0.16 | 275 vs 290 ms, p = .001 |
| P400 | 10.03 µV | 11.33 µV | −1.31 [−2.85, +0.24] | −1.71 | .09 (.28) | −0.28 | 448 vs 463 ms, p = .12 |
| Nc | −3.40 µV | −3.77 µV | +0.37 [−0.22, +0.97] | +1.27 | .21 (.42) | +0.21 | 485 vs 513 ms, p = .14 |

- The mean amplitudes in the three predefined windows do not differ significantly between species.
  The N290 and P400 point in the direction de Haan et al. (2002) reported for infants, a relatively
  more negative N290 and a smaller P400 for human faces, but the effects are small (dz between 0.16
  and 0.28) and this sample does not establish them.
- The N290 peaks about 15 ms earlier for human than for monkey faces (p = .001). This is the one
  component-level effect that is clear in these data, with the caveat below.
- The data-driven test over the occipito-temporal electrodes finds one cluster, from 468 to 700 ms
  (p = .015), in which the response to monkey faces stays about 2.1 µV more positive while the
  human-face response returns to baseline faster. This is the falling flank of the P400 rather than
  its peak. There is no cluster at the fronto-central electrodes.
- The exploratory test over all electrodes and time points found 13 candidate clusters, none of which
  survived correction. The largest effects are posterior, as in the electrode-group analysis.

## How this relates to the decoding result

The classifier separated the species from 160 to 788 ms with a peak at 228 ms. The ERP analysis
finds a latency difference around 290 ms and an amplitude difference on the late flank of the P400
(468 to 700 ms), but no reliable amplitude difference in the early part of the decoding window. I
think this is what one should expect. A mean amplitude over four fixed electrodes and a fixed window
tests one narrow hypothesis, whereas the classifier uses the pattern across all 31 electrodes at
each time point and is sensitive to distributed differences and to differences in timing, which do
not show up as a mean-amplitude difference at predefined sites. The decoding evidence is stronger;
the ERP evidence is more specific about what differs. Whether that trade-off favours one method in
general cannot be decided from one dataset.

## A caveat about the latency result

The N290 latency is simply the time of the lowest point within 250 to 350 ms. When I checked where
those lowest points fall, 12 of the 38 human-face minima sat exactly on the window's lower edge
(250 ms), as did 5 of the monkey-face minima. Those are not peaks but censored estimates, so the
15 ms difference is not a precise number. The direction is robust: 26 infants are earlier for human
faces, 8 are tied and 4 are later; a Wilcoxon test gives p = .0003; and the paired t-test stays
significant with the window widened to 200 to 400 ms (mean difference −16.7 ms, p = .005) or 230 to
370 ms (p = .004), or narrowed to 260 to 340 ms (p = .0005). Two further points on multiple testing:
the latency tests were not included in the Holm correction (with all six tests corrected, the N290
latency p would be .006), and the two electrode-group cluster tests were not corrected for being two
tests (under a Bonferroni adjustment the occipito-temporal cluster would be p = .03).

## Limitations

- Windows and electrodes were fixed in advance from the literature, which is better than tuning them
  on the data, but the analysis was not pre-registered, and the data-driven cluster tests are
  two-sided and uncorrected across the two electrode groups.
- There is no analysis by session or age. The infants range from 5 to 13 months, and component
  latencies shift with age, which adds variance between infants.
- The epochs were preprocessed for decoding: robust average reference, heavy interpolation, 0.5 to
  15 Hz. An ERP study would typically use a different reference and gentler cleaning, and the
  amplitudes here are not comparable with studies that use a mastoid or vertex reference.
- With effect sizes around 0.2, this analysis had limited power to detect small amplitude
  differences, so the null results mean "not detected", not "absent".
