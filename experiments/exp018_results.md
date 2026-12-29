# EXP-018: full retraining with the DM graph (results)

**Verdict under the pre-set rule: not clearly better.** The retrained model (`B_dm`) passed on AO327 and failed the false-positive
check on GBNCC. The deployed model is unchanged. Protocol and amendments: `experiments/exp018_retrain_protocol.md`.

## The three criteria

| Criterion | Result |
|---|---|
| 1. Better on the old 2,746 plots, source-level T, pulsar vs RFI + noise | Met on GBNCC with corrected labels: +0.024 [0.003, 0.052]. Not met with the original labels: +0.028 [-0.013, 0.073] |
| 2. No more false positives than `current` at 90% recall of fresh pulsars | AO327 met: 10 of 134, against 24 (deployed) and 54 (mean of 15). **GBNCC failed**: 94 of 133, against 36 and 61 |
| 3. New-source pulsars above the 95th percentile of fresh negatives | Met. AO327: 26 of 31, against 20 and 16.8. GBNCC: 1 of 3, against 0 and 0.2 |

The GBNCC failure rests on 8 pulsar plots, so 90% recall means all 8. The two lowest-ranked are weak C1 catalogue matches whose plots
were graded noise in the blind review.

**Post hoc, so not a verdict:** without C1 matches, false positives at 90% recall are AO327 0 of 134 (deployed 21) and
GBNCC 7 of 133 (deployed 13), with 65 and 6 pulsar plots.

## Fresh plots (Stage 2)

592 plots were graded blind before scoring: 297 AO327 and 295 GBNCC. Three of the 595 selected had no plot arrays.

ROC-AUC, pulsar vs RFI + noise:

| | AO327 (71 pulsar plots, 134 negatives) | GBNCC (8 pulsar plots, 133 negatives) |
|---|---|---|
| `current`, deployed instance | 0.937 | 0.887 |
| `current`, mean of 15 | 0.897 | 0.862 |
| `B_dm` (chosen) | 0.935, difference [-0.061, 0.048] | 0.829, difference [-0.245, 0.080] |
| `A_image` (retrained, no DM graph) | 0.895 | 0.804 |
| `C_trees` / `D_blend` | 0.963 / 0.946 | 0.802 / 0.823 |
| `dm_only` | 0.933 | 0.880 |
| Duty cycle, native / 32 x 32 area input | 0.955 / 0.949 | 0.909 / 0.921 |

- Overall AUC did not improve. `B_dm` ranks visible pulsars much more cleanly, but puts faint, noise-like detections lower than `current` does.
- On plots where the blind grade agrees with the PSC tab, `B_dm` reaches 1.000 (AO327) and 0.990 (GBNCC), against 0.960 and 0.928.
  The reviewer also used the DM graph, so this comparison favours models that use it.
- Duty cycle alone matches or beats every CNN model in AUC on these plots.
- Retraining without the DM graph did not help. The gain comes from the DM graph.

## Blind review against PSC

- None of the 267 plots on the RFI and noise tabs looked like a pulsar.
- 65 of 79 plots with an accepted catalogue match were graded pulsar.
- Of 46 GBNCC plots on the pulsar tabs with no accepted match, 1 was graded pulsar. Those tabs should not be used as pulsar labels unchecked.

## Old plots (Stage 1, out of fold)

GBNCC pulsar plots found at 5% false positives (against RFI + noise): `B_dm` 0.959 against 0.805 with the original labels, 0.967 against 0.806 with the corrected ones.
AO327: 0.983 against 0.944, and 0.977 against 0.944.

106 flagged labels and 40 controls were reviewed: 12 changed and 7 marked uncertain. The flags used DM-curve rules, so the corrected
labels favour models that see the DM graph. That is a second reason not to lean on criterion 1.

## Limits

- One reviewer, an AI, graded the plots. No expert has checked the grades or the label corrections.
- Only 3 fresh GBNCC pulsar plots come from new sources, and 5 from sources already in training. AO327 has 14 new sources.
- The row-shuffled control (C1 of EXP-009) and the metadata forests were not run for these models.
- Scores are uncalibrated. Nothing here covers GBT 820.

Aggregates: `outputs/exp018/stage1.json`, `stage1_corrected.json`, `stage2_corrected.json`.

## Follow-up (2026-12-29): can more GBNCC pulsars settle it?

**No.** PSC's GBNCC Known, New and Maybe tabs (1,803 distinct plots, saved listings read 2026-12-07; not re-read since) match 52 catalogued pulsars.

| | Pulsars |
|---|---|
| Already in the 2,746 | 45 |
| Only in the 592 fresh plots | 4 (one strong match, three weak C1) |
| Never used | 3, none credible: high-order harmonic matches 1.2 to 1.9 degrees from the catalogue position, with a beam of about 0.6 degrees |

Known pulsars misfiled on the RFI and noise tabs (about 139,000 rows) were not searched for; that would need bulk paging.

**How many would be needed.** Resampling the old out-of-fold scores, the difference between the models would be detected with 90% power at about
75 new sources if weak matches count, and at about 10 if only A and B1 matches count. This ignores night-to-night variation in RFI, so both are optimistic.

**Fallback, exploratory (done after the fresh results were known).** Each model's threshold is set on its out-of-fold scores of the old pulsar plots
(90% recall, original labels), then applied to the fresh plots. `current` is the mean over its 15 instances, not the deployed one.

| Fresh plots above threshold | `current` | `B_dm` |
|---|---|---|
| GBNCC RFI (111) | 27.2 | 6.3 |
| GBNCC noise (22) | 3.3 | 0 |
| GBNCC pulsar plots (8) | 6.1 | 5.0 |
| AO327 RFI and noise (134) | 2.3 | 0 |
| AO327 pulsar plots (71) | 37.9 | 45.3 |

This does not change the verdict.

## Deployment in the extension (2026-12-29)

The owner decided to deploy `B_dm` (corrected labels) as `hybrid_dm_v2`; the class paper describes the earlier model and its
records are unchanged. `hybrid_area_rownorm_v1` is the rollback. The verdict above stands: this is a decision, not a new result.

**Parity.** The panel's own code reproduces the Python scores of all 3,338 plots to 2.1e-6, with no change in ranking.

**Priority bands.** The panel's rule is unchanged: Higher is above every held-out RFI night and noise observation, Lower is below
every held-out known pulsar. The held-out values are now the Stage 1 out-of-fold scores (assignment 0, one per source, night or
observation). The fresh plots did not set them. Counts on the fresh plots, as Higher / Unclear / Lower (exploratory):

| Fresh plots | Previous model | Retrained |
|---|---|---|
| AO327 pulsars (71) | 9 / 54 / 8 | 58 / 1 / 12 |
| AO327 RFI and noise (134) | 0 / 23 / 111 | 0 / 0 / 134 |
| GBNCC pulsars (8) | 1 / 5 / 2 | 6 / 0 / 2 |
| GBNCC RFI and noise (133) | 10 / 4 / 119 | 12 / 6 / 115 |

The two GBNCC pulsar plots ranked Lower are weak C1 matches graded noise by eye, and the previous model ranked them Lower too.
Nine of the 12 GBNCC RFI plots ranked Higher have a DM graph that peaks at zero, which the panel points out. The previous model's
bands came from far fewer held-out examples, so part of the change is the reference, not the model.

**Injection check** (`scripts/run_exp018_injection.py`, fresh noise plots). At equal S/N, bursty pulses still score above steady
ones (median difference 1.1 to 3.3), so that caution stays. Narrowband pulses now score 2.8 to 4.2 below broadband ones.
