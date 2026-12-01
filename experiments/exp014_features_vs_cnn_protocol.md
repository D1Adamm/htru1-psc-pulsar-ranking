# EXP-014 — What does the CNN add beyond physical features? (protocol)

Frozen before any EXP-014 code is written or run.

**Question.** Compare a frozen features-only model, the deployed CNN alone, and the
deployed hybrid_E2 on two things:
- EXP-009's source-level evaluation of real held-out candidates;
- EXP-013's injection–recovery and invariance benchmark.

The aim is to measure how much real predictive value the CNN adds, as opposed to
sensitivity to acquisition artifacts. **No model is trained, and the deployed model
and extension are not touched.**

| Field | Value |
|---|---|
| `experiment_id` | `EXP-014` |
| `status` | Protocol frozen; no EXP-014 result computed |
| `date` | 2026-12-01 |
| `branch` | `exp014-features-rerun`, from `exp013-injection-benchmark` at `32a6a03` |
| `inputs` | Deployed hybrid_E2 (ONNX sha256 `78b88d0f…` and stacker); EXP-011 per-row scores (local, `outputs/exp011/main/rows/`); EXP-009 folds and identities; cached PSC JSON |
| `outputs` | `outputs/exp014/<name>/`; per-candidate rows in a git-ignored `rows/` |

## Status of the evidence

- **Exploratory.** Every row was already used by EXP-009–013.
- **Already seen before freezing.** EXP-011 reported hybrid_E2 − features_val
  = +0.051 on GBNCC across folds. EXP-013 showed the CNN is artifact-sensitive.
- **What is new here:**
  - the within-shape / cross-shape split of the hybrid's gain over features;
  - the frozen features-only model on the EXP-013 benchmark;
  - the deployed pair's own fold, evaluated by source.

## Models

All are frozen and oriented so that higher means more pulsar-like.

| Name | What | Fitting (no new choices) |
|---|---|---|
| `features_val` | **The pre-specified features-only twin of the deployed hybrid.** Logistic regression on the 7 image features plus the survey indicator | Exactly as EXP-011's `features_val` for assignment 0, fold 0: C = 1, fit on validation fold 1's non-uncertain rows, unit-balanced weights. The deployed stacker was fit on the same rows |
| `features_train` | Larger features-only model (EXP-011 `LR_img`) on the 7 image features | Exactly as EXP-011 `LR_img` for assignment 0, fold 0: training folds 2–4, C chosen on fold 1 |
| `cnn` | The deployed E2 CNN's pulsar log-odds | Unchanged |
| `hybrid` | The deployed hybrid_E2 | Unchanged |
| `duty_native`, `duty_area32` | Single statistics, for reference | None |

**Reproduction gate.** Refit `features_val` and `features_train` must reproduce
EXP-011's stored `features_val_a0` and `LR_img_a0` scores on fold 0 to within 1e-5.
If not, the run stops. Their coefficients are written to the report as the frozen
models.

## Part A — real held-out candidates (EXP-009 methodology)

**A1. The deployed pair's own test fold** (assignment 0, fold 0):
- **Models:** `features_val`, `features_train`, `cnn`, `hybrid`, `duty_native`,
  `duty_area32`.
- **Populations:** AO327 and GBNCC pulsar vs RFI (primary); all negatives; noise
  (provisional). All pulsar rows are included, uncertain ones too, as in EXP-009.
- **Metrics:**
  - EXP-009 typical-detection AUC (T), FPR at 90% of sources, one-random and
    one-strongest AUC, source-level PR-AUC;
  - EXP-010 within-shape (W) and cross-shape (X) AUC;
  - row-level pulsar-vs-rest ROC-AUC and PR-AUC.
- **Intervals:** paired bootstrap over sources and RFI nights or noise
  observations, 2,000 draws, seed 14014, 95%.
- **Caveat:** this population is small (one fold, about 8–13 pulsar sources per
  survey), so intervals will be wide.

**A2. All folds (EXP-011 out-of-fold scores, 3 assignments × 5 folds):**
- **Models:**
  - `features_val` (EXP-011, the per-fold twin);
  - `LR_img`;
  - `E2` (per-fold CNNs);
  - `hybrid_E2` (per-fold).
- **Statistics:** T, W and X with the EXP-009 between-assignment widening, using the
  same bootstrap.
- **Pre-specified contrasts,** each on T, W and X, per survey (pulsar vs RFI):
  1. `hybrid_E2 − features_val`: what the CNN adds to the features
  2. `E2 − features_val`: CNN alone vs features alone
  3. `hybrid_E2 − LR_img`
- **Reading for the hybrid gain:**
  - A gain mainly in **X** (pairs whose array shapes differ), with W near 0, fits
    shape or acquisition cues.
  - A gain in **W** (same-shape pairs) is the stronger evidence of
    morphology-related value.
  - GBNCC W rests on 6 sources and stays descriptive.

## Part B — EXP-013 benchmark

The exact EXP-013 backgrounds, seeds, conditions and edits, with `features_val` and
`features_train` added as scorers.

**Reproduction gate.** The hybrid, CNN and duty scores must reproduce EXP-013's
stored per-row scores to within 1e-9. If not, the run stops.

**Metrics** are as in EXP-013: S/N₉₀, recovery AUC, physics ordering,
percentile-rank shifts, and acceptance A1–A3 for each scorer.

## Decision rule: does the CNN add meaningful value?

"Meaningful value" is **established** only if all three hold:

1. **Real data, morphology.** In A2, the lower bound of `hybrid_E2 − features_val`
   on **W** is above 0 in at least one survey.
2. **No sensitivity cost.** In Part B, hybrid S/N₉₀ (broadband, w 0.05, noise
   backgrounds) is at most `features_val`'s + 0.5 in both surveys.
3. **No added artifact reliance.** In Part B, for `phase_roll` and `freq_reverse` in
   each survey, the hybrid's fraction of candidates shifting more than 10 points is
   no more than `features_val`'s + 5 percentage points.

**Otherwise "not established".** In that case, report which parts failed. The
features-only model becomes the comparison baseline that any retrained CNN must
beat on both the real-data metrics and the benchmark.

This rule does not change the deployed model. Changing it would need its own
pre-specified decision.

## After the comparison

Write a pre-specification draft for the artifact-robust CNN experiment (audit item
2):
- arms: area resampling, robust per-row normalization, masking augmentation, phase
  augmentation, higher resolution;
- its baselines: the `features_val` / `features_train` results here;
- its success criteria: EXP-009 metrics plus EXP-013 A1–A3.

It is a proposal only; nothing is trained in EXP-014.

## Protection

- **New files only:**
  - `scripts/run_exp014_features_rerun.py`
  - `tests/test_exp014_features_rerun.py`
  - `experiments/exp014_*`
  - `outputs/exp014/`
- **Imports only.** EXP-011's and EXP-013's code is imported, not modified.
- **Run hygiene.** `verify_exp009_protected.py` runs before and after. The script
  refuses uncommitted code and refuses to overwrite.
- **Data handling.** Per-candidate rows stay local, per `DATA_USE.md`.

## Amendments

**2026-12-01, technical; made after the first run stopped on a report-serialization bug. Only the gate values had been printed; no EXP-014 result had been computed into a report or viewed.**

1. **Part B reproduction tolerance.** The protocol said hybrid, CNN and duty scores
   must reproduce EXP-013's stored per-row scores "to within 1e-9". EXP-013 stored
   them rounded to 6 decimals, so the best attainable agreement is about 5e-7. The
   gate uses 1e-5, the same tolerance as the features-only gates. The first run
   measured 5.0e-7.
