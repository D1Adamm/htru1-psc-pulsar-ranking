# T1_dataset_characteristics

Aggregate characteristics of the HTRU1 set and the 2,746-row PSC sample used by EXP-008..017. PSC noise comes from one night per survey; AO327 noise units are observations. 2 pulsar sources appear in both surveys. Source: audit A02 (`results/a02_sample_structure.json`).

| survey | class | rows | independent units | effective units (inverse Simpson) | rows per unit median / max | label_uncertain rows | period ms Q1 / median / Q3 | DM Q1 / median / Q3 | array shapes (subbands, subints, bins) |
|---|---|---|---|---|---|---|---|---|---|
| HTRU1 | pulsar / non-pulsar | 60,000 (50,000 train, 10,000 test) | 1,194 pulsars; test 199 | n/a (no source identity) |  |  |  |  | 3 channels 32x32 (channels 1-2 used) |
| AO327 | pulsar | 500 | 42 source_id | 14.7 | 4.5 / 62 | 3 | 355 / 531 / 911 | 15.7 / 25.1 / 48.8 | 12 shape(s); most common 30% |
| AO327 | RFI | 548 | 86 night (MJD) | 11.9 | 2 / 109 | 0 | 6398 / 7259 / 8413 | 58.6 / 129.5 / 231.4 | 10 shape(s); most common 82% |
| AO327 | noise | 500 | 5 observation | 4.9 | 97 / 112 | 0 | 3 / 6 / 14 | 24.6 / 47.4 / 150.7 | 4 shape(s); most common 80% |
| GBNCC | pulsar | 300 | 62 source_id | 16.8 | 2 / 41 | 6 | 135 / 357 / 869 | 35.0 / 51.6 / 148.9 | 11 shape(s); most common 49% |
| GBNCC | RFI | 398 | 69 night (MJD) | 28.2 | 3 / 38 | 0 | 17 / 33 / 35 | 0.0 / 0.0 / 0.0 | 1 shape(s); most common 100% |
| GBNCC | noise | 500 | 19 observation | 17.5 | 29 / 36 | 0 | 3 / 12 / 152 | 38.8 / 94.9 / 304.0 | 6 shape(s); most common 47% |
