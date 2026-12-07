# EXP-012 — Amendment 3 (PROPOSED, not adopted): a second, source-independent population on shared nights

| Field | Value |
|---|---|
| `status` | **Proposed 2026-12-07. Not adopted.** Written after the known-pulsar feasibility audit (`exp012_known_pulsar_feasibility.md`) and before any EXP-012 candidate was scored. Nothing in it applies until the owner adopts it, with a dated note here. |
| `amends` | Amendment 1 (EXP-012P): sections 5 (units and targets), 6 (labels), 8–9 (analysis and wording). Amendment 2 and protocol v1.0 are unchanged. |
| `models` | The four frozen candidates: unchanged, predictions hidden, not used for any selection or label |
| `prerequisite` | The owner's decision on the access incident recorded in the feasibility audit (how listings may be read from now on, and whether the listings read on 2026-12-07 are kept) |

## 1. Why

Under Amendment 1's night rule, PSC yields 3 known-pulsar sources in AO327 and 0 in GBNCC. The targets are 50 per survey, with a confirmatory minimum of 30. The audit shows that the night rule is not the main constraint: EXP-005–009 already used about 84 of the roughly 101 catalogued pulsars PSC lists in these surveys. Allowing shared nights, while still requiring an independent source, observation and pointing, adds:
- in AO327, 9 sources: 6 credible, 2 needing owner confirmation, 1 doubtful;
- in GBNCC, 2 sources: 1 credible, 1 doubtful.

This does not reach any confirmatory threshold. It can, however, turn an evaluation with 3 positive sources into a descriptive one with about 9–11, without touching the strict population.

## 2. What stays exactly as it is

- **Population P (strict).** Amendment 1's eligibility, labels, gates and analysis are unchanged. P stays the primary EXP-012P population.
- **Source independence.** No source used by any earlier experiment, or matched to any earlier project row, is ever eligible. No source belongs to both P and S.
- **Labels.** Amendment 2's AI-assisted labelling and its blind owner audit apply as written. Every known-pulsar confirmation still goes to the owner.
- **Models.** No retraining and no scoring before the freeze. The extension is not used.

## 3. Population S (new)

**Eligibility** (policy P3 of the audit; `src/exp012/feasibility.py`):
1. The source rules of Amendment 1 apply: accepted ATNF match, not used, not near an unidentified earlier source, plot never used.
2. **No shared observation.** No earlier row and no P row in the same survey within ±1 day and within one beam FWHM (AO327 0.25°, GBNCC 0.6°).
3. **No shared pointing.** No earlier row in the same survey within one beam FWHM on any night.
4. **Not in P.** A source eligible under P1 belongs to P, never to S.
5. The cross-survey rule of Amendment 1 applies.

P3 is chosen over P2 because it is stricter and, on today's listings, costs no source.

**Units and caps:** sources, at most 2 detections each, as in P.

**Labels:**
- A strong (A/B1) match with a Known crowd grade is final, as in P.
- All other matches go to the owner, as in P.
- **Also to the owner:** any S detection more than one FWHM from the catalogue position (possible sidelobe), and any source with harmonic-only detections.

**Tabs:** Known and New only. The Maybe tab adds no credible source and stays out.

**Negatives for S:**
- **Primary:** P's RFI and noise units. Those negatives are clean, but they differ from S positives in night exposure (section 5).
- **Secondary, descriptive, and only if at least 10 such nights exist:** RFI units from S's own shared nights, with the same observation and pointing rules applied. These match the night exposure.
- Whether to collect them is an owner decision (section 7).

## 4. Analysis and reporting

- **P and S are reported separately, never pooled for a claim.** Per survey, each gets:
  - typical-detection AUC;
  - FPR at 90% of sources;
  - one-detection sensitivity;
  - the binary-collapsed pulsar-vs-rest ROC-AUC.
- **Required comparisons** next to every CNN number (CLAUDE.md): duty cycle on the CNN input and at native resolution, the row-shuffled control C1, and the metadata forests.
- **P ∪ S** is shown only as a labelled sensitivity analysis.
- **Role:** both P and S are **descriptive**, below Amendment 1's confirmatory minimum (30 sources). The write-up must say that the pilot's known-pulsar result is preliminary by definition.
- **GBNCC known-pulsar arm: infeasible from PSC** (at most 2 sources, likely 1). GBNCC is reported as an RFI/noise false-positive check only. Any GBNCC S source is listed individually, with no rate computed.
- **For each S source, report:**
  - the number of training-manifest rows on its night, ±1 day;
  - the distance to the nearest of them;
  - its match class and harmonic.
- **Pre-specified exploratory check:** whether S positives score differently from P positives. With 3 versus about 6–9 sources this is a description, not a test.

## 5. Scientific limitations (recorded, not solved)

1. **Shared-night exposure.** Every S night is in the frozen models' training data (AO327: 1–47 rows, ±1 day; GBNCC: 64 and 563). The models may have learned night-specific features:
   - that night's persistent RFI environment;
   - receiver and backend state;
   - bandpass shape;
   - if masks were applied night-wide, the masking pattern. EXP-009 found the CNNs sensitive to masking.

   An S positive's score may therefore be inflated or deflated by what the model associated with that night, not by the pulsar. The observation and pointing rules rule out the same beam and the same mask file. They do not rule out shared environment. This is why S is never pooled with P for a claim.
2. **Asymmetric exposure against P negatives.** S positives sit on training-seen nights while P's negatives do not. A difference in score could reflect night exposure rather than class. The secondary night-matched negatives address this only partly, and only if enough exist.
3. **Not a random sample of pulsars.**
   - S sources are bright, mostly millisecond pulsars that PSC volunteers graded Known.
   - They are what remains after EXP-005–009 took the rest, so harder or rarer pulsar types may be under-represented.
   - Every S source has one observing night, so per-source variability cannot be assessed.
4. **Small numbers.** With 9 sources, the 95% AUC half-width is about ±0.14 at AUC 0.9 and ±0.18 at 0.8. FPR at 90% of sources rests on a single miss, so one mislabelled or sidelobe source moves it substantially.
5. **Identity uncertainty.**
   - Two S sources rest on a harmonic-only detection or on a detection about 3 FWHM off position.
   - Two rest on weak C1 matches.
   - If the owner excludes all four, S has 6 credible sources in AO327 and 1 in GBNCC.
6. **HTRU1 overlap is untraceable**, as for P. Several S sources lie where HTRU-S could have observed.
7. **Beam and observation are approximate.** PSC gives integer MJDs and the beam widths are nominal. The audit shows the counts barely move between 0.5× and 2× FWHM.

## 6. Collection procedure (would apply on adoption)

- **Order:** S rows are imported only after this amendment is adopted, as a separate import population. The tracker needs a `population` field and the S rules (not yet built).
- **Access:** listing pages are read one page per action at reading pace, never by an in-page loop. This follows the owner's decision on the access incident.
- **The strict source the pilot missed** belongs to P under Amendment 1 as written. Importing it is not a protocol change, but it waits for the owner's go-ahead, as requested.

## 7. Decisions for the owner

1. Adopt, modify or reject this amendment.
2. P2 or P3 for S. P3 is recommended because it is stricter at no cost today.
3. Whether to collect the secondary night-matched RFI negatives for S.
4. Whether to import the strict source the pilot missed into P.
5. The access incident: keep or delete the 2026-12-07 listings, whether to tell PSC, and the reading pace from now on.
6. Whether to seek pulsar sources outside PSC's AO327/GBNCC Known tabs. Reaching 30 sources per survey needs data that PSC's tabs do not contain.
