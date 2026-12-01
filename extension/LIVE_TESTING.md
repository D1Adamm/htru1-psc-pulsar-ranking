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
