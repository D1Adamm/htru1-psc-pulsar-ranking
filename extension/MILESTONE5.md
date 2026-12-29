# Milestone 5: the EXP-016 model in the extension, with hybrid_E2 as rollback

**2026-12-07.** Milestone 5 combines the final model selection with the extension
integration.
- **Selection:** `experiments/exp016_model_selection.md`. It is exploratory: existing
  EXP-013 to EXP-015 evidence only, no independent validation.
- **Deployed:** `hybrid_area_rownorm_v1`, the frozen EXP-012 candidate, instance `a0_f0`.
- **Rollback:** `hybrid_E2` (Milestones 3–4), byte-identical and tested on every run.

Nothing was trained or refitted, no PSC data was collected, nothing was pushed,
published or deployed.

> **Update, 2026-12-29:** `DATA_USE.md` was removed and the current model's files are
> committed, by the owner's decision. The notes below about keeping them out are history.

## 1. What the reviewer sees

- **The same kind of score:** an uncalibrated pulsar log-odds from a three-class stacker.
  Higher means look sooner, and it is not a probability.
- **The model's name** appears in the label: *Experimental priority score
  (hybrid_area_rownorm_v1)*.
- **The notes** say it was chosen in EXP-016 from reused AO327/GBNCC data only, that the
  choice is exploratory, and that it is not confirmed on new data.
- **The held-out comparison** ("higher than k of n held-out … sources") uses this model's
  own reference. It is built from the same untouched fold as before (assignment 0,
  fold 0): 521 rows, reduced to one value per source, RFI night or noise observation.
  `referenceMatches` refuses a reference made with other artifacts, so `hybrid_E2`'s
  reference can never interpret the new score.
- **The coverage policy, features, indicators and plots** are unchanged.

The score scale differs from `hybrid_E2`'s, so a number seen under one model must not be
compared with a number from the other. Cache keys include the model, so the panel never
mixes them.

## 2. What changed

| Area | Change |
|---|---|
| Preprocessing | `src/core/preprocess_area_rownorm.js` ports `src/exp015/preprocess.py` (spec `area32_rownorm`): (1) robust per-row normalization (median, 1.4826·MAD, std fallback, blank rows neutral, clip [−4, 12] → [0, 1]); (2) exact area resampling to 32 × 32; (3) float32. The median uses exact selection instead of a full sort, so it returns the same values faster; a test compares it with a sorted median on 2,000 random rows with ties. `preprocess.js` (`hybrid_E2`'s input) is untouched |
| Features | None. Both models use the EXP-011 v1 image features (`features.js`, unchanged) |
| Scorer | `src/core/scorers/hybrid_cnn.js` holds the session handling, serialization, recovery and timing that `hybrid_e2.js` had. `hybrid_e2.js` and `hybrid_area_rownorm.js` are thin wrappers with their own id, label, notes and input function. `hybrid_E2`'s outputs are unchanged: its Milestone 2 fixtures still pass |
| Stacker check | `validateStacker(stacker, featureVersion, scorerId)` now checks that the stacker belongs to the named model |
| Model registry | `src/core/model_config.js`: `MODELS` (both entries, frozen), `DEPLOYED_MODEL = MODELS.hybrid_area_rownorm_v1`, `ROLLBACK_MODEL = MODELS.hybrid_E2`. Each entry lists its files (ONNX, stacker, score reference, card) and their sha256 |
| Integrity | `src/core/integrity.js` and `src/core/model_loader.js`: the panel reads each model file from the extension package and checks its sha256 **before** creating a session. A changed byte, a missing file or a stacker for another model is refused with a reviewer-readable message. The score reference is optional: without it, the score is shown with no held-out comparison |
| Loading | `sidepanel/model_runtime.js` now only supplies ONNX Runtime and an extension-local file reader. No model file is imported statically, so a fresh clone without the local build still opens the panel (indicators only, with the reason) |
| Score reference | Carried by the scorer (`scorer.scoreReference`). `service.js` and `analysis.js` prefer it; the side panel no longer imports `score_reference_v1.json` |
| Text | Technical details show the model id and run. The indicators-only fallback text no longer mentions Milestone 3 |

**Python side (repository root):**

| File | Role |
|---|---|
| `src/extension_models.py` | Python reference for both extension hybrids. It composes the frozen definitions (`src/exp015/preprocess.py`, `src/psc_features.py`, `src/hybrid_e2.py`) without changing them; a test checks the frozen code hashes |
| `scripts/export_extension_model.py` | Exports `hybrid_area_rownorm_v1` from the frozen `a0_f0` files with checks P1–P4 (below). It writes the model directory and a local per-row parity file, and refuses to overwrite |
| `scripts/make_extension_model_fixtures.py` | Synthetic fixtures (`tests/fixtures/hybrid_area_rownorm_v1.json`): the 12 Milestone 2 payloads, plus zero-MAD rows and blank-plus-spiky rows, and one unseen telescope |
| `scripts/run_exp016_model_selection.py` | The EXP-016 comparison |

## 3. Data use: what is committed and what is built locally

`DATA_USE.md` (since 2026-12-02): *do not add more PSC-derived material to the
repository.* The new model is fitted on PSC data. So:

| File | In git? |
|---|---|
| `models/hybrid_area_rownorm_v1/model_card.json`: provenance, hashes, aggregate parity, no candidate data | **committed** |
| `models/hybrid_area_rownorm_v1/cnn_area_rownorm.onnx`, `stacker.json`, `score_reference.json` | **git-ignored**, built locally |
| `outputs/exp016/parity/expected_rows.json` (per-row Python values for the browser parity check) | **git-ignored** |
| `tests/fixtures/hybrid_area_rownorm_v1.json`: synthetic inputs and the model's outputs on them, no PSC data or parameters | committed |
| `models/hybrid_e2/*` (rollback), committed in Milestone 2, before the rule | committed, unchanged |

**Building the deployed model locally.** Run this from the repository root, with the
local PSC cache and the frozen EXP-012 artifacts:

```bash
python scripts/export_extension_model.py
```

The extension checks every file's sha256 against `model_config.js`, so only the exact,
parity-tested build loads. Committing these files, as was done for `hybrid_E2`, is the
owner's decision under `DATA_USE.md`.

## 4. Parity (Python ↔ browser)

| Check | Rows | Result | Tolerance |
|---|---|---|---|
| P1 stacker file vs frozen stacker; JSON arithmetic vs frozen scorer | 2,746 | 7.1 × 10⁻¹⁵ | 10⁻¹² |
| P2 ONNX Runtime vs PyTorch CNN logits | 2,746 | 9.2 × 10⁻⁵ absolute, **1.5 × 10⁻⁵ relative** (logits reach 322) | 10⁻⁴ relative |
| P3 exported path (ONNX + features + JSON stacker) vs `FrozenCandidate.score` | 2,746 | 1.0 × 10⁻⁵ | 10⁻⁴ |
| P4 held-out fold vs EXP-015 test-fold scores | 521 | 1.0 × 10⁻⁵ | 10⁻⁴ |
| JS CNN input vs Python, synthetic fixtures (incl. masked, flat, zero-MAD, 6-subint, 2-row cases) | 14 | ≤ 10⁻⁶ | 10⁻⁶ |
| JS stacker vs Python, synthetic fixtures | 14 | ≤ 10⁻⁹ | 10⁻⁹ |
| JS full path (ONNX Runtime Web, wasm, through the hash-checking loader) vs Python, synthetic fixtures | 15 | logits ≤ 10⁻⁴ relative; score ≤ 10⁻⁴ | — |
| **JS full path vs Python on every local PSC payload** (`tools/parity_real.mjs`) | 2,746 | score **2.4 × 10⁻⁶**, logits 7.5 × 10⁻⁶ relative, **0 rank changes** | — |

The real-payload check runs locally only, and records aggregates only
(`perf/m5_parity_real.json`).

## 5. Inference performance

All figures are Node 26 with ONNX Runtime Web 1.31.1, single-threaded wasm (the backend
the panel uses), on the development machine. They are indicative only.

**Per candidate, every local PSC payload** (`perf/m5_parity_real.json`, 2,746 rows):

| Stage | `hybrid_area_rownorm_v1` median / p95 | `hybrid_E2` median / p95 |
|---|---|---|
| EXP-011 features (shared) | 0.57 / 2.05 ms | same |
| CNN input preparation | 1.44 / 8.02 ms | 0.29 / 1.33 ms |
| CNN inference | 0.19 / 0.36 ms | 0.18 / 0.29 ms |
| Model score in all | 1.65 / 8.32 ms | 0.49 / 1.58 ms |
| Session load (first model in the process, includes wasm start-up) | 194 ms | — |

**Panel path, synthetic PSC shapes** (`tools/bench.mjs`; `perf/m5_deployed.json`,
`perf/m5_rollback.json`, compared with `perf/m4.json`). First view, median / p95:

| Shape | Milestone 4 | M5 rollback | **M5 deployed** |
|---|---|---|---|
| AO327 512 × 40 × 200 | 12.0 / 15.8 ms | 12.2 / 14.0 ms | **18.2 / 21.1 ms** |
| AO327 64 × 16 × 200 | 2.5 / 3.1 ms | 2.6 / 4.3 ms | 3.9 / 4.9 ms |
| GBNCC 128 × 40 × 50 | 1.5 / 1.9 ms | 1.6 / 2.8 ms | 2.2 / 2.8 ms |
| GBT 820 (withheld, no score) | 1.1 / 1.5 ms | 1.1 / 1.6 ms | 1.1 / 1.5 ms |

- **The cost is robust normalization:** two medians per native row. On the largest AO327
  plots it is about 6 ms more than Milestone 4; it was 14 ms before the selection median.
- **Unchanged:** repeat views (≈ 0.01 ms, cached), retained heap after 300 large views
  (35.6 MB), one fetch for concurrent requests, and model load (≈ 0.2 s once per panel;
  hashing the 1 MB model file for the integrity check takes about 0.7 ms).

## 6. Security

- **Unchanged:** permissions (`sidePanel`, the PSC host), the CSP (`connect-src 'self'`),
  the content script, and the vendored, hash-pinned ONNX Runtime. No new network access,
  nothing persisted.
- **New:** model files are read only by extension-local URL
  (`fetch(chrome.runtime.getURL(path))`) and are **checked by sha256 before use**. A
  tampered or substituted model cannot run silently. `tests/security.test.mjs` allows
  exactly this one local read in `model_runtime.js`, beside the content script's PSC
  fetch.
- **New test:** every model card says "not a probability" and holds no plot IDs or URLs.
- **Core modules stay pure** (no browser, storage or network APIs). The loader is in
  `src/core/` with the file reader injected, so tests run the panel's exact load path.

## 7. Rolling back to hybrid_E2

> **Since 2026-12-29** `ROLLBACK_MODEL` is `hybrid_area_rownorm_v1`. To use `hybrid_E2`, set
> `export const DEPLOYED_MODEL = MODELS.hybrid_E2;` instead of the line in step 1.

1. In `src/core/model_config.js`, set `export const DEPLOYED_MODEL = ROLLBACK_MODEL;`
2. Reload the extension.

`hybrid_E2`'s files are committed and unchanged (ONNX `78b88d0f…`, stacker `2b8b8110…`,
reference `4fa52777…`). Its held-out reference returns automatically, and cached scores
from the other model are never reused.

`tests/m5.test.mjs` loads the rollback through the same hash-checking loader on every
run. It reproduces the Milestone 2 fixtures and the held-out comparison, so the rollback
path cannot rot.

After a rollback, the test "M5: hybrid_area_rownorm_v1 is deployed and hybrid_E2 is the
rollback model" fails on purpose, so the switch has to be a deliberate, recorded change.
Update that test in the same commit.

## 8. Tests

| Suite | Result |
|---|---|
| Extension (`npm test`) with the local build | 146 pass, 0 fail, 0 skipped (145 at `d32af8f`; one test added after live testing) |
| Extension without the local build (a fresh clone) | 142 pass, 4 skipped with the reason (deployed-file checks, stacker parity, full-path parity, service path) |
| Python (`python -m unittest discover -s tests`) | 417 tests, OK (2026-12-07); includes `tests/test_extension_models.py` and the JS suite via `tests/test_extension.py` |

**New in `tests/m5.test.mjs`:**
- configuration and model-card identity;
- rollback byte identity;
- JS preprocessing parity and the rownorm edge cases;
- stacker parity;
- integrity refusals: tampered byte, missing build, another model's stacker;
- the missing-reference fallback;
- full ONNX Runtime Web parity through the real loader;
- per-model references and cache keys;
- rollback fixture parity.

## 9. Not done, and why

- **Live browser check: done on 2026-12-07** (section 10).
- **New model files not committed:** DATA_USE.md (section 3).
- **No claim about accuracy on new data:** EXP-016 is exploratory.

## 10. Live testing on PSC (2026-12-07)

Tested in Chrome 158 with the owner signed in and the unpacked extension loaded. The
full record is in [`LIVE_TESTING.md`](LIVE_TESTING.md#milestone-5-live-testing-2026-12-07-hybrid_area_rownorm_v1-and-the-hybrid_e2-rollback);
aggregates are in [`perf/m5_live.json`](perf/m5_live.json).

The sample was 12 earlier-used AO327/GBNCC candidates, kept clear of everything EXP-012
could label. Those rows were in training, so this is an implementation check only.

| Check | Result |
|---|---|
| Automatic scoring on candidate pages | 12/12 by `hybrid_area_rownorm_v1` |
| Live parity with Python | score max \|diff\| 5.4e-7; same ranking order |
| Plots, held-out comparison, minor coverage warnings | all shown as designed |
| GBT 820 MHz | score withheld; "Compute anyway" struck through, no new request |
| Errors: image-only plot, HTTP 404, missing model file, tampered stacker, rapid switching | clear messages, no stale results, hash refusal, recovery after restore |
| Rollback to `hybrid_E2` and back | both directions work; rollback matched its Python scores to 6.0e-7 on 4 candidates |
| Time after the PSC fetch | about 5 ms median per candidate; the fetch (535 ms median) dominates |
| Network | side panel and service worker: 0 requests; the extension made one plot-JSON GET per analysis from the PSC tab |

**Fix made after live testing.** When the model failed to load, its reason ended in a
doubled period. `src/core/service.js` now ends it with exactly one period; there is a
test in `tests/m4.test.mjs`.

