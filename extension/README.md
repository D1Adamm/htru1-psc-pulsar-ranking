# PSC Candidate Assistant: browser extension (Milestones 1–2)

An experimental side panel for Pulsar Search Collaboratory reviewers. On a PSC
candidate page it fetches that candidate's plot data with your own PSC sign-in,
computes the EXP-011 physical indicators in the browser, and shows them next to
typical values from the labelled training data.

It is **decision support only**. It does not grade, hide or reject candidates.
Reviewers see **no model score yet**. Milestone 2 bundles and verifies the
`hybrid_E2` scorer, which runs entirely in the browser, and Milestone 3 will decide
how to show it. See [`MILESTONE2.md`](MILESTONE2.md).

> Status: development build, not published. It is not yet approved by PSC for
> distribution; see `DATA_USE.md` at the repository root.

## What it does and does not do

| Does | Does not |
|---|---|
| Detects plot IDs on `pulsars.nanograv.org` pages (URL, links, `data-plot-id`, "Plot ID: …" labels), or takes one you type | Scrape lists or prefetch candidates |
| Requests `https://pulsars.nanograv.org/api/psrsearch/plots/<id>/json` for the plot you choose, from the PSC tab, with your session | Contact any other server, CDN or analytics service |
| Computes 7 image indicators plus DM-curve facts, in JavaScript identical to `src/psc_features.py` | Show a model score to reviewers (Milestone 3) |
| Bundles `hybrid_E2` (ONNX CNN + stacker) and ONNX Runtime Web locally; the model runs in the browser | Load any code or model from a CDN or other server |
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
   the (not yet shown) model score still works.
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

This renders a **synthetic** candidate from `tests/fixtures/features_v1.json`.
Developers can add `&scorer=hybrid_E2` to run the bundled model on it. Reviewers
never see that score in Milestone 2. Other cases:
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

The JavaScript suite includes the `hybrid_E2` parity tests. Those that need ONNX
Runtime Web are skipped, with a message, until `npm ci` has run.

Python checks for the model artifacts need `pip install -r requirements-extension.txt`:

```bash
python -m unittest tests.test_hybrid_e2
```

When `src/psc_features.py` or the EXP-010/011 reports change, regenerate:

```bash
python scripts/make_extension_fixtures.py
```

```bash
python scripts/make_extension_reference.py
```

When the model artifacts change (`scripts/export_hybrid_e2.py`), regenerate:

```bash
python scripts/make_hybrid_e2_fixtures.py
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
  scorers/hybrid_e2.js        hybrid_E2 scorer (runtime injected)
  preprocess.js               CNN input: PyTorch float32 bilinear resize + min-max
  hybrid.js                   CNN log-odds, survey indicator, stacker arithmetic
  analysis.js                 payload -> facts, features, warnings, indicators, score
  reference_v1.json           aggregate training reference (generated)
src/content/detector.js       content script: detection and the PSC fetch
src/background/service_worker.js   toolbar button opens the panel; badge count
src/sidepanel/                panel UI (controller, rendering, canvas plots, ONNX Runtime loader)
models/hybrid_e2/             cnn_e2.onnx, stacker.json, model_card.json (generated, committed)
vendor/ort/                   ONNX Runtime Web files (generated by npm run vendor; not committed)
tools/vendor-ort.mjs          copies and hash-checks the runtime files
tests/                        node --test suites and synthetic fixtures
```

## Milestone 2 status

- **Done:** `hybrid_E2` exported, parity checked at every step, the JavaScript
  preprocessing written, and ONNX Runtime Web bundled locally. The checks:
  - Python vs ONNX;
  - ONNX vs ONNX Runtime Web;
  - synthetic previews in a real Chromium browser under the extension CSP.

  Details, numbers and limitations are in [`MILESTONE2.md`](MILESTONE2.md).
- **Not done (Milestone 3):**
  - showing the score to reviewers, as an experimental priority score and never a
    probability;
  - deciding how coverage warnings qualify the score;
  - running the live browser path on real PSC candidates.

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
- Live testing used Brave (Chromium). Chrome and Edge use the same side panel API but
  have not been tested live.
