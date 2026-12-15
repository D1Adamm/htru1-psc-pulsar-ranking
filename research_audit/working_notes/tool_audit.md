# Tool audit: PSC Candidate Assistant (browser extension)

Audit date: 2026-12-13. Branch `milestone5-model-selection` at `9bd641c`, clean tree.
Read-only: no file outside `research_audit/working_notes/` was changed. `npm test` was
run once with the existing `node_modules` (no install); `git status` was clean before and
after. The Python suite was not run here (the main agent runs it).

Note on data use: `research_audit/` is untracked but not git-ignored. These notes therefore
do not copy per-unit held-out score values, plot IDs or per-candidate numbers, only
aggregates already in committed records.

---

## 1. What it is and what the reviewer sees

A Chrome MV3 side-panel extension, "PSC Candidate Assistant (experimental)", manifest
version 0.3.0 (`extension/manifest.json`). `extension/package.json` says 0.1.0, which is
inconsistent but has no effect. It is decision support only: it does not grade, hide,
reject or submit anything.

The live (deployed `src/`) panel, as of Milestone 5, shows:

| Element | Detail | Source |
|---|---|---|
| Detected plot IDs | IDs found on the PSC page (URL, links, `data-plot-id`, "Plot ID:" text), page's own plot first, up to 100 in a scroll box; badge count on the toolbar icon; manual ID entry | `src/core/detect.js`, `src/content/detector.js`, `src/background/service_worker.js` |
| Candidate facts | telescope, band, array shape, period, DM | `src/core/payload.js` |
| 5 plain-language indicators | Built from 7 EXP-011 image features (`duty_native`, `duty_area32`, `profile_snr`, `fvp_coherence`, `fvp_coverage`, `tvp_coherence`, `tvp_persistence`) plus DM-curve peak fraction: pulse width, profile S/N, consistency across frequency, persistence over time, DM curve. Each shows training-median "typical values" per class (as text). The DM-curve indicator is marked **unvalidated** (training RFI partly selected by low DM) | `src/core/indicators.js`, `src/core/reference_v1.json` |
| Plots | Profile, frequency–phase, time–phase, DM curve; PSC orientation (row 0 at bottom), two phase cycles, masked/blank rows tinted with a count | `src/core/display.js`, `src/sidepanel/plots.js` (Milestone 4) |
| Coverage warnings | major / minor (section 6) | `src/core/coverage.js` |
| "Experimental priority score (hybrid_area_rownorm_v1)" | Stacker pulsar log-odds `log P(pulsar) − log(P(rfi)+P(noise))`, shown to **one decimal**; caption: "Higher means look at it sooner ... not a probability and not a classification". No threshold, colour scale, class label or percentage | `src/sidepanel/render.js:143-190` |
| Held-out comparison | Dot strip of every held-out unit (source / RFI night / noise observation) for the candidate's survey with the candidate marked; sentence "Higher than k of n held-out <SURVEY> <class>" only when a class has ≥ 10 units (`min_units_for_text`), otherwise "Too few ... to compare (n)" | `src/core/interpret.js`, render.js |
| Withheld state | Major coverage warning → score withheld; "Compute anyway" button → dimmed, struck-through score, "Treat it as unreliable", no held-out comparison, no new fetch | render.js:145-157, 176-177 |
| Technical details / diagnostics | model id and run, per-stage timings, cache hits; "Performance diagnostics (this panel only)", collapsed; "Clear cached plots" | `src/core/diagnostics.js`, render.js |

Not shown live (only in the Milestone 6 synthetic prototype): a class headline
("Pulsar-like / Interference-like / Noise-like / Inconclusive"), a Higher/Unclear/Lower
review-priority band, the "why" decomposition. See section 10.

Known live-panel defects recorded but not fixed (`extension/DESIGN.md` §12): the withheld
hint says indicators "still apply" even when the band warning says their typical values may
not (`render.js:155`); axe-core finds serious issues in the live panel (an `aria-label` on a
plain `div`, indicator-caution contrast in light mode) and a missing `main` landmark; no
`:focus-visible`; plots have no ticks; no icons.

## 2. Architecture

```
PSC tab (pulsars.nanograv.org)                    Extension pages
 content script src/content/detector.js            side panel src/sidepanel/*.js
  - detects plot IDs (MutationObserver, 400 ms)      - controller, render, canvas plots
  - imports src/core/detect.js (web-accessible)     - model_runtime.js: vendored ORT + local
  - the ONLY network fetch:                            file reader (fetch(chrome.runtime.getURL))
    GET https://pulsars.nanograv.org/api/            - src/core/*: pure modules (service, LRU,
        psrsearch/plots/<id>/json                      requests, analysis, features, preprocess,
    credentials: same-origin, cache: no-store,        hybrid stacker, coverage, interpret)
    20 s timeout, 32 MB cap, cancellable           service worker: opens panel on toolbar
  - returns JSON to the panel via messaging          click; sets badge count. Handles no PSC data
```

- **Candidate data acquisition:** on request from the panel, the content script fetches the
  plot JSON in the PSC page's own origin with the reviewer's existing session (PSC uses
  ORCID sign-in). One plot at a time, never prefetching or crawling. Retries only for
  transient errors (network, timeout, 408/425/429/5xx), at most 2 retries (600 ms,
  1.8 s); never 401/403/404/non-JSON (`src/core/requests.js`). Concurrent requests for one
  plot are de-duplicated.
- **Inference:** ONNX Runtime Web 1.31.1, wasm backend, single thread, no proxy worker,
  vendored locally into `extension/vendor/ort/` with pinned sha256
  (`vendor-ort.lock.json`, `tools/vendor-ort.mjs`); about 14.8 MB wasm; not committed
  (recreate with `npm ci && npm run vendor`). CSP for extension pages:
  `script-src 'self' 'wasm-unsafe-eval'; object-src 'self'; connect-src 'self'`.
- **Model loading:** `src/core/model_loader.js` + `integrity.js` read each model file by
  extension-local URL and check sha256 (Web Crypto) against `src/core/model_config.js`
  **before** creating a session; tampered/missing/wrong-model files are refused with a
  reviewer-readable message. Warm start on panel open; `model_manager.js` retries 15 s after
  a failure or on "Retry loading the model"; session recreated after an inference error.
- **Caches (memory only, per panel, cleared on close):** candidates LRU (40 plots, 64 MB
  estimated, 30 min TTL; raw JSON dropped after validation) and scores LRU (500 entries,
  30 min). Score keys include `modelKey()` (scorer id, version, first 16 hex of ONNX and
  stacker hashes), so scores from different models never mix. Payload limits: 4096 rows,
  4096 bins, 4 M cells, 100k DM trials.
- **What leaves the machine:** per the code and tests, nothing beyond the reviewer's own GET
  to PSC for the chosen plot (no body). No analytics, CDN, remote code or storage API.
  Enforced by `extension/tests/security.test.mjs` (permissions only `sidePanel` + PSC host;
  exactly one network fetch, to the PSC plot URL, plus one extension-local model read; no
  other host in code; no storage API; core modules pure). Live network audits agree
  (section 8).
- Stale-result protection: generation counter plus cancellation; inference serialized on
  the shared session.

## 3. Preprocessing: JS vs Python, parity and tolerances

| Stage | JS | Python reference |
|---|---|---|
| Features (EXP-011 v1) | `src/core/features.js`, `resample.js` | `src/psc_features.py`, `src/datasets/psc_resampling.py` |
| Deployed CNN input (`area32_rownorm`) | `src/core/preprocess_area_rownorm.js`: per-row robust z (median, 1.4826·MAD, std fallback, blank rows z=0), clip [−4, 12] → [0,1], exact area resample to 32×32, float32 | `src/exp015/preprocess.py` |
| Rollback CNN input | `src/core/preprocess.js`: PyTorch float32 bilinear (align_corners=False) + per-channel min-max | `arrays_to_tensor` |
| Stacker | `src/core/hybrid.js` (StandardScaler + 3-class LR arithmetic, log-sum-exp) | `src/hybrid_e2.py`, `src/extension_models.py` |

Tolerances enforced in tests (`extension/tests/*.mjs`):
- Features vs Python fixtures: **exact** for `duty_native`, `duty_area32`,
  `fvp_coverage`, `tvp_persistence`, `dmc_peak_fraction`; **1e-9** for the rest
  (`features.test.mjs`). Area-resample weights 1e-12.
- CNN input vs Python: **1e-6** per pixel (both models).
- Stacker input and score vs Python: **1e-9**; CNN log-odds 1e-12.
- Full ORT-Web path: logits 1e-4 (deployed: 1e-4 relative, `max(1,|b|)`), score **1e-4**.
- Model-card parity entries asserted ≤ 1e-4.

Recorded parity results:

| Check | Rows | Result |
|---|---|---|
| M2 P1 refit hybrid_E2 stacker vs EXP-011 | 522 | 5.0e-7 (JSON math vs sklearn 7e-15) |
| M2 P2 ORT (Py) vs PyTorch logits, hybrid_E2 | 2,746 | 9.3e-6 |
| M2 P3 end-to-end vs EXP-011 | 522 | 2.4e-6 |
| M2 P4 JS bilinear input, synthetic | 12 (24,576 px) | 1.8e-7 |
| M2 P5 JS stacker | 12 | 3.6e-15 |
| M2 P6 ORT-Web logits / score | 12 | 4.2e-6 / 1.9e-6 |
| M2 P7 extension in headless Brave | 12 | 1.8e-6 |
| M5 P1 stacker copy / JSON math | 2,746 | 7.1e-15 (tol 1e-12) |
| M5 P2 ORT vs PyTorch logits (deployed) | 2,746 | 9.2e-5 abs, **1.5e-5 rel** (logits up to 322; tol 1e-4 rel) |
| M5 P3 exported path vs frozen score | 2,746 | 1.0e-5 (tol 1e-4) |
| M5 P4 held-out fold vs EXP-015 test scores | 521 | 1.0e-5 |
| M5 JS input / stacker, synthetic | 14 | ≤ 1e-6 / ≤ 1e-9 |
| M5 JS full path vs Python on every local PSC payload (`tools/parity_real.mjs`, `perf/m5_parity_real.json`) | 2,746 | score **2.4e-6**, logits 1.2e-4 abs / 7.5e-6 rel, **0 rank displacement** |
| M1 live feature parity | 7 candidates, 70 features | max diff 1e-15 |
| M3 live score parity (hybrid_E2) | 12 | 9.3e-7 (logits 1.9e-6) |
| M5 live score parity (deployed) | 12 | 5.4e-7, 0 rank displacement |
| M5 live rollback parity | 4 | 6.0e-7 |

Parity is strong and well documented. It establishes implementation fidelity only.

## 4. Models, selection, versioning, what is in git

| | Deployed `hybrid_area_rownorm_v1` | Rollback `hybrid_E2` |
|---|---|---|
| CNN | `src/exp015/models.py` baseline, 267,603 params, config `area_rownorm`, run `area_rownorm_a0_f0`, seed 42, best epoch 35 (val acc 0.936) | `ThreeClassCNN`, random init (E2), run `E2_a0_f0_s42`, best epoch 26 (val acc 0.920) |
| Stacker inputs | `[cnn_pulsar_log_odds, duty_native, duty_area32, profile_snr, fvp_coherence, fvp_coverage, tvp_coherence, tvp_persistence, survey_gbncc]`, fit on 528 rows of validation fold 1 (a0) | same features, 528 rows |
| Data splits | folds 2–4 train CNN; fold 1 epoch + stacker; fold 0 untouched (assignment 0, `data/psc/folds/folds_v1.json`) | same |
| ONNX | opset 17, 1,072,513 bytes, sha256 `397f7b5f…` | sha256 `78b88d0f…` |
| **In git?** | **No.** `cnn_area_rownorm.onnx`, `stacker.json`, `score_reference.json` are git-ignored (`extension/.gitignore`), built locally by `python scripts/export_extension_model.py` from the local PSC cache and frozen EXP-012 artifacts (`outputs/exp012/frozen/artifacts/`, also git-ignored). Only `model_card.json` is committed. Reason: DATA_USE.md "no new PSC-derived material" (2026-12-02) | **Yes**, committed in Milestone 2 (`1304dfb`) before that rule: `cnn_e2.onnx`, `stacker.json`, `model_card.json`; its reference `src/core/score_reference_v1.json` is committed |

The ONNX files are present on this machine (deployed files read-only, dated 2026-12-07).
The root `.gitignore` excludes `*.onnx`; `extension/.gitignore` re-includes only
`models/hybrid_e2/cnn_e2.onnx`.

Selection:
- `hybrid_E2` chosen by the EXP-011 pre-specified v0 rule; the pair `E2_a0_f0_s42` chosen
  **by position** (first run in the EXP-009 plan), not by performance.
- `hybrid_area_rownorm_v1` chosen in **EXP-016** (`experiments/exp016_model_selection.md`,
  2026-12-07), explicitly **exploratory, not independently validated**: a choice among the 4
  frozen EXP-012 candidates from existing EXP-013–015 evidence on reused rows, because
  EXP-012 could not collect enough unused known-pulsar sources. The replacement screen
  (§5.1) was **written after seeing the paired contrasts** (disclosed). Key numbers: no
  significant T/W/X difference vs `hybrid_E2` in either survey (AO327 T 0.989 vs 0.994;
  GBNCC T 0.928 vs 0.916; GBNCC FPR@90% 0.120 vs 0.164); main argument is robustness:
  GBNCC frequency-reversal rank movement 45% → 1%, AO327 blank-row fill 32% → 0%; `hybrid_E2`
  fails the owner's A3 invariance gate. GBNCC phase-roll margin 9.8% vs 10% limit. C1
  row-shuffled control matches every candidate's GBNCC T; metadata forests ≈ 0.99
  (confounding). Every model still prefers bursty injections (A2 fails).
- The owner's own EXP-012 rule applied to existing evidence would pick `LR_v2` at stage A;
  it is rejected on an H1-like bound and a significant within-shape GBNCC loss.

Versioning: `MODELS` registry in `src/core/model_config.js` with per-file sha256;
`DEPLOYED_MODEL = MODELS.hybrid_area_rownorm_v1`, `ROLLBACK_MODEL = MODELS.hybrid_E2`;
rollback is a one-line change, and test "M5: hybrid_area_rownorm_v1 is deployed and
hybrid_E2 is the rollback model" fails on purpose after a rollback. `referenceMatches()`
refuses a score reference whose scorer id / ONNX / stacker hashes differ. Model cards state
"not a probability"; a test checks this and that cards hold no plot IDs.

## 5. Inference and ranking; score reference and leakage

Pipeline per candidate: fetch JSON → validate (`payload.js`) → facts + features + coverage +
indicators (`prepareCandidate`) → if coverage policy allows: CNN input → ORT-Web logits →
CNN pulsar log-odds → stacker (9 inputs, survey indicator from telescope: GBT → 1,
Arecibo → 0, other → no score) → pulsar log-odds → `interpretScore`.

There is **no ranking across candidates and no percentile mapping.** Each candidate gets
its own score; the only comparative is "higher than k of n held-out units" (count
comparison, no percentile). A page-level queue with scores exists only in the M6 prototype.

Score reference (`models/hybrid_area_rownorm_v1/score_reference.json`, local): assignment 0
fold 0, label-uncertain rows excluded, 521 rows reduced to one median per unit, values
rounded to 3 decimals. Units: AO327 7 known-pulsar sources / 23 RFI nights / 1 noise obs;
GBNCC 12 / 12 / 3. Text comparisons only for AO327 RFI (23), GBNCC pulsars (12), GBNCC RFI
(12); other classes say "too few".

Leakage assessment:
- **Clean with respect to training and fitting**: fold 0 never trained the CNN, chose its
  epoch, or fit the stacker, for either model pair. The reference is tied to the exact
  artifacts by hash.
- **Not clean with respect to model selection**: EXP-016 chose the deployed model among
  four using test-fold metrics over 3 assignments × 5 folds, which include assignment 0
  fold 0. The reference file's wording ("never used to train, select or fit this model
  pair") refers to epoch selection, not to the EXP-016 choice. Optimism from choosing among
  four is acknowledged in EXP-016 §6 risk 1 but not in the reference caveat. Mild, but
  should be stated in any write-up.
- **Reused-data caveat**: fold 0 is part of the same 2,746 reused rows (two surveys,
  ~7 RFI families each, noise from one night per survey, mostly one grader). The caveat
  string says so.
- **In-training candidates are flattered**: the panel cannot tell whether a live candidate
  was in training (shipping plot-ID lists is ruled out by DATA_USE.md), so training rows
  are compared against held-out units as if new (MILESTONE3.md limitation).
- On AO327, the reference pulsar units and RFI/noise units do not overlap at all; on GBNCC
  one RFI unit sits above most pulsar units. With so few units, any band derived from
  extreme units (as in the M6 prototype's Higher/Unclear/Lower rule) hinges on single
  units.

## 6. Supported surveys, classes and coverage policy (abstention)

Trained on AO327 (Arecibo 327 MHz) and GBNCC (GBT 350 MHz) only; three classes
`[known_pulsar, rfi, noise]`; output collapsed to pulsar log-odds.

| Outcome | Trigger (`src/core/coverage.js`) | Score |
|---|---|---|
| Supported | telescope Arecibo/GBT, band overlaps training, shape and period seen | computed automatically, with held-out comparison |
| Minor warning | array shape (subbands × subints × bins) never in training; period outside the training known-pulsar range for that survey | computed and shown with "Worth knowing" |
| **Major → withheld** | telescope missing; telescope not Arecibo/GBT; observing band with no overlap with the survey's training band (e.g. **GBT 820 MHz drift**, 720–920 MHz) | withheld by default; "Compute anyway" gives a struck-through, out-of-coverage score with no comparison |
| Unsupported | single-pulse plots; image-only legacy plots (no prepfold arrays) | not available; specific message |

Gaps: coverage checks only telescope, band, shape and period; another GBT ~350 MHz survey
would be scored as GBNCC-like. No input-distribution (OOD) detection beyond these rules.

## 7. Documented limitations and failure cases from live testing

Live tests: `extension/LIVE_TESTING.md`, `extension/MILESTONE3.md`, `extension/MILESTONE5.md`,
`extension/perf/m5_live.json`. All on the owner's PSC session, owner signed in; Claude never
entered credentials; no grades submitted.

**Milestone 1 (2026-12-01, Brave, from `fda33c4`, fixes in `595fbec`):**
- 5 failures found and fixed: detection on candidate pages; detection on activity/survey
  lists (first fix wrongly matched member numbers, caught); panel not following same-tab
  navigation; stale results after an error; technical message for image-only/single-pulse
  plots. Plus lists capped at 12 → now up to 100.
- Passes: load, authorized fetch, facts/indicators/plots, coverage warnings, chip
  switching from cache, manual entry, tab switching.
- Network: 1,078 requests over ~13 min; 104 from the extension's panel/worker, **0 to any
  external host**. The harness (not the extension) fetched 50 plots in a row from a 50-row list.
- 7 candidates, 70 features, max diff 1e-15.

**Milestone 3 (2026-12-01, Chrome 158):** 12 live candidates (AO327 + GBNCC × 3 classes ×
2), score diff 9.3e-7; GBT 820 withheld; single-pulse message; rapid switching (4 clicks
within ms, 2 navigations 0.3 s apart) no stale result; side panel 24 requests, all extension
files. No failures recorded.

**Milestone 5 (2026-12-07, Chrome 158):** 19 candidate-page loads, 3 list pages, 21 plot-JSON
GETs from the extension. 12 candidates (2 pulsar / 2 RFI / 2 noise per survey, seed
20261207), all scored automatically; parity 5.4e-7, 0 rank displacement; minor
period warning on 4 AO327 RFI/noise candidates; GBT 820 withheld; image-only, 404,
missing-model, tampered-stacker (refused by hash), rapid switching all pass; rollback and
restore both pass (rollback 4 candidates 6.0e-7). **1 cosmetic bug** (doubled period in a
reason) fixed in `src/core/service.js`. Side panel and worker: 0 network requests.

**All 12 M3 and all 12 M5 live candidates were in the models' training/selection data:
implementation checks, not performance estimates.**

Live timing (M5, 12 candidates): PSC fetch median 535 ms (max 1,498); CNN input 2.2 ms
median; inference 0.5 ms (9.0 ms first call); whole analysis after fetch ~5 ms (max 18);
total median 544 ms; model load 176 ms first open, 91 ms after reload. Node benchmark on
2,746 payloads: deployed model score median 1.65 ms / p95 8.32 ms.

Not done / not verified: Edge and Brave live with the current build; single-pulse plot not
met in the M5 run; memory only measured in headless Brave (JS heap +4.1 MB, wasm 16 MB);
screen readers, touch; Exemplars and membership-gated surveys.

Scientific limitations repeated in every record: reused AO327/GBNCC data; limited RFI types;
noise from one night per survey; 9 label-uncertain rows pending expert review; C1 shuffled
control matches the CNN hybrids on GBNCC; metadata ≈ 0.99 shows confounding; bursty
preference persists; DM indicator unvalidated.

## 8. Testing

**JavaScript (`cd extension && npm test` = `node --test "tests/*.test.mjs"`): run during
this audit (2026-12-13), Node v26.4.0, existing node_modules, local model build present:
146 tests, 146 pass, 0 fail, 0 skipped, ~20 s.** `git status` unchanged. Matches
MILESTONE5.md (146 with local build; 142 pass + 4 skipped on a fresh clone without the
deployed model files). History: M4 114 tests; M5 145 at `d32af8f`, 146 after live test.

Files: `core.test.mjs`, `features.test.mjs`, `hybrid.test.mjs`, `m3.test.mjs`,
`m4.test.mjs` (largest, 669 lines), `m5.test.mjs`, `security.test.mjs` (tests are partly
generated per fixture, so static `test(` counts are lower than 146).

Fixtures are synthetic: `tests/fixtures/features_v1.json` (12 cases),
`hybrid_e2_v1.json`, `hybrid_area_rownorm_v1.json` (12 M2 payloads + zero-MAD,
blank-plus-spiky, unseen telescope). Generated by `scripts/make_extension_fixtures.py`,
`make_hybrid_e2_fixtures.py`, `make_extension_model_fixtures.py`; reference by
`make_extension_reference.py`, `make_score_reference.py`.

**Python:** extension-related tests `tests/test_extension.py` (6 defs; regenerates/checks
fixtures and runs the JS suite), `tests/test_extension_models.py` (10),
`tests/test_hybrid_e2.py` (6); need `requirements-extension.txt` (`onnx==1.23.2`,
`onnxruntime==1.31.1`). Last recorded full suite: **417 tests OK (2026-12-07, `400cc2a`
commit message and MILESTONE5.md)**. CLAUDE.md's "237 passing" is stale. (Not run here.)

Other tools: `tools/parity_real.mjs` (local-only real-payload parity, aggregates),
`tools/bench.mjs` (synthetic perf), `tools/design-check.mjs` (axe-core 4.14.1 screenshots),
`tools/preview-server.mjs` (127.0.0.1:8765 synthetic preview).

## 9. Milestone history

| Commit | Date | Milestone |
|---|---|---|
| `fda33c4` | 2026-11-22 | M1: side panel, detection, authorized fetch, indicators |
| `595fbec` | 2026-12-01 | M1 live-test fixes (branch `extension-milestone1`) |
| `1304dfb` | 2026-12-01 | M2: `hybrid_E2` ONNX export, parity P1–P7, vendored ORT (branch `extension-milestone2`) |
| `fa307ff` | 2026-12-01 | M3: reviewer-facing score, coverage policy, held-out reference |
| `3521351` | 2026-12-01 | M3 live test record (branch `extension-milestone3`) |
| `e777f60` | 2026-12-02 | M4: LRU caches, request de-dup/cancel/retry, model versioning, PSC-style plots (on `exp012-plan`) |
| `d32af8f` | 2026-12-07 | EXP-016 / M5: deploy `hybrid_area_rownorm_v1`, `hybrid_E2` rollback |
| `271b137` | 2026-12-07 | M5 live PSC test |
| `00cc4b2` | 2026-12-07 | M6 design system (DESIGN.md, axe-core check) |
| `400cc2a` | 2026-12-07 | M6: three synthetic prototypes, critiques, screenshots |
| `9bd641c` | 2026-12-08 | EXP-017 interpretation audit + consolidated M6 "assistant" prototype (synthetic) |

None of these commits is on `main` (`main` = `c59a7da`, 2026-11-22) or on any remote
branch: the extension has **never been pushed**. Remote repo is **private since
2026-12-07** (`docs/repository_sync_plan.md`; `gh repo view` → PRIVATE).

## 10. Milestone 6 design prototypes

- `extension/design/prototypes/`: three directions (Inspector, Workspace, Readout) and the
  chosen consolidated **`assistant/`** (Overview / Signals / Details). All **synthetic**:
  fixtures from `tests/fixtures/`, scores replayed from committed fixture outputs (no ONNX
  loaded), held-out dots are **synthetic stand-ins**, served only on 127.0.0.1.
- **Not deployed:** `src/`, `manifest.json`, models and tests untouched; nothing in the
  prototypes is loaded by the manifest. The live panel is still the Milestone 5 UI with the
  §12 gaps.
- The assistant uses the **rollback** `hybrid_E2` by default (its stacker is committed); with
  the deployed model it cannot show the "why" because that stacker is local only.
- New interpretation layer, from EXP-017 (exploratory, fold 0, 521 rows): headline = stacker
  arg-max class (unit recall 1.00 / 0.94 / 1.00; row recall AO327 0.96/0.80/0.94, GBNCC
  0.77/0.76/0.94); "Inconclusive" when indicator majority, band or coverage disagree;
  review-priority band Higher/Unclear/Lower from held-out units; "why" = exact two-term
  split of the logistic logit difference; indicators shown only against training medians
  (nearest-median matches label only 47–68%).
- Checks: three directions 336 renders 0 axe violations; assistant 197 renders 0
  violations; heuristic scores 30/32/31 of 40 (one reviewer, from screenshots). Not tested:
  screen readers, touch, real reviewers.
- Status: recommendation and prototype only; "the choice is the owner's"; Milestone 4/6
  extension work "on hold again since 2026-12-07" per CLAUDE.md.

## 11. Deployment readiness and data-use constraints

- **Distribution: local unpacked only.** No Chrome Web Store listing, packaging, icons, or
  store-related material anywhere in the repo. Install needs Developer mode,
  `npm ci && npm run vendor` (Node 20+), and, for the deployed model, `python
  scripts/export_extension_model.py`, which needs the owner's **local PSC cache and frozen
  EXP-012 artifacts**. So in practice **only the owner's machine can run the deployed
  model**; anyone else gets either indicators only or the committed `hybrid_E2` rollback.
- README: "development build, not published. It is not yet approved by PSC for
  distribution."
- **DATA_USE.md (status 2026-12-07):** research use of PSC data rests on **verbal**
  permission from the person who runs PSC (date of conversation not recorded; no written
  record; a confirming email is "recommended"). **No permission (written or verbal) to
  redistribute PSC-derived data**; "add no new PSC-derived material to the repository".
  The `hybrid_E2` weights (fitted on PSC labels) are already in unpushed history; whether
  distributing model weights needs PSC permission is open. **No code license** chosen.
  The "AI-assisted browser review" confirmation does not claim PSC was told about AI
  processing. An **access incident** is recorded: Claude paged PSC listings with in-page
  scripts (98 pages ~0.4 s apart, plus earlier loops) contrary to the rules; decisions on
  keeping listings and telling PSC are pending.
- Unvalidated browsers: Edge and Brave (current build) not tested live; Chrome 158 is.

## 12. Evidence of practical effectiveness

**None.** There is no measurement of reviewer time, decision accuracy, agreement, trust,
discovery yield, or usability with any reviewer other than the owner, and no study design
for it. Every live test was an implementation check on 12 candidates that were in training.
The records say this repeatedly ("Implementation validation is not scientific validation";
"Nothing here shows the score is useful on new PSC candidates"). The only scientific
evidence for the score is reused-data cross-validation (EXP-011/015/016) where a row-shuffled
control matches the CNN hybrids on GBNCC and metadata alone reaches ~0.99. The new-data test
(EXP-012) is blocked by too few unused known-pulsar sources. Latency evidence: ~5 ms
analysis after a ~0.5 s PSC fetch, so the tool would not slow review.

## 13. Research contribution vs applied engineering; needs for a human–AI study

**Assessment:** the extension is mainly **applied engineering**, done carefully: client-side
inference with hash-pinned artifacts, strict privacy (no telemetry, no storage), exact
Python↔JS parity, coverage-gated abstention, held-out-unit reference instead of fake
probabilities, exact logistic "why". These design choices (honest uncertainty display,
abstention, in-browser no-exfiltration inference for a citizen-science platform) are
potential contributions **only once evaluated with users**. The scientific findings live in
EXP-009–017 and are largely negative/inconclusive about image learning.

**What a Feb 2027 PSC-cohort human–AI study would need from the tool (none exists today):**
1. **Written PSC permission** covering the study, AI assistance shown to participants,
   distribution of the extension and of PSC-derived weights to participants, and logging;
   ethics/IRB review if participants are students/minors (PSC has school cohorts); a
   **consent screen** in the extension; a code license.
2. **Distribution path**: Chrome Web Store unlisted/private listing or enterprise policy
   (unpacked + Developer mode is unrealistic for a cohort); icons; ship model weights in
   the package (currently impossible for the deployed model under DATA_USE.md), or fall back
   to committed `hybrid_E2`.
3. **Experimental conditions**: a remote/assigned config to switch arms, e.g. no panel vs
   indicators-only (`indicators-only` scorer already exists) vs score + held-out reference
   vs the M6 assessment UI (not yet in `src/`); randomization per participant or per
   candidate; frozen model per arm (the hash-pinned registry supports this).
4. **Logging**: currently **forbidden by design** (`security.test.mjs` asserts no storage API,
   one fetch only; diagnostics hold no plot IDs). A study needs opt-in, consented,
   pseudonymized event logs (plot ID or hash, displayed score/band, arm, time on candidate,
   panel views, "Compute anyway" clicks) stored locally with participant-initiated export,
   or a sanctioned endpoint; this requires changing the security tests and CSP deliberately.
5. **Outcome linkage**: the extension never sees the grade a reviewer submits on PSC; the
   study needs PSC's own grade export or a post-hoc join, plus ground truth (known pulsars,
   later confirmations) and blinding against EXP-012 labelling.
6. **Pre-registration** of outcomes (time per candidate, sensitivity to injected/known
   pulsars at fixed review budget, over-reliance/automation bias when the score is wrong),
   and handling of candidates outside coverage (score withheld) and in-training candidates.
7. **Fix known live-panel issues** first: misleading withheld hint, axe serious issues,
   Edge/Brave live checks.

## Key file paths

- `/Users/madamk/htru1-psc-pulsar-ranking/extension/manifest.json`
- `/Users/madamk/htru1-psc-pulsar-ranking/extension/README.md`, `LIVE_TESTING.md`,
  `MILESTONE2.md`–`MILESTONE5.md`, `DESIGN.md`
- `/Users/madamk/htru1-psc-pulsar-ranking/extension/src/core/model_config.js`
- `/Users/madamk/htru1-psc-pulsar-ranking/extension/src/core/coverage.js`, `interpret.js`,
  `preprocess_area_rownorm.js`, `hybrid.js`
- `/Users/madamk/htru1-psc-pulsar-ranking/extension/src/content/detector.js`
- `/Users/madamk/htru1-psc-pulsar-ranking/extension/src/sidepanel/render.js`
- `/Users/madamk/htru1-psc-pulsar-ranking/extension/models/*/model_card.json`
- `/Users/madamk/htru1-psc-pulsar-ranking/extension/perf/m5_live.json`, `m5_parity_real.json`
- `/Users/madamk/htru1-psc-pulsar-ranking/extension/design/prototypes/README.md`,
  `design/reviews/2026-12-07-m6-*.md`
- `/Users/madamk/htru1-psc-pulsar-ranking/experiments/exp016_model_selection.md`,
  `exp017_results.md`
- `/Users/madamk/htru1-psc-pulsar-ranking/DATA_USE.md`,
  `/Users/madamk/htru1-psc-pulsar-ranking/docs/repository_sync_plan.md`
- `/Users/madamk/htru1-psc-pulsar-ranking/scripts/export_extension_model.py`,
  `make_score_reference.py`, `src/extension_models.py`, `src/hybrid_e2.py`
