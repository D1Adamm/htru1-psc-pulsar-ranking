# EXP-012 — Independent-data evaluation protocol (v1.0)

| Field | Value |
|---|---|
| `status` | **Frozen, v1.0.** No EXP-012 data has been requested, collected, labelled or scored. |
| `frozen on` | 2026-12-01, on the owner's approval (below) |
| `supersedes` | `experiments/exp012_independent_data_plan.md` (draft for review, kept unchanged as the record of what was reviewed) |
| `models` | The four frozen candidates in `experiments/exp012_frozen_candidates.md`; manifest `outputs/exp012/frozen/manifest.json`, sha256 `506dae57…19f4`; primary instance `a0_f0` |
| `planning numbers` | `outputs/exp012/planning/report.json` (sha256 `a032aa47…28c3`), `outputs/exp012/planning/designs.json` (sha256 `0b3bca75…7bad`, code `4b2ba38`) |
| `collection tooling` | `src/exp012/collection.py`, `scripts/exp012_collection.py` (no network code; tests in `tests/test_exp012_collection.py`) |
| `requests` | `experiments/exp012_requests.md`: what to ask PSC administrators and the research supervisor |
| `blocked on` | Written PSC permission (P1), the access route (P2), the feasibility counts (P3), and expert labellers (P4) |

## 0. Owner decisions and amendment rule

The owner approved the following on 2026-12-01, in their words: *"I accept the 0.03
non-inferiority margin, the 0.85 usefulness floor, the model preference order and the
shape-and-artifact-balanced primary evaluation."*

| Decision | Value |
|---|---|
| Non-inferiority margin (H1) and selection tolerance | **0.03** in typical-detection AUC T |
| Usefulness floor (H3) | **T > 0.85** |
| Preference (simplicity) order | `LR_v2` → `hybrid_E2` → `hybrid_area_rownorm_v1` → `hybrid_robust_pcnn64_v1` |
| Primary evaluation | The shape- and artifact-balanced sample. The natural-distribution sample (EXP-012N) is secondary and descriptive. |

**Amendments.**
- A change to this protocol is a dated amendment in section 19, committed before
  the data it affects is collected.
- After the data manifest is frozen (step 7 of section 16), changes can only be
  labelled exploratory.
- Section 18 lists the items that must be fixed by amendment before labelling
  starts. They cannot be fixed now, because they need the PSC export or the experts.

**Unchanged.** EXP-015's result (`twin_v2`, flagged) stands as recorded. The deployed
extension is unchanged, and Milestone 4 stays on hold. A model switch, if EXP-012
supports one, remains a separate owner decision.

## 1. What EXP-012 decides

1. **Selection (set A).** A fixed rule picks one of the four frozen candidates as the
   reviewer-facing model. This stage makes no performance claim.
2. **Confirmation (set B).** The selected model alone is tested against four ordered
   hypotheses, on units that played no part in choosing it: non-inferiority to the
   deployed model, artifact robustness, usefulness, and added value over duty cycle.
3. **Reviewer conditions (set N, descriptive).** Estimates of how the selected model
   would behave on the natural candidate stream a PSC reviewer sees.

Choosing a winner and confirming it are separate steps on separate units:
- A estimates are biased upward, because the winner was chosen for being high.
- B estimates are the reported performance.
- N describes conditions and tests nothing.

**What no size of EXP-012 can do:**
- rank candidates that differ by about 0.01 in T;
- produce calibrated probabilities;
- support claims outside AO327 and GBNCC.

## 2. Models and preservation

- **Candidates:** frozen as documented in `experiments/exp012_frozen_candidates.md`.
  `FrozenCandidate` refuses to load if any parameter file or any of the 13 defining
  code files differs from the manifest.
- **Primary instance:** `a0_f0`, the only instance used for decisions. The other 14
  instances per candidate show training variability only.
- **Backup:** a local copy of the parameter files was made on 2026-12-01 at
  `~/Backups/htru1-psc-pulsar-ranking/exp012_frozen_2026-12-01/`:
  - 169 files;
  - archive sha256 `70084ff3…a8c2` (full value in the `.sha256` file there);
  - restore-checked: all checksums match, and all 60 instances load from the
    restored copy.

  The archive is restricted (fitted on PSC data) and must not be uploaded.
- **Baselines and controls** reported next to every candidate (protected, unchanged):
  - duty cycle at native resolution and on the CNN input;
  - EXP-009 C1 row-shuffled control `outputs/exp009/runs/C1_a0_f0_s42/best.pt` (sha256
    `4179404d…53fe`);
  - a metadata forest and an artifact-only forest, both cross-validated by unit
    within EXP-012.

## 3. Data source and access

- **Source:** only the PSC database holds AO327 and GBNCC candidates in the format the
  models take.
- **Access route** (preferred, P2 in `exp012_requests.md`):
  1. PSC administrators provide a metadata-only export (schema in the requests
     document).
  2. Units are chosen from that table by the deterministic rules below.
  3. Only the chosen plots are fetched, at a rate PSC approves.
- **What the tooling does not do:** it contains no network code. Fetching is done
  through the approved route into `data/exp012/raw/`.
- **Before written permission (P1)** is documented in `DATA_USE.md`:
  - nothing is requested beyond aggregate feasibility counts;
  - nothing is fetched;
  - no PSC-derived file is added to the repository.
- **Storage:** EXP-012 data lives only in `data/exp012/`, which is git-ignored, and in
  its local backup. Committed EXP-012 outputs are aggregates and hashes, never plot
  IDs or arrays, unless P1 allows otherwise.

## 4. Units, caps and exclusions

**Units.** These are the independent observations:
- **pulsar source:** one ATNF identity;
- **RFI night:** survey plus integer MJD (UTC day), as in EXP-009;
- **noise night:** survey plus integer MJD.

For compatibility with EXP-009 code, a noise row's `obs` is set to `"<survey>:<night>"`.

**Caps** (chosen in hash order, section 10): at most 3 detections per source, 3 RFI
rows per night and 5 noise rows per night. Up to 2 spare plots are fetched per RFI or
noise night, to fill the shape and masking quotas.

**Exclusions.** Built by `scripts/exp012_collection.py exclusions` from tracked
repository files. Counts on 2026-12-01:

| Level | Rule | Count |
|---|---|---|
| Plot IDs | Every plot ID in `data/psc/*.csv` and `data/psc/source/**/*.tsv` | 3,127 |
| Nights | Every (survey, night) with any existing row of any class, **plus the adjacent UTC days** (sessions straddle midnight). A row with no recorded survey excludes its night in both surveys. | 410 survey-nights |
| Pulsars | Every ATNF pulsar matched in `source_identity_v1.csv`, in any role. Any candidate whose match or alternative match is one of them, including harmonics, is excluded. | 88 |
| Unidentified sources | Existing rows with no catalogue match. Exclude candidates within 1° and the strict DM tolerance (max(1, 5% of DM)) of one. | 33 |
| Cross-survey | A source contributes to one survey only: AO327 if it has eligible AO327 detections, otherwise GBNCC. | — |
| Plots from live testing | Plots opened during extension testing are covered by the night rule wherever their night is known. The 12 unrecoverable ones are a recorded residual risk. | — |

**Exclusion-list hash.** The sha256 of the exclusion list is recorded when it is
written. On 2026-12-01 it computed as `126d3e7c…88de`. Any change to tracked data
changes it.

**Survey assignment.** It comes from export metadata (telescope and band) and is
checked before scoring. GBT 820 MHz and every other configuration are out of scope.

## 5. Labels

**Known pulsars.**
- The ATNF cross-match (pinned psrcat v2.9.0, sha256 `bac32471…642f`, EXP-009
  tolerances, `build_source_identity.match_rows`) proposes the source.
- Accepted match classes are A, B1, B2, B3 and C1.
- Expert E1 confirms each detection against the sheet's ATNF name, with one of:
  `confirmed`, `harmonic`, `sidelobe`, `wrong_dm`, `not_source`, `uncertain`.
- A second expert, E2, independently confirms B2, B3 and C1 matches. If E1 and E2
  disagree, the row is `uncertain`.
- Only `confirmed` rows enter the primary analysis. `uncertain` rows are kept with
  `label_uncertain` and excluded from the primary analysis. The other labels are
  excluded and counted.

**RFI, noise and natural-sample candidates.**
- **Blind labelling:** two experts, G1 and G2, label every candidate on mixed sheets,
  with one of `pulsar_like`, `rfi`, `noise`, `uncertain`. The sheets show no class,
  set, PSC consensus or score, and each expert's order is different.
- **Adjudication:** disagreements go to an adjudicator, ADJ, blind in the same way.
  An adjudicated `uncertain`, or a missing adjudication, gives `label_uncertain`.
- **Possible discoveries:** `pulsar_like` rows not matched to ATNF are possible
  discoveries. They go to PSC's discovery procedure (P5) and leave EXP-012.
- **No extension while labelling:** labelling is done in a browser profile without
  the extension. Nobody involved in labelling sees model scores.
- **Crowd grades:** PSC grades are used only to define the sampling frame
  (section 7), never as the label. No grader identities are stored.

**Gate G4.** Cohen's κ (G1 vs G2) is at least 0.60 in each survey, and adjudication
is complete. If it fails, the guidelines are clarified and the rows relabelled before
any scoring.

## 6. Balancing acquisition artifacts and array shapes

**Strata.** Each row's stratum comes from `run_exp015.artifact_descriptors` via
`collection.stratum_of`:
- array shape: FvP rows, TvP rows, phase bins;
- blank-TvP fraction: 0, up to 25%, more than 25%;
- alternating-blank TvP: yes or no;
- blank-FvP fraction: 0, up to 25%, more than 25%.

**Quotas.** Within each survey, the pulsar detections define the target stratum
distribution. RFI and noise rows are chosen night by night by `quota_select`, whose
order is deterministic and blind to labels and scores.

**Gates** (computed before any score, per survey):

| Gate | Requirement |
|---|---|
| G1 overlap | Zero overlap with section 4. Checked again at freeze; the freeze stops on any overlap. |
| G2 shape | At least 80% of pulsar sources have a detection whose array shape occurs among RFI rows |
| G3 artifacts | Every artifact descriptor has \|SMD\| ≤ 0.25 between pulsars and RFI, **and** an artifact-only forest (EXP-009 procedure, 5 folds by unit hash) reaches T ≤ 0.75 |
| G4 labels | Section 5 |
| G5 size | Section 9 |

**If G2 or G3 fails in any survey,** coarsened exact matching is applied: only the
(survey, stratum) cells containing both pulsar sources and RFI nights are kept. The
matched set becomes the primary population, and gates before and after matching are
both recorded. Results then hold for the overlap region only.

**Reporting.** Within-shape (W) and cross-shape (X) AUCs are always reported. An
advantage that exists only cross-shape is not evidence of recognising pulsars.

## 7. Diversity of RFI and noise

- **RFI frame:**
  - eligible pool candidates with a PSC consensus of RFI, or ungraded;
  - no DM filter;
  - nights chosen in hash order across all eligible nights.
- **Noise frame:** pool candidates with a noise consensus, on nights not chosen for
  RFI.
- **Final labels:** experts set them either way. A night chosen for RFI that yields
  noise rows contributes them as noise.
- **Reported diversity** per survey:
  - nights;
  - period families (about 12% bins), with no family above 15% of RFI rows as a
    target;
  - effective number of families (target at least 15);
  - expert morphology groups.
- **Noise:** results are reported normally from 20 nights per survey. The project rule
  on single-night noise still applies (section 9).

## 8. Design tiers

All numbers come from `outputs/exp012/planning/designs.md`.
- **Two power scenarios:**
  - "GBNCC-like": precision fitted to the current GBNCC sample;
  - "harder": Hanley–McNeil at T = 0.90.
- **Settings:** α = 0.025 one-sided, and power is shown at a true difference of 0.
- **Split:** A takes one third of the units, B the rest.

| | Minimum | Recommended | Ideal |
|---|---|---|---|
| GBNCC sources (A / B) | 225 (75 / 150) | 300 (100 / 200) | 450 (150 / 300) |
| GBNCC RFI nights (A / B) | 225 (75 / 150) | 400 (133 / 267) | 600 (200 / 400) |
| AO327 sources (A / B) | 150 (50 / 100) | 200 (67 / 133) | 250 (83 / 167) ¹ |
| AO327 RFI nights (A / B) | 225 (75 / 150) | 300 (100 / 200) | 450 (150 / 300) |
| Noise nights per survey | 20 | 40 | 80 |
| Natural sample N, rows per survey | 0 | 400 | 800 |
| **H1 power, set B**, GBNCC (GBNCC-like / harder) | 0.81 / 0.67 | 0.93 / 0.81 | 0.99 / 0.94 |
| **H1 power, set B**, AO327 | 0.70 / 0.53 | 0.81 / 0.65 | 0.91 / 0.75 |
| **H1 power, both surveys** (as required) | 0.56 / 0.35 | 0.76 / 0.53 | 0.89 / 0.71 |
| H3 power, both surveys, true T 0.92 | 0.92 / 0.93 | 0.98 / 0.98 | 0.99 / 1.00 |
| H4 power, GBNCC, true gain 0.05 | 0.84 / 0.79 | 0.94 / 0.90 | 0.99 / 0.98 |
| H2 power, true shift rate 5% | 1.00 | 1.00 | 1.00 |
| Labelled rows | 2,861 | 5,112 | 8,155 |
| Expert-hours (of which N) | 43 (0) | 76 (12) | 119 (25) |
| Plots fetched, at most | 3,655 | 6,360 | 10,070 |
| Local storage | 1.3 GB | 2.3 GB | 3.6 GB |

¹ AO327 at 250 sources exceeds the bright not-yet-used ATNF ceiling (209). It is
possible only if PSC holds plots of fainter or unknown-flux pulsars.

**What each size can support:**

| Claim | Below minimum | Minimum | Recommended | Ideal |
|---|---|---|---|---|
| Descriptive estimates on independent data | yes (wide) | yes | yes | yes |
| A passed hypothesis is a valid confirmatory result ² | — | yes | yes | yes |
| A failed H1 is informative (evidence against switching) | no | weak | GBNCC: yes; AO327: weak on harder data | GBNCC: yes; AO327: moderate |
| Switch evidence (H1 and H2 in both surveys) | no | possible, often inconclusive | likely if truly equal (0.53–0.76) | probable (0.71–0.89) |
| Usefulness claim, H3 (T > 0.85) | no | yes, if true T ≈ 0.92 | yes | yes |
| Better than duty cycle, H4 | no | GBNCC only, if gain ≥ 0.05 | GBNCC if gain ≥ 0.05; AO327 weak | GBNCC; AO327 if gain ≥ 0.05 |
| Noise results beyond one night | no | yes (20 nights) | yes | yes |
| Reviewer-condition estimates (N) | no | no | yes, descriptive | yes, tighter |
| Stratified estimates (S/N, MSP, masking) | no | very wide | wide | readable (still descriptive) |
| Ranking the four candidates at about 0.01 | no | no | no | no |

² Low power raises the chance of an inconclusive result, not of a false claim. The
error rate of every confirmatory test is held at 0.025 at all sizes.

**Known limitation, stated before data.** Requiring H1 in both surveys has a cost. At
the recommended size, a selected model that is truly as good as `hybrid_E2` fails to
show it with probability 0.24–0.47. That is the price of not letting a model win on
one survey while losing on the other. It is recorded here so that an inconclusive H1
is not later read as evidence of inferiority.

**Target: the recommended design.** The tier actually reached is determined by section 9.

## 9. Targets and fallback rules (decided from counts only, before any score)

### 9.1 Collection targets (after the feasibility counts, before any fetch)

`collection.targets_from_feasibility` applies these rules:

1. **Units.** For each survey and unit type (sources, RFI nights, noise nights), the
   target is the largest tier value that is at most 80% of the eligible units. The
   other 20% allows for losses to labels, harmonics, sidelobes and gates.
2. **Scarcity.** If even the minimum exceeds 80% of the eligible units, **every
   eligible unit** is collected. The fallback rule (9.3) then decides what can be
   claimed.
3. **Expert-hours.**
   - The tier is capped at the highest one whose hours, excluding N, fit the
     committed expert-hours.
   - N is kept only if the full tier, including N, fits. **N is dropped before the
     primary tier steps down.**
   - Below 43 hours, the target stays at the minimum, and labelling stops when the
     hours run out (9.2).
4. **Natural sample.**
   - N runs in a survey only if the export lists every candidate on a night.
   - It takes `rows / 10` nights, at least 20 and at most a quarter of the
     survey's eligible nights. If that gives fewer than 20 nights, N is skipped for
     that survey.
5. **Recording.** The targets and the counts behind them are committed as a dated
   amendment before any plot is fetched.

### 9.2 Collection order and stopping

- **Selection order:** units are chosen in `sha256("EXP-012|" + key)` order (section
  10).
- **Labelling order:** labelling follows the same order, interleaved across classes,
  so stopping early at any point leaves a random subset.
- **When collection stops:** when the targets are met, when the eligible units are
  exhausted, or when the committed expert-hours are spent. It never stops on a
  model score; none exist before the freeze.

### 9.3 Design rule at the data freeze (`collection.design_from_counts`)

**Counts used.** Labelled, non-uncertain units per survey in A and B, after G1–G4,
and after matching if section 6 applied.

**G5 minimums** (per survey):

| Survey | Sources | RFI nights |
|---|---|---|
| GBNCC | 150 | 150 |
| AO327 | 100 | 150 |

| Rule | Condition | Design |
|---|---|---|
| **F1** | Every survey's **B** meets G5 | **Two-stage** (sections 12–13). All surveys confirmatory; the winner's level is independently confirmed. |
| **F2** | Not F1, but every survey's **A + B** meets G5 | **Single stage** on A + B (A/B merged): selection rule on all units; H1 for all three non-reference candidates with Holm (first test at 0.025/3); then H2–H4 for the selected model. The record says the winner's performance level is **not** independently confirmed. |
| **F3** | Some, but not all, surveys' A + B meet G5 | Confirmatory only in the surveys that meet it (two-stage if their B meets G5, otherwise single stage); the other survey is **descriptive only**. Any switch recommendation then covers only the confirmed survey, and the record says the other survey's behaviour is unconfirmed. |
| **F4** | No survey's A + B meets G5 | **Nothing is scored.** Collection continues if resources allow, or the owner closes EXP-012 as descriptive, scoring once at closure. Scoring a partial set and then adding data is not allowed. |

**Supporting rules:**
- **Selection surveys.** A survey with fewer than 30 sources or 30 RFI nights in the
  selection data is ignored by the selection rule. The selection data is A in F1,
  and A + B in F2.
- **A1 gate backgrounds.** If a survey has fewer than 10 noise rows in A, its A1
  gate uses EXP-013's development result, and this is recorded. B noise is never
  used for selection.
- **Noise status per survey:**
  - 0 nights: none;
  - 1 night: provisional;
  - 2–19 nights: limited;
  - 20 or more: reported.
- **Recording.** The rule's output is committed in the data-freeze summary before any
  score is computed.

## 10. Keeping the sets separate

- **Natural sample N.** Its nights are reserved first, by
  `sha256("EXP-012N|" + night)` order, from the eligible nights of each survey. No
  A or B unit is drawn from an N night.
- **A and B.** At the freeze, each unit's stratum is (survey, class, its most
  frequent shape and masking stratum). Within each stratum, units are ordered by
  `sha256("EXP-012|" + unit)`; the first third go to A and the rest to B. A unit is
  never split.
- **Physical separation.** At the freeze, plot files move into
  `data/exp012/sealed/{A,B,N}/raw/`, read-only, with per-file sha256 in the sealed
  manifest. Fetched plots that were not used go to `sealed/unused/`.
- **Release order** (`collection.SplitGuard`):
  - **A** is released only after the data-freeze summary, which names the sealed
    manifest's sha256, is committed.
  - **B** only after a committed stage-A selection record naming the same manifest.
  - **N** only after a committed stage-B confirmatory record naming it.
- **Sources shared with A/B.** Natural-sample rows whose source is also an A/B source
  are flagged (`shared_with_ab`), excluded from N's primary estimates, and reported
  separately.

## 11. Metrics and uncertainty

**Primary metric:** source-level typical-detection AUC **T**, known pulsar vs RFI,
per survey. It is the AUC between each source's median score over its up-to-3
detections and the RFI row scores, as in EXP-009.

**Secondary metrics** (descriptive; 95% paired percentile intervals, unadjusted):
- within-shape W and cross-shape X AUC;
- FPR at 90% source recall;
- one-random-detection and one-strongest-detection AUC;
- source-level PR-AUC;
- pulsar vs all negatives, and pulsar vs noise;
- row-level binary-collapsed pulsar-vs-rest ROC-AUC (for comparability with EXP-001
  to EXP-003);
- three-class accuracy, per-class precision, recall and F1, and confusion matrices;
- strata: S/N (< 5, 5–15, > 15), period, DM, MSP vs normal, masking;
- the EXP-013 benchmark (A1, A2, A3, B) on EXP-012 backgrounds;
- instance spread across all 15 instances per candidate.

**Uncertainty:** a paired cluster bootstrap with 10,000 draws. It resamples pulsar
sources, RFI nights and noise nights within survey and class, and uses the same
draws for every model.

## 12. Stage A: selection rule (no inferential claims)

On the selection data (A under F1; A + B under F2 and F3), for each candidate:

1. **Gate.** The candidate must pass A1 and A3 in every selection survey (9.3), using
   the EXP-013 procedure unchanged:
   - A1: S/N₉₀ ≤ 8 at width 0.05 on noise backgrounds.
   - A3: phase roll and frequency reversal each shift at most 10% of candidates by
     more than 10 percentile points.
2. **Best.** For each survey, find the best T among **all four** candidates, gated or
   not.
3. **Select** the first candidate in the preference order that passes the gate and
   has T ≥ best − 0.03 in **every** selection survey.
4. **None qualifies:** there is no switch, and `hybrid_E2` stays the reference. Stage
   B then tests H2–H4 for `hybrid_E2`.

The selection record (every number, gate results, winner, and the data manifest's
sha256) is committed before B is released.

## 13. Stage B: confirmation

Only the winner W is tested, on B, in every confirmatory survey. Each hypothesis is
one-sided at α = 0.025, in a fixed sequence that stops at the first failure. Each
must hold in **every confirmatory survey** (an intersection–union test).

| Order | Hypothesis | Passes when |
|---|---|---|
| H1 | Non-inferior to the deployed model (skipped if W is `hybrid_E2`) | lower 97.5% bound of T_W − T_hybrid_E2 > −0.03 |
| H2 | Artifact-robust | for phase roll and frequency reversal, the share shifting > 10 points has point estimate ≤ 10% and upper 97.5% bound ≤ 15% |
| H3 | Useful | lower 97.5% bound of T_W > 0.85 |
| H4 | Adds value over a training-free statistic | lower 97.5% bound of T_W − T_duty_native > 0 |

**Reading the outcome:**
- **H1 and H2 pass:** the evidence supports switching the extension to W. The owner
  still decides.
- **H3 and H4** govern how the extension may describe the score.
- **An H1 failure** is read in light of section 8's power, not as proof of inferiority.

**Everything else on B is descriptive.** That covers the other candidates, secondary
metrics, baselines, noise, strata and instance spread. A better-looking non-winner on
B cannot change the selection. Acting on it needs new data (EXP-012c).

## 14. Secondary evaluation: natural candidate distribution (EXP-012N)

**Why.** The balanced primary sample removes artifact shortcuts but does not look like
a reviewer's queue. N estimates what a reviewer would see, without testing anything.

**Feasibility, decided from the export before collection:**
- N runs for a survey only if the export lists **every** candidate on a night,
  graded or not, for at least 20 eligible nights that A and B will not use.
- If only graded candidates are listed, N runs on that frame and is described as
  "the PSC-graded stream".
- Otherwise N is skipped, and the record says reviewer-condition estimates are
  unavailable.

**Sampling** (`collection.natural_sample`; every row carries `weight = 1 / inclusion
probability`):
- **Stratum K:** accepted ATNF matches to not-yet-used pulsars on N nights, up to 3
  detections per source. ATNF matching is used only to avoid missing the rare
  pulsars; the weights restore their natural share.
- **Stratum R:** everything else on N nights, `rows / nights` per night, chosen in
  `EXP-012N` hash order.
- **Labelling:** the same blind protocol, mixed into the pool sheets, so graders
  cannot tell N rows from A/B rows.

**Pre-specified estimands** (per survey; weighted; scored once N is released, for W,
`hybrid_E2` and duty native):

| ID | Estimand |
|---|---|
| N-E1 | Class composition of the stream: weighted shares of known pulsar, RFI, noise, pulsar-like, uncertain |
| N-E2 | Weighted ROC-AUC, known-pulsar detections vs all other candidates |
| N-E3 | Recall of known-pulsar detections within the top 5%, 10% and 20% of each night's candidates (review budget), averaged over nights |
| N-E4 | Weighted precision (known pulsar or pulsar-like) in the top 5% and 10% |
| N-E5 | False-alarm burden: weighted RFI and noise candidates ranked above the median known-pulsar detection, per night |
| N-E6 | Representativeness: W's N-E2 next to its B estimate of T, and artifact-descriptor SMDs between N and B |

**Uncertainty:** a night-cluster bootstrap with 10,000 draws and fixed weights.

**Limits:**
- If a survey's N holds fewer than 10 known-pulsar detections, N-E2 to N-E5 are
  reported as counts only.
- N is never used for selection or confirmation, and no threshold is set from it.
  Scores stay uncalibrated priority scores.

## 15. What the possible outcomes mean

| Outcome | Conclusion supported |
|---|---|
| F1 or F2; H1–H4 pass | The selected model is non-inferior to the deployed one within 0.03, artifact-robust, useful, and better than duty cycle on new AO327 and GBNCC data. Under F2, its performance level is not independently confirmed. |
| H1 and H2 pass; H3 or H4 fails | The switch is supported, but the extension must not claim usefulness or superiority to duty cycle beyond what passed. |
| H1 fails | No switch evidence. Read it against section 8's power: at the recommended size, it is informative for GBNCC and weak for AO327 on harder data. |
| No candidate qualifies at stage A | No switch. H2–H4 describe `hybrid_E2` on independent data. |
| F3 | Claims cover the confirmed survey only. |
| F4 | No claims and no scores, until collection continues or EXP-012 is closed as descriptive. |

## 16. Order of operations

Commands refer to `scripts/exp012_collection.py`.

1. **Now:** the protocol is frozen, the models are frozen and backed up, and the
   tooling is tested. *Done.*
2. **Permissions** (P1, P2, P5, P6): obtain them and record them in `DATA_USE.md`.
3. **Feasibility.** PSC provides the metadata export (or counts) under P3.
   `exclusions --write`, then `screen --export …`, give eligible-unit counts.
   `targets --expert-hours H [--natural-frame …]` sets the targets. The counts and
   targets are committed as an amendment (9.1).
4. **Guidelines.** The labelling guidelines, with example plots from **already-used**
   data only, are written with the experts and frozen by amendment.
5. **Select and fetch.** `select` writes `fetch_list.csv`. The operator fetches
   exactly those plots via the approved route.
6. **Label.** `sheets` writes the blind sheets. The experts label them; `merge`
   produces the adjudication sheet; ADJ fills it; then `merge --adjudication …`.
7. **Freeze.** `freeze` applies G1–G4, matching if needed, the A/B allocation,
   gate G5 and the fallback rule (9.3). It moves files into `sealed/` and writes
   `outputs/exp012/data_freeze/summary.json`. **Commit the summary.** It refuses to
   run unless this protocol and the collection code are committed.
8. **Stage A.** Unblind A via `SplitGuard`, apply section 12, and commit the selection
   record.
9. **Stage B.** Unblind B, run section 13, and commit. Then the descriptive analyses.
10. **N.** Unblind N, then section 14.

**Evaluation script.** It will be built before step 8, in the style of `run_exp015.py`,
and must refuse to run if:
- the hashes of the protocol, frozen-model manifest or data manifest differ;
- a stage is out of order;
- an output already exists.

## 17. Resources and permissions

Listed with exact wording, and split by who is asked, in `experiments/exp012_requests.md`:

| # | Need | From |
|---|---|---|
| P1 | Written authorization: research use, local storage, aggregate publication, and whether IDs, scores or trained weights may be published | PSC leadership |
| P2 | Access route: metadata export (preferred) or approved rate-limited fetching | PSC administrators |
| P3 | Feasibility: aggregate counts, or the metadata export itself | PSC administrators |
| P4 | Two expert graders and an adjudicator: 43 / 76 / 119 hours by tier | Research supervisor, PSC mentors |
| P5 | Discovery procedure for pulsar-like candidates | PSC |
| P6 | Confirmation that only consensus labels and grade counts are used, with no grader identities | PSC |
| P7 | 1.3–3.6 GB of local storage, backed up; negligible compute | Owner |
| S1 | Scientific sign-off on this protocol | Research supervisor |

## 18. Items to fix by amendment before labelling

These cannot be fixed without the export or the experts. None of them can depend on a
model score.
- the mapping of PSC consensus values to the RFI, noise and ungraded frames;
- the export's survey, telescope and band fields, and the exact survey assignment;
- the labelling guidelines and example plots;
- committed expert-hours, and therefore the tier (9.1);
- the targets (9.1).

## 19. Risks

- **PSC may hold too few new AO327 sources.** F2 and F3 are pre-specified for that
  case.
- **Matched data is harder by design.** EXP-012 estimates are not comparable with
  EXP-009 or EXP-015 numbers.
- **Expert labels are better than single crowd grades,** but are not ground truth for
  RFI vs noise.
- **Untraceable HTRU1 overlap.** The CNN backbones descend from HTRU1 pretraining. Any
  overlap with HTRU1 pulsars cannot be checked, because HTRU1 has no identities.
- **Selection near-tie.** In planning, the rule picks `LR_v2` or
  `hybrid_area_rownorm_v1` about equally often. That is acceptable, because the winner
  must pass B on its own.

## 20. Amendment log

| Date | Version | Change |
|---|---|---|
| 2026-12-01 | 1.0 | Frozen on the owner's approval of the margin, floor, preference order and balanced primary design. Adds design tiers, the counts-only fallback rule (F1–F4), the natural-sample design (EXP-012N), set separation and the collection workflow to the reviewed draft. |
