# Secondary analysis: conventional ERPs, human versus monkey faces

Date: 2026-11-18. Same 38 infants and the same preprocessed epochs as the decoding analysis
(0.5 to 15 Hz, robust average reference, autoreject-interpolated, −400 to 1000 ms, baseline −200 to 0 ms).
This analysis was not part of the original paper; it asks whether the species difference that the
classifier detects between 160 and 788 ms is visible in the classic infant face components.

## Method

- **Per participant:** all attended trials from both sessions pooled; human and monkey trial counts
  equalised (median 200 per condition, range 83 to 329); one average waveform per condition.
- **Components, windows and sites (fixed in advance from the infant face-ERP literature,
  de Haan et al. 2002; Halit et al. 2003):**

  | Component | Sites | Window | Measure |
  | --- | --- | --- | --- |
  | N290 | P7, P8, O1, O2 | 250 to 350 ms | mean amplitude, most-negative peak latency |
  | P400 | P7, P8, O1, O2 | 350 to 550 ms | mean amplitude, most-positive peak latency |
  | Nc | Fz, F3, F4, FC3, FC4, C3, C4 | 400 to 800 ms | mean amplitude, most-negative peak latency |

- **Tests:** paired t-tests across participants (Holm-corrected over the three amplitude tests),
  Cohen's dz; then two data-driven cluster-based permutation tests of the human − monkey difference
  (10,000 permutations, two-sided, cluster-forming threshold t at p = .05): one on each ROI's time
  course, and an exploratory one over all 31 channels × 0 to 1000 ms.

## Results

![ROI waveforms](../results/erp/erp_roi_waveforms.png)

![Topographies](../results/erp/erp_topomaps.png)

![Per-participant effects](../results/erp/erp_component_effects.png)

| Component | Human | Monkey | Difference [95 % CI] | t(37) | p (Holm) | dz | Peak latency human vs monkey |
| --- | --- | --- | --- | --- | --- | --- | --- |
| N290 | 3.65 µV | 4.27 µV | −0.62 [−1.87, +0.63] | −1.00 | .32 (.42) | −0.16 | 275 vs 290 ms, p = .001 |
| P400 | 10.03 µV | 11.33 µV | −1.31 [−2.85, +0.24] | −1.71 | .09 (.28) | −0.28 | 448 vs 463 ms, p = .12 |
| Nc | −3.40 µV | −3.77 µV | +0.37 [−0.22, +0.97] | +1.27 | .21 (.42) | +0.21 | 485 vs 513 ms, p = .14 |

- **Mean amplitudes in the a priori windows do not differ significantly** between species for any
  component. The N290 and P400 point in the direction reported for infants by de Haan et al. (2002),
  i.e. a relatively more negative N290 and smaller P400 for human faces, but with small effects
  (dz ≈ 0.2 to 0.3) that this sample does not establish.
- **N290 latency:** the occipito-temporal negativity peaks about 15 ms earlier for human than for
  monkey faces (p = .001). Faster processing of the familiar species is the one component-level
  effect that is clear in these data.
- **Data-driven ROI cluster test:** over occipito-temporal sites, human and monkey waveforms differ in
  one cluster from **468 to 700 ms** (p = .015), where the monkey response stays about 2.1 µV more
  positive while the human response returns to baseline faster. This is the trailing edge of the P400
  rather than its peak. No cluster at fronto-central sites.
- **Exploratory whole-scalp cluster test:** none of 13 candidate clusters survived correction; the
  largest effects are posterior, as in the ROI analysis.

## How this relates to the decoding result

The classifier separated the species from 160 to 788 ms with a peak at 228 ms. The ERP analysis
finds a reliable latency shift around 290 ms and an amplitude difference in the late P400 tail
(468 to 700 ms), but nothing that survives correction in the early part of the decoding window.
This is the expected complementarity: averaging over four fixed electrodes and a fixed window tests
one specific hypothesis, whereas the classifier uses the whole 31-channel pattern at each time point
and can pick up distributed, individually variable differences (including latency shifts) that do not
show up as a mean-amplitude difference at predefined sites. The decoding evidence is stronger; the ERP
evidence is more specific about what differs.

## Validity note on the peak-latency result (added after review)

The N290 latency is the time of the minimum within 250 to 350 ms. In 12 of 38 infants the human
minimum falls exactly on the window's lower edge (250 ms), and in 5 of 38 the monkey minimum does, so
these "peaks" are censored by the window and the 15 ms difference is not a precise estimate. The
direction is robust: 26 infants earlier for human, 8 tied, 4 later; Wilcoxon p = .0003; and the paired
t-test remains significant with the window widened to 200 to 400 ms (mean difference −16.7 ms,
p = .005), 230 to 370 ms (p = .004) or narrowed to 260 to 340 ms (p = .0005). The latency tests were
not included in the Holm correction (with all six tests corrected, the N290 latency p would be .006),
and the two ROI cluster tests were not corrected across ROIs (the occipito-temporal cluster would be
p = .03 under a Bonferroni adjustment over two ROIs).

## Limitations

- Windows and sites were chosen from the literature, not optimised on these data; the data-driven
  cluster tests partly compensate but are two-sided and uncorrected across the two ROIs.
- No session-wise or age-wise analysis; participants range from 5 to 13 months and the components'
  latencies shift with age, which inflates between-participant variance.
- The epochs were preprocessed for decoding (robust average reference, aggressive interpolation,
  0.5 to 15 Hz). An ERP-first pipeline would typically use a different reference and gentler cleaning.
- ERP amplitudes are reported relative to a robust average reference; absolute values are not
  comparable with studies using mastoid or vertex references.
