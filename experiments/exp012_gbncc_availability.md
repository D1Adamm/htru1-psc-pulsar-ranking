# EXP-012P — availability in PSC on unused nights (investigation, 2026-12-07)

The file name is historical: it began as the GBNCC investigation, and the AO327 pulsar
findings were added the same day (section "AO327 known pulsars").

| Field | Value |
|---|---|
| `status` | Investigation complete for the Known Pulsars, New Pulsars and RFI tabs; Noise searched until its target was met |
| `method` | PSC psrsearch listings in the owner's signed-in browser, 100 rows per page, sorted by MJD. A page's first and last MJD bound every row between pages, so pages were probed by binary search wherever an unprobed span could contain a day that is not excluded. Exclusion = nights used by EXP-001–EXP-009, ±1 day (the tracker's rule). |
| `data` | Aggregate counts only. Plot IDs and listings stay in the git-ignored `data/exp012/`. |

## Findings

| Tab | Rows in PSC | Nights not excluded | Usable for EXP-012P |
|---|---|---|---|
| Known Pulsars | 335 | **0** (all 335 rows on 45 excluded nights) | none |
| New Pulsars | 117 | **0** | none |
| RFI | 33,451 | **25** (complete enumeration) | 25 nights, target 50 |
| Noise | 105,625 | ≥ 7 found; search stopped once the target was met | 5 nights, target 5 |

- Our cached EXP-006/EXP-008 export already contains 300 of PSC's 335 GBNCC Known Pulsar
  rows, and the rest share their nights. **No GBNCC known-pulsar unit is available through
  PSC under the protocol's new-night rule.**
- GBNCC observations in PSC cluster on the same runs of nights EXP-009 used. The nights
  that are not excluded are scattered single nights, usually with few candidates.
- **GBNCC RFI can reach 25 of 50 nights at most.**
- One GBNCC Noise row was rejected by the tracker because it lines up with a catalogued
  pulsar (`rfi_or_noise_row_matches_catalogued_pulsar`).

## AO327 known pulsars (added 2026-12-07)

Same method. Both tabs were enumerated completely (100 rows per page, sorted by period), and
only rows on nights that are not excluded were passed to the tracker's pinned ATNF cross-match.

| Tab | Rows in PSC | Rows on nights not excluded | Rows with an accepted ATNF match | Units |
|---|---|---|---|---|
| Known Pulsars | 1,690 | 78 | 3 | **2 sources** |
| New Pulsars | 1,329 | 246 (after re-upload de-duplication) | 0 | 0 |

- **AO327 known_pulsar can reach 2 of 50 sources.** Both have strong (class A) matches with
  crowd agreement, so their labels are final (`atnf_and_crowd`).
- Most Known/New rows on unused nights sit on a few AO327 nights (mostly three) and have low reduced chi2
  (about 1-3), with many unrelated periods at one pointing. They match no catalogued pulsar.
  Why PSC lists them on those tabs is not known, and is not assumed here.
- AO327 RFI and noise are not blocked: RFI reached 50 of 50 nights (plus 6 reserve units),
  sampled across the DM range, and noise reached 5 of 5.

## Consequence for the pilot

The positive class is the binding constraint. Under the new-night rule, PSC yields **2 of
100** known-pulsar sources across both surveys (AO327 2, GBNCC 0). The GBNCC targets in
Amendment 1 (50 sources, 50 RFI nights, 5 noise nights) **cannot be met from PSC**. The reachable GBNCC set is about 25 RFI nights (≤ 50 rows) and 5 noise nights
(≤ 20 rows), with no pulsars, so it has no positive class. AO327 collection continues.
Changing the GBNCC targets or the analysis (for example, scoring GBNCC as an RFI/noise-only
false-positive check) is a protocol decision for the owner. It needs a dated amendment
before any evaluation.
