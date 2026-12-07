# EXP-012P — GBNCC availability in PSC (investigation, 2026-12-07)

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

## Consequence for the pilot

The GBNCC targets in Amendment 1 (50 sources, 50 RFI nights, 5 noise nights) **cannot be met
from PSC**. The reachable GBNCC set is about 25 RFI nights (≤ 50 rows) and 5 noise nights
(≤ 20 rows), with no pulsars, so it has no positive class. AO327 collection continues.
Changing the GBNCC targets or the analysis (for example, scoring GBNCC as an RFI/noise-only
false-positive check) is a protocol decision for the owner. It needs a dated amendment
before any evaluation.
