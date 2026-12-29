# PSC Candidate Assistant: design system and workflow

Status: adopted 2026-12-07, before Milestone 6. Since 2026-12-14 the extension's side
panel is the consolidated Pulsar Assistant design (§13), redrawn as one screen on
2026-12-29 (§14, which wins over anything earlier in this file). Section 12 lists the gaps the
Milestone 5 panel had; the port closes them.

This file wins over any general design skill or habit. Where a skill's advice conflicts
with this file, follow this file. Amend it with a dated entry in section 13; never
silently.

It draws on a review of six public design-skill resources: Anthropic's frontend-design,
Impeccable, Taste, ui-ux-pro-max, Vercel's web interface guidelines and a toolkit list.
The review, what was taken from each, and why none is installed as a skill are in
[`design/SKILL_REVIEW.md`](design/SKILL_REVIEW.md).

## 1. Product design philosophy

The panel sits next to a PSC candidate page. It helps a trained reviewer decide **where
to look first**. It never decides for them. Everything below follows from that.

1. **Evidence before verdict.** *(Amended 2026-12-07, §13: the panel now leads with a
   plain-language assessment, still after any major coverage notice.)* Coverage warnings come before the score. The score never
   appears without the comparison that gives it meaning. The plots and indicators are
   the evidence. The score summarizes them; it does not replace them.
2. **Every number carries its ruler.** *(Amended 2026-12-07, §13: on the Overview, the
   review priority and each key measurement carry a ruler; the raw score and its numeric
   ruler moved to Details.)* A value is shown next to what it is compared with:
   typical values from training, the held-out examples, or the searched range. A bare
   number is unfinished. This is the product's signature (section 2).
3. **Uncertainty is visible, not hidden.** Withheld scores, out-of-coverage results,
   unvalidated indicators and missing data are first-class states. They are never
   tooltips, fine print or grey text the eye skips.
4. **Say less, precisely.** Plain verbs, sentence case, no hype. "Not a probability" is
   said once, where the number is. The panel speaks like a careful colleague, not a
   product.
5. **Quiet until it matters.** A typical candidate produces a calm panel. Colour, weight
   and motion are spent on what changed or what is wrong, so they still mean something
   when they appear.
6. **The reviewer's page comes first.** The panel never covers PSC's page and never
   intercepts PSC's keyboard shortcuts. It is never more urgent than the candidate.

Surface mode: **Operate** (a tool used to get a job done). Scanability, consistency and
standard controls outrank expression. Identity lives in precise details and in one
signature, not in decoration.

## 2. Visual identity

**Character: a calibrated instrument readout.** It is quiet, exact and comparative. It
is not "space", not "AI", and not a dashboard.

**Signature move: the comparison ruler.** Each quantity sits on a thin horizontal ruler
that shows where it falls among the reference groups. The score already does this with
the held-out strip. Milestone 6 extends the same grammar to every indicator:
- one line;
- three reference marks, one per class (known pulsar, RFI, noise);
- the candidate as an ink tick.

A reviewer learns the grammar once and reads the whole panel with it. It is the one
place the design is allowed to be memorable. Everything around it stays plain.

**What the identity is not:**
- starfields;
- pulsar-beam or lighthouse illustrations;
- radio-dish icons;
- neon on black;
- glowing "signal" lines;
- a fake oscilloscope or terminal.

Those are costumes of the subject. They are banned (section 9).

**Inspirations: what each lends, and only that.**

| Source | What we take | What we leave |
|---|---|---|
| Chrome DevTools | Density: 20–24 px rows, hairline separators, collapsible sections, compact inspector-style property lists, respect for the host browser's look | Its toolbar chrome, icon-heavy controls, monospace everywhere |
| Linear | A disciplined neutral scale, a small type scale with weight steps, status shown by small precise marks rather than big colour fields | Product marketing gloss, gradients, brand purple |
| NASA Open MCT | Limit states as a vocabulary: in-range, caution, out-of-limits, stale, always with an icon and words; telemetry shown with its context | Mission-control darkness, multi-pane layout (we have one column) |
| CARTA | Plot honesty: perceptually ordered maps, stated orientation and units, linked views, readouts tied to the data | Its dense desktop chrome and default dark theme |

## 3. Typography

The panel ships offline under a strict CSP. Fonts come from the system: no web fonts and
no font files.

| Role | Face | Size / line height | Weight | Use |
|---|---|---|---|---|
| Body | `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` | 13 / 1.45 | 400 | Text, facts, indicator descriptions |
| Small | same | 12 / 1.4 | 400 | Captions, typical values, secondary notes |
| Micro | same | 11 / 1.3 | 400 / 500 | Plot ticks, ruler labels; never prose |
| Section title | same | 14 / 1.3 | 600 | `h2`, sentence case |
| Panel title | same | 15 / 1.3 | 600 | `h1`, once |
| Readout | same | 22 / 1.1 | 600 | The score value only |
| Identifier | `ui-monospace, "SF Mono", Menlo, Consolas, monospace` | 12 | 400 | Plot IDs, hashes, versions; nothing else |

**Rules:**
- **Sentence case everywhere.** No uppercase section labels and no letter-spacing on
  labels.
- **Numbers use `font-variant-numeric: tabular-nums`** wherever values are compared.
- **Units** follow a no-break space: `72.9 ms`, `300–400 MHz`, `pc cm⁻³`.
- **Ranges** use an en dash; minus signs use `−`.
- **Hierarchy comes from size and weight steps** in the table above, never from colour
  alone.
- **Prose lines** wrap naturally at panel width. Very long tokens (IDs, hashes) break
  with `overflow-wrap: anywhere`.
- **Decimals:** at most as many as the comparison needs. The score shows one; indicators
  show two or a percentage.

## 4. Spacing, layout and shape

- **4 px base grid.** The allowed steps are 2, 4, 8, 12, 16, 24 and 32 px.
- **Panel padding:** 12 px at the sides. Gaps between sections are 24 px; within a
  section, 8 px; within a row, 4 px.
- **One column.** Content is left-aligned on one edge. Values align in a column where
  rows compare.
- **Sections are separated by space and a hairline.** They are not cards. A filled
  surface is used only for:
  - the score block;
  - coverage notices;
  - plot backgrounds.
- **Radii:** 4 px for controls and plots; 6 px for the score block and notices. Nothing
  rounder, and no pills except the plot-ID chips.
- **No shadows.** The panel has one plane. Elevation is not needed in a side panel.
- **Borders** are 1 px hairlines in `--rule`, or `--rule-strong` where a boundary must
  hold.

## 5. Color

**Rule: colour is data.** Hue is reserved for three jobs:
1. **Reference classes:** known pulsar, RFI and noise, always the same three colours in
   every plot and ruler.
2. **States:** caution and out-of-coverage.
3. **Plot ink:** profile and DM curve.

Controls, headings and the score are neutral ink. Interactive affordance comes from
shape, border and underline, not from an accent hue. That keeps every colour meaningful.

### Tokens

Starting values. Each must pass the contrast checks in section 8 in both themes before it
ships. Measured values go in the review record.

| Token | Light | Dark | Job |
|---|---|---|---|
| `--ground` | `#f6f7f8` | `#141619` | Panel background |
| `--sheet` | `#ffffff` | `#1b1e22` | Score block, plot background, inputs |
| `--ink` | `#16191d` | `#e7e9ec` | Primary text, candidate tick, score value |
| `--ink-2` | `#474e59` | `#b4bac3` | Secondary text |
| `--ink-3` | `#68707c` | `#8f96a0` | Tertiary text; never below 4.5:1 on its background |
| `--rule` | `#dcdfe4` | `#2e3237` | Hairlines |
| `--rule-strong` | `#868d97` | `#6b717a` | Control borders, ruler axes, plot frames (≥3:1, non-text) |
| `--class-pulsar` | `#0072b2` | `#56b4e9` | Known-pulsar references (Okabe–Ito blue / sky blue) |
| `--class-rfi` | `#c4520a` | `#e69f00` | RFI references (vermilion / orange) |
| `--class-noise` | `#7d838c` | `#9aa1ab` | Noise references (neutral) |
| `--caution-ink` / `--caution-bg` | `#8a5a00` / `#fff5dc` | `#e6b450` / `#33280f` | Minor coverage warnings, unvalidated indicators |
| `--out-ink` / `--out-bg` | `#b42318` / `#fdeceb` | `#f08b80` / `#3a1b19` | Out of coverage, errors |
| `--plot-ink` | `#16191d` | `#e7e9ec` | Profile and DM-curve line |
| `--masked` | `#e8d9b0` | `#e8d9b0` | Masked channels on heatmaps (heatmaps stay light) |
| `--focus` | `--ink`, 2 px outline, 2 px offset | same | Focus ring; colour-free and always visible |

**Contrast check (WCAG 2 ratios, computed 2026-12-07 against `--sheet` / `--ground`):**

| Token | Light | Dark | Passes |
|---|---|---|---|
| `--ink` | 17.6 / 16.4 | 13.8 / 14.9 | text |
| `--ink-2` | 8.4 / 7.8 | 8.6 / 9.3 | text |
| `--ink-3` | 5.0 / 4.7 | 5.6 / 6.1 | text |
| `--rule-strong` | 3.4 / 3.1 | 3.4 / 3.7 | non-text |
| `--class-pulsar` | 5.2 / 4.8 | 7.3 / 7.9 | non-text and text |
| `--class-rfi` | 4.6 / 4.3 | 7.4 / 8.1 | non-text; text only on `--sheet` in light |
| `--class-noise` | 3.8 / 3.6 | 6.4 / 7.0 | non-text only in light; never for text there |
| `--caution-ink` on `--caution-bg` | 5.5 | 7.6 | text |
| `--out-ink` on `--out-bg` | 5.8 | 6.5 | text |

`--rule` is a hairline separator (1.9:1). It carries no information on its own, so it is
exempt; anything a reviewer must see uses `--rule-strong`. Recheck with APCA when tokens
change.

**Rules:**
- **Never colour alone.** Every class mark also has a shape: pulsar ●, RFI ✕, noise ○.
  Every state also has an icon and words.
- **Three hues at most** in any plot. No rainbow maps, and no traffic-light colouring of
  the score.
- **Dark theme** follows `prefers-color-scheme`. Heatmaps keep PSC's light ground and
  high-values-dark in both themes, so the reviewer sees what PSC shows.
- **Support `forced-colors: active`:** rulers and marks fall back to system colours, and
  states keep their icons.

## 6. Components

These conventions are binding. The markup stays native HTML: `button`, `details`, `dl`,
`table`, `figure`.

| Component | Convention |
|---|---|
| **Candidate header** | Plot ID (identifier face), telescope, band, and the comparison group, in one compact block. Status line below in body text; errors in `--out-ink` with an icon. |
| **Plot-ID chips** | The only pills. The selected chip is shown by an `--ink` border and weight, not by a fill colour. Scroll box at more than 12, with a count. |
| **Facts list** | `dl` grid: label in `--ink-2`, value in `--ink`, values tabular. Below 340 px panel width the label stacks above the value. |
| **Coverage notice** | A tinted block with a full 1 px border, an icon and a sentence saying what is unlike training and what that means. Major notices come before the score; minor ones sit with it. No one-sided stripe. |
| **Score block** | Readout in `--ink` with one decimal, a short caption, then the held-out comparison ruler, then the plain-language comparison lines. A withheld score shows the reason first; "Compute anyway" is a secondary button. An out-of-coverage score is struck through, in `--ink-3`, with its reason. |
| **Comparison ruler** | Signature (section 2). A 1 px axis in `--rule-strong`. Reference marks in class colours and shapes; the candidate as an `--ink` tick with a label. Class names at the left; counts in parentheses. Fits on one line at 320 px. |
| **Indicator row** | Name and value on one line, then the ruler, then the typical values. Explanation in a disclosure. Unvalidated indicators carry a caution icon and words. Rows are separated by hairlines, not cards. |
| **Plot figure** | Canvas plus caption. The caption states orientation, cycles, units and masking. Canvases have `role="img"` and an `aria-label` summarizing the data, such as "pulse peak near phase 0.3, width 53%". |
| **Buttons** | Primary: `--ink` fill with `--ground` text, one per view at most. Secondary: 1 px `--rule-strong` border. Both at least 24 px tall. Labels say the action ("Analyze", "Compute anyway", "Retry loading the model"). No arrows. |
| **Disclosure** | `details`/`summary` with the native marker, or one consistent chevron. Technical details, explanations and diagnostics live here. |
| **Diagnostics** | A table at the end, collapsed by default, in small text. Local only. |

## 7. Scientific data visualization

1. **PSC's orientation is preserved:**
   - frequency upward;
   - first subintegration at the bottom;
   - two pulse cycles with a faint divider;
   - high values dark.

   A reviewer must never have to mentally flip a plot between PSC and the panel.
2. **Display is not analysis.** Plots show the arrays PSC stores, resampled only for
   display. The caption says when a view is area-averaged and what native resolution
   was.
3. **Axes and units are stated.** Each plot says in its caption what x and y are, with
   units. Where space allows, there are ticks at the ends of the range. DM curves show
   the trial-DM range.
4. **Colour maps are greyscale** for heatmaps, matching PSC. Any future colour map must
   be perceptually ordered and colour-blind safe (cividis or viridis), with a legend.
5. **Masked data is shown, never hidden.** It is tinted, and the masked-row count is in
   the caption.
6. **Rulers and strip plots:**
   - one row per class;
   - dots show sources, nights or observations (units, not rows);
   - counts in labels;
   - "too few to compare" said in words below a minimum count.
7. **No implied precision or probability.** There are no gauges, rings, percentages of
   "confidence", or colour scales on the score. Uncertainty is shown as spread, through
   the reference dots, not as decoration.
8. **Text alternatives.** Every plot has an `aria-label` with its key reading. Every
   ruler's comparison is also written as a sentence.
9. **Same data, same look.** A known pulsar is the same colour and shape in every ruler
   and strip in the panel.

## 8. Interaction and accessibility

The standard is **WCAG 2.2 AA**, plus the rules below. These come from Vercel's web
interface guidelines and the Anthropic frontend-design floor, adapted to a side panel.

- **Contrast:** text at least 4.5:1, large text 3:1; class marks, rulers, focus rings
  and control borders at least 3:1 against their background. Measure in both themes.
- **Keyboard:** every control is reachable in a logical order. The focus ring is always
  visible (`:focus-visible`) and never removed. Enter submits the plot-ID field. The
  panel registers **no global shortcuts**, because PSC pages use single-key grading
  shortcuts.
- **Targets:** at least 24 × 24 px, including chips and disclosure summaries.
- **Status:** the status line is a polite live region. Errors say what happened and how
  to recover, and offer the recovery action (Retry, Reload the page).
- **No stale results.** While another candidate loads, or after an error, the previous
  result is hidden. Milestone 1 and 3 behaviour stays.
- **Motion:** nothing animates on load. Motion appears only in response to an action,
  for example opening a disclosure. It uses `transform` or `opacity`, lasts 150 ms or
  less, and is disabled under `prefers-reduced-motion`. Never `transition: all`.
- **Zoom:** usable at 200% browser zoom with no horizontal scrolling.
- **Semantics:**
  - one `h1`, then `h2` per section and `h3` per indicator;
  - `figure`/`figcaption`;
  - `dl` for facts;
  - native buttons;
  - decorative SVG `aria-hidden`.
- **States designed explicitly:** empty (no plot ID on the page), loading, typical,
  minor warning, withheld, out-of-coverage computed, error (image-only, single-pulse,
  HTTP, not signed in), and no model. Each has a screenshot in the QC matrix
  (section 11).
- **Copy:** use the reviewer's words (candidate, plot, band, DM), not the system's
  (payload, scorer, artifact).

## 9. Anti-AI-slop rules

Each rule below is a **ban** unless this file is amended. Review every change against
this list, by looking at screenshots, not just reading code.

**Layout and structure**
1. No uppercase, letter-spaced eyebrow or section labels.
2. No identical cards as the page structure, and no nested cards.
3. No hero-metric treatment: a big coloured number with a small label and decorative
   accents. The score is ink, at the readout size, always with its ruler.
4. No numbered markers (01 / 02) unless the content is a real sequence.
5. No one-sided coloured stripe on notices or boxes.
6. No decorative dividers, badges, or meta strings joined with middle dots.

**Surface**
7. None of the following:
   - gradients;
   - glassmorphism, blur, glows or neon;
   - drop shadows;
   - background textures or grids;
   - starfields;
   - illustrations of pulsars, dishes or beams.
8. No emoji or Unicode pictographs standing in for icons. Icons are a small set of
   authored SVGs with one stroke weight. The class marks ●, ✕ and ○ are data glyphs, not
   icons.
9. No sparkle, wand or "AI" iconography anywhere.
10. No monospace used as a "technical" costume. Monospace is for identifiers only.
11. No default indigo or purple "accent" hue. Colour follows section 5.

**Data and claims**
12. None of the following on the score:
    - gauges or rings;
    - progress bars;
    - percentage confidence;
    - traffic-light colours;
    - "likely pulsar" verdict labels.
13. No sparklines or charts as decoration. Every chart answers a reviewer question
    stated in its caption.
14. No smoothing, interpolation or colour-map choice that makes data look cleaner than
    it is.

**Copy**
15. No "AI-powered", "smart", "insights", "magic", "confidence", exclamation marks,
    apologies, or vague errors ("Something went wrong").
16. Don't repeat the same disclaimer in three places. Say it once, where it applies.
17. No `→` appended to buttons or links. No ellipsis except for a real follow-up step
    ("Loading…").

**Motion**
18. No entrance animations, no fade-ins on scroll, no hover lifts, no skeleton shimmer
    longer than the real load.

**Test before shipping:** cover the product name in a screenshot. If it could be any SaaS
side panel, it isn't done. If it reads first as a costume of a telescope instrument, it
has gone too far the other way.

## 10. Responsive side-panel requirements

Chrome's side panel is resizable. It is narrow by default and can be widened by the user.

| Panel width | Behaviour |
|---|---|
| 320–339 px (minimum) | One column. Facts labels stack above values. Heatmaps stack vertically. Rulers keep one line, with labels shortened to class names and no count suffix. |
| 340–479 px (typical) | Facts in two columns. Heatmaps side by side. Full ruler labels. |
| 480 px and wider | Same layout, capped at a 560 px reading width. Extra space becomes margin, not stretched plots. |

**Requirements:**
- **No horizontal scrolling at any width**, including at 200% zoom.
- **First screen at 360 × 640:** candidate identity, any major coverage notice, the
  assessment headline and the review-priority band with its ruler, without scrolling
  (amended 2026-12-07, §13; was "the score with its ruler").
- **Canvases re-render on resize** at device-pixel resolution. No blurry upscaling, and
  no layout shift as plots appear (reserve their aspect ratio).
- **Long IDs and messages wrap.** Nothing truncates silently.
- **Both themes and `forced-colors`** are tested at 320 and 420 px at minimum.

## 11. Workflow: plan, build, look, critique

Use this for every visual change in Milestone 6 and after.

**1. Brief.** Write down:
- the reviewer question the change serves;
- the states it touches;
- what must not change: data, scores, orientation, the security guarantees.

**2. Plan in tokens.** Do this before any CSS. Reread the calibration list in the
pinned frontend-design reference (`design/reference/frontend-design.SKILL.md`) first:
- a short ASCII wireframe at 360 px;
- the tokens and components used, from sections 3–6;
- any new token, with its job.

Check the plan against section 9. If a choice is a default you would make for any
panel, revise it and say why.

**3. Build on synthetic data only.**
- Use the preview: `node tools/preview-server.mjs`, or
  `chrome-extension://<ID>/src/sidepanel/sidepanel.html?preview=<case>`.
- Fixtures come from `tests/fixtures/`. Never design against PSC data.

**4. Screenshot matrix.** Run `node tools/design-check.mjs --url <local page> --out
<dir>`. It renders each width and theme in headless Chrome, saves full-page shots, runs
axe-core and flags horizontal overflow. Capture every affected state at:
- 320, 360, 420 and 560 px (the tool's default);
- light and dark;
- plus `forced-colors` for any change to colour or marks.

Shots go to `design/shots/<date>-<topic>/`.

Screenshots may be committed, real PSC candidates included (the owner's decision,
2026-12-29). Crop out tabs, bookmarks and account details first.

**5. Critique.** Look at the shots, not the code. Fill a review record
`design/reviews/<date>-<topic>.md` with:
- **Slop check:** each section 9 rule, pass or fail, with the screenshot that shows it.
- **Scientific integrity:**
  - wording ("not a probability" once, where the number is);
  - comparison present;
  - uncertainty states visible;
  - PSC orientation kept.
- **Heuristics:** Nielsen's ten heuristics scored 0–4 (rubric adapted from Impeccable's
  critique), plus a cognitive-load count of distinct things the first screen asks the
  reviewer to read.
- **Accessibility:** walk through the pinned Vercel checklist
  (`design/reference/web-interface-guidelines.AGENTS.md`), plus:
  - contrast measured, both themes;
  - keyboard pass;
  - 200% zoom;
  - reduced motion;
  - screen-reader labels on plots.
- **Squint test:** blur the shot. Do the warning, the score and the evidence read in
  that order?
- **Cover-the-name test** (section 9).
- **Priority issues** P0–P3, with the fix for each.

**6. Fix in batches, then look again.** Re-shoot the same matrix and put before and
after side by side in the record. A change is done when no P0 or P1 is open.

**7. Verify behaviour.**
- `npm test` and `python -m unittest discover -s tests` pass.
- Parity and security tests are unchanged.
- No new permission, request or dependency.

**8. Live check at milestone end only.** Done with the owner, under the rules in
`LIVE_TESTING.md`: one page at a time, nothing submitted, aggregates only in the record.

## 12. Known gaps in the current panel (Milestone 5 build)

Seen in the 2026-12-07 live screenshots and in `src/sidepanel/sidepanel.css`.
Milestone 6 starts here.

| Gap | Rule |
|---|---|
| Section headings are uppercase with letter-spacing | §3, §9.1 |
| Coverage warnings use a left stripe | §6, §9.5 |
| Each indicator is a filled card; the panel reads as a card stack | §4, §9.2 |
| Score value is 28 px bold in the accent colour | §9.3, §5 |
| An indigo accent (`#3b5bdb`) is used for controls, the score and pulsar marks alike, so colour does not mean one thing | §5 |
| RFI and noise dots share one grey in the held-out strip; class identity relies on colour and row only | §5, §7.6 |
| Indicators show typical values as text, not on a ruler | §2, §6 |
| No explicit `:focus-visible` style; buttons rely on browser defaults | §8 |
| Plot canvases are named (`aria-label="Pulse profile"`) but their labels summarize no data; plots have no ticks, and captions lack units on some axes | §7.3, §7.8 |
| The reused-data caveat appears in both the score block and the footer | §9.16 |
| axe-core (synthetic preview, 320 and 420 px): `aria-label` on a plain `div` (`#detected`, serious); the indicator caution text fails contrast in light mode (serious); no `main` landmark (moderate) | §8 |
| Not yet checked at 320 px, at 200% zoom, or under `forced-colors` | §10 |
| The withheld hint (`render.js`) says the indicators "still apply" even when the band warning says their typical values may not (found in the Milestone 6 prototype review) | §1.3, §1.4 |

## 13. Amendments

- 2026-12-07: adopted. Same day: pinned references added (`design/reference/`), axe-core
  4.14.1 pinned as a dev dependency, and `tools/design-check.mjs` written; the first
  baseline axe findings were added to §12.
- 2026-12-07: three synthetic Milestone 6 prototypes (`design/prototypes/`) built and
  critiqued (`design/reviews/2026-12-07-m6-*.md`); one panel gap they exposed added to
  §12. No rule changed.
- 2026-12-07: **consolidated Milestone 6 direction** (`design/prototypes/assistant/`),
  after the owner reviewed the three prototypes. The owner asked for information
  relevance over density, plain-language assessments, fewer disclaimers and less reading,
  and allowed this file to bend where it blocked usability. Review:
  `design/reviews/2026-12-07-m6-assistant.md`. Decisions:
  1. **Three workspaces** on a bottom tab bar (`role="tablist"`, arrow keys):
     - **Overview** answers "what is this, and should I look now?";
     - **Signals** holds the interactive evidence;
     - **Details** holds everything else, in disclosures.

     Nothing was deleted; it moved. The raw score, logits, full reference, metadata,
     coverage, model information, diagnostics, rollback and cache controls live in
     Details or Settings.
  2. **Assessment first** (§1.1 amended). The Overview leads with one of five headlines,
     from the EXP-017 rule (`experiments/exp017_results.md`):
     - Pulsar-like signal;
     - Interference-like signal;
     - Noise-like: no clear periodic signal;
     - Inconclusive;
     - Not assessed, or No assessment.

     Each headline comes with the model's "most similar to" class sentence and an exact
     two-term "why". **"Pulsar-like" describes the model's similarity, which EXP-017 A1
     allows. It is not the banned "likely pulsar" verdict (§9.12), which stays banned.**
     Inconclusive and unsupported states use neutral ink and a neutral glyph; class
     glyphs keep their class colours.
  3. **Review priority replaces the raw score on the Overview.**
     - Bands are Higher, Unclear or Lower, defined only by the survey's held-out
       reference.
     - The ruler shows one row of marks per class, the candidate tick, and the three
       zones the rule implies.
     - The band label is ink, never colour-coded, so §9.12 holds.
     - The number, with its numeric ruler and comparison sentences, is in Details.
  4. **Key measurements** on the Overview are four rows: name, a compact 88–180 px ruler
     of training medians, and the value. The rows carry no comparative words, because
     "less consistent" overstated 0.94 against 0.95. The ruler's text alternative
     carries the medians.
  5. **Limitations said once.**
     - A quiet "Research preview" text button in the header opens Model information,
       which states the limits once (§9.16).
     - Candidate-specific cautions stay prominent.
     - Counter-physical explanation terms appear inside the assessment, beside the
       reason they qualify.
     - The intermittent and narrowband cautions (EXP-013, EXP-016 A2) appear only when
       they could mislead that candidate, that is, when the band is not already Lower.
  6. **Navigation.**
     - A candidate bar: previous and next, plot ID, survey, and an "n of N" button that
       opens the page's queue. It replaces the plot-ID chips, so the only pills are gone.
     - Plot-ID search becomes an icon action.
     - Settings is a native `dialog`: theme override, model (deployed or rollback), retry
       loading the model, clear cache.
  7. **Signals.**
     - One shared phase axis for the profile, FvP and TvP, with a synchronized cursor and
       readout, drag-to-zoom, presets (2 cycles, 1 cycle, pulse) and keyboard stepping
       while a plot has focus. No global shortcuts (§8 holds).
     - Heatmaps are drawn from the display grid at native resolution with smoothing off
       (§7.2, §9.14).
     - The profile shades the bins at or above half the peak: the measurement drawn
       where it is taken.
     - The DM curve has a best-DM marker and a hover readout.
     - Every measurement, including frequency and time coverage and the unvalidated DM
       peak, has a disclosure with its ruler, how it is measured, and help text.
  8. **Tokens.**
     - Added: `--surface` (`#f6f7f8` / `#23272c`) for the assessment block, states and
       the search strip; `--caution-rule` and `--out-rule` for notice borders
       (decorative, like `--rule`); `--halfpeak` for profile shading.
     - Changed in dark: `--ink-3` is now `#959ca6` (5.4:1 on `--surface`), and
       `--caution-bg` is now `#2c230e`.
     - The panel ground is `--sheet`, which reads as one calm plane beside PSC's white
       page.
     - Contrast of every new pair is in the review record.
  9. **Type.** Two new roles:
     - assessment headline, 18 / 1.25 / 600;
     - vitals (period, DM), 16 / 1.3 / 600.

     The 22 px readout is now used only in Details.

- 2026-12-14: **ported into the extension** (`src/sidepanel/`), plain JS, no new
  dependency. The prototype's views, rulers and assessment rule moved in as
  `render.js`, `plots.js`, `rulers.js` and `assess.js`; the controller and the real
  analysis pipeline are unchanged. The scorer now exposes its stacker (read-only) so the
  per-input explanation runs with the deployed model. Owner-approved changes from the
  prototype review:
  1. **Tabs at the top**, DevTools style (text only, underline on the selected tab),
     sticky under the candidate bar. The bottom tab bar was a phone pattern.
  2. **Priority ruler:** units closer than one mark width spread over three sub-rows per
     class, so dense RFI clusters stay countable.
  3. **Measurement rulers:** overlapping class marks stack upward, and each ruler shows
     its two end values.
  4. **"Research preview"** is a plain muted label, not a link-styled control. Model
     information stays in Details.
  5. **Details** opens its first section by default, so the tab is never a blank list.
  6. The theme choice lasts for the panel session only: the extension persists nothing.

  Checked with `tools/design-check.mjs` at 320/360/420/560 px, light and dark, on three
  synthetic cases (in coverage, masked GBNCC channels, withheld band): 0 axe violations,
  no horizontal overflow. Not yet checked live on PSC.

## 14. One screen (Milestone 7, 2026-12-29)

The owner found the Milestone 6 panel cluttered, graphs included, chose a new design from a
mockup, and asked for smooth transitions between the buttons. Where this section and an
earlier one differ, this one wins. The science rules do not change: PSC orientation, masked
rows shown, "not a probability", no tuned cut-off, no stale result while loading.

### 14.1 Structure

1. **One screen instead of three tabs.** Top to bottom: the coloured field (plot ID, headline,
   one sentence, one graph, four graph buttons), review priority, cautions, four measurements,
   All details. It is meant to fit 360 × 800 with no caution showing.
2. **One graph at a time.** Time and Band are stacked lines, Profile and DM single curves.
   Stacks have at most 20 lines and 64 phase bins per turn; longer arrays are averaged for
   display, and the caption gives the rows per line. All lines of a view share one height scale, set
   by the highest point or by six times the bin-to-bin noise, whichever is larger.
   The greyscale plots, at native resolution, stay in the details.
3. **Review priority is one scale**: the range of held-out RFI and noise, the range of
   held-out known pulsars, and a pin. The full ruler, with every mark, is in the details.
4. **Measurements carry one plain word** (Narrow or Wide, Strong or Weak, Steady or Patchy).
   The word says which side of a midpoint the value falls on: halfway between the survey's
   known-pulsar median and the class median farthest from it. It describes a measurement,
   never a class, and there is none when the plot is outside coverage. A tap opens the medians.
   (Amends §13, "rows carry no comparative words".)
5. **All details** is a full-height native `dialog` with everything that was in Signals,
   Details and Settings.

### 14.2 Colour and type

- The field takes the colour of the model's most similar class: blue for known pulsars, rust
  for interference, grey for noise, pale neutral for inconclusive, not assessed, loading and
  empty. The headline always says the same in words, so colour is never the only signal.
  (Amends §13, "neutral ink" headlines.)
- Instrument Sans (OFL, bundled as one 29 KB file) replaces the system font.

### 14.3 Motion

- Motion only answers a tap or a new plot. The graph's lines and field colour morph over
  420 ms, the underline and the sheet move over 320 ms, a measurement opens over 260 ms.
  Frames in between are motion, not data.
- With `prefers-reduced-motion` every change is immediate.

### 14.4 The summary sentence (2026-12-29, after the first live plot)

- On a live AO327 pulsar the summary read "A narrow pulse raises its priority; consistency
  over time lowers it" above a row saying "Steady". The term is real: the frozen stacker
  weights time coherence below RFI's, and AO327 pulsars and RFI have the same training median
  (0.83). The words were the problem, because they made a normal pulsar trait sound bad.
- A reason that runs against physical expectation now gets its own sentence, which says what
  the model did and what is normal for a pulsar. It is left out when a caution says it.
- The summary never contradicts a measurement row's plain word.
- "Model output and explanation" gives the medians behind it. The model and scores are unchanged.

### 14.5 The DM graph as a check on the headline (2026-12-29, practice grading)

The DM graph is what graders look at first and the model never sees. The deployed code was run
on all 2,746 labelled local plots (AO327 and GBNCC). These counts are descriptive, not a
held-out test: most of the plots trained the model, the RFI set was partly selected by low DM
(EXP-011), and the rules below were chosen on the same plots.

- **`dm-zero`**: the graph is highest within 1 pc cm⁻³ of zero. Shown when the band is not Lower,
  and on plots that are not assessed. All 28 GBNCC RFI plots not ranked Lower get it, as do 9 of
  212 GBNCC known-pulsar plots. None of the 44 catalogue-matched plots with a best DM under 16 does.
- **`dm-edge`**: highest at the lowest trial DM, which is above zero. AO327, not Lower: 48 of 62
  RFI plots and 12 of 491 known-pulsar plots. A caution only.
- **`dm-clear`**: profile S/N of at least 15, a peak well inside the searched range, and a band
  below Higher. 109 of 343 such known-pulsar plots, 1 of 1,941 RFI and noise plots.
- **Headline.** When `dm-zero` meets a pulsar-like class, or `dm-clear` an interference-like or
  noise-like one, the headline adds ", but check", the field goes neutral and the reason
  replaces the summary. An Inconclusive headline keeps its word and gets the same reason.
- The intermittent caution does **not** soften the headline: it appears on 59 of 295 AO327
  known-pulsar plots headlined Pulsar-like.
- Time coverage is given as a share of the unmasked slices when fewer than 8 have data.
- The model, scores and bands are unchanged (checked on all 2,746 plots).

### 14.6 The retrained model (2026-12-29)

`hybrid_dm_v2` reads the shape of the DM graph, so the rules of §14.5 were checked again on the
2,746 labelled plots and the 592 fresh ones of EXP-018. The layout is unchanged. The older
models keep the rules of §14.5.

- **`dm-zero` stays**, reworded: 12 of the 17 fresh GBNCC RFI plots not ranked Lower get it, and
  none of the fresh pulsar plots does. It still softens the headline.
- **`dm-edge` is dropped** when there is a score: no AO327 RFI plot needs it now, and the plots
  it marked were pulsars. **`dm-clear` is dropped**: it fired on one pulsar and one noise plot.
- **`narrowband` is dropped, `intermittent` stays**, as the injection check in
  `experiments/exp018_results.md` supports.
- **Reasons and the explanation show six sums**, not 23 inputs: image pattern, pulse width, signal
  strength, across the band, over time, DM graph. The sums are exact. A DM graph is called a
  "clear peak" only when it raised the score.
- The band rule is unchanged; its held-out examples now belong to the retrained recipe.

### 14.7 The Inconclusive summary (2026-12-29, after a live plot)

- "The measurements are nearest the known pulsars training medians" was jargon. The summary now
  says it as a grader would, in about two lines: "Parts of it look like a pulsar, but a DM graph
  highest at zero counts against it."
- It names a mark against the plot only if that is the largest thing that lowered the score. A
  trait that is visible but did not lower it, such as patchiness over time, is left to its row.
- "Model output and explanation" keeps the exact reason. The scores and the rule are unchanged.
