# EXP-017: interpretation audit for the extension (exploratory). Protocol.

Written 2026-12-07, **before** any of the analyses below were run.

**Status:** exploratory. It reuses the EXP-009 rows. Under the EXP-009 protocol, no run on
these rows counts as evidence, so nothing here is a claim about new PSC data. Its only
purpose is to decide what the side panel may honestly *say*.

## Why

The owner's Milestone 6 review asked whether the panel can:
1. tell a reviewer if a candidate looks pulsar-like, RFI-like, noise-like or
   inconclusive;
2. distinguish RFI from noise with the existing models;
3. communicate the ranking score more intuitively;
4. show the evidence behind each assessment;
5. explain why a candidate received its ranking.

All of this must be done without inventing probabilities, confidence percentages or
arbitrary thresholds.

## What already exists (read, not run)

**The deployed stacker.** `hybrid_area_rownorm_v1` is a **three-class** logistic
regression over `[known_pulsar, rfi, noise]` on nine inputs: the CNN's pulsar log-odds,
seven EXP-011 image features, and a survey flag. The panel's "priority score" is only its
pulsar-versus-rest log-odds. The class logits, and so the model's own three-way decision
(the arg-max class), already exist, but they have never been shown.

**Held-out data.**
- The pair's untouched test fold is assignment 0, fold 0 (521 rows, label-uncertain rows
  excluded).
- The panel's score reference comes from these rows.
- Fold 1 fitted the stacker; folds 2–4 trained the CNN.

**Known limits.**
- Noise comes from one night per survey.
- The training RFI was partly selected by low DM.
- Metadata alone separates the classes (0.99–1.00, EXP-009), which reflects confounding.
- The EXP-013 injections showed the deployed model mis-orders bursty and narrowband cases
  (EXP-016 benchmark criterion A2 fails).

## Pre-specified analyses (fold 0, both surveys, per survey)

Every number is reported at two levels:
- **rows;**
- **units:** one per known-pulsar source, RFI night or noise observation, as in the
  score reference. A unit's value is the median over its rows.

**A1. Three-class decision.**
- Confusion matrix of the stacker's arg-max class against the label.
- Per-class recall.

**A2. RFI versus noise.**
- Among RFI and noise rows and units: ROC-AUC of `logit_rfi − logit_noise`, and the
  arg-max agreement restricted to those two classes.
- Noise has 1–4 units per survey, so the unit-level figure is reported with its counts
  and is not interpreted.

**A3. Physical-evidence lines.**
- For each validated indicator (pulse width `duty_area32`, profile S/N, frequency
  coherence, time coherence), find which class's **training median** (from
  `reference_v1.json`, the values the panel shows) is nearest on that indicator's ruler
  scale.
- Report how often the nearest class matches the label, per indicator and for the
  majority of the four. A tie is "mixed".
- This measures whether evidence lines in that form would mislead.

**A4. Why the ranking.**
- The difference of two class logits is linear in the standardized inputs:
  `logit_p − logit_k = Σ_i (w_p,i − w_k,i) z_i + (b_p − b_k)`.
- For pulsar versus the stronger of RFI and noise, report each input's mean absolute
  contribution and its share, per survey.
- This shows whether an exact, model-faithful "why" is available and how much of it the
  CNN term carries.

**A5. Score communication.**
- Report where held-out units of each class fall relative to one another: the overlap of
  the pulsar range with the RFI and noise ranges.
- This decides whether a range statement ("higher than all held-out RFI nights") is
  meaningful.
- No cut-off is tuned.

## Decision rules for the panel (fixed now)

**Three-way assessment (A1).**
- The panel may show the model's arg-max class as "**most similar to**" a class, never
  as a verdict or a probability, only if per-class unit recall on fold 0 is at least as
  good as the score reference already implies.
- "Inconclusive" is used only through a rule that needs **no tuned number**. The
  candidate is inconclusive when either:
  - the physical-evidence majority (A3) disagrees with the arg-max class; or
  - the candidate is outside training coverage.

**RFI versus noise (A2).**
- If arg-max RFI/noise agreement or AUC is high but rests on one noise night per survey,
  the panel may name RFI versus noise only with the existing "noise from one night"
  caveat moved into Model information.
- If it is low, the panel says "**not pulsar-like**" instead of choosing between RFI and
  noise. A separate component is then only proposed, not built.

**Physical-evidence lines (A3).**
- An indicator is used as a one-line "evidence" statement only if its nearest-median
  class matches the label clearly more often than it misleads.
- Otherwise it is shown as a measurement only.

**Why the ranking (A4).**
- If A4 shows one or two inputs dominate, the panel's "why" lists the top contributors
  in plain words, with their direction, from this exact decomposition. It never ranks
  features by any other heuristic.

## Outputs

**Output folder.**
- `outputs/exp017/audit/` holds aggregate counts and AUCs only: no plot IDs and no
  per-candidate values.
- The script refuses to overwrite.

**Results record.**
- `experiments/exp017_results.md`.

**What it touches.**
- The deployed model files are read and checked against their recorded sha256.
- Nothing is trained or written to `outputs/models/` or any checkpoint.
