# EXP-015 — Coordinated program: artifact-robust CNN, pulse-specific features, data quality (protocol)

Frozen before any EXP-015 model is trained or evaluated.

**Goal.** One coordinated program over three tracks, with screening on development
data, a thorough second stage, and a pre-specified rule for recommending the next
model. The deployed hybrid_E2 and the Milestone 3 extension are not changed.

| Field | Value |
|---|---|
| `experiment_id` | `EXP-015` |
| `status` | Protocol frozen; no EXP-015 result computed |
| `date` | 2026-12-01 |
| `branch` | `exp015-program`, from `exp014-features-rerun` at `8cfe72a` |
| `data` | `psc_eval_multisurvey.csv` (2,746 rows), `source_identity_v1.csv`, `folds_v1.json` (assignments 0–2), cached PSC JSON |
| `baselines` | EXP-014 `features_val` (the comparison baseline), EXP-011 `LR_img`, EXP-009 E2 (= the deployed CNN's recipe), deployed hybrid_E2 |
| `outputs` | `outputs/exp015/`; caches, run directories and per-candidate rows are git-ignored |

## Evidence boundaries

- **All exploratory.** Every row was used by EXP-009–014. Nothing here is
  independent validation. **EXP-012 (new, independent data) does not exist yet and
  is not touched.**
- **Selection uses development data only:**
  - **Validation-fold predictions.** Each run's validation fold k+1. Pooled over the
    five folds of an assignment, every row is predicted once by a model that did not
    train on it.
  - **The development benchmark.** The EXP-013 procedure (same conditions, seeds and
    edits) on the **validation fold** of assignment 0 / test fold 0: fold 1,
    non-uncertain rows. Models scored there are the assignment-0 / fold-0 runs, which
    used fold 1 only to choose their epoch.
- **Reporting only, never selection:**
  - **Test folds** (out-of-fold over 3 assignments);
  - **The final benchmark.** EXP-013 exactly, on fold 0.
- **Stacked models** (hybrids, features fit on the validation fold) cannot be scored
  on the fold they were fit on. Their development predictions come from a **2-way
  cross-fit within the validation fold**: units (sources, RFI nights, noise
  observations) are split into two halves by a stable hash, each half is fit on the
  other, and the halves are combined.
- **What already shaped the design:** the EXP-013/014 results and the 2026-12-01
  audit. The protocol is written after them, by design.

## Track A — artifact-robust CNN

**Recipe:** the EXP-009 recipe for every configuration.
- Adam, lr 1e-3, batch 32, 40 epochs, class-weighted cross-entropy, epoch chosen by
  validation accuracy.
- Uncertain rows excluded from training and epoch selection.
- CPU with 4 threads; model seed 42 + 100·assignment + fold, the same seeds as
  EXP-009 E2.
- Splits come from `scripts/train_exp009.py` `split_rows`.

**Configurations,** each a named ablation. "base" is EXP-009 E2.

| Config | Input (resize, size, normalization, mask channels) | Augmentation | Architecture |
|---|---|---|---|
| `base` | bilinear, 32, min-max, no | none | ThreeClassCNN |
| `area` | **area**, 32, min-max, no | none | ThreeClassCNN |
| `rownorm` | bilinear, 32, **row-norm**, no | none | ThreeClassCNN |
| `area_rownorm` | area, 32, row-norm, no | none | ThreeClassCNN |
| `maskch` | area, 32, row-norm, **yes** | none | baseline (4 channels) |
| `aug_phase` | bilinear, 32, min-max, no | **phase** | ThreeClassCNN |
| `aug_freq` | bilinear, 32, min-max, no | **freq** | ThreeClassCNN |
| `aug_mask` | bilinear, 32, min-max, no | **mask** | ThreeClassCNN |
| `aug_all` | bilinear, 32, min-max, no | phase + freq + mask | ThreeClassCNN |
| `res64` | area, **64**, min-max, no | none | baseline (64 input) |
| `pcnn` | bilinear, 32, min-max, no | none | **PhaseCNN** |
| `robust` | area, 32, row-norm, no | phase + freq + mask | ThreeClassCNN |
| `robust_pcnn` | area, 32, row-norm, no | phase + freq + mask | PhaseCNN |
| `robust_pcnn64` | area, 64, row-norm, no | phase + freq + mask | PhaseCNN |
| `robust_pcnn_mask` | area, 32, row-norm, yes | phase + freq + mask | PhaseCNN |

The definitions are in `src/exp015/` (`preprocess.py`, `augment.py`, `models.py`):
- **row-norm:** robust per-row (median, 1.4826·MAD) normalization before resizing,
  blank rows set to neutral, clipped at [−4, 12]σ, mapped to [0, 1].
- **Mask channels:** each output row's blank fraction.
- **Augmentation:**
  - phase: a random roll of every channel;
  - freq: FvP row reversal with probability 0.5;
  - mask: with probability 0.5 each, a random contiguous FvP row block and 25–50% of
    TvP rows are blanked, in every class.
- **PhaseCNN:** circular padding along phase, three conv blocks, global mean and max
  pooling, about 24k parameters.

**Base gate.** `base` is not retrained for its metrics; EXP-009's stored E2 runs and
checkpoints are used. One retrained run (assignment 0, fold 0) must reproduce EXP-009
E2's stored validation and test logits to within 1e-3. If not, the reason is
recorded and every comparison stays within EXP-015's own runs.

**Screening stage.** Every configuration except `base`, on assignment 0, folds 0–4.

**Screening metrics:**
- `dev_T`: EXP-009 typical-detection AUC, pulsar vs RFI, per survey, on pooled
  validation predictions of the CNN's pulsar log-odds.
- **Development benchmark** on the fold-0 run:
  - A1: S/N₉₀ ≤ 8 on noise backgrounds, w 0.05, both surveys;
  - A3: phase roll and frequency reversal each have at most 10% of candidates
    shifting more than 10 points, both surveys;
  - B: broadband − bursty at S/N 12 on noise backgrounds, lower bound > 0, both
    surveys (the burst preference found in EXP-013/014).

**Track A selection rule:**
1. **Eligible:** `dev_T` ≥ base `dev_T` − 0.02 in both surveys.
2. **Rank eligible configurations** by the number of A1, A3, B criteria met, then by
   mean `dev_T`.
3. **Take the top three** to the thorough stage. With fewer than three eligible, take
   all that are eligible. With none eligible, take the top three by the same ranking
   and flag the selection.

## Track B — pulse-specific features

**Feature sets:**
- `v1`: the 7 EXP-011 image features, unchanged.
- `v2`: the 7 new features in `src/psc_features_v2.py`: `duty_interp`,
  `onpulse_snr`, `onpulse_width`, `band_coverage`, `band_max_frac`,
  `time_persistence`, `time_max_frac`.
- `v1v2`: all 14.

**Models:**
- `LR_<set>`: EXP-011 `LR_img` procedure (training folds, C chosen on the validation
  fold).
- `twin_<set>`: EXP-011 `features_val` procedure (validation fold, C = 1, survey
  indicator added). It is the features-only twin used to compare with hybrids.

Both run for all assignments and folds; no CNN is involved.

**Screening metrics:**
- `dev_T` from the LR models' pooled validation predictions, averaged over
  assignments;
- the development benchmark (A1, A3, B) on the assignment-0 / fold-0 LR model.

**Track B selection rule:**
1. **Eligible:** `dev_T` ≥ `LR_v1` − 0.02 in both surveys.
2. **Rank** by criteria met, then mean `dev_T`.
3. **The top set is the selected feature set** `F*`. `v1` stays a baseline either way.

## Thorough stage

- **Train** the selected Track A configurations on assignments 1 and 2 (10 runs
  each).
- **For each configuration and run, build:**
  - CNN-only;
  - `hybrid_v1` (stacker on [CNN log-odds, v1, survey], as hybrid_E2);
  - `hybrid_F*` (with `F*` in place of v1, when `F*` ≠ v1).
- **Stackers** are fit on the run's validation fold (C = 1, unit-balanced weights),
  with cross-fit development predictions.

## Recommending the next model (development data only)

**Candidates:**
- `twin_v1` (= `features_val`);
- `twin_F*`, `LR_F*`;
- each thorough-stage CNN-only;
- each thorough-stage hybrid.

**Development T:**
- pooled validation predictions over the three assignments (cross-fit for stacked
  models), pulsar vs RFI, per survey;
- for hybrid_E2 itself, cross-fit stacker predictions from EXP-009 E2 validation
  logits.

**Development benchmark:** on the fold-0 artifacts. For stacked models, the stacker
is fit on fold 1 rows **excluding** the benchmark backgrounds' own rows, so they are
never used to fit it.

**Rule:**
1. Take the best development T in each survey over all candidates.
2. **Recommend the simplest candidate** whose development T is within 0.02 of the
   best in **both** surveys **and** that meets **A1 and A3** on the development
   benchmark.
3. **Simplicity order:** features-only twin < features-only LR < hybrid < CNN-only.
   Within a type, fewer features or a smaller CNN come first.
4. **If none qualifies,** recommend `twin_F*`, or `twin_v1` if `F*` is v1, and flag
   it.

**Then report the recommended model,** with the baselines, on:
- test folds: EXP-009 metrics T/W/X, FPR@90, one-random, PR-AUC, and row-level
  pulsar-vs-rest;
- contrasts against `features_val`, hybrid_E2 and E2;
- the final EXP-013 benchmark on fold 0.

**The recommendation is a candidate for EXP-012 and changes nothing deployed.**
Changing the extension's model needs a separate decision after EXP-012.

## Track C — data quality (analysis; nothing is trained except one diagnostic forest)

1. **Class-linked artifacts,** per survey × class:
   - blank TvP rows, including the alternating pattern;
   - blank FvP rows;
   - pulse peak at the phase edge;
   - monotonic (ramp) profiles;
   - bandpass unevenness;
   - hot-row dominance;
   - array geometry.
2. **Artifact-only predictability.** An EXP-009-style forest on artifact descriptors
   alone (none of the pulse features), across folds. Test-fold T per survey measures
   how much class an artifact-only model can recover.
3. **RFI diversity:** period families, nights, morphology groups, and the effective
   number of families (exp of entropy).
4. **Class balance:** rows against independent units, by survey and class.
5. **Label reliability:**
   - grader count (`psc_count`) by class;
   - ATNF match quality;
   - harmonic and wrong-DM detections;
   - weak "known pulsars" (native profile S/N < 5);
   - the 9 uncertain rows.
6. **Data requirements.** How the bootstrap interval width of typical AUC shrinks
   with the number of independent sources, by subsampling. From that, the sources
   needed to resolve a 0.03 AUC difference.

## Compute and stopping

- **Estimate:** about 70 screening runs plus about 30 thorough runs. At 40–120 s each
  with 2 parallel workers × 4 threads, that is under 2 hours of wall time.
- **Stopping rule:** if wall time exceeds 4 hours, stop and report.

## Protection

- **Read-only:** EXP-009–014 outputs, the deployed artifacts and the extension.
- **New files only:**
  - `src/exp015/`
  - `src/psc_features_v2.py`
  - `scripts/run_exp015.py`
  - tests
  - `experiments/exp015_*`
- **Run hygiene.** `verify_exp009_protected.py` runs before and after each stage.
  Runs refuse uncommitted code and never overwrite a completed run.

## Amendments

**2026-12-01, before any EXP-015 model was trained or evaluated.**

1. **Development benchmark for stacked models.** The rule above ("stacker fit on
   fold 1 rows excluding the benchmark backgrounds' own rows") cannot work. The
   development benchmark's backgrounds are fold 1's noise and RFI rows, so excluding
   them would leave the stacker with no negatives.

   Instead, stacked models on the development benchmark use the two **cross-fit**
   stackers already defined for development predictions. Each benchmark item, and
   every injected or edited copy of it, is scored by the stacker fit on the other
   half of units, so no item is scored by a stacker that saw its own unit.
   `src/benchmark/injection.py` now passes extra per-item fields through unchanged
   to carry the half label. EXP-013/014 behaviour is identical.
