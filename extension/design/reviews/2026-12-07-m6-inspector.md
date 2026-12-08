# Review: Scientific Inspector prototype (2026-12-07)

Prototype: [`../prototypes/inspector/`](../prototypes/inspector/). Shots:
[`../shots/2026-12-07-m6-prototypes/inspector/`](../shots/2026-12-07-m6-prototypes/inspector/).
The slop table and the heuristic scores are in the [comparison record](2026-12-07-m6-comparison.md).

## Brief

**Reviewer question:** "What does all the evidence for this candidate say, at a glance?"

**Structure:**
- A sticky strip with plot-ID chips, a plot-ID field and a live status line.
- One scroll of collapsible sections, all open: Score, Physical indicators, Plots,
  Candidate facts. Technical details are collapsed.
- Dense indicator rows: name | value | mini ruler | disclosure.
- 2 × 2 small-multiple plots that share x axes.

## Scientific integrity

- **"Not a probability"** appears once, in the scorer's own note next to the number.
- **The held-out comparison** is present, with one row per class and counts. The
  synthetic caveat sits directly under it.
- **Uncertainty states:**
  - withheld: reason, hint, then "Compute anyway";
  - out of coverage: struck value in `--ink-3` with its reason;
  - unvalidated DM indicator: caution icon plus the word;
  - no model: reason plus a retry button.
- **Coverage is not carried onto the indicator rulers.** For a band-unseen candidate the
  rulers look as trustworthy as in coverage. The notice above is the only signal (P2).
- **PSC orientation kept:** frequency and first subintegration at the bottom, two cycles,
  light greyscale in both themes. Captions state axes, units and masked rows.
- **Fixed in review:** the withheld hint said the indicators "still apply" even when the
  band warning says their typical values may not. It is now conditional.

## Accessibility

- **axe:** 0 violations in 104 renders (all states, four widths, both themes,
  forced-colors). 32 colour-contrast nodes were left "incomplete" and not hand-checked.
- **200% zoom** (180 px viewport): the panel itself does not overflow. Only the prototype
  controls' select does, and that is not part of the panel.
- **Keyboard:**
  - Chips use a roving tabindex: arrows, Home and End work only inside the group.
  - There are no global shortcuts.
  - Section summaries carry an h2.
  - A skip link and `scroll-padding-top` keep focus clear of the sticky strip.
  - These were tested by the building agent, not re-tested here.
- **Labels:** canvases have `role="img"` with data summaries (peak phase, width, bands
  and blocks seen, DM peak). Each ruler's comparison is also a sentence, which doubles as
  its label.
- **Reduced motion:** nothing animates.
- **Screen reader:** not tested. An h2 inside a `summary` is the main open question.

## Squint test

In the withheld state, the order reads coverage notice (red), then withheld box (neutral),
then indicators. In the typical state, the score box reads before the indicators.

The weak point is the top of the panel. The chip row, field and status compete with the
candidate identity, and together they take about 150 px before the candidate starts.

## Cover-the-name test

**Passes.** The aligned mini rulers with class glyphs could not be any SaaS panel.

It is the closest of the three to DevTools, which is the intent. In dark mode it is
plain enough that it never reads as an instrument costume.

## Issues

| P | Issue | Fix |
|---|---|---|
| P1 | **Indicator rulers ignore coverage.** Out of the training band, the medians are drawn as if they apply. | Take the Readout's dashed axis plus "may not apply" treatment. |
| P2 | **Most chips are hidden** off the side of a single scrolling row (11 IDs); they are discoverable only through the count. | Wrap into two rows up to 12, then a scroll box (DESIGN.md §6), or use the Workspace's collapsible queue. |
| P2 | **Mini rulers have no end labels.** The scale exists only in the expanded sentence (DESIGN.md §7.3). | Add 11 px end labels on hover or focus of the row, or a single scale note per ruler type. |
| P2 | **Long and dense.** Five sections stay open, so the page is about 2,100 px tall at 360 px. | Collapse Facts by default; keep Score and Indicators open. |
| P3 | **Long names wrap** at 320–360 px ("Consistency across frequency") and break the 24 px rhythm. | Use short labels below 360 px, with the full name in the disclosure. |
| P3 | **Overlapping marks** when medians coincide, such as RFI and noise near 47–50% on pulse width. | Dodge marks vertically by 4 px, as the Readout does. |
| P3 | **Profile cycle divider in forced-colors dark** is drawn in the system GrayText colour, which can be green. | Use `CanvasText` at reduced alpha in forced-colors. |
