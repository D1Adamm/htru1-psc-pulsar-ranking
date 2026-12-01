# EXP-015 Track C: data quality

## Artifact-only forest (no pulse features), test folds

- AO327 RFI: T = 0.996 [0.986, 1.000]
- GBNCC RFI: T = 0.988 [0.963, 1.000]

## Class-linked artifacts (mean)

| survey/class | blank_fvp_frac | blank_tvp_frac | alternating_blank_tvp | edge_peak | ramp | bandpass_unevenness | hot_row_ratio |
|---|---|---|---|---|---|---|---|
| ao327_known_pulsar | 0.01 | 0.00 | 0.00 | 0.06 | 0.18 | 0.44 | 2.93 |
| ao327_rfi | 0.00 | 0.44 | 0.25 | 0.30 | 0.50 | 0.25 | 1.81 |
| ao327_noise | 0.00 | 0.01 | 0.00 | 0.09 | 0.20 | 0.40 | 2.02 |
| gbncc_known_pulsar | 0.20 | 0.01 | 0.00 | 0.08 | 0.17 | 0.76 | 3.25 |
| gbncc_rfi | 0.19 | 0.00 | 0.00 | 0.12 | 0.24 | 0.84 | 3.68 |
| gbncc_noise | 0.20 | 0.00 | 0.00 | 0.08 | 0.22 | 0.79 | 3.35 |

## RFI diversity

- ao327: 548 rows, 86 nights, 15 period families, effective 7.5, largest family 25%
- gbncc: 398 rows, 69 nights, 12 period families, effective 7.2, largest family 32%

## Rows vs independent units

- ao327_known_pulsar: 500 rows, 42 units
- ao327_rfi: 548 rows, 86 units
- ao327_noise: 500 rows, 5 units
- gbncc_known_pulsar: 300 rows, 62 units
- gbncc_rfi: 398 rows, 69 units
- gbncc_noise: 500 rows, 19 units

## Labels

- Label-uncertain rows: 9; fundamental pulsar rows: 242; weak known-pulsar rows (profile S/N < 5): {'ao327': 17, 'gbncc': 18}
- ATNF match classes: {'D': 33, 'A': 479, 'B1': 153, 'B2': 62, 'B3': 7, 'C1': 21, 'C2': 45}
- Grader counts (capped at 5): {'ao327_known_pulsar': {2: 43, 1: 448, 3: 9}, 'ao327_rfi': {1: 509, 2: 33, 3: 4, 4: 2}, 'ao327_noise': {5: 147, 4: 156, 3: 192, 2: 5}, 'gbncc_known_pulsar': {1: 259, 5: 11, 2: 20, 3: 7, 4: 3}, 'gbncc_rfi': {5: 10, 4: 6, 1: 291, 3: 13, 2: 78}, 'gbncc_noise': {5: 263, 3: 48, 4: 4, 2: 185}}

## Data requirements (typical-AUC 95% half-width vs sources; duty_native as fixed scorer)

- AO327 RFI: {10: 0.026562531045129435, 20: 0.01910003328592026, 40: 0.04365634798663252, 42: 0.04128115364065447}; about 319 sources for a half-width of 0.015 (to resolve ~0.03 differences)
- GBNCC RFI: {10: 0.07842357867387681, 20: 0.07637230696895946, 40: 0.07238049584021347, 62: 0.05906476847777187}; about 962 sources for a half-width of 0.015 (to resolve ~0.03 differences)
