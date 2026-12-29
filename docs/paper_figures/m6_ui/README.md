# Pulsar Assistant side panel: paper figures (2026-12-15)

Rendered from the merged Milestone 6 panel (commit 4af3f95) with the repo's preview
server, on the committed SYNTHETIC fixtures (tests/fixtures/features_v1.json). No PSC
candidate plots. The held-out priority ruler uses a synthetic stand-in reference
(same generator as design/prototypes/shared/data.js), so no PSC-derived value appears.
Scores are the deployed model (hybrid_area_rownorm_v1) run on those synthetic plots.

360 CSS px wide at 3x = 1080 px, tagged 300 dpi: 3.6 in at 300 dpi, so it fits one
ACM column (3.33 in) without upscaling. Plot labels SYN-10xx are synthetic.

| File | Shows |
|---|---|
| overview-light/dark.png | Overview: assessment, review-priority ruler, key measurements |
| overview-top-light/dark.png | Same, cropped to the header and assessment block |
| signals-light/dark.png | Signals: linked profile, FvP (masked channels tinted), TvP, DM curve |
| details-light/dark.png | Details: score and held-out reference open |
| withheld-light.png | Out-of-band candidate (720-920 MHz): score withheld |
| caution-light.png | Bursty signal: candidate-specific caution |

Suggested caption note: "Synthetic test candidates; held-out comparison values are
synthetic stand-ins."
