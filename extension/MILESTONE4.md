# Milestone 4: production architecture, caching, performance and reliability

**Started 2026-12-02**, after EXP-012P data collection was put on hold. Milestone 4 is
engineering, not science:
- the deployed model (`hybrid_E2`, run `E2_a0_f0_s42`) and its artifacts are byte-identical;
- the EXP-011 features, the CNN preprocessing, the coverage policy and the held-out
  reference are unchanged;
- nothing was retrained, no EXP-012 data was scored, and no candidate was collected.

## 1. Audit of the Milestone 3 architecture (before any change)

| Concern | What Milestone 3 had | Gap |
|---|---|---|
| Candidate data cache | `state.payloads`: raw JSON per plot, in a `Map` | **Unbounded.** It kept the raw JSON and also the validated copy held by each analysis. 1.75 MB per large AO327 plot, never freed (section 4) |
| Analysis cache | `state.analyses`, keyed `id\|scorer\|computeWithheld` | Unbounded. "Compute anyway" was a new key, so it redid validation and features. No model version in the key |
| Stale results | A `generation` counter | Worked, but nothing was cancelled. The old fetch ran to completion |
| Duplicate requests | None | Two clicks on one plot before the reply sent two PSC requests |
| Timeouts / retries | None | A hung PSC request left the panel waiting with no way out except a new click; one network blip meant a manual retry |
| Model session | One session, warm start, serialized inference, retry after a load failure *if called again* | Nothing called it again. A failed load meant no score until the panel was reopened. An inference error left a possibly broken session in place |
| Model replacement | `hybrid_runtime.js` hard-coded hybrid_E2 | No single place naming the deployed model. Nothing stopped a new model's score being compared with the **old** model's held-out reference |
| Errors | Status line messages | No retry control. A rendering error would leave the panel half-drawn |
| Diagnostics | "Technical details" for the current score | No session-level timings, cache or memory figures |
| Plots | See section 3 | Upside down relative to PSC, one cycle, inverted in dark mode, masked rows indistinguishable |

Kept as they were, because they already did the job: the content-script fetch through
the reviewer's own sign-in, the pure `src/core/` split, the scorer registry, the
coverage policy and the `generation` guard (now paired with cancellation).

## 2. What changed

All new logic is in pure modules under `src/core/` (no browser APIs; tested in Node).

| Module | Role |
|---|---|
| `lru.js` | Bounded LRU: entry count, approximate byte budget, time-to-live, statistics |
| `requests.js` | Plot requests: concurrent requests for one plot share one transport call. A caller can cancel; the shared request is cancelled only when nobody is waiting. 20 s timeout per attempt. At most **2 retries** (600 ms, 1.8 s), only for transient failures: network error, timeout, HTTP 408/425/429/5xx. **Never** retried: 401/403 (sign-in), 404, non-JSON |
| `service.js` | Plot ID → analysis, with two caches (below). Same results as `analyzePayload` |
| `analysis.js` | Split into `prepareCandidate` (model-independent) and scoring helpers. `analyzePayload` keeps its behaviour |
| `model_config.js` | `DEPLOYED_MODEL`: scorer, run, feature version, file paths, artifact SHA-256s. `modelKey()` for cache keys; `referenceMatches()` |
| `model_manager.js` | Load once and share it. After a failure the panel continues without a score; the next request retries after 15 s, or at once from "Retry loading the model". `replace()` disposes the old session first |
| `diagnostics.js` | Ring buffer of the last 200 events, summarized as median/p95 per stage. Holds no plot IDs or data |
| `display.js` | Display grids for FvP/TvP (section 3) |

**Caches** (in memory only, cleared when the panel closes; nothing is persisted):

| Cache | Key | Holds | Bound |
|---|---|---|---|
| candidates | plot ID + `FEATURE_VERSION` + reference version | validated arrays, facts, features, coverage, indicators. The raw JSON is dropped after validation | 40 plots, 64 MB estimated, 30 min |
| scores | plot ID + `modelKey(scorer)` + `FEATURE_VERSION` | the scorer's output | 500 entries, 30 min |

- Failed fetches, unusable payloads and failed inferences are never cached.
- "Clear cached plots" (in the diagnostics panel) empties both caches.

**Elsewhere:**
- **Content script:** each fetch has an `AbortSignal` (cancel by request ID from the
  panel) and a 20 s timeout. Replies say whether a failure is transient. Bodies over
  32 MB are refused, and malformed JSON is reported as such.
- **Payload validation:** size limits of 4096 rows, 4096 bins, 4 M cells per array and
  100k DM trials. They are checked before anything is copied, and the largest training
  shape (512 × 200) is well inside them.
- **Scorer:**
  - declares its artifact hashes;
  - releases and recreates its ONNX session after an inference error;
  - releases the session on `dispose()`;
  - disposes its tensors after each run.
- **Model runtime:** `sidepanel/model_runtime.js` (renamed from `hybrid_runtime.js`)
  creates the scorer named by `DEPLOYED_MODEL` through a factory table.
- **Panel:**
  - "Try again" on fetch errors;
  - "Retry loading the model" when the model failed to load;
  - rendering errors are caught and reported;
  - "Performance diagnostics (this panel only)", collapsed by default.

### Replacing the deployed model after scientific validation

1. Export the new model's artifacts into `models/<name>/`, with a model card.
2. If its arithmetic differs, add a scorer module under `src/core/scorers/`, and add a
   factory to `FACTORIES` in `src/sidepanel/model_runtime.js`.
3. Update `DEPLOYED_MODEL` in `src/core/model_config.js`.
4. Regenerate the held-out score reference for the new model (`scripts/make_score_reference.py`).

What happens if a step is missed:
- `tests/m4.test.mjs` fails until the hashes in `DEPLOYED_MODEL` match the files, the
  model card and the stacker.
- Until the score reference names the new artifacts, the panel shows the score with
  **no held-out comparison** and a note saying why.
- Cached scores from the old model are never reused, because `modelKey` is part of
  the key.

## 3. Visualization fixes from the 2026-12-01 signal-pipeline audit

These are display only. `display.js` reads the arrays and never changes them, and a
test checks that the features are identical before and after drawing.

| Audit finding | Fix |
|---|---|
| Rows drawn top-down, so the plot was upside down compared with PSC | Row 0 (lowest frequency, first subintegration) at the **bottom**, like PSC |
| One phase cycle split a pulse near phase 0 across the two edges | **Two cycles**, for FvP, TvP and the profile |
| Grey scale inverted in dark mode | High values **dark in both themes**, on a white plot background, like PSC |
| Masked rows looked like empty sky | Masked or blank rows **tinted**, and excluded from the contrast range. The caption gives the count ("25 of 128 channels masked or blank") |
| No axis direction | Captions give the axis directions; a note says the plots are drawn like PSC's |

**Other drawing changes:**
- The heatmaps use sparse area resampling, so every native row contributes. The
  unmasked rows are renormalized.
- When the plot has more pixels than the data has rows, each native cell is drawn as a
  block, as PSC does.
- Canvases render at the device pixel ratio.
- The analysis itself is unchanged. The CNN still sees the bilinear 32 × 32 input it
  was trained on: changing it would change the model, which is out of scope here.

**Checked in a browser.** `tools/preview-server.mjs` was used with synthetic fixtures
and the real bundled model, at side-panel width, in dark mode:
- GBNCC-like masked band shown at the correct height;
- a phase-edge pulse shown whole at the cycle boundary;
- no console errors.

This check found one problem: a cycle-divider line hid a pulse at phase 0. It was
removed.

## 4. Performance: before and after

`node --expose-gc tools/bench.mjs` runs in Node 26 with ONNX Runtime Web 1.31.1, the
same wasm runtime the extension bundles, single-threaded.
- **Payloads:** seeded synthetic arrays in PSC's shapes; no PSC data.
- **`legacy` driver:** replicates the Milestone 3 controller exactly (`perf/m3_baseline.json`,
  recorded before any change).
- **`service` driver:** the Milestone 4 path (`perf/m4.json`).
- **Medians and p95s** come from 40 plots per shape.
- **Fetch latency** is excluded: the transport is in memory.

| Measurement | Milestone 3 | Milestone 4 | Change |
|---|---|---|---|
| First view, AO327 512 × 40 × 200 | 12.0 ms (p95 16.7) | 12.0 ms (p95 15.8) | unchanged |
| First view, AO327 64 × 16 × 200 | 2.7 ms | 2.5 ms | unchanged |
| First view, GBNCC 128 × 40 × 50 | 1.5 ms | 1.5 ms | unchanged |
| Repeat view | 0.002 ms | 0.004–0.007 ms | both instant; now also bounded |
| "Compute anyway", 512 × 40 × 200, in coverage | 5.4 ms (re-ran features) | 0.005 ms (cached score) | ~1000× |
| "Compute anyway", withheld (GBT 820) | 0.84 ms | 0.39 ms | 2× (score only, no re-validation) |
| Heatmap grids, 200 bins, 150 × 120 | 9.8 ms | 1.7 ms (p95 5.0) | 6× |
| Heatmap grids, 50 bins, 150 × 120 | 3.5 ms | 0.46 ms | 7× |
| Same plot requested twice concurrently | 2 fetches | **1 fetch** | — |
| Heap retained after 300 large plots | **526 MB, growing 1.75 MB per plot** | **35.6 MB, flat after 40 plots** | bounded |
| Model load (session create + warm-up) | 207 ms | 202 ms | unchanged |

**Notes on the heatmap row:**
- Both versions were measured on the same 150 × 120 grid.
- The new grid draws two cycles at half the width each. In the browser it is computed
  at the device pixel ratio (4× the pixels at 2×), which still takes a few ms.

**Live-panel check.** In the browser preview, with the real model:
- first analysis 3.6 ms, plus 50 ms waiting for the model to finish loading (now
  reported separately, as Milestone 3 excluded it);
- "Compute anyway" 1.7 ms.

**Not done, on purpose:**
- **No Web Worker for inference.** CNN inference is about 0.5 ms; a worker adds message
  passing and a second copy of the arrays.
- **No persistent or cross-panel cache.** That is ruled out by the data rules
  (`DATA_USE.md`; no persistent candidate storage).
- **No content hashing of payloads for cache keys.** Hashing a 1 MB payload costs more
  than it saves. Keys use the plot ID with a 30-minute TTL.
- **No runtime SHA-256 check of the ONNX file.** It would need the panel to fetch its own
  file, which the security tests rule out. The hashes are checked by tests, and the
  browser checks the extension package.
- **No faster feature code.** `features.js` and `preprocess.js` must match Python
  bit-for-bit, and first-view time is already about 12 ms in the worst case.

## 5. Tests

`npm test`: **114 tests, all passing** (78 from Milestones 1–3, plus 36 new).

| New tests | Cover |
|---|---|
| `tests/m4.test.mjs` | **LRU:** recency, byte budget, TTL, counters |
| | **Requests:** de-duplication, partial and full cancellation, retry with backoff, no retry on 401/403/404/non-JSON, per-attempt timeout, bounded attempts |
| | **Service:** same output as `analyzePayload` on every fixture; cache hits; "Compute anyway" runs the model once; failed inference not cached; no model, then a model; model version change; invalidation; LRU bound; cancellation; reference mismatch |
| | **Diagnostics:** no plot IDs, bounded |
| | **Model manager:** shared load, delayed and forced retry, replace disposes |
| | **Scorer:** session reuse, recreation after a wasm error, dispose |
| | **Display:** orientation, two cycles, dark-for-high, masking, all-masked and flat arrays, no mutation, features unchanged by drawing |
| | **Deployed model config:** hashes match the files, model card, stacker and score reference |
| | **Security:** payload limits; content-script behaviour in a sandbox (transient flags, sign-in errors, size cap, malformed JSON, cancellation by ID, URL and credentials of every fetch) |
| | **Performance budgets:** cached view < 1 ms; heap inside the byte budget over a long session; heatmap grid of the largest shape < 50 ms |
| | **Parity:** the real `hybrid_E2` through the service matches the Python reference scores within 1e-4, with one ONNX session for all candidates |
| `tests/security.test.mjs` (+2) | **Core purity:** no browser, storage or network APIs in `src/core/` |
| | **Content-script fetch:** cancellable, time-limited, size-capped, GET only; the panel cancels by message |

**One bug found by these tests and fixed:**
- **What happened:** when a request timed out, aborting the transport could reject it
  before the timeout fired.
- **Effect:** the timeout was then classified as a non-retryable error.
- **Fix:** the timeout now settles before the transport is aborted.

## 6. Limitations

- **Not tested live on PSC this milestone.** The content-script changes (cancel, timeout,
  size cap) are unit-tested in a sandbox, and the panel was checked in a browser preview
  with synthetic data. The next live session should repeat the Milestone 3 checks
  (12 candidates, rapid switching, network audit) and try "Try again" and cancellation.
- **The JS heap figure** in diagnostics uses Chrome's non-standard `performance.memory`.
  Other browsers show "not reported".
- **The byte budget is an estimate:** 8 bytes per number plus per-row overhead. The
  benchmark measured 36.3 MB estimated against 35.6 MB of retained heap for 40 large plots.
- **Implementation validation is not scientific validation.** The score still needs the
  new-data test (EXP-012, on hold).
