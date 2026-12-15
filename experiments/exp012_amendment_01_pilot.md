# EXP-012 — Amendment 1 (proposed): a small single-reviewer pilot, EXP-012P

| Field | Value |
|---|---|
| `status` | **Adopted 2026-12-01** by the owner, with the changes recorded in section 14. Proposed and adopted before any new candidate was collected, graded, fetched or scored. **Access record added 2026-12-02** (section 15): verbal authorization replaces the written-answer requirement in section 4. The access record changes no part of the design or analysis. **Collection on hold since 2026-12-02** at the owner's request, before any candidate was collected, graded, fetched or scored. The design, analysis, frozen models and tooling are kept as they are, so collection can resume without changes. **Resumed 2026-12-07** under Amendment 2 (AI-assisted provisional labels with an owner audit; `exp012_amendment_02_ai_assisted.md`). **Wording note 2026-12-15:** "the deployed model" in v1.0 and here refers to `hybrid_E2`, as frozen. The extension has used `hybrid_area_rownorm_v1` since Milestone 5 (EXP-016); the rules are unchanged (ERRATA E-32). |
| `amends` | `experiments/exp012_protocol.md` v1.0 (sha256 `11946e3a…78dd`, commit `aa3ff1b`). v1.0 stays unchanged as the historical record and remains the full study design. |
| `models` | The four frozen candidates, unchanged (`outputs/exp012/frozen/manifest.json`, sha256 `506dae57…19f4`) |
| `tooling` | `src/exp012/pilot.py`, `scripts/exp012_pilot_tracker.py` (tests: `tests/test_exp012_pilot.py`) |
| `extension` | Unchanged at adoption, when Milestone 4 was on hold. Milestone 4 resumed on 2026-12-02 while collection is on hold. The pilot scores the frozen Python candidates, not the extension, so extension changes do not affect it. |

## 1. Why

**Resources.** v1.0 needs things the owner cannot arrange at present:
- a PSC administrator metadata export;
- two blind expert graders plus an adjudicator.

The owner can do something smaller. They can copy rows from PSC psrsearch tabs through
their own account, as `data/psc/source/` was built, and grade candidates themselves.

**What the existing lists offer: nothing.** Checked on 2026-12-01 with
`exp012_pilot_tracker.py` and tracked metadata only:
- **2,746 scored.** All 3,127 plot IDs in the repository's tab exports are already
  excluded, and 2,746 of them were scored by earlier experiments.
- **The other 381** are all GBNCC RFI-tab rows. EXP-006 dropped them as likely
  mislabelled (DM ≥ 1). They come from only 2 nights, both already used, so they
  would fail the night rule even if the plot-ID rule were relaxed.

So any independent data must come from **new pastes** of PSC tabs.

**The owner's instruction on standards**, in their words: *"Keep the both-surveys rule as
our intended scientific standard. … If we cannot establish statistical significance in
both surveys, report the results as preliminary rather than claiming successful
cross-survey validation."*

## 2. What does not change

- **Models:** the four frozen candidates and their hashes.
- **Overlap rules:** the v1.0 exclusion rules (section 4 of v1.0): plot ID; ATNF source,
  with harmonics and alternative matches; survey-night with the adjacent UTC days; and
  unidentified existing sources. A night is coarser than an observation, so the night
  rule also covers same-observation overlap. Tab listings carry no observation field.
- **Cross-match:** the pinned psrcat v2.9.0 and EXP-009 tolerances.
- **Metrics:** the source-level typical-detection AUC T, the paired cluster bootstrap,
  W/X, and the binary-collapsed pulsar-vs-rest ROC-AUC.
- **Reported alongside every model:** duty cycle (native and on the CNN input), the
  C1 row-shuffled control, and the metadata and artifact forests.
- **Score language:** scores are never called probabilities.
- **Order of steps:** nothing is scored before the data are frozen.
- **The intended standard:** a claim of cross-survey validation needs significance in
  **both** AO327 and GBNCC.

## 3. What changes

| | v1.0 (full study) | Amendment 1 (pilot) |
|---|---|---|
| Candidate source | Administrator metadata export | Rows the owner copies from PSC psrsearch tabs (Known Pulsars, New Pulsars, RFI, Noise), per survey |
| Size | 2,861–8,155 labelled rows | **about 400** (at most 440) |
| Labels | Two blind experts plus an adjudicator; κ ≥ 0.6 | **Crowd consensus and one reviewer, the owner**; no κ possible (section 6) |
| Sets | Selection A, confirmation B, natural N | **One pilot set P**; no selection, no confirmation set, no natural sample |
| Model decision | Select a winner, confirm it, possibly switch | **No selection and no switch decision** |
| Confirmatory tests | H1–H4 in sequence for the winner | **One family: usefulness (T > 0.85)** for each model in a fixed sequence (section 8) |
| Shape balancing | Quotas from array descriptors before labelling | Period bands monitored during collection; G2/G3 after fetching as diagnostics, with the matched subsample as primary if they fail |
| Noise | ≥ 20 nights per survey | 5 nights per survey ("limited", v1.0 section 9.3) |
| Reporting | Confirmed or not | **"Validated (pilot)" only with significance in both surveys; otherwise "preliminary"** (section 9) |

## 4. Access and permission

*Superseded in part on 2026-12-02 by section 15. Where this section asks for a written answer, a recorded authorization of stated kind is now enough. The owner's verbal authorization is recorded. The text below is kept as adopted.*

**The smaller permission ask.** No administrator export is needed. One written answer
from PSC is still needed before any plot is stored. `DATA_USE.md` records permission as
pending, and the project rule is never to collect without it. The short question
(draft in section 13) asks:
- whether a participant may copy tab listings;
- whether they may store about 400 plot JSON files locally;
- whether aggregate results may be published.

**Plot arrays:**
- fetched one at a time through the endpoint PSC's own Plot notebook uses;
- only for the final, labelled pilot list;
- only after `data/exp012/pilot/authorization.json` records PSC's written answer
  granting fetching, and `DATA_USE.md` is updated. The tracker refuses `fetch-list`,
  `fetch` and `freeze` otherwise.
- The fetch helper waits at least 1 second between requests (default 3), takes at most
  50 plots per run by default, and stops at the first error.

**Listing imports (changed at adoption, section 14).** Copying tab listings into the
tracker also needs a recorded written answer, because PSC's public terms do not
clearly permit it. The tracker refuses `check`, `import` and `agreement` until
`authorization.json` grants listing imports.

**Never:** no crawling, no automated paging of PSC, and no grades submitted to PSC.
Grades are recorded only in the local tracker.

**Paste timing (decided at adoption).** Metadata-only imports may begin while plot
permission is pending, but only if the existing PSC terms permit them. Section 14
records that the public terms do not establish this, so imports wait for PSC's answer.

## 5. Units, caps and targets

Per survey:

| Unit | Target | Cap | Max rows |
|---|---|---|---|
| Pulsar sources | 50 | ≤ 2 detections each | 100 |
| RFI nights | 50 | ≤ 2 rows each | 100 |
| Noise nights | 5 | ≤ 4 rows each | 20 |

- **Size:** at most 440 rows, and about 400 expected, since many sources will have one
  detection.
- **Per-survey minimum for confirmatory pilot tests:** 30 sources and 30 RFI nights.
  A survey below that is descriptive only, and the pilot result is then preliminary
  by definition.

**Eligibility before any grading.** Every pasted row is screened at once by `status`,
for:
- exclusions;
- the ATNF match;
- known-pulsar-tab rows without an accepted match;
- RFI/noise rows matching a catalogued pulsar;
- the grade not matching its tab;
- plots listed under two tabs or surveys;
- the cross-survey rule.

Grading sheets contain only selected, eligible rows.

**Selection.**
- **Import order:** pastes are stored unchanged and replayed in import order. Within
  each paste, eligible units are taken in `sha256("EXP-012P|" + unit)` order until the
  target is met.
- **Stability:** later pastes only fill remaining slots and never displace a unit
  chosen earlier.
- **Refills:** a unit whose rows all end uncertain or excluded frees its slot for the
  next eligible unit.
- **Independence from scores:** none of this depends on model scores, and none exist
  yet.

**Expected difficulty.** Known-pulsar tabs are dominated by repeat detections of bright
pulsars, many of them among the 88 already used. Reaching 50 new sources, especially
for AO327 (about 209 bright unused pulsars in its sky), needs pastes from many pages or
sort orders. The tracker's eligible-unit counts show the yield after each paste.

## 6. Labels: fewest manual grades, single reviewer

| Row | Route | Manual work |
|---|---|---|
| Known/New-tab row, crowd grade Known/New, ATNF match class A or B1 | **ATNF + crowd**: accepted | none |
| Known/New-tab row, match class B2, B3 or C1 | **Owner confirms** the ATNF identity (confirmed / harmonic / sidelobe / wrong DM / not the source / uncertain) | about 15 s |
| RFI/Noise-tab row with a **recorded grade breakdown showing agreement**: at least 2 graders gave the consensus grade, and they make up at least 75% of all its grades | **Crowd**: accepted; a hash-chosen **20% audit** is graded blind by the owner | audit only |
| Any other RFI/Noise-tab row, including any row known only by the tab's "Count" | **Owner grades** blind (rfi / noise / pulsar-like / uncertain); the label stands only if the owner **agrees with the crowd** grade | about 30 s |

*Changed at adoption (section 14):* the proposed "two or more recorded grades" rule
became the agreement rule above. PSC does not document whether "Count" counts graders
or agreeing graders, so Count is kept as a covariate only. Breakdowns are recorded with
`agreement` (plot_id, agreeing, total), only where PSC actually shows them.

**Rules applied to all routes:**
- **Audit escalation.** If, in a survey × class, at least 10 audited rows show
  disagreement whose upper 95% Wilson bound exceeds 20%, every crowd-accepted row in
  that cell is graded by the owner, with the same agreement rule.
- **Disagreement or uncertain:** the row becomes `uncertain`. It is excluded from the
  primary analysis, used in a sensitivity analysis, and its slot is refilled.
- **Pulsar-like on an RFI/noise row:** a possible discovery. It is excluded and goes
  to PSC's procedure.
- **Seen before.** The sheet asks whether the owner previously graded the plot in PSC
  (their grade would be part of the crowd label) or saw it with the extension (scores
  seen). Either one excludes the row.

**Single-reviewer acknowledgement.** Every pilot label rests on the crowd plus at most
one named reviewer. No inter-rater κ can be computed. The owner–crowd agreement rate
and the audit disagreement are reported in its place. Label noise lowers measured AUCs,
so pilot estimates are probably conservative, but the size of the effect is unknown.
RFI vs noise is the least reliable boundary.

**Blinding:**
- No model score exists before the freeze.
- Sheets hide the tab, crowd grade and grade count, and mix classes in hash order.
- The owner grades with the extension disabled, or in a browser profile without it.
  The extension shows scores on PSC pages.
- The owner is not blind to the crowd grade if the PSC plot page displays it, and they
  pasted the rows themselves. This is a recorded limitation.

**Expected manual time.** About 2–2.5 hours of grading in total, split over sessions:
- about 35 pulsar confirmations, at about 15 s each;
- all RFI and noise rows (about 240), at about 30 s each, unless PSC shows grade
  breakdowns, in which case agreeing rows need only the 20% audit;
- no time on already-used candidates: they are rejected when the listing is checked,
  before any sheet is written.

Copying tab rows comes on top.

## 7. Balancing

**During collection.** Tab rows have no array shape, so shape quotas are impossible
before fetching. Phase-bin count follows period, so `status` reports period bands
(< 10 ms, 10–100 ms, 0.1–1 s, > 1 s) per class. The owner can steer pastes toward
matching bands. This uses metadata only and never scores.

**After fetching, before scoring.** G2 (shape) and G3 (artifact SMD and the artifact-only
forest) are computed as in v1.0. If either fails in a survey, the primary analysis
uses the v1.0 coarsened-exact matched subsample, and the full set is reported as
secondary. No extra collection is required, though it is allowed before the freeze.

## 8. Analysis plan (pre-specified)

**Confirmatory family:** usefulness only.
- **Hypothesis:** T > 0.85 for pulsar vs RFI, one-sided at α = 0.025.
- **Both surveys:** the hypothesis must hold in both surveys (intersection–union, no
  adjustment).
- **Fixed sequence**, stopping at the first model that fails:
  1. `hybrid_E2`, the deployed model at the time (Milestone 5 replaced it with
     `hybrid_area_rownorm_v1` on 2026-12-07; this rule still means `hybrid_E2`), because the pilot's main question is whether the
     extension's model holds up on unseen data;
  2. then the owner-approved preference order: `LR_v2` → `hybrid_area_rownorm_v1` →
     `hybrid_robust_pcnn64_v1`.

  The family-wise error stays at 0.025.

**Descriptive only, always labelled preliminary** (95% paired percentile intervals,
10,000-draw cluster bootstrap):
- T, W and X per model and survey;
- differences from `hybrid_E2`, shown against the −0.03 margin, with no
  non-inferiority claim;
- differences from duty native;
- the A3 invariance shares;
- three-class metrics and the binary-collapsed ROC-AUC;
- the baselines;
- noise results;
- the sensitivity analysis including `uncertain` rows at their crowd label.

No model is selected and no switch is recommended.

## 9. Reporting rule

| Result for a model | Wording required |
|---|---|
| P1 passes in **both** surveys | "Useful on independent AO327 and GBNCC data (pilot scale, crowd and single-reviewer labels; T > 0.85 in both surveys)." Not "validated" without those qualifiers. |
| P1 passes in **one** survey | "Significant in [survey] only; across surveys the result is **preliminary**." |
| P1 fails or is untested in both | "**Preliminary**: T = x [95% interval] in AO327 and y [interval] in GBNCC; cross-survey usefulness was not established." |
| Every descriptive result | "Preliminary." |

**Required in every pilot summary:**
- the number of candidates and units per survey;
- "crowd plus single-reviewer labels";
- "not the full EXP-012 protocol";
- the label-agreement figures.

**Never** "cross-survey validation" or "confirmed" unless significance holds in both
surveys, and never for anything other than the usefulness test.

## 10. What about 400 candidates can support

The table uses the v1.0 precision model at 50 sources × 50 RFI nights per survey, with
two difficulty scenarios: precision like the current GBNCC sample, and a harder
analytic one at T = 0.90.

| Quantity | Per survey | Both surveys |
|---|---|---|
| 95% interval half-width for a model's T | ± 0.057 – 0.063 | — |
| 95% half-width for a paired difference between two models | ± 0.036 – 0.042 | — |
| Power, usefulness (T > 0.85), true T = 0.95 | 0.93 – 0.99 | about 0.87 – 0.98 |
| … true T = 0.92 | 0.67 – 0.68 | about 0.45 – 0.47 |
| … true T = 0.90 | 0.34 – 0.40 | about 0.12 – 0.16 |
| Non-inferiority within 0.03 (descriptive only here), if truly equal | 0.28 – 0.37 | 0.08 – 0.14 |
| Beating duty cycle by a true 0.05 | 0.35 – 0.40 | about 0.13 |
| Artifact robustness (A3), true shift rate 5% / 8% | 0.92 / 0.53 | — |

At the 30-source, 30-night minimum, the T half-width is ±0.074–0.082, and usefulness
at a true T of 0.92 has power of about 0.46 per survey and 0.21–0.22 for both.

**What the pilot can support:**
- Estimates of each frozen model's typical-detection AUC on unseen AO327 and GBNCC
  candidates, to about ±0.06.
- A **gross-failure check.** If a model's interval lies wholly below 0.85 in a survey,
  that is evidence it is not useful there.
- A **usefulness claim in both surveys**, only if true performance is high
  (T around 0.95). At T ≈ 0.92 it succeeds about half the time.
- Whether models differ by **more than about 0.04**. Smaller differences are
  unresolved.
- A preliminary check of artifact sensitivity, adequately powered if the true shift
  rate is about 5%.

**What it cannot support:**
- choosing among the four models, or switching the extension;
- non-inferiority or superiority claims;
- noise conclusions beyond "limited";
- claims about reviewer-queue conditions (no natural sample);
- any calibrated probability.

**Most likely outcome:** point estimates with ±0.06 intervals, labelled preliminary.
That is consistent with the owner's reporting rule.

## 11. How the pilot relates to the full study

- **Once scored, pilot units are never evidence for v1.0 confirmation (set B).** A
  later full EXP-012 adds every pilot plot, source and night to its exclusions.
- **Possible reuse:** by a further amendment, pilot units could serve as stage-A
  selection data for the full study, if their labels are judged good enough. They can
  never serve as confirmation data.

## 12. Owner decisions (as proposed; outcomes in section 14)

1. **Adopt** this amendment, keeping v1.0 as the full design. *Adopted.*
2. **Test order:** `hybrid_E2` first, then the preference order (section 8). *Adopted.*
3. **Label thresholds:** crowd labels accepted at ≥ 2 grades; audit share 20%;
   escalation above a 20% upper bound. *Changed: crowd acceptance needs recorded
   agreement (section 6). Audit and escalation unchanged.*
4. **Targets and caps:** 50 sources, 50 RFI nights and 5 noise nights per survey;
   caps 2 / 2 / 4. *Adopted.*
5. **Paste timing:** whether metadata-only tab pastes may begin while PSC's written
   answer is pending, or only after it (section 4). *Only if the existing terms permit
   it; they do not establish it (section 14).*

**Erratum noted in v1.0, not edited there.** Section 0 of v1.0 says amendments go in
"section 19". The amendment log is section 20.

## 13. Order of operations after adoption

Step-by-step instructions are in `experiments/exp012_pilot_instructions.md`.

1. Commit the adopted amendment, recording the owner's approval and date. *Done
   2026-12-01.*
2. Send PSC the short permission question (draft below). It also asks what "Count"
   means and whether grade breakdowns are visible.
3. **Record PSC's answer** with `authorize`, and update `DATA_USE.md`.
4. **Measure yield.** Paste tab rows (`check`, then `import`, then `status`) and
   watch eligible units, duplicates and period bands. Use `guide` to skip pages of
   already-used nights and pulsars. Stop pasting when targets are met.
5. **Grade.** `sheet` writes the blind sheet; the owner grades with the extension off;
   `grades` stores the result. Repeat until `status` shows the targets met and no
   grades pending.
6. **List and fetch** (needs fetch permission): `fetch-list`, then `fetch` until done.
7. **Freeze:** `freeze`, then commit `outputs/exp012/pilot_freeze/summary.json`.
8. **Evaluation script.** The pilot evaluation script (P1 fixed sequence, descriptive
   metrics, baselines) is built and committed **before** the frozen set is scored.
   *Built 2026-12-02 (section 15).* Then score once and report under section 9.

**Draft note to PSC (not sent):**

> Subject: Permission question: using about 400 PSC candidates in a small research evaluation
>
> Dear [PSC contact],
>
> I am a PSC participant working on a reviewer decision-support project with [supervisor].
> I would like to evaluate four frozen ranking models on about 400 AO327 and GBNCC
> candidates. I would choose the candidates from the psrsearch tabs I can see in my
> account, and fetch each plot's JSON once, one at a time, the way the PSC Plot notebook
> does. The plots would be stored only on my computer and never shared. Grades would not
> be submitted. Only aggregate results (AUCs and counts) would be written up.
>
> Is this permitted, including copying the tab listings (plot ID, position, MJD, period,
> DM, grade, count) into a local spreadsheet for selection? Are there terms, such as
> acknowledgement wording, retention, or whether plot IDs may appear in a write-up, that
> I should follow?
>
> Two small questions about the tables: does the "Count" column give the number of
> graders, or the number who gave the consensus grade? And is the breakdown of individual
> grades visible anywhere?
>
> Thank you,
> [name]

## 14. Adoption record (2026-12-01)

**The owner's words:** *"Adopt Amendment 1 as proposed, including testing hybrid_E2
first, the collection targets and the both-surveys standard. Ensure that accepting crowd
labels requires agreement between graders, not simply two recorded grades. … Allow
metadata-only listing imports while permission is pending only if permitted under the
existing PSC terms. Do not fetch or store additional plot arrays until the required
authorization is established."*

**Adopted as proposed:**
- the pilot design;
- the targets and caps;
- the fixed test sequence with `hybrid_E2` first;
- the both-surveys standard and the reporting rule (section 9);
- the audit share and escalation rule.

**Changes made at adoption, before any data:**

1. **Crowd agreement.** A crowd RFI/noise label is accepted only with a recorded
   grade breakdown showing that at least 2 graders gave the consensus grade, and that
   they make up at least 75% of its grades. A grade count alone never qualifies.
   Without a breakdown, the owner grades the row, and it stands only if the owner and
   the crowd grade agree.
2. **Listing imports wait for written permission.** PSC's public pages were read on
   2026-12-01 (home, PSRsearch, Terms of Use, policies, getting started). They contain
   no data-use terms for candidate listings:
   - the PSRsearch page says the data is "reserved for PSC students";
   - the Terms of Use page is an unedited template limiting the site to
     "non-commercial educational and research activities".

   The existing terms therefore do not establish that copying listings is permitted.
   The tracker refuses `check`, `import` and `agreement` until `authorization.json`
   records a written answer granting listing imports. Fetching needs a separate grant.
   The meaning of the tab "Count" column is not documented publicly either.
3. **Tooling built at adoption** (`scripts/exp012_pilot_tracker.py`):
   - `guide`, listing used nights and pulsars so those listing pages are skipped;
   - `authorize`;
   - `check` (preview a listing without storing it);
   - `agreement`;
   - `config` (clickable links on grading sheets);
   - `sheet --limit` with partial sheets, so grading can be split into sessions;
   - the rate-limited `fetch` and the pilot `freeze` (sealed set P, G2/G3, the
     matched subsample if needed, per-survey confirmatory or descriptive role, and a
     summary with no plot IDs);
   - `SplitGuard` stage P, which releases the set only after the freeze summary is
     committed.

   The pilot evaluation script remains to be built before scoring.

**Unchanged:**
- protocol v1.0 (sha256 `11946e3a…78dd`);
- the four frozen models;
- the deployed extension;
- Milestone 4, on hold.

## 15. Access record and evaluation tooling (2026-12-02)

Recorded before any candidate was collected, graded, fetched or scored.

**Authorization.**
- **The owner's words:** *"I have already spoken directly with the person who runs PSC,
  and she gave me verbal permission to use the data for this research. Record this
  accurately as verbal authorization … Do not fabricate written permission."*
- **Kind:** verbal. The date of the conversation was not stated.
- **Scope, as recorded in `DATA_USE.md`:**
  - listing imports and the one-at-a-time plot fetch for the final pilot list;
  - local storage only;
  - aggregate results only in the write-up;
  - no redistribution of PSC data.
- **Tracker:** `authorize --kind verbal` records it (`kind`, `granted_by`, `evidence`,
  `date`, `recorded_on`). The freeze summary carries the kind and the dates. Section 4's
  rule that "a written answer" is needed now reads "a recorded authorization of stated
  kind".
- **What did not change:** every other access rule in section 4. That covers the rate
  limit, the final-list-only fetch, no crawling, and no grades submitted to PSC.

**Uncertain rows for the sensitivity analysis.** Section 6 pre-specifies a sensitivity
analysis that includes `uncertain` rows at their crowd label. The fetch list therefore
also includes selected rows whose status is `uncertain`. The freeze seals them with
`label_uncertain: true`. They are never part of the primary population, the gates, the
unit counts or the confirmatory/descriptive role decision. Rows excluded for other
reasons (seen before, possible discovery, wrong identity) are still not fetched.

**Evaluation script** (`scripts/exp012_pilot_evaluate.py`, `src/exp012/pilot_eval.py`).
It implements sections 8 and 9 as written, with these fixed choices:
- primary instance `a0_f0` (v1.0, section 2);
- 10,000 paired cluster-bootstrap draws, seed 12012;
- P1's lower bound is the 2.5th percentile of the T draws.

It opens the sealed set only through `SplitGuard` stage P, refuses uncommitted code, and
writes once to `outputs/exp012/pilot_eval/`. The report contains aggregate numbers only.
It was tested on synthetic fixtures only. No PSC candidate has been scored.

