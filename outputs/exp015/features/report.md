# EXP-015 Track B: features (development data only)

Selected feature set F* = **v2**.

## LR models by feature set

| Rank | Name | dev T AO327 | dev T GBNCC | eligible | S/N₉₀ (AO327 / GBNCC) | A1 | A3 (roll AO / roll GB / rev AO / rev GB) | B bursty (median AO / GB) | criteria |
|---|---|---|---|---|---|---|---|---|---|
| 1 | LR_v2 **(selected)** | 0.985 | 0.918 | yes | 5.9 / 4.6 | pass | pass (0% / 0% / 0% / 0%) | fail (-1.03 / -0.83) | 2/3 |
| 2 | LR_v1v2 | 0.993 | 0.912 | yes | 5.9 / 4.1 | pass | fail (4% / 12% / 0% / 0%) | fail (-0.39 / -0.23) | 1/3 |
| 3 | LR_v1 | 0.986 | 0.881 | yes | 7.1 / 7.6 | pass | fail (5% / 14% / 0% / 0%) | fail (-0.57 / -0.37) | 1/3 |
