# Research-audit inventory: EXP-013, EXP-014, EXP-015

Audit date 2026-12-13. Branch inspected: `milestone5-model-selection` (clean tree); history checked on
`exp013-injection-benchmark`, `exp014-features-rerun`, `exp015-program` (all are ancestors of the
current branch). Nothing in the repository was modified; no model was trained; no script that writes
into `outputs/` was run.

- Recompute script: `research_audit/working_notes/recompute_exp013_015.py` (read-only; independent
  metric implementations; imports only the repo's record loader so night/observation keys match).
- Its full output: `research_audit/working_notes/recompute_exp013_015_output.txt`
  (**338 checks MATCH, 0 DIFF, 5 n/a context values**; runtime ~30 s, `.venv/bin/python`).

CLAUDE.md is out of date for this range (it stops at EXP-012); the experiment records under
`experiments/` and the reports under `outputs/exp01[3-5]/` were treated as primary.

---------------------------------------------------------------------------------------------------

## 0. Common data, folds and conventions (shared by all three experiments)

| Item | Value (verified) |
|---|---|
| Manifest | `data/psc/psc_eval_multisurvey.csv`, 2,746 rows, sha256 `273379bd…` (recorded in EXP-013 metadata and EXP-015 cache manifest) |
| Identity | `data/psc/identity/source_identity_v1.csv`, sha256 `e225cc64…` |
| Folds | `data/psc/folds/folds_v1.json`, sha256 `ef4681d2…`; 5 folds × 3 assignments; run k of an assignment: test fold k, validation fold (k+1) mod 5, training = other 3 folds |
| Class sizes (rows / independent units) | AO327 pulsar 500 / 42 sources; AO327 RFI 548 / 86 nights; AO327 noise 500 / **5 observations**; GBNCC pulsar 300 / 62 sources; GBNCC RFI 398 / 69 nights; GBNCC noise 500 / 19 observations (recomputed, exact) |
| Label-uncertain rows | 9 (excluded from training/epoch selection; pulsar rows incl. uncertain kept in EXP-009-style evaluation populations) |
| Primary metric | EXP-009 typical-detection AUC **T** = Mann–Whitney AUC of per-source median score vs all RFI rows of the survey; averaged over assignments. EXP-010 **W** (pairs with identical array shape (subbands, subints, phase bins)) and **X** (pairs with different shape), computed on source×shape units. Intervals: paired cluster bootstrap over sources and negative units, widened for between-assignment variance (`combined_interval`) |
| Score orientation | higher = more pulsar-like; CNN score = pulsar log-odds `logit_p − logaddexp(logit_rfi, logit_noise)`; LR/stacker score = `log P(pulsar) − log(P(rfi)+P(noise))` (3-class multinomial) |
| "Deployed" model at the time | hybrid_E2 (EXP-011 v0): ONNX CNN sha256 `78b88d0f…` (EXP-009 E2 recipe, assignment 0 / fold 0) + 3-class LR stacker on [CNN log-odds, 7 v1 image features, survey indicator], stacker fit on validation fold 1 (non-uncertain rows) |

Timeline (git, all 2026-12-01, PST): EXP-013 protocol `8f23f0f` 02:55 → code `d723811` 02:57 → results
`32a6a03` 03:01; EXP-014 protocol `24d0ad4` 03:04 → code `9c49c41` 03:08 → fix + amendment `e22bf85`
03:10 → results `8cfe72a` 03:14; EXP-015 protocol `65c71dc` 03:15 → runner + amendment `2a1e5ac` 03:21 →
gate/TrackB/TrackC `0642362` 03:28 → screening `8d6fb4a` 04:08 → runner fix `cda519f` 04:28 → results
`26022ac` 04:37. The whole EXP-013→015 program took ~1 h 45 min. Protocol-freeze-to-implementation gaps
of 2–6 minutes for 350–760-line runners mean "frozen before any code is written" is guaranteed only by
commit order, not by independent timing evidence. Protocol sha256 values stored in the EXP-013 and
EXP-014 reports match the files on disk (`7cdf3fc8…`, `2c356a25…`); EXP-015 reports do not record a
protocol hash (current file sha256 `613ca236…`, last changed at `2a1e5ac`, the pre-run amendment).

---------------------------------------------------------------------------------------------------

## 1. EXP-013 — Injection–recovery and invariance benchmark

Files: `experiments/exp013_injection_invariance_protocol.md`, `experiments/exp013_results.md`,
`scripts/run_exp013_injection.py` (351 lines), `src/injection.py` (144 lines),
`tests/test_exp013_injection.py`; outputs `outputs/exp013/main/{report.json,report.md,metadata.json}`,
`outputs/exp013/main/rows/{part_one.csv,part_two.csv}` (git-ignored).

### 1.1 Problem and motivation
Does the deployed hybrid_E2, its CNN, and the physical duty-cycle features respond to genuine
pulse signals rather than to acquisition artifacts? Motivated by EXP-009 (row-shuffled control C1
matched the CNN) and the 2026-12-01 signal-pipeline audit (informal edits showed large CNN responses
to frequency reversal, mask filling and phase roll). Label-free; trains nothing; intended as the
standing yardstick for later preprocessing/architecture changes.

### 1.2 Data
- Held-out fold of the deployed pair: assignment 0, fold 0, non-uncertain rows: **521 rows**
  (AO327 91 pulsar / 109 RFI / 97 noise; GBNCC 60 / 79 / 85) — recomputed exactly.
- Independent units in that fold: AO327 noise **1 observation**, AO327 RFI 23 nights, 7 non-uncertain
  pulsar sources (8 incl. the uncertain row); GBNCC noise 3 observations, RFI 12 nights, 12 sources.
- Part I backgrounds: the 370 noise + RFI rows. Part II population: all 521 rows.

### 1.3 Injection design (Part I)
- Signal: wrapped Gaussian in phase (FWHM w as fraction of period), random phase φ0, identical shape added
  to native FvP and TvP; blank (constant) rows never injected; each array re-scaled to [0,1] afterwards.
- Strength: target **profile S/N** S = injected peak in the row-averaged profile / σ_p, σ_p =
  sqrt(Σσ_i²)/N over non-blank rows, σ_i = 1.4826·MAD of row i; FvP and TvP each use their own σ_p.
- Grid: w ∈ {0.02, 0.05, 0.10, 0.20} × S ∈ {3, 5, 8, 12, 20, 35} (24 broadband-persistent conditions)
  + S = 0 (uncollected background = null).
- Physics variants at w = 0.05, S ∈ {8, 12, 20}: **narrowband** (contiguous 25% of non-blank subbands,
  FvP amplitude ×4) and **bursty** (contiguous 20% of non-blank subints, TvP amplitude ×5); 6 conditions.
- Total: 30 injected conditions + background = 31 → 370 × 31 = 11,470 scored items.
- Seeds: base 13013; generator `default_rng([13013, condition_index, background_index])`; phase-roll edit
  `default_rng([13013, 7, i])`. **One realization** per background×condition.
- Metrics: recovery AUC (injected vs same backgrounds un-injected); S/N₉₀ = smallest S with AUC ≥ 0.90,
  linear interpolation with (0, 0.5) anchor, ">35" if never; median score shift; paired physics
  differences (broadband − narrowband, broadband − bursty) with 1,000-draw bootstrap over background rows.

### 1.4 Invariance design (Part II)
- Physics-neutral (gated): `phase_roll` (same random integer-bin roll of FvP and TvP), `freq_reverse`
  (reverse FvP row order; in GBNCC this moves the masked band).
- Artifact edits (report-only): `fill_blank_tvp` (105 AO327 + 3 GBNCC rows), `blank_half_tvp`
  (all 521), `fill_masked_fvp` (224 GBNCC + 3 AO327).
- Metric: change of percentile rank (mid-rank, ties half) within the survey's held-out population;
  median |shift| and share > 10 points, by class.

### 1.5 Scorers
`hybrid` (deployed hybrid_E2), `cnn` (deployed CNN log-odds), `duty_area32` (−duty on 32-bin
area-resampled FvP), `duty_native` (−duty at native resolution); diagnostics `profile_snr`,
`fvp_coherence`, `fvp_coverage`, `tvp_coherence`, `tvp_persistence`.

### 1.6 Pre-specified acceptance criteria (benchmark targets, not claims)
- **A1** sensitivity: broadband, w 0.05, noise backgrounds, S/N₉₀ ≤ 8 in both surveys.
- **A2** physics ordering: at S 12, w 0.05, broadband > narrowband and > bursty, each 95% CI excluding 0.
  Implementation applies it to noise **and RFI** backgrounds in both surveys (8 comparisons); the protocol
  text does not say which backgrounds (minor unrecorded implementation choice).
- **A3** invariance: phase_roll and freq_reverse, all classes, median |shift| ≤ 5 and ≤ 10% shifting
  > 10 points, both surveys.
- Amendments: none.

### 1.7 Results (all recomputed from `rows/part_one.csv`, `rows/part_two.csv`; every value matched)

S/N₉₀, broadband, noise backgrounds (`report.json → part_one.<survey>_noise.scorers.<s>.snr90`):

| Scorer | AO327 w0.02 / 0.05 / 0.10 / 0.20 | GBNCC w0.02 / 0.05 / 0.10 / 0.20 |
|---|---|---|
| hybrid | 6.68 / **6.49** / 5.70 / 6.99 | 7.02 / **6.55** / 6.55 / 7.98 |
| cnn | 17.76 / **13.13** / 11.55 / 11.23 | >35 / **>35** / >35 / >35 |
| duty_area32 | 9.47 / 6.94 / 6.31 / 6.82 | 10.32 / 7.62 / 8.06 / 11.40 |
| duty_native | 6.78 / 6.97 / 6.57 / 6.90 | 6.85 / 7.06 / 7.33 / 9.40 |

RFI backgrounds, w0.05: hybrid 24.70 (AO) / 32.56 (GB); duty_native 22.64 / 25.73; duty_area32 28.72 /
28.43; cnn >35 / >35. CNN recovery AUC on GBNCC noise, w0.05: 0.680 at S/N 12, 0.862 at S/N 35.

Physics ordering, S/N 12, w 0.05, median paired difference (recomputed exactly; CIs from report):
- AO327 noise: hybrid bb−nb +0.32 [+0.14, +0.50], bb−bursty **−4.70** [−4.90, −4.42]; cnn bb−nb −1.25,
  bb−bursty **−11.82** [−12.85, −11.29].
- GBNCC noise: hybrid +0.48 [+0.33, +0.83] / −1.89 [−2.12, −1.67]; cnn +0.57 [−0.05, +1.05] / −3.00.
- AO327 RFI: hybrid −1.26 / −1.82; cnn −4.60 / −0.46. GBNCC RFI: hybrid −0.27 / −1.19; cnn +0.23 / −1.30.

Invariance (median |Δ| percentile points, share > 10):

| Edit / survey (n) | hybrid | cnn | duty_area32 | duty_native |
|---|---|---|---|---|
| phase_roll AO327 (297) | 2.2, 11.4% | 4.5, 23.9% | 1.7, 12.1% | 0, 0% |
| phase_roll GBNCC (224) | 2.5, 8.5% | 3.8, 18.8% | 4.2, 22.3% | 0, 0% |
| freq_reverse AO327 (297) | 1.9, 5.1% | 5.2, 28.6% | 0, 0% | 0, 0% |
| freq_reverse GBNCC (224) | **8.7, 44.6%** | **34.2, 86.2%** | 0, 0% | 0, 0% |
| fill_blank_tvp AO327 (105) | 6.2, 32.4% | 18.0, 64.8% | 0, 0% | 0, 0% |
| blank_half_tvp AO327 (297) | 3.2, 20.9% | 5.6, 37.7% | 0, 0% | 0, 0% |
| blank_half_tvp GBNCC (224) | 4.2, 21.9% | 15.0, 59.4% | 0, 0% | 0, 0% |
| fill_masked_fvp GBNCC (224) | 9.4, 48.7% | 11.8, 58.9% | 7.0, 43.8% | 6.7, 39.3% |

CNN mean shift by class: GBNCC freq_reverse pulsars **−43.2**, RFI +16.7, noise −34.2; AO327
fill_blank_tvp RFI **+20.3**; GBNCC fill_masked_fvp RFI **+39.0** (all recomputed exactly).

Acceptance: hybrid A1 pass / A2 fail / A3 fail (phase_roll AO327 11.4%, freq_reverse GBNCC);
cnn fail / fail (7 of 8) / fail (all four); duty_area32 pass / fail / fail (phase roll, 32-bin
quantization); duty_native pass / fail (blind by construction) / **pass**.

### 1.8 Observations, interpretation, limitations
- Solid, exactly reproducible evidence that the deployed CNN is artifact-sensitive (mask position,
  blank rows) and weak at detecting injected broadband pulses, especially on GBNCC; the hybrid's
  injection sensitivity comes from its physical features.
- Limitations recorded by the authors: one realization; injected pulse inherits background geometry;
  RFI S/N not comparable to noise S/N; rank shift harsh for quantized scorers; edits were seen
  informally before freezing; all rows reused.
- Additional audit points:
  1. **AO327 noise backgrounds are a single observation** (97 rows from 1 obs) — the AO327 A1 verdict and
     the large AO327 bursty effect rest on one observation; the bootstrap over rows ignores this
     clustering, so the CIs are anti-conservative.
  2. **The A2 "bursty" expectation is a modelling prior, not physics-neutral.** At equal *profile* S/N, a
     pulse concentrated in 20% of subints has ~√5 ≈ 2.2× higher matched-filter significance in those
     subints, and after per-array [0,1] re-scaling it also creates higher pixel contrast. A scorer
     preferring it is not necessarily malfunctioning; A2 encodes "persistent = pulsar, bursty = RFI".
     Scintillating/nulling pulsars are patchy in time. This weakens A2/B as acceptance gates.
  3. Broadband and bursty conditions use different random phases (different condition index → different
     RNG stream), so "paired" differences for phase-sensitive scorers (CNN) contain phase noise.
  4. Results.md reports `blank_half_tvp` only for GBNCC; the report also contains AO327 (hybrid 20.9%,
     cnn 37.7%), later cited by EXP-016.
- Conclusions remain valid as descriptive, exploratory benchmark results on reused rows.

---------------------------------------------------------------------------------------------------

## 2. EXP-014 — Features-only vs CNN vs hybrid_E2

Files: `experiments/exp014_features_vs_cnn_protocol.md`, `experiments/exp014_results.md`,
`scripts/run_exp014_features_rerun.py` (305 lines), `src/benchmark/{injection.py,source_eval.py}`
(added at `9c49c41`), outputs `outputs/exp014/main/{report.json,report.md,metadata.json}`,
`rows/fold0_scores.csv` (git-ignored).

### 2.1 Problem
How much real predictive value does the CNN add beyond the physical features, vs. artifact sensitivity?
No training; deployed model untouched.

### 2.2 Models (all frozen / reproduced)
- `features_val`: 3-class LR, C = 1, on 7 v1 image features + survey indicator, fit on validation fold 1
  non-uncertain rows (same rows as the deployed stacker), unit-balanced weights. Frozen coefficients in
  `report.json → frozen_models.features_val`.
- `features_train`: EXP-011 `LR_img` (7 features, training folds 2–4, C from {0.01,0.1,1,10,100} by
  weighted validation log-loss on fold 1; chosen C = 1.0 for a0/f0).
- `cnn` (deployed E2), `hybrid` (deployed hybrid_E2), `duty_native`, `duty_area32`.
- Part A2 all-fold models from EXP-011 OOF rows: `features_val`, `LR_img`, `E2`, `hybrid_E2`.

### 2.3 Protocol, gates, amendment
- Gates: refits must reproduce EXP-011 stored scores within 1e-5 (features_val 5.0e-7; features_train
  5.0e-7); benchmark module must reproduce EXP-013 stored scores — protocol said 1e-9; **amended** (made
  after a first run crashed on report serialization; only gate values had been printed) to 1e-5 because
  EXP-013 stored 6-decimal scores; measured 5.0e-7.
- Bootstrap: 2,000 draws, seed 14014, 95%, paired over sources and RFI nights / noise observations.
- Decision rule ("meaningful value established" only if all hold): (1) all-fold W lower bound of
  hybrid_E2 − features_val > 0 in ≥1 survey; (2) hybrid S/N₉₀ ≤ features_val + 0.5 both surveys;
  (3) hybrid share > 10 points ≤ features_val + 5 pp for phase_roll and freq_reverse in each survey.

### 2.4 Results (recomputed; all matched)

Decision: **not established** (criterion 1 fail, 2 pass, 3 fail).

| Criterion | Values |
|---|---|
| 1 W gain (all folds) | AO327 +0.0387 [−0.004, +0.133]; GBNCC +0.0353 [−0.067, +0.170] (6 shape-matched GBNCC sources) |
| 2 S/N₉₀ | hybrid 6.49 / 6.55 vs features_val **6.41 / 6.30** (recomputed from frozen coefficients applied to EXP-013 Part I features) |
| 3 share > 10 | freq_reverse GBNCC 44.6% vs 0%; phase_roll AO327 11.4% vs 4.7%; phase_roll GBNCC 8.5% vs 5.8%; freq_reverse AO327 5.1% vs 0% |

A2 all folds, pulsar vs RFI (point estimates recomputed from `outputs/exp011/main/rows/features_and_scores.csv`):

| | AO327 T | GBNCC T |
|---|---|---|
| hybrid_E2 | 0.9940 | 0.9157 |
| features_val | 0.9809 | 0.8644 |
| E2 (CNN) | 0.9813 | 0.8836 |
| LR_img | 0.9875 | 0.8785 |
| context: C1 row-shuffled control | 0.9780 | **0.9178** |
| context: duty_native | 0.9673 | 0.8581 |

Contrasts (T / W / X): AO327 hybrid_E2 − features_val +0.013 / +0.039 / **+0.006 [+0.001, +0.014]**;
GBNCC hybrid_E2 − features_val **+0.051 [+0.022, +0.086]** / +0.035 / **+0.038 [+0.016, +0.064]**;
GBNCC E2 − features_val +0.019 / −0.043 / −0.002; GBNCC hybrid_E2 − LR_img **+0.037** / +0.034 /
**+0.027**; AO327 E2 − features_val +0.0005 / +0.014 / +0.001; AO327 hybrid_E2 − LR_img +0.007 /
+0.021 / +0.002.

Row-level pulsar-vs-rest ROC-AUC (all folds, mean over assignments): hybrid_E2 0.9919 / 0.9436;
features_val 0.9676 / 0.9075; E2 0.9898 / 0.9040; LR_img 0.9726 / 0.9148 (AO327 / GBNCC).

A1 (deployed pair's own test fold, 8 AO327 / 12 GBNCC sources, descriptive): AO327 T features_val 1.000,
features_train 1.000, hybrid 0.991, cnn 0.900; GBNCC hybrid 0.993, cnn 0.976, features_train 0.973,
features_val 0.969.

Benchmark (Part B): features_val passes A1 and A3 (share > 10: 5 / 6 / 0 / 0%), fails A2;
features_train passes A1 (6.62 / 7.06), fails A3 (phase roll 11% / 18%). Bursty preference at S/N 12
(noise): features_val −1.14 / −0.82 (recomputed −1.135 / −0.823), narrowband +0.72 / +0.52.

### 2.5 Observations / validity
- Conclusion ("CNN added value not established; features_val becomes the baseline") is reproducible and
  defensible. Two caveats: criterion 1 is low-power by construction (GBNCC W rests on 6 shape-matched
  sources), so "not established" is partly a power statement; and the C1 row-shuffled control equals the
  hybrid on GBNCC T (0.918 vs 0.916), which supports the authors' reading that the GBNCC gain does not
  reflect coherent pulse structure.
- features_val is fit on only one validation fold (~530 rows), the same rows as the deployed stacker;
  as a "twin" it is matched in training data, not optimized.

---------------------------------------------------------------------------------------------------

## 3. EXP-015 — Coordinated program (Track A robust CNN, Track B v2 features, Track C data quality)

Files: `experiments/exp015_program_protocol.md`, `experiments/exp015_results.md`,
`scripts/run_exp015.py` (764 lines), `src/exp015/{preprocess,augment,models,train}.py`,
`src/psc_features_v2.py`, `src/benchmark/`; outputs `outputs/exp015/{gate_report,screen,features,
dataquality,thorough}/report.{json,md}`; git-ignored `runs/` (100 runs), `gate/`, `cache/`.

### 3.1 Problem and design
One program to (A) remove the CNN's artifact reliance, (B) build pulse-specific features, (C) audit data
quality, with selection on development data only and a pre-specified rule recommending a next model
(not deploying it).

Evidence boundaries (protocol): selection uses (i) validation-fold predictions (each run's fold k+1,
pooled over 5 folds) and (ii) the **development benchmark** = EXP-013 procedure on assignment-0 fold 1
non-uncertain rows (AO327 104 pulsar / 110 RFI / 86 noise (1 obs); GBNCC 62 / 80 / 86 (3 obs); RFI
nights 24 / 14). Test folds and the fold-0 ("final") benchmark are reporting-only. Stacked models get
development predictions from a 2-way cross-fit within the validation fold (units hashed by crc32).

Amendment (2026-12-01, before any training): development benchmark for stacked models uses the two
cross-fit stackers instead of a stacker excluding benchmark rows (which would have had no negatives).

### 3.2 Track A — CNN configurations
Recipe = EXP-009: Adam lr 1e-3, batch 32, 40 epochs, class-weighted CE, **epoch chosen by validation
accuracy on the same fold later used for dev T**, uncertain rows excluded, CPU 4 threads, seed
42 + 100·assignment + fold (recorded in every `metadata.json`; verified).

| Config | Input (resize, size, norm, mask ch.) | Aug | Arch | Params |
|---|---|---|---|---|
| base (EXP-009 E2, not retrained) | bilinear 32, min-max | – | ThreeClassCNN | 267,603 |
| area | area 32, min-max | – | ThreeClassCNN | 267,603 |
| rownorm | bilinear 32, row-norm | – | ThreeClassCNN | 267,603 |
| area_rownorm | area 32, row-norm | – | ThreeClassCNN | 267,603 |
| maskch | area 32, row-norm, +2 mask ch. | – | baseline 4-ch | 267,891 |
| aug_phase / aug_freq / aug_mask / aug_all | bilinear 32, min-max | phase / freq / mask / all | ThreeClassCNN | 267,603 |
| res64 | area 64, min-max | – | baseline 64 | 1,054,035 |
| pcnn | bilinear 32, min-max | – | PhaseCNN | 23,827 |
| robust | area 32, row-norm | all | ThreeClassCNN | 267,603 |
| robust_pcnn | area 32, row-norm | all | PhaseCNN | 23,827 |
| robust_pcnn64 | area 64, row-norm | all | PhaseCNN | 23,827 |
| robust_pcnn_mask | area 32, row-norm, mask ch. | all | PhaseCNN | 24,115 |

Row-norm: per-row (median, 1.4826·MAD), blank rows neutral, clipped [−4, 12]σ, mapped to [0,1].
Augmentation: random phase roll; FvP reversal p = 0.5; mask p = 0.5 (random contiguous FvP block and
25–50% of TvP rows blanked, all classes). PhaseCNN: circular phase padding, 3 conv blocks, global mean+max
pooling.

Base gate: retrained base a0/f0 vs EXP-009 E2 stored logits, 1,053 rows: **max |diff| 0.0** (recomputed).

Screening (assignment 0, 5 folds each; 14 configs × 5 = 70 runs; mean seconds/run 51–164). Dev T recomputed
exactly for all 15 configs from `runs/*/scores.csv` (val split):

| Config | dev T AO327 | dev T GBNCC | eligible (≥ base − 0.02) | S/N₉₀ AO/GB (dev bench) | A3 share>10 roll AO/GB, rev AO/GB | burst median AO/GB | criteria met |
|---|---|---|---|---|---|---|---|
| base | 0.9725 | 0.8922 | – | 15.7 / 34.4 | 21/23/31/78% | −12.21 / −3.94 | 0 |
| robust_pcnn64 | 0.9869 | 0.8905 | yes | 7.6 / 33.4 | 2/0/8/9% (A3 pass) | −2.59 / −2.44 | **1** |
| area_rownorm | 0.9835 | **0.9296** | yes | 7.6 / >35 | 22/19/20/31% | +1.22 / −0.77 | 0 |
| res64 | 0.9851 | 0.9160 | yes | 14.9 / >35 | 7/21/14/55% | −19.90 / −7.17 | 0 |
| area | 0.9870 | 0.9095 | yes | 11.5 / 28.5 | 10/23/17/75% | −11.00 / −3.31 | 0 |
| robust | 0.9861 | 0.9076 | yes | 7.6 / 27.3 | 16/7/7/6% | −0.19 / −1.15 | 0 |
| aug_phase | 0.9804 | 0.9125 | yes | 16.3 / >35 | 10/13/34/77% | −10.67 / −3.78 | 0 |
| robust_pcnn | 0.9811 | 0.8948 | yes | 6.9 / 15.2 | 8/4/10/15% | −2.43 / −1.76 | 0 |
| pcnn | 0.9865 | 0.8750 | yes | 10.7 / 16.6 | 10/17/22/53% | −4.09 / −1.74 | 0 |
| maskch | 0.9809 | 0.8802 | yes | 18.0 / >35 | 10/19/0/75% | +1.21 / −0.93 | 0 |
| aug_all | 0.9770 | 0.8771 | yes | 15.0 / 18.8 | 12/16/10/11% | −4.90 / −2.48 | 0 |
| aug_mask | 0.9715 | 0.8747 | yes | 11.8 / >35 | 31/36/24/43% | −5.51 / −2.51 | 0 |
| robust_pcnn_mask | 0.9866 | **0.7620** | no | **5.0 / 2.7** (A1 pass) | 12/21/7/18% | −0.51 / −0.37 | 1 |
| aug_freq | 0.9878 | 0.8316 | no | 15.4 / 26.8 | 24/33/10/15% | −12.71 / −4.30 | 0 |
| rownorm | 0.9730 | 0.8269 | no | 7.2 / 15.1 | 24/29/13/26% | +0.18 / −1.16 | 0 |

Selection rule (eligible → criteria met → mean dev T) re-derived independently: **robust_pcnn64,
area_rownorm, res64** (matches). No eligible config met A1; only robust_pcnn64 met any criterion (A3).
10 of 100 runs selected the final epoch (40) as best, suggesting some runs were still improving.

### 3.3 Track B — v2 pulse-specific features
v2 (`src/psc_features_v2.py`, `FEATURE_VERSION = "exp015-v2"`): `duty_interp` (8× periodic interpolation,
median baseline), `onpulse_snr` (signed log10(1+|S/N|) of robust profile), `onpulse_width`,
`band_coverage` / `band_max_frac` and `time_persistence` / `time_max_frac` (on-pulse S/N in 8 area-weighted
frequency / time groups; share > 2 and largest share). Sets: v1 (7 EXP-011 features), v2 (7), v1v2 (14).
Models per set: `LR_<set>` (training folds, C from 5-value grid on val log-loss) and `twin_<set>`
(val fold, C = 1, + survey indicator); all 3 assignments × 5 folds. Chosen C counts: v1 {0.1:8, 1:4,
10:2, 100:1}; v2 {0.01:1, 0.1:5, 10:2, 100:7}; v1v2 {0.01:1, 0.1:7, 1:3, 100:4} — **v2's C is unstable
(0.01–100)**.

| Model | dev T AO327 / GBNCC (recomputed) | dev S/N₉₀ AO/GB | A3 (dev) | burst AO/GB | criteria |
|---|---|---|---|---|---|
| LR_v1 | 0.9861 / 0.8812 | 7.09 / 7.58 | fail (roll GB 14.0%) | −0.57 / −0.37 | 1 |
| **LR_v2** (selected F* = v2) | 0.9852 / **0.9177** | **5.93 / 4.64** | pass (0/0/0/0%) | −1.03 / −0.83 | 2 |
| LR_v1v2 | **0.9932** / 0.9123 | 5.88 / 4.10 | fail (roll GB 11.8%) | −0.39 / −0.23 | 1 |

Identity checks: `twin_v1_test` == EXP-011 `features_val` and `LR_v1_test` == EXP-011 `LR_img` (max diff
0.0 — the v1 models are the same models).

### 3.4 Thorough stage and recommendation
Selected configs trained on assignments 1 and 2 (3 × 10 = 30 runs, commit `8d6fb4a`). Candidates (15):
twin_v1, twin_v2, LR_v2, {cnn, hybrid_v1, hybrid_v2} × {base, res64, area_rownorm, robust_pcnn64}.
Stackers fit on the run's validation fold (C = 1).

Rule: best dev T per survey; recommend the simplest candidate within 0.02 of best in both surveys and
passing dev A1 and A3. Best dev T = 0.9894 AO327 (`cnn_res64`), 0.9383 GBNCC (`cnn_area_rownorm`) — both
from CNN-only models that themselves fail A1 and A3. Re-derived gaps (AO / GB; A1, A3):
LR_v2 0.0043 / **0.0206**, pass, pass (misses by 0.0006); hybrid_area_rownorm_v2 0.0192 / 0.0148, A1
fail; hybrid_area_rownorm_v1 0.0070 / 0.0291; hybrid_robust_pcnn64_v1 0.0061 / 0.0473; hybrid_base_v1
0.0029 / 0.0393 (A3 fail); twin_v1 0.0163 / 0.0813; twin_v2 0.0397 / 0.0479 (A1 fail). **No candidate
qualifies → fallback `twin_v2` (flagged)**; reproduced.

Final reporting (test folds, 3 assignments; fold-0 benchmark). CNN-only, twin and LR rows recomputed
exactly; hybrid rows not recomputable (hybrid per-row scores not persisted).

| Candidate | AO327 T | GBNCC T [95%] | GBNCC W | GBNCC X | GBNCC FPR@90 | Final S/N₉₀ AO/GB | Final A3 roll AO/GB, rev AO/GB | Final burst AO/GB |
|---|---|---|---|---|---|---|---|---|
| twin_v1 (= features_val) | 0.981 | 0.864 [0.805, 0.915] | 0.795 | 0.903 | 0.384 | 6.4 / 6.3 | 5/6/0/0% | −1.14 / −0.82 |
| twin_v2 (pre-specified, flagged) | 0.970 | 0.891 [0.833, 0.944] | **0.632** | 0.930 | 0.170 | 7.5 / 7.6 | 0/0/0/0% | +0.13 / −0.36 |
| LR_v2 | 0.983 | 0.913 [0.866, 0.955] | **0.637** | 0.942 | 0.183 | 5.8 / 4.6 | 0/0/0/0% | −0.98 / −0.83 |
| hybrid_base_v1 (= hybrid_E2) | 0.994 | 0.916 [0.871, 0.954] | 0.831 | 0.941 | 0.164 | 6.5 / 6.6 | 11/8/5/**45%** | −4.70 / −1.89 |
| hybrid_base_v2 | 0.987 | 0.918 | 0.728 | 0.951 | 0.159 | 7.7 / 8.7 | 10/0/12/54% | −2.77 / −0.64 |
| hybrid_res64_v1 | 0.994 | 0.914 | 0.794 | 0.941 | 0.167 | 6.4 / 6.7 | 5/9/4/25% | −4.00 / −1.34 |
| hybrid_res64_v2 | 0.992 | 0.917 | 0.665 | 0.951 | 0.173 | 8.0 / 11.3 | 4/3/6/36% | −1.84 / +0.19 |
| **hybrid_area_rownorm_v1** | 0.989 | **0.928** [0.879, 0.965] | 0.831 | 0.948 | **0.120** | 6.1 / 6.2 | 5/**9.8**/1/1% | −1.10 / −0.58 |
| hybrid_area_rownorm_v2 | 0.986 | 0.923 | 0.754 | 0.953 | 0.087 | 7.1 / 8.0 | 3/2/1/10.3% | **+0.61 / +0.27 (only B pass)** |
| hybrid_robust_pcnn64_v1 | 0.990 | 0.916 [0.875, 0.950] | 0.792 | 0.942 | 0.209 | 6.0 / 6.1 | 2/6/1/0% | −2.80 / −2.54 |
| hybrid_robust_pcnn64_v2 | 0.988 | 0.913 | 0.710 | 0.946 | 0.126 | 7.0 / 9.6 | 1/0/1/1% | −0.82 / −1.02 |
| cnn_base | 0.981 | 0.884 | 0.752 | 0.901 | 0.226 | 13.1 / >35 | 24/19/29/86% | −11.82 / −3.00 |
| cnn_res64 | 0.988 | 0.884 | 0.638 | 0.909 | 0.253 | 12.2 / >35 | 9/19/9/65% | −18.54 / −6.17 |
| cnn_area_rownorm | 0.989 | 0.929 | 0.807 | 0.947 | 0.102 | 8.0 / >35 | 25/22/23/35% | +1.15 / −0.06 |
| cnn_robust_pcnn64 | 0.990 | 0.900 | 0.735 | 0.926 | 0.222 | 7.5 / >35 | 3/0/5/8% | −2.71 / −2.52 |

Row-level pulsar-vs-rest ROC-AUC (AO327 / GBNCC; mean of 3 assignments): cnn_base 0.9898 / 0.9040;
cnn_area_rownorm 0.9837 / 0.9505; cnn_res64 0.9960 / 0.9083; cnn_robust_pcnn64 0.9886 / 0.9370 (recomputed);
hybrid_base_v1 0.9919 / 0.9436; hybrid_area_rownorm_v1 0.9787 / 0.9495 (from report); LR_v2 0.9779 / 0.8989.

Key GBNCC contrasts (T / W / X): hybrid_area_rownorm_v1 − twin_v1 **+0.063 [+0.025, +0.109]** / +0.036 /
**+0.045**; hybrid_robust_pcnn64_v1 − twin_v1 **+0.051** / −0.003 / **+0.039**; hybrid_res64_v1 − twin_v1
**+0.050** / −0.001 / **+0.038**; cnn_area_rownorm − cnn_base +0.045 [−0.009, +0.101] / +0.055 /
**+0.046**; twin_v2 − twin_v1 +0.027 / **−0.163 [−0.276, −0.038]** / +0.027 (recomputed point values);
twin_v2 − hybrid_base_v1 W −0.199 [−0.378, −0.018]. No CNN-related W gain is significant in either survey.

### 3.5 Track C — data quality (recomputed where possible)
- Artifact-only random forest (descriptors: blank FvP/TvP fraction, alternating blank TvP, edge peak
  (peak within 1/32 of edge), ramp |corr|, bandpass unevenness, hot-row ratio **and array geometry**
  (subbands, subints, phase bins)), EXP-009 forest procedure, test folds: AO327 T 0.996 [0.986, 1.000],
  W 0.995, X 0.997; GBNCC T 0.988 [0.963, 1.000], **W 0.388 [0.189, 0.592], X 1.000**. Not mentioned in
  results.md: on GBNCC the artifact forest is *perfect across shapes and worse than chance within shape* —
  its GBNCC separation is array geometry.
- Class-linked artifacts (means; recomputed): AO327 RFI mean blank-TvP fraction 0.443 (results.md
  "44%"), but **89.8% of AO327 RFI candidates have ≥ 1 blank subint** vs 0.4% of AO327 pulsars and 15.2%
  of AO327 noise; alternating blank pattern 25% of AO327 RFI vs 0% pulsars; edge peak 30% vs 6%; ramp 0.50 vs
  0.18. GBNCC: ~20% of *subbands* are masked in essentially every candidate (99–100% of candidates in all
  three classes have ≥1 masked FvP row); results.md's "about 20% of rows" means rows of the array.
- RFI diversity (period families = log10(P)·20 bins): AO327 548 rows, 86 nights, 15 families, effective
  7.54, largest 24.6%; GBNCC 398 rows, 69 nights, 12 families, effective 7.23, largest 31.7%.
- Labels: single grader (psc_count = 1) for 89.6% AO327 pulsars, 92.9% AO327 RFI, 86.3% GBNCC pulsars,
  73.1% GBNCC RFI (noise rows 0%) — recomputed; ATNF match classes A 479, B1 153, B2 62, B3 7, C1 21, C2 45,
  D (no match) 33; 242 fundamental pulsar rows; weak "known pulsars" (profile S/N < 5) 17 AO327 + 18 GBNCC;
  9 uncertain.
- Data requirements: duty_native as fixed scorer; T half-width by number of sources (5 subsamples × 200
  draws): AO327 {10: 0.027, 20: 0.019, 40: 0.044, 42: 0.041}; GBNCC {10: 0.078, 20: 0.076, 40: 0.072,
  62: 0.059}. "Sources needed" = ceil(n·(hw/0.015)²) from the full-sample half-width only → 319 AO327,
  962 GBNCC (arithmetic verified). The subsample curve is **non-monotone** for AO327 and nearly flat for
  GBNCC, so the 1/√n extrapolation is not supported by the curve itself; negative units are held fixed.
  Treat "~300 / ~1,000 sources" as an order-of-magnitude guess.

### 3.6 Leakage controls and their weaknesses
- Source-identity folds (ATNF cross-matched); uncertain rows excluded from training; test folds not used
  in the pre-specified rule; cross-fit for stacked dev predictions; dev and final benchmarks on different
  folds (1 vs 0).
- **Cross-fit fallback leak (undocumented).** `crossfit()` falls back to fitting on *all* non-uncertain
  validation-fold rows when a half lacks a class. Recomputing the crc32 halves shows this happens in
  **2 of 30 halves** — assignment 0 / val fold 0 (half 1 holds all 182 noise rows) and assignment 1 / val
  fold 3 (half 1 holds all 197 noise rows). In those folds the half-1 rows (383 of 521 and 437 of 538) were
  scored **in-sample** by the stacker. This inflates the dev T of all stacked candidates (twins and hybrids)
  in those folds. It did not change the outcome (no candidate qualified; stacked candidates were
  favoured, not penalised) but contradicts the protocol's "each half is fit on the other". Test-fold and
  benchmark results are unaffected (the dev benchmark uses assignment 0 / val fold 1).
- Dev predictions for CNNs come from the validation fold that also chose the epoch (best of 40); LR dev
  predictions from the fold that chose C. Both give optimistic dev T, unequally across model types.
- Dev-benchmark hybrids use half-data cross-fit stackers, so dev S/N₉₀ for hybrids is systematically
  worse than final (e.g. hybrid_area_rownorm_v1 7.13/7.05 dev vs 6.12/6.18 final).
- Benchmark verdicts are not stable across folds: of 15 candidates, A1 flips dev→final for 2
  (twin_v2, hybrid_area_rownorm_v2), A3 for 1 (hybrid_area_rownorm_v2), B for 1. AO327 noise is one
  observation in both benchmark folds.

### 3.7 Observations and interpretation
- Track A reproduces the authors' qualitative conclusions: area resampling helps dev T (+0.0145 / +0.0173;
  results.md says +0.014 / **+0.018**, a rounding of 0.910 − 0.892); robust row-norm alone hurts GBNCC
  (−0.065) and with area helps (+0.0374 vs base; results.md "+0.038"); only robust_pcnn64 passes A3; no
  CNN-only model reaches GBNCC S/N₉₀ ≤ 8 except robust_pcnn_mask, whose GBNCC dev T collapses to 0.762.
  results.md's sentence "Mask channels produced the most injection-sensitive CNN" refers to
  robust_pcnn_mask; plain `maskch` was among the least sensitive (18.0 / >35).
- The final hybrid gains over features-only are all cross-shape (X); W differences are never significant,
  and the C1 row-shuffled control (EXP-011, GBNCC T 0.918) matches every hybrid's GBNCC T. The claim that
  no CNN shows morphology value beyond features remains valid on this data.
- v2 features: best sensitivity and exact invariance, but significant GBNCC within-shape loss
  (twin_v2 − twin_v1 W −0.163) and unstable C → shape-dependent features (fixed 8 groups over arrays with
  different numbers of rows is one plausible mechanism).
- Recommendation rule produced a dominated fallback (twin_v2) because the "best" T anchors came from
  CNN-only models that fail the gates; the authors flag this. The rule outcome (`twin_v2`) was never used.

---------------------------------------------------------------------------------------------------

## 4. Selection on the same 2,746 rows — count (model-selection bias)

Within EXP-013–015 (all on the same 2,746 rows / same folds):

| Stage | Configurations / fits |
|---|---|
| EXP-013 | 4 scorers + 5 feature diagnostics benchmarked (no fitting, no selection) |
| EXP-014 | 2 features-only refits (identical to EXP-011 features_val, LR_img) + 4 existing scorers; one decision rule |
| EXP-015 Track A | **15 CNN configurations** (14 new + base); **100 new training runs** (70 screening + 30 thorough) + 1 gate rerun; each run picks the best of 40 epochs on its validation fold → 4,000 epoch-level checkpoints evaluated |
| EXP-015 Track B | 3 feature sets × 2 model types = **6 feature models** × 15 fold instances; LR C chosen from 5 values per instance (3 × 15 × 5 = 225 LR fits for tuning) |
| EXP-015 thorough | **8 hybrids** (4 CNN configs × {v1, v2}) × 15 instances, plus 2-way cross-fits |
| EXP-015 Track C | 1 artifact-only forest × 15 instances (diagnostic) |
| **Distinct scorer configurations evaluated on dev data in EXP-015** | **29** (15 CNN + 6 features-only + 8 hybrids), +1 diagnostic forest |
| **Candidates whose test-fold metrics and final benchmark were examined side by side** | **15** (plus the forest) |

Cumulative context (from rows files, outside this scope): EXP-009 arms C1, E1, E2, E3 (15 runs each) +
L1, L2 (6 each) = 72 runs; EXP-011 rows contain 17 scorer families (incl. LR/RF image and image+DM,
metadata forests, geometry_acquisition, period_dm, duty variants, features_val, hybrid_E1/E2). Counting
distinct scorers that are new in each experiment, roughly **~45 distinct scorer configurations** have
been evaluated on these rows from EXP-009 to EXP-015.

**Selection on test data (important):**
1. EXP-015 §7 ("Recommended course") listed four candidates after the test folds and final benchmark were
   seen; `hybrid_area_rownorm_v1` was included as "best GBNCC accuracy among models passing A1 and A3 on
   the **final** benchmark" — i.e. selected on the reporting-only test folds and fold-0 benchmark among 15
   candidates. `experiments/exp012_frozen_candidates.md` records the same justification ("best GBNCC test
   T among A1+A3 passers") and that the list was decided by the owner after reading the EXP-015 report.
2. EXP-016 then chose `hybrid_area_rownorm_v1` (now deployed in the extension) using a replacement screen
   written **after** seeing paired contrasts (disclosed in EXP-016 §5.1). Its GBNCC test T 0.928 and
   FPR@90 0.120 are therefore winner's-curse-affected (max of ~15 candidates on the same folds; the T
   intervals of all hybrids overlap heavily, e.g. 0.916 [0.871, 0.954] vs 0.928 [0.879, 0.965]).
3. Under EXP-015's own pre-specified dev rule, `hybrid_area_rownorm_v1` did **not** qualify (GBNCC dev T
   0.9092, gap 0.0291 > 0.02).
4. Its final A3 pass is marginal: GBNCC phase-roll share 22/224 = **9.82%** vs the 10% limit (one more
   candidate would fail), from a single realization.

---------------------------------------------------------------------------------------------------

## 5. Per-candidate score files usable for new analyses

All are git-ignored, PSC-derived, local only (`DATA_USE.md`). Row order for the npz arrays equals the
manifest order of `data/psc/psc_eval_multisurvey.csv` (verified: `features.npz['plot_ids']` == manifest).

| Path | Rows | Columns / arrays | Notes |
|---|---|---|---|
| `outputs/exp013/main/rows/part_one.csv` | 11,470 (370 backgrounds × 31 conditions) | `plot_id, condition, hybrid, cnn, duty_area32, duty_native, profile_snr, fvp_coherence, fvp_coverage, tvp_coherence, tvp_persistence` | duty columns are **negated** duty; no survey/class columns (join manifest); 7 v1 features recoverable → any v1-feature LR can be re-scored on injections (done here for features_val) |
| `outputs/exp013/main/rows/part_two.csv` | 1,898 | `plot_id, edit, {hybrid,cnn,duty_area32,duty_native}_before, …_after` | edits: phase_roll 521, freq_reverse 521, blank_half_tvp 521, fill_blank_tvp 108, fill_masked_fvp 227; percentile reference = the 521 `_before` values per survey |
| `outputs/exp014/main/rows/fold0_scores.csv` | 522 (a0 fold 0 incl. 1 uncertain pulsar) | `plot_id, fold, assignment0_hybrid, cnn, duty_area32, duty_native, features_val, features_train` | deployed pair's own test fold |
| `outputs/exp011/main/rows/features_and_scores.csv` | 2,746 | 10 features + OOF test scores `<model>_a{0,1,2}` for C1, E1, E2, E3, LR_img, LR_img_dm, RF_img, RF_img_dm, all_metadata, duty_area32, duty_bilinear32, duty_native, features_val, geometry_acquisition, hybrid_E1, hybrid_E2, period_dm | basis of EXP-014 A2 and EXP-015 baselines (out of scope but used here) |
| `outputs/exp015/runs/<config>_a<a>_f<k>/scores.csv` (100 dirs) | ~1,053 each (val + test splits) | `plot_id, split, logit_known_pulsar, logit_rfi, logit_noise` | + `metadata.json` (seed, best_epoch, best_val_accuracy, cfg, commit, per-epoch log) and `best.pt`; 14 configs × a0 (5 folds); robust_pcnn64, area_rownorm, res64 × a0–a2 (15 each) |
| `outputs/exp015/gate/base_a0_f0/scores.csv` | 1,053 | same | bit-identical to EXP-009 E2 a0/f0 |
| `outputs/exp009/runs/E2_a<a>_f<k>_s<seed>/scores.csv` | ~1,053 each | same + `p_pulsar` | `cnn_base` in EXP-015 |
| `outputs/exp015/cache/trackB_predictions.npz` | arrays (3, 2,746) | `{LR,twin}_{v1,v2,v1v2}_{dev,test}` | NaN where unscored; dev = validation-fold (twins cross-fit, 2 halves leaky, see 3.6); test = test-fold |
| `outputs/exp015/cache/features.npz` | 2,746 | `v1` (2,746 × 7), `v2` (2,746 × 7), `plot_ids` | v1 order: duty_native, duty_area32, profile_snr, fvp_coherence, fvp_coverage, tvp_coherence, tvp_persistence; v2 order per `NEW_FEATURES` |
| `outputs/exp015/cache/img_*.npy` | 2,746 | preprocessed CNN inputs: bilinear32/area32 × minmax/rownorm (2×32×32), area32_rownorm_mask (4×32×32), area64 × minmax/rownorm (2×64×64) | float32 |
| `outputs/exp015/cache/benchmarks/*.json` | aggregate | acceptance/injection/invariance per candidate (dev_/final_) | 18 files; aggregate only |
| **Not persisted** | – | per-row hybrid scores (EXP-015 hybrids, dev or test), per-row benchmark scores for EXP-014 features models and EXP-015 candidates | rebuildable only from frozen artifacts `outputs/exp012/frozen/artifacts/<candidate>/a<a>_f<k>/` (cnn.pt, stacker.json, config.json) for the 4 frozen candidates |

---------------------------------------------------------------------------------------------------

## 6. Discrepancies, missing artifacts, unrecorded items

Numerical: none — 338 recomputed values match the stored reports (tolerances 1e-6 for exact
quantities; rounding tolerance only for numbers quoted to 2 d.p. in results.md).

Documentation / method issues:
1. Cross-fit fallback in-sample scoring in 2 of 30 validation-fold halves (§3.6) — undocumented protocol
   deviation affecting dev T of all stacked candidates.
2. `hybrid_area_rownorm_v1` (later deployed) was put forward on test-fold / final-benchmark evidence; it
   fails EXP-015's pre-specified dev rule; its A3 pass is 9.82% vs 10%.
3. Track C artifact forest GBNCC W = 0.388 (X = 1.000) is not reported in results.md; "artifact-only"
   includes array geometry.
4. Track C data-requirement extrapolation uses only the full-sample half-width; the subsampling curve is
   non-monotone (AO327 0.019 at 20 sources, 0.044 at 40).
5. Track C wording: "Blank time rows 44%" is a mean per-array fraction (89.8% of AO327 RFI candidates
   have at least one); "masked band ... about 20% of rows" means ~20% of subbands in ~100% of GBNCC
   candidates.
6. Rounding: area dev-T gain GBNCC stated +0.018 (exact +0.0173); area_rownorm vs base +0.038 (exact
   +0.0374).
7. EXP-013 A2 applies to RFI backgrounds too; protocol does not specify — unrecorded implementation
   choice. Protocol A3 tolerance in EXP-014 amended after a crashed first run (disclosed).
8. EXP-015 reports do not record the protocol sha256 (EXP-013/014 do).
9. Seeds: all recorded (EXP-013 13013; EXP-014 bootstrap 14014; EXP-015 bootstrap 15015, model seeds
   42+100a+k in every run's metadata, cross-fit split by crc32 hash). The Track C data-requirement
   subsampling seeds are drawn from `default_rng(15015)` and not stored individually (reproducible only by
   rerunning in the same order). Torch nondeterminism controlled only by CPU/threads = 4 (gate was
   bit-exact).
10. 10 of 100 EXP-015 runs chose epoch 40 (the last) — training budget may have truncated some configs.
11. All EXP-013–015 per-row outputs are git-ignored; reproduction requires the local PSC cache.

---------------------------------------------------------------------------------------------------

## 7. Influence on EXP-016 and the extension

- EXP-013 supplied the benchmark (A1/A3, burst preference) that became the stage-A gate of the EXP-012
  protocol and of EXP-016; hybrid_E2's A3 failure (GBNCC frequency reversal 45%, AO327 blank-row fill
  32%) is the main stated reason for replacing it.
- EXP-014 established `features_val` as the comparison baseline and the finding that the CNN's added value
  is not established — EXP-016 cites it ("its extra AUC sits where array shape and acquisition could
  explain it").
- EXP-015 produced the four EXP-012 frozen candidates (hybrid_E2, hybrid_robust_pcnn64_v1, LR_v2,
  hybrid_area_rownorm_v1); EXP-016 re-scored them (published T/W/X reproduced with 0.0 difference) and
  selected **hybrid_area_rownorm_v1** for the extension (Milestone 5) with hybrid_E2 as rollback. LR_v2 was
  rejected for its significant GBNCC within-shape loss (−0.193 vs hybrid_E2) and unstable C — both
  EXP-015 findings.
- Net reading for the paper: EXP-013–015 justify switching to a model that is *more invariant at equal
  measured accuracy*; they do not justify any accuracy claim, and the deployed model's own test-fold
  numbers carry selection optimism from being picked among ~15 candidates on the same folds after the
  test results were seen.

## 8. Do the conclusions remain valid?

| Conclusion | Status |
|---|---|
| Deployed CNN is artifact-sensitive and weak on injected GBNCC pulses (EXP-013) | Valid, exactly reproducible; exploratory; one realization; AO327 noise = 1 observation |
| Hybrid sensitivity comes from features (EXP-013/014) | Valid |
| CNN added value not established (EXP-014) | Valid; partly a low-power result (6 GBNCC shape-matched sources) |
| Artifact reliance can be removed without accuracy loss (EXP-015) | Valid as point estimates on reused rows; equality claims rest on overlapping wide intervals; no independent data |
| No CNN shows within-shape (morphology) value (EXP-015) | Valid on this data; C1 control matches all GBNCC T |
| v2 features are shape-dependent (EXP-015) | Valid (W −0.163, significant) |
| "~300 / ~1,000 sources needed" (Track C) | Weak — extrapolation not supported by the subsampling curve |
| "Class recoverable from artifacts alone (0.99)" | Valid for AO327; for GBNCC it is array geometry (X 1.000, W 0.388) |
| Pre-specified recommendation `twin_v2` | Reproduced; superseded by owner decisions (EXP-012 frozen list, EXP-016) made after seeing test results |
