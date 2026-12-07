# Milestone 1: live testing on PSC

| Field | Value |
|---|---|
| Date | 2026-12-01 |
| Branch | `extension-milestone1` (tested from `fda33c4`, fixes committed after) |
| Browser | Brave (Chromium), throwaway test profile, extension loaded unpacked, driven over a local DevTools port |
| Account | The project owner signed in themselves (PSC uses ORCID sign-in); the session was used as-is |
| Rules kept | No grading or classification submitted; no form submitted; no keystrokes sent to PSC pages (they have grading shortcuts); no candidate data stored |

This record deliberately contains no plot IDs, names or candidate values.

## Results

| Area | Result |
|---|---|
| Extension loads, service worker runs | Pass |
| Detection on candidate pages (`/psrsearch/plots/view/<id>`) | **Failed, fixed.** The original pattern missed `/plots/view/<id>` and `p.plot_id=` links. It only found the ID through the "grade" link, and it did not rank the page's own plot first. |
| Detection on activity and survey lists | **Failed, fixed.** List links (`/plots/view/<id>`) were missed. Fix verified: all IDs in table order. A first version of the fix matched the member number in `/activity/plots/<class>/<member>`; this was caught and excluded, with a test. |
| Authorized JSON fetch with the user's session | Pass. One GET per plot to `/api/psrsearch/plots/<id>/json`, from the PSC tab |
| Candidate facts, indicators, plots | Pass. The GBNCC masked-channel band is visible in the frequency-phase plot |
| Coverage warnings | Pass. GBT 820 Drift gets the major "different observing band" warning (720–920 MHz vs the trained 300–400 MHz); unseen array shapes and period ranges get minor warnings |
| Switching candidates (chips) | Pass. Revisiting a plot uses the in-memory result, with no new request |
| Moving to another candidate page in the same tab | **Failed, fixed.** The panel kept showing the previous plot. It now follows the page's own plot |
| Stale results after an error | **Failed, fixed.** An error left the previous plot's results on screen under it. Results are now hidden on error and while another plot loads |
| Image-only and single-pulse plots | **Failed, fixed.** They gave the technical "FvP is missing or empty". Now: "image-only plot" or "single-pulse plot … periodicity (prepfold) plots only". Blank telescope strings are treated as missing |
| Lists longer than 12 | **Fixed.** Only 12 IDs were shown. Up to 100 are now shown in a scrolling box, with a note if a page has more |
| Manual plot-ID entry | Pass. Letters are blocked by the input's own validation, and a nonexistent or empty plot gives a clear message |
| Tab switching | Pass, after retesting with real tab activation. DevTools' activate call does not switch tabs, which was a harness artifact |
| Toolbar button opens the panel | Configured (`openPanelOnActionClick: true`). In testing the panel was opened through the API with a simulated user gesture; a physical click was not tested |

## Coverage of surveys and classes

| Survey | Known pulsar | RFI | Noise |
|---|---|---|---|
| AO327 (Arecibo) | Rendered | Rendered (incl. 7 from the owner's history) | Rendered |
| GBNCC (GBT 350 MHz) | Rendered | Rendered | Rendered |
| PSC GBT 820 Drift | Rendered, band warning | Rendered, band warning | First listed plot was single-pulse; clear message |

**Real-data parity.** For 7 labelled candidates (both surveys, all classes), the
JavaScript features computed from the live PSC JSON matched `src/psc_features.py` on
the locally cached copies. That is 70 features with a maximum difference of 1e-15.

## Network inspection

Every request from every browser context was recorded during testing: 1,078
requests over about 13 minutes.

| Context | Requests | Destinations |
|---|---|---|
| Extension side panel and service worker | 104 | The extension's own files only. **0 to any external host** |
| PSC tab, from the extension | Content-script module load; plot JSON | The extension's own file; `pulsars.nanograv.org` (GET, no body) |
| PSC tab, PSC's own page | Pages, scripts, Google Fonts, a YouTube embed | Unrelated to the extension. Fonts are loaded by PSC's HTML; the YouTube iframe sends its own logging |

- No request to any grading or posting URL was made.
- No request from the extension carried a body.
- The extension's code has exactly one `fetch`, fixed to the PSC plot URL. That is
  enforced by `tests/security.test.mjs`.

## Not done, or not verified

- Chrome and Edge were not tested live. Chrome 158 no longer accepts
  `--load-extension`, which this harness needed; manual **Load unpacked** still works.
- A physical click on the toolbar button.
- Survey pages requiring membership, such as Exemplars, were not tried.
- During one check, 50 plots were fetched in a row from a 50-row list (read-only GETs
  through the owner's session). The extension itself never prefetches; that was the
  test harness.

---

## Milestone 3 live testing (2026-12-01)

Live testing of the reviewer-facing model score was done in Chrome 158, with the
owner signed in and the extension loaded by hand. Results, timings, network audit
and limitations are in [`MILESTONE3.md`](MILESTONE3.md#results-2026-12-01).
- 12 real candidates matched the Python reference to 9.3e-7.
- GBT 820 MHz scores were withheld.
- No stale results appeared during rapid switching.
- The side panel made no requests outside the extension.

Edge and Brave were not tested live this time.

---

## Milestone 5 live testing (2026-12-07): hybrid_area_rownorm_v1 and the hybrid_E2 rollback

| Field | Value |
|---|---|
| Branch | `milestone5-model-selection`, from `d32af8f`, with the fix below |
| Browser | Chrome 158, throwaway profile, extension loaded unpacked by the owner, driven over a local DevTools port (Claude in Chrome cannot read an extension's side panel) |
| Account | The owner signed in to PSC themselves. No credentials were entered by Claude |
| Rules kept | Each candidate page was opened as its own step, about 15 s or more apart; nothing looped over PSC pages; no grade, form or keystroke went to PSC; nothing was stored outside the git-ignored scratch area |
| Totals | 19 candidate-page loads and 3 survey/list pages; 21 plot-JSON GETs from the extension |

This record contains no plot IDs, names or per-candidate values. Aggregates are in
[`perf/m5_live.json`](perf/m5_live.json).

### Sample

The sample holds 12 candidates: 2 known pulsars, 2 RFI and 2 noise for each of AO327
and GBNCC. They come from `data/psc/psc_eval_multisurvey.csv` (seed 20261207).

To keep EXP-012's labelling blind, the extension must never show a score for anything
that could become an EXP-012 candidate:
- no sampled plot is in `data/exp012/pilot/rows.csv` or `data/exp012/pastes/`;
- RFI and noise rows are also absent from `data/exp012/feasibility/listings/`;
- those listings are complete Known/New tabs, so they contain every known pulsar the project
  already used. Known pulsars were therefore limited to plots in an earlier manifest whose
  pulsar is an EXP-009 `matched_pulsar` (not label-uncertain);
- no sampled pulsar is among the unused sources named in `data/exp012/feasibility/sources.md`.

The parent session agreed this rule with the EXP-012 session.

All 12 rows were in the frozen models' training and selection data. This is an
**implementation check, not a performance estimate**.

The GBT 820 MHz candidate for the coverage test came from PSC's own GBT 820 RFI list.
That survey is outside EXP-012.

### Results

| Area | Result |
|---|---|
| Automatic scoring | **Pass.** All 12 candidates scored by `hybrid_area_rownorm_v1` when the candidate page opened, with no click |
| Python ↔ browser parity, live | **Pass.** Score max \|diff\| **5.4e-7** over 12 candidates (tolerance 1e-4); ranking order identical (0 rank displacement). Python reference: `src/extension_models.score_payload` on the local cache |
| Score display | **Pass.** One decimal; "not a probability and not a classification"; held-out comparison from the deployed model's own reference (AO327 7/23/1 and GBNCC 12/12/3 units; classes with too few say so) |
| Diagnostic plots | **Pass.** Profile, frequency–phase, time–phase and DM curve drawn for every candidate; GBNCC masked channels tinted |
| Coverage warnings (minor) | **Pass.** Period outside the training range flagged on the 4 AO327 RFI/noise candidates; score still shown with "Worth knowing" |
| Coverage (major): GBT 820 MHz | **Pass.** Score withheld with the band warning, plus array-shape and period warnings; indicators and plots shown. "Compute anyway" gave a struck-through, dimmed score with no held-out comparison and **no new request** |
| Image-only plot (manual ID) | **Pass.** "PSC has no plot arrays for this candidate (it looks like an image-only plot)"; previous result hidden; Retry offered |
| Nonexistent plot ID | **Pass.** "PSC returned HTTP 404"; no retry of a 404 |
| Rapid switching | **Pass.** Four submissions in a row between two analyzed plots: only the last shown, from cache, 0 new requests |
| Model file missing (ONNX moved aside, Reload model) | **Pass, one cosmetic bug fixed.** Build instructions shown, indicators kept, Retry offered. The reason ended in "..", now fixed in `src/core/service.js` with a test in `tests/m4.test.mjs` |
| Tampered stacker (copy with one digit changed, Reload model) | **Pass.** Refused: "stacker file is not the tested version (sha256 9b9803ef…, expected ad1a2a29…)". Original files restored and sha256-verified; the next reload recovered and the score still matched Python |
| Rollback | **Pass.** `DEPLOYED_MODEL = ROLLBACK_MODEL`, extension reloaded: `hybrid_E2` loaded (106 ms), its own label, notes and held-out reference; 4 candidates (pulsar and RFI per survey) matched its Python scores to **6.0e-7** |
| Restore | **Pass.** Line reverted, extension reloaded: `hybrid_area_rownorm_v1` again (load 91 ms), a fresh candidate matched Python to 5.4e-7 |

### Performance (deployed model, 12 candidates, Chrome 158)

| Stage | Median | Max |
|---|---|---|
| Model load (once per panel) | 176 ms first open; 91 ms after a reload | — |
| PSC fetch | 535 ms | 1,498 ms |
| CNN input preparation (row normalization, area resize) | 2.2 ms | 3.3 ms |
| CNN inference | 0.5 ms | 9.0 ms (first call) |
| Whole analysis after the fetch (validation, features, input, inference, stacker, interpretation) | about 5 ms | 18 ms |
| Total per candidate | 544 ms | 1,504 ms |

The PSC fetch dominates. The rollback's input preparation was 0.6 ms median, so the
new model's row normalization adds about 1.6 ms per candidate, which a reviewer cannot
notice.

### Network

Requests were recorded at the protocol level from the side panel, the service worker
and the PSC tab during one fresh analysis:
- **Side panel and service worker:** 0 requests.
- **PSC tab, from the extension:** the extension's own `detect.js` module, and a GET of the
  plot JSON with no body.
- **PSC tab, PSC's own page:** a second GET of the same JSON (PSC draws its plots from it),
  plus its own assets, Google Fonts, and its `gdm/compute` and `pss/search` calls.

No grading or posting URL was requested.

### Not done, or not verified

- Edge and Brave were not tested live this time.
- Each toolbar click that reopened the panel after a reload was physical, by the owner.
  The first panel was also opened by the owner.
- The 12 candidates are not new data. Nothing here shows the score is useful on new PSC
  candidates (EXP-016 is exploratory).
- A single-pulse plot was not met in this run. The single-pulse path is unchanged since
  Milestone 3, and its unit tests pass.
