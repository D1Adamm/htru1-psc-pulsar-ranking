# Inventory: EXP-012 / EXP-012P, EXP-016, EXP-017, Milestone 5 live test, sync plan

Audit date 2026-12-13. Branch `milestone5-model-selection`, HEAD `9bd641c`, working tree clean at start.
Read-only audit: nothing in the repository was changed; the only files created are in
`research_audit/working_notes/`.

- Recompute code: `research_audit/working_notes/recompute_exp012_016_017.py`
  (run: `.venv/bin/python research_audit/working_notes/recompute_exp012_016_017.py`, about 30 s, CPU).
- Its aggregate output: `research_audit/working_notes/recompute_exp012_016_017_output.json`
  (counts and metrics only; no plot IDs, no per-candidate values, no listing content).

CLAUDE.md is out of date for this scope. It stops at "EXP-012 / EXP-012P ... collection resumed
2026-12-07" and "Milestone 4 ... on hold". It does not mention EXP-016 (model selection), the
Milestone 5 deployment of `hybrid_area_rownorm_v1`, EXP-017, or Milestone 6. Its test count (237)
is superseded: the Milestone 5 commits report 417 Python tests OK and 146/146 extension tests.

---

## 1. EXP-012: independent-data evaluation (full study, protocol v1.0)

### 1.1 Problem and motivation
EXP-009 ended inconclusive. Under its protocol, no further runs on the 2,746 reused AO327+GBNCC rows
count as evidence. EXP-015 then produced several candidate models, all evaluated on the same rows.
EXP-012 was designed to choose among four frozen candidates and confirm the choice on new PSC data
(new pulsar sources, new RFI nights, new noise nights) that no model had seen.

### 1.2 Documents and status
| File | Role | Status |
|---|---|---|
| `experiments/exp012_independent_data_plan.md` | Draft plan, 2026-12-01 | Superseded by v1.0 the same day; kept unchanged |
| `experiments/exp012_protocol.md` | Protocol v1.0 | **Frozen 2026-12-01**, commit `aa3ff1b`; sha256 `11946e3a…78dd` (verified now: `11946e3aa8151ab478444f56b2008c3b9c13135e6f1770d34226e52d472078dd`) |
| `experiments/exp012_frozen_candidates.md` | The four frozen models | Frozen 2026-12-01 (code `e077b23`, record `22c7b0e`) |
| `experiments/exp012_requests.md` | P1–P7 and S1–S5 requests to PSC and the supervisor | Prepared 2026-12-01. **"Nothing has been sent."** No later record says they were sent |
| `outputs/exp012/planning/report.{json,md}` | Plasmode sample-size analysis | sha256 `a032aa47…28c3` (verified) |
| `outputs/exp012/planning/designs.{json,md}` | Design tiers | sha256 `0b3bca75…7bad` (verified), code `4b2ba38` |
| `src/exp012/collection.py`, `scripts/exp012_collection.py` | Full-study collection tooling (no network code) | Built and unit-tested; never run on real data |

The full study is **blocked**. It needs P1 (written PSC permission), P2 (an administrator metadata
export or an approved fetch route), P3 (feasibility counts), P4 (two blind expert graders plus an
adjudicator), and S1 (supervisor sign-off). None of these is recorded as obtained.

### 1.3 Design (v1.0)
- **Three sets.**
  - Selection set A: one third of units, hash-allocated within stratum.
  - Confirmation set B: the remaining two thirds.
  - Natural-stream set N (EXP-012N): descriptive only.
  - Sets are physically sealed and released in order by `SplitGuard`.
- **Units.**
  - Pulsar source: one ATNF identity.
  - RFI night: survey plus integer MJD.
  - Noise night: survey plus integer MJD.
  - Caps: 3 detections per source, 3 RFI rows per night, 5 noise rows per night.
- **Exclusions** (from tracked repository data, 2026-12-01):
  - 3,127 plot IDs;
  - 410 survey-nights (±1 day);
  - 88 ATNF pulsars, including harmonics and alternative matches;
  - 33 unidentified earlier sources (1° radius, DM tolerance);
  - each source assigned to one survey only;
  - exclusion-list sha256 `126d3e7c…88de` (the same hash appears in the pilot `status.json`).
- **Labels.**
  - Known pulsars: pinned psrcat v2.9.0 cross-match, confirmed by expert E1, with a second expert E2 for weak (B2/B3/C1) matches.
  - RFI and noise: two blind experts (G1, G2) plus an adjudicator.
  - Gate G4: Cohen's κ ≥ 0.60 per survey.
  - Crowd grades only define the sampling frame and are never the label.
- **Balancing gates.**
  - G2 shape: at least 80% of sources have a detection whose array shape occurs among RFI rows.
  - G3 artifacts: |SMD| ≤ 0.25 for every descriptor, and an artifact-only forest reaches T ≤ 0.75.
  - If G2 or G3 fails: coarsened exact matching.
  - Within-shape W and cross-shape X AUCs are always reported.
- **Primary metric.** T, the source-level typical-detection AUC for known pulsar vs RFI, per survey. Each source contributes the median score of its detections.
- **Uncertainty.** Paired cluster bootstrap, 10,000 draws.
- **Owner decisions (2026-12-01):**
  - non-inferiority margin and selection tolerance 0.03 in T;
  - usefulness floor T > 0.85;
  - preference order `LR_v2` → `hybrid_E2` → `hybrid_area_rownorm_v1` → `hybrid_robust_pcnn64_v1`;
  - primary evaluation on the shape- and artifact-balanced sample.

### 1.4 Pre-registered claims and decision rules (v1.0)
**Stage A, selection (no inferential claim).**
1. The candidate must pass the EXP-013 gates in every selection survey:
   - A1: S/N₉₀ ≤ 8 at width 0.05 on noise backgrounds;
   - A3: phase roll and frequency reversal each move at most 10% of candidates by more than 10 percentile points.
2. Select the first candidate in the preference order that passes the gate and has T ≥ best − 0.03 in every selection survey.
3. If none qualifies, `hybrid_E2` stays.

**Stage B, confirmation (selected model W only).** Each test is one-sided at α = 0.025, run in a fixed sequence that stops at the first failure. Each must hold in every confirmatory survey (intersection–union).

| Order | Hypothesis | Passes when |
|---|---|---|
| H1 | Non-inferior to `hybrid_E2` | lower 97.5% bound of T_W − T_E2 > −0.03 |
| H2 | Artifact-robust | for each edit, the share moving > 10 points has point estimate ≤ 10% and upper bound ≤ 15% |
| H3 | Useful | lower bound of T_W > 0.85 |
| H4 | Better than duty cycle | lower bound of T_W − T_duty_native > 0 |

- H1 and H2 passing supports a switch. The owner still decides.

**Fallback rules, decided from counts only (G5 minimums per survey):**

| Survey | Sources | RFI nights |
|---|---|---|
| GBNCC | 150 | 150 |
| AO327 | 100 | 150 |

| Rule | Condition | Design |
|---|---|---|
| F1 | Every survey's B meets G5 | Two-stage |
| F2 | Not F1, but every survey's A+B meets G5 | Single stage with Holm |
| F3 | Some surveys meet it | Those surveys confirmatory; the others descriptive |
| F4 | No survey meets it | Nothing is scored |

### 1.5 Sample-size plan (design tiers; `designs.md`, protocol section 8)
| | Minimum | Recommended | Ideal |
|---|---|---|---|
| GBNCC sources (A/B) | 225 (75/150) | 300 (100/200) | 450 (150/300) |
| GBNCC RFI nights (A/B) | 225 (75/150) | 400 (133/267) | 600 (200/400) |
| AO327 sources (A/B) | 150 (50/100) | 200 (67/133) | 250 (83/167) |
| AO327 RFI nights (A/B) | 225 (75/150) | 300 (100/200) | 450 (150/300) |
| Noise nights per survey | 20 | 40 | 80 |
| Natural-sample rows per survey | 0 | 400 | 800 |
| H1 power, both surveys (GBNCC-like / harder) | 0.56 / 0.35 | 0.76 / 0.53 | 0.89 / 0.71 |
| Labelled rows | 2,861 | 5,112 | 8,155 |
| Expert-hours | 43 | 76 | 119 |
| Plots fetched (maximum) | 3,655 | 6,360 | 10,070 |

- **Target:** the recommended tier.
- **Availability ceiling** (psrcat, not-yet-used pulsars with flux ≥ 1 mJy): 580 GBNCC-sky and 209 AO327-sky.
- **Plasmode inputs** (`planning/report.md`, label-uncertain excluded): AO327 39 sources × 86 RFI nights; GBNCC 56 × 69.
- In the plasmode, the stage-A rule picks `LR_v2` or `hybrid_area_rownorm_v1` about equally often (e.g. 0.54 / 0.46 at 100 × 200). It picks `hybrid_E2` with probability 0.00 because `hybrid_E2` fails the A3 gate.

### 1.6 Collected data: none
No metadata export, no expert labels, no fetch and no score exist for the full study.
`outputs/exp012/` contains only `frozen/` and `planning/`. There is no `data_freeze/` and no sealed set.

---

## 2. The four frozen candidates (EXP-012)

Defined in `src/exp012/frozen.py` (`CANDIDATES`, `FrozenCandidate`). Record:
`experiments/exp012_frozen_candidates.md`.
- **Manifest:** `outputs/exp012/frozen/manifest.json`, sha256 `506dae572d2e0159faf6102fccce1ec2cefb453265f9fd8dfcf7b80a462519f4` (verified).
- **Freeze code:** `scripts/freeze_exp012_candidates.py`, commit `e077b23`.
- **Parameters:** `outputs/exp012/frozen/artifacts/` (git-ignored, local only).
- **Instances:** each candidate has 15 instances `a<assignment>_f<test fold>`. The primary instance `a0_f0` is the only one used for decisions.
- **Training of instance `a0_f0`:** the CNN is trained on folds 2–4, with fold 1 used for epoch choice. Fold 0 is untouched.

| Candidate | CNN | CNN input | Stacker inputs | Stacker fit | a0_f0 file sha256 |
|---|---|---|---|---|---|
| `hybrid_E2` (deployed until M5; now rollback) | EXP-009 E2 ThreeClassCNN, 267,603 params; source `outputs/exp009/runs/E2_a0_f0_s42/best.pt`, best epoch 26 | bilinear 32×32, per-channel min-max | CNN pulsar log-odds + v1 features (7) + survey flag | 3-class LR, C = 1, validation fold 1 (528 rows, uncertain excluded, unit-balanced weights) | cnn `2fcacaea…d0d6`, stacker `f229b2d3…7050`, config `ac717d60…1c22` |
| `hybrid_robust_pcnn64_v1` | EXP-015 PhaseCNN, 23,827 params, phase/frequency/mask augmentation; commit `2a1e5ac`, seed 42, epoch 34, val acc 0.943 | area 64×64, robust per-row normalization | same as above | same as above | cnn `3df710ae…0627`, stacker `12bce0c9…97ec`, config `5ebafe29…fec` |
| `hybrid_area_rownorm_v1` (**deployed since M5**) | EXP-015 `area_rownorm`, ThreeClassCNN shape, 267,603 params; commit `2a1e5ac`, seed 42, epoch 35, val acc 0.936 | area 32×32, robust per-row normalization | same as above | same as above | cnn `0cacaf24…b761`, stacker `41b57fa4…c108`, config `d1542736…8dc8` |
| `LR_v2` | none | none | v2 features only (7), no survey flag | 3-class LR on training folds 2–4 (1,688 rows); C tuned by validation log-loss (a0_f0 C = 100; C over the 15 instances ranges 0.01–100) | stacker `31300e08…a07`, config `9c2be873…ef6` |

- **v1 features** (`src/psc_features.py`): duty_native, duty_area32, profile_snr, fvp_coherence, fvp_coverage, tvp_coherence, tvp_persistence.
- **v2 features** (`src/psc_features_v2.py`): duty_interp, onpulse_snr, onpulse_width, band_coverage, band_max_frac, time_persistence, time_max_frac.
- **Score:** log P(pulsar) − log(P(rfi) + P(noise)). It is an uncalibrated priority score.
- **Code hashing:** the sha256 of 13 defining code files is recorded, and the loader refuses to load if any differs.
- **Data hashes in the manifest:** psc_eval_multisurvey.csv `273379bd…3f` (it still matches now), folds `ef4681d2…`, identity `e225cc64…`.

**Verified now:**
- All 165 parameter and config files hash-match the manifest (0 mismatches).
- The deployed extension files match the EXP-017 and model-card hashes: ONNX `397f7b5f…75a4` and stacker `ad1a2a29…1c25`.

**How the candidate set was chosen.** Freezing these four was the owner's decision **after** seeing
the EXP-015 test-fold results. `hybrid_area_rownorm_v1`'s role in the record is literally "best GBNCC
test T among A1+A3 passers". The candidate set was therefore already selected using the test folds
that EXP-016 later uses to compare them.

---

## 3. EXP-012P: the pilot (Amendments 1–3)

### 3.1 Amendment 1: small single-reviewer pilot
- **File:** `experiments/exp012_amendment_01_pilot.md`.
- **Dates:** proposed in commit `82d6fa2`; **adopted 2026-12-01** (`90f1c39`).
- **Access record:** added 2026-12-02 (`7cd19f1`).
- **On hold** 2026-12-02 (`c2edabf`), before any candidate was collected.
- **Resumed** 2026-12-07 under Amendment 2.

**What it changed relative to v1.0:**
- Candidates come from the owner's own copies of PSC psrsearch tabs, not an administrator export.
- About 400 rows (at most 440). Targets per survey: 50 pulsar sources (≤ 2 detections each), 50 RFI nights (≤ 2 rows each), 5 noise nights (≤ 4 rows each).
- Labels:
  - Known/New-tab row with an A/B1 match and a crowd Known/New grade: accepted (`atnf_and_crowd`).
  - B2/B3/C1 matches: the owner confirms.
  - RFI/noise rows with a recorded crowd agreement breakdown: accepted as crowd labels, with a 20% blind owner audit.
  - All other RFI/noise rows: graded blind by the owner. The label stands only if the owner agrees with the crowd.
  - No κ is possible.
- One pilot set P. No selection, no switch decision, no natural sample.

**Confirmatory family (pre-specified).** Only usefulness is tested:
- H: T > 0.85 for pulsar vs RFI, one-sided α = 0.025, required in both surveys (intersection–union).
- Fixed sequence: `hybrid_E2` first, then `LR_v2` → `hybrid_area_rownorm_v1` → `hybrid_robust_pcnn64_v1`, stopping at the first failure.
- A survey with fewer than 30 sources or 30 RFI nights is descriptive only, and the pilot is then "preliminary" by definition.

**Reporting rule.**
- "Useful on independent AO327 and GBNCC data (pilot scale, crowd and single-reviewer labels…)" only if P1 passes in both surveys. Otherwise the result is "preliminary".
- "Validated" and "confirmed" are never used otherwise.

**Pre-specified precision (50 × 50 per survey):**
- T half-width ±0.057–0.063.
- Power of the usefulness test at true T = 0.92: 0.67–0.68 per survey, 0.45–0.47 for both surveys.

**Changes at adoption:**
- Crowd acceptance needs a recorded agreement of at least 2 graders and at least 75% of grades.
- Listing imports wait for an authorization record.

**Evaluation tooling.** Built 2026-12-02 and tested on synthetic data only:
- `scripts/exp012_pilot_evaluate.py`, `src/exp012/pilot_eval.py`;
- primary instance `a0_f0`;
- 10,000 bootstrap draws, seed 12012;
- writes once to `outputs/exp012/pilot_eval/`, which does not exist.

### 3.2 Amendment 2: AI-assisted provisional labels with an owner audit
- **File:** `experiments/exp012_amendment_02_ai_assisted.md`.
- **Adopted 2026-12-07**, commit `dd6754d`, 03:27 local time. The first listing paste is timestamped 03:40, so the order is consistent with the claim "before any candidate was viewed".

**What it changed:**
- Claude, working in the owner's signed-in browser, copies listings and gives provisional grades (label, confidence, flag, reasoning) for rows routed `owner_grades`.
- An AI grade needs owner review if:
  - it is flagged;
  - its confidence is low;
  - its label is uncertain or pulsar_like;
  - it disagrees with the crowd;
  - it is a known-pulsar confirmation.
- **Adoption gate per survey × class cell:**
  - blind owner audit of max(30, 30% of rows) AI-graded rows;
  - the upper 95% Wilson bound of AI–owner disagreement must be ≤ 0.15;
  - only then may unaudited, non-review AI grades become `ai_adopted`.
- **Wording:** "crowd plus AI-assisted, owner-audited labels".

**Recorded limitations:**
- The AI sees the crowd grade (`crowd_visible = yes`), so AI–crowd agreement is inflated.
- There is a single AI grader and a single owner.

**Grading criteria:** `experiments/exp012_grading_criteria.md`, adopted 2026-12-07 (`b9a9e74`) before the demonstration.

**The "10/10 demonstration" (dated change, 2026-12-07):**
- The owner reviewed 10 AI grades of AO327 rows (7 RFI-tab, 3 Noise-tab) **with** the AI labels and reasoning visible, and agreed with all 10.
- Recorded as **non-blind agreement**. It is not an owner grade and not part of the gate.
- The 10 plots are listed in `data/exp012/pilot/ai_unblinded.csv` and excluded from the blind audit.
- Recomputed: `ai_grades_001.csv` has 10 rows; `ai_unblinded.csv` has 10 rows (AO327 rfi 7, noise 3).

### 3.3 Amendment 3 (proposed, **NOT adopted**)
- **File:** `experiments/exp012_amendment_03_proposed.md`, 2026-12-07 (`2be6901`).
- **Proposal:** a second, source-independent population S on nights shared with training data (policy P3: no shared observation, ±1 day within one beam FWHM; no shared pointing on any night).
- **Yield:** AO327 9 sources (6 credible, 2 owner-confirm, 1 doubtful); GBNCC 2 (1 credible, 1 doubtful).
- **Role:** descriptive only, never pooled with P for a claim.
- **Recorded limitation:** night exposure (AO327 1–47 training rows on the same night ±1 day; GBNCC 64 and 563).
- **Prerequisite:** the owner's decision on the access incident (section 3.6). No adoption is recorded as of HEAD.

### 3.4 What was actually collected
Counts recomputed from the local ledger `data/exp012/pilot/rows.csv` and the related files. All agree
with `status.json` (last written 2026-12-07 13:22).

| Item | Count |
|---|---|
| Listing imports (all on 2026-12-07) | 14 files, 674 unique rows: AO327 RFI 275 (4 imports), AO327 Noise 50 (1), AO327 Known Pulsars 78 (1), GBNCC RFI 248 (7), GBNCC Noise 23 (1); no GBNCC Known/New import |
| Ineligible | 312: night already used 232; Known-tab row without an accepted ATNF match 75; plot already used 4; RFI/noise row matching a catalogued pulsar 1 |
| Eligible | 362 (AO327 RFI 125, noise 14, known 3; GBNCC RFI 198, noise 22) |
| Selected rows / units | **135 rows** |
| … AO327 known pulsar | 3 rows / **2 sources** (both class A, `final`, `atnf_and_crowd`) |
| … AO327 RFI | 71 rows / **50 nights** (target 50) |
| … AO327 noise | 11 rows / 5 nights (target 5) |
| … GBNCC known pulsar | **0** (target 50) |
| … GBNCC RFI | 41 rows / **25 nights** (target 50; 25 is every eligible night) |
| … GBNCC noise | 9 rows / 5 nights (target 5) |
| Other statuses | 206 over the unit cap, 21 reserve |
| Final labels | **3 rows** (the known-pulsar detections). All 132 RFI/noise rows are still `pending` |
| AI grades | 132 (one per pending row), all `kind = pool`, `crowd_visible = yes`, grader "claude (AI)", dated 2026-12-07 |
| … labels | AO327 rfi 63, noise 17, uncertain 2; GBNCC rfi 38, noise 11, uncertain 1 |
| … confidence | high 75, medium 47, low 10 |
| … flagged / needing owner review | 22 flagged; 22 need review; all 15 tab disagreements are among the flagged rows |
| … AI label vs PSC tab | agrees on 117/132 (88.6%). Disagrees on 15: AO327 RFI→noise 6, RFI→uncertain 2; GBNCC RFI→noise 4, RFI→uncertain 1, noise→rfi 2 |
| Owner grades | **0**. No grading-sheet row has an owner label; `audit` graded 0 in every cell |
| AI gate | **No cell passes.** Audited 0 of a quota of 30 in every cell. Non-review AI rows: AO327 RFI 61, AO327 noise 8, GBNCC RFI 35, GBNCC noise 6 |
| Plots fetched | **0** (no `raw/` or `sealed/` under `data/exp012/`) |
| Pilot freeze summary | **does not exist** (`outputs/exp012/pilot_freeze/` absent) |
| Pilot evaluation | **not run** (`outputs/exp012/pilot_eval/` absent) |
| Model scores on pilot rows | none (none may exist before the freeze) |

**Structural consequence of the AI gate.**
- The AO327 and GBNCC noise cells have only 8 and 6 AI rows eligible for the audit. They can never reach 30 audited rows, so AI grades can never be adopted there. The owner must grade every noise row.
- GBNCC RFI needs 30 of its 35 rows audited, so AI grading saves at most 5 rows there.

### 3.5 Feasibility findings (why the pilot stalls)
**GBNCC availability** (`exp012_gbncc_availability.md`):

| Tab | PSC rows | Nights not excluded |
|---|---|---|
| Known Pulsars | 335 | 0 |
| New Pulsars | 117 | 0 |
| RFI | 33,451 | 25 |
| Noise | 105,625 | ≥ 7 |

- The repository's cache already holds 300 of the 335 GBNCC Known rows.

**AO327 known pulsars** (same document):
- Known Pulsars: 1,690 rows, 78 on unused nights, 3 with an accepted match, giving 2 sources.
- New Pulsars: 1,329 rows, 246 on unused nights, 0 matches.

**Known-pulsar feasibility audit** (`exp012_known_pulsar_feasibility.md`; local `data/exp012/feasibility/audit.json` recomputed, at 1× FWHM):

| Policy | AO327 sources | GBNCC sources |
|---|---|---|
| P1 strict | 3 (8 detections) | 0 |
| P2 observation | 11 (22 detections) | 2 |
| P3 observation + pointing | 11 | 2 |
| P0 source only (ceiling) | 14 | 3 |

- Excluding the pilot's 2 sources: P1 adds 1 AO327 source (the "missed" source), and P2/P3 add 9 AO327 and 2 GBNCC.
- **The binding constraint is source independence.** About 84 of roughly 101 catalogued pulsars in PSC's Known/New tabs were already used by EXP-005–009.
- **The missed strict source.** One AO327 source eligible under Amendment 1 was dropped by the AI's own pre-filtering of listing pages. It is recorded, not imported.

### 3.6 Authorization status (DATA_USE.md)
- **Research use: verbal permission only.**
  - Given by "the person who runs PSC" to the owner; the date of the conversation is "not stated".
  - Recorded 2026-12-02 from the owner's statement.
  - `authorization.json`: `kind: verbal`, `listing_imports: true`, `plot_fetch: true`.
  - DATA_USE.md: "There is no written permission. Do not describe this as written permission."
- **How it is read:**
  - Covered: listing copies, fetching about 400 plot JSON files one at a time, local storage only, aggregate results only.
  - Not covered: redistribution of PSC data (including plot IDs and per-candidate scores), bulk download, crawling or automated paging, and grade submission.
- **AI-assisted browser review:** the owner's confirmation, 2026-12-07. Its basis is the verbal permission. **PSC was not told about AI processing** ("not stated"; no claim that PSC was asked).
- **Redistribution:** no permission, written or verbal, is documented.
- **Access incident (2026-12-07), recorded in DATA_USE.md and the feasibility audit:**
  - In-page scripts paged through PSC listings: 98 pages about 0.4 s apart for the feasibility audit, and earlier loops 3.5–9 s apart during pilot collection. This contradicts the "no scripted paging" rule.
  - The owner's decisions on whether to keep the listings and whether to inform PSC are **not recorded**.
- **P1 written permission was never requested:** `exp012_requests.md` says "Nothing has been sent".
- **Internal inconsistency.** DATA_USE.md still says "Use so far: none. EXP-012P collection was put on hold on 2026-12-02, before any candidate was collected". That is stale: 674 listing rows were imported and 132 AI-graded on 2026-12-07. The 2026-12-07 sections of the same file implicitly supersede it.

### 3.7 What remains to collect (pilot), against Amendment 1 targets
- **AO327 known pulsars:** 48 sources short of 50 (28 short of the confirmatory minimum of 30). Only 1 more is available under the adopted rules. Amendment 3, if adopted, would add up to 9 on shared nights, still descriptive only.
- **GBNCC known pulsars:** 50 short, with **0 available**. There is no GBNCC positive class from PSC.
- **GBNCC RFI:** 25 of 50 nights, which is every available night.
- **All 132 negatives** still need owner grading or a passing AI gate. Owner audit and grading time: 132 pending rows at about 30 s each, about 66 minutes (`pending_minutes` 66.0).
- **Then:** fetch (about 135 plots), freeze, and a single scoring run.
- **Realistic pilot outcome:**
  - AO327: about 2–3 sources against 50 RFI nights. The usefulness test cannot be confirmatory (minimum 30). The Hanley–McNeil half-width with 3 sources is about ±0.24–0.31.
  - GBNCC: an RFI/noise false-positive description only. A protocol amendment is needed for that.
  - The pilot result is "preliminary" by definition.

---

## 4. EXP-016: model selection from existing evidence (exploratory)

### 4.1 Status and motivation
- **File:** `experiments/exp016_model_selection.md`, 2026-12-07.
- **Runner:** `scripts/run_exp016_model_selection.py`, commit `7254fb9` (14:48), run from a clean tree.
- **Outputs:** `outputs/exp016/selection/report.{json,md}`; report.json sha256 `0e0510b7…2870`.
- **Decision commit:** `d32af8f` (15:12).
- **Motivation:** EXP-012 cannot run as designed (feasibility audit, 13:24 the same day), so the owner asked for a decision from existing evidence.
- **Labelling:** "Exploratory. Not independently validated." Every number reuses rows used by EXP-009 to EXP-015.

### 4.2 Data and metrics
**Data.**
- The 2,746-row AO327+GBNCC multisurvey manifest.
- Test folds of 3 EXP-009 assignments × 5 source-independent folds. Each row is scored once per assignment by the instance for which it was the test fold.
- Primary populations (from `evaluate_exp009.populations`):
  - **AO327 RFI:** 42 sources (500 pulsar rows) vs 86 RFI nights (548 rows).
  - **GBNCC RFI:** 62 sources (300 rows) vs 69 RFI nights (398 rows).
  - Label-uncertain pulsar rows are **included** (3 AO327, 6 GBNCC). The planning plasmode's 39/56 sources excluded them, which explains the different counts.
  - Shape-matched units for W: AO327 57, **GBNCC 6**.

**Metrics.**
- T, W (within-shape), X (cross-shape), each with a 95% paired cluster bootstrap (2,000 draws, seed 15015), widened between assignments.
- FPR at 90% source recall; one-detection AUC (random / strongest); source PR-AUC; row-level pulsar-vs-rest ROC-AUC.
- EXP-013 benchmark: development uses fold 1, final uses fold 0. Gates A1 and A3; A2 burst preference.
- Training dependence: Spearman correlation of `a0_f0` with the 14 sibling instances.
- Cost.

### 4.3 Exact numbers: documented vs recomputed
Recomputed independently of the runner. Test-fold scores were rebuilt from the frozen stackers plus
stored CNN test logits (`scores.csv`) plus cached features, then evaluated with the repository's
`evaluate_population` (same seed). T point values were also checked with a separate minimal
Mann–Whitney implementation.
**Every T/W/X value and interval reproduces the documented report.json exactly (max |diff| = 0.0).**
The minimal implementation gives identical T to 4 decimals. Row-level ROC-AUCs are identical to 4 decimals.

| Candidate | AO327 T [95% CI] | AO327 W | GBNCC T [95% CI] | GBNCC W [95% CI] | GBNCC FPR@90 | Row ROC-AUC AO327 / GBNCC |
|---|---|---|---|---|---|---|
| `LR_v2` | 0.983 [0.963, 0.998] | 0.975 | 0.913 [0.866, 0.955] | 0.637 [0.398, 0.848] | 0.183 | 0.978 / 0.899 |
| `hybrid_E2` | 0.994 [0.981, 1.002] | 0.988 | 0.916 [0.871, 0.954] | 0.831 [0.647, 0.965] | 0.164 | 0.992 / 0.944 |
| `hybrid_area_rownorm_v1` | 0.989 [0.968, 1.002] | 0.968 | 0.928 [0.879, 0.965] | 0.831 [0.615, 0.968] | 0.120 | 0.979 / 0.950 |
| `hybrid_robust_pcnn64_v1` | 0.990 [0.966, 1.004] | 0.969 | 0.916 [0.875, 0.950] | 0.792 [0.573, 0.950] | 0.209 | 0.981 / 0.946 |

(The upper bounds above 1.0 come from the between-assignment interval widening.)

**Paired contrasts with `hybrid_E2`** (recomputed and identical to the record):

| Contrast | AO327 T | GBNCC T | GBNCC W |
|---|---|---|---|
| `area_rownorm` − E2 | −0.005 [−0.016, +0.001] | +0.012 [−0.020, +0.047] | +0.001 [−0.073, +0.072] |
| `pcnn64` − E2 | −0.004 [−0.018, +0.004] | +0.000 [−0.020, +0.021] | −0.038 [−0.157, +0.046] |
| `LR_v2` − E2 | −0.011 [−0.029, +0.003] | −0.003 [−0.041, +0.036] | **−0.193 [−0.359, −0.040]** |

- The only W contrasts whose intervals exclude 0 are LR_v2's GBNCC W losses:
  - −0.193 vs E2;
  - −0.194 [−0.360, −0.046] vs `area_rownorm`;
  - −0.155 [−0.329, −0.010] vs `pcnn64`.
- In AO327, the X contrasts of LR_v2 also exclude 0, by a small margin:
  - −0.012 [−0.025, −0.000] vs E2;
  - −0.010 vs `area_rownorm`;
  - −0.012 vs `pcnn64`.

  The record's statement "Only one contrast is significant" glosses over these AO327 X contrasts. They are small, but their intervals exclude 0.
- **H1-like lower bounds** (recomputed, identical):

| Candidate | AO327 | GBNCC | Result |
|---|---|---|---|
| `area_rownorm` | −0.016 | −0.020 | pass |
| `pcnn64` | −0.018 | −0.020 | pass |
| `LR_v2` | −0.029 | −0.041 | fail |

**Baselines on the same populations** (T recomputed from `outputs/exp011/main/rows/features_and_scores.csv`; matches the record's table):

| Baseline | AO327 T | GBNCC T |
|---|---|---|
| duty native | 0.967 | 0.858 |
| duty on CNN input (bilinear 32) | 0.969 | 0.791 |
| duty area32 | 0.978 | 0.884 |
| C1 row-shuffled control | 0.978 | 0.918 |
| period_dm forest | 0.991 | 0.994 |
| all_metadata forest | 0.990 | 0.989 |

- **C1 (0.918) is at or above three of the four candidates on GBNCC T** and within 0.010 of the selected one.
- **Metadata alone, 0.99,** beats every candidate on GBNCC (confounding).

**EXP-013 edits on the final (fold-0) benchmark** (share of ranks moving > 10 percentile points; from report.json):

| Edit / survey | `hybrid_E2` | `area_rownorm` | `pcnn64` | `LR_v2` |
|---|---|---|---|---|
| Phase roll / AO327 | 11.45% (fail) | 5.05% | 2.02% | 0% |
| Phase roll / GBNCC | 8.48% | 9.82% | 5.80% | 0% |
| Frequency reversal / AO327 | 5.05% | 1.01% | 1.01% | 0% |
| Frequency reversal / GBNCC | 44.64% (fail) | 0.89% | 0.45% | 0% |

- **A1 S/N₉₀** (final benchmark, AO327 / GBNCC):

| Candidate | AO327 | GBNCC |
|---|---|---|
| `LR_v2` | 5.76 | 4.57 |
| `hybrid_E2` | 6.49 | 6.55 |
| `area_rownorm` | 6.12 | 6.18 |
| `pcnn64` | 6.03 | 6.06 |

  All pass. Development values are higher, 6.95–7.41 for the hybrids.
- **A2 (physics ordering) fails for all four** on both benchmarks.
- **Training dependence** (GBNCC Spearman median (min) of `a0_f0` vs its 14 siblings):

| Candidate | Median (min) |
|---|---|
| `LR_v2` | 0.976 (0.926) |
| `hybrid_E2` | 0.871 (0.744) |
| `area_rownorm` | 0.881 (0.711) |
| `pcnn64` | 0.898 (0.746) |

### 4.4 Selection rule and outcome
- **The pre-specified EXP-012 stage-A rule, applied as a surrogate,** picks **`LR_v2`** on both the development and the test-fold evidence. `hybrid_E2` fails the A3 gate both times.
- **A post-hoc "replacement screen" was written after a first run showed the paired contrasts** (disclosed in §5.1 and §6.6 of the record). A candidate must:
  1. pass the stage-A gate (A1 and A3) on both the development and final benchmarks;
  2. pass the H1-like check in both surveys;
  3. show no significant within-shape (W) loss against `hybrid_E2` in either survey.

  `LR_v2` fails criteria 2 and 3. `area_rownorm` and `pcnn64` pass. The preference order then gives **`hybrid_area_rownorm_v1`**.
- **Why it was selected:**
  - it is equal to `hybrid_E2` on every ranking metric (no interval excludes 0);
  - it removes `hybrid_E2`'s documented artifact reliance (GBNCC frequency reversal 45% → 1%, AO327 blank rows 32% → 0%);
  - it has the same architecture, stacker form and runtime;
  - rollback is one line.

  The record frames this as "an exploratory, reversible improvement in reliability at equal measured accuracy", not as better accuracy.
- **Why `hybrid_E2` was kept as rollback:**
  - it was the incumbent (Milestones 2–4) and is byte-identical and tested on every run;
  - it is non-significantly higher on AO327 (T +0.005, row level +0.013);
  - signs of AO327 degradation would favour rolling back;
  - `hybrid_robust_pcnn64_v1` is named the first fallback if the GBNCC phase-roll margin proves a problem.

### 4.5 Selection bias (data used for both selection and reported performance)
**Yes, substantially.**
1. **The same rows choose and report.** The test-fold numbers used to choose (and to pass H1-like and the screen) are the same numbers reported as the model's performance. No held-out confirmation set exists. Choosing among four inflates the winner's estimate (winner's curse). The record acknowledges this in §6.1.
2. **Double selection.** At the freeze, `hybrid_area_rownorm_v1` was already chosen for being "best GBNCC test T among A1+A3 passers" on these same test folds. Its GBNCC T of 0.928 is the maximum of a set selected on that very statistic.
3. **Post-hoc criteria.** The screen's criteria were written after the contrasts were seen, and they overrode the owner's pre-registered rule (which picks `LR_v2`).
4. **Wider reuse.** These rows also trained the CNNs of other instances, informed EXP-013–015 design choices, and fitted the stackers (validation folds). The test folds are out-of-fold per instance, but the modelling decisions were made with knowledge of all rows.
5. **Marginal gates.** The A3 gate that separates `hybrid_E2` (fail) from `area_rownorm` (pass) rests on one injection realization on fold 0. The phase-roll margins are 11.45% vs 10% (E2, AO327) and 9.82% vs 10% (`area_rownorm`, GBNCC). E2's GBNCC frequency-reversal failure (44.6%) is not marginal.
6. **Unequal confirmation burden.** The protocol required H1 and H2 on independent data before any switch (protocol §13, §15; `exp012_requests.md` "No change to the deployed extension" without answers). EXP-016 switched the deployed model without them. It is a recorded, owner-requested departure, labelled exploratory.

---

## 5. EXP-017: interpretation audit (exploratory)

### 5.1 What was audited
- **Protocol:** `experiments/exp017_interpretation_audit_protocol.md`, written 2026-12-07 before the run.
- **Results:** `experiments/exp017_results.md`.
- **Script:** `scripts/run_exp017_interpretation_audit.py`.
- **Output:** `outputs/exp017/audit/report.json`, sha256 `dce22271…76d4`. All committed in `9bd641c` (2026-12-08).
- **Question:** what the extension side panel may honestly say about the deployed `hybrid_area_rownorm_v1` (three-class stacker).
- **Data:** the pair's untouched fold (assignment 0, fold 0), label-uncertain rows excluded: 521 rows (AO327 297, GBNCC 224).

| Survey | Sources | RFI nights | Noise observations |
|---|---|---|---|
| AO327 | 7 | 23 | 1 |
| GBNCC | 12 | 12 | 3 |

  Noise comes from one night per survey.

**Analyses:**
- A1: arg-max three-class confusion, rows and units.
- A2: RFI vs noise, AUC of logit_rfi − logit_noise.
- A3: whether each of 4 indicators' nearest training-median class matches the label.
- A4: exact logistic decomposition of logit_pulsar − strongest rival.
- A5: unit score ranges and overlap.

### 5.2 Findings: documented vs recomputed
The recompute is independent of the deployed ONNX path: frozen `a0_f0` stacker plus stored fold-0 CNN logits.
**A1, A2, A4 and A5 reproduce the documented report exactly** (A3 was not recomputed).

| Item | Documented | Recomputed |
|---|---|---|
| A1 AO327 rows: confusion matrix (true → predicted) | pulsar 87/3/1; rfi 0/87/22; noise 0/6/91 | identical |
| A1 GBNCC rows | pulsar 46/12/2; rfi 12/60/7; noise 3/2/80 | identical |
| A1 row recall, pulsar/RFI/noise: AO327 | 0.96 / 0.80 / 0.94 | 0.956 / 0.798 / 0.938 |
| A1 row recall: GBNCC | 0.77 / 0.76 / 0.94 | 0.767 / 0.760 / 0.941 |
| A1 unit recall, both surveys (18/35/4 units) | 1.00 / 0.94 / 1.00 | identical (one GBNCC RFI unit → pulsar; one AO327 RFI unit → noise) |
| A2 RFI-vs-noise row AUC: AO327 / GBNCC / both | 0.88 / 0.97 / 0.93 | 0.8805 / 0.9735 / 0.9264 |
| A4 share, both surveys | duty_native 0.24, CNN 0.17, tvp_coherence 0.14, fvp_coverage 0.11, duty_area32 0.10, fvp_coherence 0.10, profile_snr 0.06, persistence 0.04, survey 0.03 | identical (0.244, 0.166, 0.144, 0.111, 0.104, 0.096, 0.060, 0.041, 0.034) |
| A4 largest term (rows, both surveys) | duty_native 49%, CNN 23%, tvp_coherence 18% | not recomputed (report: 0.489 / 0.228 / 0.184) |
| A5 unit score ranges, AO327 | pulsar 3.67…6.20; RFI −11.93…−4.36; noise −7.32 | identical |
| A5 unit score ranges, GBNCC | pulsar 0.50…7.27; RFI −6.56…2.89; noise −7.61…−6.67 | identical |
| A5 GBNCC | 10/12 pulsar units above every RFI unit; 1 RFI unit above the lowest pulsar unit | identical |
| A3 nearest-median match rate (4 indicators) | AO327 0.53–0.67; GBNCC 0.47–0.68; majority matches 60% / 59%, points elsewhere 24% / 21% | not recomputed (taken from report.json) |
| Single-fold unit T (pulsar vs RFI), derived here | — | AO327 1.000 (7 × 23); GBNCC 0.986 (12 × 12) |

**Decisions the audit produced for the panel:**
- The model's arg-max class may be shown as "most similar to", never as a verdict.
- RFI vs noise may be named, with the one-night caveat.
- Indicators are shown as descriptions relative to training medians, not as class evidence.
- The "why" names the top two terms of the exact decomposition.
- Three review-priority bands (Higher / Lower / Unclear) are defined by the fold-0 held-out reference.

**Post-result amendment (2026-12-07, dated in results).**
- "Class and band disagree" was added as an inconclusive trigger, and a computed out-of-coverage score is treated as inconclusive.
- Recorded as exploratory.

### 5.3 Validity notes
- **Fold 0 of assignment 0 is not independent of the selection.**
  - It is one of the test folds EXP-016 used to choose `hybrid_area_rownorm_v1`.
  - The panel's score reference and bands are built from it.
  - The audit's pass criterion ("as good as the score reference implies") compares the model against itself on the same rows.
- **Small numbers.** There are 4 noise units from 2 nights in total; the "1.00" unit recalls rest on 7–18 units.
- **The score reference doubles as calibration and as the evaluation.** The bands carry no out-of-sample guarantee.

---

## 6. Milestone 5 live PSC test (commit `271b137`; `extension/LIVE_TESTING.md`, `extension/perf/m5_live.json`)

- **Setup.**
  - Chrome 158, throwaway profile, unpacked extension, owner signed in, 2026-12-07.
  - 19 candidate-page loads plus 3 list pages; 21 plot-JSON GETs.
  - No grade, form or keystroke went to PSC.
- **Sample: 12 earlier-used candidates.**
  - 2 known pulsars, 2 RFI and 2 noise per survey, from `data/psc/psc_eval_multisurvey.csv`, seed 20261207.
  - Kept clear of every EXP-012 pilot, paste and feasibility row, and of the unused Amendment-3 sources.
  - **All 12 were in the frozen models' training and selection data.**
- **Outcomes:**
  - automatic scoring 12/12;
  - live Python ↔ browser score parity max |diff| 5.36e-7, 0 rank displacement;
  - rollback to `hybrid_E2` matched Python on 4 candidates to 5.96e-7; restore OK;
  - GBT 820 MHz score withheld (coverage);
  - image-only plot, HTTP 404, missing model file, tampered stacker (hash refusal) and rapid switching handled;
  - one cosmetic fix ("..").
  - Timing medians: PSC fetch 535 ms, analysis after the fetch about 5 ms, total 544 ms. Model load 176 ms (91 ms after a reload).
- **Offline parity at d32af8f** (`extension/MILESTONE5.md`):
  - JS full path vs Python on all 2,746 local payloads: score max |diff| 2.4e-6, 0 rank changes.
  - P2 ONNX vs PyTorch: 1.5e-5 relative.
  - P3 exported path vs `FrozenCandidate.score`: 1.0e-5.
- **Interpretation:** an implementation and integration check only. **No performance or usefulness evidence on new PSC data**, as LIVE_TESTING.md and EXP-016 §7 both state.

---

## 7. docs/repository_sync_plan.md (2026-12-07, updated 2026-12-08)

- **Status:** a proposal only. Nothing was pushed, deleted or rewritten.
- **Remote:** private since 2026-12-07 (owner's decision). Public `main` `54fb3d3` (last push 2026-11-10) already contained PSC-derived material:
  - `data/psc/*.csv` candidate lists with plot IDs;
  - per-candidate scores in `outputs/predictions/` and `outputs/exp009/`;
  - native-resolution plot figures in `poster_assets/`;
  - checkpoints.

  No redistribution permission is documented.
- **Unpushed:** one linear chain of 47 commits, plus 2 and then 1 later commits (EXP-010 through EXP-017, Milestones 1–6, DATA_USE.md). Fast-forward of `main` is possible.
- **Content scan of what would be pushed:**
  - no raw PSC JSON;
  - no new plot IDs;
  - no pilot identities;
  - no per-candidate values;
  - no secrets.

  However, `extension/models/hybrid_e2/{cnn_e2.onnx, stacker.json}` (fitted on PSC labels) are in the unpushed commits. The deployed `hybrid_area_rownorm_v1` files are git-ignored.
- **Owner decisions pending:** whether to publish the hybrid_E2 weights, the governance text, and whether aggregate reports belong in the repository.
- **Push blocked:** the SSH key is passphrase-locked, and the agent holds no identity.
- **Relevance to a paper:** the governance text (verbal authorization, access incident) would become visible if pushed. Data-sharing statements in a paper must match DATA_USE.md: aggregates only, no plot IDs or per-candidate scores.

---

## 8. Validity summary

**Presented as independent validation but actually reused data?**
- **EXP-016:** no. It is explicitly labelled exploratory everywhere and never claims independent validation. Its numbers, however, are selection-contaminated (section 4.5). Quote them as development-sample estimates with optimism, never as held-out performance.
- **EXP-017:** its fold is "untouched" only relative to the deployed instance's own training. It is not independent of the EXP-016 selection.
- **Milestone 5 live test:** 12 training rows; an implementation check only. Correctly described as such.
- **EXP-015 test T in the frozen-candidates record:** carries "for reference only, not independent evidence". Correct.
- **Terminology hazard.** EXP-012 v1.0 and Amendment 1 call `hybrid_E2` "the deployed model" (the H1 reference; first in the pilot's test sequence). Since Milestone 5 the deployed model is `hybrid_area_rownorm_v1`. Any future EXP-012/012P report must name models explicitly. Note also that the pilot's fixed test sequence starts with `hybrid_E2`, which is now the rollback.

**Is the pilot (Amendment 2) independent evidence?**
- **Today it is no evidence at all.**
  - 0 owner grades;
  - 0 blind audits, so no AI gate passes;
  - 0 plots fetched;
  - no freeze;
  - no scores;
  - only 3 final labels (2 AO327 pulsar sources).
- **If completed, its units would be data-independent of training:**
  - new plot IDs;
  - nights ±1 day not used by EXP-001–009, enforced by the tracker;
  - new ATNF sources.
- **The labels would be weakly independent at best:**
  1. The AI grader sees the crowd grade (crowd_visible = yes on all 132), and a label stands only if it agrees with the crowd. The final label is effectively the crowd label, filtered by AI or owner agreement. Training labels were also crowd/consensus-derived, so shared crowd biases (for example, low-DM RFI selection) carry over.
  2. There is a single AI grader (the same assistant that built the models, though blind to scores) and a single owner. No κ; the owner set the criteria the audit checks.
  3. The 10/10 demonstration was non-blind and is excluded from the gate. It is not evidence of label quality.
  4. Selection was not random. The AI chose sort orders and pages (DM-sorted pages; pages pre-filtered by night, which dropped one eligible pulsar source), and the scripted-paging incident breached the access rule.
  5. HTRU1 pretraining overlap cannot be traced.
- **Statistical power is too low for confirmation.**
  - AO327 has 2 (possibly 3) positive sources against a pre-registered minimum of 30.
  - GBNCC has no positives.
  - Under the adopted reporting rule, any result is "preliminary" by definition.
  - An AO327 RFI-only or noise-only false-positive description (50 nights) is the most the pilot could support. Even that needs the owner audit.

---

## 9. Per-candidate score files usable for new analyses

All are local. Most are git-ignored and PSC-derived (DATA_USE.md: keep local, publish aggregates only).
"Test" means out-of-fold for that instance.

| Path | Tracked? | Rows / shape | Columns or keys | Notes |
|---|---|---|---|---|
| `outputs/exp015/runs/{area_rownorm,robust_pcnn64,res64}_a{0..2}_f{0..4}/scores.csv` (15 each), and 5-run configs (`area`, `rownorm`, `pcnn`, `robust`, `robust_pcnn`, `robust_pcnn_mask`, `maskch`, `aug_*`) | ignored | val + test rows of each run (about 1,079) | `plot_id, split, logit_known_pulsar, logit_rfi, logit_noise` | CNN-only logits. Combined with the frozen stackers and `features.npz`, they rebuild the frozen hybrid scores (done in the recompute script) |
| `outputs/exp009/runs/{E1,E2,E3,C1}_a{a}_f{k}_s{seed}/scores.csv` | **tracked** | val + test rows | `plot_id, split, logit_known_pulsar, logit_rfi, logit_noise, p_pulsar` | E2 is the `hybrid_E2` CNN; C1 is the row-shuffled control |
| `outputs/exp011/main/rows/features_and_scores.csv` | ignored | 2,746 | `plot_id`, v1 features, `log_bestdm, dmc_peak_fraction, dmc_low_contrast`, and per-assignment out-of-fold scores `{C1,E1,E2,E3,LR_img,LR_img_dm,RF_img,RF_img_dm,all_metadata,duty_area32,duty_bilinear32,duty_native,features_val,geometry_acquisition,hybrid_E1,hybrid_E2,period_dm}_a{0,1,2}` | Best single source for baselines, controls and metadata forests (reproduces EXP-016's baseline table) |
| `outputs/exp015/cache/features.npz` | ignored | 2,746 | `v1` (2746 × 7), `v2` (2746 × 7), `plot_ids` | Identical to the frozen feature code (0.0 difference) |
| `outputs/exp015/cache/trackB_predictions.npz` | ignored | (3, 2746) each | `LR_v1/LR_v2/LR_v1v2/twin_v1/twin_v2/twin_v1v2` × `_dev`/`_test` | `LR_v2_test` gives LR_v2's test scores per assignment |
| `outputs/exp016/parity/expected_rows.json` | ignored | 2,746 | `rows[]: {plot_id, cnn_logits[3], score}` for deployed `hybrid_area_rownorm_v1` `a0_f0` | **In-sample for rows outside a0 fold 0** (training and stacker rows). Use only fold-0 rows for evaluation |
| `outputs/exp009/baselines/scores.csv` | **tracked** | long format | `plot_id, model, assignment, evaluation, p_pulsar, p_rfi, p_noise`. Models: all_metadata, duty_dmc, duty_forest, geometry_acquisition, period_dm, sigma_chi2. Evaluation: `within`, `ao327->gbncc`, `gbncc->ao327` | Metadata and confound forests |
| `outputs/exp013/main/rows/part_{one,two}.csv`, `outputs/exp014/main/rows/fold0_scores.csv` | ignored | — | (not inspected; outside this scope) | Injection benchmark and features-vs-CNN rows |
| `outputs/predictions/psc_*.csv`, `gbncc_rfi_binary.csv` | tracked | — | (EXP-002/008-era) | Outside this scope |
| `data/exp012/pilot/rows.csv`, `ai_grades/*.csv` | ignored (restricted) | 674 / 132 | ledger: `plot_id, survey, tab, import_index, night, period_ms, dm, psc_count, match_class, jname, eligible, reason, selected, route, status`; AI: `plot_id, survey, kind, label, confidence, flag, reasoning, grader, graded_on, crowd_visible` | **No model scores exist, and none may be computed before the pilot freeze.** Counts only |

**Join key:** `plot_id` with `data/psc/psc_eval_multisurvey.csv`. Folds come from `data/psc/folds/folds_v1.json` and identities from `data/psc/identity/source_identity_v1.csv`.
The recompute script's `test_scores()` returns a (3 assignments × 2,746) matrix of out-of-fold scores for all four frozen candidates.

---

## 10. Discrepancies and inconsistencies found

1. **Stale line in DATA_USE.md.** "Use so far: none … before any candidate was collected" contradicts the 2026-12-07 collection (674 imported rows, 132 AI grades) recorded elsewhere in the same file and in the amendments.
2. **CLAUDE.md is out of date:**
   - no EXP-016, EXP-017, Milestone 5 or Milestone 6;
   - "237 passing" tests, against 417 reported in later commits;
   - "Milestone 4 on hold" is superseded: the extension's deployed model changed in Milestone 5.
3. **"Deployed model" is ambiguous.** EXP-012 v1.0, Amendment 1 and `exp012_requests.md` ("no change to the deployed extension" without P1 answers) all assume `hybrid_E2` is deployed. Milestone 5 changed this without amending EXP-012.
4. **"Only one contrast is significant" (EXP-016 §3.1).** Also excluding 0 are LR_v2's AO327 X contrasts:
   - −0.012 [−0.025, −0.000] vs E2;
   - −0.010 [−0.021, −0.000] vs `area_rownorm`;
   - −0.012 [−0.024, −0.002] vs `pcnn64`.

   These are small and leave the selection unchanged.
5. **"GBNCC W (same shape, 6 sources)".** report.json counts 6 shape-matched *units* in GBNCC. The interval width (±0.2) reflects this. Any W-based argument on GBNCC (including the screen's criterion 3, which excluded `LR_v2`) rests on 6 units.
6. **Different source counts.** The planning plasmode uses 39 AO327 and 56 GBNCC sources (uncertain excluded). EXP-016 uses 42 and 62 (uncertain pulsar rows included in the primary population). Both are internally consistent; the definitions differ.
7. **Protocol erratum, already noted in Amendment 1.** v1.0 says amendments go in "section 19"; the amendment log is section 20.
8. **No numeric discrepancy found** between the documented and recomputed EXP-016 T/W/X, intervals, contrasts, H1-like bounds, row-level AUCs, baselines, or EXP-017 A1/A2/A4/A5. All frozen hashes match.

---

## 11. Limitations and planned-but-incomplete work

- **EXP-012 full study:** not started. It needs written PSC permission, an export or access route, feasibility counts, expert graders and supervisor sign-off; no request has been sent. The section 18 items still need amendments (consensus mapping, survey fields, guidelines, expert-hours and targets). The evaluation script for stages A and B is not built.
- **EXP-012P pilot** (collection last touched 2026-12-07):
  - the blind owner audit and grading (132 rows);
  - a decision on Amendment 3;
  - decisions on the access incident (keep or delete listings; tell PSC);
  - whether to import the missed strict AO327 source;
  - a GBNCC amendment (RFI/noise-only check);
  - fetch, freeze, and the single scoring run.

  No output exists under `outputs/exp012/pilot_freeze/` or `outputs/exp012/pilot_eval/`.
- **The positive class from PSC is exhausted.** Independent known-pulsar validation at any confirmatory size needs data outside PSC's AO327/GBNCC Known/New tabs. Amendment 3 §7.6 and the feasibility audit both say so.
- **EXP-016 / Milestone 5:** the selected model has no independent validation. The GBNCC phase-roll margin (9.8%) comes from one realization. A2 (burst preference) fails for all candidates. Training dependence is about 0.88 Spearman between sibling instances.
- **EXP-017:** noise comes from one night per survey; there are 4 noise units in total. The bands and reference are built on the selection fold.
- **Governance:** verbal-only permission with an unstated date; PSC was not told about AI processing; no redistribution permission; the decisions after the access incident are not recorded.
