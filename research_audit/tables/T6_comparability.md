# T6_comparability

Which results may be compared. Never rank numbers across protocol codes. The estimate-ladder figure shows them as a sequence of protocols, each labelled.

| code | protocol | used by | metrics | comparable with |
|---|---|---|---|---|
| P1 | HTRU1 untouched test batch (10,000 rows) | EXP-001 | row ROC-AUC, PR-AUC, F1 | Only with other P1 numbers; not with any PSC number |
| P0 | 150-row AO327 v1 sample, no training | EXP-002, EXP-003 | row ROC-AUC | Within P0 only (e.g. CNN 0.617 vs duty 0.936) |
| P2 | source_group split (leaky), v3 or multi-survey | EXP-005, EXP-007, EXP-008 | row ROC-AUC, 3-class accuracy | Within the same experiment only; never as held-out performance; accuracy is not comparable with AUC |
| P2b | 19 GBNCC DM<1 RFI | EXP-006, EXP-007 | counts | Within these 19 rows only |
| P3 | EXP-009 source-identity folds, 2,746 rows, 3 assignments | EXP-009, 010, 011, 014, 015 (test), 016, audit A01-A07 | source-level T/W/X, FPR@90, one-detection AUC, row ROC-AUC | All P3 numbers on the same population are comparable (paired contrasts preferred); the 4 frozen candidates carry selection bias; the 3 assignments are not independent replications |
| P3-dev | P3 validation folds (development) | EXP-015 selection | dev T | Only within EXP-015; optimistic (epoch selection, cross-fit leak) |
| P3-strat | P3, pairs within a log-period decile | audit A04 | stratified row AUC | Within A04 only; not comparable with unstratified T (different pairs) |
| B | Injection/invariance on fold-0 backgrounds | EXP-013, EXP-015 final, EXP-016 | recovery AUC, S/N90, rank shift | Within B (same 370 backgrounds); not a classification metric |
| F0 | Single fold a0/f0 | EXP-017, extension score reference | class recall, ROC | Within F0; fold took part in EXP-016 selection |
| P4 | Independent new sources/nights | EXP-012 (not run) | — | No numbers exist |
