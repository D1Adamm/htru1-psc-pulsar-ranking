# Data use and redistribution

**Status, 2026-12-28:**
- **Research use of PSC data: verbal permission** from the person who runs PSC (see
  "Verbal authorization" below).
- **AI-assisted browser review:** the owner's confirmation, recorded 2026-12-07 (below).
- **Sharing PSC-derived data:** the project owner, Adam, confirmed having full
  permission on 2026-12-28 (see "Owner's confirmation of full permission" below).

Having access to a dataset does not mean having permission to publish it.

## Code

No license has been chosen yet. Until one is added, the default copyright rules
apply, and others may not reuse the code.

## HTRU1

HTRU1 is a public dataset.

- Source: the [project page](https://as595.github.io/HTRU1/) and
  [Zenodo, DOI 10.5281/zenodo.3205409](https://doi.org/10.5281/zenodo.3205409).
- Cite [Morello et al. 2014](https://arxiv.org/abs/1406.3627) and
  [Keith et al. 2010](https://arxiv.org/abs/1006.5744).
- The raw batches are not in the repository (`data/raw/` is ignored). Download them
  from Zenodo. `experiments/exp009_protected_hashes.sha256` records a digest for
  checking a fresh download.

## ATNF Pulsar Catalogue

EXP-009 matched candidates against psrcat v2.9.0, whose `psrcat.db` has sha256
`bac32471fef3e60cfd734f1db85503a9bd0a565018cb98edff54475f87eb642f`.

- The catalogue file is not in the repository.
- `data/psc/identity/source_identity_v1.csv` contains only derived match results:
  matched pulsar names, sky separations, DM differences and harmonic ratios.
- Cite Manchester, R. N., Hobbs, G. B., Teoh, A. & Hobbs, M. 2005, AJ, 129, 1993,
  and the [catalogue website](https://www.atnf.csiro.au/research/pulsar/psrcat/).

## Pulsar Search Collaboratory (PSC)

Candidate data at [pulsars.nanograv.org](https://pulsars.nanograv.org/) is restricted
to authorized participants.

### In the repository (shared under the permission the owner confirmed on 2026-12-28)

| Material | Where |
|---|---|
| Candidate lists: plot ID, consensus label, number of grades, RA/Dec, MJD, period, DM, χ² (3,127 plot IDs) | `data/psc/*.csv`, `data/psc/source/` |
| Model scores keyed by plot ID | `outputs/predictions/psc_*.csv`, `outputs/predictions/gbncc_rfi_binary.csv`, `outputs/exp009/runs/*/scores.csv`, `outputs/exp009/baselines/scores.csv` |
| Figures made from PSC plot arrays, including three candidates at native resolution | `poster_assets/*.png`, `outputs/figures/exp003_category_comparison.png` |
| Screenshots of the extension on real PSC plots, with their plot IDs | `docs/images/` |
| ATNF matches, identity decisions with notes on plot content, fold assignments | `data/psc/identity/`, `data/psc/folds/` |
| Individual plot IDs and pulsar names in experiment records | `experiments/` |

### Not in the repository

- **Raw candidate JSON and plot arrays.** These are cached locally in `data/psc/raw/`,
  which git ignores.
- **Local backup.** It also holds the raw cache, so it must not be uploaded or shared.

### Owner's confirmation of full permission (recorded 2026-12-28)

| | |
|---|---|
| What the owner confirmed | Full permission to use the PSC data in any way the owner chooses, including the PSC-derived material in this repository |
| Recorded by | The statement of the project owner, Adam, on 2026-12-28 |
| What this record does not include | A document from PSC, or who gave the permission and when. None was given when this was recorded |

This replaces the earlier statement that no permission to redistribute was documented. The
sections below are kept as the record of what was known on their dates.

### Verbal authorization (recorded 2026-12-02)

| | |
|---|---|
| Kind | **Verbal.** There is no written permission. Do not describe this as written permission. |
| Granted by | The person who runs PSC, in a direct conversation with the project owner |
| Date of the conversation | Not stated when recorded; add it here if known |
| What was permitted, as the owner reports it | Use of PSC data for this research |
| Recorded by | The project owner's statement on 2026-12-02. No copy of the words exists beyond that. |

**How the project reads it.** "Use of the data for this research" is taken to cover the
EXP-012P pilot (Amendment 1, section 15):
- copying candidate listings from the psrsearch tabs the owner can see;
- fetching about 400 plot JSON files, one at a time, for the final labelled list;
- keeping them **only on the owner's computer**, in `data/exp012/pilot/`, which git ignores;
- publishing **aggregate** results (counts, AUCs and intervals) in the write-up.

**What it was not taken to cover on 2026-12-02** (sharing is now covered by the 2026-12-28
confirmation above):
- redistributing PSC data, including raw JSON, plot arrays, listings, plot IDs, or
  per-candidate scores, in this repository or anywhere else;
- bulk downloading, crawling, or automated paging of PSC;
- submitting grades to PSC.

**Limits of a verbal record.**
- Nobody outside the conversation can check it.
- Its scope rests on the owner's account.

A short follow-up email confirming the scope ("use for this research; plots kept locally;
only aggregate results published") would make it checkable. That email is recommended,
but it is not required before collection.

**Use so far (updated 2026-12-15):** EXP-012P collection was put on hold on 2026-12-02
and resumed on 2026-12-07 under Amendment 2. Since then 674 listing rows were imported,
132 were AI-graded and 135 were selected. No plots have been fetched, no candidate has been
scored, and everything stays local in the git-ignored `data/exp012/`.

### AI-assisted browser review (owner's confirmation, recorded 2026-12-07)

| | |
|---|---|
| What the owner confirmed | The owner is comfortable proceeding with AI-assisted browser review of PSC candidates, and understands that Claude's browser tool processes page content (screenshots, page text, listings) through Anthropic's services |
| Basis | The verbal permission above ("use of PSC data for this research"). No additional permission from PSC was described |
| What PSC was told about this use | Not stated. This record does not claim PSC was asked specifically about AI processing or agent-driven navigation |
| Recorded by | The owner's statement on 2026-12-07 |

**How it is applied (EXP-012 Amendment 2):**
- the owner signs in to PSC in the browser; Claude never enters credentials;
- Claude navigates PSC's own pages one at a time at reading pace: no bulk download,
  crawling or scripted paging of the API;
- nothing is submitted to PSC, and no grade is entered on PSC;
- what is stored stays local in `data/exp012/pilot/` (git-ignored), as before;
- the extension and the four frozen models are not used during review;
- published results stay aggregate, as above.

The earlier line "not taken to cover ... automated paging" still describes scripted
paging; agent-driven browsing at reading pace is the owner's decision recorded here.

**Access incident (recorded 2026-12-07).** Contrary to the rule above, Claude read complete PSC
listings with in-page scripts that paged automatically. This covers:
- the EXP-012 known-pulsar feasibility audit: six tabs, 98 pages, about 0.4 s apart;
- the earlier full enumerations of the AO327 Known/New tabs during EXP-012P collection, with
  pages 3.5–9 s apart in some loops.

The content was listings from tabs the owner can see. Nothing was submitted to PSC, and nothing
was stored outside the git-ignored `data/exp012/`. Scripted access stopped when the problem was
noticed. Whether to keep the 2026-12-07 listings, and whether to tell PSC, are the owner's
decisions; none has been recorded yet. Details: `experiments/exp012_known_pulsar_feasibility.md`.

The collection tracker records this as `kind: verbal` in
`data/exp012/pilot/authorization.json`. The pilot freeze summary records the kind and
the dates.

### Rules

These are the project's own working rules. The owner can change them.

- Never commit raw PSC JSON or plot arrays, or images that reproduce them, except the
  screenshots in `docs/images/`, which the owner asked for on 2026-12-29.
- Add no other PSC-derived files to the repository. The exceptions are the EXP-012P
  freeze summary and evaluation report. These hold counts and aggregate metrics only:
  no plot IDs, candidate rows, arrays or per-candidate scores.
- Do not bulk-download PSC data. The pilot fetch is limited to the final list, one plot
  at a time, rate-limited.
- If PSC withdraws or narrows the permission, stop collection and record the change here.
- If PSC asks for removal, act at once. Removing files from the current branch is not
  enough: purging the history, including pull-request references, needs GitHub
  Support.

## Contact

Questions or removal requests: [maintainer name and contact].
