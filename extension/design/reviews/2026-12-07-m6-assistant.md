# Review: consolidated Pulsar Assistant prototype (2026-12-07)

**Prototype:** [`../prototypes/assistant/`](../prototypes/assistant/). Open
`preview.html` for the framed panel with case, width and theme controls.

**Shots:** [`../shots/2026-12-07-m6-assistant/`](../shots/2026-12-07-m6-assistant/).

**Decisions:** `../../DESIGN.md` §13 (2026-12-07, consolidated direction).

**Assessment rule:** `../../../experiments/exp017_results.md`.

## Brief

The owner reviewed the Inspector, Workspace and Readout prototypes. The verdict:
- **Score:** the raw priority score (5.4, −8.7) means nothing at a glance.
- **Class:** there is no pulsar-, RFI- or noise-like indication.
- **Disclaimers** repeat everywhere.
- **Reading:** there is too much of it.
- **Feel:** the designs read like technical readouts.

The reviewer already has PSC's own plots open. The panel must add to them, not copy
them, so the measure is information relevance, not density.

**Reviewer questions, by workspace:**

| Workspace | Question |
|---|---|
| Overview | "What is this, and should I look at it now?" |
| Signals | "Show me the evidence, better than PSC's static plots." |
| Details | "Show me everything behind it." |

**What must not change:**
- the extension's analysis pipeline, scores, coverage policy and orientation;
- no probabilities, confidences or tuned thresholds;
- synthetic data only.

**What it combines:**

| Source prototype | What it contributes |
|---|---|
| Readout | The ruler grammar: priority ruler, compact measurement rulers, measurement disclosures. |
| Workspace | Views on a tab bar, the page queue, larger interactive plots. |
| Inspector | The Details workspace: dense property lists and diagnostics, collapsed by default. |

## What the panel now says, and why it may

The model output comes from EXP-017. That audit ran on the deployed model's untouched
fold and was pre-specified, with one dated amendment.

| Element | Basis | What it never says |
|---|---|---|
| Headline: "Pulsar-like signal", "Interference-like signal", "Noise-like: no clear periodic signal" | The stacker's arg-max class. Unit recall on fold 0 is 1.00 / 0.94 / 1.00 (A1). | "likely", a probability, a confidence |
| "Inconclusive" | The measurements' nearest-median majority disagrees with the class; or the class and the band disagree; or the score was computed outside coverage. | a tuned cut-off |
| "Not assessed" / "No assessment" | Score withheld (band outside training), no model, or an unseen telescope. | |
| Review priority: Higher / Unclear / Lower | The survey's held-out units. Higher means above every RFI and noise unit and at or above the lowest pulsar. Lower means below every pulsar unit. Unclear is anything else. | a percentage or a colour code |
| "Why" | The two largest terms in the exact split of logit(pulsar) − logit(stronger rival). Inputs that read the same in words are merged by summing their terms (A4). | a heuristic feature ranking |
| Key measurements | A compact ruler of training medians, with no comparative words. | per-measurement class verdicts (A3: the nearest median matches the label only 47–68% of the time) |
| RFI versus noise | Named as the model's most similar class. The one-night noise limit is stated once, in Model information. | "this is noise" as fact |

**Candidate-specific cautions** appear only where they could mislead this candidate:
- **Coverage notices.** Majors come first; minors come after the assessment.
- **"Intermittent" and "narrowband".** The EXP-013 injections found that bursty and
  narrowband signals were ranked too high, so these show only when the band is not
  already Lower.
- **Counter-physical reasons.** For example, "consistency over time lowered the
  priority". These show only when the term pushes the priority the misleading way, and
  they sit inside the assessment, under the reason they qualify.

## Outcomes on the synthetic cases

| Case | Rollback `hybrid_E2` (default in the prototype) | Deployed `hybrid_area_rownorm_v1` |
|---|---|---|
| SYN-1041 narrow pulse, AO327 | Pulsar-like, Higher | Pulsar-like, Higher |
| SYN-1042 masked channels, GBNCC | **Inconclusive**, Lower (time persistence lowered it) | Pulsar-like, Higher |
| SYN-1043 narrowband | Inconclusive, Unclear, narrowband caution | Inconclusive, Unclear, narrowband caution |
| SYN-1044 bursty | Pulsar-like, Higher, intermittent and counter-physical cautions | Pulsar-like, Higher, intermittent caution |
| SYN-1045 flat | Noise-like, Lower (beyond the reference, arrow at the edge) | Noise-like, Lower |
| SYN-1046 shape never seen | Noise-like, Lower, minor shape caution | Noise-like, Lower, minor shape caution |
| SYN-1047 band unseen | Not assessed; computed anyway: Inconclusive, no band | Same |

**How to read this table:**
- The two models differ only on SYN-1042. On that case, the rollback model's weakness
  is visible and explained, not hidden.
- The held-out reference here is the synthetic stand-in, so the bands show behaviour,
  not real rankings.

## Scientific integrity

**Pass:**
- The word "probability" appears only in "not a probability" (Details, beside the raw
  score) and in Model information.
- "Confidence" and "likely" appear nowhere.
- Bands come from the reference marks drawn on the same ruler, so the reviewer can see
  why a candidate is Higher.
- A computed out-of-coverage score has a dashed tick and no band.
- The decomposition caption says exactly what the bars split. It also says the priority
  score subtracts both rival classes, so it is never larger than the bars' total. An
  earlier draft wrongly called them equal.

**Fixed in review:**
- **Duplicated reason.** "Narrow pulse raises priority; narrow pulse raises priority"
  came from the two duty-cycle inputs. Equal-worded inputs are now merged by summing
  their terms.
- **Pulsar-like headline under a Lower band.** SYN-1042 was headlined "Pulsar-like"
  while its band was Lower. The class-and-band rule now makes it Inconclusive, and the
  amendment text in EXP-017 was updated before commit.
- **Overstated comparatives.** "Less consistent than typical pulsars" was shown for 0.94
  against 0.95. Comparative words are gone; rulers show the position.
- **Withheld state repeated itself.** It said "outside coverage" four times. Now the
  notice says it once and the assessment says it in one sentence.

**Open:**
- With the deployed model, the prototype cannot show the "why", because its stacker is
  local only. The real panel loads that stacker and can.

## Heuristics (0–4)

| Heuristic | Score | Note |
|---|---|---|
| Visibility of status | 4 | The status line is a polite live region. Loading names the plot. The queue shows assessed candidates. |
| Match with the real world | 3 | Reviewer words throughout. "Interference-like" is used instead of "RFI-like" for readers outside the survey team; RFI stays in the legends. |
| User control | 4 | Previous and next, queue, search, presets, reset zoom, Escape closes the queue and search. |
| Consistency | 4 | One ruler grammar: the same glyphs and colours on the priority, measurement and Details rulers. |
| Error prevention | 3 | Withheld scores need an explicit "Compute score anyway". No destructive actions. |
| Recognition over recall | 4 | Legends sit next to every ruler. Band zones are labelled on the axis. |
| Flexibility | 3 | Keyboard plot stepping and zoom. No global shortcuts, by design (PSC owns them). |
| Minimalism | 3 | Overview: a five-block first screen. Measurements could drop their legend once learned. |
| Error recovery | 4 | Every error says what happened and offers Retry or Next candidate. |
| Help | 3 | Model information is one click from the header mark; measurement disclosures explain each value. |

**Cognitive load.** The first screen of a typical case (360 × 640) asks the reviewer to
read nine distinct things:
- the title and preview mark;
- the plot ID and survey;
- the headline;
- the class sentence;
- the why;
- the band;
- the ruler;
- the legend;
- the band sentence.

Most reviewers will stop after the headline and the band. The raw score, its caption and
the comparison sentences, which the earlier prototypes put on the first screen, are now in
Details.

## Accessibility

**Automated checks (axe-core 4.14.1):** 197 renders, 0 violations.

| What | Renders |
|---|---|
| Overview: 13 states | 320, 360, 420 and 560 px; light and dark |
| Signals and Details views | 320, 360, 420 and 560 px; light and dark |
| `forced-colors` | 4 cases, 360 px, both themes |
| 200% zoom stand-ins | 160 and 180 px viewports |
| Final curated shots | 29 |

- **The one violation found** was `region`: the tab bar sat outside any landmark. It was
  fixed by wrapping the bar in `nav`.
- **"Incomplete" results:**
  - colour contrast on text over SVG and canvas;
  - target size at 320 px for one case, where every target measures at least 24 px.
- **Overflow:** no horizontal overflow at 320–560 px. At 160 px the Overview first
  overflowed, from the view grid's `auto` column, the tab labels, the candidate bar and a
  non-wrapping link. All four were fixed with `minmax(0, 1fr)` columns, a narrow-width
  reflow, and wrapping section heads. The features table scrolls inside its own focusable
  region.

**Structure and keyboard:**
- **Landmarks and headings:** banner, two `nav`s (candidates, workspaces) and `main`; an
  h2 per section.
- **Tabs:** `role="tablist"` with arrow, Home and End keys, and roving tabindex.
- **Rulers:** each has `role="img"` and a label carrying the numbers. The band sentence
  and comparison lines are real text.
- **Plots:** canvases are focusable, with labels that summarize the data (peak phase,
  half-peak bins, masked counts, coherence values).
- **Settings:** a native modal `dialog` that traps focus; closing it returns focus.
  Escape closes the queue and search.

**Not tested:** screen readers, and touch.

**Contrast:** every new or changed token pair passes (WCAG 2 ratio).

| Pair | Light | Dark |
|---|---|---|
| `--ink-2` on `--surface` | 7.8 | 7.7 |
| `--ink-3` on `--sheet` | 5.0 | 6.0 |
| `--ink-3` on `--surface` | 4.7 | 5.4 |
| `--caution-ink` on `--caution-bg` | 5.5 | 8.1 |
| `--out-ink` on `--out-bg` | 5.8 | 6.5 |
| `--rule-strong` on `--surface` | 3.1 | 3.1 |
| class marks on `--surface` (pulsar, RFI, noise) | 4.8, 4.3, 3.6 | 6.5, 6.7, 5.8 |

`--caution-rule` is a decorative border at 1.6:1. The tint and the icon carry the state.

## Squint test

**Typical state:** the headline and its class glyph read first, then the band word, then
the dark tick on the ruler.

**Withheld state:** the red notice reads first, then "Not assessed", then the one button.
The assessment block stays neutral. That fixes the Readout's double red.

## Cover-the-name test

**Passes.** It reads as a careful lab tool:
- no dashboard tiles, gradients, badges, pills, coloured score or monospace costume;
- one identity move, the ruler, used three ways.

The bottom tab bar is the most "app-like" element. It earns its place because the
workspaces are distinct jobs and the panel is narrow.

## Slop check (§9)

| Rule | Result |
|---|---|
| 1. Uppercase labels | Pass |
| 2. Cards as structure | Pass: one filled block (the assessment), plus notices and states |
| 3. Hero metric | Pass: the raw score is in Details, in ink |
| 4. Numbered markers | Pass |
| 5. One-sided stripes | Pass: full borders |
| 6. Badges and dot-joined meta strings | Pass: "AO327 survey, Arecibo" |
| 7. Gradients, blur, shadows | Pass |
| 8. Emoji icons | Pass: authored SVG; ● ✕ ○ are data glyphs |
| 9. AI iconography | Pass |
| 10. Monospace costume | Pass: plot IDs, model names, versions, feature names only |
| 11. Indigo accent | Pass |
| 12. Gauges, traffic lights, "likely pulsar" | Pass: band in ink; "pulsar-like" justified in §13 |
| 13. Decorative charts | Pass: the Overview profile answers "is there a pulse?" |
| 14. Smoothing | Pass: heatmaps use native pixels with smoothing off |
| 15. Hype copy | Pass |
| 16. Repeated disclaimers | Pass: limits once, in Model information |
| 17. Arrows on buttons | Pass |
| 18. Entrance motion | Pass: only the chevrons turn (120 ms, none under reduced motion) |

## Issues

| P | Issue | Status |
|---|---|---|
| P1 | The class and the band could contradict (pulsar-like but Lower). | Fixed (rule) |
| P1 | Duplicate reasons from equal-worded inputs. | Fixed |
| P1 | The tab bar was outside any landmark (axe `region`). | Fixed |
| P2 | Comparative words overstated tiny differences. | Fixed (rulers) |
| P2 | Counter-physical caution repeated the "why". | Fixed (shown inline under it) |
| P2 | Withheld and no-model states repeated their reason. | Fixed |
| P2 | Legend note read as part of the noise mark. | Fixed (note first) |
| P2 | The empty state said "no candidate" twice. | Fixed (candidate bar hidden) |
| P2 | Fixed-viewBox rulers would stretch marks at 560 px. | Fixed (sized to the container) |
| P2 | Horizontal overflow at 200% zoom (160 px). | Fixed (reflow below 240 px) |
| P3 | Training medians often overlap on the compact rulers (for example S/N, AO327). | Open: honest; the disclosure in Signals has the full ruler |
| P3 | The queue shows only candidates already viewed; analyzing all on page load would mean background requests to PSC. | Open by design (one plot at a time) |
| P3 | The bottom tab bar takes 44 px of a short panel. | Accepted; revisit after the owner's review |
