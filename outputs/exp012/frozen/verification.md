# EXP-012 frozen candidates: verification

Code commit `e077b23d612d733e9fc2f7ee627cbd5658cfcdfb`. All checks pass: **True**.

| Check | Result |
|---|---|
| Features recomputed from raw arrays vs EXP-015 cache (max abs) | v1 0.0e+00, v2 0.0e+00 |
| 60 frozen instances vs EXP-015 test-fold scores (worst max abs) | 5.2e-06 (tolerance 1e-04) |
| LR_v2 frozen vs stored test scores (max abs) | 3.6e-15 |
| hybrid_E2 frozen vs stored test scores (max abs) | 3.7e-06 |
| hybrid_E2 a0_f0 stacker vs extension `stacker.json` (max abs) | 0.0e+00 |
| hybrid_E2 a0_f0 (PyTorch) vs deployed ONNX scorer, 2746 payloads (max abs) | 4.3e-06 |
| Published EXP-015 test T/W/X recomputed from frozen scores (max abs) | 0.0e+00 |

| Candidate | Survey | T frozen | T published |
|---|---|---|---|
| hybrid_E2 | AO327 RFI | 0.9940 | 0.9940 |
| hybrid_robust_pcnn64_v1 | AO327 RFI | 0.9902 | 0.9902 |
| hybrid_area_rownorm_v1 | AO327 RFI | 0.9891 | 0.9891 |
| LR_v2 | AO327 RFI | 0.9829 | 0.9829 |
| hybrid_E2 | GBNCC RFI | 0.9157 | 0.9157 |
| hybrid_robust_pcnn64_v1 | GBNCC RFI | 0.9159 | 0.9159 |
| hybrid_area_rownorm_v1 | GBNCC RFI | 0.9275 | 0.9275 |
| LR_v2 | GBNCC RFI | 0.9125 | 0.9125 |
