# Milestone 6 design prototypes (synthetic, 2026-12-07)

**Chosen direction:** [`assistant/`](assistant/), the consolidated Pulsar Assistant. It
has three workspaces (Overview, Signals, Details), a plain-language assessment from the
EXP-017 rule, and a review-priority band from the held-out reference. Open it with:

```bash
node tools/preview-server.mjs
```

Then go to `http://127.0.0.1:8765/design/prototypes/assistant/preview.html`.

The preview page puts the panel in a frame. Pick the case, the panel width
(320 / 360 / 420 / 560) and the theme (light, dark or both side by side) from the strip
above it. The strip is not part of the panel. To open the panel alone, use
`assistant/index.html`. It reads the hash contract below, plus:
- `view=signals|details`;
- `theme=light|dark`;
- `scorer=deployed`;
- `range=one|pulse`;
- `sec=<details section>`;
- `open=settings|search`.

**Model.** The assistant uses the rollback model `hybrid_E2` by default, because its
stacker is committed. That makes the three-class output and the exact "why" reproducible
from the repository. The deployed model's stacker is local only. With it (Settings, or
`scorer=deployed`), the prototype shows the assessment without the per-input
explanation.

**Pieces:**
- `shared/assess.js` implements the assessment rule. It is pure: no thresholds,
  probabilities or confidences.
- The decisions are in `../../DESIGN.md` §13, and the review is in
  `../reviews/2026-12-07-m6-assistant.md`.

The three earlier directions below were for **comparison before a direction was chosen**.
They are kept as the record. None of these prototypes is the extension: `src/` is
untouched, and nothing here is loaded by `manifest.json`.

| Folder | Direction | Organizing idea |
|---|---|---|
| [`inspector/`](inspector/) | Scientific Inspector | One dense scroll, read like a DevTools property inspector. Everything is visible at once in compact rows. |
| [`workspace/`](workspace/) | Research Workspace | A candidate queue plus views (summary, evidence, plots, details). Progressive disclosure and larger plots. |
| [`readout/`](readout/) | Instrument Readout | One shared column of comparison rulers. The panel *is* the measurement, and plots are supporting evidence. |

## Running them

```bash
node tools/preview-server.mjs
```

Then open `http://127.0.0.1:8765/design/prototypes/<folder>/index.html` (the preview server serves no directory index). Each page has a
**prototype controls** strip that is not part of the panel. It lets you pick a synthetic
candidate, slow the load, turn the model off, or show the empty state.

URL hash, for screenshots and for linking a state:

| Hash | State |
|---|---|
| `#c=SYN-1041` | Typical in-coverage candidate (AO327) |
| `#c=SYN-1042` | GBNCC candidate with masked channels |
| `#c=SYN-1043` / `#c=SYN-1044` | Narrowband / bursty signal |
| `#c=SYN-1045` | Flat arrays (no signal) |
| `#c=SYN-1046` | Minor coverage warning (array shape never seen in training) |
| `#c=SYN-1047` | Major warning, score withheld (GBT 820 MHz band) |
| `#c=SYN-1047&force=1` | The same, with the score computed anyway (out of coverage) |
| `#c=SYN-1048` / `#c=SYN-1049` | Image-only plot / single-pulse plot errors |
| `#c=SYN-1050` / `#c=SYN-1051` | HTTP 404 / not signed in (403) |
| `&model=off` | No model installed |
| `&delay=N` | Fetch delay in ms (default 300; `delay=600000` holds the loading state) |
| `#state=empty` | No plot ID found on the page |

## What is real and what is not

**Real (the extension's own code, imported from `src/core/`):**
- payload validation and its error messages;
- EXP-011 features;
- coverage warnings and the withhold policy;
- indicator text;
- score presentation and the held-out comparison sentences;
- caches;
- the display grids for the heatmaps.

**Scores:** a model's committed outputs for these synthetic payloads, replayed by a
stand-in scorer:
- the three earlier prototypes use the deployed model, `hybrid_area_rownorm_v1`
  (`tests/fixtures/hybrid_area_rownorm_v1.json`);
- the assistant uses `hybrid_E2` by default (`tests/fixtures/hybrid_e2_v1.json`, with
  its committed `models/hybrid_e2/stacker.json`).

No ONNX file is loaded.

**Synthetic:**
- the payloads (`tests/fixtures/features_v1.json`);
- the candidate metadata;
- the held-out comparison dots: a deterministic stand-in in the real format, because the
  real reference is fitted on PSC data and stays local (`DATA_USE.md`).

The training medians on the indicator rulers are the committed `reference_v1.json`
aggregates the extension already ships.

No PSC data and no network beyond `127.0.0.1`.

Critiques: `../reviews/2026-12-07-*.md`. Screenshots: `../shots/2026-12-07-m6-prototypes/`.
