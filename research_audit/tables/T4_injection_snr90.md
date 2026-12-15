# T4_injection_snr90

S/N90 = smallest injected profile S/N with recovery AUC >= 0.90 (linear interpolation, '>35' if never). Same 370 fold-0 backgrounds for EXP-013 and EXP-015 final benchmark; one realisation; AO327 noise backgrounds are one observation. On RFI backgrounds S/N is not comparable with noise-background S/N.

| source | scorer | survey | background | pulse width | S/N90 | backgrounds |
|---|---|---|---|---|---|---|
| EXP-013 | hybrid_E2 (rollback) | AO327 | noise | 0.02 | 6.68 | 97 |
| EXP-013 | hybrid_E2 (rollback) | AO327 | noise | 0.05 | 6.49 | 97 |
| EXP-013 | hybrid_E2 (rollback) | AO327 | noise | 0.1 | 5.7 | 97 |
| EXP-013 | hybrid_E2 (rollback) | AO327 | noise | 0.2 | 6.99 | 97 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | AO327 | noise | 0.02 | 17.76 | 97 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | AO327 | noise | 0.05 | 13.13 | 97 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | AO327 | noise | 0.1 | 11.55 | 97 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | AO327 | noise | 0.2 | 11.23 | 97 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | AO327 | noise | 0.02 | 6.53 | 97 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | AO327 | noise | 0.05 | 6.12 | 97 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | AO327 | noise | 0.1 | 5.31 | 97 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | AO327 | noise | 0.2 | 6.45 | 97 |
| EXP-015 | CNN of deployed hybrid | AO327 | noise | 0.02 | 10.36 | 97 |
| EXP-015 | CNN of deployed hybrid | AO327 | noise | 0.05 | 8.03 | 97 |
| EXP-015 | CNN of deployed hybrid | AO327 | noise | 0.1 | 7.16 | 97 |
| EXP-015 | CNN of deployed hybrid | AO327 | noise | 0.2 | 7.39 | 97 |
| EXP-015 | LR_v2 (features) | AO327 | noise | 0.02 | 9.28 | 97 |
| EXP-015 | LR_v2 (features) | AO327 | noise | 0.05 | 5.76 | 97 |
| EXP-015 | LR_v2 (features) | AO327 | noise | 0.1 | 4.66 | 97 |
| EXP-015 | LR_v2 (features) | AO327 | noise | 0.2 | >35 | 97 |
| EXP-013 | duty cycle, native | AO327 | noise | 0.02 | 6.78 | 97 |
| EXP-013 | duty cycle, native | AO327 | noise | 0.05 | 6.97 | 97 |
| EXP-013 | duty cycle, native | AO327 | noise | 0.1 | 6.57 | 97 |
| EXP-013 | duty cycle, native | AO327 | noise | 0.2 | 6.9 | 97 |
| EXP-013 | duty cycle, area 32-bin | AO327 | noise | 0.02 | 9.47 | 97 |
| EXP-013 | duty cycle, area 32-bin | AO327 | noise | 0.05 | 6.94 | 97 |
| EXP-013 | duty cycle, area 32-bin | AO327 | noise | 0.1 | 6.31 | 97 |
| EXP-013 | duty cycle, area 32-bin | AO327 | noise | 0.2 | 6.82 | 97 |
| EXP-013 | hybrid_E2 (rollback) | AO327 | rfi | 0.02 | 24.76 | 109 |
| EXP-013 | hybrid_E2 (rollback) | AO327 | rfi | 0.05 | 24.7 | 109 |
| EXP-013 | hybrid_E2 (rollback) | AO327 | rfi | 0.1 | 23.04 | 109 |
| EXP-013 | hybrid_E2 (rollback) | AO327 | rfi | 0.2 | 29.45 | 109 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | AO327 | rfi | 0.02 | >35 | 109 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | AO327 | rfi | 0.05 | >35 | 109 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | AO327 | rfi | 0.1 | >35 | 109 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | AO327 | rfi | 0.2 | >35 | 109 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | AO327 | rfi | 0.02 | 24.9 | 109 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | AO327 | rfi | 0.05 | 23.49 | 109 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | AO327 | rfi | 0.1 | 21.56 | 109 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | AO327 | rfi | 0.2 | 29.63 | 109 |
| EXP-015 | CNN of deployed hybrid | AO327 | rfi | 0.02 | >35 | 109 |
| EXP-015 | CNN of deployed hybrid | AO327 | rfi | 0.05 | 27.12 | 109 |
| EXP-015 | CNN of deployed hybrid | AO327 | rfi | 0.1 | 24.48 | 109 |
| EXP-015 | CNN of deployed hybrid | AO327 | rfi | 0.2 | >35 | 109 |
| EXP-015 | LR_v2 (features) | AO327 | rfi | 0.02 | 14.97 | 109 |
| EXP-015 | LR_v2 (features) | AO327 | rfi | 0.05 | 11.65 | 109 |
| EXP-015 | LR_v2 (features) | AO327 | rfi | 0.1 | 12.0 | 109 |
| EXP-015 | LR_v2 (features) | AO327 | rfi | 0.2 | >35 | 109 |
| EXP-013 | duty cycle, native | AO327 | rfi | 0.02 | 23.12 | 109 |
| EXP-013 | duty cycle, native | AO327 | rfi | 0.05 | 22.64 | 109 |
| EXP-013 | duty cycle, native | AO327 | rfi | 0.1 | 20.12 | 109 |
| EXP-013 | duty cycle, native | AO327 | rfi | 0.2 | 28.64 | 109 |
| EXP-013 | duty cycle, area 32-bin | AO327 | rfi | 0.02 | >35 | 109 |
| EXP-013 | duty cycle, area 32-bin | AO327 | rfi | 0.05 | 28.72 | 109 |
| EXP-013 | duty cycle, area 32-bin | AO327 | rfi | 0.1 | 22.56 | 109 |
| EXP-013 | duty cycle, area 32-bin | AO327 | rfi | 0.2 | 28.65 | 109 |
| EXP-013 | hybrid_E2 (rollback) | GBNCC | noise | 0.02 | 7.02 | 85 |
| EXP-013 | hybrid_E2 (rollback) | GBNCC | noise | 0.05 | 6.55 | 85 |
| EXP-013 | hybrid_E2 (rollback) | GBNCC | noise | 0.1 | 6.55 | 85 |
| EXP-013 | hybrid_E2 (rollback) | GBNCC | noise | 0.2 | 7.98 | 85 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | GBNCC | noise | 0.02 | >35 | 85 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | GBNCC | noise | 0.05 | >35 | 85 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | GBNCC | noise | 0.1 | >35 | 85 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | GBNCC | noise | 0.2 | >35 | 85 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | GBNCC | noise | 0.02 | 6.7 | 85 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | GBNCC | noise | 0.05 | 6.18 | 85 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | GBNCC | noise | 0.1 | 5.99 | 85 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | GBNCC | noise | 0.2 | 7.68 | 85 |
| EXP-015 | CNN of deployed hybrid | GBNCC | noise | 0.02 | 30.57 | 85 |
| EXP-015 | CNN of deployed hybrid | GBNCC | noise | 0.05 | >35 | 85 |
| EXP-015 | CNN of deployed hybrid | GBNCC | noise | 0.1 | >35 | 85 |
| EXP-015 | CNN of deployed hybrid | GBNCC | noise | 0.2 | >35 | 85 |
| EXP-015 | LR_v2 (features) | GBNCC | noise | 0.02 | 7.15 | 85 |
| EXP-015 | LR_v2 (features) | GBNCC | noise | 0.05 | 4.57 | 85 |
| EXP-015 | LR_v2 (features) | GBNCC | noise | 0.1 | 4.82 | 85 |
| EXP-015 | LR_v2 (features) | GBNCC | noise | 0.2 | >35 | 85 |
| EXP-013 | duty cycle, native | GBNCC | noise | 0.02 | 6.85 | 85 |
| EXP-013 | duty cycle, native | GBNCC | noise | 0.05 | 7.06 | 85 |
| EXP-013 | duty cycle, native | GBNCC | noise | 0.1 | 7.33 | 85 |
| EXP-013 | duty cycle, native | GBNCC | noise | 0.2 | 9.4 | 85 |
| EXP-013 | duty cycle, area 32-bin | GBNCC | noise | 0.02 | 10.32 | 85 |
| EXP-013 | duty cycle, area 32-bin | GBNCC | noise | 0.05 | 7.62 | 85 |
| EXP-013 | duty cycle, area 32-bin | GBNCC | noise | 0.1 | 8.06 | 85 |
| EXP-013 | duty cycle, area 32-bin | GBNCC | noise | 0.2 | 11.4 | 85 |
| EXP-013 | hybrid_E2 (rollback) | GBNCC | rfi | 0.02 | 31.22 | 79 |
| EXP-013 | hybrid_E2 (rollback) | GBNCC | rfi | 0.05 | 32.56 | 79 |
| EXP-013 | hybrid_E2 (rollback) | GBNCC | rfi | 0.1 | >35 | 79 |
| EXP-013 | hybrid_E2 (rollback) | GBNCC | rfi | 0.2 | >35 | 79 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | GBNCC | rfi | 0.02 | >35 | 79 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | GBNCC | rfi | 0.05 | >35 | 79 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | GBNCC | rfi | 0.1 | >35 | 79 |
| EXP-013 | CNN of hybrid_E2 (E2 instance) | GBNCC | rfi | 0.2 | >35 | 79 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | GBNCC | rfi | 0.02 | 27.21 | 79 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | GBNCC | rfi | 0.05 | 29.89 | 79 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | GBNCC | rfi | 0.1 | >35 | 79 |
| EXP-015 | hybrid_area_rownorm_v1 (deployed) | GBNCC | rfi | 0.2 | >35 | 79 |
| EXP-015 | CNN of deployed hybrid | GBNCC | rfi | 0.02 | >35 | 79 |
| EXP-015 | CNN of deployed hybrid | GBNCC | rfi | 0.05 | >35 | 79 |
| EXP-015 | CNN of deployed hybrid | GBNCC | rfi | 0.1 | >35 | 79 |
| EXP-015 | CNN of deployed hybrid | GBNCC | rfi | 0.2 | >35 | 79 |
| EXP-015 | LR_v2 (features) | GBNCC | rfi | 0.02 | 17.25 | 79 |
| EXP-015 | LR_v2 (features) | GBNCC | rfi | 0.05 | 11.3 | 79 |
| EXP-015 | LR_v2 (features) | GBNCC | rfi | 0.1 | 16.17 | 79 |
| EXP-015 | LR_v2 (features) | GBNCC | rfi | 0.2 | >35 | 79 |
| EXP-013 | duty cycle, native | GBNCC | rfi | 0.02 | 19.91 | 79 |
| EXP-013 | duty cycle, native | GBNCC | rfi | 0.05 | 25.73 | 79 |
| EXP-013 | duty cycle, native | GBNCC | rfi | 0.1 | 30.44 | 79 |
| EXP-013 | duty cycle, native | GBNCC | rfi | 0.2 | >35 | 79 |
| EXP-013 | duty cycle, area 32-bin | GBNCC | rfi | 0.02 | 33.21 | 79 |
| EXP-013 | duty cycle, area 32-bin | GBNCC | rfi | 0.05 | 28.43 | 79 |
| EXP-013 | duty cycle, area 32-bin | GBNCC | rfi | 0.1 | 28.54 | 79 |
| EXP-013 | duty cycle, area 32-bin | GBNCC | rfi | 0.2 | >35 | 79 |
