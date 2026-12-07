# EXP-012P grading criteria (owner's methodology)

Used by the owner and by the AI grader (Amendment 2). Written from the owner's own
explanation **before** the 10-candidate demonstration; later changes are dated below and
AI grades made under earlier criteria are re-graded or sent for owner review.

| Field | Value |
|---|---|
| `status` | **Adopted 2026-12-07** from the owner's written explanation, before any candidate was graded. Applies to AO327 and GBNCC alike. |
| `labels` | RFI/noise rows: `rfi`, `noise`, `pulsar_like`, `uncertain`. Known-pulsar confirmations: `confirmed`, `harmonic`, `sidelobe`, `wrong_dm`, `not_source`, `uncertain` |
| `browser` | The built-in browser pane of the Claude desktop app, signed in by the owner. The PSC extension is not installed there, so no model score is ever shown. |

## General rules

- PSC classifications (tab, crowd grade) are **supporting evidence, not ground truth**.
- Use visual inspection of the diagnostic plots, and catalogue verification where it applies.
- If the evidence contradicts the PSC classification, **flag the candidate** rather than
  forcing a label.
- Overlap by plot ID, pulsar source and observation night is prevented by the EXP-012
  tracker (`check` / `import`), not by hand.
- Collect **diverse** examples, including weak pulsars and less obvious RFI, not only easy
  ones.
- Record the reasoning and the supporting evidence for every provisional grade.
- Flag ambiguous cases for the owner.

## Navigating PSC

1. Open the AO327 or GBNCC survey.
2. Choose the tab: **Known Pulsars**, **RFI** or **Noise**.
3. Sort as described below and page through the listing.
4. Open each candidate and look at all the diagnostic plots: pulse profile,
   frequency vs phase, time vs phase and the DM curve.

Listing pages are copied into the tracker one at a time. Grades are recorded only
locally; **nothing is ever submitted or entered on PSC**.

## Known pulsars

- Sort the Known Pulsars tab by **Period** and work through it.
- Most candidates are genuine pulsars, but PSC's classification is not guaranteed to be
  correct.
- Inspect the profile, frequency vs phase, time vs phase and DM curve.
- Cross-check against the ATNF Pulsar Catalogue using PSC's RA, Dec, period and DM,
  allowing for **period harmonics** and **positional uncertainty**. (The tracker's pinned
  ATNF cross-match, Amendment 1 section 6, does this; weak matches go to the owner.)
- Check that the catalogue match and the observed signal are consistent.
- These need less scrutiny than unclassified candidates.
- AI grades on known-pulsar rows are `kind = confirm` and always go to the owner
  (Amendment 2, section 3).

## RFI

- Sort the RFI tab by **DM, lowest to highest**.
- Skip the initial pages with **NaN DM**; they are generally unsupported plot types. In
  AO327, numerical DMs begin around page 12 (about entry 1,101), depending on pagination.
- **DM = 0 is a strong indication of RFI**, but inspect the plots before labelling.
- **Include higher-DM RFI** as well. Collecting only zero-DM examples would bias the set,
  so listing pages are taken across the DM range, not just from its start.
- Signs of RFI: narrowband interference, short bursts, irregular patterns, and signals
  inconsistent with genuine pulsar behaviour.

## Noise

- On the Noise tab, start with candidates of **DM > 1**, because very low-DM candidates
  may be RFI instead.
- DM > 1 is **neither a strict requirement nor sufficient evidence** of noise.
- Inspect every plot to confirm there is **no convincing persistent pulse** and **no
  recognisable interference pattern**.
- Do not assume the Noise tab is always correct.

## When to flag for the owner

Always (Amendment 2, section 3):
- low confidence;
- label `uncertain` or `pulsar_like`;
- disagreement with the crowd grade / tab;
- any known-pulsar confirmation.

Owner's additions:
- the evidence contradicts the PSC classification;
- the case is ambiguous.

## Demonstration (2026-12-07)

10 AO327 candidates (7 RFI-tab, 3 Noise-tab), chosen by the tracker's blind sheet, were
graded by the AI under these criteria and shown to the owner with labels and reasoning. The
owner agreed with all 10 (**10/10 non-blind agreement**; see Amendment 2, dated change).
This is separate from the formal blind audit, and those 10 plots are excluded from it.

## Changes

None to the criteria. Collection-procedure notes (not grading criteria):
- 2026-12-07: PSC sometimes lists one candidate twice under different plot IDs (identical
  RA, Dec, MJD, period and DM). From now on, saved listing pages keep the first copy only.
- 2026-12-07: listing pages may be saved pre-filtered to rows on nights that are not already
  used (the tracker would reject the rest). The same adjacent-day rule as the tracker is used.
- 2026-12-07: AO327 RFI listing rows were taken from DM-sorted pages spread across the whole
  DM range (DM 0 to about 1,260), not only from the start. Only rows on nights neither excluded
  nor already selected were kept.
- 2026-12-07: data issues found while grading are flagged for the owner rather than resolved by
  the AI: one re-upload pair imported before de-duplication existed, and one near-duplicate
  (same MJD and pointing, period and DM differing in the 4th digit).
- 2026-12-07 (correction): the pre-filter in the second note above also dropped known-pulsar rows
  on nights the pilot had already selected for RFI. The tracker does not exclude pulsars on such
  nights, so one AO327 source eligible under Amendment 1 was missed (see
  `exp012_known_pulsar_feasibility.md`). From now on, known-pulsar pages are filtered only by the
  tracker's exclusion rule, never by pilot-selected nights. The missed source is not imported yet.
- 2026-12-07 (access): listing pages are read one page per action at reading pace. In-page scripts
  that loop over pages are not used (`DATA_USE.md`; incident recorded in the feasibility audit).
