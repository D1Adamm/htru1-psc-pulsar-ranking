# Milestone 6 design prototypes (synthetic, 2026-12-07)

Three ways the side panel could work. They are for **comparison before a direction is chosen**.
None of them is the extension: `src/` is untouched, and nothing here is loaded by
`manifest.json`.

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

**Scores:** the deployed `hybrid_area_rownorm_v1` model's committed outputs for these
synthetic payloads (`tests/fixtures/hybrid_area_rownorm_v1.json`), replayed by a stand-in
scorer. No model file is loaded.

**Synthetic:**
- the payloads (`tests/fixtures/features_v1.json`);
- the candidate metadata;
- the held-out comparison dots: a deterministic stand-in in the real format, because the
  real reference is fitted on PSC data and stays local (`DATA_USE.md`).

The training medians on the indicator rulers are the committed `reference_v1.json`
aggregates the extension already ships.

No PSC data and no network beyond `127.0.0.1`.

Critiques: `../reviews/2026-12-07-*.md`. Screenshots: `../shots/2026-12-07-m6-prototypes/`.
