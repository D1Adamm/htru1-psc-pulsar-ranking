# PSC Candidate Assistant: browser extension

This is the technical guide. For what it looks like and a short install, start with the
[main README](../README.md).

An experimental side panel for Pulsar Search Collaboratory reviewers. On a PSC
candidate page it fetches that candidate's plot data with your own PSC sign-in,
computes the EXP-011 physical indicators in the browser, and shows them next to
typical values from the labelled training data.

It is **decision support only**. It does not grade, hide or reject candidates.

Since Milestone 3 it also shows an **experimental priority score**, computed in the
browser. Higher means look sooner. The score is **not a probability and not a
classification**. It sits beside the physical indicators and is compared with the
model's own held-out examples.

Since 2026-12-29 the score comes from `hybrid_dm_v2`, the model retrained in EXP-018, which
also reads the DM graph (`experiments/exp018_results.md`). The model before it,
`hybrid_area_rownorm_v1` ([`MILESTONE5.md`](MILESTONE5.md)), is kept as the rollback, and
`hybrid_E2` is still included.

### Going back to the previous model

In `src/core/model_config.js`, change the last line of the model list to
`export const DEPLOYED_MODEL = ROLLBACK_MODEL;` and reload the extension.

For candidates far outside the training data (unknown telescope, or a different
band such as GBT 820 MHz), the score is **withheld by default**; the physical
analysis is still shown. See [`MILESTONE3.md`](MILESTONE3.md) and
[`MILESTONE2.md`](MILESTONE2.md).

> Status: development build, not published. It is not yet approved by PSC for
> distribution; see `DATA_USE.md` at the repository root.

## What it does and does not do

| Does | Does not |
|---|---|
| Detects plot IDs on `pulsars.nanograv.org` pages (URL, links, `data-plot-id`, "Plot ID: …" labels), or takes one you type | Scrape lists or prefetch candidates |
| Requests `https://pulsars.nanograv.org/api/psrsearch/plots/<id>/json` for the plot you choose, from the PSC tab, with your session | Contact any other server, CDN or analytics service |
| Computes 7 image indicators plus DM-curve facts, in JavaScript identical to `src/psc_features.py` | Present the score as a probability, a class, or a reason to skip a candidate |
| Scores supported candidates automatically with `hybrid_dm_v2` (rollback: `hybrid_area_rownorm_v1`); withholds the score outside training coverage (one click to compute anyway) | Score single-pulse or image-only plots |
| Bundles ONNX Runtime Web and the model (ONNX CNN + stacker) locally, checking their sha256 before use; the model runs in the browser | Load any code or model from a CDN or other server |
| Warns when a candidate is unlike the training data (telescope, band, array shape, period) | Store candidate data: results live in memory until the panel closes |

The test suite enforces these guarantees (`tests/security.test.mjs`):
- Permissions are only `sidePanel` plus the PSC host.
- Extension pages run under exactly `script-src 'self' 'wasm-unsafe-eval';
  object-src 'self'; connect-src 'self'`. The wasm permission is for ONNX Runtime.
- ONNX Runtime is loaded only from the vendored copy, and its hashes are pinned.
- There is exactly one `fetch` call, in the content script, and it goes to the PSC
  plot URL.
- No other host appears in the code.
- There is no remote code.
- No storage API is used.

## Load it in Chrome or Edge

0. **One-time setup for the bundled model runtime.** Run this in this folder (needs
   Node 20+):

   ```bash
   npm ci && npm run vendor
   ```

   This installs the pinned `onnxruntime-web` and copies its two files into
   `vendor/ort/`, after checking their sha256. Without this step everything except
   the model score still works, and the panel says why there is no score.

   **Milestone 5:** the deployed model's files are also built locally, from the
   repository root, with the local PSC cache and the frozen EXP-012 artifacts:

   ```bash
   python scripts/export_extension_model.py
   ```

   The retrained model is built the same way, from the local EXP-018 files:

   ```bash
   python scripts/export_retrained_model.py
   ```

   Both need local PSC files that are not in the repository, so **a fresh clone cannot
   build either model**. Without them the panel shows the graphs and measurements but no
   score. To score plots from a fresh clone, use the committed older model: in
   `src/core/model_config.js` set `export const DEPLOYED_MODEL = MODELS.hybrid_E2;`. The
   tests that check which model is deployed then fail on purpose.
1. Open `chrome://extensions` (Chrome) or `edge://extensions` (Edge).
2. Turn on **Developer mode**.
3. Click **Load unpacked** and choose this `extension/` folder.
4. Pin **PSC Candidate Assistant (experimental)** from the extensions menu.

Requires Chrome or Edge 116 or later (MV3 side panel API). Chrome 137+ no longer
accepts the `--load-extension` command-line flag, but **Load unpacked** still works.
After you edit any file, click the reload icon on the extension card, then **reload
any open PSC tabs** so they get the new content script.

## Try it without PSC access (synthetic preview)

1. On the extension card, copy the extension ID (32 letters).
2. Open `chrome-extension://<ID>/src/sidepanel/sidepanel.html?preview=narrow_pulse_200_bins`.
   In Edge it is the same URL with the same ID.

This renders a **synthetic** candidate from `tests/fixtures/features_v1.json`, scored
by the bundled model just as live candidates are. Optional parameters:
- `&telescope=GBT&band=720-920` tries the coverage policy (score withheld);
- `&scorer=indicators-only` turns the model off.

Without loading the extension, `node tools/preview-server.mjs` serves the same preview at
`http://127.0.0.1:8765/src/sidepanel/sidepanel.html?preview=<case>` (localhost only,
synthetic fixtures, with a stand-in for the few `chrome` APIs the panel touches).

Other cases:
- `broad_sinusoid_50_bins`
- `narrowband_signal`
- `bursty_in_time`
- `masked_channels_gbncc_like`
- `many_subbands_24_bins` (shows a coverage warning)
- `six_subints`
- `flat_arrays`
- `single_bin_pulse`
- `offset_and_scale`
- `two_nonblank_rows`
- `pulse_wraps_phase_edge`

## Try it on PSC (needs your PSC account)

1. Sign in at <https://pulsars.nanograv.org> in the same browser profile.
2. Open a candidate page, then click the extension's toolbar button. The side panel
   opens and lists plot IDs found on the page. The badge shows how many.
   - With exactly one plot ID, the panel analyzes it automatically.
   - Otherwise, click an ID or type one and press **Analyze**.
3. **Check what was sent.** Open DevTools on the PSC tab, go to Network, and filter
   for `plots`. You should see one request per analyzed plot, to
   `/api/psrsearch/plots/<id>/json`, and nothing else from the extension.
4. If the panel says it cannot reach the tab, reload the PSC page.
5. If PSC refuses the request, you are not signed in, or your account cannot view
   that candidate.

Detection was verified live on 2026-12-01 (see [`LIVE_TESTING.md`](LIVE_TESTING.md)):
- **Candidate pages** (`/psrsearch/plots/view/<id>`) are analyzed automatically and
  follow you as you move between candidates.
- **Activity, survey and plot lists** (your activity, and
  `/psrsearch/surveys/<survey>/plots/<class>`) show every plot ID in table order.

**Not supported in Milestone 1.** Single-pulse plots, and legacy plots that exist only
as images, have no prepfold arrays. The panel says so instead of analyzing them.

**Brave.** Brave disables unpacked extensions whenever **Developer mode** is off, so
keep it on in `brave://extensions`.

## Tests

Run from this folder. There are no dependencies and nothing to install:

```bash
npm test
```

Run from the repository root. This checks that the fixtures and reference are up to
date, then runs the JavaScript suite:

```bash
python -m unittest tests.test_extension
```

The JavaScript suite includes the parity tests for both models. Those that need ONNX
Runtime Web are skipped, with a message, until `npm ci` has run. Those that need the
deployed model's locally built files are skipped, with a message, until
`python scripts/export_extension_model.py` has run (from the repository root; the files
are fitted on PSC data and not committed, see [`MILESTONE5.md`](MILESTONE5.md#3-data-use-what-is-committed-and-what-is-built-locally)).

Python-to-browser parity on every local PSC payload (local only; prints aggregates):

```bash
node tools/parity_real.mjs
```

Python checks for the model artifacts need `pip install -r requirements-extension.txt`:

```bash
python -m unittest tests.test_hybrid_e2 tests.test_extension_models
```

Performance, before and after a change (synthetic payloads, Node, ONNX Runtime Web):

```bash
node --expose-gc tools/bench.mjs --out perf/<name>.json
```

`--driver legacy` replays the Milestone 3 controller for comparison. `--model
deployed|rollback|m4` picks the model (default: deployed). Results are in `perf/`,
[`MILESTONE4.md`](MILESTONE4.md#4-performance-before-and-after) and
[`MILESTONE5.md`](MILESTONE5.md#5-inference-performance).

When `src/psc_features.py` or the EXP-010/011 reports change, regenerate:

```bash
python scripts/make_extension_fixtures.py
```

```bash
python scripts/make_extension_reference.py
```

When the model artifacts change (`scripts/export_hybrid_e2.py`,
`scripts/export_extension_model.py`), regenerate:

```bash
python scripts/make_hybrid_e2_fixtures.py
```

```bash
python scripts/make_extension_model_fixtures.py
```

The fixtures are seeded synthetic arrays (no PSC data), with the features Python
computes for them. The JavaScript must reproduce them:
- exactly for duty cycles, coverage counts and peak position;
- within 1e-9 for everything else.

`duty_area32` emulates the float32 arithmetic of the Python tensor path.

## Layout

```
manifest.json                 MV3 manifest
src/core/                     pure modules, no browser APIs (tested in Node)
  resample.js                 area resampling (port of psc_resampling.py)
  features.js                 EXP-011 features (port of psc_features.py)
  payload.js                  JSON validation and candidate facts
  detect.js                   plot-ID detection; the one allowed request URL
  coverage.js                 training-coverage warnings
  indicators.js               plain-language indicators with training typical values
  scorers.js                  scorer interface and registry
  scorers/hybrid_cnn.js       shared hybrid scorer (runtime injected; session reuse and recovery)
  scorers/hybrid_dm.js        deployed hybrid_dm_v2 (EXP-018)
  features_v2.js              its pulse and DM-graph inputs
  scorers/hybrid_area_rownorm.js  hybrid_area_rownorm_v1 (rollback)
  scorers/hybrid_e2.js        hybrid_E2 (Milestones 2 to 4)
  model_config.js             MODELS, DEPLOYED_MODEL, ROLLBACK_MODEL: files, sha256, cache key
  model_loader.js             reads model files, checks sha256, creates the scorer
  integrity.js                sha256 via Web Crypto
  model_manager.js            load once, retry after failures, replace
  service.js                  plot ID -> analysis with bounded LRU caches
  requests.js                 de-duplicated, cancellable requests; timeouts; bounded retries
  lru.js                      bounded in-memory LRU cache
  diagnostics.js              local timing summaries (no plot IDs)
  display.js                  FvP/TvP display grids (PSC orientation, two cycles, masks)
  preprocess.js               hybrid_E2 CNN input: PyTorch float32 bilinear resize + min-max
  preprocess_area_rownorm.js  hybrid_area_rownorm_v1 CNN input: robust row norm + area resize
  hybrid.js                   CNN log-odds, survey indicator, stacker arithmetic
  analysis.js                 payload -> facts, features, warnings, indicators, score (two stages)
  reference_v1.json           aggregate training reference (generated)
src/content/detector.js       content script: detection and the PSC fetch
src/background/service_worker.js   toolbar button opens the panel; badge count
src/sidepanel/                panel UI (controller, rendering, canvas plots, model_runtime.js loader)
models/hybrid_area_rownorm_v1/  model_card.json committed; ONNX, stacker, score reference built locally (git-ignored)
models/hybrid_e2/             cnn_e2.onnx, stacker.json, model_card.json (generated, committed; rollback)
vendor/ort/                   ONNX Runtime Web files (generated by npm run vendor; not committed)
tools/vendor-ort.mjs          copies and hash-checks the runtime files
tools/bench.mjs               performance benchmark (synthetic data)
tools/parity_real.mjs         Python-to-browser parity and timing on the local PSC rows (aggregates only)
tools/preview-server.mjs      localhost preview of the panel without loading the extension
perf/                         benchmark results (Milestone 3 baseline, Milestones 4 and 5)
tests/                        node --test suites and synthetic fixtures
```

## Design

Visual and interaction rules, the anti-slop list and the screenshot-critique workflow
are in [`DESIGN.md`](DESIGN.md). Every UI change follows it.

## Status

- **Milestone 1:** side panel, detection, the authorized fetch, physical indicators.
  Tested live; see [`LIVE_TESTING.md`](LIVE_TESTING.md).
- **Milestone 2:** `hybrid_E2` exported and parity checked, with ONNX Runtime Web
  bundled locally; see [`MILESTONE2.md`](MILESTONE2.md).
- **Milestone 3:** the reviewer-facing score, coverage policy, held-out
  interpretation, failure handling and performance. Tested live in Chrome; see
  [`MILESTONE3.md`](MILESTONE3.md).
- **Milestone 4:** bounded caches, request de-duplication, cancellation, timeouts and
  retries, model versioning and recovery, local diagnostics, PSC-style plots. Measured
  before and after; see [`MILESTONE4.md`](MILESTONE4.md). Caches, cancellation, model
  recovery, diagnostics and the plots were exercised live during the Milestone 5 test.
- **Milestone 5:** `hybrid_area_rownorm_v1` deployed after the exploratory EXP-016
  selection; `hybrid_E2` kept as rollback; sha256-checked model loading; parity on all
  2,746 local payloads; see [`MILESTONE5.md`](MILESTONE5.md). Tested live in Chrome on
  2026-12-07, rollback included; see [`LIVE_TESTING.md`](LIVE_TESTING.md).
- **Not done:**
  - a test on new, independent PSC data, which is the only scientific validation of
    the score;
  - PSC's permission before sharing beyond the team.

## Known limitations

- Plot-ID detection is verified for the PSRsearch pages listed above. Other page
  layouts may need a new pattern in `src/core/detect.js`; manual entry always works.
- Single-pulse and image-only plots are not analyzed.
- Indicator typical values come from reused EXP-009–011 data: two surveys, a few
  RFI types, and noise from one night each. They describe that data, not PSC in
  general.
- The DM-curve indicator is shown but marked unvalidated, because training RFI was
  partly selected by low DM.
- No icons yet; the browser shows a default letter icon.
- Live testing covered Brave, Chrome (2026-12-07) and Edge (2026-12-29, with the
  retrained model, on a few plots).
