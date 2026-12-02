# EXP-012 planning: design tiers

Code commit `4b2ba38`; derived from `report.json` (sha256 `a032aa473285…`). Margin 0.03, floor 0.85, one-sided α 0.025; A gets one third of the units.
Scenario **GBNCC-like**: precision fitted to the current GBNCC plasmode (max relative fit error diff_e2 5%, T 13%, diff_duty 4%). Scenario **harder**: Hanley–McNeil at T = 0.90, ρ vs hybrid_E2 0.77, ρ vs duty 0.62.

## Minimum

| | GBNCC | AO327 |
|---|---|---|
| pulsar sources (A / B) | 225 (75 / 150) | 150 (50 / 100) |
| RFI nights (A / B) | 225 (75 / 150) | 225 (75 / 150) |
| noise nights | 20 | 20 |
| natural sample rows (EXP-012N) | 0 | 0 |
| meets G5 for two stages | yes | yes |
| stage A resolution (SD of paired diff, GBNCC-like) | 0.0149 | 0.0171 |
| **two-stage, set B, gbncc_like**: H1 (Δ=0 / −0.01) | 0.81 / 0.47 | 0.70 / 0.38 |
| … H3 (T=0.90 / 0.92) | 0.85 / 0.99 | 0.70 / 0.94 |
| … H4 (gain 0.03 / 0.05) | 0.43 / 0.84 | 0.33 / 0.72 |
| **two-stage, set B, harder**: H1 (Δ=0 / −0.01) | 0.67 / 0.36 | 0.53 / 0.27 |
| … H3 (T=0.90 / 0.92) | 0.77 / 0.99 | 0.62 / 0.94 |
| … H4 (gain 0.03 / 0.05) | 0.41 / 0.79 | 0.31 / 0.64 |
| … H2 (true rate 0.05 / 0.08; 313 / 263 units) | 1.00 / 0.91 | 1.00 / 0.89 |
| **single-stage fallback, Holm, gbncc_like**: H1 (Δ=0 / −0.01) | 0.86 / 0.47 | 0.74 / 0.35 |
| … H3 (T=0.90 / 0.92) | 0.95 / 1.00 | 0.86 / 0.99 |
| … H4 (gain 0.03 / 0.05) | 0.59 / 0.95 | 0.46 / 0.87 |
| **single-stage fallback, Holm, harder**: H1 (Δ=0 / −0.01) | 0.71 / 0.34 | 0.53 / 0.23 |
| … H3 (T=0.90 / 0.92) | 0.91 / 1.00 | 0.80 / 0.99 |
| … H4 (gain 0.03 / 0.05) | 0.57 / 0.92 | 0.43 / 0.81 |
| … H2 (true rate 0.05 / 0.08; 470 / 395 units) | 1.00 / 0.95 | 1.00 / 0.93 |

Both surveys must pass. Joint two-stage power, H1 at Δ = 0: GBNCC-like 0.56, harder 0.35; H3 at T = 0.92: 0.92 / 0.93.

**Effort:** 2,861 labelled rows (pulsar 1,078, RFI 1,552, noise 230, natural 0); about **43 expert-hours** (natural sample 0); at most 3,655 plots fetched, about 1.3 GB local.

**Supports:**

- A confirmatory result is valid wherever a hypothesis passes: low power raises the chance of an inconclusive result, not of a false claim.
- H2 (artifact robustness) and H3 (useful, T > 0.85) are adequately powered in both surveys if the true T is about 0.92.
- H1 (non-inferior to the deployed model within 0.03) has power 0.5-0.8 per survey and 0.35-0.56 for both together, so failing it is weak evidence, not evidence of inferiority.
- H4 (beats duty cycle) is powered for GBNCC only if the true gain is about 0.05 or more; AO327 is underpowered.
- Noise results span 20 nights per survey, so they are no longer single-night, but remain imprecise.
- Supports: 'the selected model met (or did not meet) these pre-specified criteria on independent data.' Does not support a ranking of the four candidates.

## Recommended

| | GBNCC | AO327 |
|---|---|---|
| pulsar sources (A / B) | 300 (100 / 200) | 200 (67 / 133) |
| RFI nights (A / B) | 400 (133 / 267) | 300 (100 / 200) |
| noise nights | 40 | 40 |
| natural sample rows (EXP-012N) | 400 | 400 |
| meets G5 for two stages | yes | yes |
| stage A resolution (SD of paired diff, GBNCC-like) | 0.0123 | 0.0148 |
| **two-stage, set B, gbncc_like**: H1 (Δ=0 / −0.01) | 0.93 / 0.63 | 0.81 / 0.48 |
| … H3 (T=0.90 / 0.92) | 0.94 / 1.00 | 0.82 / 0.98 |
| … H4 (gain 0.03 / 0.05) | 0.57 / 0.94 | 0.42 / 0.83 |
| **two-stage, set B, harder**: H1 (Δ=0 / −0.01) | 0.81 / 0.48 | 0.65 / 0.34 |
| … H3 (T=0.90 / 0.92) | 0.89 / 1.00 | 0.75 / 0.98 |
| … H4 (gain 0.03 / 0.05) | 0.54 / 0.90 | 0.39 / 0.77 |
| … H2 (true rate 0.05 / 0.08; 494 / 360 units) | 1.00 / 0.95 | 1.00 / 0.93 |
| **single-stage fallback, Holm, gbncc_like**: H1 (Δ=0 / −0.01) | 0.97 / 0.66 | 0.87 / 0.48 |
| … H3 (T=0.90 / 0.92) | 0.99 / 1.00 | 0.94 / 1.00 |
| … H4 (gain 0.03 / 0.05) | 0.74 / 0.99 | 0.58 / 0.95 |
| **single-stage fallback, Holm, harder**: H1 (Δ=0 / −0.01) | 0.86 / 0.47 | 0.68 / 0.31 |
| … H3 (T=0.90 / 0.92) | 0.97 / 1.00 | 0.90 / 1.00 |
| … H4 (gain 0.03 / 0.05) | 0.71 / 0.98 | 0.54 / 0.91 |
| … H2 (true rate 0.05 / 0.08; 740 / 540 units) | 1.00 / 0.98 | 1.00 / 0.96 |

Both surveys must pass. Joint two-stage power, H1 at Δ = 0: GBNCC-like 0.76, harder 0.53; H3 at T = 0.92: 0.98 / 0.98.

**Effort:** 5,112 labelled rows (pulsar 1,438, RFI 2,415, noise 460, natural 800); about **76 expert-hours** (natural sample 12); at most 6,360 plots fetched, about 2.26 GB local.

**Supports:**

- Everything the minimum supports. H1 power is 0.81-0.93 for GBNCC and 0.65-0.81 for AO327; both together 0.53-0.76.
- An H1 failure in GBNCC is informative; in AO327 on harder data it is only weakly informative.
- Noise results across 40 nights per survey are no longer provisional.
- A natural-distribution sample (EXP-012N) gives descriptive estimates of what reviewers see in practice.
- Supports a switch decision (H1 and H2 pass in both surveys) and a usefulness claim (H3).

## Ideal

| | GBNCC | AO327 |
|---|---|---|
| pulsar sources (A / B) | 450 (150 / 300) | 250 (83 / 167) |
| RFI nights (A / B) | 600 (200 / 400) | 450 (150 / 300) |
| noise nights | 80 | 80 |
| natural sample rows (EXP-012N) | 800 | 800 |
| meets G5 for two stages | yes | yes |
| stage A resolution (SD of paired diff, GBNCC-like) | 0.0101 | 0.0130 |
| **two-stage, set B, gbncc_like**: H1 (Δ=0 / −0.01) | 0.99 / 0.80 | 0.91 / 0.59 |
| … H3 (T=0.90 / 0.92) | 0.99 / 1.00 | 0.90 / 0.99 |
| … H4 (gain 0.03 / 0.05) | 0.74 / 0.99 | 0.52 / 0.91 |
| **two-stage, set B, harder**: H1 (Δ=0 / −0.01) | 0.94 / 0.64 | 0.75 / 0.42 |
| … H3 (T=0.90 / 0.92) | 0.97 / 1.00 | 0.84 / 1.00 |
| … H4 (gain 0.03 / 0.05) | 0.71 / 0.98 | 0.48 / 0.86 |
| … H2 (true rate 0.05 / 0.08; 753 / 520 units) | 1.00 / 0.98 | 1.00 / 0.96 |
| **single-stage fallback, Holm, gbncc_like**: H1 (Δ=0 / −0.01) | 1.00 / 0.85 | 0.95 / 0.61 |
| … H3 (T=0.90 / 0.92) | 1.00 / 1.00 | 0.98 / 1.00 |
| … H4 (gain 0.03 / 0.05) | 0.89 / 1.00 | 0.69 / 0.98 |
| **single-stage fallback, Holm, harder**: H1 (Δ=0 / −0.01) | 0.97 / 0.68 | 0.80 / 0.41 |
| … H3 (T=0.90 / 0.92) | 1.00 / 1.00 | 0.95 / 1.00 |
| … H4 (gain 0.03 / 0.05) | 0.87 / 1.00 | 0.65 / 0.96 |
| … H2 (true rate 0.05 / 0.08; 1130 / 780 units) | 1.00 / 0.99 | 1.00 / 0.98 |

Both surveys must pass. Joint two-stage power, H1 at Δ = 0: GBNCC-like 0.89, harder 0.71; H3 at T = 0.92: 0.99 / 1.00.

**Effort:** 8,155 labelled rows (pulsar 2,012, RFI 3,622, noise 920, natural 1,600); about **119 expert-hours** (natural sample 25); at most 10,070 plots fetched, about 3.58 GB local.

**Supports:**

- Everything the recommended design supports. H1 power is 0.94-0.99 for GBNCC and 0.75-0.91 for AO327; both together 0.71-0.89.
- H1 at a true loss of 0.01 is powered only for GBNCC at GBNCC-like difficulty (0.80).
- Stratified estimates (S/N band, MSP vs normal, masking stratum) become precise enough to read, though they stay descriptive.
- A larger natural sample makes precision-at-budget estimates usable for reviewer guidance.
- AO327 at 250 sources exceeds the bright ATNF ceiling (209) and is possible only if PSC holds plots of fainter or unknown-flux pulsars.

## Below the minimum

- Descriptive estimates only, with wide intervals. No confirmatory claim and no evidence for switching models.
- Can still reveal a gross failure on new data (for example T well below 0.85, or a large artifact shift).

## Never supported at any size

- Ranking the four candidates at differences of about 0.01 (no feasible size resolves it).
- Calibrated probabilities.
- Claims beyond AO327 and GBNCC, or about new-pulsar discovery rates.
