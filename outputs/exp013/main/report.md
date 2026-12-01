# EXP-013: injection-recovery and invariance benchmark

Protocol `experiments/exp013_injection_invariance_protocol.md` (sha256 `7cdf3fc8dd23…`). Exploratory; synthetic signals in real held-out arrays.

## Acceptance (A1 sensitivity, A2 physics ordering, A3 invariance)

| Scorer | A1 | A2 | A3 |
|---|---|---|---|
| hybrid | pass (S/N₉₀ AO327 6.5, GBNCC 6.6) | FAIL: ao327_noise_bursty, ao327_rfi_narrowband, ao327_rfi_bursty, gbncc_noise_bursty, gbncc_rfi_narrowband, gbncc_rfi_bursty | FAIL: phase_roll_ao327, freq_reverse_gbncc |
| cnn | FAIL (S/N₉₀ AO327 13.1, GBNCC > 35) | FAIL: ao327_noise_narrowband, ao327_noise_bursty, ao327_rfi_narrowband, ao327_rfi_bursty, gbncc_noise_narrowband, gbncc_noise_bursty, gbncc_rfi_bursty | FAIL: phase_roll_ao327, phase_roll_gbncc, freq_reverse_ao327, freq_reverse_gbncc |
| duty_area32 | pass (S/N₉₀ AO327 6.9, GBNCC 7.6) | FAIL: ao327_noise_narrowband, ao327_noise_bursty, ao327_rfi_narrowband, ao327_rfi_bursty, gbncc_noise_narrowband, gbncc_noise_bursty, gbncc_rfi_narrowband, gbncc_rfi_bursty | FAIL: phase_roll_ao327, phase_roll_gbncc |
| duty_native | pass (S/N₉₀ AO327 7.0, GBNCC 7.1) | FAIL: ao327_noise_narrowband, ao327_noise_bursty, ao327_rfi_narrowband, ao327_rfi_bursty, gbncc_noise_narrowband, gbncc_noise_bursty, gbncc_rfi_narrowband, gbncc_rfi_bursty | pass |

## Part I: S/N₉₀ by width (broadband, persistent)

### ao327_noise (n = 97)

| Scorer | w=0.02 | w=0.05 | w=0.1 | w=0.2 |
|---|---|---|---|---|
| hybrid | 6.7 | 6.5 | 5.7 | 7.0 |
| cnn | 17.8 | 13.1 | 11.6 | 11.2 |
| duty_area32 | 9.5 | 6.9 | 6.3 | 6.8 |
| duty_native | 6.8 | 7.0 | 6.6 | 6.9 |
| profile_snr | 15.9 | 16.4 | 16.1 | 17.2 |
| fvp_coherence | 10.3 | 7.0 | 5.0 | 4.2 |
| fvp_coverage | 10.1 | 7.0 | 4.8 | 4.3 |
| tvp_coherence | 9.3 | 6.5 | 4.6 | 3.6 |
| tvp_persistence | > 35 | > 35 | > 35 | > 35 |

| Scorer | AUC w=0.05 S/N 3 | AUC w=0.05 S/N 5 | AUC w=0.05 S/N 8 | AUC w=0.05 S/N 12 | AUC w=0.05 S/N 20 | AUC w=0.05 S/N 35 |
|---|---|---|---|---|---|---|
| hybrid | 0.63 | 0.82 | 0.98 | 1.00 | 1.00 | 1.00 |
| cnn | 0.53 | 0.60 | 0.71 | 0.89 | 0.99 | 1.00 |
| duty_area32 | 0.58 | 0.79 | 0.96 | 1.00 | 1.00 | 1.00 |
| duty_native | 0.56 | 0.76 | 0.97 | 1.00 | 1.00 | 1.00 |

| Scorer | broadband − narrowband, S/N 12 | broadband − bursty, S/N 12 |
|---|---|---|
| hybrid | +0.319 [+0.141, +0.495], 63% positive | -4.702 [-4.901, -4.420], 0% positive |
| cnn | -1.248 [-2.173, -0.610], 33% positive | -11.824 [-12.853, -11.293], 0% positive |
| duty_area32 | +0.000 [+0.000, +0.000], 34% positive | +0.000 [+0.000, +0.000], 21% positive |
| duty_native | +0.000 [+0.000, +0.000], 34% positive | +0.000 [+0.000, +0.000], 30% positive |

### ao327_rfi (n = 109)

| Scorer | w=0.02 | w=0.05 | w=0.1 | w=0.2 |
|---|---|---|---|---|
| hybrid | 24.8 | 24.7 | 23.0 | 29.4 |
| cnn | > 35 | > 35 | > 35 | > 35 |
| duty_area32 | > 35 | 28.7 | 22.6 | 28.7 |
| duty_native | 23.1 | 22.6 | 20.1 | 28.6 |
| profile_snr | > 35 | > 35 | > 35 | > 35 |
| fvp_coherence | > 35 | > 35 | > 35 | > 35 |
| fvp_coverage | > 35 | > 35 | > 35 | > 35 |
| tvp_coherence | > 35 | > 35 | > 35 | > 35 |
| tvp_persistence | > 35 | > 35 | > 35 | > 35 |

| Scorer | AUC w=0.05 S/N 3 | AUC w=0.05 S/N 5 | AUC w=0.05 S/N 8 | AUC w=0.05 S/N 12 | AUC w=0.05 S/N 20 | AUC w=0.05 S/N 35 |
|---|---|---|---|---|---|---|
| hybrid | 0.54 | 0.60 | 0.64 | 0.73 | 0.86 | 0.99 |
| cnn | 0.52 | 0.53 | 0.54 | 0.59 | 0.69 | 0.87 |
| duty_area32 | 0.52 | 0.59 | 0.62 | 0.69 | 0.84 | 0.94 |
| duty_native | 0.53 | 0.61 | 0.64 | 0.73 | 0.88 | 0.99 |

| Scorer | broadband − narrowband, S/N 12 | broadband − bursty, S/N 12 |
|---|---|---|
| hybrid | -1.258 [-1.603, -0.648], 29% positive | -1.819 [-2.446, -1.368], 18% positive |
| cnn | -4.602 [-5.944, -4.013], 12% positive | -0.458 [-0.768, +0.505], 44% positive |
| duty_area32 | +0.000 [+0.000, +0.000], 39% positive | +0.000 [+0.000, +0.000], 35% positive |
| duty_native | +0.005 [-0.005, +0.010], 51% positive | +0.000 [-0.010, +0.005], 44% positive |

### gbncc_noise (n = 85)

| Scorer | w=0.02 | w=0.05 | w=0.1 | w=0.2 |
|---|---|---|---|---|
| hybrid | 7.0 | 6.6 | 6.5 | 8.0 |
| cnn | > 35 | > 35 | > 35 | > 35 |
| duty_area32 | 10.3 | 7.6 | 8.1 | 11.4 |
| duty_native | 6.9 | 7.1 | 7.3 | 9.4 |
| profile_snr | 15.9 | 15.8 | 16.2 | 17.0 |
| fvp_coherence | 9.8 | 6.5 | 4.9 | 4.2 |
| fvp_coverage | 7.7 | 5.7 | 4.2 | 3.0 |
| tvp_coherence | 12.6 | 7.4 | 5.6 | 4.8 |
| tvp_persistence | 11.6 | 7.5 | 6.3 | 5.7 |

| Scorer | AUC w=0.05 S/N 3 | AUC w=0.05 S/N 5 | AUC w=0.05 S/N 8 | AUC w=0.05 S/N 12 | AUC w=0.05 S/N 20 | AUC w=0.05 S/N 35 |
|---|---|---|---|---|---|---|
| hybrid | 0.73 | 0.83 | 0.97 | 1.00 | 1.00 | 1.00 |
| cnn | 0.51 | 0.51 | 0.58 | 0.68 | 0.83 | 0.86 |
| duty_area32 | 0.64 | 0.75 | 0.92 | 0.99 | 1.00 | 1.00 |
| duty_native | 0.63 | 0.77 | 0.96 | 1.00 | 1.00 | 1.00 |

| Scorer | broadband − narrowband, S/N 12 | broadband − bursty, S/N 12 |
|---|---|---|
| hybrid | +0.482 [+0.329, +0.834], 74% positive | -1.887 [-2.122, -1.668], 6% positive |
| cnn | +0.568 [-0.045, +1.047], 60% positive | -2.999 [-3.367, -2.309], 4% positive |
| duty_area32 | +0.000 [+0.000, +0.000], 26% positive | +0.000 [+0.000, +0.000], 20% positive |
| duty_native | +0.000 [+0.000, +0.000], 34% positive | +0.000 [+0.000, +0.005], 44% positive |

### gbncc_rfi (n = 79)

| Scorer | w=0.02 | w=0.05 | w=0.1 | w=0.2 |
|---|---|---|---|---|
| hybrid | 31.2 | 32.6 | > 35 | > 35 |
| cnn | > 35 | > 35 | > 35 | > 35 |
| duty_area32 | 33.2 | 28.4 | 28.5 | > 35 |
| duty_native | 19.9 | 25.7 | 30.4 | > 35 |
| profile_snr | > 35 | > 35 | > 35 | > 35 |
| fvp_coherence | > 35 | > 35 | > 35 | > 35 |
| fvp_coverage | > 35 | > 35 | > 35 | > 35 |
| tvp_coherence | > 35 | 33.3 | 21.3 | 18.8 |
| tvp_persistence | > 35 | > 35 | > 35 | > 35 |

| Scorer | AUC w=0.05 S/N 3 | AUC w=0.05 S/N 5 | AUC w=0.05 S/N 8 | AUC w=0.05 S/N 12 | AUC w=0.05 S/N 20 | AUC w=0.05 S/N 35 |
|---|---|---|---|---|---|---|
| hybrid | 0.50 | 0.50 | 0.57 | 0.59 | 0.78 | 0.92 |
| cnn | 0.50 | 0.51 | 0.50 | 0.51 | 0.54 | 0.58 |
| duty_area32 | 0.50 | 0.49 | 0.59 | 0.62 | 0.82 | 0.96 |
| duty_native | 0.51 | 0.51 | 0.58 | 0.62 | 0.85 | 0.98 |

| Scorer | broadband − narrowband, S/N 12 | broadband − bursty, S/N 12 |
|---|---|---|
| hybrid | -0.266 [-0.697, +0.214], 46% positive | -1.192 [-1.735, -0.799], 27% positive |
| cnn | +0.226 [+0.058, +0.525], 63% positive | -1.298 [-1.878, -0.450], 30% positive |
| duty_area32 | +0.000 [-0.031, +0.000], 29% positive | +0.000 [+0.000, +0.031], 41% positive |
| duty_native | -0.020 [-0.040, +0.000], 33% positive | +0.000 [-0.020, +0.020], 42% positive |

## Part II: percentile-rank shift under edits

| Edit | Survey | Scorer | n | median abs shift | > 10 points | mean shift (pulsar / RFI / noise) |
|---|---|---|---|---|---|---|
| phase_roll | ao327 | hybrid | 297 | 2.2 | 11% | -0.8 / +2.2 / +1.4 |
| phase_roll | ao327 | cnn | 297 | 4.5 | 24% | -1.4 / +4.9 / +1.2 |
| phase_roll | ao327 | duty_area32 | 297 | 1.7 | 12% | -0.1 / -0.5 / +2.3 |
| phase_roll | ao327 | duty_native | 297 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| phase_roll | gbncc | hybrid | 224 | 2.5 | 8% | -0.1 / -0.5 / -0.5 |
| phase_roll | gbncc | cnn | 224 | 3.8 | 19% | +0.1 / -0.1 / +0.4 |
| phase_roll | gbncc | duty_area32 | 224 | 4.2 | 22% | -0.5 / -1.8 / -1.4 |
| phase_roll | gbncc | duty_native | 224 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| freq_reverse | ao327 | hybrid | 297 | 1.9 | 5% | -0.9 / +3.4 / +3.1 |
| freq_reverse | ao327 | cnn | 297 | 5.2 | 29% | -2.1 / +7.3 / +9.3 |
| freq_reverse | ao327 | duty_area32 | 297 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| freq_reverse | ao327 | duty_native | 297 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| freq_reverse | gbncc | hybrid | 224 | 8.7 | 45% | -7.2 / +5.6 / -11.3 |
| freq_reverse | gbncc | cnn | 224 | 34.2 | 86% | -43.2 / +16.7 / -34.2 |
| freq_reverse | gbncc | duty_area32 | 224 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| freq_reverse | gbncc | duty_native | 224 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| fill_blank_tvp (artifact) | ao327 | hybrid | 105 | 6.2 | 32% | +2.2 / +8.1 / +2.0 |
| fill_blank_tvp (artifact) | ao327 | cnn | 105 | 18.0 | 65% | +0.8 / +20.3 / +10.8 |
| fill_blank_tvp (artifact) | ao327 | duty_area32 | 105 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| fill_blank_tvp (artifact) | ao327 | duty_native | 105 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| fill_blank_tvp (artifact) | gbncc | hybrid | 3 | 1.6 | 0% | +1.6 / — / — |
| fill_blank_tvp (artifact) | gbncc | cnn | 3 | 2.5 | 0% | -1.6 / — / — |
| fill_blank_tvp (artifact) | gbncc | duty_area32 | 3 | 0.0 | 0% | +0.0 / — / — |
| fill_blank_tvp (artifact) | gbncc | duty_native | 3 | 0.0 | 0% | +0.0 / — / — |
| blank_half_tvp (artifact) | ao327 | hybrid | 297 | 3.2 | 21% | +2.8 / -0.4 / +6.2 |
| blank_half_tvp (artifact) | ao327 | cnn | 297 | 5.6 | 38% | +1.0 / -3.9 / +14.7 |
| blank_half_tvp (artifact) | ao327 | duty_area32 | 297 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| blank_half_tvp (artifact) | ao327 | duty_native | 297 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| blank_half_tvp (artifact) | gbncc | hybrid | 224 | 4.2 | 22% | -1.0 / -4.9 / -6.9 |
| blank_half_tvp (artifact) | gbncc | cnn | 224 | 15.0 | 59% | -14.7 / -13.8 / -21.8 |
| blank_half_tvp (artifact) | gbncc | duty_area32 | 224 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| blank_half_tvp (artifact) | gbncc | duty_native | 224 | 0.0 | 0% | +0.0 / +0.0 / +0.0 |
| fill_masked_fvp (artifact) | ao327 | hybrid | 3 | 3.2 | 0% | — / -0.3 / — |
| fill_masked_fvp (artifact) | ao327 | cnn | 3 | 1.9 | 0% | — / -2.4 / — |
| fill_masked_fvp (artifact) | ao327 | duty_area32 | 3 | 7.6 | 0% | — / +1.4 / — |
| fill_masked_fvp (artifact) | ao327 | duty_native | 3 | 3.4 | 0% | — / +1.9 / — |
| fill_masked_fvp (artifact) | gbncc | hybrid | 224 | 9.4 | 49% | -4.3 / +11.5 / +2.7 |
| fill_masked_fvp (artifact) | gbncc | cnn | 224 | 11.8 | 59% | +9.5 / +39.0 / +9.1 |
| fill_masked_fvp (artifact) | gbncc | duty_area32 | 224 | 7.0 | 44% | -9.5 / +0.9 / -1.6 |
| fill_masked_fvp (artifact) | gbncc | duty_native | 224 | 6.7 | 39% | -10.2 / -0.9 / -1.6 |
