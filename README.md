# Reproducing infant face-category decoding from raw EEG

As part of my efforts to develop practical experience with EEG analysis, I set out to reproduce the
findings of Kessler and Skeide (2025), who investigated whether human and monkey faces can be
distinguished based on the neural responses of infants.

My goal was to reproduce their main result starting from the publicly available raw EEG data, going
through the individual preprocessing and analysis steps myself, and comparing the resulting data and
decoding accuracies with those released by the authors at each stage.

The reproduction yielded results very similar to the original study. The group-level decoding curve
and the time window in which human and monkey faces could be distinguished match the published
result closely, and most intermediate outputs are identical to the authors' released files. The
results are not numerically identical at every stage, for reasons explained in the results section.

This was a methods-training project undertaken out of scientific interest. It is not a new study,
and the original study design, data collection and analysis approach belong to Kessler and Skeide.
I also added a conventional ERP analysis of the same data, which the original paper did not include,
to compare what the two approaches reveal.

## The original study

Kessler, R., & Skeide, M. A. (2025). Electrophysiological decoding captures the temporal trajectory
of face categorization in infants. *Developmental Cognitive Neuroscience, 75*, 101601.
https://doi.org/10.1016/j.dcn.2025.101601

- Raw EEG data: Zenodo record [13881207](https://zenodo.org/records/13881207) (CC BY-NC 4.0)
- Analysis code, attention ratings and derived data: [github.com/SkeideLab/PRAWN](https://github.com/SkeideLab/PRAWN) (CC BY-NC 4.0)

### What the infants saw

38 infants between 5 and 13 months of age took part, most of them in two sessions a few months
apart (69 sessions in total). During a session the infant sat on a caregiver's lap and watched a
series of face photographs on a screen: two human faces and two rhesus macaque faces, each shown as
two different photographs, so eight images in total. Each image appeared for 750 ms, followed by a
blank interval of 600 to 900 ms, and the sequence continued for up to 720 presentations or until the
infant lost interest. EEG was recorded from 31 scalp electrodes at 1000 Hz. Because infants look
away frequently, two raters later went through the video of each session and coded, for every
presentation, whether the infant was actually looking at the screen.

### What the researchers wanted to find out

The question was whether, and at what point in time after a face appears, the infant brain responds
differently to human and monkey faces. Monkey faces are a useful comparison because they share the
basic layout of a face, so any difference cannot be explained by a face versus non-face distinction.
A second question was whether the brain also distinguishes between the two individual faces within
each species.

### What EEG decoding means here

At each moment after a face appears, the EEG gives one voltage reading per electrode, so 31 numbers
in total. Decoding means training a statistical classifier to guess, from these 31 numbers alone,
whether the infant was looking at a human or a monkey face on that trial. The classifier is trained
on some of the trials and tested on trials it has not seen. If it guesses correctly more often than
chance on the unseen trials, then the pattern of activity across the scalp carries information about
the face category.

With two categories and equal numbers of trials of each, guessing at random is correct half of the
time, so 50% is the chance level. Any accuracy reliably above 50% means that the EEG contains
category information at that moment.

Time-resolved decoding repeats this procedure separately at every time point of the recording, from
400 ms before the face appears to 1000 ms after it. The result is a curve of decoding accuracy over
time for each infant. Before the face appears the classifier should be at chance, because the brain
cannot know what is coming. The point at which accuracy rises above chance, and how long it stays
there, describes when category information is present in the brain response.

It is worth being careful about what successful decoding does and does not show. It shows that the
scalp activity differs systematically between the two kinds of faces. It does not show that the
infants consciously recognised or categorised the faces, and it cannot by itself tell us whether the
difference reflects something about faces or simply lower-level differences between the photographs,
such as colour, contrast or texture. The authors discuss this limitation themselves.

## Overview of the analysis

The diagram shows the path from the raw recordings to the final results. The section below it
explains each stage in more detail and introduces the technical terms.

```mermaid
flowchart TD
    A["1. Raw EEG recordings and attention ratings<br/>EEG recorded while infants watched human and monkey faces.<br/>Video ratings say whether the infant was looking at the screen."]
    B["2. Trial selection<br/>Keep only the face presentations the infant attended to.<br/>Match them to the corresponding markers in the EEG recording."]
    C["3. EEG preprocessing<br/>Filter the signal and reduce noise.<br/>Identify and remove artefacts from eye movements.<br/>Repair faulty channels and re-reference all channels to a common average."]
    D["4. Preparation of individual trials<br/>Cut out the activity around each face presentation.<br/>Correct remaining artefacts and equalise the number of trials per face."]
    E["5. Time-resolved decoding<br/>Train and test a classifier on the activity across all electrodes.<br/>Repeat at every time point, for each infant separately."]
    F["6. Group-level analysis<br/>Average the decoding curves across infants.<br/>Test when accuracy is reliably above chance with permutation tests."]
    G["7. Comparison with the original study<br/>Recreate the published figure.<br/>Compare intermediate and final results with the authors' released files."]
    A --> B --> C --> D --> E --> F --> G
```

### The stages in more detail

**1. Raw recordings and attention ratings.** The raw data come as BrainVision files, one set per
session: the voltage readings, a header describing the channels, and a list of markers giving the
exact sample at which each face appeared and which of the eight images it was. The attention ratings
are not part of the Zenodo archive. They are spreadsheets in the authors' GitHub repository, one per
rater and session, together with the planned stimulus sequence of each session. Finding this out was
the first step of the project, because without the ratings the trial selection could not have been
reproduced.

**2. Trial selection.** The raters numbered presentations from the first one the experiment showed,
whereas the EEG recording may have started slightly later or been restarted. To match the two, the
sequence of image codes recorded in the EEG is aligned with the planned stimulus sequence, which
tells us which rated presentation each EEG marker belongs to. Following the paper, a trial is kept if
at least one of the two raters judged that the infant was looking at the screen. Across all sessions,
about 71% of presentations were kept. For every session, my per-trial decisions were checked against
the authors' released rating files and matched them exactly.

**3. EEG preprocessing.** The signal is first downsampled from 1000 Hz to 250 Hz, which loses nothing
of interest because the analysis only uses frequencies below 15 Hz, and makes every later step
faster. A band-pass filter then keeps frequencies between 0.5 and 15 Hz, removing slow drifts and
fast noise such as muscle activity. Eye blinks and eye movements produce large voltages that would
otherwise dominate the data. These are removed with independent component analysis (ICA), which
decomposes the recording into statistically independent components. Components that correlate
strongly with two eye-movement channels (constructed from electrodes above and below the right eye,
and from the two outermost frontal electrodes) are identified and removed, which leaves the rest of
each trial intact instead of discarding it. Finally, the PREP procedure detects channels that are
flat, excessively noisy or poorly correlated with their neighbours, replaces them by interpolation
from surrounding electrodes, and re-references all channels to the average of the whole set. This is
called a robust average reference, because faulty channels are repaired before they can contaminate
the average.

**4. Preparation of individual trials.** The continuous recording is cut into epochs, one per face
presentation, running from 400 ms before to 1000 ms after the face appeared. The mean voltage in the
200 ms before onset is subtracted from each epoch (baseline correction), so that the response is
measured relative to the state just before the face appeared. Remaining artefacts are handled with
autoreject, which learns for each channel how large a signal can plausibly be and then repairs, by
interpolation, channel segments that exceed this in an individual epoch. Following the authors, it was
configured so that no epoch is ever discarded. The number of trials is then equalised across the four
faces, so that the classifier cannot benefit from one face being more frequent than another, and
trials from an infant's two sessions are combined.

**5. Time-resolved decoding.** For each infant and each of the 351 time points, a logistic
regression classifier is trained to distinguish human from monkey faces using the 31 electrode
voltages at that time point as its input. Logistic regression is a linear classifier: it learns a
weight for each electrode and combines them into a single score. To estimate how well it generalises,
I used stratified 10-fold cross-validation: the trials are split into ten parts, the classifier is
trained on nine and tested on the tenth, and this is repeated so that every trial is tested once.
The feature standardisation is fitted on the training part only, so that no information from the
test trials leaks into training. The same procedure was run for the two individuation contrasts,
human 1 versus human 2 and monkey 1 versus monkey 2.

**6. Group-level analysis.** Each infant contributes one decoding curve, and the curves are averaged
across the 38 infants. To test at which time points accuracy is reliably above chance, I used the
same permutation approach as the authors. Under the null hypothesis each infant's curve is as likely
to lie above chance as below it, so randomly flipping the sign of each infant's deviation from 50%
and recomputing the group average, 10,000 times, shows what group curves look like when there is no
effect. Because there are 351 time points, testing each one separately would produce many false
positives. Cluster-based permutation tests address this by looking for runs of adjacent time points
that exceed a threshold and comparing the size of the observed runs with the largest runs found in
the permuted data. I implemented the two tests the authors used (a cluster-mass test and a
cluster-depth test) in Python and checked them against the authors' R implementation on their own
released data, where both gave the same significant time points.

**7. Comparison with the original study.** The authors released not only their code but also their
intermediate files for every session and their final per-infant decoding curves. This made it
possible to compare my output with theirs after trial selection, after preprocessing, after epoching
and after decoding, rather than only looking at the final figure.

## Results

### What the reproduced decoding curve shows

![Figure 1 reproduction](results/figures/figure1_reproduction.png)

The left panel shows the average decoding accuracy for human versus monkey faces over time, with
chance level at 50%. Before the face appears, accuracy fluctuates around chance, as it should. From
about 160 ms after the face appears, accuracy rises above chance and stays there until about 790 ms,
with a peak of 53.0% at 228 ms. The green markers indicate the time points that belong to a
statistically significant cluster.

A peak of 53% may look small, and for any single trial it is: the classifier is only slightly better
than a coin flip. The reason it is meaningful is that the effect is consistent. The standard error of
the group mean at the peak is about 0.6 percentage points, so the group average lies about five
standard errors above chance, and 33 of the 38 infants show above-chance accuracy on average within
the significant window. Small but consistent effects of this kind are typical of single-trial infant
EEG, where the signal of interest is much weaker than the ongoing background activity.

The two right-hand panels show the individuation contrasts. The classifier could not distinguish the
two human faces from each other, nor the two monkey faces, at any time point. This matches the
original study and is a useful control: the same method applied to the same data does not produce
above-chance accuracy for just any comparison.

![Comparison with the published curve](results/figures/figure1A_comparison.png)

### How closely the reproduction matches the original

The figure above overlays my group curve on the curve computed from the authors' released
per-infant results. The two correlate at r = 0.99 and differ by at most 0.5 percentage points at any
time point.

| | Original | This reproduction |
| --- | --- | --- |
| Participants | 38 | 38 |
| Peak group accuracy (human vs monkey) | 53.1% at 228 ms | 53.0% at 228 ms |
| Significant cluster, cluster-mass test (p < .05, corrected) | 156 to 788 ms (paper: "200 to 770 ms") | 160 to 788 ms, p = 0.0001 |
| Cluster-depth significant time points | 132 | 128 (204 to 768 ms) |
| Within-species individuation | no significant cluster | no significant cluster |

It is worth distinguishing two senses of "reproduced". The group-level finding is reproduced: the
same time window is significant, with the same peak, and the individuation contrasts are at chance.
Numerical identity at every stage was achieved for most but not all of the pipeline. All 69 sessions
match the authors' files exactly in trial selection, event timing, trial counts, the number of ICA
components removed, the channels flagged by PREP and the assignment of trials to the balanced sets.
The epoch data are identical to the last decimal in 24 sessions. In the other 45 sessions, 2.7% of
trials differ in a few channels each, and the per-infant decoding curves therefore correlate with the
authors' at a median of 0.98 rather than 1.00.

<details>
<summary>Where the remaining differences come from (technical)</summary>

The differences arise in the autoreject step. Autoreject decides, for each channel in each epoch,
whether the segment is too noisy and should be interpolated. This decision depends on a threshold
estimated by an optimisation procedure, and for segments very close to the threshold the outcome can
flip depending on tiny floating-point differences between computers. The authors ran their analysis
on a Linux computing cluster and I ran mine on an ARM-based Mac. Everything upstream of autoreject is
identical to the last bit, the differences are confined to a few channels within a minority of
trials, and re-running a divergent session on my machine reproduces my own output exactly, which
points to platform differences rather than an error in either implementation. The effect on the group
curve is at most half a percentage point. Full details, including a per-session comparison table, are
in [docs/FULL_RUN_REPORT.md](docs/FULL_RUN_REPORT.md); the single-session pilot in which everything
matched exactly is described in [docs/PILOT_REPORT.md](docs/PILOT_REPORT.md).

</details>

## Does the result depend on the analysis choices?

A reproduction inherits every decision of the original analysis. To see how much the result depends
on those decisions, I reran the pipeline with one choice changed at a time: keeping only trials that
both raters judged attended (the authors needed only one); letting autoreject reject noisy epochs
instead of repairing every one of them (23% of epochs are then discarded); using a plain average
reference without PREP's channel repair; replacing logistic regression with a different linear
classifier (shrinkage LDA); and shuffling the cross-validation folds.

![Decoding under alternative analysis choices](results/robustness/robustness_curves.png)

| Variant | Peak | Largest significant cluster | p |
| --- | --- | --- | --- |
| Main analysis (authors' choices) | 53.0% at 228 ms | 160 to 788 ms | 0.0001 |
| Both raters must agree | 53.9% at 964 ms | 212 to 744 ms | 0.0002 |
| Autoreject may reject epochs | 54.0% at 964 ms | 300 to 688 ms | 0.0003 |
| Plain average reference | 53.1% at 476 ms | 180 to 756 ms | 0.0001 |
| Shrinkage LDA classifier | 53.2% at 232 ms | 144 to 832 ms | 0.0001 |
| Shuffled cross-validation folds | 52.7% at 224 ms | 156 to 784 ms | 0.0001 |

The central finding survives every variant: a single large cluster of above-chance decoding between
roughly 200 and 700 ms, and no decodable identity within either species. Two things do change. The
start of the cluster moves later (from 160 to as late as 300 ms) in the variants that discard trials,
which reflects reduced statistical power at the weak early part of the effect rather than a change in
the brain response, and is a reminder not to read cluster boundaries as the exact onset of
categorisation. Second, in those same lower-trial variants a late rise near the end of the epoch
(about 890 to 1000 ms) crosses the significance threshold, and the peak accuracy moves there. This
rise is visible but not significant in the main analysis; because it is cut off by the end of the
epoch and appears only in the noisier variants, I would not interpret it without new data. Details in
[docs/ROBUSTNESS_REPORT.md](docs/ROBUSTNESS_REPORT.md).

## Secondary analysis: event-related potentials

An event-related potential (ERP) is the average of the EEG response across many presentations of the
same kind of stimulus. Averaging cancels out activity that is unrelated to the stimulus and leaves a
waveform with characteristic peaks at particular times and electrode locations. Conventional ERP
analysis compares the size or timing of these peaks between conditions at a few predefined
electrodes, whereas decoding uses the pattern across all electrodes at once and asks whether the
conditions can be told apart at all.

This analysis was not part of the original study. I added it because the same data offered a chance
to compare what the two approaches show. The infant face-processing literature describes three
components of interest: the N290, a negative deflection over occipito-temporal electrodes about
290 ms after a face appears, which is thought to be an early precursor of the adult face-sensitive
N170; the P400, a positive deflection at the same sites a little later; and the Nc, a frontal
negativity between roughly 400 and 800 ms that has been linked to attention. For each infant I
averaged the attended trials into a human-face and a monkey-face ERP, with equal trial numbers, and
compared the two in time windows and at electrode sites chosen beforehand from the literature.

![ERP waveforms](results/erp/erp_roi_waveforms.png)

The mean amplitude in the three predefined windows did not differ significantly between human and
monkey faces after correcting for the three comparisons (all corrected p > .28; effect sizes dz
between 0.16 and 0.28). Two differences did appear. The N290 peaked about 15 ms earlier for human
faces (p = .001), although this estimate should be treated with caution because for a third of the
infants the human-face minimum fell at the edge of the search window. A cluster-based test over the
whole occipito-temporal time course found a late window, 468 to 700 ms, in which the response to
monkey faces was about 2 µV more positive (p = .015, not corrected for the two regions tested). A
test over all electrodes and time points found no significant cluster.

In this dataset, then, the decoding analysis detected a species difference from about 160 ms, whereas
the component-based analysis found no reliable amplitude difference in the early windows and only a
late difference in the data-driven test. One reason is that decoding draws on all 31 electrodes
simultaneously and is sensitive to differences in timing as well as amplitude, while a mean amplitude
over a fixed window at four electrodes tests a narrower hypothesis. This does not mean that decoding
is generally the better approach. The ERP analysis is more specific about what differs and when, and
the preprocessing here was designed for decoding rather than for ERPs. Details and caveats are in
[docs/ERP_REPORT.md](docs/ERP_REPORT.md).

## Limitations and deviations from the original analysis

- **This is a reproduction, not a replication.** I used the same data as the original authors, so
  the robustness checks above show only that the result does not hinge on the analysis decisions I
  varied; they say nothing about whether the effect would appear in new infants. That would require
  a separate study.

- **The paper and the code differ in small ways, and I followed the code.** The paper describes a
  200 ms baseline window, whereas the code cuts epochs from 400 ms before onset (baseline correction
  uses the 200 ms before onset in both). The code also removes a linear trend from each epoch, which
  the paper does not mention, and it keeps the electrode above the right eye as a regular EEG channel
  while dropping the cheek electrode. Since the code is what produced the published results, that is
  what I reproduced.

- **One rating file had a duplicated row.** In one session the second rater's spreadsheet repeats a
  trial number, and the authors' code combines the two raters by row position, so that rater's codes
  are shifted by one trial for the last 11 trials of that session. I reproduced this behaviour so that
  the trial selection stays identical, but merging on the trial number would have been the cleaner
  choice. The effect on the result is negligible.

- **A large share of the data is interpolated.** Following the authors, autoreject was set up never to
  discard an epoch but to repair any noisy channel segment by interpolation. Across sessions, between
  9% and 74% of channel-by-epoch segments were interpolated (36% in the pilot session). This keeps
  trial numbers high, which the decoding needs, but it means that a substantial part of what the
  classifier sees is reconstructed from neighbouring electrodes rather than measured. The robustness
  check with autoreject's own rejection search shows that this choice does not create the effect,
  although it does widen the significant window.

- **The attention rule is liberal.** A trial is kept if either rater judged the infant to be looking.
  This retains more trials but includes some that one rater considered unattended. Under the stricter
  rule (both raters agree) the result holds with a narrower window, as shown above.

- **Permutation p-values differ by random noise.** My permutation tests use a different random number
  generator from R, so p-values differ from the authors' by about 0.01 at 10,000 permutations. The
  sets of significant time points were identical when both implementations were run on the authors'
  own data.

- **The ERP analysis has its own caveats.** The component windows were fixed in advance from the
  literature but were not pre-registered, the latency tests and the two region-of-interest cluster
  tests were not corrected for multiple comparisons, and with effect sizes around 0.2 the analysis had
  limited power to detect small amplitude differences.

## Repository structure

```
prawn_repro/        analysis package
  config.py         paths, parameters and random seeds, each annotated with its source
  raw_io.py         reading BrainVision files, repairing headers, applying trigger exclusions
  ratings.py        combining the two raters and aligning rated trials with EEG markers
  preprocess.py     the preprocessing pipeline, run per session
  decoding.py       time-resolved decoding and merging of sessions
  stats.py          sign-flip permutation, cluster-mass and cluster-depth tests
  erp.py            the ERP analysis
  qc.py             quality-control figures
scripts/
  extract_raw.py              unpack sessions from raw_eeg.zip
  preprocess_session.py       preprocess one or more sessions
  run_all_preprocessing.sh    preprocess all sessions, several in parallel
  decode_participant.py       decode one participant
  decode_all.py               decode all participants
  group_analysis.py           group statistics and figures
  erp_analysis.py             the ERP analysis
  robustness_summary.py       table and figure comparing the robustness variants
  compare_with_authors.py     stage-by-stage comparison for one session
  compare_all_sessions.py     comparison table across all sessions
  validate_stats_in_R.R       run the authors' R statistics for cross-checking
env/environment.yml           pinned environment, same library versions as the original study
docs/                         reports on the pilot session, the full run, the ERP and robustness analyses
results/                      figures, decoding curves, statistics, robustness summary, quality-control figures
```

The raw EEG data and all derived EEG files (`data/`, `external/`) are not part of this repository.
The decoding curves in `results/decoding/` contain accuracy values only, no EEG signal.

## Reproducing the analysis

The pipeline needs Python 3.11 with MNE 1.5.1, scikit-learn 1.3.1, pyprep 0.4.2, autoreject 0.4.2
and python-picard 0.7, which are the versions the original authors used. The environment file pins
them all. The optional statistics cross-check additionally needs R with the `permuco` package.

1. Create and activate the environment:

   ```bash
   conda env create -f env/environment.yml
   ```

   ```bash
   conda activate prawn-repro
   ```

2. Download `raw_eeg.zip` (3.4 GB) from the [Zenodo record](https://zenodo.org/records/13881207)
   into the project root, and clone the authors' repository into `external/PRAWN`. The preprocessing
   reads the attention ratings and stimulus sequences from it, and the comparison scripts use its
   released intermediate files and decoding curves:

   ```bash
   git clone --depth 1 https://github.com/SkeideLab/PRAWN external/PRAWN
   ```

3. Run the pipeline. Preprocessing takes about 30 to 40 minutes with four sessions in parallel on a
   recent laptop; decoding and statistics take a few minutes:

   ```bash
   python scripts/extract_raw.py raw_eeg.zip
   ```

   ```bash
   bash scripts/run_all_preprocessing.sh 4 4
   ```

   ```bash
   python scripts/decode_all.py
   ```

   ```bash
   python scripts/group_analysis.py
   ```

   ```bash
   python scripts/erp_analysis.py
   ```

4. Optional checks against the authors' released files:

   ```bash
   python scripts/compare_with_authors.py sub-005_ses-001
   ```

   ```bash
   python scripts/compare_all_sessions.py
   ```

   ```bash
   Rscript scripts/validate_stats_in_R.R external/PRAWN/models/timeresolved.csv results/stats/R_authors
   ```

To process a single session or participant, use `scripts/preprocess_session.py` and
`scripts/decode_participant.py` with the session or participant identifier as argument. Each script
prints a short usage note when run without arguments.

The robustness variants are selected with the environment variable `PRAWN_VARIANT` (for example
`PRAWN_VARIANT=conservative_rating`), which makes the same preprocessing and decoding scripts write
to separate folders; the exact commands are listed in
[docs/ROBUSTNESS_REPORT.md](docs/ROBUSTNESS_REPORT.md).

## AI assistance and authorship

I carried out this project to develop my understanding of EEG preprocessing and analysis. I made
extensive use of Claude Code throughout, for implementing the pipeline, debugging, running the
analyses and writing the documentation. The design, data and analysis approach are those of Kessler
and Skeide, and their released code and intermediate results were used as reference points at every
stage of the reproduction. The interpretation of the results and the decisions about what to report
are my own.

## Licence and citation

The code in this repository is released under the MIT licence. The data and the original authors'
materials are licensed CC BY-NC 4.0. Please cite the original paper and the Zenodo dataset when using
them.
