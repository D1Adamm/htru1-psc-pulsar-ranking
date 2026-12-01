# EXP-014 — What does the CNN add beyond physical features? (results)

Results of [`exp014_features_vs_cnn_protocol.md`](exp014_features_vs_cnn_protocol.md),
with one technical amendment (reproduction tolerance) recorded there. **Exploratory:**
every row was reused from EXP-009–013. No model was trained, and the deployed model
and extension are unchanged.

| Field | Value |
|---|---|
| `date` | 2026-12-01 |
| `branch` | `exp014-features-rerun` |
| `protocol` | frozen at `24d0ad4`, amended at `e22bf85` (tolerance only) |
| `code` | `e22bf85`, clean tree |
| `command` | `python scripts/run_exp014_features_rerun.py --name main` |
| `outputs` | `outputs/exp014/main/report.{json,md}`, `metadata.json` (includes the frozen features-only coefficients); per-row scores in `rows/` (git-ignored) |

## Gates: all passed

| Gate | Max \|diff\| |
|---|---|
| `features_val` refit vs EXP-011 `features_val_a0` | 5.0e-7 |
| `features_train` refit vs EXP-011 `LR_img_a0` | 5.0e-7 |
| Shared benchmark module vs EXP-013 stored hybrid/CNN/duty scores | 5.0e-7 (scores stored to 6 decimals) |

## Decision: the CNN's added value is **not established**

| Criterion | Result |
|---|---|
| 1. Within-shape gain (all folds, hybrid_E2 − features_val, lower bound of W > 0 in a survey) | **Fail.** AO327 W +0.039 [−0.004, +0.133]; GBNCC W +0.035 [−0.067, +0.170], from 6 shape-matched sources |
| 2. No sensitivity cost (hybrid S/N₉₀ ≤ features_val + 0.5) | **Pass.** AO327 6.5 vs 6.4; GBNCC 6.6 vs 6.3 |
| 3. No added artifact reliance (hybrid share > 10 points ≤ features_val + 5 points) | **Fail.** GBNCC frequency reversal 45% vs 0%; AO327 phase roll 11% vs 5% |

## What the CNN adds on real data (all folds, pulsar vs RFI)

| Contrast | T | W (same-shape pairs) | X (different-shape pairs) |
|---|---|---|---|
| AO327: hybrid_E2 − features_val | +0.013 [−0.001, +0.042] | +0.039 [−0.004, +0.133] | **+0.006 [+0.001, +0.014]** |
| GBNCC: hybrid_E2 − features_val | **+0.051 [+0.022, +0.086]** | +0.035 [−0.067, +0.170] | **+0.038 [+0.016, +0.064]** |
| GBNCC: E2 alone − features_val | +0.019 [−0.044, +0.086] | −0.043 [−0.274, +0.307] | −0.002 [−0.057, +0.051] |
| GBNCC: hybrid_E2 − LR_img | **+0.037 [+0.004, +0.075]** | +0.034 [−0.061, +0.209] | **+0.027 [+0.004, +0.055]** |

- **Where the gain is.** The hybrid's real-data gain over features-only is
  significant only in **different-shape pairs (X)**, the comparisons where array
  shape could help. Within the same shape it is similar in size but not significant.
  GBNCC has only 6 shape-matched sources, so W cannot settle whether the gain is
  morphology.
- **The CNN alone** is no better than the features-only twin in either survey.

**The deployed pair's own test fold (A1):**
- 8 AO327 and 12 GBNCC sources; descriptive only.
- AO327: features-only reaches T = 1.000, hybrid 0.991, CNN alone 0.900.
- GBNCC: hybrid 0.993, features-only 0.969–0.973, CNN 0.976. Every interval overlaps.

## Benchmark comparison (EXP-013, same backgrounds and seeds)

| Scorer | S/N₉₀ AO327 / GBNCC | A1 | A2 | A3 | Share > 10 points: roll AO327 / roll GBNCC / reverse AO327 / reverse GBNCC |
|---|---|---|---|---|---|
| hybrid | 6.5 / 6.6 | pass | fail | fail | 11% / 8% / 5% / **45%** |
| cnn | 13.1 / > 35 | fail | fail | fail | 24% / 19% / 29% / **86%** |
| **features_val** | **6.4 / 6.3** | **pass** | fail | **pass** | 5% / 6% / 0% / 0% |
| features_train | 6.6 / 7.1 | pass | fail | fail | 11% / 18% / 0% / 0% |
| duty_native | 7.0 / 7.1 | pass | fail | pass | 0% / 0% / 0% / 0% |
| duty_area32 | 6.9 / 7.6 | pass | fail | fail | 12% / 22% / 0% / 0% |

**Physics ordering (S/N 12, noise backgrounds):**
- Every scorer that uses structure still **prefers bursty over persistent** pulses:
  features_val −1.14 / −0.82, hybrid −4.70 / −1.89, CNN −11.82 / −3.00.
  The features prefer it far less than the CNN.
- Broadband beats narrowband for features_val (+0.72 / +0.52) and for the hybrid.
- Neither feature set penalizes bursts properly. That is a Track B target.
- `features_train` fails phase-roll invariance. It weights the 32-bin quantized
  `duty_area32` more heavily (EXP-013).

## Conclusion

On this data, the CNN contributes:
- no measurable within-shape (morphology) gain;
- no sensitivity to genuine injected pulses;
- substantial sensitivity to acquisition artifacts.

The hybrid's extra AUC sits where array shape and acquisition could explain it.

**`features_val` becomes the comparison baseline.** It is the features-only twin of
the deployed hybrid: equally sensitive, invariant, and close in AUC. Any new CNN must
beat it on both the real-data metrics and the benchmark before its added value counts.

**Not changed:** the deployed hybrid_E2 and the extension. Replacing the deployed
scorer needs its own pre-specified decision. EXP-015 sets that up.
