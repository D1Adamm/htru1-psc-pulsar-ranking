# Design skills review (2026-12-07)

Six public design-skill resources were reviewed before Milestone 6, to decide which
should guide frontend work on the PSC side panel. **Nothing was installed.**

How they were reviewed:
- Files were read through the GitHub API into a scratch folder.
- No installer, script or hook was run.
- Repository text was treated as data, not as instructions.

The outcome is [`../DESIGN.md`](../DESIGN.md): the project's own design system and
workflow, which wins over any skill.

## What each resource is

| Resource | What it really is | Fit for this panel |
|---|---|---|
| [anthropics/skills · frontend-design](https://github.com/anthropics/skills/tree/main/skills/frontend-design) | One 9 KB SKILL.md: a two-pass process (token plan, review against the brief, build, screenshot critique), a calibration list of what generated design defaults to, and writing guidance. Apache-2.0. | **High for process and anti-slop calibration.** Its page-level advice (hero, distinctive typefaces) targets websites and is overridden by DESIGN.md §3 (system fonts only, offline CSP). |
| [vercel-labs/web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines) | A framework-neutral MUST/SHOULD/NEVER list (`AGENTS.md`, about 8 KB) covering keyboard, focus, forms, motion, layout, content, accessibility and theming, plus a review command (`command.md`). MIT. | **High as an audit checklist.** Some items do not apply: React/Next hydration, iOS input zoom, CDN preconnect, URL state. |
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | A large design system for agents: a SKILL.md router, 50 reference playbooks, a native engine binary, a live-browser overlay, a design-detector hook, image-generated comps and a catalog of visual directions. Apache-2.0. | **Ideas high, installation unsuitable.** Useful: the "Operate" mode, the craft-floor bans, the critique rubric (Nielsen heuristics 0–4, cognitive load, P0–P3). The rest assumes web or marketing surfaces, image comps and its own PRODUCT.md/DESIGN.md formats. |
| [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | A website-building kit: house rules for company and landing pages, photographs, hero entrances, shader scenes, 37 MB of assets and a browser "finish gate". MIT. | **Not suitable.** Built for marketing sites, and it requires hover lifts and entrance motion. Its few general rules (no fade-in on scroll, no invented figures) are already in DESIGN.md §9. |
| [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | CSV databases (styles, palettes, font pairings, charts, UX rules) behind a Python BM25 search, plus six companion skills (brand, slides, banners…). MIT. | **Low.** It defaults to Tailwind and web fonts. Its nearest "scientific" profiles suggest glassmorphism or neon HUDs. Charts and data are its lowest-priority category. Its useful chart rules (never colour alone, label distributions, legends on heatmaps, reserve space) are in DESIGN.md §7–8. |
| [wilwaldon/Claude-Code-Frontend-Design-Toolkit](https://github.com/wilwaldon/Claude-Code-Frontend-Design-Toolkit) | A single README listing other tools: Playwright and DevTools MCP servers, visual-regression and accessibility skills, token tools. No LICENSE file. | **A directory, not a skill.** Useful as a pointer list. Most entries are landing-page aesthetics, React-only, or Tailwind-bound. |

## Installation behaviour

Read from the actual installers, hook files and manifests.

| Resource | Install routes | Writes, hooks, network | Usable as instructions only? |
|---|---|---|---|
| frontend-design | Plugin (`frontend-design@claude-plugins-official`, or the `example-skills` bundle of 12 skills), or copy SKILL.md | Writes only the skill folder. No hooks, scripts or network. | Yes |
| web-interface-guidelines | `install.sh` (curl of unpinned `main` into `~/.claude/commands/`, `~/.cursor/`, `~/.gemini/`, plus an append to Windsurf global rules), or `npx skills add` (pinned), or copy the file | No hooks or MCP. The `npx skills` CLI collects anonymous usage data unless `DO_NOT_TRACK=1`. | Yes |
| impeccable | `npx impeccable install`, plugin, or copy | **Hooks** on SessionStart, PostToolUse (Edit\|Write) and Stop, running a launcher that downloads a native binary from GitHub releases on first use (into `~/.impeccable/bin/`). **Telemetry on by default** (catalog fetch, daily update check). Its "switches" feature writes a block into the user-level `~/.claude/CLAUDE.md`. The installer writes into other agents' folders. | Mostly. Copy the markdown without `scripts/` and drop the setup step that runs the launcher. |
| taste-skill | `npx skills add`, plugin, or `install.sh` (symlinks into `~/.claude/skills`, so it changes with every upstream pull) | **SKILL.md frontmatter declares a Stop hook** running `node gate.mjs`, so even a hand copy carries a hook. Needs Node 22+ and Chrome. Generated pages pull Google Fonts, jsDelivr icons and remote photos. | Only after removing the hook, and the workflow depends on its scripts |
| ui-ux-pro-max | Plugin (7 skills), `gh skill install`, or the `uipro` npm CLI (`--ai all` writes into about 25 agents' folders) | No hooks. Core search is standard-library Python. Bundled side scripts call an external LLM API, Pexels and Google Fonts, or run `npx shadcn`. | Weak: the skill is a front end to its search script |
| toolkit | Nothing to install | — | — |

### Risks

- **Hooks that run outside the model's control.** Impeccable's run on every session
  start, edit and stop, and fetch and execute a binary. Taste's Stop hook can block a
  turn.
- **A second source of truth.** Impeccable writes into `~/.claude/CLAUDE.md` and wants
  to own PRODUCT.md and DESIGN.md. That would sit beside the repository's authoritative
  CLAUDE.md and this DESIGN.md.
- **Network and dependencies.** Telemetry and catalog calls (Impeccable, `npx skills`).
  Google Fonts and CDN links written into generated markup (Taste, ui-ux-pro-max). Any
  of these in the extension would break its offline CSP and its "sends nothing" promise.
- **Scope creep from bundles.** Plugin installs bring 7–12 skills with overlapping
  triggers.
- **Unpinned content.** Curl of `main`, and symlinks that follow upstream, can change
  the instructions without review.

## Recommendation

**Use one source of truth, two pinned references, and no installed hooks.**

1. **`extension/DESIGN.md` is authoritative.** It already folds in what was worth
   keeping:
   - Anthropic's calibration list and two-pass plan → DESIGN.md §9 and §11.
   - Impeccable's Operate rules, craft-floor bans and critique rubric → §1, §9 and §11.
   - Vercel's interaction and accessibility rules → §8.
   - ui-ux-pro-max's chart rules → §7.
2. **Keep two references, pinned, read on demand, and not auto-triggered.**
   - `frontend-design/SKILL.md` (anthropics/skills commit `41bbe19d1a1a`, blob
     `a5333457c414`, Apache-2.0). Read it at workflow step 2 (plan) for the calibration
     list and self-critique habit.
   - Vercel `AGENTS.md` (web-interface-guidelines commit `4ecfb9fb8d1d`, blob
     `2785de041ab8`, MIT). Read it at workflow step 5 (critique) as the interaction and
     accessibility checklist, skipping hydration, iOS-zoom and CDN items.

   They are kept as plain reference files in [`reference/`](reference/), with their
   licence notices and provenance (added 2026-12-07 on the owner's approval). **Do not install them as skills.** An auto-triggering
   frontend-design skill would keep pushing web-page habits (heroes, distinctive web
   typefaces) that DESIGN.md has decided against.
3. **Do not install Impeccable, Taste or ui-ux-pro-max.** Their hooks, telemetry,
   binaries and network assets conflict with this project's rules. Their useful ideas
   are already in DESIGN.md.

   If a richer critique is wanted later, copy only Impeccable's `critique-rubric.md`
   (commit `c5dd5fc267b4`, blob `525c60a3ba8b`, Apache-2.0) as a reference, with
   attribution.
4. **Screenshots and checks use tools the project already has.**
   - A small `tools/shots.mjs` drives headless Chrome over the DevTools protocol against
     the synthetic preview. It works the same way as the Milestone 1–5 live harness.
   - The built-in browser pane can open the localhost preview.
   - No Playwright or MCP server is needed.

   An offline accessibility engine, axe-core, was added on 2026-12-07 on the owner's
   approval. It is pinned as a dev dependency and used only by test tools; it is never
   loaded by the extension.

**Why this combination.** The extension is a narrow, data-dense Operate surface with a
strict security model. It needs:
- a fixed identity;
- scientific plotting rules;
- honest copy;
- a repeatable look-and-critique loop.

General skills mostly encode the opposite pressures: distinctive web pages, motion and
imagery. The parts of them that transfer are short enough to hold in one project file,
where they cannot drift or conflict.
