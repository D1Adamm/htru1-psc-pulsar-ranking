# EXP-010 — Image-shape shortcut audit, parts A and B (protocol)

Frozen before any EXP-010 code is written or run. It asks whether the CNN input
reveals each candidate's native array shape, and whether the EXP-009 checkpoints
rank pulsars above RFI partly by shape rather than by pulse morphology. **Nothing
is trained in parts A and B.** Part C, retraining on standardized inputs, needs a
separate protocol and the owner's approval.

| Field | Value |
|---|---|
| `experiment_id` | `EXP-010` (parts A and B) |
| `status` | Protocol frozen; no EXP-010 result computed |
| `date` | 2026-11-22 |
| `branch` | `exp010-geometry-audit`, from `main` at `54fb3d3` |
| `manifest` | `data/psc/psc_eval_multisurvey.csv`, 2,746 rows, sha256 `273379bd…` |
| `identity` | `data/psc/identity/source_identity_v1.csv`, sha256 `e225cc64…` |
| `folds` | `data/psc/folds/folds_v1.json`, sha256 `ef4681d2…`, assignments 0–2 |
| `checkpoints` | The 60 within-survey EXP-009 runs (E1, E2, E3, C1 × 5 folds × 3 assignments), read-only |
| `outputs` | `outputs/exp010/<name>/` only; the script refuses to overwrite |

## Status of the evidence

**Everything in EXP-010 is exploratory.** It reuses the 2,746 rows that EXP-009
already used three times. No result here supports a claim about generalization; it
can only shape the preprocessing and data collection used in a later frozen test on
new data.

### Looks taken before freezing

The 2026-11-22 repository audit already computed, on the current bilinear input:

- A linear probe, grouped by observation (not by these folds), recovering native
  phase bins, subints and subbands with accuracy 0.654, 0.710 and 0.932, against
  0.386, 0.300 and 0.717 for the majority class.
- Row-level AUCs on GBNCC pulsars sharing the RFI shape (6 sources, 22 rows) against
  GBNCC RFI: E1 0.687, E2 0.739, C1 0.731, native duty 0.759, compared with 0.931,
  0.929, 0.944 and 0.870 for pulsars of other shapes.
- That bilinear resizing to 32 bins without antialiasing ignores half of 128 rows,
  88% of 512 rows, and often misses a 2-bin pulse in 200 phase bins.

So the GBNCC part of B1 is **not blind**. Nothing has been computed on the
standardized input (`area32`), and nothing at the source level or for AO327.

## Definitions

**Geometry key.** `(subbands, subints, phase_bins)`, from the native `FvP` and `TvP`
shapes. Within one survey, pulsars and RFI share a key in these strata:

| Survey | Key | Pulsar rows (sources) | RFI rows |
|---|---|---|---|
| AO327 | (64, 16, 200) | 60 (9) | 451 |
| AO327 | (128, 24, 200) | 150 (23) | 78 |
| AO327 | (128, 48, 100) | 141 (23) | 1 |
| AO327 | (128, 6, 200) | 38 (2) | 8 |
| GBNCC | (128, 40, 50) | 22 (6) | 398 |

All GBNCC RFI rows share one key, so GBNCC within-shape results rest on 6 sources
and are read as descriptive only.

**Input pipelines.** Both start from the native arrays and end in a `(2, 32, 32)`
float32 tensor with the existing per-channel min-max normalization.

| Name | Resize | Notes |
|---|---|---|
| `bilinear32` | `arrays_to_tensor`, unchanged | What every EXP-009 model saw |
| `area32` | Exact area resampling to 32 × 32 | Each output bin is the overlap-weighted mean of the input bins it covers, so every input bin contributes; upsampling becomes piecewise-constant. Separable, deterministic, no library interpolation |

C1 inputs keep their control: rows are shuffled with the same per-candidate
generator used in training (`psc_controls.candidate_rng`), then passed through the
chosen pipeline.

`area32` cannot remove all shape information: arrays with fewer than 32 subints
must still be upsampled, and averaging different numbers of bins leaves different
noise levels. Part A measures how much remains rather than assuming it is gone.

## Part A — does the input reveal native shape?

**A1. Geometry table.** Rows per survey, class and geometry key. Descriptive.

**A2. Shape probe.** For each pipeline, a multinomial logistic regression
(`StandardScaler`, then `LogisticRegression(C=1.0, max_iter=2000)`, lbfgs) on the
2,048 flattened pixel values predicts:

- `phase_bins`, `subints` and `subbands`, each restricted to values with at least 20
  rows; rows with rarer values are left out of that probe;
- class-relevant binary targets: within GBNCC, key = (128, 40, 50); within AO327,
  key = (64, 16, 200).

Out-of-fold: test fold k, trained on the other four folds, for each of the three
assignments. No hyperparameter is tuned, so no validation fold is used. Metrics:
balanced accuracy for the multiclass targets (chance = 1/K), ROC-AUC for the binary
ones, averaged over assignments. **Excess** means balanced accuracy minus 1/K, or
AUC minus 0.5.

A linear probe is a lower bound on what a CNN can extract.

## Part B — do the existing checkpoints use shape?

Population: pulsar vs RFI within each survey, all pulsar rows including the 9
label-uncertain rows, as in EXP-009's primary analysis. RFI is the primary negative.

**Scores compared**

- CNN arms E1, E2, E3, C1: pulsar log-odds,
  `logit_pulsar - logaddexp(logit_rfi, logit_noise)`, per assignment.
  - On `bilinear32`, the stored EXP-009 test scores.
  - On `area32`, rescored by loading each run's `best.pt` (sha256 checked against
    its `metadata.json`) and scoring only that run's own test rows.
- Duty cycle (negated) on `bilinear32`, on `area32`, and at native resolution.
- EXP-009 forest baselines `geometry_acquisition` and `period_dm`, original inputs
  only, as context.

**Metrics**

- `T`: EXP-009 typical-detection AUC (each source's median row against all RFI rows).
- `W`, within-shape AUC: only pulsar–RFI pairs with the same geometry key. Pulsar
  units are a source's median score within that key; RFI units are rows. A score
  that knows only the key gets exactly 0.5.
- `X`, cross-shape AUC: only pairs whose keys differ, with the same units.
- FPR at 90% of sources, for `T` only, as a point estimate.

**Intervals.** A paired bootstrap over pulsar sources and RFI nights, 2,000 draws,
seed 10010. Each statistic is computed per assignment and averaged. Variance adds
`(1 + 1/3)` × the between-assignment variance, as in EXP-009. Intervals are 95%,
with no multiplicity adjustment, because every result is exploratory.

**Technical check.** Rescoring on `bilinear32` must reproduce every stored test
logit to within 1e-5 (they are stored to 6 decimals). Recomputed `T` for E1 must
match EXP-009 (GBNCC 0.881, AO327 0.979). If either fails, the run stops and nothing
is interpreted.

### B1. Shape reliance on the original input

For each arm and survey, the **shape penalty** is `G = X − W`. Native duty cycle
learns nothing, so its penalty measures how much harder within-shape pairs are
regardless of model, including the period-shape entanglement noted below.

- Contrast: `G(arm) − G(duty_native)`.
- Also reported: `W(arm) − W(duty_native)` and `W(E1) − W(C1)`.

**Shortcut evidence is "supported"** if, in at least one survey, the lower bound of
`G(arm) − G(duty_native)` is above 0 for both E1 and E2. Otherwise it is
"not shown". This rule does not drive the preprocessing decision. It decides only
whether part C is worth proposing.

### B2. Existing checkpoints on `area32`

Per arm and survey: `T`, `W` and `X` on `area32`, with
`ΔT`, `ΔW` and `ΔX` = `area32` − `bilinear32`.

These checkpoints were trained on bilinear textures, so `area32` is an unfamiliar
input. **A drop in `T` alone cannot be interpreted.** The pre-specified reading is
the differential `ΔX − ΔW`. If its upper bound is below 0, standardizing hurt
cross-shape pairs more than within-shape pairs, which is consistent with reliance on
shape texture. Otherwise it is uninformative.

Duty cycle involves no learning, so its change on `area32` measures information
preserved by the resize, free of that problem.

## Decision rules for preprocessing

These decide whether `area32` becomes the default input for the next trained
experiment (part C) and for frozen tests on new data. Existing EXP-009 records,
checkpoints and the frozen `arrays_to_tensor` are never changed.

- **R1, fingerprint reduced.** On `area32`, excess balanced accuracy is at most 50%
  of its `bilinear32` value for at least two of the three multiclass targets, and
  both binary key probes lose at least half their excess AUC.
- **R2, information preserved.** On GBNCC, duty on `area32` closes at least half
  the gap between duty on `bilinear32` and native duty:
  `(T_area32 − T_bilinear32) / (T_native − T_bilinear32) ≥ 0.5`.
  On AO327, duty on `area32` is no more than 0.01 below duty on `bilinear32`.

| R1 | R2 | Verdict |
|---|---|---|
| Met | Met | Adopt `area32` as the default for part C and new-data tests |
| Not met | Met | Adopt `area32` for information preservation. It does not remove the shape fingerprint, so later models must report `W`, and new data must be shape-matched across classes |
| Met | Not met | Adopt `area32` provisionally; report the information loss next to every result |
| Not met | Not met | Keep `bilinear32`; preprocessing does not change |

**Part C is proposed** (separately, for approval) if shortcut evidence is
"supported" or R1 is met.

## Known confound

prepfold sets the number of phase bins partly from the period, so the geometry key
and period are entangled. A pulsar sharing the RFI's key is also likely to have a
period nearer the RFI's. Within-shape pairs may therefore be genuinely harder for
any method. The duty-cycle reference is meant to absorb this, but only partly: duty
on few phase bins is itself coarser.

## Protection of EXP-009

- New code only: `src/datasets/psc_resampling.py`, `src/geometry_audit.py`,
  `scripts/run_exp010_geometry_audit.py`, `tests/test_exp010_geometry_audit.py`.
  No existing file is edited.
- EXP-009 run directories, baselines and reports are read, never written.
  Checkpoint hashes are checked against each run's metadata before loading.
- `python scripts/verify_exp009_protected.py` runs before and after, and
  `git status` must show no change under `outputs/exp009/`.
- The script refuses to run from uncommitted code under `src/` or `scripts/`.

## Data handling

`DATA_USE.md` says to add no new PSC-derived files to the repository until
publication permission is documented. Per-candidate outputs (rescored logits and
probe predictions, keyed by plot ID) go to `outputs/exp010/<name>/rows/`, which is
git-ignored. Only aggregate reports are candidates for committing.

## Cost

CPU only and local. Part A fits 2 × 5 × 15 logistic regressions; part B rescores 60
small checkpoints on about 550 rows each, then bootstraps. Expected well under an
hour. Tillicum is not needed.

## Amendments

None.
