# T3_ranking_workload

Protocol P3: EXP-009 source-identity folds, 3 assignments x 5 folds, out-of-fold; 2,746 reused rows. A source counts as found at its best-scored detection; ties broken at random; mean of 3 assignments. 'Share of negatives read' is prevalence-free (an FPR); precision@k depends on this sample's artificial class mix and does not transfer to PSC. Exploratory (audit A02.5).

| population | method | share of negatives read: 80% sources | 90% | 95% | 100% | precision in top-k rows (k = pulsar rows) | pulsar sources | negative rows |
|---|---|---|---|---|---|---|---|---|
| AO327 RFI | HTRU1 CNN, no adaptation | 0.748 | 0.965 | 0.965 | 0.995 | 0.680 | 42 | 548 |
| AO327 RFI | CNN E1 (HTRU1 init) | 0.007 | 0.015 | 0.029 | 0.625 | 0.973 | 42 | 548 |
| AO327 RFI | CNN E2 (random init) | 0.006 | 0.027 | 0.077 | 0.415 | 0.963 | 42 | 548 |
| AO327 RFI | CNN E3 | 0.067 | 0.182 | 0.232 | 0.338 | 0.905 | 42 | 548 |
| AO327 RFI | C1 row-shuffled control | 0.012 | 0.028 | 0.049 | 0.508 | 0.964 | 42 | 548 |
| AO327 RFI | duty cycle, 32-bin CNN input | 0.000 | 0.002 | 0.095 | 0.760 | 0.923 | 42 | 548 |
| AO327 RFI | duty cycle, native | 0.000 | 0.000 | 0.000 | 0.782 | 0.944 | 42 | 548 |
| AO327 RFI | features: duty forest | 0.001 | 0.001 | 0.090 | 0.545 | 0.904 | 42 | 548 |
| AO327 RFI | features: duty + DM-curve peak (DM proxy) | 0.000 | 0.000 | 0.102 | 0.720 | 0.940 | 42 | 548 |
| AO327 RFI | features: LR_v2 | 0.004 | 0.009 | 0.054 | 0.304 | 0.898 | 42 | 548 |
| AO327 RFI | hybrid_E2 (rollback) | 0.001 | 0.004 | 0.013 | 0.145 | 0.970 | 42 | 548 |
| AO327 RFI | hybrid_area_rownorm_v1 (deployed) | 0.001 | 0.004 | 0.010 | 0.212 | 0.941 | 42 | 548 |
| AO327 RFI | hybrid_robust_pcnn64_v1 | 0.000 | 0.000 | 0.006 | 0.240 | 0.951 | 42 | 548 |
| AO327 RFI | PRESTO sigma alone | 0.980 | 0.985 | 0.992 | 0.993 | 0.370 | 42 | 548 |
| AO327 RFI | metadata: sigma + chi2 | 0.076 | 0.130 | 0.240 | 0.755 | 0.621 | 42 | 548 |
| AO327 RFI | metadata: period + DM | 0.001 | 0.005 | 0.013 | 0.228 | 0.987 | 42 | 548 |
| AO327 RFI | metadata: all | 0.000 | 0.000 | 0.002 | 0.385 | 0.994 | 42 | 548 |
| AO327 RFI | metadata: array shape + acquisition | 0.029 | 0.073 | 0.084 | 0.830 | 0.908 | 42 | 548 |
| GBNCC RFI | HTRU1 CNN, no adaptation | 0.839 | 0.950 | 0.960 | 0.987 | 0.417 | 62 | 398 |
| GBNCC RFI | CNN E1 (HTRU1 init) | 0.146 | 0.260 | 0.369 | 0.877 | 0.797 | 62 | 398 |
| GBNCC RFI | CNN E2 (random init) | 0.153 | 0.226 | 0.328 | 0.729 | 0.784 | 62 | 398 |
| GBNCC RFI | CNN E3 | 0.208 | 0.286 | 0.390 | 0.937 | 0.697 | 62 | 398 |
| GBNCC RFI | C1 row-shuffled control | 0.070 | 0.159 | 0.265 | 0.809 | 0.804 | 62 | 398 |
| GBNCC RFI | duty cycle, 32-bin CNN input | 0.255 | 0.457 | 0.624 | 0.967 | 0.693 | 62 | 398 |
| GBNCC RFI | duty cycle, native | 0.152 | 0.325 | 0.470 | 0.990 | 0.741 | 62 | 398 |
| GBNCC RFI | features: duty forest | 0.255 | 0.677 | 0.776 | 0.946 | 0.700 | 62 | 398 |
| GBNCC RFI | features: duty + DM-curve peak (DM proxy) | 0.085 | 0.243 | 0.437 | 0.906 | 0.877 | 62 | 398 |
| GBNCC RFI | features: LR_v2 | 0.073 | 0.183 | 0.334 | 0.873 | 0.787 | 62 | 398 |
| GBNCC RFI | hybrid_E2 (rollback) | 0.075 | 0.164 | 0.366 | 0.644 | 0.831 | 62 | 398 |
| GBNCC RFI | hybrid_area_rownorm_v1 (deployed) | 0.064 | 0.120 | 0.259 | 0.652 | 0.844 | 62 | 398 |
| GBNCC RFI | hybrid_robust_pcnn64_v1 | 0.070 | 0.209 | 0.324 | 0.637 | 0.822 | 62 | 398 |
| GBNCC RFI | PRESTO sigma alone | 0.940 | 0.995 | 1.000 | 1.000 | 0.383 | 62 | 398 |
| GBNCC RFI | metadata: sigma + chi2 | 0.044 | 0.218 | 0.714 | 1.000 | 0.743 | 62 | 398 |
| GBNCC RFI | metadata: period + DM | 0.000 | 0.000 | 0.001 | 0.393 | 0.974 | 62 | 398 |
| GBNCC RFI | metadata: all | 0.000 | 0.000 | 0.000 | 0.458 | 0.991 | 62 | 398 |
| GBNCC RFI | metadata: array shape + acquisition | 0.000 | 0.000 | 0.000 | 0.006 | 0.932 | 62 | 398 |
| AO327 all negatives | HTRU1 CNN, no adaptation | 0.404 | 0.894 | 0.898 | 0.996 | 0.680 | 42 | 1048 |
| AO327 all negatives | CNN E1 (HTRU1 init) | 0.005 | 0.018 | 0.059 | 0.801 | 0.958 | 42 | 1048 |
| AO327 all negatives | CNN E2 (random init) | 0.004 | 0.036 | 0.162 | 0.605 | 0.945 | 42 | 1048 |
| AO327 all negatives | CNN E3 | 0.048 | 0.198 | 0.298 | 0.527 | 0.893 | 42 | 1048 |
| AO327 all negatives | C1 row-shuffled control | 0.015 | 0.082 | 0.156 | 0.733 | 0.939 | 42 | 1048 |
| AO327 all negatives | duty cycle, 32-bin CNN input | 0.000 | 0.002 | 0.127 | 0.703 | 0.887 | 42 | 1048 |
| AO327 all negatives | duty cycle, native | 0.000 | 0.000 | 0.000 | 0.736 | 0.920 | 42 | 1048 |
| AO327 all negatives | features: duty forest | 0.001 | 0.002 | 0.102 | 0.542 | 0.866 | 42 | 1048 |
| AO327 all negatives | features: duty + DM-curve peak (DM proxy) | 0.001 | 0.010 | 0.260 | 0.848 | 0.878 | 42 | 1048 |
| AO327 all negatives | features: LR_v2 | 0.002 | 0.004 | 0.028 | 0.215 | 0.898 | 42 | 1048 |
| AO327 all negatives | hybrid_E2 (rollback) | 0.001 | 0.003 | 0.017 | 0.311 | 0.953 | 42 | 1048 |
| AO327 all negatives | hybrid_area_rownorm_v1 (deployed) | 0.000 | 0.002 | 0.006 | 0.291 | 0.934 | 42 | 1048 |
| AO327 all negatives | hybrid_robust_pcnn64_v1 | 0.000 | 0.000 | 0.006 | 0.432 | 0.938 | 42 | 1048 |
| AO327 all negatives | PRESTO sigma alone | 0.512 | 0.515 | 0.519 | 0.520 | 0.370 | 42 | 1048 |
| AO327 all negatives | metadata: sigma + chi2 | 0.040 | 0.069 | 0.127 | 0.412 | 0.619 | 42 | 1048 |
| AO327 all negatives | metadata: period + DM | 0.001 | 0.008 | 0.015 | 0.224 | 0.971 | 42 | 1048 |
| AO327 all negatives | metadata: all | 0.000 | 0.000 | 0.001 | 0.317 | 0.994 | 42 | 1048 |
| AO327 all negatives | metadata: array shape + acquisition | 0.023 | 0.046 | 0.051 | 0.580 | 0.895 | 42 | 1048 |
| GBNCC all negatives | HTRU1 CNN, no adaptation | 0.545 | 0.748 | 0.807 | 0.942 | 0.417 | 62 | 898 |
| GBNCC all negatives | CNN E1 (HTRU1 init) | 0.127 | 0.269 | 0.383 | 0.912 | 0.722 | 62 | 898 |
| GBNCC all negatives | CNN E2 (random init) | 0.137 | 0.253 | 0.392 | 0.825 | 0.703 | 62 | 898 |
| GBNCC all negatives | CNN E3 | 0.142 | 0.241 | 0.400 | 0.970 | 0.613 | 62 | 898 |
| GBNCC all negatives | C1 row-shuffled control | 0.107 | 0.274 | 0.419 | 0.900 | 0.661 | 62 | 898 |
| GBNCC all negatives | duty cycle, 32-bin CNN input | 0.191 | 0.381 | 0.497 | 0.860 | 0.641 | 62 | 898 |
| GBNCC all negatives | duty cycle, native | 0.085 | 0.244 | 0.388 | 0.925 | 0.719 | 62 | 898 |
| GBNCC all negatives | features: duty forest | 0.199 | 0.619 | 0.739 | 0.921 | 0.643 | 62 | 898 |
| GBNCC all negatives | features: duty + DM-curve peak (DM proxy) | 0.207 | 0.428 | 0.659 | 0.952 | 0.722 | 62 | 898 |
| GBNCC all negatives | features: LR_v2 | 0.061 | 0.177 | 0.353 | 0.870 | 0.723 | 62 | 898 |
| GBNCC all negatives | hybrid_E2 (rollback) | 0.041 | 0.114 | 0.341 | 0.673 | 0.800 | 62 | 898 |
| GBNCC all negatives | hybrid_area_rownorm_v1 (deployed) | 0.033 | 0.081 | 0.208 | 0.582 | 0.818 | 62 | 898 |
| GBNCC all negatives | hybrid_robust_pcnn64_v1 | 0.035 | 0.132 | 0.239 | 0.605 | 0.801 | 62 | 898 |
| GBNCC all negatives | PRESTO sigma alone | 0.430 | 0.461 | 0.665 | 0.892 | 0.383 | 62 | 898 |
| GBNCC all negatives | metadata: sigma + chi2 | 0.036 | 0.123 | 0.372 | 0.904 | 0.730 | 62 | 898 |
| GBNCC all negatives | metadata: period + DM | 0.050 | 0.077 | 0.144 | 0.618 | 0.821 | 62 | 898 |
| GBNCC all negatives | metadata: all | 0.000 | 0.008 | 0.009 | 0.453 | 0.971 | 62 | 898 |
| GBNCC all negatives | metadata: array shape + acquisition | 0.006 | 0.010 | 0.057 | 0.170 | 0.852 | 62 | 898 |
