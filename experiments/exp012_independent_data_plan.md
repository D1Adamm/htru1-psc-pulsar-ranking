# EXP-012 — Independent-data collection and evaluation plan

| Field | Value |
|---|---|
| `status` | **Superseded on 2026-12-01 by `experiments/exp012_protocol.md` v1.0**, which the owner approved. This draft is kept unchanged below as the record of what was reviewed. No EXP-012 data has been requested, collected, labelled or scored. |
| `freezes when` | On owner approval, before any PSC data is requested. Changes after that are dated amendments, made before data collection. |
| `date` | 2026-12-01 |
| `branch` | `exp012-plan` |
| `models` | The four frozen candidates in `experiments/exp012_frozen_candidates.md`, primary instance `a0_f0` |
| `planning numbers` | `scripts/plan_exp012_sample_size.py` → `outputs/exp012/planning/report.{json,md}` |
| `blocked on` | PSC data permission (DATA_USE.md placeholders unfilled) and expert reviewers |

## 1. What EXP-012 decides

EXP-012 answers two questions, in order, on different data.

1. **Selection.** Which of the four frozen candidates should be the reviewer-facing
   model? This is answered on selection set A by a fixed rule. It makes no
   performance claim.
2. **Confirmation.** Does the selected model, on data that played no part in
   choosing it, meet pre-stated hypotheses? These are: non-inferiority to the
   deployed model, artifact robustness, a usefulness floor, and added value over a
   training-free baseline. This is answered on confirmation set B.

Picking a winner and confirming it are separate steps on separate units. Stage A
estimates of the winner are biased upward because it was picked for being high (the
winner's curse). Stage B is where performance estimates come from.

**What EXP-012 cannot do.** It cannot rank candidates that differ by about 0.01 in
typical-detection AUC: no feasible sample resolves that (section 3). It asks a
coarser, answerable question: is the chosen model about as good as the deployed one,
more robust, and useful?

Nothing in EXP-012 changes the extension. A model switch stays a separate owner
decision, and Milestone 4 stays on hold.

## 2. Summary

| | GBNCC (GBT 350 MHz) | AO327 (Arecibo 327 MHz) |
|---|---|---|
| New pulsar sources (target) | **300** (A 100 / B 200) | **200** (A 65 / B 135); minimum 150 |
| Detections per source | ≤ 3 | ≤ 3 |
| New RFI nights | **400** (A 130 / B 270) | **300** (A 100 / B 200) |
| RFI rows per night | ≤ 3 | ≤ 3 |
| Noise | ≥ 40 nights, ≤ 5 rows each | ≥ 40 nights, ≤ 5 rows each |
| Labelled candidates (about) | 2,300 | 1,700 |
| Approximate ceiling, bright (≥ 1 mJy) not-yet-used ATNF pulsars in the sky | 580 (209 shared with AO327 sky) | 209 (all shared with GBNCC sky) |
| Power, H1 non-inferiority at margin 0.03, stage B | 0.93 (current difficulty) / 0.81 (harder data) | ≈ 1.0 / 0.65 |

**Totals:**
- about 4,000 candidate plots;
- about 50 expert-hours of labelling (two independent graders plus an adjudicator);
- about 1.5 GB of local, git-ignored storage;
- negligible compute.

**Main constraint: AO327.** Every bright, not-yet-used AO327-sky pulsar is also in the
GBNCC sky. The AO327 confirmation will be underpowered if the new data is harder
than the current sample.

## 3. How many candidates we need

**Unit of analysis.** The independent units are:
- pulsar sources (one ATNF identity);
- RFI nights;
- noise nights.

Rows within a unit are correlated. EXP-015 Track C showed that row counts overstate
the evidence: 548 AO327 RFI rows came from 86 nights, and 500 noise rows from 5
observations. So targets are set in units, with caps on rows per unit (≤ 3 per source,
≤ 3 per RFI night, ≤ 5 per noise night). The caps spread the labelling effort across
more independent units.

**Planning analysis** (`outputs/exp012/planning/report.md`):

- **Plasmode.** The frozen candidates' out-of-fold scores were resampled into new
  designs of n sources × m RFI nights, with the caps applied and 1,000 draws per
  design.
  - The truth in this simulation is the current sample. There, AO327 pulsar vs RFI is
    at the ceiling: all candidates reach 0.995–0.999, and duty cycle 0.999.
  - So AO327 precision from the plasmode is unrealistically good.
- **Harder-data scenario.** Hanley–McNeil variance at T = 0.90, with the simulated
  correlation between candidates (ρ = 0.77, taken from GBNCC).

**Non-inferiority precision.** A one-sided test at α = 0.025 with 80% power and a
true difference of 0 needs the SD of the paired difference to be at most:

| Margin | Required SD |
|---|---|
| 0.02 | 0.0071 |
| 0.03 | 0.0107 |

| Design (sources × RFI nights) | GBNCC SD, current difficulty | GBNCC SD, harder data | AO327 SD, harder data |
|---|---|---|---|
| 100 × 200 | 0.0119 | 0.0146 | 0.0146 |
| 150 × 200 | 0.0100 | 0.0122 | 0.0122 |
| 200 × 200 | 0.0093 | 0.0108 | 0.0108 |
| 200 × 400 | 0.0080 | 0.0103 | 0.0103 |
| 300 × 400 | 0.0068 | 0.0086 | 0.0086 |
| 400 × 400 | 0.0065 | 0.0076 | 0.0076 |

**What follows from this:**

- **Margin 0.02 is not feasible.** GBNCC needs about 300 × 400 even at current
  difficulty, and no design in the grid reaches it on harder data. Track C's earlier
  estimate (about 960 GBNCC sources for a single-model half-width of 0.015) was for
  one AUC. Paired differences between correlated candidates need far fewer units, but
  still more than exist for AO327.
- **The pre-specified margin is 0.03.** A typical-detection AUC loss of up to 0.03
  against the deployed model is treated as acceptable in exchange for robustness.
  This is a value judgment for the owner to confirm (section 17).
- **Stage B sizes:**
  - GBNCC 200 × 270: power 0.93 at current difficulty, 0.81 on harder data.
  - AO327 135 × 200: power about 1.0 at current difficulty, 0.65 on harder data.
- **Selection set A** needs no power for claims. At 100 × 100, under the current
  sample's truth, the rule (margin 0.03) picks:
  - `LR_v2` 54% of the time;
  - `hybrid_area_rownorm_v1` 46%.

  The choice is close to a coin flip because the two are within the margin of each
  other. That is acceptable: whichever is chosen has to pass stage B on its own.
  `hybrid_E2` is never chosen in this simulation, because it fails A3 in EXP-015. On
  new data it is gated the same way.

## 4. Where the candidates can come from

**Same-format data exists only in the PSC database** (`pulsars.nanograv.org`): AO327
and GBNCC candidate plots in the JSON format the models take (`FvP`, `TvP`,
`profile`, `DMc`, `meta`). Other surveys are outside the models' coverage:
- HTRU1 is Parkes data in a different format, and was used for pretraining.
- PALFA, LOTAAS and CHIME are in different formats or bands.
- GBT 820 MHz is withheld by the coverage policy.

These could support a later generalization study, not EXP-012.

**Preferred access route:**
1. A metadata export from PSC administrators, with no plot arrays: plot ID, survey and
   band, MJD and night, beam or RA/Dec, period, DM, PRESTO sigma, array shape if
   available, PSC consensus label and grade count.
2. Selection by the rules below, from that table alone.
3. Fetching only the selected plots' JSON, at a rate PSC approves.

This avoids broad crawling and fetches only what is used.

**Pulsar sources, availability ceiling** (ATNF psrcat v2.9.0, pinned hash
`bac32471…642f`; excluding all 88 pulsars matched in any EXP-009 survey):

| | GBNCC sky (dec ≥ −40°) | AO327 sky (dec −1° to +38°) |
|---|---|---|
| ATNF pulsars in sky | 2,957 | 1,554 |
| Not yet used, catalogued 350/400 MHz flux ≥ 1 mJy | 580 | 209 |
| … ≥ 5 mJy | 302 | 83 |
| … flux unknown | 2,222 | 1,237 |
| Bright, not yet used, in both skies | 209 | 209 |
| ATNF lists the survey among detections | 436 | 224 |

**Caveats on these numbers:**
- They are ceilings. Detection depends on DM, scattering, duty cycle and pointing, so
  not every bright pulsar has a PSC plot, and some unknown-flux pulsars do.
- The real number is the count of not-yet-used ATNF identities with PSC plots per
  survey. That is the first thing to ask PSC for (section 17), as a count only.
- **GBNCC and AO327 discoveries** (186 and 53 per ATNF's discovery field) are useful
  new sources. Some are unlikely to be in PSC as "known pulsars" in early data.

**RFI and noise:** PSC candidates from observing nights that contributed nothing to
the existing data (section 5).

## 5. Avoiding overlap with existing data

**Exclusion list.** Built and hashed before any selection. It is kept locally, because
it contains PSC identifiers.

| Level | Rule |
|---|---|
| Source identity | Exclude all 88 ATNF pulsars matched in `source_identity_v1.csv` (any survey, any role), and any candidate whose cross-match is a harmonic of one. Matching uses `scripts/build_source_identity.py` with the pinned catalogue and EXP-009's tolerances. |
| Unidentified sources | Exclude candidates within the EXP-009 sky and DM tolerances of any unidentified existing source. |
| Plot IDs | Exclude all 3,127 plot IDs in `data/psc/` (v1 manifest, v2 source lists), plus any plot opened during extension live testing whose ID is recoverable. Otherwise record the residual risk: 12 plots. |
| Nights | Exclude every (survey, night) that contributed **any** existing row of any class. Background, masking and RFI environment are shared within a night. |
| Noise observations | Exclude every existing noise observation. |
| Cross-survey | A source contributes to one survey only. Sources detectable in both go to AO327 (the scarcer survey) when AO327 plots exist, otherwise to GBNCC. This deterministic rule is set before any score is seen. |

**Selection blinding.** Candidates are never chosen with the extension or any model
score. The PSC side panel must not be open while selecting or labelling (section 6).

## 6. Labels

**Known pulsars: objective first.**
- Label from the ATNF cross-match (position, DM, period with harmonics) by
  `build_source_identity.py`.
- One expert confirms each detection is the source, not a sidelobe or wrong-DM
  artifact.
- Match classes B2, B3, C and D get a second expert.
- Harmonic, sidelobe and wrong-DM detections are labelled as such and kept out of
  the primary population.

**RFI and noise: two independent experts.**
- **Blinding:** each expert is blind to model scores, to the other's label and to PSC
  consensus. Labelling is done in a browser profile without the extension.
- **Categories:** pulsar-like (not in ATNF), RFI, noise, uncertain.
- **Adjudication:** a third expert adjudicates disagreements. Uncertain or still-split
  rows are `label_uncertain`, excluded from the primary analysis and included in a
  sensitivity analysis.
- **Agreement:** report Cohen's κ per survey. Gate G4 requires κ ≥ 0.6, otherwise the
  guidelines are clarified and the rows relabelled before any scoring.
- **Unrecognized pulsar-like candidates:** possible discoveries. They go to PSC under
  its discovery procedure and are excluded from EXP-012.

**Who labels.** Experienced reviewers of PRESTO plots (PSC mentors or pulsar
astronomers), ideally outside the project. Labelling guidelines, with example plots,
are written and frozen before labelling starts.

**PSC crowd grades** are kept only as a covariate (consensus and count), never as the
label. No grader identities are stored.

**Workload estimate** (about 50 hours):
- pulsars: about 1,500 rows × about 15 s, plus a second expert on about 20%;
- RFI: about 2,100 rows × 2 experts × about 30 s;
- noise: about 400 rows × 2 experts × about 20 s;
- adjudication: about 10%.

## 7. Balancing acquisition artifacts and array shapes

EXP-015 Track C found that a forest using **only** acquisition artifacts separates
pulsars from RFI with test T of 0.996 (AO327) and 0.988 (GBNCC). The artifacts were:
- blank and alternating-blank TvP rows;
- blank FvP rows;
- edge peaks;
- ramp profiles;
- bandpass unevenness;
- hot rows;
- array geometry.

Unless EXP-012 breaks that link, any score could be reading acquisition rather than
pulsars.

**Stratified collection.** Within each survey:
- Pulsar detections define the target distribution of array shape (FvP rows × phase
  bins, TvP rows) and of the masking strata below.
- RFI and noise rows are drawn with quotas that match that distribution, among
  eligible candidates on each sampled night.
- **Masking strata:**
  - blank-TvP fraction (0, up to 25%, more);
  - alternating mask (yes/no);
  - blank-FvP fraction (0, up to 25%, more).

Phase-bin count depends on period, so shape matching also limits the
period-through-shape route. None of the four candidates takes period, DM or other
metadata as input.

**Gates before any score is computed (section 14):**
- **G2 shape:** at least 80% of pulsar sources share an exact array shape with at
  least one RFI row in the same survey.
- **G3 artifacts:**
  - every artifact descriptor has |standardized mean difference| ≤ 0.25 between
    pulsars and RFI;
  - an artifact-only forest, cross-validated by unit within EXP-012, reaches T ≤ 0.75.

**If a gate fails** and more targeted collection cannot fix it, use a pre-specified
matched subsample:
- coarsened exact matching on survey × shape × masking strata;
- keep only strata containing both pulsar sources and RFI nights.

It is built from labels and descriptors alone, and it becomes the primary population.

**Reporting.** Report both the within-shape (W) and cross-shape (X) AUC. A
model whose advantage exists only cross-shape has not shown it recognizes pulsars.

## 8. More diverse RFI and noise

**RFI frame.** Choose nights at random among eligible nights, spread across observing
years and seasons. Within a night, sample up to 3 RFI rows at random within the shape
and masking quotas. **No DM filter is applied:** Track C found the existing RFI set
partly selected by DM.
- Candidates enter the frame from PSC grades (any grade suggesting interference) or
  from ungraded candidates, if PSC exposes them.
- Experts set the final label either way.
- Collect up to 3 rows per night across 270 or more nights.

**Diversity targets** (reported, and enforced by the per-night cap):
- 400 / 300 nights;
- no period family above 15% of RFI rows (currently 25% / 32%);
- effective number of period families ≥ 15 (currently 7.5 / 7.2);
- morphology groups as labelled by the experts (narrowband, broadband impulsive,
  periodic mains harmonics, drifting, other).

**Noise:** at least 40 nights per survey, at most 5 rows per night, random among
candidates both experts label noise. Currently there are 5 AO327 and 19 GBNCC noise
observations. Under the project rule, noise results stay provisional unless they
span more than one night; 40 nights clears that.

**Optional natural sample (EXP-012P, descriptive only).** 300 candidates per survey
drawn uniformly from random eligible nights and labelled the same way. It estimates
what a reviewer sees in practice (precision at review budgets of the top 10/50/100),
which the balanced design deliberately does not.

## 9. Fair comparison across surveys

- **Separate primary analyses per survey.** The same metrics, caps, labelling
  protocol and gates apply to both. Pooled numbers weight surveys equally and are
  descriptive only.
- **Both surveys count.** The selection rule and every confirmatory hypothesis require
  **both** surveys, so a model cannot win on GBNCC and lose on AO327.
- **Survey assignment** comes from PSC metadata (telescope + band) and is checked
  before scoring. GBT 820 and other configurations are excluded. The survey indicator
  is a model input, so mis-assignment would bias hybrids.
- **Sizes.** AO327 is smaller by necessity. Its lower power is stated in advance, not
  discovered afterwards.
- **No cross-survey claims.** Comparisons such as "GBNCC is harder" are descriptive.
  Surveys differ in sources, RFI and masking, not only telescope.

## 10. Splitting into selection (A) and confirmation (B)

- **Allocation:** within each survey × class × shape stratum, units are ranked by
  `sha256("EXP-012|" + unit key)`. The first third goes to A and the rest to B.
- **Units:** source ID, (survey, night), or noise night.
- **Timing:** this is fixed when the data manifest is frozen, before any score.
- A unit is entirely in A or entirely in B.
- **Benchmark backgrounds:** A's own noise and RFI rows serve as backgrounds for the
  A benchmark, and B's for B.

## 11. Metrics and uncertainty

**Primary metric:** source-level typical-detection AUC **T**, known pulsar vs RFI, per
survey. It is the AUC between each source's median score (over ≤ 3 detections) and
the RFI row scores, as in EXP-009.

**Secondary metrics** (descriptive; 95% paired intervals, unadjusted):
- **Source-level and shape metrics:**
  - within-shape W and cross-shape X;
  - FPR at 90% source recall;
  - one-random-detection AUC and one-strongest-detection AUC;
  - source-level PR-AUC.
- **Other populations:**
  - pulsar vs all negatives;
  - pulsar vs noise.
- **Row-level and three-class metrics:**
  - row-level binary-collapsed pulsar-vs-rest ROC-AUC, for comparability with
    EXP-001 to EXP-003;
  - three-class accuracy, per-class precision/recall/F1 and confusion matrices.
- **Stratified results** by period band, DM band, profile S/N (< 5, 5–15, > 15),
  MSP vs normal, and masking stratum.
- **EXP-013 benchmark** on new backgrounds: A1 (S/N₉₀ ≤ 8), A2 (physics ordering),
  A3 (invariance), B (burst preference).
- **Instance spread:** T across all 15 frozen instances of each candidate.

**Reported next to every candidate number** (project rule):
- duty cycle at native resolution and on the CNN input (bilinear 32×32);
- EXP-009 C1, the row-shuffled control: `outputs/exp009/runs/C1_a0_f0_s42/best.pt`,
  sha256 `4179404d…53fe`, protected;
- a metadata forest and the artifact-only forest, both cross-validated by unit within
  EXP-012.

The two forests measure confounding. They are not bars the candidates must beat.

**Uncertainty: paired cluster bootstrap.**
- 10,000 draws.
- Resampling within survey and class:
  - pulsar sources;
  - RFI nights;
  - noise nights.
- The same draws are used for every model.
- Intervals are percentile intervals.
- Each EXP-012 model is a single frozen instance, so there is no between-assignment
  widening. Instance spread is reported separately.

## 12. Stage A: selection rule (no inferential claims)

On set A, for each candidate:
1. **Gate:** passes A1 and A3 on A's backgrounds in both surveys, using the EXP-013
   procedure unchanged.
   - A1: S/N₉₀ ≤ 8 at width 0.05 on noise backgrounds.
   - A3: phase roll and frequency reversal each shift at most 10% of candidates by more
     than 10 percentile points.
2. **Best:** for each survey, find the best T over **all four** candidates. The best
   counts even if that candidate fails the gate, because the bar is the best accuracy
   available.
3. **Select** the first candidate in the simplicity order that passes the gate and has
   T ≥ best − 0.03 in **both** surveys. The margin equals the confirmation margin.
4. **Simplicity order** (`SIMPLICITY_ORDER`):

   | Rank | Candidate | Why it is in this place |
   |---|---|---|
   | 1 | `LR_v2` | no CNN, no ONNX |
   | 2 | `hybrid_E2` | deployed, so no change |
   | 3 | `hybrid_area_rownorm_v1` | 32×32 |
   | 4 | `hybrid_robust_pcnn64_v1` | 64×64, augmentation |

5. **If none qualifies:** no switch, and `hybrid_E2` stays the reference. Stage B then
   tests hypotheses H2–H4 for `hybrid_E2` only.

**The selection record** contains every A number, the gate results and the winner. It
is committed before any B score is computed.

## 13. Stage B: confirmation and multiplicity

Only the winner W is tested, on set B. The hypotheses are tested in a fixed sequence,
each one-sided at α = 0.025, stopping at the first failure.

**Rule for both surveys.** Each hypothesis must hold in **both** surveys. This is an
intersection–union test, so it needs no adjustment.

**Family-wise error.** The fixed sequence keeps the family-wise error rate at 0.025
across all four hypotheses.

| Order | Hypothesis | Test (lower bound of the 95% paired interval) |
|---|---|---|
| H1 | **Non-inferior to the deployed model** (skipped if W is `hybrid_E2`) | T_W − T_hybrid_E2 > −0.03 |
| H2 | **Artifact-robust**: phase roll and frequency reversal | upper 97.5% bound of the fraction shifting > 10 points ≤ 15%, and point estimate ≤ 10% |
| H3 | **Useful**: usefulness floor | T_W > 0.85 |
| H4 | **Adds value over a training-free statistic** | T_W − T_duty_native > 0 |

**Reading the outcome:**
- **H1 and H2 pass:** the evidence supports switching the extension to W. The switch
  itself is still the owner's decision.
- **H3 and H4** determine how the extension may describe the score.
- **H4 failing on AO327** would mean the model is not better than duty cycle there.
  That is plausible, because duty cycle reaches 0.999 in the current AO327 sample.
- **Expected power (H3):** the floor of 0.85 has power 0.89 (GBNCC) and 0.75 (AO327)
  if the true T is 0.90.

**Everything else on B is descriptive:** the other three candidates, secondary
metrics, baselines, noise, strata and instance spread.
- Seeing that another candidate looks better on B **cannot** change the selection.
- Acting on it would need new data (EXP-012c).
- The B estimates of W are the reported performance. A estimates are labelled as
  selection-biased.

## 14. Data-quality gates (before any score is computed)

These are computed from labels, metadata and artifact descriptors only, and committed
with the data manifest.

| Gate | Requirement | If it fails |
|---|---|---|
| G1 overlap | Zero overlap under section 5 | Remove the overlapping units |
| G2 shape | ≥ 80% of pulsar sources shape-matched by RFI, per survey | Collect more, otherwise use the matched subsample (section 7) |
| G3 artifacts | \|SMD\| ≤ 0.25 for every descriptor, and the artifact-only forest T ≤ 0.75, per survey | Same as G2 |
| G4 labels | κ ≥ 0.6, adjudication complete, guidelines frozen | Clarify, relabel |
| G5 size | Stage B reaches ≥ 150 GBNCC and ≥ 100 AO327 sources, and ≥ 150 RFI nights each | Section 15 |

## 15. Fallback design (decided by counts only, before scoring)

If G5 fails because PSC holds too few new sources, use one stage instead of two:
- All units form one set.
- **Selection:** the stage A rule, applied to the whole set.
- **Confirmation:** H1 is tested for **all three** non-reference candidates with Holm
  correction (α = 0.025/3 for the first test), then H2–H4 for the selected model in
  sequence.

**Power under the fallback** (margin 0.03, harder data):

| Survey | Design | Power |
|---|---|---|
| GBNCC | 300 × 400 | 0.86 |
| AO327 | 200 × 300 | 0.68 |

**What the fallback can and cannot claim:**
- It does confirm non-inferiority claims, for whichever candidates pass.
- It does **not** independently confirm the winner's performance level, because its
  estimate comes from the same data used to choose it.
- That needs a later prospective confirmation set (new nights, labelled blind), and
  the record will say so.

## 16. Order of operations and enforcement

1. **Owner approves this plan.** It is committed as v1.0 with its sha256.
2. **Permissions documented** (section 17), and DATA_USE.md updated.
3. **Metadata-only feasibility count** from PSC, with no plots. If availability
   requires it, targets are amended (dated) here, before any plot is fetched.
4. **Collect.** Selection from metadata, fetching the selected JSON, expert labelling.
   No scoring.
5. **Freeze data.** Data manifest hashed, A/B split assigned, gates computed and
   committed.
6. **Unblind A.** Score, apply the rule, commit the selection record.
7. **Unblind B.** Run the confirmatory analysis, commit it, then the descriptive
   analyses.

**Enforcement.** The EXP-012 evaluation script will be built after approval, in the
style of `run_exp015.py`. It refuses to run if:
- the protocol hash, data-manifest hash, frozen-model manifest hash or code differs
  from the committed versions;
- stage B is requested without a committed stage-A selection record;
- any output already exists.

## 17. Resources and permissions needed

| # | Need | From whom | Why |
|---|---|---|---|
| P1 | **Written PSC authorization** covering: research use of about 4,000–6,000 candidate plots; local storage; publishing aggregate results; whether per-candidate scores or IDs may be published (otherwise they stay local) | PSC leadership | DATA_USE.md is unfilled. Nothing is collected without this. |
| P2 | **Access route:** a metadata export (preferred), or approval for rate-limited authenticated fetching of selected plots | PSC administrators | Avoids crawling; fetch only what is used |
| P3 | **Feasibility counts:** plots per not-yet-used ATNF source per survey; eligible nights; candidates graded RFI or ungraded per night; whether ungraded candidates are accessible | PSC administrators | Turns the ceilings in section 4 into real targets |
| P4 | **Two independent expert labellers plus one adjudicator**, about 50 hours total, agreeing to the blinding rules | PSC mentors, an advisor, pulsar astronomers | Most existing labels rest on one grader: 73–93% of pulsar and RFI rows |
| P5 | **Discovery procedure** for unrecognized pulsar-like candidates | PSC | Labelling may surface candidates |
| P6 | **Confirmation that only consensus labels and grade counts are used**, no grader identities | PSC | Participants include students |
| P7 | **About 1.5 GB of local storage**, git-ignored and backed up; negligible compute | Local | Same handling as the current cache |

**Owner decisions to confirm before freezing this plan:**
- **The 0.03 margin.** Accept up to 0.03 typical-AUC loss against the deployed model
  for robustness. Margin 0.02 is not feasible.
- **The usefulness floor.** T > 0.85.
- **The simplicity order.** LR_v2 first, then the deployed model.
- **The balanced design as primary,** with the natural sample (EXP-012P) only
  descriptive.

## 18. Risks and limitations

- **Holdings unknown.** PSC may hold too few new AO327 sources. The fallback and the
  AO327 power figures are stated in advance.
- **Harder data.** Shape- and artifact-matched data is harder by design. Every
  candidate's T may drop, so stage B estimates are not comparable with EXP-009/015
  numbers.
- **Dropped strata.** Matching may drop strata where classes never co-occur, such as
  some mask patterns that only RFI nights have. Results then hold for the overlap
  region only, and the record will say so.
- **Not calibrated.** Scores stay uncalibrated priority scores, whatever EXP-012
  finds.
- **Reviewer disagreement.** Experts can disagree. Labels are better than single crowd
  grades, but not ground truth for RFI vs noise.
- **Untraceable HTRU1 overlap.** The CNN backbones descend from HTRU1 pretraining,
  which may include some of the same pulsars seen by Parkes. HTRU1 has no identities,
  so this cannot be checked.
