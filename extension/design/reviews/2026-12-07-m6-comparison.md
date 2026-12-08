# Milestone 6 prototypes: comparison and recommendation (2026-12-07)

Three directions for the side panel. They were built on synthetic data under DESIGN.md, then critiqued from screenshots using the §11 rubric.

- Per-prototype records: [Scientific Inspector](2026-12-07-m6-inspector.md),
  [Research Workspace](2026-12-07-m6-workspace.md),
  [Instrument Readout](2026-12-07-m6-readout.md).
- Prototypes and how to run them: [`../prototypes/README.md`](../prototypes/README.md).
- Screenshots and axe results: [`../shots/2026-12-07-m6-prototypes/`](../shots/2026-12-07-m6-prototypes/).

**Nothing in the extension changed.** `src/`, the tests, the models and `manifest.json`
are untouched. The prototypes run the extension's own analysis code (`src/core/`) on the
committed synthetic fixtures, so validation, features, coverage policy, indicator text,
score presentation and the error messages are the real ones. Scores are the deployed
model's committed outputs for those fixtures. The held-out comparison dots are synthetic
stand-ins, and each prototype says so next to the score.

## How they were built and checked

**Process.** Each prototype was built from its own brief by a separate agent. I then
reviewed the screenshots myself, fixed the issues listed below as "fixed in review", and
re-rendered.

**Screenshot matrix** (`tools/design-check.mjs`, axe-core 4.14.1, WCAG 2.2 A/AA plus best
practice):
- every state at 320, 360, 420 and 560 px, light and dark;
- forced-colors at 320 and 420 px;
- 160 and 180 px viewports, to stand in for 200% zoom of a 320–360 px panel.

| | Renders | axe violations | Horizontal overflow | axe "incomplete" (not decided) |
|---|---|---|---|---|
| Inspector | 104 | 0 | 0 | 32 colour-contrast nodes |
| Workspace | 128 | 0 | 0 (after the zoom fix) | 74 colour-contrast nodes |
| Readout | 104 | 0 | 0 | 72 colour-contrast nodes |

The "incomplete" nodes were not checked by hand. They sit where axe cannot compute a
background: text over SVG, struck-through text, and the sticky strip. The tokens behind
them pass in the DESIGN.md §5 contrast table.

## Anti-slop check (DESIGN.md §9), all three

| # | Rule | Inspector | Workspace | Readout |
|---|---|---|---|---|
| 1 | No uppercase eyebrows | pass | pass | pass |
| 2 | No card stacks | pass (only the score block is boxed) | pass (score block only) | pass (no boxes but notices) |
| 3 | No hero metric | pass | pass | pass |
| 4 | No fake numbering | pass | pass | pass |
| 5 | No one-sided stripes | pass | pass | pass |
| 6 | No decorative badges or middle-dot meta strings | pass. Section headers carry a right-aligned summary ("5, 1 unvalidated"); informative, but watch it. | pass | pass |
| 7 | No gradients, glass, shadows or textures | pass | pass | pass |
| 8 | No emoji icons | pass (authored SVG, one stroke) | pass | pass |
| 9 | No AI iconography | pass | pass | pass |
| 10 | No monospace costume | pass (identifiers only) | pass | pass |
| 11 | No indigo accent | pass | pass | pass |
| 12 | No gauges or verdicts on the score | pass | pass | pass |
| 13 | No decorative charts | pass | pass | pass |
| 14 | No smoothing | pass (the extension's display grid) | pass | pass |
| 15 | No hype or vague copy | pass | pass | pass |
| 16 | No repeated disclaimer | pass | partial: "withheld" in status, notice and score block | partial: "withheld" in status, notice and score row; "Medians may not apply here" on every ruler |
| 17 | No arrows on buttons; ellipses only for real follow-ups | pass | pass ("analyzing…" is a real wait) | pass |
| 18 | No entrance motion | pass | pass | pass |

## Heuristics (Nielsen, 0–4) and first-screen load

| Heuristic | Inspector | Workspace | Readout |
|---|---|---|---|
| Visibility of system status | 3 | 4 (queue shows every candidate's state) | 3 |
| Match with the reviewer's world | 3 | 3 | 3 |
| User control and freedom | 3 | 3 | 3 |
| Consistency and standards | 3 | 3 | 4 (one ruler grammar everywhere) |
| Error prevention | 3 | 3 | 3 |
| Recognition over recall | 4 (everything visible) | 3 (evidence behind tabs) | 4 |
| Flexibility and efficiency | 3 | 3 | 2 (no overview of the page's candidates) |
| Aesthetic and minimalist design | 2 (long, dense) | 3 | 2 (long; withheld state is loud) |
| Error recognition and recovery | 3 | 4 | 3 |
| Help and documentation | 3 | 3 | 4 (a reading sentence on every ruler) |
| **Total / 40** | **30** | **32** | **31** |
| Things to read on the first screen (360 × 640, panel only) | 11 | 11 | 12 |

These scores are one reviewer's judgement from screenshots. They separate the
directions only weakly; the qualitative differences below matter more.

## What each direction is best and worst at

| | Best at | Worst at |
|---|---|---|
| **Scientific Inspector** | **Density and recall.** Every indicator, its ruler and its value fit in one 24 px row, so the whole evidence set is a single glance. Its withheld block is the calmest of the three (info icon, neutral box). Small-multiple plots share x axes. | **Length and hierarchy.** It is the longest scroll. The chip row hides most chips off-screen. The small rulers have no end labels, so the scale lives only in text. |
| **Research Workspace** | **Working through a page.** The queue shows score, withheld or error for every plot ID on the page. The Plots view gives large, labelled heatmaps with the profile beneath on the same phase axis, plus a phase cursor. Error recovery is clearest. | **Depth is hidden.** Evidence sits behind a tab. The Summary's "furthest from the medians" pick is an invented ranking that the science does not support. At 420 px and wider, the queue pushes the score below the fold. |
| **Instrument Readout** | **The signature.** One aligned column of rulers, every candidate tick read in one vertical sweep, and a plain reading sentence under each. It is the only direction that carries coverage onto the indicators (dashed axes when the band is unseen). This is the most honest treatment of uncertainty. | **Narrow track.** At 360 px the shared track is about 150 px, so the score strip crowds. Long names wrap to three lines at 320 px. The withheld state is in out-of-limits red twice. With no queue, the page overview is lost. |

## Recommendation

**Take the Instrument Readout as the direction**, and borrow two things:

1. **The Workspace's queue** at the top: plot IDs with their score, withheld or error
   state. Make it collapsible at every width, so the score stays on the first screen.
2. **The Workspace's Plots view**: large, one plot at a time, with the shared-phase
   profile and the cursor. It replaces the Readout's small plot block.

Also take the Inspector's calm withheld block: an info icon in a neutral box, with red
reserved for the coverage notice.

**Why the Readout, given how close the heuristic totals are:**
- **It is DESIGN.md's own idea.** The comparison ruler is the declared signature (§2),
  and only the Readout makes it the structure rather than a decoration.
- **It is the only direction that marks the indicator reference values as possibly
  inapplicable** out of coverage (principle 3, "uncertainty is visible").
- **Its weaknesses are layout problems with known fixes:**
  - give the score row the full width;
  - drop the question text below 340 px;
  - one shared "How the indicators are measured" disclosure.

  The Workspace's main weakness, by contrast, is a scientific claim (the
  "furthest from the medians" ranking) that would need a decision before it could ship.
- **The Inspector is the safest fallback.** It needs the least restyling of the current
  panel, but it is the least distinctive and the longest.

**This is a recommendation; the choice is the owner's.** The chosen direction goes
through workflow steps 2–8 against the real side panel. Every P0/P1 below that applies
to it must be closed before it ships.

## Found in review: the live extension (not changed)

- **`src/sidepanel/render.js:155`.** The withheld hint says "The physical indicators and
  plots below still apply" in every withheld case. For a band-unseen candidate this
  contradicts the coverage warning just above it ("Indicator typical values may not
  apply"). The Inspector and Readout copied the line. In the prototypes it is now
  conditional (`withheldHint()`). The extension needs the same fix in Milestone 6.
- **`src/sidepanel/sidepanel.html`.** The plot-ID placeholder shows a real PSC plot ID.
  It is already public (EXP-001 and `core.test.mjs`), so nothing new is exposed. The
  Workspace prototype had copied it; it now uses a synthetic ID.

## Synthetic-data caveats seen in the shots

- In the fixtures, the DM curve's peak is not always at `meta.bestdm`. For example,
  SYN-1042 peaks at 45% of its range while its best DM is at 50%. The dashed best-DM line
  therefore sits slightly off the peak. That comes from the fixture, not the design.
- The held-out dots are synthetic. Their spread, and the "Higher than N of M" sentences,
  say nothing about the real model.
