# EXP-010 — Image-shape shortcut audit, parts A and B (results)

> **Correction (research audit, 2026-12-13).** "Shortcut not shown" stands as a low-power verdict. AO327 E1's B2 criterion is borderline (upper bound −1.2×10⁻⁵), not clearly met. Later evidence (EXP-015 Track C, audit A04) makes a shape/period shortcut on GBNCC likely. The text below is left as originally written. Details: [`research_audit/ERRATA.md`](../research_audit/ERRATA.md) (E-23, C-04).

Results of [`exp010_geometry_audit_protocol.md`](exp010_geometry_audit_protocol.md).
**No CNN was trained.** Everything here is exploratory, because the rows were
already used by EXP-009. Nothing here is evidence of generalization.

| Field | Value |
|---|---|
| `experiment_id` | `EXP-010` (parts A and B) |
| `date` | 2026-11-22 |
| `branch` | `exp010-geometry-audit` |
| `protocol` | frozen at `9a44731`, sha256 `bb62a59b…`; no amendments |
| `code` | `b726a3b`, clean tree |
| `command` | `python scripts/run_exp010_geometry_audit.py --name parts_ab` |
| `inputs` | manifest `273379bd…`, identity `e225cc64…`, folds `ef4681d2…`; 60 within-survey EXP-009 runs, checkpoint hashes checked against their metadata |
| `bootstrap` | 2,000 paired draws over sources and RFI nights, seed 10010, 95%, no multiplicity adjustment |
| `runtime` | 169 s on CPU (4 threads) |
| `outputs` | `outputs/exp010/parts_ab/report.{json,md}`, `metadata.json`; per-candidate logits in `rows/` (git-ignored, see `DATA_USE.md`) |

## Technical checks: all passed

- Rescoring the EXP-009 checkpoints on their original input reproduced every stored
  test logit to within 7.7e-6 (tolerance 1e-5).
- Recomputed typical AUCs match EXP-009: E1 0.979 / 0.881, duty on the CNN input
  0.969 / 0.791, native duty 0.967 / 0.858 (AO327 / GBNCC).
- `verify_exp009_protected.py` was OK before and after the run, and nothing under
  `outputs/exp009/` changed.

## Headline

- **The input reveals native array shape, and area resampling does not fix that.**
  R1 is not met.
- **Area resampling keeps pulse information that bilinear resizing loses.** R2 is
  met, with a large margin.
- **The existing models were not shown to rely on shape more than a plain duty-cycle
  statistic does.** Shortcut evidence is not shown.

Verdict under the protocol: **adopt `area32` for information preservation.** It does
not remove the shape fingerprint, so later models must report within-shape AUC (W),
and new data must be shape-matched across classes. **Part C is not proposed.**

## Part A — shape probe

Out-of-fold logistic regression on the 2,048 input pixels, mean of 3 assignments.
Multiclass targets report balanced accuracy; key targets report AUC.

| Target | Chance | `bilinear32` | `area32` | Excess ratio |
|---|---|---|---|---|
| Phase bins (4 values) | 0.250 | 0.504 | 0.528 | 1.09 |
| Subints (9 values) | 0.111 | 0.479 | 0.477 | 0.99 |
| Subbands (4 values) | 0.250 | 0.600 | 0.691 | 1.26 |
| GBNCC RFI shape (128, 40, 50) | 0.500 | 0.720 | 0.769 | 1.22 |
| AO327 RFI shape (64, 16, 200) | 0.500 | 0.983 | 0.985 | 1.00 |

- Native shape is clearly recoverable from the 32 × 32 input. The AO327 RFI shape,
  which covers 82% of AO327 RFI, is recoverable almost perfectly. A linear probe is
  a lower bound for a CNN.
- `area32` leaks as much shape as `bilinear32`, or slightly more. The protocol
  expected this risk: averaging 16 rows (512 subbands) leaves less noise than
  averaging 4 (128 subbands), and short arrays still have to be stretched.
- These balanced accuracies are lower than the plain accuracies in the 2026-11-22
  audit (0.654 / 0.710 / 0.932). The metric, the grouping and the rare-value
  exclusion all differ, so the two sets of numbers are not comparable.

## Part B1 — do the EXP-009 models rank by shape? (original input)

- T = typical AUC (EXP-009's metric).
- W = within-shape AUC: only pulsar–RFI pairs that share a native shape.
- X = cross-shape AUC: only pairs whose shapes differ.
- G = X − W, the "shape penalty".

| GBNCC (62 sources; 6 share the RFI shape) | T | W | X | G |
|---|---|---|---|---|
| E1 | 0.881 | 0.712 [0.579, 0.845] | 0.905 | 0.192 [0.074, 0.309] |
| E2 | 0.884 | 0.752 [0.554, 0.946] | 0.901 | 0.149 [−0.039, 0.340] |
| C1 | 0.918 | 0.714 [0.563, 0.854] | 0.928 | 0.214 [0.071, 0.370] |
| Duty, native | 0.858 | 0.720 [0.411, 0.922] | 0.903 | 0.183 [−0.021, 0.501] |
| Geometry + acquisition forest | 1.000 | 0.408 | 1.000 | 0.592 |

- Every score, including native duty, which learns nothing, does much worse on
  within-shape pairs. The pre-specified contrast `G(arm) − G(duty_native)` is near
  zero, with wide intervals:
  - GBNCC: E1 +0.009 [−0.290, 0.216], E2 −0.034 [−0.399, 0.204].
  - AO327: all contrasts are between −0.07 and −0.04, and every interval includes 0.
- **This corrects a reading in the 2026-11-22 audit.** There, the drop for GBNCC
  pulsars sharing the RFI shape was presented as consistent with a shortcut. Native
  duty drops just as much, so the drop more likely shows those candidates are
  genuinely harder. The likely reason is period: prepfold picks phase bins from
  period, so these pulsars sit nearer the RFI periods. With only 6 sources, a
  shortcut effect of moderate size can be neither shown nor ruled out.
- On AO327, every arm's W is 0.92–0.96 and every G interval includes 0.
  W(E1) − W(C1) is −0.011 [−0.068, 0.031] on AO327 and −0.002 [−0.150, 0.164] on
  GBNCC.

## Part B2 — the same checkpoints on `area32`

The checkpoints were trained on bilinear inputs, so `area32` is unfamiliar to them,
and a drop in T alone means nothing. The pre-specified reading is ΔX − ΔW.

| | AO327 ΔT | AO327 ΔX − ΔW | GBNCC ΔT | GBNCC ΔX − ΔW |
|---|---|---|---|---|
| E1 | +0.001 | −0.017 [−0.043, −0.000] | −0.003 | −0.081 [−0.171, −0.005] |
| E2 | +0.003 | −0.012 [−0.064, 0.018] | −0.017 | −0.044 [−0.151, 0.029] |
| E3 | +0.012 | −0.016 [−0.044, 0.005] | +0.034 | +0.036 [0.004, 0.072] |
| C1 | −0.006 | −0.014 [−0.068, 0.027] | **−0.085 [−0.161, −0.018]** | −0.119 [−0.282, 0.035] |

**By the pre-specified reading**

- E1 meets the "consistent with shape-texture reliance" criterion in both surveys,
  but only narrowly: the upper bounds are −0.000 and −0.005.
- E2 and C1 are uninformative.
- E3 goes the other way on GBNCC.

These readings conflict, so they do not change the B1 verdict.

**Exploratory observations, not covered by any rule**

- E1 and E2 keep their overall AUC on `area32` (ΔT within ±0.02), so their
  performance does not depend on bilinear texture.
- C1 loses 0.085 on GBNCC, almost all of it on cross-shape pairs: ΔX −0.084
  [−0.144, −0.032], against ΔW +0.035. That drop takes C1 from above E1 (0.918
  vs 0.881) to below it (0.833 vs 0.878). Possible reading: part of C1's EXP-009
  advantage on GBNCC came from bilinear-resize texture rather than from anything
  about pulses. That fits the EXP-009 finding that C1's edge is not evidence of
  morphology, but it is a single post-hoc observation.

## Information preserved (R2): duty cycle, no learning involved

| Duty cycle on | AO327 T | GBNCC T | GBNCC FPR@90 |
|---|---|---|---|
| `bilinear32` (EXP-009 CNN input) | 0.969 | 0.791 | 0.464 |
| Native resolution | 0.967 | 0.858 | 0.327 |
| `area32` | **0.978** | **0.884** | **0.246** |

- `area32` closes 138% of the GBNCC gap between bilinear duty and native duty, so
  R2's threshold of 50% is passed easily. AO327 changes by +0.009 (allowed: −0.01).
- Duty on `area32` beats native duty, probably because averaging into 32 bins smooths
  noise in the profile before the half-maximum threshold.
- On GBNCC this one-line statistic on the area-resampled input (0.884) equals E1
  (0.881) and E2 (0.884). That observation is exploratory.

This confirms, without any learning involved, that EXP-009's input pipeline discarded
pulse information, the limitation flagged in the audit.

## Decision (pre-specified rules)

| Rule | Outcome |
|---|---|
| R1, fingerprint reduced | **Not met**: 0 of 3 multiclass targets halved; neither key target halved |
| R2, information preserved | **Met**: GBNCC gap closed 1.38; AO327 +0.009 |
| Shortcut evidence (B1) | **Not shown** in either survey |
| Verdict | Adopt `area32` for information preservation. It does not remove the shape fingerprint, so later models must report W, and new data must be shape-matched across classes |
| Part C | Not proposed (it needs shortcut evidence or R1) |

## What this does and does not support

**Supported, as exploratory findings on reused data**

- Bilinear resizing to 32 bins loses pulse information.
- Area resampling recovers that information, at least for duty cycle.
- The CNN input encodes native array shape, under either resize.

**Not supported**

- That the EXP-009 CNNs use a shape shortcut. Not shown, and ruled out only for
  large effects.
- That `area32` would improve a retrained CNN. Not tested.
- Any claim of generalization.

**Implications**

- Shape cannot be removed by resizing alone. New data should therefore be collected
  so that pulsars and RFI share native shapes, and every future result should
  report within-shape AUC next to typical AUC.
- For the PSC extension, duty cycle on `area32` is a simple, transparent score that
  is easy to port to the browser. On this data it matches the CNNs on GBNCC. It is a
  natural first candidate for a frozen new-data test, which is the only place it
  could be confirmed.

## Limitations

- The rows were already used by EXP-009, and part of B1 (GBNCC) was looked at in the
  audit before the protocol was frozen.
- GBNCC within-shape results rest on 6 pulsar sources. One bootstrap draw out of
  2,000 had no within-shape pair and was dropped.
- Shape and period are entangled. The native-duty reference absorbs some of this,
  but not all.
- The probe is linear and so understates what a CNN could extract.
- No multiplicity adjustment; many contrasts were reported.
