# EXP-011 — Physical-feature baselines vs the CNN (protocol)

Frozen before any EXP-011 code is written or run. It asks whether a few interpretable
features, measured on the native arrays, rank PSC pulsars above RFI as well as the
EXP-009 CNNs. It also asks whether the CNN adds anything once those features are
known, and it picks the scorer for the first version of the PSC extension. No CNN is
trained.

| Field | Value |
|---|---|
| `experiment_id` | `EXP-011` |
| `status` | Protocol frozen; no EXP-011 result computed |
| `date` | 2026-11-22 |
| `branch` | `exp010-geometry-audit` (continues EXP-010), after `10ffc70` |
| `manifest / identity / folds` | As in EXP-009/010: `273379bd…` / `e225cc64…` / `ef4681d2…`, assignments 0–2 |
| `CNN scores` | Stored EXP-009 test and validation scores, runs E1, E2, E3, C1 (bilinear input, as trained) |
| `outputs` | `outputs/exp011/<name>/` only; per-candidate rows in git-ignored `rows/` |

## Status of the evidence

**Exploratory.** These rows were used by EXP-009 and EXP-010. Features were chosen
with knowledge of the earlier results: duty cycle is strong, DM is confounded, and
blank rows are an AO327 shortcut. The output is a **frozen candidate** for a later
test on new, independent data. It is not a validated model.

## Features

Every feature is computed from one candidate's JSON alone, using rules simple enough
to re-implement in a browser.

**Image block (7 features), from `FvP` and `TvP`**

| Feature | Definition | Why |
|---|---|---|
| `duty_native` | Share of phase bins above half maximum of `FvP.mean(0)`, at native resolution (EXP-009 definition) | Pulsars are narrow in phase |
| `duty_area32` | The same on the `area32` FvP channel (EXP-010 definition) | Less noisy; the best single statistic in EXP-010 |
| `profile_snr` | `log10(1 + max(0, (peak − median_off) / (1.4826 · MAD_off)))` on `FvP.mean(0)`, where off-pulse bins are those at or below half maximum | Signal strength from the image itself, not from PRESTO's sigma |
| `fvp_coherence` | Median leave-one-out Pearson correlation between each row and the mean of the other rows, on the non-blank FvP rows area-resampled to 8 rows × 32 phase bins | A real pulsar is in phase across frequency |
| `fvp_coverage` | Share of those 8 rows with leave-one-out correlation > 0.3 | Broadband (pulsar) vs narrowband (much RFI) |
| `tvp_coherence` | As `fvp_coherence`, on TvP | A real pulsar persists in phase over time |
| `tvp_persistence` | As `fvp_coverage`, on TvP | Steady (pulsar) vs bursty (much RFI) |

The coherence features use a fixed 8 × 32 area-resampled grid. At native resolution,
a row's noise depends on how many subbands or subints the survey used, which would
let array shape leak into the feature (EXP-010). Blank (constant) rows are removed
first. Fewer than 2 non-blank rows gives 0.

**DM block (3 features), confounded and reported separately**

| Feature | Definition |
|---|---|
| `log_bestdm` | `log10(1 + meta.bestdm)` |
| `dmc_peak_fraction` | Position of the `DMc` maximum within the searched range, 0 = lowest DM tried |
| `dmc_low_contrast` | `(max − DMc[0]) / (max − min)`, how much the best DM beats the lowest one tried; 0 if flat |

GBNCC RFI was selected by DM < 1, and the search range differs by class (audit,
2026-11-22). DM models are reported but **cannot be chosen** for the extension on
this data.

**Excluded on purpose**

- Array shape, which is an acquisition artifact (EXP-010).
- Blank-row fraction: 90% of AO327 RFI vs 0.4% of pulsars, a masking shortcut.
- PRESTO sigma, chi², period, telescope, backend, sampling time. These are metadata,
  and EXP-009 showed they measure confounding.

## Scorers

| Name | What | Fitting |
|---|---|---|
| `duty_area32`, `duty_native`, `duty_bilinear32` | Single statistics, negated | None |
| `LR_img` | Standalone logistic regression, three classes, on the 7 image features | Per fold, below |
| `RF_img` | Random forest on the 7 image features | Per fold, below |
| `LR_img_dm`, `RF_img_dm` | The same on image + DM features | Per fold |
| `E1`, `E2`, `E3`, `C1` | Stored EXP-009 CNN scores | Already done |
| `hybrid_E1`, `hybrid_E2` | Logistic regression on [CNN log-odds, 7 image features, survey indicator] | On that run's validation rows |
| `features_val` | Logistic regression on [7 image features, survey indicator] | On the same validation rows; the fair comparator for the hybrids |
| `period_dm`, `all_metadata`, `geometry_acquisition` | EXP-009 forests | Context only (confounding) |

`LR_img` is a **standalone classifier**. It differs from the EXP-009 Claim C logistic
stacking, which combined a CNN score with one baseline feature. Only the `hybrid_*`
rows correspond to stacking.

**Per-fold fitting**

- Splits are identical to EXP-009: test fold k, validation fold k+1, training on the
  other three. Label-uncertain rows are excluded from fitting and tuning but scored.
- Sample weights are identical to the EXP-009 forests (`balanced_weights`): each
  source, RFI night or noise observation counts once, then classes are balanced.
- `LR`: `StandardScaler` then `LogisticRegression` (lbfgs, `max_iter=5000`). C is
  chosen from {0.01, 0.1, 1, 10, 100} by weighted validation log-loss, then refit on
  the training rows.
- `RF`: `fit_forest` from `scripts/run_exp009_baselines.py`, unchanged (leaf size
  from {1, 2, 5, 10, 25} by validation log-loss, 300 trees, `random_state=0`).
- Hybrids and `features_val`: C = 1, fit on the run's non-uncertain validation rows,
  applied to its test rows. No tuning, since there is no further held-out split.
- **Ranking score.** For three-class logistic models, pulsar log-odds:
  `log P(pulsar) − log(P(rfi) + P(noise))`. For forests, `P(pulsar)`.

## Metrics

Following EXP-009, per source.

- Typical-detection AUC (T), FPR at 90% of sources, one-random and
  one-strongest-detection AUC.
- Within-shape AUC (W, EXP-010 definition), which EXP-010 requires for later models.
- Source-level PR-AUC: source medians against negative rows.
- Row-level binary-collapsed pulsar-vs-rest ROC-AUC and PR-AUC per survey, for
  comparability with EXP-001 to EXP-003.

Populations:
- Primary: AO327 pulsar vs RFI, and GBNCC pulsar vs RFI.
- Also: all negatives; noise (provisional); GBNCC fundamental detections.

Each statistic is computed per assignment and averaged. The bootstrap uses 2,000
paired draws over sources, RFI nights and noise observations, seed 11011, at 95%,
with the EXP-009 between-assignment widening.

## Pre-specified contrasts

All on T, for AO327 RFI and GBNCC RFI.

1. **Does the CNN beat the features?** `E1 − LR_img`, `E2 − LR_img`, `E1 − RF_img`,
   `E2 − RF_img`.
2. **Do several features beat one?** `LR_img − duty_area32`, `RF_img − duty_area32`.
3. **Does the CNN add to the features?** `hybrid_E1 − features_val`,
   `hybrid_E2 − features_val`.
4. **DM, confounded and descriptive only.** `LR_img_dm − LR_img`,
   `RF_img_dm − RF_img`.

Reading:
- An interval entirely above 0 counts as "better".
- Entirely below 0 counts as "worse".
- An interval spanning 0 counts as "no difference shown".

## Choosing the extension v0 scorer

- **Eligible:** `duty_area32`, `LR_img`, `RF_img`, `E1`, `E2`, `hybrid_E1`,
  `hybrid_E2`. Not DM models, metadata, `E3` or `C1`.
- **Simplicity order:** `duty_area32` < `LR_img` < `RF_img` < `E2` < `E1` <
  `hybrid_E2` < `hybrid_E1`. E2 comes before E1 because it does not depend on the
  HTRU1 checkpoint.
- **Rule:** choose the simplest eligible scorer whose T is within 0.02 of the best
  eligible T on **both** AO327 RFI and GBNCC RFI. The 0.02 margin is smaller than
  every interval EXP-009 reported, so "within 0.02" means "not distinguishable from
  the best here".

**Freezing the chosen scorer**

- If it is `LR_img`, refit it on all non-uncertain rows, with C equal to the value
  chosen most often across the 15 folds (ties go to the smaller C). Write it to
  `outputs/exp011/<name>/v0_scorer.json`: the feature definitions version, scaler
  means and scales, coefficients, intercepts, class order and C.
- If it is `duty_area32`, write its definition only. There is nothing to fit.
- If it is `RF_img`, write the forest, refit the same way.
- If it is a CNN or a hybrid, record the choice. Export to ONNX is left to the
  extension work.

The file contains no candidate data. It is the frozen v0 that a future new-data test
evaluates without refitting.

## Protection

- New files only:
  - `src/psc_features.py`
  - `scripts/run_exp011_feature_baselines.py`
  - `tests/test_exp011_feature_baselines.py`
  - `outputs/exp011/` (with a `.gitignore` for `*/rows/`)
- `verify_exp009_protected.py` runs before and after. `git status` must show no
  change under `outputs/exp009/` or `outputs/exp010/`.
- The script refuses uncommitted code under `src/` or `scripts/`, refuses to
  overwrite, and checks fold, identity and manifest hashes.

## Cost

Local CPU, minutes. Tillicum is not needed.

## Amendments

None.
