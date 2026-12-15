# EXP-011 — Physical-feature baselines vs the CNN (results)

> **Correction (research audit, 2026-12-13).** The hybrid_E2 − LR_img GBNCC gain is +0.0372. The CNN's added value in the hybrid is not established: EXP-014 found the gain only on cross-shape pairs. The text below is left as originally written. Details: [`research_audit/ERRATA.md`](../research_audit/ERRATA.md) (E-22, C-05).

Results of [`exp011_feature_baselines_protocol.md`](exp011_feature_baselines_protocol.md).
**No CNN was trained.** These results are exploratory: the rows were already used by
EXP-009 and EXP-010.

| Field | Value |
|---|---|
| `experiment_id` | `EXP-011` |
| `date` | 2026-11-22 |
| `branch` | `exp010-geometry-audit` |
| `protocol` | frozen at `734c1d2`, sha256 `ed07c6ce…`; no amendments |
| `code` | `18689c0`, clean tree |
| `command` | `python scripts/run_exp011_feature_baselines.py --name main` |
| `bootstrap` | 2,000 paired draws over sources, RFI nights and noise observations, seed 11011, 95% |
| `runtime` | 252 s on CPU |
| `outputs` | `outputs/exp011/main/report.{json,md}`, `metadata.json`, `v0_scorer.json`; per-candidate features and scores in `rows/` (git-ignored, see `DATA_USE.md`) |

## Technical checks: all passed

- The recomputed typical AUCs match the earlier records:
  - E1: 0.979 / 0.881 (AO327 / GBNCC)
  - Duty on the bilinear input: 0.969 / 0.791
  - `period_dm` forest: 0.991 / 0.994
  - Duty on `area32`: 0.978 / 0.884 (EXP-010)
- `verify_exp009_protected.py` was OK before and after the run, and nothing under
  `outputs/exp009/` or `outputs/exp010/` changed.

## Headline

1. **Seven interpretable image features match the CNN.** A standalone logistic
   regression on those features reaches the same typical AUC as E1 and E2 in both
   surveys; every interval spans 0.
2. **Those features add nothing over duty cycle alone.** `LR_img` minus
   `duty_area32` is +0.010 on AO327 and −0.005 on GBNCC, both spanning 0.
3. **The CNN adds information on GBNCC once the features are known.** Hybrid minus
   its features-only twin is +0.050 [+0.013, +0.094] for E1 and +0.051
   [+0.022, +0.087] for E2. This is the first pre-specified contrast in the project
   where the CNN adds measurable ranking value over physical features. It is still
   exploratory, and part of it may come from array shape (see caveats).
4. **DM features add a lot on GBNCC (+0.075 to +0.098), but that is expected from
   the DM < 1 selection** and is not evidence. DM models were not eligible as the
   extension scorer.
5. **The pre-specified rule chose `hybrid_E2` as the extension v0 scorer.** It was
   the only eligible scorer family within 0.02 of the best on both surveys.

## Primary results: typical-detection AUC, pulsar vs RFI

| Scorer | AO327 T | GBNCC T | GBNCC W (within shape) | GBNCC FPR@90 |
|---|---|---|---|---|
| `duty_area32` (no fit) | 0.978 | 0.884 [0.828, 0.931] | 0.744 | 0.245 |
| `duty_native` | 0.967 | 0.858 | 0.720 | 0.326 |
| `duty_bilinear32` (EXP-009 input) | 0.969 | 0.791 | 0.760 | 0.462 |
| **`LR_img`** (7 features, standalone) | 0.988 | 0.878 [0.815, 0.932] | 0.797 | 0.327 |
| `RF_img` | 0.986 | 0.875 | 0.765 | 0.312 |
| `E1` (CNN, HTRU1 start) | 0.979 | 0.881 | 0.712 | 0.260 |
| `E2` (CNN, random start) | 0.981 | 0.884 | 0.752 | 0.226 |
| `C1` (row-shuffled control) | 0.978 | 0.918 | 0.714 | 0.159 |
| `features_val` (twin, fit on val fold) | 0.981 | 0.864 | 0.795 | 0.384 |
| **`hybrid_E2`** | **0.994** | **0.916** [0.868, 0.955] | 0.831 | 0.164 |
| `hybrid_E1` | 0.987 | 0.914 | 0.828 | 0.209 |
| `LR_img_dm` (confounded) | 0.982 | 0.954 | 0.910 | 0.080 |
| `RF_img_dm` (confounded) | 0.982 | 0.972 | 0.901 | 0.031 |
| `period_dm` / `all_metadata` forests | 0.991 / 0.990 | 0.994 / 0.989 | — | 0.000 |

All intervals, one-detection AUCs, source-level PR-AUC, the other populations and the
row-level pulsar-vs-rest AUCs are in `outputs/exp011/main/report.md`. Row level
(pulsar vs rest, ROC-AUC): GBNCC `LR_img` 0.915, E1 0.908, `hybrid_E2` 0.944;
AO327 0.973, 0.990, 0.992.

## Pre-specified contrasts (typical AUC)

| Contrast | AO327 | GBNCC |
|---|---|---|
| E1 − `LR_img` | −0.009 [−0.053, +0.029] | +0.002 [−0.068, +0.070] |
| E2 − `LR_img` | −0.006 [−0.042, +0.030] | +0.005 [−0.062, +0.072] |
| E1 − `RF_img` | −0.007 [−0.045, +0.026] | +0.006 [−0.065, +0.076] |
| E2 − `RF_img` | −0.005 [−0.041, +0.035] | +0.009 [−0.055, +0.074] |
| `LR_img` − `duty_area32` | +0.010 [−0.001, +0.032] | −0.005 [−0.028, +0.015] |
| `RF_img` − `duty_area32` | +0.008 [−0.002, +0.033] | −0.009 [−0.035, +0.016] |
| `hybrid_E1` − `features_val` | +0.006 [−0.018, +0.036] | **+0.050 [+0.013, +0.094]** |
| `hybrid_E2` − `features_val` | +0.013 [−0.001, +0.042] | **+0.051 [+0.022, +0.087]** |
| `LR_img_dm` − `LR_img` (confounded) | −0.005 [−0.021, +0.003] | +0.075 [+0.040, +0.115] |
| `RF_img_dm` − `RF_img` (confounded) | −0.004 [−0.020, +0.005] | +0.098 [+0.055, +0.147] |

## Why the image features stop at duty cycle on GBNCC

Median feature values by class (aggregate):

| | Duty (`area32`) | FvP coherence | FvP coverage | TvP coherence | Profile S/N |
|---|---|---|---|---|---|
| AO327 pulsar | 0.06 | 0.95 | 1.00 | 0.83 | 1.38 |
| AO327 RFI | 0.47 | 0.59 | 0.88 | 0.83 | 0.76 |
| GBNCC pulsar | 0.19 | 0.83 | 1.00 | 0.80 | 1.02 |
| GBNCC RFI | 0.44 | **0.87** | **1.00** | 0.77 | 0.78 |

- GBNCC RFI (mains-like, 10–50 ms periods) is **broadband and steady**, just like a
  pulsar. Frequency and time coherence therefore cannot separate the two. Only pulse
  width (duty) does, apart from DM.
- AO327 RFI is less coherent across frequency, so there the extra features add a
  little (`LR_img` 0.988 vs duty 0.978; not significant).
- The interference type that the coherence features target is largely missing from
  GBNCC. This is a dataset limitation, not evidence that the features are useless.

## Caveats on the hybrid gain

- **Shape.** EXP-010 showed the CNN input encodes native array shape, and all GBNCC
  RFI share one shape. On within-shape pairs the hybrid's gain is smaller: W 0.831
  vs 0.795, +0.036, with intervals spanning roughly ±0.2 because only 6 sources
  share the RFI shape. So part of the +0.05 could be shape rather than morphology.
- **Reused data.** These rows were used by EXP-009 and EXP-010, and the features
  were chosen knowing those results.
- **Fit on less data.** The hybrids and their twin are fit on one validation fold,
  so `features_val` (0.864) is below `LR_img` (0.878, fit on three folds). The fair
  comparison is hybrid vs twin, which is what the contrast uses. Hybrid minus
  `LR_img` (+0.038) was not pre-specified.
- **AO327 is at its ceiling** (≥ 0.98 for nearly everything), so it cannot rank
  scorers.

## Extension v0 scorer (pre-specified rule)

| | AO327 T | GBNCC T | Within 0.02 of best on both? |
|---|---|---|---|
| Best eligible (`hybrid_E2`) | 0.994 | 0.916 | — |
| `duty_area32` | 0.978 | 0.884 | No (GBNCC −0.032) |
| `LR_img` | 0.988 | 0.878 | No (GBNCC −0.038) |
| `RF_img` | 0.986 | 0.875 | No |
| `E2` / `E1` | 0.981 / 0.979 | 0.884 / 0.881 | No |
| `hybrid_E2` / `hybrid_E1` | 0.994 / 0.987 | 0.916 / 0.914 | Yes / Yes |

**Chosen: `hybrid_E2`.** That is the E2 CNN (random start, bilinear input) plus the
seven image features and a survey indicator, combined by logistic regression.

As the protocol specifies, `v0_scorer.json` records the choice only. A deployable
hybrid needs one final E2 model and one stacker, and producing them is extension
work.

## What this means

**Supported (exploratory)**
- On this data, a CNN alone is no better than a single well-computed statistic
  (duty on `area32`) or a 7-feature logistic regression.
- The CNN's value appears only in combination with the features, on GBNCC.

**Not supported**
- Any generalization claim.
- That the hybrid gain is morphology rather than shape.
- That DM features generalize.

**For the extension**
- The seven features are needed in every option. They are the explanation layer
  shown to reviewers and the input to the hybrid, and they are cheap to compute in
  JavaScript.
- The CNN is about 1 MB and can run in the browser through ONNX Runtime Web.
- Training a final `hybrid_E2` for deployment is one well-defined step: E2 on
  training folds, stacker on a held-out fold.
- Every result shown to users must carry the caveats above until a new-data test
  confirms it.

## Limitations

- The rows were reused from EXP-009/010, and the features were designed knowing
  those results.
- Noise comes from one night per survey, so noise results are provisional.
- GBNCC RFI is one interference family, selected by DM < 1.
- The 9 label-uncertain rows are still unreviewed. They were excluded from fitting
  and included in scoring.
- No multiplicity adjustment across the ten contrasts.
