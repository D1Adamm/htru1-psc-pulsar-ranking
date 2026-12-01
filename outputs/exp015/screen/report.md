# EXP-015 Track A screening (assignment 0; development data only)

Base dev T: AO327 0.973, GBNCC 0.892. Eligible = within 0.02 of base in both surveys.

## Ranking and selection

| Rank | Name | dev T AO327 | dev T GBNCC | eligible | S/N₉₀ (AO327 / GBNCC) | A1 | A3 (roll AO / roll GB / rev AO / rev GB) | B bursty (median AO / GB) | criteria |
|---|---|---|---|---|---|---|---|---|---|
| 1 | robust_pcnn64 **(selected)** | 0.987 | 0.891 | yes | 7.6 / 33.4 | fail | pass (2% / 0% / 8% / 9%) | fail (-2.59 / -2.44) | 1/3 |
| 2 | area_rownorm **(selected)** | 0.983 | 0.930 | yes | 7.6 / > 35 | fail | fail (22% / 19% / 20% / 31%) | fail (+1.22 / -0.77) | 0/3 |
| 3 | res64 **(selected)** | 0.985 | 0.916 | yes | 14.9 / > 35 | fail | fail (7% / 21% / 14% / 55%) | fail (-19.90 / -7.17) | 0/3 |
| 4 | area | 0.987 | 0.910 | yes | 11.5 / 28.5 | fail | fail (10% / 23% / 17% / 75%) | fail (-11.00 / -3.31) | 0/3 |
| 5 | robust | 0.986 | 0.908 | yes | 7.6 / 27.3 | fail | fail (16% / 7% / 7% / 6%) | fail (-0.19 / -1.15) | 0/3 |
| 6 | aug_phase | 0.980 | 0.913 | yes | 16.3 / > 35 | fail | fail (10% / 13% / 34% / 77%) | fail (-10.67 / -3.78) | 0/3 |
| 7 | robust_pcnn | 0.981 | 0.895 | yes | 6.9 / 15.2 | fail | fail (8% / 4% / 10% / 15%) | fail (-2.43 / -1.76) | 0/3 |
| 8 | pcnn | 0.986 | 0.875 | yes | 10.7 / 16.6 | fail | fail (10% / 17% / 22% / 53%) | fail (-4.09 / -1.74) | 0/3 |
| 9 | maskch | 0.981 | 0.880 | yes | 18.0 / > 35 | fail | fail (10% / 19% / 0% / 75%) | fail (+1.21 / -0.93) | 0/3 |
| 10 | aug_all | 0.977 | 0.877 | yes | 15.0 / 18.8 | fail | fail (12% / 16% / 10% / 11%) | fail (-4.90 / -2.48) | 0/3 |
| 11 | aug_mask | 0.972 | 0.875 | yes | 11.8 / > 35 | fail | fail (31% / 36% / 24% / 43%) | fail (-5.51 / -2.51) | 0/3 |
| 12 | robust_pcnn_mask | 0.987 | 0.762 | no | 5.0 / 2.7 | pass | fail (12% / 21% / 7% / 18%) | fail (-0.51 / -0.37) | 1/3 |
| 13 | aug_freq | 0.988 | 0.832 | no | 15.4 / 26.8 | fail | fail (24% / 33% / 10% / 15%) | fail (-12.71 / -4.30) | 0/3 |
| 14 | rownorm | 0.973 | 0.827 | no | 7.2 / 15.1 | fail | fail (24% / 29% / 13% / 26%) | fail (+0.18 / -1.16) | 0/3 |

Base (EXP-009 E2): S/N₉₀ 15.7 / 34.4, A1 fail, A3 fail (21% / 23% / 31% / 78%), B fail (-12.21 / -3.94)

Seconds per run (mean of 5): area 51, rownorm 52, area_rownorm 52, maskch 52, aug_phase 52, aug_freq 52, aug_mask 53, aug_all 54, res64 131, pcnn 68, robust 54, robust_pcnn 70, robust_pcnn64 164, robust_pcnn_mask 69

