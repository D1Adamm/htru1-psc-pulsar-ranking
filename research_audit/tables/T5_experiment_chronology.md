# T5_experiment_chronology

Chronology of the research process. Protocol codes: see T6_comparability.

| experiment | question | protocol | headline | status after audit | audit check |
|---|---|---|---|---|---|
| EXP-001 | Can a small CNN rank HTRU1? | P1 HTRU1 test batch | ROC-AUC 0.975 [0.961, 0.986], PR-AUC 0.790 | Valid | verified |
| EXP-002 | Does it transfer to AO327? | 150-row v1 sample, no training | pulsar vs noise 0.952; pulsar vs RFI 0.617 [0.49, 0.74] | Measurements valid; causal reading superseded | verified |
| EXP-003 | Input bug or model failure? | Same 150 rows, no training | duty cycle 0.936 vs CNN 0.617 | Valid: model-transfer failure | verified (ad hoc artifacts) |
| EXP-004 | Diverse 1,500-row sample? | Diversity gate | Classes in disjoint period bands; rejected | Valid; then re-admitted by EXP-005 | commit message only |
| EXP-005 | Does AO327 fine-tuning fix it? | P2 source_group split (leaky) | pulsar vs RFI 0.998 | Invalidated as held-out; period-only RF 0.9998 | verified |
| EXP-006 | Transfer to GBNCC? | 19 GBNCC RFI (DM<1) | 17/19 RFI called pulsar | Valid, tiny; origin of DM confound | verified |
| EXP-007 | Does a hybrid rescue it? | LR on AO327, test 19 GBNCC RFI | 2/19 | Superseded | verified (fit set mis-described) |
| EXP-008 | Joint multi-survey training? | P2 (leaky), GBNCC in-domain | 3-class acc. 0.968 / 0.846 | Reproducible, not independent; leak effect small (A07) | verified |
| EXP-009 | Image learning / transfer / added value? | P3 identity folds, 72 runs, pre-registered | GBNCC E1 0.881, C1 0.918, metadata 0.99 | Valid; A & B inconclusive-negative | verified |
| EXP-010 | Image-shape shortcut? | P3 + W/X split, no training | shortcut not shown (low power); area resampling +0.092 duty | Valid; shortcut likely per later evidence | verified |
| EXP-011 | Features vs CNN? | P3 | features = CNN; hybrid_E2 0.916 | Valid; CNN gain cross-shape only | verified |
| EXP-012 | Independent data? | P4 (planned) | no labelled set; pool exhausted | Planned, incomplete | verified status |
| EXP-013 | Pulse sensitivity / invariance? | Fold-0 backgrounds, injections | CNN S/N90 >35 GBNCC; freq. reversal 86% | Valid, exploratory | verified |
| EXP-014 | CNN value beyond features? | P3 + benchmark | not established | Valid | verified |
| EXP-015 | Robust CNN / v2 features / data quality | P3 dev + test, 29 configs | artifact reliance reducible; no within-shape CNN value | Valid on reused rows; cross-fit leak | verified |
| EXP-016 | Which model to deploy? | P3 test folds (selection) | hybrid_area_rownorm_v1 0.928 [0.879, 0.965] | Engineering choice; selection bias | verified |
| EXP-017 | What may the panel say? | Fold a0/f0 | most-similar class OK; no single-indicator verdicts | Valid for wording | verified |
