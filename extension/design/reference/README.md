# Pinned design references

Plain reference files, **not installed skills**. Nothing here is loaded automatically.
They are read at specific steps of the workflow in [`../../DESIGN.md`](../../DESIGN.md)
§11, and DESIGN.md wins wherever they disagree. Why these two and not others:
[`../SKILL_REVIEW.md`](../SKILL_REVIEW.md).

| File | Source | Commit | Git blob | Licence | Read at |
|---|---|---|---|---|---|
| `frontend-design.SKILL.md` | [anthropics/skills](https://github.com/anthropics/skills/tree/41bbe19d1a1a7eaab5e7bb9050a417e5c6cffc8f/skills/frontend-design) `skills/frontend-design/SKILL.md` | `41bbe19d1a1a7eaab5e7bb9050a417e5c6cffc8f` | `a5333457c414` | Apache-2.0 (`frontend-design.LICENSE.txt`) | Step 2, plan: the calibration list of generated-design defaults, and the self-critique habit. Its website advice (heroes, distinctive web typefaces) does not apply here (DESIGN.md §3). |
| `web-interface-guidelines.AGENTS.md` | [vercel-labs/web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines/blob/4ecfb9fb8d1d3b7009674869b3aaee2f904042e1/AGENTS.md) `AGENTS.md` | `4ecfb9fb8d1d3b7009674869b3aaee2f904042e1` | `2785de041ab8` | MIT (`web-interface-guidelines.LICENSE`) | Step 5, critique: interaction and accessibility checklist. Skip hydration, iOS input zoom, CDN preconnect and URL-state items. |

The files are byte-identical to the upstream blobs. Check with `git hash-object <file>`,
which must print the blob hash above.

To update a reference:
1. fetch the new version at a named commit;
2. record the commit and blob here;
3. note what changed in DESIGN.md §13.

Never point to `main`.
