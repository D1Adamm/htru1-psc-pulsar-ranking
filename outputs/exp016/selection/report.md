# EXP-016 exploratory model selection: computed evidence

Status: exploratory; every row was used by EXP-009 to EXP-015; not independent validation. Code `7254fb9`; bootstrap 2000 draws, seed 15015.

Reproduction: published EXP-015 test-fold T/W/X recomputed from the frozen files, worst |diff| 0.0e+00.

## AO327 RFI (test folds, 3 assignments)

| Candidate | T | W | X | FPR@90 | PR-AUC |
|---|---|---|---|---|---|
| LR_v2 | 0.983 [0.963, 0.998] | 0.975 [0.930, 1.000] | 0.986 [0.973, 0.996] | 0.009 | 0.905 |
| hybrid_E2 | 0.994 [0.981, 1.002] | 0.988 [0.948, 1.008] | 0.998 [0.993, 1.000] | 0.004 | 0.960 |
| hybrid_area_rownorm_v1 | 0.989 [0.968, 1.002] | 0.968 [0.895, 1.012] | 0.996 [0.989, 0.999] | 0.004 | 0.946 |
| hybrid_robust_pcnn64_v1 | 0.990 [0.966, 1.004] | 0.969 [0.887, 1.014] | 0.998 [0.995, 1.000] | 0.000 | 0.963 |

| Contrast | T | W | X |
|---|---|---|---|
| LR_v2 - hybrid_E2 | -0.011 [-0.029, 0.003] | -0.013 [-0.063, 0.022] | -0.012 [-0.025, -0.000] |
| hybrid_area_rownorm_v1 - hybrid_E2 | -0.005 [-0.016, 0.001] | -0.019 [-0.065, 0.007] | -0.002 [-0.008, 0.002] |
| hybrid_robust_pcnn64_v1 - hybrid_E2 | -0.004 [-0.018, 0.004] | -0.018 [-0.066, 0.008] | 0.000 [-0.003, 0.004] |
| LR_v2 - hybrid_area_rownorm_v1 | -0.006 [-0.026, 0.010] | 0.007 [-0.039, 0.071] | -0.010 [-0.021, -0.000] |
| LR_v2 - hybrid_robust_pcnn64_v1 | -0.007 [-0.025, 0.008] | 0.006 [-0.041, 0.074] | -0.012 [-0.024, -0.002] |
| hybrid_area_rownorm_v1 - hybrid_robust_pcnn64_v1 | -0.001 [-0.009, 0.005] | -0.001 [-0.022, 0.022] | -0.002 [-0.006, 0.000] |

## GBNCC RFI (test folds, 3 assignments)

| Candidate | T | W | X | FPR@90 | PR-AUC |
|---|---|---|---|---|---|
| LR_v2 | 0.913 [0.866, 0.955] | 0.637 [0.398, 0.848] | 0.942 [0.907, 0.970] | 0.183 | 0.795 |
| hybrid_E2 | 0.916 [0.871, 0.954] | 0.831 [0.647, 0.965] | 0.941 [0.905, 0.968] | 0.164 | 0.720 |
| hybrid_area_rownorm_v1 | 0.928 [0.879, 0.965] | 0.831 [0.615, 0.968] | 0.948 [0.910, 0.977] | 0.120 | 0.713 |
| hybrid_robust_pcnn64_v1 | 0.916 [0.875, 0.950] | 0.792 [0.573, 0.950] | 0.942 [0.910, 0.965] | 0.209 | 0.673 |

| Contrast | T | W | X |
|---|---|---|---|
| LR_v2 - hybrid_E2 | -0.003 [-0.041, 0.036] | -0.193 [-0.359, -0.040] | 0.001 [-0.028, 0.031] |
| hybrid_area_rownorm_v1 - hybrid_E2 | 0.012 [-0.020, 0.047] | 0.001 [-0.073, 0.072] | 0.007 [-0.018, 0.038] |
| hybrid_robust_pcnn64_v1 - hybrid_E2 | 0.000 [-0.020, 0.021] | -0.038 [-0.157, 0.046] | 0.001 [-0.014, 0.017] |
| LR_v2 - hybrid_area_rownorm_v1 | -0.015 [-0.053, 0.024] | -0.194 [-0.360, -0.046] | -0.006 [-0.033, 0.022] |
| LR_v2 - hybrid_robust_pcnn64_v1 | -0.003 [-0.038, 0.032] | -0.155 [-0.329, -0.010] | 0.001 [-0.025, 0.025] |
| hybrid_area_rownorm_v1 - hybrid_robust_pcnn64_v1 | 0.012 [-0.020, 0.042] | 0.039 [-0.028, 0.130] | 0.007 [-0.020, 0.031] |

## EXP-012 stage-A rule applied to existing evidence (exploratory surrogate)

**development** — best T: AO327 RFI 0.987, GBNCC RFI 0.918; winner: **LR_v2**

| Candidate (preference order) | A1+A3 gate | Within 0.03 | T AO327 | T GBNCC |
|---|---|---|---|---|
| LR_v2 | pass | yes | 0.985 | 0.918 |
| hybrid_E2 | fail | yes | 0.987 | 0.899 |
| hybrid_area_rownorm_v1 | pass | yes | 0.982 | 0.909 |
| hybrid_robust_pcnn64_v1 | pass | yes | 0.983 | 0.891 |

**test_folds** — best T: AO327 RFI 0.994, GBNCC RFI 0.928; winner: **LR_v2**

| Candidate (preference order) | A1+A3 gate | Within 0.03 | T AO327 | T GBNCC |
|---|---|---|---|---|
| LR_v2 | pass | yes | 0.983 | 0.913 |
| hybrid_E2 | fail | yes | 0.994 | 0.916 |
| hybrid_area_rownorm_v1 | pass | yes | 0.989 | 0.928 |
| hybrid_robust_pcnn64_v1 | pass | yes | 0.990 | 0.916 |

## H1-like check (lower 97.5% bound of T − T_hybrid_E2 > −0.03, test folds)

| Candidate | AO327 | GBNCC | Passes |
|---|---|---|---|
| hybrid_robust_pcnn64_v1 | -0.018 | -0.020 | yes |
| hybrid_area_rownorm_v1 | -0.016 | -0.020 | yes |
| LR_v2 | -0.029 | -0.041 | no |

## Replacement screen (post hoc; see the EXP-016 record)

| Candidate | Gate dev | Gate final | H1-like | No significant W loss | Passes |
|---|---|---|---|---|---|
| hybrid_robust_pcnn64_v1 | yes | yes | yes | yes | **yes** |
| hybrid_area_rownorm_v1 | yes | yes | yes | yes | **yes** |
| LR_v2 | yes | yes | no | no | **no** |

Eligible in preference order: hybrid_area_rownorm_v1, hybrid_robust_pcnn64_v1. Selected: **hybrid_area_rownorm_v1**.

## EXP-013 edits on the final benchmark: share of ranks moving > 10 percentile points

| Edit / survey | LR_v2 | hybrid_E2 | hybrid_area_rownorm_v1 | hybrid_robust_pcnn64_v1 |
|---|---|---|---|---|
| blank_half_tvp / ao327 (not physics-neutral) | 5% | 21% | 26% | 36% |
| blank_half_tvp / gbncc (not physics-neutral) | 0% | 22% | 16% | 23% |
| fill_blank_tvp / ao327 (not physics-neutral) | 0% | 32% | 0% | 3% |
| fill_blank_tvp / gbncc (not physics-neutral) | 0% | 0% | 0% | 0% |
| fill_masked_fvp / ao327 (not physics-neutral) | 33% | 0% | 0% | 0% |
| fill_masked_fvp / gbncc (not physics-neutral) | 38% | 49% | 37% | 32% |
| freq_reverse / ao327 | 0% | 5% | 1% | 1% |
| freq_reverse / gbncc | 0% | 45% | 1% | 0% |
| phase_roll / ao327 | 0% | 11% | 5% | 2% |
| phase_roll / gbncc | 0% | 8% | 10% | 6% |

## Training dependence of the primary instance

| Candidate | Spearman a0_f0 vs 14 others, AO327 median (min) | GBNCC median (min) | T by assignment AO327 | T by assignment GBNCC |
|---|---|---|---|---|
| LR_v2 | 0.988 (0.960) | 0.976 (0.926) | 0.979 / 0.987 / 0.982 | 0.911 / 0.915 / 0.912 |
| hybrid_E2 | 0.928 (0.863) | 0.871 (0.744) | 0.990 / 0.995 / 0.997 | 0.918 / 0.914 / 0.916 |
| hybrid_area_rownorm_v1 | 0.922 (0.834) | 0.881 (0.711) | 0.984 / 0.989 / 0.994 | 0.923 / 0.938 / 0.921 |
| hybrid_robust_pcnn64_v1 | 0.930 (0.881) | 0.898 (0.746) | 0.983 / 0.993 / 0.995 | 0.916 / 0.914 / 0.917 |

LR_v2 tuned C by instance: a0_f0 100, a0_f1 0.1, a0_f2 0.1, a0_f3 100, a0_f4 10, a1_f0 100, a1_f1 100, a1_f2 0.1, a1_f3 0.1, a1_f4 100, a2_f0 100, a2_f1 0.1, a2_f2 100, a2_f3 0.01, a2_f4 10

## Computational cost (Python, CPU, 1 thread)

| Candidate | CNN params | Stacker params | Artifact bytes | Features ms (median) | Score ms median / p95 | ONNX runtime |
|---|---|---|---|---|---|---|
| LR_v2 | 0 | 38 | 2,128 | 0.74 | 0.77 / 3.47 | no |
| hybrid_E2 | 267,603 | 48 | 1,076,559 | 0.59 | 0.86 / 1.22 | yes |
| hybrid_area_rownorm_v1 | 267,603 | 48 | 1,076,541 | 0.60 | 1.56 / 4.80 | yes |
| hybrid_robust_pcnn64_v1 | 23,827 | 48 | 101,499 | 0.60 | 1.93 / 5.24 | yes |
