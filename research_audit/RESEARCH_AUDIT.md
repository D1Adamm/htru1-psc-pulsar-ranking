# Comprehensive Research Audit — Pulsar Candidate Classification and Ranking (HTRU1 → PSC)

**Date:** 2026-12-13 · **Branch audited:** `milestone5-model-selection` at `9bd641c` (clean) ·
**Scope:** EXP-001 to EXP-017, Milestones 1–6, all branches' history, local-only artifacts ·
**Mode:** read-only with respect to the existing research. New material lives only in `research_audit/`.
Nothing was trained, committed or pushed; no dataset, split, checkpoint, metric file, protected file,
production code or extension file was modified. `scripts/verify_exp009_protected.py` reports all 100
protected entries unchanged.

**How to read this document.** §1–2 are the summary. §3 is the experiment-by-experiment inventory.
§4–6 are findings, negative results and integrity. §7 documents every new analysis with its script.
§8–13 turn the evidence into contributions, research questions, titles, a manuscript plan, figures and
gaps. §14–17 cover the tool, literature, reproducibility and the course ZIP. §18 is the prioritised
plan; §19 lists every new file. Detailed per-experiment evidence with file paths and line-level
verification is in `research_audit/working_notes/`.

---

## 1. Executive summary

**What the project is.** A small CNN trained on the public HTRU1 dataset (Parkes, 1.4 GHz) was applied
to Pulsar Search Collaboratory (PSC) candidates from AO327 (Arecibo, 327 MHz) and GBNCC (Green Bank,
350 MHz). The work then moved through three-class fine-tuning on crowd-labelled PSC data,
source-independent evaluation, shortcut audits, physical-feature baselines, an injection benchmark,
model selection, and a Chrome extension for PSC reviewers. There are 17 numbered experiments, 78 commits,
417 passing Python tests and 146 passing JS tests.

**The strongest scientific finding is about evaluation, not about a model.** The same question — *does
the model separate pulsars from radio-frequency interference (RFI)?* — received very different answers
as the evaluation got stricter:

| Evaluation | AO327 | GBNCC |
|---|---|---|
| HTRU1 model, no adaptation (EXP-002 / audit) | 0.617 [0.49, 0.74] / 0.540 | **0.375** (worse than chance) |
| Fine-tuned, `source_group` split (EXP-005 / 008) | 0.998 | 0.85 accuracy |
| Source-identity folds, CNN E1/E2 (EXP-009) | 0.98 | 0.88 |
| Row-shuffled image control C1 (EXP-009) | 0.98 | **0.92** (beats the CNN in every assignment) |
| Period + DM only; array shape only | 0.99; 0.94 | **0.99; 1.00** |
| Single raw value, no model (audit A02) | period 0.963 | **DM 1.000** |
| CNN, pulsars compared only with same-period RFI (audit A04) | 0.98 | **0.68 [0.55, 0.86]** |

The labelled PSC sample is confounded almost completely. GBNCC pulsars and RFI are perfectly separated
by DM alone, because the RFI was selected with DM < 1. AO327 pulsars and noise are perfectly separated
by period alone. Array geometry (which PRESTO ties to period) alone is perfect on GBNCC. Noise comes from
one night per survey. The effective sample is ≈15–30 independent units per class. On this data, **no
result can show that any CNN learns pulsar morphology.** Several independent lines of evidence say
it mostly does not:
- the shuffled control matches it;
- it is blind to injected pulses on GBNCC backgrounds (S/N₉₀ >35 vs ≈7 for duty cycle);
- reversing the frequency axis moves 86% of its GBNCC ranks;
- holding period fixed removes more than half of its advantage over chance, while physical features hold up.

**The second strongest finding is that simple physical features match or beat the CNN.** An untrained
duty-cycle statistic beats the transferred CNN (0.936 vs 0.617, EXP-003). Feature-only models equal the
CNN on source-independent folds (EXP-011). Every hybrid's sensitivity to real pulses comes from its
features (EXP-013/014). Within period bins, a duty + DM-curve forest beats every CNN (A04). This
confirms long-standing practice (SPINN, PEACE, Lyon 2016) rather than discovering it, but the
controlled comparison across two surveys is a clean, honest result.

**An unexpected finding (audit A07):** fixing the source leak changed EXP-008's headline numbers by at
most 0.02. The leak was real, but the confounding was what made the early results misleading. A
leakage-free split is necessary but not sufficient when confounders generalise across sources.

**The tool** (a Manifest V3 extension with in-browser ONNX inference, abstention, and evidence-derived
wording) is well engineered and faithful to the Python model (≤2.4×10⁻⁶). The deployed model
(`hybrid_area_rownorm_v1`) was chosen among statistically indistinguishable candidates, on the test
folds, by a screen written after the results were seen. There is **no evidence yet** that the tool
helps reviewers.

**Major limitations.**
- There is no independent test data. Every result since EXP-009 reuses 2,746 rows, and about 45
  scorers have been evaluated on them.
- PSC's pool of unused known pulsars is nearly exhausted: ≤3 AO327 and 0 GBNCC sources under the strict rule.
- Labels are crowd-sourced (73–93% single grader).
- Data-use permission is verbal; redistribution is not permitted; an access incident awaits the owner's decision.

**Recommendation.**
- **Paper spine.** Write the CSS 486 paper around *evaluation reliability for cross-survey
  pulsar-candidate classification*, with five research questions: transfer, evaluation design,
  what is learned, features vs CNN, decision support.
- **Comparison and length.** Use the algorithm comparison (CNN, LR, RF, duty cycle, hybrid/stacked
  ensembles) to meet the course requirement. Target ~12–13 ACM pages.
- **Before a conference submission.** Collect independent, deconfounded data, and get written PSC permission.

---

## 2. Current project and research status (verified 2026-12-13)

| Item | State |
|---|---|
| Repository | Clean working tree on `milestone5-model-selection`; 78 commits; branches `main`, `exp009-cnn-pilot`, `exp010-geometry-audit`, `exp012-plan`, `exp013-injection-benchmark`, `exp014-features-rerun`, `exp015-program`, `extension-milestone1–3`, `track-experiment-outputs`, `add-poster-assets`, `docs/readme-exp009`. Only `main`, `exp009-cnn-pilot`, `docs/readme-exp009` exist on the remote. **EXP-010 onward and the extension have never been pushed.** |
| Tests | Python: **417 OK** (127 s). JS (extension): **146/146** with the local model build. CLAUDE.md's "237" is stale. |
| Protected files | 100/100 unchanged (before and after this audit). |
| Latest experiment | EXP-017 (2026-12-07), interpretation audit of the deployed model. |
| Deployed model | `hybrid_area_rownorm_v1` (Milestone 5); rollback `hybrid_E2`. Model files git-ignored. |
| Independent evaluation (EXP-012) | Blocked/stalled since 2026-12-07; no labelled set frozen; no scores. |
| Documentation drift | `CLAUDE.md` (local, git-ignored) stops at EXP-009/012 and the old binary scope; README ends at EXP-009; `DATA_USE.md` "Use so far: none" is stale; EXP-012 still names `hybrid_E2` as deployed. |
| Local-only material | `CLAUDE.md`, the handoff, `data/psc/raw/` (999 MB cache), `data/raw/` (HTRU1, ATNF), `data/exp012/` (pilot, pastes, feasibility), EXP-009 checkpoints, EXP-010/011/013/014/015 row files, the deployed ONNX model and score reference, `extension/node_modules`. **None is backed up in git**; archive privately with hashes. |
| Environment | Python 3.13.14, torch 2.13.0, numpy 2.5.1, scikit-learn 1.9.0; Apple M5, 32 GB, CPU only; `requirements.txt` unpinned. |
| Human study | Not started (planned February 2027). |

---
## 3. Complete experimental inventory

Each entry is a condensed version of the detailed, fully cited notes in
`research_audit/working_notes/inventory_exp001_008.md`, `inventory_exp009_011.md`,
`inventory_exp013_015.md` and `inventory_exp012_016_017.md`. Every numeric value below was
**recomputed from saved artifacts** by the audit unless marked *(documented only)*.
"Validity" says whether the conclusion survives later evidence.

### Data at a glance

| Set | Rows | Classes (pulsar / RFI / noise) | Used by |
|---|---|---|---|
| HTRU1 batched (public; Parkes 1.4 GHz) | 50,000 train / 10,000 test | 1,194 pulsars in total; test 199 / 9,801 | EXP-001 |
| PSC v1 (`psc_eval_candidates.csv`, frozen) | 150 | 50 / 50 / 50 (AO327) | EXP-002, 003 |
| PSC v2 (`data/psc/source/v2/`) | 1,500 | 500 / 500 / 500 | EXP-004 (rejected) |
| PSC v3 (`psc_eval_candidates_v3.csv`) = v1 ∪ v2 | 1,548 | 500 / 548 / 500 | EXP-005 |
| GBNCC RFI (DM < 1) | 19 | 0 / 19 / 0 | EXP-006, 007 |
| Multi-survey (`psc_eval_multisurvey.csv`) | 2,746 | AO327 500/548/500; GBNCC 300/398/500 | EXP-008 to EXP-017 |
| EXP-012P pilot (local only) | 135 selected rows | AO327: 2 pulsar sources (3 rows) / 50 RFI nights / 5 noise nights; GBNCC: 0 / 25 / 5 | not scored |

Independent units in the 2,746-row sample: AO327 42 pulsar sources, 86 RFI nights, noise from one
night (5 observations); GBNCC 62 sources, 69 RFI nights, noise from one night (19 observations);
2 sources in both surveys (§7.2).

---

### EXP-001 — HTRU1 binary baseline
- **Problem.** Build a small CNN that ranks HTRU1 candidates, as the source model for transfer.
- **Design.** `BaselineCNN` (2 conv blocks, 1 logit, 267,345 parameters) on HTRU1 channels 1–2
  (FvP, TvP), 32×32; binary pulsar vs non-pulsar; BCE with `pos_weight` 48.8; Adam lr 0.001, batch 64
  (recovered from the checkpoint; the record says unrecoverable); seed 42; best checkpoint at epoch 1
  by validation F1 (0.7286). Train/val split from the 5 training batches (803 / 192 pulsars); the
  untouched test batch used once.
- **Results.** Test ROC-AUC 0.9749 [0.9605, 0.9865], PR-AUC 0.7904 [0.7417, 0.8410], F1@0.5 0.7156
  [0.6698, 0.7615], accuracy 0.988, TP/FP/TN/FN 151/72/9,729/48; recall in top 1/5/10% = 0.462/0.889/0.940
  (`outputs/metrics/htru1_test_metrics.json`; intervals new, §7.7). 90% recall after reading 5.7% of the
  batch; 99% after 57.6%.
- **Limitations.** Row bootstrap only (no source identity in HTRU1); 5 test pulsars are byte-identical
  to training pulsars (AUC 0.9757 without them, negligible); single seed; best epoch = 1 suggests the
  model is shallow-trained.
- **Influence / validity.** Valid. The HTRU1 test batch was not used for selection.
- **Files.** `scripts/train_baseline.py`, `scripts/evaluate_baseline.py`, `src/models/baseline_cnn.py`,
  `src/datasets/htru1_dataset.py`, `outputs/models/baseline_cnn_best.pt`, `outputs/predictions/htru1_test_predictions.csv`.

### EXP-002 — First cross-survey ranking (HTRU1 model on 150 AO327 candidates)
- **Problem.** Does the HTRU1 model rank PSC AO327 pulsars above RFI and noise without adaptation?
- **Design.** PSC FvP/TvP resized to 32×32, per-channel [0,1]; 50/50/50 labelled AO327 candidates (v1).
- **Results.** Pulsar vs noise 0.9524 [0.895, 0.992]; **pulsar vs RFI 0.6168 [0.491, 0.740]** (cluster
  bootstrap by `source_group` [0.444, 0.733]); all 50 RFI score ≥ 0.6146 while 10 of 50 pulsars fall below
  it. Per-source figure 0.5773 retracted (→ 0.7611).
- **Limitations.** 150 rows from 28/60 groups; crowd labels; v1 builder no longer reproduces the manifest
  byte-for-byte (manifest frozen).
- **Validity.** Measurements stand; causal reading superseded by EXP-003. The RFI failure is confirmed on
  2,746 rows (source-level 0.540 AO327, 0.375 GBNCC, §7.4).
- **Files.** `scripts/rank_psc_candidates.py`, `outputs/predictions/psc_ranked_candidates.csv`.

### EXP-003 — Domain-shift diagnosis
- **Problem.** Is the RFI failure an input bug or a model failure?
- **Design.** Ruled out transposed axes (D1), phase-bin artefacts, normalisation mismatch (D3); computed a
  duty-cycle statistic on the same inputs.
- **Results.** Duty cycle pulsar vs RFI 0.9356 (pulsar vs noise 0.9688) vs CNN 0.617; "clutter" 0.7674.
- **Limitations.** Duty-cycle, clutter and bin-count results are ad hoc (not produced by
  `scripts/diagnose_psc_domain_shift.py` nor stored in its JSON) — reproduced by the audit but missing as
  artifacts.
- **Validity.** Valid and important: the information is in the input; the failure is model transfer.
  Also the first appearance of the theme "a one-line physical statistic beats the CNN".
- **Files.** `scripts/diagnose_psc_domain_shift.py`, `outputs/metrics/exp003_domain_shift.json`,
  `outputs/figures/exp003_category_comparison.png` (PSC-derived).

### EXP-004 — Diversified 1,500-row sample (parked; no record)
- **Problem.** Replace the 150-row set with a diverse sample.
- **Evidence.** Commit `f376957` message; `data/psc/source/v2/`.
- **Result.** Pulsar sources 27 → 214, RFI 488 rows from 76 nights — but period bands nearly disjoint
  (noise 0.59–319 ms; pulsars 253–5,808 ms; RFI 5,778–13,460 ms; only 9/500 RFI in the pulsar range);
  noise from one MJD. Rejected at the diversity gate; a representative draw was judged infeasible through
  the PSC UI.
- **Influence.** **Critical:** EXP-005 trained on v3 = v1 ∪ this rejected v2 sample the next day; the
  confound detected here propagated into every later sample.

### EXP-005 — Three-class fine-tuning on AO327
- **Problem.** Can adaptation on PSC labels fix the pulsar-vs-RFI failure?
- **Design.** `ThreeClassCNN` (HTRU1 backbone + 3-class head), trained on v3 (1,548 rows), split by
  `source_group` 907/326/315; backbone **not** frozen (record said frozen; corrected).
- **Results.** Pulsar vs RFI 0.9984; pulsar-vs-rest 0.99565; accuracy 0.9587; duty 0.96882.
  "Before" 0.7534 was computed on all 1,048 rows (0.7417 on the same test split).
- **Limitations.** Leaky split (103 of 110 test pulsar rows share a fold group with train/val); "period
  alone 0.956" was a binary in-band rule — RF on log period alone reaches **0.9998**; the in-band "period
  uninformative" check had 18 RFI, 13 from one ~671 ms mode.
- **Validity.** **Invalidated** as held-out performance.

### EXP-006 — Arecibo-trained model on GBNCC
- **Problem.** Does the AO327-adapted model transfer to Green Bank?
- **Results.** On 19 GBNCC RFI (DM < 1; 14 near 60 Hz; 2 MJDs): 17/19 called pulsar; a duty threshold set
  on AO327 rejected 19/19; the un-adapted HTRU1 model also got 2/19, but on different candidates. Later,
  on GBNCC full (1,198 rows): accuracy 0.2905, recalls pulsar 0.98 / RFI 0.136 / noise 0.0 *(markdown only;
  reproduced by inference)*.
- **Validity.** Valid as a collapse demonstration; tiny, single-family RFI set; DM < 1 selection is the
  origin of the GBNCC DM confound.

### EXP-007 — Hybrid ranker (CNN + duty + DM-curve peak, LR fit on AO327)
- **Results.** Every combination containing the CNN still got 2/19 GBNCC RFI right
  (`outputs/metrics/exp007_hybrid_ranker.json`).
- **Limitations.** LR fit on train+val including 406 noise rows with in-sample CNN scores (record says
  "training split only").
- **Validity.** Superseded by EXP-008/011; one sentence in a paper at most.

### EXP-008 — Joint multi-survey training (2,746 rows)
- **Results.** Three-class accuracy 0.9684 AO327 / 0.8458 GBNCC; pulsar-vs-rest AUC 0.9961 / 0.9155;
  duty AUC 0.9726 / 0.8535. Byte-identical regeneration (`scripts/evaluate_psc_multisurvey.py`).
- **Limitations.** `source_group` split (leaky); GBNCC in training (in-domain); accuracy vs AUC mismatch
  in earlier summaries (corrected).
- **Validity.** Reproducible but not independent. **New (A07):** source-independent E1 gives 0.971 / 0.828
  — the leak inflated little; the confound did the damage.

### EXP-009 — Pre-specified source-independent CNN study (72 runs)
- **Problem.** With source-independent folds, does the CNN learn image structure (Claim A), transfer
  across surveys (Claim B), add ranking value (Claim C)?
- **Design.** ATNF psrcat v2.9.0 cross-match with harmonic matching → `source_id`/`fold_group_id`; folds
  never split a pulsar, observation or RFI night; 5 folds × 3 assignments. Arms: E1 (HTRU1 init), E2
  (random init), E3, C1 (row-shuffled images — phase structure destroyed), L1/L2 (cross-survey).
  Baselines: duty on CNN input and native, metadata forests (period+DM, all metadata, geometry/acquisition,
  sigma+χ²), duty forests. Source-level metrics (T, FPR@90%, one-detection AUC), cluster bootstrap,
  Bonferroni across 3 arms, pre-registered decision rules. Recipe: Adam 1e-3, batch 32, 40 epochs,
  best epoch by validation accuracy; seeds 42+100a+k.
- **Results (GBNCC pulsar vs RFI, T).** E1 0.8806, E2 0.8836, E3 0.8202, **C1 0.9178** (C1 beats E1 and E2
  in every assignment: E1−C1 −0.054/−0.038/−0.020); duty CNN input 0.7914, native 0.8581; period+DM 0.9943,
  all metadata 0.9893, geometry 0.9999. AO327: everything 0.94–0.99. Cross-survey L1/L2 below duty.
  Claim C: duty + CNN 0.7913 → 0.8949, +0.1036 [+0.0048, +0.2081]; duty + DM-peak stacked 0.9152 (raw
  forest 0.9177 — two different numbers both reported as "0.915"). Across-assignment SD ≤ 0.010 vs
  bootstrap half-widths ≈0.07.
- **Verdict (pre-specified).** A and B inconclusive, leaning negative; C positive only against the weaker
  baseline.
- **Limitations.** Same 2,746 rows; noise one night per survey; masking effect (filling masked rows cut E1
  GBNCC AUC by 0.159) found post hoc; interval edges move in the 3rd decimal with the bootstrap seed
  ("inconclusive by 0.003" overstates precision); some widened intervals exceed 1.0 (unclipped); manifest
  `mjd` rounded (1,334 rows differ by a day from the cache) — RFI nights come from the cache.
- **Validity.** Valid, reproduced to 4 decimals; every decision rule applied correctly
  (`build_source_folds.py --check` reproduces folds byte-for-byte, zero leaks).
- **Files.** `experiments/exp009_*`, `outputs/exp009/`, `data/psc/identity/`, `data/psc/folds/`.

### EXP-010 — Image-geometry shortcut audit (parts A–B; no training)
- **Problem.** The bilinear 32×32 input encodes native array shape; all GBNCC RFI share one shape. Is the
  CNN ranking by shape? Does bilinear resizing lose pulse information?
- **Design.** Rescore EXP-009 runs on area-resampled inputs; shape probe; within-shape (W), cross-shape (X)
  and gap (G) source-level AUC.
- **Results.** Shape probe recovers shape well above chance (subbands 0.60–0.69 vs 0.25; AO327 key AUC 0.98).
  Duty on area32 0.8836 on GBNCC (= E2) vs 0.7914 bilinear (+0.092 [+0.040, +0.151]). **C1 drops 0.918 → 0.833
  on area32** (C1 ΔT −0.085 [−0.161, −0.018]) — part of C1's edge was bilinear texture/shape. Pre-specified
  B1 shortcut contrast not significant (intervals ±0.2–0.3; 6 within-shape GBNCC sources).
- **Verdict.** "Shortcut not shown" (low power), adopt area32, always report W.
- **Validity.** Valid as stated; low power means the shortcut is neither shown nor excluded — A04 now adds
  evidence that period/shape carries most of the GBNCC CNN signal.

### EXP-011 — Physical-feature baselines vs the CNN
- **Design.** 7 image features on native arrays (`src/psc_features.py`: duty native/area32, profile S/N,
  FvP coherence/coverage, TvP coherence/persistence), 3 DM features (confounded); LR/RF with and without DM;
  hybrid = LR on [CNN log-odds, 7 features, survey flag]; `features_val` twin without the CNN.
- **Results (GBNCC T).** duty_area32 0.8836, LR_img 0.8785, RF_img 0.8749, E2 0.8836, features_val 0.8644,
  **hybrid_E2 0.9157** (AO327 0.9940); hybrid_E2 − features_val +0.0512 [+0.022, +0.087]; with DM features
  0.95–0.97 (confounded). v0 rule correctly selected `hybrid_E2` (only hybrids within 0.02 of best).
- **Validity.** Numbers reproduce; "CNN adds +0.05 with features" later reread by EXP-013/014 as
  not established and plausibly artifact/shape-driven (gain is cross-shape only).

### EXP-012 / EXP-012P — Independent-data plan and pilot
- **Design.** Protocol v1.0 frozen (`aa3ff1b`); four frozen candidates (`LR_v2`, `hybrid_E2`,
  `hybrid_area_rownorm_v1`, `hybrid_robust_pcnn64_v1`; 60 instances, hashes verified); sample-size plan
  (minimum 30 sources per survey); Amendment 1 (single-reviewer pilot, adopted), Amendment 2 (AI-assisted
  provisional labels with an owner audit gate, adopted 2026-12-07), Amendment 3 (relaxed source rule,
  proposed, not adopted).
- **Status.** 674 listing rows imported, 132 AI-graded (agreement with PSC tab 117/132, **not blind** — the
  AI could see the crowd grade), 135 rows selected, **0 owner grades, 0 blind audits, 0 plots fetched, no
  freeze, no scores**. Feasibility audit: ≤3 AO327 and 0 GBNCC unused known-pulsar sources under the strict
  rule (~9 / ~2 under Amendment 3) vs ≥30 needed. Collection stalled since 2026-12-07.
- **Integrity.** Verbal, undated permission; a scripted-paging incident on 2026-12-07 (owner decisions
  pending); `DATA_USE.md` "Use so far: none" is stale.
- **Validity.** Planned but incomplete; not evidence. Its feasibility result is itself a finding (§8 #9).

### EXP-013 — Injection-recovery and invariance benchmark (no training)
- **Design.** Fold a0/f0 held-out rows (521); 370 noise/RFI backgrounds × 31 conditions (Gaussian pulse,
  width 0.02–0.20, profile S/N 3–35; narrowband and bursty variants); invariance edits (phase roll, frequency
  reversal — physics-neutral; fill blank/half-blank/fill masked — artifact edits). One realisation, seed 13013.
- **Results.** S/N₉₀ (w=0.05, noise backgrounds, AO327/GBNCC): hybrid_E2 6.49/6.55; **CNN 13.13/>35**;
  native duty 6.97/7.06. GBNCC frequency reversal: CNN median shift 34.2 points, 86% >10 points, pulsars −43.2;
  hybrid 8.7, 45%. Fill masked FvP: CNN 59%, RFI +39 points. All scorers prefer bursty injections
  (CNN −11.8 at S/N 12 on AO327 noise).
- **Limitations.** One realisation; AO327 noise = 1 observation (row bootstrap anti-conservative); "bursty
  = RFI" ordering is a modelling prior, not physics; broadband and bursty use different random phases.
- **Validity.** Valid, exactly reproducible; exploratory.

### EXP-014 — Features-only vs CNN vs hybrid_E2
- **Results.** Decision "CNN added value not established": W gain GBNCC +0.035 [−0.067, +0.170] (6 shape-matched
  sources); features_val S/N₉₀ 6.41/6.30 (better than the hybrid); hybrid's GBNCC gain is cross-shape only
  (X +0.038 [+0.016, +0.064]); C1 0.918 vs hybrid 0.916.
- **Validity.** Valid; partly a power statement.

### EXP-015 — Coordinated program (Track A robust CNNs, Track B v2 features, Track C data quality)
- **Track A.** 15 CNN configurations, 101 trainings (best of 40 epochs each). Area resampling helps; row-norm
  alone hurts GBNCC (−0.065), with area helps (+0.037); only robust_pcnn64 passes invariance on dev; no
  CNN-only model reaches S/N₉₀ ≤ 8 on GBNCC except one whose dev T collapses (0.762).
- **Track B.** v2 pulse-specific features: best sensitivity and exact invariance, but significant GBNCC
  within-shape loss (twin_v2 − twin_v1 W −0.163); LR_v2 tuned C unstable (0.01–100 across instances).
- **Track C.** Artifact-only forest AO327 T 0.996; GBNCC T 0.988 with W 0.388, X 1.000 (geometry);
  89.8% of AO327 RFI have ≥1 blank subint vs 0.4% of pulsars; 73–93% single-grader labels; RFI period
  families effective ≈7 per survey; "~300 / ~1,000 sources needed" extrapolation unsupported by its curve.
- **Recommendation.** Pre-specified rule → twin_v2 (flagged dominated fallback; never used).
- **Integrity.** Undocumented cross-fit leak (2/30 halves in-sample); 29 configurations on dev; 15 compared
  on test folds; protocol hash not recorded.
- **Validity.** Qualitative conclusions valid on reused rows (338 numbers reproduced).

### EXP-016 — Final model selection from existing evidence (exploratory)
- **Design.** Compare the four frozen candidates on test folds (T, W, X, FPR, one-detection), robustness
  (EXP-013 edits), sensitivity (injection), cost, training dependence; paired cluster bootstrap (2,000).
- **Results.** GBNCC T: LR_v2 0.913, hybrid_E2 0.916, **hybrid_area_rownorm_v1 0.928 [0.879, 0.965]**,
  robust_pcnn64 0.916; only significant contrast: LR_v2 − hybrid_E2 within-shape GBNCC −0.193 [−0.359, −0.040]
  (LR_v2's small AO327 cross-shape losses also exclude 0). hybrid_E2 fails the invariance gate (AO327 phase roll 11%,
  GBNCC frequency reversal 45%); area_rownorm passes (GBNCC phase roll 9.82% vs 10% limit). Decision: deploy
  `hybrid_area_rownorm_v1`, keep `hybrid_E2` as rollback.
- **Integrity.** Replacement screen written after the contrasts (disclosed); overrides the pre-registered
  EXP-012 rule (which selects LR_v2); the candidate was nominated on test-fold evidence in EXP-015.
- **Validity.** A reasonable engineering choice among statistically indistinguishable models; not evidence
  of superiority.

### EXP-017 — Interpretation audit of the deployed model
- **Design.** Pre-written protocol; fold a0/f0 (521 rows; AO327 7 sources/23 RFI nights/1 noise obs; GBNCC
  12/12/3).
- **Results.** Arg-max class recall AO327 0.96/0.80/0.94, GBNCC 0.77/0.76/0.94 (pulsar/RFI/noise); RFI-vs-noise
  ROC 0.88/0.97 (noise one night); physical indicators alone match the label in only ~60% of rows; logit
  decomposition: native duty 24%, CNN 17%, time coherence 14%, frequency coverage 11% …
- **Decisions.** Panel may show "most similar class" and feature descriptions, never per-indicator verdicts.
- **Validity.** Valid for wording decisions; the fold took part in EXP-016's selection.

### Milestones 1–6 (extension) — see §14.
## 4. Major scientific findings and supporting evidence

Confidence scale: **High** — reproduced, multiple independent lines of evidence; **Moderate** —
reproduced, single line or low power; **Low** — suggestive, post hoc or tiny n.

| # | Finding | Why it matters | Evidence | Standalone or supporting | Confidence | Further validation |
|---|---|---|---|---|---|---|
| F1 | **Stricter evaluation reversed the conclusion about model quality** (ladder, §1) | Shows how a plausible ML-for-astronomy pipeline can report 0.998 for a model that mostly reads selection artifacts | EXP-002/005/008/009/010, A02, A04, A07; `figures/fig_estimate_ladder.png` | Standalone (integrative headline) | High for the direction; moderate for the period-stratified magnitude | Repeat on independent data |
| F2 | **The labelled PSC sample is confounded univariately** (DM 1.000 GBNCC pulsar vs RFI; period 1.000 AO327 pulsar vs noise; period 0.963 AO327 pulsar vs RFI; geometry 1.000 GBNCC) | Anyone training on PSC tab exports inherits it; explains F1 | A02.3, EXP-004 (disjoint bands detected), EXP-009 metadata forests, EXP-015 Track C | Supports F1; also a standalone data caution | High | None needed for this sample; check new samples at collection time |
| F3 | **No source-independent evidence that the CNNs learn morphology** (C1 ≥ E1/E2 in every assignment on GBNCC; CNN within period bins 0.68 ≈ C1 0.68; C1's edge partly bilinear texture — falls to 0.833 on area32) | Core negative result; guards against over-claiming | EXP-009, EXP-010, A04 | Standalone | High that it is *not shown*; moderate that it is *absent* | Deconfounded data |
| F4 | **CNNs rely on acquisition artifacts** (GBNCC frequency reversal moves 86% of ranks, pulsars −43 points; masking edits move 59%; filling masked rows cut E1 GBNCC AUC by 0.159) | Explains *what* the shortcut is | EXP-009 (post hoc masking), EXP-013, EXP-015 Track A | Supports F3 | High (reproducible, exact) | Multiple realisations; more nights |
| F5 | **CNNs are insensitive to injected pulses on GBNCC backgrounds** (S/N₉₀ >35 vs ≈7 for duty cycle and hybrids; AO327 13 vs 7) | A model that misses synthetic pulses at S/N 20 cannot be learning pulse shape | EXP-013, EXP-015 | Supports F3/F6 | High (benchmark), with the one-realisation caveat | Multi-realisation, more noise nights |
| F6 | **Physical features match or beat the CNN; hybrids' sensitivity comes from features** | Practical: interpretable, JS-portable, robust; confirms prior literature in a controlled cross-survey setting | EXP-003 (0.936 vs 0.617), EXP-010 (duty area32 = E2), EXP-011, EXP-013/014, A04 (duty+DM-curve forest 0.963 within period bins) | Standalone | High (on this data) | Independent data |
| F7 | **The HTRU1 model does not transfer to PSC RFI**, and the information is present in the input | Negative transfer result, with diagnosis | EXP-002, EXP-003, A03 (CI includes 0.5), A02 (GBNCC 0.375, interval excludes 0.5 — inverted) | Standalone (modest novelty) | High | — |
| F8 | **Source leakage was real but small in effect here** (EXP-008 vs E1: ≤0.02) | Leakage-free splits are necessary but not sufficient | A07; corrections record | Supports F1 | Moderate (recipes differ) | — |
| F9 | **Cross-survey CNN transfer is worse than an untrained statistic** in both directions (GBNCC L1 0.741/L2 0.642 vs duty 0.855; AO327 0.855/0.902 vs 0.966) | Generalisation claim B is negative | EXP-009 Claim B, A02 | Standalone | Moderate (2 surveys only) | More surveys |
| F10 | **Bilinear resizing to 32 bins destroys pulse information** (duty 0.858 native → 0.791 bilinear on GBNCC; area resampling recovers to 0.884) | Preprocessing choice matters as much as architecture | EXP-009, EXP-010 | Supports F6 | High | — |
| F11 | **Model selection on reused folds inflated the deployed model's numbers** (~45 scorers; post-hoc screen; marginal gates) | Methodological honesty; winner's curse | EXP-015, EXP-016, inventory §4 of 013–015 notes | Discussion | High that bias exists; magnitude unknown | Independent data; winner's-curse estimate |
| F12 | **Independent validation is constrained by the data source** (≤3 AO327, 0 GBNCC unused known-pulsar sources) | Explains why the project stops at "exploratory"; shapes future work | EXP-012 feasibility | Discussion | Moderate (depends on access rules) | Alternative data sources |
| F13 | **Decision-support wording can be derived from evidence** (most-similar class supported; single-indicator verdicts not; abstention outside training bands) | Research-to-practice translation | EXP-017, extension | Application | Moderate | Human study |
| F14 | **In-survey ranking works; long tail is expensive** (HTRU1: 90% recall after 5.7% of the batch, 99% after 57.6%; PSC GBNCC: 90% of sources at 8% of negatives for the deployed hybrid — equal to a period+DM lookup) | Frames the practical value honestly | A03, A02.5 | Supporting | Moderate | Realistic prevalence |

**Connections that make a stronger contribution together.**
- F2 + F3 + F4 + F5 + F10 form one argument: the confound explains the scores (F2), the controls show
  the CNN does not need pulse structure (F3), the edits show which cues it uses instead (F4), the
  injections show what it fails to see (F5), and preprocessing explains part of why (F10).
- F6 + F13 turn that argument into a design rule: rank with robust physical features, and explain with them.
- F8 + F11 + F12 form the reliability discussion: what goes wrong even when a project tries hard to do
  things right.

## 5. Negative results and unexpected discoveries

**Negative results (each is reportable and was decision-relevant).**
1. HTRU1 → PSC transfer fails for RFI (EXP-002), and on GBNCC is inverted (0.375).
2. Fine-tuning on Arecibo collapses on Green Bank (EXP-006: 17/19 RFI called pulsar; 0.29 accuracy on GBNCC full).
3. Hybrid logistic regression with the CNN does not rescue it (EXP-007: 2/19).
4. Claims A and B of EXP-009 are inconclusive and lean negative; the shuffled control wins.
5. Cross-survey CNN arms fall below duty cycle in both directions.
6. The CNN's added value beyond features is "not established" (EXP-014); no CNN shows within-shape value (EXP-015).
7. No CNN-only configuration reaches S/N₉₀ ≤ 8 on GBNCC without collapsing (EXP-015 Track A).
8. v2 pulse-specific features are shape-dependent (W −0.163, EXP-015 Track B).
9. EXP-012 cannot be run as designed: the pool of unused known pulsars is exhausted.
10. Every model prefers "bursty" injections over persistent ones (A2 fails for all) — partly a flaw in the
    criterion, which is a prior rather than physics.

**Unexpected discoveries.**
1. A row-shuffled control beats the real CNNs on GBNCC in every assignment (EXP-009).
2. Array shape and acquisition settings alone are perfect on GBNCC (EXP-009/015), and below chance within
   a shape (W 0.41).
3. The period confound was detected (EXP-004) and then silently re-admitted the next day (EXP-005 trained on
   the rejected sample) — a process lesson.
4. EXP-005's "period alone 0.956" check understated the confound; a period-only forest reaches 0.9998 (audit).
5. Fixing the leak barely changed EXP-008's numbers (A07).
6. The no-adaptation HTRU1 model ranks GBNCC RFI above pulsars (A02).
7. RFI is *brighter* than pulsars in this sample (PRESTO sigma T 0.17 AO327; 0.28 GBNCC): S/N-based triage
   would invert the queue.
8. The deployed hybrid's GBNCC false positives are one ~33 ms (≈30 Hz) interference family from 31 nights (A02.7).
9. Area resampling removes most of C1's GBNCC advantage (0.918 → 0.833, EXP-010) — the control itself was
   reading texture/shape.
10. Two "0.915" baselines exist in EXP-009 (stacked 0.9152 vs raw forest 0.9177).
## 6. Evaluation integrity and methodological concerns

### 6.1 Issue-by-issue assessment

| Issue | Where it bites | Evidence | Assessment |
|---|---|---|---|
| **Source leakage** | EXP-005–008 (`source_group` split) | Corrections record: only 14/315 (EXP-005) and 34/543 (EXP-008) test rows from sources absent from training. The pulsar part reproduces (e.g. 103 of 110 EXP-005 test pulsar rows share a fold group with train/val), but the record's definition of the totals is not recorded and the totals could not be reproduced | Real and correctly retracted. **New (A07):** fixing it changed headline numbers by ≤0.02 — the leak was not the main source of over-optimism; confounding was. |
| **HTRU1 ↔ PSC pulsar overlap** | E1 (HTRU1 initialisation) | Cannot be measured (HTRU1 has no identities) | Mitigated: E2 (random init) ≈ E1 on every population. Mention, don't dwell. |
| **Dataset reuse** | Every experiment since EXP-009 | One 2,746-row sample; 3 fold assignments reuse the same rows | Fold assignments are *not* independent replications. EXP-009 protocol already says further runs on these rows "count as no evidence". EXP-010–017 are therefore exploratory by the project's own rule, and their records say so. |
| **Model-selection bias** | EXP-015 → EXP-012 freeze → EXP-016 → extension | ~45 distinct scorers evaluated on these rows; 29 configurations on development data in EXP-015 alone (101 CNN trainings × best-of-40 epochs); 15 compared on test folds; `hybrid_area_rownorm_v1` nominated as "best GBNCC test T" after test results were read; EXP-016's replacement screen written after the contrasts were computed (disclosed); it overrode the pre-registered EXP-012 rule (which selects `LR_v2`); it fails EXP-015's own development rule (gap 0.029 > 0.02); its phase-roll pass is 9.82% vs a 10% limit, single realisation | The deployed model's GBNCC T 0.928 and FPR@90 0.120 are **winner's-curse-affected**; its interval overlaps all other hybrids. It may be described as "a reasonable engineering choice among statistically indistinguishable candidates", never as "the best model". |
| **Undocumented cross-fit leak** | EXP-015 development T for stacked models | `crossfit()` falls back to fitting on the whole validation fold when a half lacks a class: 2 of 30 halves, 383/521 and 437/538 rows scored in-sample | Inflates development T for stacked models; recommendation outcome unchanged; test folds unaffected. Record an erratum. |
| **Epoch selection on the dev fold** | EXP-009/015 CNNs | Best of 40 epochs chosen by validation accuracy on the fold later used for dev T | Optimistic dev T for CNNs, unequal across model types; test folds unaffected. |
| **Class imbalance** | HTRU1 (2% pulsars); PSC sample (near-balanced by construction) | `pos_weight` 48.8 in EXP-001; PSC sample is ~30% pulsar rows | PSC sample prevalence is artificial: precision/queue-size numbers do not transfer to PSC; ROC/FPR-type metrics do. |
| **Confounding (dominant problem)** | All PSC results | A02: period alone 1.000 (AO327 pulsar vs noise), DM alone 1.000 (GBNCC pulsar vs RFI, RFI selected with DM < 1), period 0.963 (AO327 pulsar vs RFI); metadata forests 0.99; array-shape forest 1.000 on GBNCC; noise from one night per survey (EXP-017 count); AO327 RFI in the pulsar band mostly one ~671 ms mode; 89.8% of AO327 RFI have ≥1 blank subint vs 0.4% of pulsars (EXP-015 Track C) | **No result on this sample can distinguish "learns pulsar morphology" from "learns how this sample was assembled".** This is the central limitation and, framed correctly, a central finding. |
| **Shortcut learning** | CNNs | C1 row-shuffled control ≥ real CNNs on GBNCC (0.918 vs 0.881/0.884); GBNCC frequency reversal moves 86% of CNN ranks >10 points (pulsars −43 points); filling masked rows moves 59%; A04: CNNs fall to 0.68 within period bins, as does C1; injection S/N₉₀ >35 on GBNCC for the CNN vs ~7 for duty cycle | Strong, multi-angle, reproducible evidence that the CNNs use acquisition/geometry/period cues. |
| **Preprocessing inconsistencies** | HTRU1 vs PSC; 32-bin resizing | Bilinear 32-bin resizing degrades duty cycle (GBNCC 0.858 native → 0.791 on CNN input); EXP-010 adopted area resampling; HTRU1↔PSC channel alignment is approximate; per-array min–max scaling interacts with blank/masked rows | EXP-003 ruled out the gross bugs (transposed axes, phase-bin artifact, normalisation); information loss from resizing is real and documented. |
| **Incompatible evaluation protocols** | EXP-002 (150 rows, row AUC) vs EXP-008 (accuracy, leaky) vs EXP-009+ (source-level T, 2,746 rows) | Different samples, splits, metrics, label sets | Never put these in one ranking. The estimate-ladder figure shows them *as a sequence of protocols*, with each protocol labelled. EXP-008's duty-cycle 0.9726/0.8535 are AUCs, not comparable with its accuracies. |
| **Statistical uncertainty** | Everywhere | Effective units ≈15–30 per class (A02.1); GBNCC W rests on 6 shape-matched sources; period-stratified GBNCC on 19 sources; AO327 noise = 1 observation in benchmark folds | Use cluster-bootstrap intervals (EXP-009 machinery) for every PSC number; avoid row-level CIs; prefer "no difference shown" over "equal". |
| **Generalisation to unseen sources/surveys** | Claim B | Cross-survey arms L1/L2 below native duty in both directions (GBNCC 0.741/0.642 vs 0.855) | Negative; and no new sources/nights have been tested. |
| **Label quality** | PSC labels | 73–93% of PSC rows have a single grader (EXP-015 Track C); 9 `label_uncertain` rows unreviewed; 33 pulsar rows with no ATNF match; EXP-012P AI grades agreed with the PSC tab on 117/132 but the AI could see the crowd grade (not blind) | Label noise is unquantified; the AI-assisted labels are not independent evidence. |
| **Robustness** | Deployed model | Phase-roll 9.8% (limit 10%); masking edits move 37%; all models prefer bursty injections | Partial; good enough for decision support with caveats, not for automation. |
| **Reproducibility** | — | See §16 | Strong for computation; weak for data access and environment pinning. |

### 6.2 Was an earlier conclusion wrong, and why? (useful in itself)

1. **EXP-005/008 "fine-tuning fixes transfer" (0.998; 0.968/0.846).** Wrong as a statement about
   generalisation. Causes: (a) source leakage through `source_group`; (b) — found by this audit to be
   the larger factor — a sample in which period, DM and array geometry identify the class. The
   discovery path (leak noticed → ATNF identity folds → shuffled control → metadata forests →
   geometry audit → stratification) is itself a methods contribution. Notably, the period confound was
   *detected* at EXP-004 (classes in disjoint period bands; sample rejected) and then *re-admitted* the
   next day: EXP-005 trained on v3 = the rejected v2 sample ∪ v1. EXP-005's own "period alone 0.956"
   check was a binary in-band rule; a random forest on log period alone reaches 0.9998, above the CNN's
   0.9957 (inventory D1–D3). Its "before" AUC (0.7534) was computed on all 1,048 rows rather than the
   test split (0.7417 on the same split). The ladder figure is a worked example of how
   each additional control changed the conclusion (`figures/fig_estimate_ladder.png`).
2. **EXP-002 causal story** (superseded by EXP-003): the RFI failure was attributed to the
   representation; EXP-003 showed the information is present (duty cycle 0.936) and the failure is
   model transfer.
3. **EXP-002 per-source figure 0.5773** — corrected in the record; do not quote.
4. **EXP-005 record "backbone frozen"** — it was not; corrected in `exp005_exp008_corrections.md`.
5. **EXP-009 Claim C "CNN adds value over duty"** (0.791 → 0.895): true only against the weaker
   duty-on-CNN-input baseline; nothing added over duty + DM-curve peak (0.915), and A04 shows the
   CNN's GBNCC contribution is largely period/geometry.
6. **EXP-015 Track C "~300 / ~1,000 sources needed"** — the extrapolation is not supported by its own
   subsampling curve (non-monotone); treat as order of magnitude.
7. **EXP-015 Track C "class recoverable from artifacts alone (0.99)"** — true for AO327; on GBNCC it is
   array geometry (X 1.000, W 0.388), which the record omits.

### 6.3 Claim status classification

**Verified and well supported (reproduced from artifacts; robust across analyses)**
- HTRU1 baseline ranks the HTRU1 test batch well (ROC-AUC 0.975 [0.961, 0.986]; PR-AUC 0.790).
- The HTRU1 model does not separate AO327 pulsars from RFI (0.617 [0.49, 0.74] on 150 rows; source-level
  0.540 on 2,746 rows) and ranks GBNCC RFI *above* pulsars (0.375 [0.289, 0.470]).
- An untrained duty-cycle statistic on the same inputs beats the transferred CNN (0.936 vs 0.617).
- Source leakage existed in EXP-005–008 and was fixed by ATNF identity folds.
- In this labelled sample, period, DM and array geometry each nearly or completely determine class.
- A row-shuffled control matches the CNNs on GBNCC; cross-survey CNN transfer falls below duty cycle.
- The CNNs are sensitive to frequency reversal and masking and insensitive to injected pulses on GBNCC
  backgrounds; physical features carry the injection sensitivity of every hybrid.
- No CNN or hybrid is shown to add value beyond physical features within a shape (W) on this data.
- The browser implementation reproduces the Python scores (≤2.4×10⁻⁶).

**Promising but preliminary**
- The deployed hybrid improves on native duty cycle on GBNCC (+0.069 [+0.026, +0.116]), also within
  period bins (+0.057 [+0.010, +0.174]) — plausibly from multiple physical features, not the CNN.
- Workload: ~8% of GBNCC negatives read to find 90% of pulsar sources (sample prevalence; confounded).
- The model's three-class "most similar" output is roughly right per unit (EXP-017 A1).

**Exploratory (post hoc or on reused rows)**
- Everything in EXP-010–017 and in this audit's §7, including the period-stratified analysis.
- RFI-vs-noise separation (one noise night per survey).

**Invalidated or qualified**
- EXP-005/008 as held-out performance; EXP-002's causal reading; 0.5773; "frozen backbone"; EXP-009
  Claim C as evidence of CNN value; Track C source-count extrapolation.

**Insufficient evidence**
- Any claim that a CNN learns pulsar morphology; any claim of generalisation to new PSC sources,
  nights or surveys; any claim that the tool helps reviewers; "best model".

**Planned but incomplete**
- EXP-012/012P independent evaluation (blocked: ≤3 AO327 and 0 GBNCC unused known-pulsar sources under
  the strict rule; Amendment 3 not adopted; 0 owner grades; 0 plots fetched).
- Expert review of the 9 `label_uncertain` rows. Masking-pattern study beyond EXP-013's edits.
- February 2027 human–AI study (not started; prerequisites in §14).
## 7. Newly calculated metrics and additional analyses

All analyses below are **new to this audit**, read-only with respect to the repository, and
**exploratory**: they reuse the 2,746 EXP-009 rows that every experiment since EXP-009 has
used, and several were designed after the earlier results were known. Scripts live in
`research_audit/scripts/`; aggregate outputs in `research_audit/results/`; row-level
intermediates (plot IDs, per-candidate scores) in the git-ignored
`research_audit/private/` because `DATA_USE.md` forbids adding per-candidate PSC-derived
data to the repository.

Reproduce everything (≈4 minutes on the owner's Apple M5, needs the local `data/psc/raw/`
cache and the git-ignored EXP-009/EXP-012 artifacts):

```bash
.venv/bin/python research_audit/scripts/a01_build_oof_table.py
.venv/bin/python research_audit/scripts/a02_psc_audit_analyses.py --n-boot 1000
.venv/bin/python research_audit/scripts/a03_htru1_exp002_intervals.py
.venv/bin/python research_audit/scripts/a04_stratified_bootstrap.py
.venv/bin/python research_audit/scripts/a05_figures.py
.venv/bin/python research_audit/scripts/a06_consolidated_table.py
.venv/bin/python research_audit/scripts/a07_leakage_contrast.py
```

### 7.1 A01 — one out-of-fold score table for every method (infrastructure)

- **Purpose.** Every later comparison needs every method's *test-fold* score on identical rows.
  No such table existed: per-row hybrid scores were never saved (EXP-016 kept aggregates only).
- **Inputs.** EXP-009 run logits (72 runs), EXP-009 baseline forests (within and cross-survey),
  static statistics recomputed by `scripts/evaluate_exp009.py::static_statistics`, and the four
  frozen EXP-012 candidates (60 instances) re-scored with EXP-016's own scoring path.
- **Method.** Imports the repository's helpers (`read_run_scores`, `arm_scores`,
  `baseline_scores`, `FrozenCandidate`, `stacker_log_proba`); instance `a{a}_f{k}` scores only the
  rows in its test fold. Inference only; nothing fitted.
- **Verification.** The table reproduces every documented source-level figure I checked to the
  third decimal: E1 0.881, E2 0.884, C1 0.918, duty on CNN input 0.791, native duty 0.858,
  metadata forests 0.989/0.994, `hybrid_E2` 0.916, `hybrid_area_rownorm_v1` 0.928 [0.878, 0.968]
  (EXP-016: [0.879, 0.965]; bootstrap draw count differs, 1,000 vs 2,000), `LR_v2` 0.913,
  AO327 values 0.978–0.994. This independently confirms the EXP-009 and EXP-016 records.
- **Output.** `research_audit/private/oof_scores.npz`, `oof_rows.csv` (local only).

### 7.2 A02.1 — effective sample size (`results/a02_sample_structure.json`)

| Survey | Class | Rows | Independent units | Median rows/unit | Max rows/unit | Rows in top-5 units | Effective units (inverse Simpson) |
|---|---|---|---|---|---|---|---|
| AO327 | pulsar | 500 | 42 sources | 4.5 | 62 | 50% | 14.7 |
| AO327 | RFI | 548 | 86 nights | 2 | 109 | 55% | 11.9 |
| AO327 | noise | 500 | 5 observations | 97 | 112 | 100% | 4.9 |
| GBNCC | pulsar | 300 | 62 sources | 2 | 41 | 47% | 16.8 |
| GBNCC | RFI | 398 | 69 nights | 3 | 38 | 32% | 28.2 |
| GBNCC | noise | 500 | 19 observations | 29 | 36 | 34% | 17.5 |

Only 2 pulsar sources appear in both surveys. **Interpretation:** the 2,746 rows behave like
roughly 15–30 independent units per class, and AO327 noise like 5. Any row-level standard error
is several times too small; source/night-clustered intervals (as EXP-009 uses) are mandatory.
(AO327 "noise" counted by observation here; EXP-017 counts noise by night: one night per survey.)

### 7.3 A02.3 — single-variable confounding (`results/a02_confounding.json`)

Row-level ROC-AUC of one raw catalogue value, no model, best direction:

| Task | log period | DM | PRESTO sigma | Overlap |
|---|---|---|---|---|
| AO327 pulsar vs noise | **1.000** | 0.646 | **1.000** | 0% of pulsar rows inside the noise 5–95% period range |
| AO327 pulsar vs RFI | **0.963** | 0.792 | 0.685 | 39% of pulsar rows inside the RFI period range |
| GBNCC pulsar vs noise | 0.814 | 0.627 | **0.980** | |
| GBNCC pulsar vs RFI | **0.958** | **1.000** | 0.593 | RFI DM max 0.715 < pulsar DM min 1.61 |

**Finding.** In this sample, a single number with no learning separates the classes as well as
or better than any model: GBNCC pulsars and RFI are **perfectly separated by DM alone** (a
consequence of the RFI being selected with DM < 1 for EXP-006), AO327 pulsars and noise are
perfectly separated by period alone, and AO327 pulsars vs RFI nearly so by period. PRESTO sigma
runs the "wrong" way for RFI (RFI is brighter than pulsars: source-level T 0.17 AO327, 0.28 GBNCC),
so "bright means pulsar" would fail. This sharpens the EXP-009 statement that "metadata reaches
0.99": the confound is not a subtle multivariate effect, it is univariate and total.

### 7.4 A02.2 — complete source-level table with intervals (`results/a02_source_level.json`)

Typical-detection AUC T (mean of 3 assignments), 95% source/night cluster bootstrap (1,000 draws,
widened for between-assignment variation as in EXP-009), pulsar vs RFI:

| Method | AO327 T | GBNCC T | GBNCC FPR@90% sources |
|---|---|---|---|
| HTRU1 binary CNN, no adaptation | 0.540 [0.414, 0.683] | **0.375 [0.289, 0.470]** | 0.950 |
| E1 CNN (HTRU1-initialised) | 0.979 [0.939, 0.999] | 0.881 [0.813, 0.939] | 0.260 |
| E2 CNN (random init) | 0.981 [0.945, 1.002] | 0.884 [0.823, 0.934] | 0.226 |
| E3 CNN | 0.944 [0.889, 0.984] | 0.820 [0.752, 0.886] | 0.286 |
| C1 row-shuffled control | 0.978 [0.943, 0.997] | **0.918 [0.870, 0.958]** | 0.159 |
| duty cycle, 32-bin CNN input | 0.969 [0.920, 0.998] | 0.791 [0.718, 0.859] | 0.461 |
| duty cycle, native | 0.967 [0.911, 1.000] | 0.858 [0.793, 0.915] | 0.327 |
| forest: duty + DM-curve peak | 0.973 [0.929, 1.001] | 0.918 [0.868, 0.955] | 0.244 |
| forest: period + DM | 0.991 [0.970, 1.004] | 0.994 [0.974, 1.005] | 0.000 |
| forest: all metadata | 0.990 [0.957, 1.005] | 0.989 [0.969, 1.000] | 0.000 |
| **forest: array shape + acquisition only** | 0.937 [0.876, 0.975] | **1.000 [0.999, 1.000]** (W 0.408) | 0.000 |
| `LR_v2` (features only) | 0.983 [0.962, 0.998] | 0.913 [0.859, 0.958] | 0.183 |
| `hybrid_E2` (rollback) | 0.994 [0.980, 1.001] | 0.916 [0.868, 0.952] | 0.164 |
| `hybrid_area_rownorm_v1` (deployed) | 0.989 [0.966, 1.002] | 0.928 [0.878, 0.968] | 0.120 |
| `hybrid_robust_pcnn64_v1` | 0.990 [0.964, 1.003] | 0.916 [0.874, 0.955] | 0.209 |

Paired contrasts (same draws): GBNCC E1 − C1 −0.037 [−0.097, +0.014]; E1 − duty(CNN input)
+0.089 [−0.001, +0.171]; deployed − C1 +0.010 [−0.040, +0.057]; deployed − `LR_v2` +0.015
[−0.022, +0.053]; **deployed − native duty +0.069 [+0.026, +0.116]** (the only CNN-containing
contrast that excludes zero, and it is against the weaker baseline). AO327: no contrast excludes
zero. Cross-survey arms (trained on the other survey, target-only sources): GBNCC L1 0.741, L2 0.642
vs native duty 0.855; AO327 L1 0.855, L2 0.902 vs native duty 0.966. A period+DM forest trained on
AO327 transfers to GBNCC at 0.983 — even the confound transfers.

**New observations.** (i) The no-adaptation HTRU1 model is *worse than chance* on GBNCC pulsar vs
RFI (0.375; interval excludes 0.5) — it ranks GBNCC RFI above pulsars. (ii) A forest that sees
only the array's shape and acquisition settings is perfect on GBNCC (1.000) but below chance
within a shape (W 0.408): array geometry, which PRESTO ties to period, is a complete shortcut on
GBNCC. (iii) Noise results (provisional, one night) favour metadata and sigma (GBNCC sigma alone
0.945; AO327 1.000).

### 7.5 A02.4 / A04 — period-stratified evaluation (`results/a04_stratified_bootstrap.json`)

- **Purpose.** Ask the question the confounding makes unavoidable: *when a pulsar is compared only
  with RFI of similar period, can the model still rank it higher?* A score that mainly encodes
  period (directly or through array shape) should fall toward 0.5.
- **Method.** Within each survey, log-period deciles of the pooled pulsar+RFI rows; AUC over
  pulsar–RFI pairs in the same decile only (ties half); mean over the 3 fold assignments;
  2,000-draw bootstrap over pulsar sources and RFI nights. Defined post hoc → exploratory.
- **Usable data.** AO327: 38 sources, 41 RFI nights, 5,237 same-bin pairs. GBNCC: **19 sources**,
  64 RFI nights, 1,476 same-bin pairs (only 5 of 10 deciles contain both classes).

| Method | AO327 stratified | GBNCC unstratified row AUC | GBNCC period-stratified |
|---|---|---|---|
| E1 CNN | 0.977 [0.929, 0.995] | 0.898 | **0.676 [0.548, 0.859]** |
| E2 CNN | 0.978 [0.936, 0.994] | 0.899 | 0.732 [0.634, 0.852] |
| C1 row-shuffled control | 0.981 [0.944, 0.996] | 0.909 | **0.680 [0.590, 0.795]** |
| duty cycle, CNN input | 0.972 [0.925, 0.993] | 0.811 | 0.848 [0.693, 0.936] |
| duty cycle, native | 0.991 [0.963, 1.000] | 0.862 | 0.825 [0.626, 0.924] |
| forest: duty + DM-curve peak | 0.979 [0.940, 0.995] | 0.951 | **0.963 [0.902, 0.992]** |
| forest: period + DM | 0.968 [0.935, 0.991] | 0.988 | 0.861 [0.775, 1.000] |
| forest: array shape + acquisition | 0.936 [0.880, 0.976] | 0.949 | **0.343 [0.203, 0.656]** |
| `LR_v2` | 0.990 [0.975, 0.998] | 0.898 | 0.758 [0.432, 0.876] |
| `hybrid_E2` | 0.992 [0.973, 0.999] | 0.928 | 0.868 [0.778, 0.976] |
| `hybrid_area_rownorm_v1` (deployed) | 0.985 [0.963, 0.997] | 0.930 | 0.882 [0.779, 0.950] |

Contrasts, GBNCC: deployed − native duty +0.057 [+0.010, +0.174]; **deployed − duty+DM-curve
forest −0.081 [−0.132, −0.039]**; E1 − native duty −0.150 [−0.268, +0.092]; E1 − C1 −0.004.
AO327: E1 − native duty −0.014 [−0.046, −0.002].

**Interpretation.** On GBNCC, holding period roughly fixed removes more than half of the
pure CNNs' advantage over chance (0.90 → 0.68) and their point estimates fall below native duty cycle (interval includes zero), while the
physical-feature scores barely move. The shape-only forest collapses (1.000 → 0.343), which
confirms that this stratification removes the geometry shortcut. The row-shuffled control falls
exactly as far as the real CNNs (0.680 vs 0.676), so its EXP-009 "win" and the CNNs' scores are
both largely period/shape information. The duty+DM-curve forest stays high, but its DM-curve
peak is itself a proxy for the DM < 1 selection, so it is *not* evidence of morphology learning;
the deployed hybrid's stratified 0.882 comes mostly from its physical features (EXP-017: CNN
term ≈17% of the logit). On AO327 nothing changes: there, period is not what the CNN uses, but
AO327 is at ceiling for every method. **Confidence:** moderate. Only 19 GBNCC sources survive
stratification, intervals are wide, the bin count was chosen post hoc (6 bins give the same
ordering: E1 0.803, C1 0.805, native duty 0.844, deployed 0.906), and DM cannot be stratified at
all on GBNCC (no overlap). This analysis is the strongest *new* evidence that the GBNCC CNN numbers
measure period/geometry, and it should be replicated on new data before being claimed.

### 7.6 A02.5 — reviewer-workload view (`results/a02_workload.json`, `figures/fig_workload.png`)

Share of *non-pulsar* candidates a reviewer must also read to find a given share of pulsar
sources (each source counted once, at its best-scored detection), mean of 3 assignments:

| Population | Method | 90% of sources | 95% | 100% |
|---|---|---|---|---|
| GBNCC, RFI + noise | deployed hybrid | **8.1%** | 20.8% | 58.2% |
| | `hybrid_E2` | 11.4% | 34.1% | 67.3% |
| | `LR_v2` | 17.7% | 35.3% | 87.0% |
| | E1 CNN | 26.9% | 38.3% | 91.2% |
| | C1 control | 27.4% | 41.9% | 90.0% |
| | native duty | 24.4% | 38.8% | 92.5% |
| | period + DM forest | 7.7% | 14.4% | 61.8% |
| | HTRU1 CNN, no adaptation | 74.8% | 80.7% | 94.2% |
| AO327, RFI + noise | deployed hybrid | 0.2% | 0.6% | 29.1% |
| | E1 CNN | 1.8% | 5.9% | 80.1% |
| | native duty | 0.0% | 0.0% | 73.6% |
| | HTRU1 CNN, no adaptation | 89.4% | 89.8% | 99.6% |

Precision in the top-k rows (k = number of pulsar rows) on GBNCC pulsar vs all negatives: deployed
0.818, `hybrid_E2` 0.800, E1 0.722, native duty 0.719, HTRU1 0.417.

**Interpretation.** Read as decision support, the deployed hybrid would let a reviewer find 90% of
GBNCC pulsar sources while reading about 8% of the interference and noise — but a period+DM
lookup does as well (7.7%), the last few sources cost most of the queue, and these
fractions depend on this sample's class mix (PSC's real prevalence of pulsars is far lower,
so absolute queue sizes are not transferable; FPR-type fractions are). Treat as illustrative
until the confound is broken. **For EXP-001**, the HTRU1 CNN reaches 90% recall after reading
5.7% of the HTRU1 test batch, 95% after 15.4%, 99% after 57.6% and 100% after 85.6%
(`results/a03_htru1_exp002.json`, `figures/fig_htru1_recall.png`): strong early ranking, long tail.

### 7.7 A03 — uncertainty for the early experiments (`results/a03_htru1_exp002.json`)

- **EXP-001** (stratified row bootstrap, 2,000 draws): ROC-AUC 0.9749 [0.9605, 0.9865], PR-AUC
  0.7904 [0.7417, 0.8410], F1@0.5 0.7156 [0.6698, 0.7615]. HTRU1 has no source identity, so
  repeat detections of one pulsar cannot be clustered: these intervals are likely too narrow.
- **EXP-002** (150 AO327 rows): pulsar vs noise 0.952 [0.895, 0.992]; **pulsar vs RFI 0.617
  [0.491, 0.740] (row bootstrap), [0.444, 0.733] (source_group cluster bootstrap)** — the
  interval includes chance. EXP-002's verbal finding ("no threshold separates them": all 50 RFI
  score ≥ 0.6146, 10 of 50 pulsars below it) is confirmed exactly.

### 7.8 A02.6 — rank agreement between methods (`results/a02_agreement.json`)

Spearman correlation of out-of-fold scores, GBNCC (all rows / pulsars only): E1 vs E2 0.88 / 0.77;
E1 vs C1 0.71 / 0.63; E1 vs native duty 0.44 / 0.41; E1 vs period+DM forest 0.59 / 0.18; deployed
hybrid vs native duty 0.76 / 0.71; deployed vs C1 0.44 / 0.39. AO327: E1 vs C1 0.87. The CNNs and
the shuffled control agree closely; the deployed hybrid's ordering is closer to duty cycle than to
any CNN, consistent with EXP-017's logit decomposition (native duty ≈24% of the decision, CNN ≈17%).

### 7.9 A02.7 / A02.8 — error profile and S/N dependence (`results/a02_error_profile.json`)

Deployed hybrid, scores averaged over assignments; a source is "hard" when >10% of RFI rows score
above its median detection.
- **GBNCC:** 7 of 62 sources are hard (2 carry `label_uncertain`). Their median sigma is 15.5 vs
  21.3 for the rest — the misses are faint pulsars. 67 of 398 RFI rows score above the 10th-percentile
  pulsar row; they come from 31 nights and sit at periods 33.3–34.7 ms (IQR) — one ~30 Hz
  interference family (harmonics of mains-related periodicities are a plausible origin; not verified).
- **AO327:** 2 of 42 sources are hard (both long-period, 2.2–4.6 s, both `label_uncertain`); only 3
  RFI rows score above the 10th-percentile pulsar row.
- Spearman(score, sigma) among GBNCC pulsars: deployed 0.51, E1 0.45, C1 0.34, native duty 0.44.

### 7.10 A07 — how much did leakage inflate EXP-008? (`results/a07_leakage_contrast.json`)

| | AO327 3-class acc. | GBNCC 3-class acc. | AO327 pulsar-vs-rest AUC | GBNCC pulsar-vs-rest AUC |
|---|---|---|---|---|
| EXP-008, `source_group` split (leaky; 316 / 227 test rows) | 0.968 | 0.846 | 0.996 | 0.916 |
| EXP-009 E1, source-identity folds (OOF, all rows, 3 assignments) | 0.971 | 0.828 | 0.990 | 0.908 |
| EXP-009 E2 | 0.962 | 0.816 | 0.990 | 0.904 |
| EXP-009 C1 row-shuffled control | 0.959 | 0.771 | 0.990 | 0.868 |

**Finding (unexpected).** Fixing the source leak barely changed the headline numbers
(differences ≤ 0.02, within the training-recipe difference). The leak was real and had to be
fixed, but it was **not** what made EXP-008 misleading: the near-identical scores of the
row-shuffled control and the metadata forests were. This is a useful methodological point:
a leakage-free split is necessary but not sufficient when the sample is confounded, because
confounders such as period, DM and acquisition geometry generalise across sources.

### 7.11 What could not be calculated reliably

- **Source-clustered HTRU1 intervals** — HTRU1 has no source identity.
- **Realistic review workload** — PSC's true prevalence of pulsars and the composition of
  unlabelled queues are not in the repository; only prevalence-free FPR-type fractions transfer.
- **DM-stratified GBNCC performance** — zero overlap in DM between pulsars and RFI.
- **Calibration** — scores are uncalibrated log-odds by design and the sample prevalence is
  artificial; a reliability diagram would describe the sample, not PSC.
- **Independent-data performance of any model** — EXP-012 has no frozen labelled set (0 owner
  grades, 0 fetched plots).
- **Effect of label noise** — no expert re-labelling exists; 9 `label_uncertain` rows await review.
## 8. Potential scientific contributions

Ranked by strength of evidence × distinctiveness (novelty statements are conditional on the
literature caveats in §15).

1. **A worked demonstration that evaluation design, not model choice, determined the conclusions**
   (strongest; integrative). The same question — "does the model separate pulsars from interference?" —
   was answered 0.998 (leaky, EXP-005), ~0.97/0.85 accuracy (leaky, EXP-008), 0.88 (source-independent,
   EXP-009), ≤ the row-shuffled control (C1), ≤ a period+DM lookup (0.99), ≤ an array-shape lookup
   (1.00 GBNCC), and 0.68 once period is held fixed (A04). Each rung is reproducible from artifacts.
   Supporting: EXP-005–010, EXP-015 Track C, A02, A04, A07. *Independent contribution.*
2. **Quantified confounding in a crowd-labelled pulsar candidate sample** (strong, new numbers). DM alone
   perfectly separates GBNCC pulsars from RFI; period alone perfectly separates AO327 pulsars from noise;
   array geometry alone is perfect on GBNCC; noise comes from one night per survey; 73–93% single-grader
   labels. Supporting: A02.3, A02.4, EXP-009 metadata forests, EXP-015 Track C. *Supports #1; also a
   standalone caution for anyone using PSC labels.*
3. **Shortcut diagnosis toolkit applied to a pulsar CNN** (strong evidence; methods borrowed from
   general ML). Row-shuffled image control, metadata-only and geometry-only forests, within-shape (W) vs
   cross-shape (X) source-level AUC, invariance edits (phase roll, frequency reversal, masking), injection
   recovery, and period stratification. Supporting: EXP-009, 010, 013, 015, A04. *Independent; may be
   the most reusable piece for the community.*
4. **Negative transfer from HTRU1 (Parkes 1.4 GHz) to PSC (327/350 MHz)** with the diagnosis that
   the information survives preprocessing (duty cycle 0.936) and the failure is the model. Supporting:
   EXP-001–003, A03. *Independent but modest (confirms the general pattern of Zhu 2014, Pang 2020).*
5. **Simple physical features match or beat the CNN and carry all of the hybrid's pulse sensitivity**
   (strong; confirms SPINN/PEACE/Lyon rather than discovering). Native duty cycle S/N₉₀ ≈7 vs CNN >35 on
   GBNCC; features-only twin within 0.05 of the hybrid; C1 control matches every hybrid; within period
   bins the duty+DM-curve forest beats every CNN. Supporting: EXP-003, 011, 013, 014, 015, A04.
6. **Source-level evaluation design for repeat detections** (moderate; methodological). Typical-detection
   AUC, FPR at 90% of sources, one-detection AUC, cluster bootstrap over sources and RFI nights,
   ATNF-matched identity folds with harmonic matching. Supporting: EXP-009 protocol,
   `src/psc_source_metrics.py`, `data/psc/identity/`. *Supports #1; reusable.*
7. **Pre-registration with amendments as practised in a student project** (moderate; meta-scientific).
   Frozen protocols, protected hashes, refuse-to-overwrite scripts, dated amendments, and an honest
   record of where pre-registration was overridden (EXP-016). *Supports #1; good for discussion.*
8. **Evidence-driven decision-support design** (weak as science; strong as practice). The extension's
   wording, abstention and hybrid choice follow from EXP-013/014/017. *Application, not contribution.*
9. **Data-availability finding** (moderate; practical). Under strict independence rules, PSC offers
   ≤3 unused AO327 and 0 GBNCC known-pulsar sources (EXP-012 feasibility) — independent validation of
   PSC-trained models is constrained by the data source itself. *Discussion point.*

## 9. Proposed research questions and alternative directions

The evidence supports one overarching problem:

> **When labelled data are small, crowd-sourced and assembled from a few observing nights, what does a
> pulsar-candidate classifier actually learn — and which evaluation practices are needed to find out?**

This is a sharper version of the tentative "reliability and generalizability" topic: the project's most
defensible findings are about *reliability of evaluation*, and its generalisation findings are mostly
negative. I recommend making that the paper's spine.

### Recommended set (five RQs; the first four carry the paper)

| RQ | Question | Evidence | Answer the data supports |
|---|---|---|---|
| **RQ1 — Transfer** | Does a CNN trained on HTRU1 rank PSC AO327/GBNCC candidates without adaptation, and if not, why? | EXP-001, 002, 003; A03; A02 (`htru1` rows) | No for pulsar vs RFI (0.617 AO327; 0.375 GBNCC, worse than chance); yes for pulsar vs noise (0.952). Not a representation failure (duty cycle 0.936). |
| **RQ2 — Evaluation design** | How do the split (row/`source_group`/source identity) and controls (shuffled image, metadata, geometry, period stratification) change the estimated performance of adapted models? | EXP-005–010; A02, A04, A07; ladder figure | Source-identity splits were necessary but changed little (A07); controls changed the conclusion: shuffled control ≥ CNN, metadata ≈1.0, geometry 1.0, period-stratified CNN 0.68. |
| **RQ3 — What is learned** | Which information do the CNNs use: pulse morphology or acquisition/selection cues? | EXP-009 C1, EXP-010, EXP-013 invariance and injection, EXP-015 Track A/C, A04, A02.8 | Predominantly period/geometry/masking cues; weak sensitivity to injected pulses; artifact reliance can be reduced (area resampling, row norm) without accuracy loss, but no CNN shows within-shape value. |
| **RQ4 — Features vs deep models** | Do interpretable physical features match the CNN, and do hybrids/ensembles add value? | EXP-003, 011, 014, 015 Track B, 016; A02 table; A04 | Features ≈ CNN; hybrids ≥ features by small, mostly non-significant margins; all sensitivity from features; within period bins features dominate. Satisfies the course's "compare ≥2 algorithms", feature-engineering, augmentation (Track A) and ensemble (stacker/forests) themes. |
| **RQ5 — Decision support** | What can a reviewer-facing tool honestly claim given RQ1–4? | EXP-016, 017; extension; A02.5 workload | Most-similar class and feature descriptions are supportable; a priority score with abstention is supportable as experimental; effectiveness for reviewers is untested (future work). |

### Alternative groupings

- **A. Methods-first (recommended for a later conference version).** Merge RQ2+RQ3 into "A shortcut and
  leakage audit of pulsar-candidate classifiers"; RQ1 becomes motivation; RQ4 is a result; RQ5 a short
  "implications" section. Best fit for ML-for-science venues.
- **B. Course-first (recommended for CSS 486).** Keep all five RQs; frame RQ4 as the algorithm comparison
  the course requires; RQ5 gives the real-world application; RQ2/RQ3 provide the originality.
- **C. Astronomy-first.** Lead with RQ1 and RQ4 (transfer + features), with RQ2/RQ3 as the reason the
  numbers must be read cautiously. Weaker: these are the least novel parts (Zhu 2014, Pang 2020, SPINN).
- **D. Data-centric.** "Crowd-labelled citizen-science data as ML training data: confounds, label noise
  and the limits of independent validation" (A02.3, Track C, EXP-012 feasibility). A good second paper
  or a discussion section, thin as a standalone paper today.

**One paper or several?** For CSS 486: one paper (B). For publication: one methods paper (A) now; a
separate human–AI paper only after the February 2027 study produces data. A data-centric paper (D)
becomes viable only with new, independently labelled data.

## 10. Potential paper titles

1. *Shortcuts, Leakage and Confounding in Cross-Survey Pulsar Candidate Classification* (recommended)
2. *What Does a Pulsar Candidate CNN Learn? Source-Independent Evaluation and Shortcut Controls on
   Pulsar Search Collaboratory Data*
3. *Reliability and Generalizability of Machine Learning for Pulsar Candidate Ranking: Lessons from
   Transferring HTRU1 Models to Citizen-Science Surveys* (close to the tentative topic)
4. *When Simple Features Win: Physical Baselines, Hybrids and CNNs for Cross-Survey Pulsar Candidate Ranking*
5. *From 0.998 to Inconclusive: How Stricter Evaluation Changed a Pulsar Classifier's Story* (informal;
   poster/talk)

Avoid any title that implies a validated detector, a "best" model, or reviewer benefit.

## 11. Recommended manuscript organization and length

**Recommended length: ~12–13 pages in ACM `sigconf`** (≈9 pages body, ≈1.5 references, ≈2 appendix),
inside the conservative 15-page cap including references and appendices. The content would justify 15,
but the extra pages would mostly repeat robustness detail that fits a table.

| Section | Pages | Content |
|---|---|---|
| Abstract | — | Problem, data, the ladder result, features-vs-CNN, tool, limitations |
| 1 Introduction | 1.0 | Candidate overload; decision support; why cross-survey; contributions list (§8 items 1–5) |
| 2 Background & related work | 1.25 | Pulsar search pipeline and diagnostic plots; HTRU/PSC/AO327/GBNCC; ML for candidates (SPINN, PICS, Lyon, Guo, Lin, Pang); evaluation reliability (shortcuts, leakage, confounding) |
| 3 Data | 0.75 | HTRU1; PSC sample; units table (A02.1); confound table (A02.3); label provenance; data-use constraints |
| 4 Methods | 1.75 | Preprocessing (+ flowchart); models (CNN, three-class head, LR, RF, duty cycle, hybrid stacker — equations); evaluation protocol (identity folds, source-level metrics with formulas, cluster bootstrap); controls (C1, metadata, geometry, period stratification); injection/invariance benchmark; pre-registration |
| 5 Results | 3.0 | RQ1 transfer; RQ2 ladder (main figure); RQ3 shortcut evidence (invariance + injection + stratification); RQ4 algorithm comparison table; RQ5 tool and workload |
| 6 Discussion | 1.0 | What can and cannot be claimed; why leakage-fix was not enough; selection bias in the deployed model; label noise; data scarcity (EXP-012) |
| 7 Limitations & future work | 0.5 | Independent data; deconfounded collection; human–AI study design |
| 8 Conclusion | 0.25 | |
| References | 1.5 | ~35–45 papers |
| Appendix | 2.0 | Full method table with CIs; EXP-013/015 robustness detail; experiment chronology; reproducibility statement |

**Main paper:** EXP-001–003, EXP-005–009 (as the ladder), EXP-010 (geometry, briefly), EXP-011/014
(features vs CNN), EXP-013 (injection/invariance), EXP-016/017 (as the tool's basis), audit A02/A04/A07.
**Appendix:** EXP-015 Tracks A/B/C detail, full source-level table, per-assignment variation, EXP-012 plan
and feasibility (as data-availability evidence), selection count.
**Exclude or one sentence:** EXP-004 (parked, no record — mention only as the first sign of period-band
separation); EXP-007 (subsumed by EXP-008/011); Milestone engineering detail (parity, latency, caching)
beyond one sentence; EXP-012 amendments' procedural detail; the AI-assisted labelling pilot (no results;
mention only if asked).

## 12. Recommended figures, tables and visualizations

### 12.1 Existing figures

| Figure | Verdict |
|---|---|
| `outputs/figures/exp003_category_comparison.png` | Useful for EXP-003 illustration but **contains PSC plot arrays** — needs PSC permission to publish. Replace with HTRU1/synthetic examples. |
| `poster_assets/*.png` (native-resolution PSC FvP/TvP) | Visually strong; **PSC-derived** — permission required. |
| Milestone 6 screenshots (synthetic) | Fine for the tool section (synthetic data). |
| No other result figures exist | Results live in markdown tables; the paper needs new figures. |

### 12.2 Recommended (preliminary versions generated where marked ✓)

| # | Figure/table | Finding | Data | Format | Place |
|---|---|---|---|---|---|
| F1 ✓ | Pipeline + evaluation flowchart (`figures/fig_method_overview.png`) | Method overview; where each control sits | Code/records | Diagram | Main |
| F2 | Example candidates (FvP/TvP), HTRU1 + synthetic injections | What the model sees; why resizing loses information | HTRU1 (public), EXP-013 injections | Image grid | Main |
| F3 ✓ | **Estimate ladder** (`figures/fig_estimate_ladder.png`) | The same question under stricter evaluation | A02, A03, A04, EXP-005/006 | Forest plot with CIs, two panels | **Main (central)** |
| F4 ✓ | Confounding: class distributions of period and DM per survey (`figures/fig_confounding_aggregate.png`, binned shares; array shapes in T1) | Univariate confounds | A02.3 | Aggregate histograms/density (private scatter exists: `private/fig_confounding_period_dm.png`, **do not publish** without PSC permission) | Main |
| F5 ✓ | Injection recovery curves (`figures/fig_injection_recovery.png`; S/N90 in `tables/T4_injection_snr90`) | CNN blind to injected pulses on GBNCC; features sensitive | `outputs/exp013/main/report.json` | Line chart, small multiples | Main |
| F6 ✓ | Invariance edits (`figures/fig_robustness.png`) | Artifact sensitivity; what area/row-norm fixed | EXP-016 report | Grouped bars | Main or appendix |
| F7 ✓ | Workload curves (`figures/fig_workload.png`) | Decision-support utility, with the period+DM reference line | A02.5 | Recall-vs-FPR (log x) | Main (RQ5) |
| F8 ✓ | HTRU1 recall vs share read (`figures/fig_htru1_recall.png`) | In-survey ranking works; long tail | A03 | Line | Appendix (or inset) |
| F9 | Extension panel (synthetic candidate) + architecture | Translation to practice | Milestone 6 | Screenshot + diagram | Main (small) |
| T1 ✓ | Data/units table (`tables/T1_dataset_characteristics`) | Effective sample size | A02.1 | Table | Main |
| T2 ✓ | Main comparison table (`tables/T2_model_comparison`; figure form `figures/fig_model_comparison.png`) | Algorithm comparison | `tables/consolidated_results_annotated.csv` | Table with CIs | Main |
| T3 | Related-work settings table (dataset, split, metric, cross-survey?) | Why numbers are not comparable | literature.md | Table | Main or appendix |
| T4 ✓ | Experiment chronology (`tables/T5_experiment_chronology`) (EXP-001–017: question, change, verdict) | Research process | §3 | Table | Appendix |
| T5 | Claim status (verified/preliminary/invalidated) | Honesty about evidence | §6.3 | Table | Appendix |

Consolidation: F3 replaces separate EXP-002/005/008/009/010 figures; T2 replaces separate EXP-011/014/015/016 tables.

## 13. Missing analyses and experimental gaps

### 13.1 Doable now from existing artifacts (no training)

| Analysis | Value | Cost |
|---|---|---|
| Aggregate confound figure F4 (histograms, no per-candidate points) | High | 1 h |
| Injection recovery figure F5 from EXP-013 report | High | 1–2 h |
| Winner's-curse estimate for the 15-candidate test-fold comparison (bootstrap the max of 15 correlated T's) | Medium | 2 h |
| Per-assignment variation table for main methods | Medium | 30 min (in A02 JSON already) |
| Period-stratified analysis with alternative bin rules and the AO327/GBNCC cross-survey arms | Medium | 1 h |
| Errata note (cross-fit leak; Track C wording; stale CLAUDE.md/DATA_USE.md) | High for integrity | 1 h |

### 13.2 Requires retraining or new data (recommend, do not start without approval)

| Experiment | Justification | Cost | Priority |
|---|---|---|---|
| **Independent test data** (new sources, new RFI nights, noise from many nights; RFI *not* selected by DM) | The only way to move any PSC claim beyond "exploratory". PSC's known-pulsar pool is nearly exhausted (EXP-012), so consider other labelled sources (e.g. public GBNCC/AO327 data releases, other surveys' labelled sets, injected pulsars into real PSC backgrounds) | Weeks; mostly labelling; permission-dependent | **Essential for publication** |
| **Deconfounded training/evaluation**: period- and DM-matched sampling, geometry normalisation (fixed native-bin resampling), training on period-balanced RFI | Tests whether a CNN learns morphology once shortcuts are removed | ~1–2 days CPU (EXP-015 scale: 100 runs took hours) | High |
| **Multiple injection realisations and multi-observation noise** for EXP-013 | Current benchmark: one realisation; AO327 noise = 1 observation | Hours | Medium |
| **Expert relabelling** of `label_uncertain` rows + a random audit sample | Quantifies label noise | Expert time | Medium |
| **Seed variance study** (same config, 5 seeds) | Separate training noise from fold noise | Hours | Low–medium |
| **Human–AI study** (Feb 2027 cohort) | Only route to evidence of practical value | Months; IRB; PSC permission | Future work |

### 13.3 Essential vs optional for the course deadline (Dec 14)

Essential: decide RQs and title; build F1, F3 (done), F4 (aggregate), T1, T2; write; cite verified
literature; prepare ZIP without PSC data. Optional: F5, F6, F7 polish; winner's-curse estimate;
errata. Not before the deadline: anything in §13.2.
## 14. Practical tool evaluation (PSC Candidate Assistant)

Full notes: `research_audit/working_notes/tool_audit.md`. Summary of what is verified:

**What it is.** A Chrome Manifest V3 extension (v0.3.0), loaded unpacked from `extension/`. On a
PSC candidate page, a content script fetches that one plot's JSON with the reviewer's own PSC
session; preprocessing (area resampling, row normalisation, physical features) runs in plain JS;
the CNN runs in the browser through a bundled ONNX Runtime Web; a logistic stacker combines the
CNN log-odds, 8 physical features and a survey flag. Every model file is sha256-checked before
loading. Nothing is stored and nothing leaves the machine (`security.test.mjs`; live network logs
show 0 requests to external hosts).

**What the reviewer sees.** An "experimental priority score" (pulsar log-odds, one decimal,
explicitly "not a probability"); the model's most-similar class (pulsar / interference / noise,
allowed by EXP-017 A1); five plain-language indicators phrased as descriptions relative to training
medians (EXP-017 A3 forbids class verdicts from single indicators); four PSC-style plots; and
"higher than k of n held-out examples" comparisons, shown only when a class has ≥10 examples.
No ranking across candidates, no percentiles.

**Abstention / coverage policy.** Scores are withheld when the telescope is missing/unknown or the
band does not overlap training (e.g. GBT 820 MHz); the reviewer can override ("Compute anyway").
Only AO327 and GBNCC are supported.

**Model.** `hybrid_area_rownorm_v1` (EXP-016), rollback `hybrid_E2`. The deployed model's ONNX,
stacker and score reference are **git-ignored** and can only be rebuilt on the owner's machine
from the local PSC cache; the rollback model is committed.

**Testing.** Python suite: **417 tests, all passing** (run 2026-12-13 by this audit; CLAUDE.md's
"237" is stale). JS suite: **146/146 passing** with the local model build (142 + 4 skipped on a
fresh clone without the git-ignored model). `scripts/verify_exp009_protected.py`: all 100 protected
entries unchanged (run by this audit before and after its work).

**JS–Python parity.** All 2,746 local rows: max score difference 2.4×10⁻⁶, no rank changes.
Live: 9.3×10⁻⁷ (Milestone 3, 12 candidates), 5.4×10⁻⁷ (Milestone 5, 12 candidates). Test
tolerances: 1e-9 features, 1e-6 CNN input, 1e-4 scores. Latency (M5): PSC fetch median 535 ms;
analysis after fetch ~5 ms; model load 176 ms first open.

**Live testing.** Milestone 1 found and fixed 5 integration failures; Milestone 3 none;
Milestone 5 one cosmetic bug. **Every live-tested candidate was in the training/selection data**,
so live tests verify the implementation, not usefulness.

**Known weaknesses.** Milestone 6 (three synthetic prototypes + a consolidated design) is not
deployed; the current panel has a misleading message when a score is withheld and serious
accessibility-check failures. The held-out score reference is clean with respect to training but
**not** with respect to model selection (EXP-016 chose the model on the folds that include the
reference fold). Data use rests on verbal permission; no redistribution permission; a scripted-access
incident (2026-12-07) is recorded in `DATA_USE.md` with the owner's decisions pending. The extension
has never been pushed to any remote, has no license, icons or store listing.

**Effectiveness evidence: none.** No measurement of reviewer accuracy, time, agreement or trust exists,
with any reviewer other than the owner. The only quantitative proxy is the out-of-fold workload
analysis in §7.6, which is retrospective, confounded and uses this sample's prevalence.

**Contribution status.** The extension is careful applied engineering and a credible *vehicle* for
a future study; it is not itself a scientific result. Three of its design choices are directly
evidence-driven and worth one paragraph in a paper: (1) the score is a hybrid whose sensitivity comes
from physical features (EXP-013/014/017); (2) wording rules come from EXP-017 (most-similar class
allowed; per-indicator verdicts forbidden; RFI-vs-noise caveat); (3) abstention outside the training
bands. Those are "research-to-practice translation" points, not novelty claims.

**What the February 2027 human–AI study would need first.** Written PSC permission covering the
study and AI processing; IRB/ethics review and an in-tool consent screen; a distribution channel
other than unpacked install; switchable conditions (no aid / score / score + explanation, ideally
"grade first, then reveal" as a cognitive-forcing arm, Buçinca et al. 2021); consented,
minimal interaction logging (the current design forbids all logging); a way to link to grades the
participant submits on PSC (the extension never sees them); a gold-standard candidate set whose
labels do not come from the same crowd; and pre-registered outcomes (accuracy vs expert labels,
time per candidate, agreement with the AI when the AI is wrong = automation bias). None of this
exists yet; it should be presented strictly as future work.

## 15. Relevant literature and potential research gaps

Verified references (≈50, each with DOI/arXiv, checked against Crossref/arXiv/publisher pages)
are in `research_audit/working_notes/literature.md`, tagged [C] cite-for-fact, [S] supports a
claim, [W] weakens a novelty claim. Key items:

**Pulsar candidate ML (must cite).** Eatough et al. 2010 (MNRAS 407, 2443; first ANN); Bates et
al. 2012 (MNRAS 427, 1052); **Morello et al. 2014, SPINN** (MNRAS 443, 1651; DOI
10.1093/mnras/stu1188 — the HTRU Medlat labelled set; duty-cycle-type features already used);
**Zhu et al. 2014, PICS** (ApJ 781, 117; trained on PALFA, applied successfully to GBNCC — the
strongest prior art for cross-survey use); Lee et al. 2013, PEACE (MNRAS 433, 688; heuristic
ranking evaluated on GBNCC); Lyon et al. 2016 (MNRAS 459, 1104; imbalance, survey-independent
features, HTRU2); Tan et al. 2018 (LOTAAS); Guo et al. 2019 (DCGAN+SVM on HTRU sub-band/sub-int
images); Wang Y.-C. et al. 2019 (RAA 19, 133; CNN on HTRU); Wang H. et al. 2019 (PICS-ResNet, FAST);
Lin, Li & Zeng 2020 (ApJ 899, 104; GBNCC within-survey); Balakrishnan et al. 2021 (MNRAS 505, 1180);
**Pang et al. 2020** (PASP 132, 094502; single-pulse classifiers degrade across surveys and recover
with transfer learning — closest precedent for EXP-006→008); Fu et al. 2025 (MNRAS 544, 4422;
injection benchmarking, multi-telescope). Data: Scaife 2019, HTRU1 Batched Dataset, Zenodo DOI
10.5281/zenodo.3205409 (cite with Morello 2014 and Keith et al. 2010); Rosen et al. 2010 (PSC);
Rosen et al. 2013 (PSC discoveries); Stovall et al. 2014 (GBNCC); McEwen et al. 2020 (GBNCC V);
Deneva et al. 2013 (AO327); Manchester et al. 2005 (ATNF); Ransom 2001 (PRESTO). Note: Lyon 2016 uses
"HTRU 1" for the full 91k Medlat set — define the term.

**Evaluation reliability (frame for the paper).** Geirhos et al. 2020 (shortcut learning);
Lapuschkin et al. 2019 (Clever Hans); Kaufman et al. 2012 and Kapoor & Narayanan 2023 (leakage);
Kapoor et al. 2024 (REFORMS checklist); Zech et al. 2018 and DeGrave et al. 2021 (site/acquisition
confounding in medical imaging — the closest analogue to array-shape shortcuts); Roberts et al. 2017
(grouped/blocked CV); Varma & Simon 2006, Cawley & Talbot 2010 (selection bias); Field & Welsh 2007
(cluster bootstrap); DeLong et al. 1988. A concurrent, unrefereed optical-astronomy audit (arXiv:
2611.06484, Nov 2026) uses the same logic (object-grouped splits, metadata baselines) — cite and
differentiate.

**Human–AI.** Parasuraman & Manzey 2010; Goddard et al. 2012 (automation bias); Bansal et al. 2021;
Buçinca et al. 2021; Lai & Tan 2019; Zevin et al. 2017 (Gravity Spy); Wright et al. 2017 (human +
machine supernova search); Beck et al. 2018.

**Gap assessment (conservative; web search only, not a full ADS review).**

| Aspect | Status |
|---|---|
| CNN on FvP/TvP images; HTRU training | Established (Guo 2019, Wang 2019, Lin 2020) |
| Cross-survey application to GBNCC | Established (Zhu 2014) |
| Cross-survey degradation, recovery with target labels | Established for single-pulse (Pang 2020); our EXP-006→008 is a confirmation in the folded-candidate setting |
| Duty-cycle/width features as strong baselines | Established (SPINN, PEACE, Lyon 2016); our result confirms, not discovers |
| Injection benchmarking | Established (Fu 2025, Künkel 2021) |
| Source-identity (catalogue-matched) grouping in pulsar benchmarks, and measuring its effect | **Possible gap** (moderate confidence); SPINN used random 5-fold over 1,196 detections of 542 pulsars, ungrouped — we cannot claim its numbers are inflated |
| Shortcut controls for pulsar CNNs (row-shuffled image, metadata-only, array-geometry, period stratification, masking edits) | **Possible gap** (moderate); prior radio work used saliency maps |
| Quantifying selection confounds in crowd-labelled PSC data | **Possible gap** (low–moderate); empirical contribution even though methods are standard |
| HTRU → PSC (Parkes 1.4 GHz → 327/350 MHz) negative transfer | Possibly unreported (moderate); empirical, not methodological |
| Three-class pulsar/RFI/noise output for reviewers | Do not claim novelty (search too shallow) |
| Automation bias among citizen-science pulsar reviewers | Unstudied in this domain as far as found; methods standard HCI |
| Browser extension, ONNX in-browser inference, tooling | Engineering, not science |

**Comparison with published numbers.** HTRU1 test ROC-AUC 0.975 / F1 0.716 can be placed next to
published HTRU results only with care: published papers use different subsets (HTRU Medlat full set,
HTRU2 features, HTRU-S LowLat), different class balance, different metrics (often recall/accuracy at
fixed thresholds) and usually ungrouped random splits. A sentence such as "comparable in ranking
quality to image-based HTRU classifiers, which report …" with a table of *settings* (dataset, split,
metric) is defensible; a leaderboard is not. No published PSC AO327 or GBNCC-from-PSC benchmark exists
to compare against.

## 16. Reproducibility and publication readiness

**Strong points (verified by this audit).** Deterministic seeds recorded per run (EXP-009/015
`metadata.json`); refuse-to-overwrite scripts; protected-file hash manifest (100 entries, verified);
EXP-001 metrics regenerate byte-for-byte; EXP-008 evaluation regenerates byte-identically;
EXP-016 reproduces EXP-015 T/W/X with 0.0 difference; inventory agents recomputed 338 EXP-013–015
numbers and all EXP-016/017 headline numbers from artifacts with independent code, all matching;
this audit's A01 table reproduces every EXP-009/016 source-level number it was checked against.

**Problems.**

| Issue | Severity | Detail |
|---|---|---|
| PSC data cannot be redistributed | **Blocking for a public package** | Raw JSON, plot arrays, plot IDs, per-candidate scores are restricted (`DATA_USE.md`). Yet `data/psc/*.csv`, `outputs/exp009/runs/*/scores.csv`, `outputs/predictions/psc_*.csv` and poster PNGs with PSC arrays **are already tracked in git** (acknowledged in `DATA_USE.md`, which forbids adding more). The repository must stay private, or these must be removed and the history purged, before anything is made public or zipped. Owner's decision. |
| Permission is verbal only, undated | High | Ask PSC for a short written confirmation; recommended in `DATA_USE.md` but not done. |
| Scripted-access incident (2026-12-07) | High (ethics) | Owner decisions (keep listings? tell PSC?) not recorded. Must be resolved before publication. |
| Dependencies unpinned | Medium | `requirements.txt` lists 9 packages with no versions. Record the working environment (Python 3.13.14, torch 2.13.0, numpy 2.5.1, scikit-learn 1.9.0; Apple M5, 32 GB) and add a lock file. |
| Git-ignored artifacts | Medium | EXP-009 `best.pt` files, EXP-013/015 row files, the deployed ONNX model and score reference live only on the owner's machine. Archive them privately (with hashes) before anything is lost. |
| Stale documentation | Medium | CLAUDE.md (test count 237 vs 417; no EXP-010–017; still describes the HTRU1→PSC binary scope); EXP-012 still names `hybrid_E2` as deployed; `DATA_USE.md` "Use so far: none" vs 674 listing rows imported and 132 AI-graded; EXP-005 record says frozen backbone (it was not; corrected elsewhere). |
| Undocumented cross-fit leak (EXP-015) | Medium | 2 of 30 cross-fit halves scored in-sample; inflates development T; outcome unchanged. Record as an erratum. |
| Post-hoc selection rule (EXP-016) | Medium | Disclosed in EXP-016 §5.1, but must be stated in any paper. |
| Protocol hash missing (EXP-015) | Low | |
| No code license | Medium for a package | Default copyright; choose a license before distribution. |
| HTRU1 raw batches | Low | Public (Zenodo); not in repo; digest recorded. Provide download instructions. |
| ATNF catalogue | Low | psrcat v2.9.0, sha256 recorded; not in repo. |

## 17. Software package readiness (CSS 486 ZIP)

| Required item | Available now | Needed |
|---|---|---|
| Datasets or links + acquisition instructions | HTRU1: Zenodo link and citation in `DATA_USE.md`; ATNF version/hash | PSC: **do not include data**. Write an access note: PSC data is restricted to authorised participants; list the manifest *schema* and the counts; explain that the PSC parts reproduce only with PSC access. Get the owner's decision on whether the tracked plot-ID CSVs may be in the ZIP (default: exclude). |
| Source code | `src/`, `scripts/`, `tests/`, `extension/` (minus `node_modules`, vendor, git-ignored models) | Select a clean subset; exclude `data/`, `outputs/*/rows`, `research_audit/private/`, any PSC-derived figure. |
| README | `README.md` (good, but ends at EXP-009) | Add EXP-010–017, the extension, the environment, and a "what reproduces without PSC access" section. |
| Technical specifications | Scattered in records | One page: hardware (Apple M5, 32 GB, CPU only), Python/torch/numpy/sklearn versions, runtimes (EXP-001 training minutes; EXP-009 72 runs; full test suite 2 min; audit scripts 4 min). |
| Compile/run/reproduce instructions | Per-experiment commands in records | A single `REPRODUCE.md`: (1) HTRU1 path: download → train → evaluate → EXP-001 numbers (fully public); (2) PSC path: requires access; commands for EXP-009 evaluation and audit scripts; (3) extension: `npm test`, load unpacked. |
| Screenshots of execution | Milestone 6 synthetic screenshots; poster assets | New screenshots: test suite passing, `evaluate_baseline.py` output, extension on a **synthetic or HTRU1-only** example (PSC screenshots show restricted data and need permission). |
| Supplementary materials | `research_audit/` (this audit), experiment records | Include aggregate tables/figures only. |

Bottom line: the **HTRU1 half reproduces publicly today**; the PSC half reproduces only for someone
with PSC access and the local cache. That should be stated plainly in the README and paper.
## 18. Prioritised recommendations

### A. Essential for the CSS 486 submission (deadline 2026-12-14 23:59)

1. **Pick the framing**: course-first grouping (§9 B) with the evaluation-reliability spine; title 1 or 3 (§10).
2. **Core figures and tables** — done on 2026-12-13 (see §20): F1, F3, F4 (aggregate), F5, T1, T2, the
   chronology and the comparability table. Remaining: F2 (example images: HTRU1 and synthetic only), F9
   (extension, synthetic candidate), T3 related-work settings.
3. **Write claims at the right strength** (§6.3). Never: "best model", "learns pulsar morphology",
   "generalises", "helps reviewers", "probability". Always: source-level metrics with cluster-bootstrap
   intervals; the duty-cycle, C1 and metadata rows next to every CNN number; the binary-collapsed pulsar-vs-rest
   AUC next to three-class results.
4. **Disclose**: the reused sample; post-hoc model selection; the cross-fit leak; one-night noise; crowd labels;
   verbal data permission; that the tool is untested with reviewers.
5. **ZIP**: code + README + REPRODUCE + environment + HTRU1 instructions + synthetic screenshots; **no PSC data,
   plot IDs, per-candidate scores or PSC images** (§17). Confirm with the owner before including any tracked
   PSC-derived CSVs.
6. **Cite** only verified references from `working_notes/literature.md`.

### B. High value from existing artifacts (hours, no training)

7. Injection-recovery figure (F5) and aggregate confound figure (F4).
8. Winner's-curse estimate for the 15-candidate test-fold comparison.
9. Errata note covering: EXP-015 cross-fit leak; EXP-005 "before" AUC sample; EXP-005 period check;
   EXP-007 fit set; EXP-009 two "0.915" numbers; unclipped intervals; Track C wording; the
   unreproducible 14/315 and 34/543 totals.
10. Update `CLAUDE.md`, README (EXP-010–017, extension), `DATA_USE.md` ("Use so far"), the EXP-012 "deployed"
    wording. (Documentation edits — owner approval needed; this audit did not change them.)
11. Pin the environment (`pip freeze` into a lock file) and archive git-ignored artifacts with hashes.

### C. Optional improvements if time permits

12. Polish workload and robustness figures; add an HTRU1 example panel; a T3 related-work settings table.
13. Re-run A04 with alternative bin rules and report its sensitivity in an appendix.

### D. Longer term, for a conference submission (needs approval; compute or new data)

14. **Written PSC permission** (research use, AI processing, aggregate publication) and resolve the
    2026-12-07 access incident. *Prerequisite for everything below that touches PSC.*
15. **Independent, deconfounded evaluation data**: new pulsar sources and RFI nights; RFI not selected by DM;
    noise from many nights; period-matched classes; labels from more than one grader. Consider other surveys'
    public labelled data and injections into real PSC backgrounds if PSC's pool stays exhausted.
16. **Deconfounded training** (period/DM-matched sampling, geometry-normalised inputs) to test whether a CNN
    can learn morphology when shortcuts are unavailable. ~1–2 CPU-days at EXP-015 scale.
17. **Benchmark hardening**: multiple injection realisations; multi-observation noise; replace the "bursty"
    criterion with a physics-neutral one.
18. **Expert label audit** (9 uncertain rows + a random sample) to quantify label noise.
19. Target venues to discuss with the professor: an ML-for-physical-sciences workshop paper (methods-first
    framing, §9 A), or an astronomy-computing journal once independent data exist.

### E. Future human-participant research (February 2027 PSC cohort)

20. Design before building: research questions (accuracy vs expert labels, time per candidate, automation bias
    when the AI is wrong, trust calibration), conditions (no aid / score / score + explanation; "grade first,
    then reveal"), consent and IRB, logging, a gold-standard set independent of crowd labels, power analysis,
    and pre-registration (§14). Present strictly as future work in the CSS 486 paper.

## 19. Inventory of newly created files

All under `research_audit/`. Nothing outside this directory was created or modified.

| Path | Purpose |
|---|---|
| `RESEARCH_AUDIT.md` | This report (assembled from `parts/`) |
| `parts/*.md` | Section sources of the report |
| `.gitignore` | Keeps out of git, per `DATA_USE.md`: `private/` (row-level PSC-derived data); the two working notes that contain plot IDs (`inventory_exp001_008.md`, `inventory_exp009_011.md`); raw recomputation outputs (`recompute_*_results.json`, `*_output.json`, `*_output.txt`, `recompute_run.log`); and `export/*.zip`. Extended 2026-12-13 at the owner's request. |
| `scripts/a01_build_oof_table.py` | Consolidated out-of-fold scores for 20+ methods (inference only) |
| `scripts/a02_psc_audit_analyses.py` | Sample structure, confounding, period stratification, source-level table, workload, agreement, error profile |
| `scripts/a03_htru1_exp002_intervals.py` | EXP-001/002 intervals and workload |
| `scripts/a04_stratified_bootstrap.py` | Cluster-bootstrap intervals for the period-stratified AUC |
| `scripts/a05_figures.py` | Preliminary figures |
| `scripts/a06_consolidated_table.py` | Machine-readable consolidated results table |
| `scripts/a07_leakage_contrast.py` | EXP-008 (leaky) vs EXP-009 (source-independent) contrast |
| `results/a02_sample_structure.json` | Units, rows per unit, effective sample size |
| `results/a02_confounding.json` | Single-variable AUCs, overlap |
| `results/a02_period_stratified.json` | Stratified AUCs (6 and 10 bins, period and period+DM) |
| `results/a02_source_level.json` | Source-level T/W/X, FPR@90, one-detection, PR-AUC with intervals, contrasts, cross-survey arms, row-level AUC |
| `results/a02_workload.json` | FPR/queue to find 50–100% of sources; precision@k |
| `results/a02_agreement.json` | Spearman agreement matrices |
| `results/a02_error_profile.json` | Hard sources / high-scoring RFI summaries; score–sigma correlations |
| `results/a03_htru1_exp002.json` | EXP-001/002 recomputation and intervals |
| `results/a04_stratified_bootstrap.json` | Period-stratified AUC intervals and contrasts |
| `results/a07_leakage_contrast.json` | Leak-vs-no-leak comparison |
| `tables/consolidated_results.csv` | 435 aggregate result rows with independence/comparability flags and sources |
| `figures/fig_estimate_ladder.png` | Central figure: one question under stricter evaluations |
| `figures/fig_workload.png` | Sources found vs negatives read |
| `figures/fig_htru1_recall.png` | EXP-001 recall vs share read |
| `figures/fig_robustness.png` | EXP-016 invariance edits |
| `figures/fig_method_overview.png` | F1: pipeline and evaluation-protocol ladder (P1–P4) |
| `figures/fig_confounding_aggregate.png` | F4: binned class shares of log period and DM per survey (aggregate) |
| `figures/fig_injection_recovery.png` | F5: recovery AUC vs injected S/N, 7 scorers, 4 background sets |
| `figures/fig_model_comparison.png` | T2 as a forest plot: every method under P3, with period-stratified AUC |
| `tables/T1_dataset_characteristics.{csv,md}` | Rows, independent and effective units, period/DM quartiles, array shapes |
| `tables/T2_model_comparison.{csv,md}` | T [CI], W, X, FPR@90, one-detection AUC, row ROC-AUC, stratified AUC |
| `tables/T3_ranking_workload.{csv,md}` | Share of negatives read to find 80–100% of sources; precision@k |
| `tables/T4_injection_snr90.{csv,md}` | S/N90 per scorer, survey, background and pulse width |
| `tables/T5_experiment_chronology.{csv,md}` | EXP-001–017: question, protocol, headline, status after audit |
| `tables/T6_comparability.{csv,md}` | Protocol codes and which numbers may be compared |
| `tables/consolidated_results_annotated.csv` | Consolidated table + protocol code + comparability group |
| `results/a09_verification.json` | Protocol/comparability verification (V1–V6) |
| `ERRATA.md` | Errata and corrected conclusions (35 entries, 10 corrected conclusions) |
| `working_notes/inventory_exp001_008.md` (+ `recompute_exp001_008.py`, `_results.json`) | Detailed inventory and recomputation, EXP-001–008 |
| `working_notes/inventory_exp009_011.md` (+ `recompute_exp009_011.py`, `_results.json`, `recompute_run.log`) | Same, EXP-009–011 |
| `working_notes/inventory_exp013_015.md` (+ `recompute_exp013_015.py`, `_output.txt`) | Same, EXP-013–015 (338 numbers re-derived) |
| `working_notes/inventory_exp012_016_017.md` (+ `recompute_exp012_016_017.py`, `_output.json`) | Same, EXP-012/016/017 |
| `working_notes/tool_audit.md` | Extension audit |
| `working_notes/literature.md` | ≈50 verified references, novelty assessment |
| `private/` (git-ignored, local only) | `oof_scores.npz`, `oof_rows.csv`, `oof_coverage.json`, `a02_source_difficulty.csv`, `fig_confounding_period_dm.png` — per-candidate PSC-derived data; **do not share or commit** |

---

## 20. Addendum, 2026-12-13 — errata, remaining figures and tables, protocol verification

**What was added.** All of it lives in `research_audit/`. Nothing outside that folder was changed.
- `ERRATA.md`: 35 errata and 10 corrected conclusions, consolidated from §6 and the working notes.
- Scripts: `scripts/a08_figures_tables.py` (figures F1, F4, F5, the model-comparison forest plot, and tables
  T1–T6) and `scripts/a09_verify_protocols.py` (verification).
- A correction to `scripts/a06_consolidated_table.py`. The four frozen EXP-012 candidates' audit rows (A02
  workload, A04 stratified) were flagged `source_indep`; they are now `reused_selected`, because those models
  were selected on the same test folds. The single-variable confound AUCs are now flagged `no_fit`. The row
  count is unchanged at 435.

**Protocol codes.** Every number now carries one of these codes (`tables/T6_comparability`). **Numbers with
different codes must not be ranked against each other.**

| Code | Protocol |
|---|---|
| P1 | HTRU1 test batch |
| P0 | 150-row AO327 v1 sample, no PSC training |
| P2 | Leaky `source_group` split |
| P2b | 19 GBNCC DM<1 RFI |
| P3 | EXP-009 source-identity folds, reused rows |
| P3-cross | P3, trained on the other survey |
| P3-strat | P3, same-period-bin pairs (audit A04) |
| B | Injection and invariance on fold-0 backgrounds |
| F0 | Single fold a0/f0 |
| P4 | Independent data (none exists) |

**Verification (`results/a09_verification.json`). All six checks pass.**

| Check | Result |
|---|---|
| V1. Audit numbers equal the original reports | 200 values (T, W, X, FPR@90) checked against `outputs/exp009/evaluation/full/report.json` and `outputs/exp016/selection/report.json`. T, W and X match to 1e-9. One FPR@90 differs: duty cycle on the CNN input, GBNCC, 0.461 vs 0.464. That statistic is heavily tied, and EXP-009's FPR@90 breaks ties with a random jitter. Already noted as E-18/E-19-class seed sensitivity. |
| V2. Every consolidated row has a protocol, metric, independence flag and source | 435 rows, 50 comparability groups |
| V3. No comparability group mixes metrics | Accuracy, row AUC, source-level T and stratified AUC are always in separate groups |
| V4. Every value for a model selected on the P3 test folds is flagged `reused_selected` | 95 rows. This check found the a06 flag error above. |
| V5. Injection results compared across EXP-013 and EXP-015 use the same backgrounds | 97 / 109 / 85 / 79 in both |
| V6. Every generated table states its protocol | Yes |

**Reading the new outputs.**
- **`fig_model_comparison.png` / T2.**
  - All methods appear under P3 on the same population. The metadata rows measure confounding; they are not
    targets.
  - The diamonds (period-stratified AUC, P3-strat) compare different pairs, so they show the *drop*, not a
    rank against the dots.
  - New observation: `LR_v2`'s GBNCC stratified AUC is 0.76, below its T of 0.91, so features also lean on
    period on GBNCC. The duty-cycle statistics (0.83–0.85) hold up better, the hybrids sit at 0.87–0.88, and duty + DM-curve peak does best (0.96); that last one uses a DM proxy, so it is partly confounded too.
- **`fig_injection_recovery.png` / T4.**
  - The deployed hybrid's own CNN falls *below* 0.5 on GBNCC RFI backgrounds at S/N 3–12 (0.41–0.47). Injecting a pulse
    makes that RFI look *less* pulsar-like to it.
  - `LR_v2` is the most sensitive scorer on every background.
  - The hybrids' sensitivity tracks duty cycle.
  - These results come from one realisation, and AO327 noise is one observation.
- **`fig_confounding_aggregate.png`.**
  - AO327 has three almost disjoint period bands (noise below 100 ms, pulsars 250–3,000 ms, RFI mostly
    above 5,000 ms).
  - GBNCC RFI sits at DM ≈ 0 and 15–50 ms (2nd–98th percentile).
  - It shows binned class shares only, with no per-candidate points.

**Still not done:**
- F2 (example images, HTRU1 and synthetic only);
- F9 (extension screenshot, synthetic);
- T3 (related-work settings);
- the research-question set — kept provisional for owner review;
- any edit to `CLAUDE.md`, `README.md` or `DATA_USE.md`, held by the owner's instruction.
