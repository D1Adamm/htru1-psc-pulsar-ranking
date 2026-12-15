# Errata and corrected conclusions — research audit, 2026-12-13

**Status.** Audit document. It records inconsistencies between the experiment records and the saved
artifacts, evaluation problems, and the conclusions that should replace or qualify the originals. It
**does not edit** any experiment record, `CLAUDE.md`, `README.md` or `DATA_USE.md`. Each entry should be
copied into the relevant record (or a dated amendment) only after the owner approves it.
**Applied 2026-12-15:** with the owner's approval, a short correction note pointing here was added to the top of
each affected experiment record (records otherwise unchanged); `DATA_USE.md` "Use so far" and the EXP-012
deployed-model wording were updated (D-03, E-32), `README.md` was rewritten (D-02) and `requirements.txt`
pinned (D-05).

**Basis.** Every entry was found by recomputing from saved artifacts, using independent code. Detailed
evidence with line-level paths is in `research_audit/working_notes/inventory_*.md` (entry IDs in brackets,
e.g. [001-008 D1]). No candidate identifiers appear in this file.

**Severity.**
- **High:** changes a scientific conclusion or how a number may be used.
- **Medium:** changes interpretation, comparability or reproducibility, but not the verdict.
- **Low:** wording, rounding or provenance.

**Summary.** Two High entries change conclusions about the early results (E-05, E-06); one changes how
the deployed model may be described (E-30); one concerns the sample as a whole (E-40). No verdict of
EXP-009 to EXP-017 changes. Several entries remove spurious precision or correct wording.

---

## A. Numerical and methodological errata by experiment

| ID | Record | As documented | Corrected / found | Severity | Effect on conclusions |
|---|---|---|---|---|---|
| E-01 | EXP-001 caveat 2 | Learning rate and batch size "cannot be recovered" | The checkpoint stores lr = 0.001; Adam step count 625 at epoch 1 implies batch size 64. Epoch count still unrecorded; best epoch = 1. [001-008 D5] | Low | None; improves reproducibility |
| E-02 | EXP-001 (new) | HTRU1 test batch treated as disjoint from training | 5 test pulsars are byte-identical to training pulsars; ROC-AUC without them 0.9757 (vs 0.9749). [001-008] | Low | Negligible; mention in limitations |
| E-03 | EXP-002 correction box | Noise class median 0.0642 | 0.0651 (the record's own table says 0.0651). [001-008 D6] | Low | None |
| E-04 | EXP-002 setup | Code commit `f0a872d` (+ uncommitted script) | Results produced with code later committed in `41c399b`. [001-008 D14] | Low | Provenance only |
| E-05 | EXP-005 headline | Pulsar vs RFI "before" (HTRU1 model) 0.7534 → "after" 0.9984; in-band 0.7185 → 0.9949 | "Before" was computed on **all** 1,048 v3 pulsar+RFI rows; "after" on the 221-row test split. On the same test split, "before" = **0.7417** (all) and **0.6747** (band). [001-008 D1] | Medium | Direction unchanged; the table compared different sets |
| E-06 | EXP-005 | "Period alone as a classifier: 0.9561"; "the model beats the shortcut outright"; in the 250–5,810 ms band "period carries no information" | 0.9561 reproduces only as a **binary in-band rule**. A random forest on log period alone reaches **0.9998** (logistic on log P, log P² 0.9747), above the CNN's 0.9957. The band holds 18 RFI: 13 from a single ~671 ms mode, 5 at the band edge; period still separates them (AUC 0.764). [001-008 D2, D3] | **High** | "Beats the shortcut" is false against a fitted period model; **the period confound was present from EXP-005 onward** |
| E-07 | EXP-005 data | Trained on v3 | v3 = v1 ∪ v2, and v2 is the 1,500-row sample **EXP-004 rejected** the previous day for disjoint period bands. [001-008 EXP-004] | **High** (process) | Explains E-06; the rejected confound was re-admitted |
| E-08 | EXP-005 split / scope note | 929 / 304 / 315; backbone frozen | 907 / 326 / 315; `frozen_backbone: false` (conv weights moved by up to 0.298). Already in `exp005_exp008_corrections.md`. [001-008 D4] | Already corrected | — |
| E-09 | EXP-003 artifacts | Duty cycle 0.9356/0.9688, clutter 0.7674, bin-count table | Not produced by `scripts/diagnose_psc_domain_shift.py` nor stored in `exp003_domain_shift.json`; computed ad hoc. All reproduce exactly. "Clutter" = fraction of preprocessed FvP pixels > 0.5 (undefined in the record). [001-008 D15] | Medium (artifact gap) | Numbers valid; artifact missing |
| E-10 | EXP-006 | GBNCC RFI file has "400 rows" | The file now has 779 rows (EXP-008 appended 379; the first 400 are unchanged). [001-008 D7] | Low | None |
| E-11 | EXP-006 | "Fine-tuning bought nothing; the HTRU1 model scores identically (2/19)" | Both get 2/19 right, but on **different** candidates. The 19 RFI come from 2 MJDs; "14 of 19 at 60.0 Hz" is 11 at 60.0 and 3 at 60.1 Hz. [001-008 D8, D9] | Low | Counts true; "identically" overstated |
| E-12 | EXP-006 / EXP-008 | Arecibo-only model on GBNCC full: accuracy 0.2905, recalls 0.98 / 0.136 / 0.0 | Reproduced by inference, but **no artifact stores it** (markdown only). [001-008 0.3] | Medium (artifact gap) | Valid |
| E-13 | EXP-007 method | "Logistic regression fitted on the Arecibo training split only" | Fitted on **train + val** (1,233 rows, 406 of them noise) with a pulsar-vs-rest target, using **in-sample** CNN scores (row AUC 0.9999), then tested on pulsar vs RFI. The resampling-bug note is irrelevant to EXP-007's features. [001-008 D16, D17] | Medium | Inflated CNN coefficient is an alternative explanation for "the regression trusts the CNN"; the 2/19 verdict stands |
| E-14 | EXP-008 notes | GBNCC pulsar "DM 20–220"; "train accuracy 0.99 vs val ~0.92"; best epoch 25 "of 40" | DM 1.6–217 (54 of 300 below 20); at the saved checkpoint train 0.9733, val 0.9194; "40 epochs" is unrecorded (script default 30). Batch size unrecorded. [001-008 D10, D11, D20] | Low | None |
| E-15 | Corrections record and CLAUDE.md | "Only 14 of 315 (EXP-005) / 34 of 543 (EXP-008) test rows come from sources absent from train/val" | **Not reproducible**: the definition is not recorded. Pulsar parts reproduce (e.g. EXP-005: 103 of 110 test pulsar rows share a fold group with train/val; AO327 83/92, GBNCC 41/48 for EXP-008). Other definitions give 18–110. [001-008 D12, D13] | Medium | The leak is real; quote it as "most test pulsar rows shared a source group with training", not as 14/315 or 34/543 |
| E-16 | GBNCC manifest rows | `label_source` | GBNCC rows are labelled "AO327" in `label_source`. [001-008] | Low | Metadata only |
| E-17 | EXP-009 | "duty + DM-peak 0.915" | Two different numbers: the raw forest 0.9177 (per-model table) and the stacked Claim C baseline 0.9152. Both correct; the record does not distinguish them. [009-011 §4.1] | Medium | Claim C verdict unchanged |
| E-18 | EXP-009 | "Inconclusive by 0.003"; E1 − C1 upper bound +0.023 | Interval edges move in the third decimal with the bootstrap seed (+0.026 with another seed; E2 − duty-input lower bound −0.006 vs +0.0002). [009-011 §4.5] | Medium | No verdict changes; drop the third-decimal precision |
| E-19 | EXP-009/010/011 | Interval upper bounds > 1.0 | The between-assignment widening step is not clipped. [009-011 §4.7] | Low | Report as ≤ 1.0, or note |
| E-20 | Manifest | `mjd` | Rounded: 1,334 rows differ by a whole day from the cache MJD. EXP-009 nights use the cache (correct). [009-011 §4.8] | Low | Do not derive nights from the manifest |
| E-21 | EXP-009 provenance | Reports lack a code-commit field; "run outputs (untracked)" | Commit field added later (`0fcbcbf`); outputs tracked in `92affae`. Run metadata complete (62 runs at `f0618d7`, 10 at `f3ab381`, all clean, all checkpoint hashes match). [009-011 §4.3–4.4] | Low | None |
| E-22 | EXP-011 | `hybrid_E2` − `LR_img` GBNCC +0.038 | +0.0372 (EXP-014 says +0.037). [009-011 §4.2] | Low | None |
| E-23 | EXP-010 | AO327 E1 shape-texture reading (B2) "met" | Upper bound −1.2×10⁻⁵ — at the boundary and seed-fragile. [009-011 §2.4] | Low | Report as borderline |
| E-24 | EXP-013 | A2 physics ordering | Applied to noise **and** RFI backgrounds; the protocol does not say which (unrecorded implementation choice). The "bursty = RFI" expectation is a modelling prior, not physics-neutral (at equal profile S/N a burst has higher matched-filter significance; nulling and scintillating pulsars are patchy). AO327 noise backgrounds are a **single observation**, so row-bootstrap CIs are anti-conservative. Broadband and bursty conditions use different random phases. [013-015 §1.8] | Medium | A2 failures of all models should not be read as model defects; weaken A2/B as gates |
| E-25 | EXP-013 results.md | `blank_half_tvp` reported for GBNCC only | The report also has AO327 (hybrid 20.9%, CNN 37.7%), later cited by EXP-016. | Low | None |
| E-26 | EXP-015 (undocumented) | "Each cross-fit half is fit on the other" | `crossfit()` falls back to fitting on the **whole** validation fold when a half lacks a class: 2 of 30 halves (assignment 0 / val fold 0: 383 of 521 rows; assignment 1 / val fold 3: 437 of 538 rows) scored **in-sample**. [013-015 §3.6] | Medium | Inflates development T of all stacked candidates; recommendation unchanged; test folds unaffected |
| E-27 | EXP-015 Track C | "Class recoverable from artifacts alone (0.99)" | True for AO327. On GBNCC the "artifact" forest includes array geometry: X 1.000 but **W 0.388** — its GBNCC separation is array shape, not image artifacts. "Blank time rows 44%" is a mean per-array fraction (89.8% of AO327 RFI have ≥1 blank subint vs 0.4% of pulsars); "masked band about 20% of rows" means ~20% of subbands in ~100% of GBNCC candidates. [013-015 §3.5] | Medium | Restate as two different shortcuts (AO327 blank rows; GBNCC geometry) |
| E-28 | EXP-015 Track C | "~300 AO327 / ~1,000 GBNCC sources needed" | Extrapolated from the full-sample half-width only; the subsampling curve is non-monotone (AO327 0.019 at 20 sources, 0.044 at 40) and almost flat for GBNCC. [013-015 §3.5] | Medium | Order-of-magnitude guess only |
| E-29 | EXP-015 | Rounding; protocol hash | Area dev-T gain GBNCC +0.0173 (stated +0.018); area_rownorm vs base +0.0374 (stated +0.038). Protocol sha256 not recorded (EXP-013/014 record theirs). 10 of 100 runs chose the last epoch (40). [013-015 §6] | Low | None |
| E-30 | EXP-015 → EXP-012 freeze → EXP-016 | `hybrid_area_rownorm_v1` selected for deployment | Nominated as "best GBNCC test T among A1+A3 passers" on the **reporting-only test folds** (after they were read). It **fails** EXP-015's own development rule (GBNCC gap 0.029 > 0.02). EXP-016's replacement screen was written **after** the contrasts (disclosed) and overrode the pre-registered EXP-012 rule (which picks `LR_v2`). Its invariance pass is marginal (GBNCC phase roll 9.82% vs a 10% limit, one realisation). Its GBNCC T 0.928 is the maximum of a set selected on that statistic. [013-015 §4; 012-016-017 §4.4–4.5] | **High** (claim strength) | Describe as "a reversible engineering choice among statistically indistinguishable models, preferred for robustness"; never "best" or "most accurate"; its numbers are winner's-curse-affected |
| E-31 | EXP-016 §3.1 | "Only one contrast is significant" | `LR_v2`'s small AO327 cross-shape (X) contrasts also exclude 0 (−0.010 to −0.012). "GBNCC W, 6 sources" are 6 shape-matched *units*. [012-016-017 §10.4–10.5] | Low | Selection unchanged |
| E-32 | EXP-012 / requests / Amendment 1 | `hybrid_E2` is "the deployed model" | Milestone 5 replaced it without amending EXP-012. [012-016-017 §10.3] | Medium (consistency) | Amend EXP-012 wording when approved |
| E-33 | EXP-012 v1.0 | Amendments go in "section 19" | The amendment log is section 20 (already noted in Amendment 1). | Low | None |
| E-34 | EXP-012P | AI-assisted grades agree with the PSC tab on 117 of 132 rows; the "10/10 demonstration" | The AI could see the crowd grade: the agreement and the demonstration are **not blind**. 0 owner grades, 0 blind audits, 0 plots fetched. [012-016-017 §3.4] | Medium | No pilot result exists; agreement is not evidence of label quality |
| E-35 | EXP-017 / extension score reference | "Held-out" examples | Held out from training and fitting, but the fold took part in EXP-016's selection. [tool_audit §5] | Medium | Call it "held out from training", not "independent" |

## B. Documentation drift (owner decision; not edited by the audit)

| ID | File | Issue |
|---|---|---|
| D-01 | `CLAUDE.md` (local, git-ignored) | Test count 237 (actual **417**); no EXP-010–017, Milestones 5–6; still describes the original binary scope in places; "Milestone 4 on hold" is superseded. |
| D-02 | `README.md` | Ends at EXP-009; no extension; known-limitations list predates EXP-010–017. |
| D-03 | `DATA_USE.md` | "Use so far: none" contradicts the 2026-12-07 collection (674 listing rows imported, 132 AI-graded) recorded in the same file. The access incident's owner decisions are pending. |
| D-04 | `experiments/exp009_results.md` | "Run outputs (untracked)" — stale (see E-21). |
| D-05 | `requirements.txt` | Unpinned; the working environment is Python 3.13.14, torch 2.13.0, numpy 2.5.1, scikit-learn 1.9.0. |

## C. Corrected conclusions

| # | Original conclusion | Corrected conclusion | Basis |
|---|---|---|---|
| C-01 | EXP-005: fine-tuning fixes the RFI failure (0.998) and "beats the period shortcut outright" | On a leaky split and a period-confounded sample, a fitted period-only model (0.9998) matches or beats the fine-tuned CNN (0.9957). The result is not evidence of generalisation or of learning beyond period. | E-05–E-08, A02.3 |
| C-02 | EXP-008: joint training fixes the GBNCC collapse (0.968 / 0.846) | The numbers reproduce, but they are in-domain and leaky. Leak-free folds give nearly the same values (E1 0.971 / 0.828, audit A07), and so does a row-shuffled control (0.959 / 0.771) — the scores reflect a confounded sample, not demonstrated generalisation. | A07, EXP-009 |
| C-03 | EXP-009 Claim C: the CNN adds ranking value to duty cycle (0.791 → 0.895) | Positive only against duty cycle on the bilinear CNN input; nothing added over duty + DM-curve peak (0.915/0.918), over duty on area-resampled input (0.884) or over native duty within period bins (A04). The CNN's GBNCC contribution is largely period/geometry. | EXP-009, EXP-010, A04 |
| C-04 | EXP-010: image-shape shortcut "not shown" | Correct as a pre-specified low-power verdict (6 shape-matched GBNCC sources). Later evidence (geometry forest 1.000 / W 0.41; C1 drops 0.918 → 0.833 with area resampling; CNN 0.68 within period bins) makes a shape/period shortcut likely on GBNCC. | EXP-010, EXP-015 Track C, A02, A04 |
| C-05 | EXP-011: the CNN adds +0.05 T on GBNCC in combination with features | The gain is cross-shape only (EXP-014 W not significant); the CNN's added value is not established and plausibly shape-driven. | EXP-014, EXP-015 |
| C-06 | EXP-015 Track C: classes recoverable from image artifacts alone | AO327: blank-row artifacts. GBNCC: array geometry. Two distinct shortcuts. | E-27 |
| C-07 | EXP-016: `hybrid_area_rownorm_v1` selected | A robustness-motivated, reversible choice among candidates with overlapping intervals; selection bias present (E-30). | E-30 |
| C-08 | EXP-013 A2: every model "fails" physics ordering | The criterion encodes a prior; failures are not model defects by themselves. | E-24 |
| C-09 | "Metadata reaches 0.99" (EXP-009) | Sharper: single raw values separate classes **perfectly** (GBNCC pulsar vs RFI by DM 1.000; AO327 pulsar vs noise by period 1.000). | A02.3 |
| C-10 | General | No result on the 2,746-row sample can establish that any model learns pulsar morphology, generalises to new sources, nights or surveys, or helps reviewers. All EXP-010–017 and audit analyses are exploratory. | §6 of the audit |

## D. What remains valid without qualification

- EXP-001 metrics (now with intervals).
- EXP-002 measurements (now with intervals; pulsar vs RFI includes chance).
- EXP-003's diagnosis (the information is in the input).
- EXP-009's folds, metrics and pre-specified verdicts.
- EXP-010's resampling finding.
- EXP-013's injection and invariance measurements.
- EXP-014's verdict.
- EXP-016's reproduction gate.
- EXP-017's measurements.
- JS–Python parity.
- All artifact hashes.
