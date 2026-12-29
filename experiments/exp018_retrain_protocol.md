# EXP-018: full retraining with DM-graph features (protocol)

| Field | Value |
|---|---|
| `status` | Written 2026-12-28, before any EXP-018 model was trained and before any fresh plot was looked at or scored |
| `requested by` | The owner: retrain fully, as accurately as possible, and check it on many PSC plots by eye |
| `reference` | `hybrid_area_rownorm_v1` (deployed). It stays deployed whatever the result; replacing it is the owner's decision |

## Models

| Name | Inputs |
|---|---|
| `current` | the deployed recipe: its 15 frozen instances (`outputs/exp012/frozen/`), each scored only on its own test fold |
| `A_image` | retrained CNN + v1 and v2 image features. No DM graph. Separates "better training" from "DM graph" |
| `B_dm` | `A_image` + eight DM-curve shape features (`src/exp018/dm_features.py`) |
| `C_trees` | gradient-boosted trees on v1 + v2 + DM-shape features, no CNN |
| `D_blend` | mean of the `B_dm` and `C_trees` pulsar log-odds |
| `dm_only` | logistic regression on the DM-shape features alone (shortcut check, not a candidate) |

- The candidate's DM value, its period and the survey are never inputs. Each separates classes in this sample because of how the sample was picked.
- CNN: the deployed input (32 x 32, area resampling, robust row normalization) and architecture, with random phase rolls and frequency reversal in training, a fixed 25 epochs, and no early stopping.
- Stacking: inside each outer training set (four folds), four CNNs are cross-fitted by fold. The logistic regression (C = 1) sees only out-of-fold CNN scores. At test time the four CNNs are averaged.
- Rows are weighted by class within survey, and by 1/sqrt(rows in the unit) so that a pulsar seen 80 times does not dominate.

## Stage 1: all 2,746 labelled plots, out of fold

Frozen EXP-009 folds: 5 folds x 3 assignments, no source, observation or RFI night shared between folds.
Label-uncertain rows are left out of training and of the metrics.

Per survey: source-level T (pulsar vs RFI; pulsar vs RFI + noise), pulsar recall at 5% false positives by row and by source,
and paired 95% intervals from resampling sources and nights.

**Choice.** Among `A_image`, `B_dm`, `C_trees` and `D_blend`, take the highest mean over surveys of T (pulsar vs RFI + noise).
Within 0.005, take the simpler: `A_image`, `B_dm`, `C_trees`, `D_blend`.

**Expected bias.** Almost every GBNCC RFI plot in this sample peaks at DM 0, and the noise comes from one night per survey.
DM features will therefore look better here than they are. Stage 1 cannot settle whether the new model is better.

## Stage 2: about 600 unseen plots

- `fresh_list.csv`: up to 300 per survey, drawn from listings already saved locally, before anything was scored. It takes in the unused
  pulsar sources, RFI and noise from unused nights, and "Maybe" plots. The plots are fetched one at a time, 3 s apart.
- **Blind review.** Each plot is drawn in random order with no ID, PSC tab or model score, and graded `pulsar`, `rfi`, `noise` or `unsure`.
  Grades are saved before any model scores the plots.
- The Stage 1 choice and `current` then score them. The chosen model has been trained on the 2,746 old plots only.
- **Primary truth:** pulsar = accepted ATNF match on a PSC pulsar tab; RFI or noise = PSC tab. The blind grades are reported next to it,
  and separately the subset where both agree.
- Independent pulsar sources are few (about 14 AO327, 3 GBNCC). GBNCC pulsar recall on new sources therefore cannot be measured well.

## What counts as better

"Clearly better" needs all of:
1. Stage 1: the paired interval for T (pulsar vs RFI + noise) excludes 0 in favour of the new model in at least one survey, and is not
   significantly worse in the other.
2. Stage 2: false positives on fresh RFI + noise, at the threshold giving 90% recall of fresh pulsar plots, no higher than `current` in either survey.
3. Fresh pulsar plots from new sources: at least as many ranked above the 95th percentile of fresh RFI + noise as with `current`.

Otherwise the result is reported as not clearly better. Any later refit that includes the fresh plots is labelled as such, and has no independent test.

## Data

Per-plot files stay in the git-ignored `data/processed/exp018/`. Only aggregate numbers are committed (`DATA_USE.md`).

## Amendment 1 (2026-12-28, after Stage 1, before any fresh plot was scored): label corrections

The owner said that some of their own grades among the 2,746 may be wrong and may be corrected.

- 106 plots were flagged by catalogue and physics rules (no ATNF match, DM curve highest at its low edge, chi2 below 3, earlier
  uncertain flag, or a negative that is pulsar-shaped or matches a pulsar). No model score was used. They were graded blind to the label,
  mixed with 40 random controls.
- A pulsar label backed by an accepted direct or anchored catalogue match is kept, even if the pulse is too faint to see.
- Result: 12 labels changed (10 pulsar to RFI, 1 pulsar to noise, 1 noise to RFI), and 7 marked uncertain. Nine of the 19 were already
  excluded as uncertain. The original manifest is unchanged; the corrections are in the git-ignored `label_corrections.csv`, with reasons.
- 39 of the 40 controls agreed with their label. The other one is the noise-to-RFI change.
- The chosen recipe stays `B_dm`. It is refitted with corrected labels, and Stage 1 is reported with both label sets.
  The corrected-label fit is the one taken to Stage 2.
- The corrections change the exam as well as the training. Better numbers under corrected labels are not evidence of a better model.

## Amendment 2 (2026-12-28, before any fresh plot was scored): Stage 2 details

- The final fit uses all usable old plots with corrected labels and the fold assignment 0 for cross-fitting (five CNNs), seed 18500.
- "Fresh pulsar plots" in criteria 2 and 3 are plots on a PSC pulsar tab with an accepted ATNF match. Plots on a pulsar tab without an
  accepted match are not used as truth, only reported.
- `current` has 15 frozen instances. Criteria 2 and 3 are checked against the deployed one (`a0_f0`) and against the mean over the 15.
  Both must hold.
- The threshold for 90% recall is the highest score that keeps at least 90% of the fresh pulsar plots.
- "Maybe" plots have no truth. Only the blind grades and the share passing each model's 90%-recall threshold are reported.

- Blind grades were completed before scoring: 592 plots (3 of the 595 had no plot arrays to fetch). Grade file sha256: `2735bca80a6be43ee0b254f611153244fb106a3af0c891d5d7aeec40a31efc60`.
