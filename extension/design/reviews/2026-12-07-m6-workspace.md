# Review: Research Workspace prototype (2026-12-07)

- Prototype: [`../prototypes/workspace/`](../prototypes/workspace/).
- Shots: [`../shots/2026-12-07-m6-prototypes/workspace/`](../shots/2026-12-07-m6-prototypes/workspace/).
- The slop table and heuristic scores are in the [comparison record](2026-12-07-m6-comparison.md).

## Brief

Reviewer question: "Which of the candidates on this page should I open, and what is the evidence for this one?"

Structure:
- **Candidate queue.** Every plot ID on the page with its state: the score to one decimal, "withheld", "error" or "not analyzed". It collapses to a one-line bar with previous and next below 420 px.
- **Views.** A tablist with Summary, Evidence, Plots and Details.
- **Plots view.** Large plots, one at a time, with a shared-phase profile and a display-only phase cursor.

## Scientific integrity

- "Not a probability" appears once, next to the number. The synthetic caveat sits beside the comparison, in caution colour with an icon.
- Major notices sit above the tablist, so they come before the score in every view.
- Out-of-coverage scores are struck through, both in the score block and in the queue.
- **The Summary's "Furthest from the training medians" is an invented ranking.** It picks three indicators by normalised distance to the nearest class median. That implicitly weights the indicators and suggests the chosen ones are the most informative. Nothing in EXP-010/011 supports it. It is P1, because it is a scientific claim in the interface.
- Coverage is not carried onto the indicator rulers (P2).
- The plots keep PSC's orientation. The cursor marks the heatmap only at its edges, so it never covers data.
- Fixed in review:
  - The profile S/N ruler is placed on a log axis, but it was labelled "0.0 … 315.2" as if linear. Its far end now reads "(log)" and its aria label says logarithmic.
  - The plot-ID placeholder had copied a real (already public) PSC plot ID from the live panel. It is now synthetic.

## Accessibility

- **axe:** 0 violations in 128 renders, including the Plots and Evidence views and forced colours. 74 colour-contrast nodes were left "incomplete" and not checked by hand.
- **200% zoom:** at 160–180 px viewports, the tablist overflowed sideways. Fixed in review: the tabs now wrap, and the re-check is clean.
- **Keyboard:** I did not re-test this here; it was tested by the building agent.
  - Correct ARIA tabs with a roving tabindex.
  - Arrow keys, Home and End work only inside the tablist and the segmented plot control.
  - The phase cursor has a keyboard slider.
  - No global shortcuts.
- **Labels:** canvases carry data summaries. Each ruler has a label sentence plus visible typical values.
- **Screen readers:** not tested.

## Squint test

Reading order: notice, then the score block, then the indicators. That order holds.

At 420 px and wider, the expanded queue (about 5.5 rows) comes before everything and pushes the score below 640 px.

## Cover-the-name test

It **passes, narrowly**. The tabs and the boxed score block are the most generic shapes of the three. The rulers and the struck values in the queue are what make it this product.

## Issues

| P | Issue | Fix |
|---|---|---|
| P1 | "Furthest from the training medians" is an unsupported ranking of indicators. | Show all five indicators in a fixed order (DESIGN.md: the same data has the same look), or a fixed pair (pulse width, profile S/N) chosen by an explicit decision and stated as such. |
| P2 | At 420 px and wider, the queue pushes the score off the first screen. | Make the queue collapsible at every width and remember its state. Collapse it by default when there are more than 5 plot IDs. |
| P2 | Evidence is hidden behind a tab. For a calm candidate, that is fine. For a surprising score, the reviewer needs the indicators next to it. | Keep the Summary's indicator rows, but show all five as one-line rulers (see P1). |
| P2 | Coverage is not carried onto the indicator rulers. | Take the Readout's dashed-axis treatment. |
| P2 | Rule 16: "withheld" is said in the status line, the notice and the score block. | Keep it in the score block and the status line. The notice states the cause only. |
| P3 | Some extension text values use a hyphen-minus ("-0.03"). | Format through the same `minus()` helper as the rulers. This affects `indicators.js` output when it is adopted. |
| P3 | The loading view repeats the status line and has no cancel. | Show one line, plus a "Stop" secondary button that aborts the fetch. |
