# EXP-012 — Amendment 2: AI-assisted provisional labels with an owner audit

> **Correction (research audit, 2026-12-13).** The AI-assisted grades agree with the PSC tab on 117 of 132 rows, but the AI could see the crowd grade, so that agreement is not blind and is not evidence of label quality. No owner grades, blind audits, plot fetches or scores exist yet. The text below is left as originally written. Details: [`research_audit/ERRATA.md`](../research_audit/ERRATA.md) (E-34).

| Field | Value |
|---|---|
| `status` | **Adopted 2026-12-07** by the owner ("Proceed with the proposed Amendment 2"). Written and committed **before any PSC candidate was viewed, collected, graded, fetched or scored**. |
| `amends` | `experiments/exp012_amendment_01_pilot.md` (EXP-012P), section 6 (labels) and section 9 (wording). Everything else in Amendment 1, and protocol v1.0, is unchanged. |
| `models` | The four frozen candidates, unchanged and **not used** for labelling |
| `access` | `DATA_USE.md`, "AI-assisted browser review" (owner's confirmation, 2026-12-07) |
| `tooling` | `src/exp012/pilot.py`, `scripts/exp012_pilot_tracker.py` (`ai-grades`, `sheet --ai-audit`, `ai-report`) |

## 1. Why

Amendment 1 needs the owner to grade, blind, every RFI/noise row whose crowd grade lacks
recorded agreement (about 30 s each). The owner asked for an AI assistant (Claude,
working in the owner's signed-in browser) to do as much of the finding and first-pass
grading as possible, with a human quality-control audit before any AI grade counts.

## 2. Roles

| Who | Does | Never does |
|---|---|---|
| Owner | Signs in to PSC; sets the grading criteria; grades flagged rows and the audit sample, blind; decides ambiguous cases | — |
| Claude (AI grader) | Navigates PSC pages one at a time; copies listings into the tracker; for rows routed `owner_grades`, records a **provisional** grade with confidence and written reasoning; flags anything ambiguous | Enters credentials; submits or enters a grade on PSC; sees or uses any frozen-model score; overrides an owner grade |
| Tracker | Keeps owner grades and AI grades apart; applies the gate in section 4; records the source of every final label | Treats an AI grade as final outside a passing cell |

## 3. What an AI grade is

Stored separately in `data/exp012/pilot/ai_grades/` (git-ignored), one row per plot:
`plot_id, survey, kind, label, confidence (high|medium|low), flag (yes|no), reasoning,
grader, graded_on, crowd_visible (yes|no)`.

- **Labels:** the same sets as owner grades: rfi, noise, pulsar_like, uncertain for
  RFI/noise rows; confirmed, not_pulsar, uncertain for known-pulsar confirmations.
- **Status:** an AI grade is **provisional**. It never replaces an owner grade, and an
  owner grade always takes precedence.
- **Scope:** an AI grade can stand in only for the `owner_grades` route: RFI/noise rows
  without recorded crowd agreement. It never replaces:
  - the 20% owner audit of crowd labels (`crowd_audited`);
  - the escalation rule;
  - the owner's confirmation of weakly matched known pulsars (`owner_confirms`).
  AI grades on those rows are kept as notes only.
- **Needs owner review:** an AI grade goes to the owner, and is never adopted, if any of these holds:
  - it is flagged;
  - its confidence is low;
  - its label is uncertain or pulsar_like;
  - it disagrees with the crowd grade;
  - it is a known-pulsar confirmation.

## 4. Owner audit and the adoption gate (per survey × class)

1. **Audit sample.** Among AI-graded `owner_grades` rows that need no review, rows are
   taken in stable hash order (salt `EXP-012P-ai-audit`). The owner grades them blind,
   with the AI label, reasoning, tab, crowd grade and every score hidden, until the cell
   has at least **max(30, 30% of those rows)** owner-graded rows.
2. **Gate statistic.** AI–owner disagreement on those audited rows. "Uncertain" from
   the owner counts as a disagreement.
3. **Adoption.** A cell passes if it has at least 30 audited rows and the upper 95%
   Wilson bound of disagreement is **at most 0.15**. This is stricter than Amendment 1's
   0.20 bound for crowd labels. For example, 0 of 30 passes (0.114), 1 of 30 fails (0.167)
   and 1 of 40 passes (0.129).
4. **In a passing cell,** an unaudited AI grade that needs no review becomes the row's
   grade, with source `ai_adopted`. Amendment 1's rule still applies: the label stands
   only if it agrees with the crowd, and otherwise the row is `uncertain`.
5. **In a cell that has not passed,** AI grades are not adopted. Those rows stay pending
   until the owner grades them, through the same sheets.
6. **Owner grades of flagged rows** decide those rows under Amendment 1. They are not
   part of the gate statistic, because flagged rows were chosen for difficulty.

## 5. Blinding and known limitations (recorded, not solved)

- **The AI grader is not blind to the crowd grade.** PSC's RFI and Noise tabs show it,
  so AI grades record `crowd_visible = yes`. Because a label also needs crowd agreement,
  AI–crowd agreement is inflated. The blind owner audit measures AI–owner agreement
  instead, and that is the gate.
- **The AI grader judges the same plots the models see.** So do crowd and owner graders.
  No frozen-model score is computed before the freeze, and the extension is not used.
- **A single AI grader and a single owner.** No κ is possible. The report gives the
  audit disagreement and the counts of each label source.
- **The owner's audit grades may be influenced by having set the criteria.** That is
  intended: the gate tests whether the AI follows the owner's criteria.

## 6. Reporting

- **Freeze summary:** label-source counts (`atnf_and_crowd`, `crowd`, `owner`,
  `ai_adopted`) and the AI gate per cell.
- **Wording (Amendment 1, section 9):** if any final label is `ai_adopted`, the
  qualifier "crowd plus single-reviewer labels" becomes **"crowd plus AI-assisted,
  owner-audited labels"**.
- **Sensitivity analysis:** rows whose label came from `ai_adopted` are identifiable in the
  sealed manifest (`label_source`), so a sensitivity analysis excluding them can be run.
  It is descriptive only.

## 7. Demonstration before scale

The first session is a **demonstration of about 10 eligible candidates**, run with the
owner, to check that Claude follows the owner's navigation and grading criteria.
- Demonstration grades are recorded as ordinary AI grades and audited like any others.
- The criteria the owner gives are written into `experiments/exp012_grading_criteria.md`
  before grading starts.
- Changes to the criteria after the demonstration are dated in that file. AI grades
  made under earlier criteria are re-graded or sent for owner review.

### Dated change, 2026-12-07 (after the demonstration, before any blind audit)

- **Demonstration result.** The owner reviewed the 10 demonstration AI grades (7 RFI, 3
  noise, all AO327) together with the AI labels and reasoning, and agreed with all 10.
  This is **10/10 non-blind agreement**. It is **not** part of the formal blind audit and
  is not entered as owner grades.
- **Change to section 7.** The demonstration plots cannot be audited blind, because the owner
  has seen their AI labels. They are recorded with `ai-unblinded` (git-ignored
  `ai_unblinded.csv`). They are never drawn into the blind audit sample, and an owner grade
  of one never counts toward the gate. Their AI grades stay provisional, like any unaudited
  AI grade, and can be adopted only if their cell passes the gate.
- **Why this is not a weakening.** The gate still needs 30 blind audited rows per cell.
  The only change is that rows the owner has already seen are kept out of the audit.

