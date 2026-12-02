# EXP-012 — Frozen candidate models

| Field | Value |
|---|---|
| `status` | **Frozen.** Parameters, preprocessing, features, configurations and provenance are fixed. No EXP-012 data exists. |
| `date` | 2026-12-01 |
| `branch` | `exp012-plan`, from `exp015-program` at `26022ac` |
| `decided by` | Project owner, after reading the EXP-015 consolidated report |
| `freeze code` | `e077b23` (`scripts/freeze_exp012_candidates.py`, `src/exp012/frozen.py`) |
| `manifest` | `outputs/exp012/frozen/manifest.json` (sha256 `506dae57…19f4`) |
| `verification` | `outputs/exp012/frozen/verification.{json,md}`: **all checks pass** |
| `parameter files` | `outputs/exp012/frozen/artifacts/` (git-ignored: fitted on PSC data, see DATA_USE.md; read-only on disk) |

## How this relates to EXP-015 (unchanged)

EXP-015's pre-specified rule found no qualifying candidate and returned its fallback,
**`twin_v2`, flagged**. That result stands as recorded in `experiments/exp015_results.md`.
Neither the rule nor its criteria are changed.

Freezing these four candidates is a separate, later decision by the owner. It was
made after seeing EXP-015's results, so it is not a pre-specified outcome. EXP-012
exists to choose among them, and to confirm the choice, on data none of them has seen.

## The four candidates

| Candidate | Role | CNN | CNN input | Features | Survey input | Stacker |
|---|---|---|---|---|---|---|
| `hybrid_E2` | Reference: deployed in the Milestone 3 extension | EXP-009 E2: ThreeClassCNN (268k parameters), random init | bilinear 32×32, per-channel min-max (`arrays_to_tensor`) | v1 (7) | yes | 3-class LR, C = 1 |
| `hybrid_robust_pcnn64_v1` | Candidate: most invariant hybrid | EXP-015 `robust_pcnn64`: PhaseCNN (24k parameters), phase/frequency/mask augmentation | area 64×64, robust per-row normalization | v1 (7) | yes | 3-class LR, C = 1 |
| `hybrid_area_rownorm_v1` | Candidate: best GBNCC test T among A1+A3 passers | EXP-015 `area_rownorm`: ThreeClassCNN-shaped baseline | area 32×32, robust per-row normalization | v1 (7) | yes | 3-class LR, C = 1 |
| `LR_v2` | Candidate: features only, no CNN | none | none | v2 (7) | no | 3-class LR, C tuned |

**Feature sets:**
- **v1** (`src/psc_features.py`, `IMAGE_FEATURES`): `duty_native`, `duty_area32`,
  `profile_snr`, `fvp_coherence`, `fvp_coverage`, `tvp_coherence`,
  `tvp_persistence`.
- **v2** (`src/psc_features_v2.py`, `NEW_FEATURES`): `duty_interp`, `onpulse_snr`,
  `onpulse_width`, `band_coverage`, `band_max_frac`, `time_persistence`,
  `time_max_frac`.

**Stacker input order:** `[cnn_pulsar_log_odds, features…, survey_gbncc]`. LR_v2 uses
the features alone.
- The survey indicator is 0 for AO327 and 1 for GBNCC. Any other survey is refused.
- The CNN's pulsar log-odds is `logit_pulsar − logaddexp(logit_rfi, logit_noise)`.

**Output:** three-class log-probabilities over (known_pulsar, rfi, noise), and the
pulsar log-odds. These are **uncalibrated priority scores, not probabilities.**

## What exactly is frozen

**Instances.** Each candidate is frozen as 15 instances, one per EXP-009 assignment
and fold (`a0_f0` … `a2_f4`).
- **Instance `a<a>_f<k>`:** trained on three folds, with fold k+1 used for epoch
  choice and stacker fitting (or for choosing C for LR_v2). Fold k was its test fold.
- **The primary instance is `a0_f0`.** EXP-012's decisions use it alone. It is the
  instance the extension already deploys for `hybrid_E2`, so the four are directly
  comparable.
- **The other 14 instances** are kept only to show how much results vary with
  training. They play no part in any EXP-012 decision.

**Each instance directory contains:**

| File | Content |
|---|---|
| `cnn.pt` | Byte-identical copy of the training run's `best.pt`. Its source path and sha256 are in `config.json`. |
| `stacker.json` | Scaler mean and scale, coefficients, intercepts, class order, C, rows fitted, and what it was fitted on. |
| `config.json` | Candidate, instance, folds, feature names, survey coding. For CNNs also: spec, architecture, augmentation, training seed, best epoch, validation accuracy, training commit, torch version. |

**`manifest.json` records:**
- the sha256 of every file above, 60 instances in all;
- the code commit;
- the environment (Python, numpy, torch 2.13.0, scikit-learn 1.9.0, onnxruntime
  1.31.1);
- the hashes of the data manifest, identity table and folds.

**Code is frozen too.** The sha256 of 13 files is recorded:
- preprocessing: `psc_preprocessing`, `psc_resampling`, `exp015/preprocess`;
- features: `psc_features`, `psc_features_v2` and their helpers;
- architectures: `three_class_head`, `baseline_cnn`, `exp015/models`;
- the scorer itself: `src/exp012/frozen.py`, `src/hybrid_e2.py`.

**What the loader enforces.** `FrozenCandidate` refuses to load if any parameter file
or any of those code files differs from the manifest. A changed definition is a
different model, and would need a new freeze and a new record.

## Provenance (primary instance a0_f0)

| Candidate | CNN source | CNN training | Stacker / LR fit |
|---|---|---|---|
| `hybrid_E2` | `outputs/exp009/runs/E2_a0_f0_s42/best.pt` (`2fcacaea…`) | EXP-009 recipe, seed 42, best epoch 26 | fold 1, 528 rows, C = 1; **identical (0.0 difference) to `extension/models/hybrid_e2/stacker.json`** |
| `hybrid_robust_pcnn64_v1` | `outputs/exp015/runs/robust_pcnn64_a0_f0/best.pt` (`3df710ae…`) | commit `2a1e5ac`, seed 42, best epoch 34, val acc 0.943 | fold 1, C = 1 |
| `hybrid_area_rownorm_v1` | `outputs/exp015/runs/area_rownorm_a0_f0/best.pt` | commit `2a1e5ac`, seed 42, best epoch 35, val acc 0.936 | fold 1, C = 1 |
| `LR_v2` | — | — | training folds 2–4 (1,688 rows); C chosen by validation log-loss on fold 1 |

**Stacker inputs.** Each hybrid stacker was fitted on the CNN's *stored* validation
logits (`scores.csv`, 6 decimals), exactly as EXP-011/015 did. The frozen scorer
recomputes CNN logits from the checkpoint, and the differences are at most
5.2 × 10⁻⁶. Every training uses the EXP-009 recipe:
- Adam, lr 1e-3, batch 32, 40 epochs;
- class-weighted cross-entropy;
- epoch chosen by validation accuracy;
- uncertain rows excluded.

**Noted, not changed.** LR_v2's tuned C varies widely across folds:
- assignment 0, folds 0–4: 100, 0.1, 0.1, 100, 10;
- the primary instance uses C = 100.

The features are standardized and the fits are stable. Even so, EXP-012 should report
how much LR_v2 varies across its instances.

## Verification (from the frozen files alone)

| Check | Result |
|---|---|
| v1 and v2 features recomputed from raw arrays by the frozen code, vs the EXP-015 cache | 0.0 (identical) |
| All 60 instances, own test fold, vs EXP-015 test-fold scores | worst 5.2 × 10⁻⁶ (tolerance 1e-4) |
| LR_v2 vs stored EXP-015 test scores | 3.6 × 10⁻¹⁵ |
| hybrid_E2 vs stored EXP-011 test scores | 3.7 × 10⁻⁶ |
| hybrid_E2 a0_f0 stacker vs the extension's `stacker.json` | 0.0 |
| hybrid_E2 a0_f0 (PyTorch) vs the deployed ONNX scorer, all 2,746 payloads | 4.3 × 10⁻⁶ |
| EXP-015 published test T/W/X, recomputed from frozen scores (all candidates, both surveys) | 0.0 difference |

So the frozen files are the models whose EXP-015 results were reported.

**EXP-015 test-fold T (for reference only, not independent evidence):**

| Candidate | AO327 | GBNCC |
|---|---|---|
| `hybrid_E2` | 0.994 | 0.916 |
| `hybrid_robust_pcnn64_v1` | 0.990 | 0.916 |
| `hybrid_area_rownorm_v1` | 0.989 | 0.928 |
| `LR_v2` | 0.983 | 0.913 |

## Using the frozen models

```python
from src.exp012.frozen import FrozenCandidate
cand = FrozenCandidate("LR_v2")                    # primary instance a0_f0, hash-checked
out = cand.score([(fvp, tvp)], ["gbncc"])          # raw PSC arrays, survey per item
out["pulsar_log_odds"], out["log_proba"]
```

**Scope:** AO327 (327 MHz) and GBNCC (GBT 350 MHz) only. GBT 820 and other
configurations are outside it, as in the extension's coverage policy.

**Reproducing the freeze:**

```bash
python scripts/freeze_exp012_candidates.py
```

This refuses to overwrite, and needs the git-ignored EXP-009/015 run directories.

## Protection

- **Untouched:** the deployed extension and its model files (sha256 recorded in
  `verification.json`), EXP-009 to EXP-015 outputs, and protected files.
- **EXP-009 protection check:** `scripts/verify_exp009_protected.py` passes.
- **Durability:** the parameter files are local only, as DATA_USE.md requires.
  - **Backup made 2026-12-01:** `~/Backups/htru1-psc-pulsar-ranking/exp012_frozen_2026-12-01/`.
    It holds 169 files (the artifacts plus the manifest and verification files).
    Archive sha256 `70084ff3…a8c2`; per-file `SHA256SUMS` and a restore `README.txt`
    are alongside it.
  - **Restore-checked:** the checksums match, and all 60 instances load from the
    extracted copy.
  - The archive is restricted, like the EXP-009 backup next to it. It must not be
    uploaded.
