# EXP-015 — Coordinated program (results and consolidated report)

> **Correction (research audit, 2026-12-13).** Two of 30 cross-fit halves fell back to fitting on the whole validation fold (in-sample), which inflates development T for stacked models; test folds are unaffected and the recommendation is unchanged. Track C found two different shortcuts: blank rows on AO327 and array shape on GBNCC. The "~300 / ~1,000 sources needed" figure is an order-of-magnitude guess only. The text below is left as originally written. Details: [`research_audit/ERRATA.md`](../research_audit/ERRATA.md) (E-26 to E-29, C-06).

Results of [`exp015_program_protocol.md`](exp015_program_protocol.md), with one
amendment made before any run: stacked models on the development benchmark use
cross-fit stackers. It also brings in EXP-014 (features-only baseline), EXP-013
(benchmark) and the 2026-12-01 audit.

**Status: exploratory throughout.**
- All 2,746 rows were already used by EXP-009–014.
- Selection used development data only: validation folds and the fold-1
  development benchmark.
- Test folds and the fold-0 benchmark are reported, never used to select.
- EXP-012 (new, independent data) does not exist and was not touched.
- The deployed hybrid_E2 and the Milestone 3 extension are unchanged.

| Field | Value |
|---|---|
| `branch` | `exp015-program` |
| `protocol` | frozen at `65c71dc`; amendment at `2a1e5ac` (before any run) |
| `code` | runner `scripts/run_exp015.py` and `src/exp015/`, `src/psc_features_v2.py`, `src/benchmark/`. Fixes made during the run, none affecting results: `fca90d6` (empty-bootstrap guard), `cda519f` (hybrid-name parsing, benchmark cache) |
| `compute` | 100 CNN runs (70 screening + 30 thorough), about 41 + 30 min on 2 workers × 4 CPU threads; benchmarks and features about 1 h; total under the 4 h stop rule |
| `outputs` | `outputs/exp015/{gate_report,screen,features,dataquality,thorough}/report.{json,md}`; caches, runs and rows git-ignored |

## Gates

| Gate | Result |
|---|---|
| New runner retrains base (assignment 0, fold 0) vs EXP-009 E2 stored logits | **max \|diff\| 0.0** (bit-exact, same best epoch) |
| Runner's hybrid reconstruction vs EXP-011 hybrid_E2 test scores, all folds | 5.0e-7 |
| EXP-009 protected files | unchanged at every stage |

## 1. Pre-specified recommendation

**`twin_v2` (flagged).** That is a features-only logistic regression on the new v2
pulse features, fit on the validation fold.
- **No candidate met the rule:** development T within 0.02 of the best in both
  surveys, and passes A1 and A3 on the development benchmark. So the rule fell back
  to `twin_F*`.
- **The rule has a design weakness:**
  - The "best" development T (GBNCC 0.938) came from `cnn_area_rownorm`, which
    itself fails A1 and A3.
  - `LR_v2` met every other condition and missed the 0.02 margin by **0.0006**
    (gap 0.0206).
  - The fallback `twin_v2` is weaker than `LR_v2` on development data (0.950 / 0.890
    vs 0.985 / 0.918) and fails development A1.
- The flagged result is reported as the rule produced it. The choice of what to carry
  forward is left as a scientific decision (section 7).

## 2. Track A — artifact-robust CNN

Development T is pulsar vs RFI on validation folds, assignment 0. Benchmark columns
are from the development benchmark on fold 1.

| Config | What changed | dev T AO327 | dev T GBNCC | S/N₉₀ AO / GB | A3 share > 10 (roll AO / roll GB / rev AO / rev GB) | Burst preference (median AO / GB) |
|---|---|---|---|---|---|---|
| base (deployed recipe) | — | 0.973 | 0.892 | 15.7 / 34.4 | 21 / 23 / 31 / **78%** | −12.2 / −3.9 |
| area | area resampling | 0.987 | 0.910 | 11.5 / 28.5 | 10 / 23 / 17 / 75% | −11.0 / −3.3 |
| rownorm | robust per-row norm | 0.973 | **0.827** | 7.2 / 15.1 | 24 / 29 / 13 / 26% | +0.2 / −1.2 |
| area_rownorm | both | 0.983 | **0.930** | 7.6 / > 35 | 22 / 19 / 20 / 31% | +1.2 / −0.8 |
| maskch | + mask channels | 0.981 | 0.880 | 18.0 / > 35 | 10 / 19 / 0 / 75% | +1.2 / −0.9 |
| aug_phase | phase augmentation | 0.980 | 0.913 | 16.3 / > 35 | 10 / 13 / 34 / 77% | −10.7 / −3.8 |
| aug_freq | frequency augmentation | 0.988 | 0.832 | 15.4 / 26.8 | 24 / 33 / 10 / 15% | −12.7 / −4.3 |
| aug_mask | masking augmentation | 0.972 | 0.875 | 11.8 / > 35 | 31 / 36 / 24 / 43% | −5.5 / −2.5 |
| aug_all | all three | 0.977 | 0.877 | 15.0 / 18.8 | 12 / 16 / 10 / 11% | −4.9 / −2.5 |
| res64 | 64×64 input | 0.985 | 0.916 | 14.9 / > 35 | 7 / 21 / 14 / 55% | −19.9 / −7.2 |
| pcnn | PhaseCNN architecture | 0.986 | 0.875 | 10.7 / 16.6 | 10 / 17 / 22 / 53% | −4.1 / −1.7 |
| robust | area + row-norm + all aug | 0.986 | 0.908 | 7.6 / 27.3 | 16 / 7 / 7 / 6% | −0.2 / −1.2 |
| robust_pcnn | + PhaseCNN | 0.981 | 0.895 | 6.9 / 15.2 | 8 / 4 / 10 / 15% | −2.4 / −1.8 |
| **robust_pcnn64** | + 64×64 | 0.987 | 0.891 | 7.6 / 33.4 | **2 / 0 / 8 / 9% (pass)** | −2.6 / −2.4 |
| robust_pcnn_mask | + mask channels | 0.987 | **0.762** | **5.0 / 2.7** | 12 / 21 / 7 / 18% | −0.5 / −0.4 |

**What each ablation showed:**
- **Area resampling** is the single most reliable change: +0.014 / +0.018 dev T.
- **Robust per-row normalization** hurts GBNCC alone (−0.065) but helps alongside
  area resampling (+0.038). It is the only change that removes most of the CNN's
  burst preference.
- **Augmentation alone** barely helps accuracy:
  - frequency augmentation cuts frequency-reversal sensitivity but costs GBNCC T;
  - masking augmentation makes invariance *worse*;
  - phase augmentation alone does not remove phase-roll sensitivity.
- **Invariance needs the combination:** robust preprocessing plus augmentation plus
  PhaseCNN (circular padding, global pooling). `robust_pcnn64` is the only
  configuration that passes A3.
- **Higher resolution (64×64)** helps dev T slightly but makes the CNN *more*
  burst-preferring and *less* invariant, unless combined with the robust recipe.
- **Mask channels** produced the most injection-sensitive CNN by far (S/N₉₀ 2.7
  GBNCC), but real-data GBNCC accuracy collapsed (0.762). That pattern suggests the
  model overfits a mask/no-mask cue that injections don't disturb.
- **Every CNN except `robust_pcnn_mask` stays insensitive to injected pulses on GBNCC
  backgrounds** (S/N₉₀ 15 to > 35). Making the CNN respond to genuine GBNCC pulses
  remains unsolved.

## 3. Track B — pulse-specific features

| Model | dev T AO327 / GBNCC | S/N₉₀ AO / GB | A3 | Burst preference |
|---|---|---|---|---|
| LR_v1 (EXP-011 features) | 0.986 / 0.881 | 7.1 / 7.6 | fail (14% roll GB, `duty_area32` quantization) | −0.57 / −0.37 |
| **LR_v2** (new features) | 0.985 / **0.918** | **5.9 / 4.6** | **pass (0%)** | −1.03 / −0.83 |
| LR_v1v2 | 0.993 / 0.912 | 5.9 / 4.1 | fail (12%) | −0.39 / −0.23 |

- **v2 is selected:** better GBNCC accuracy, better sensitivity, and exact
  invariance.
- **The new burst and narrowband features work in isolation,** as the unit tests
  show, but the fitted models still slightly prefer bursty injections. The training
  labels do not reward persistence.
- **A real caveat on test folds** (section 5): v2's GBNCC gain is cross-shape, and
  its within-shape AUC is significantly worse than v1's (twin W −0.163
  [−0.276, −0.038], 6 sources). Some v2 features evidently depend on array shape.

## 4. Track C — data quality

- **Artifact-only predictability:** a forest using only artifact and structure
  descriptors, with no pulse features, reaches **test T 0.996 (AO327) and 0.988
  (GBNCC)**.
  - **Descriptors:** blank rows, alternating blank time rows, phase-edge peak, ramp
    profile, bandpass unevenness, hot rows, geometry.
  - Some of these, such as ramp profiles, are partly real RFI morphology.
  - Either way, class is almost fully recoverable without looking at pulses. That
    caps what this dataset can show.
- **Class-linked artifacts:**

  | | Blank time rows | Alternating blank pattern | Phase-edge peak | Ramp profile |
  |---|---|---|---|---|
  | AO327 RFI | 44% | 25% of candidates | 30% | 0.50 |
  | AO327 pulsars | 0% | 0% | 6% | 0.18 |

  GBNCC's masked band appears in every class (about 20% of rows).
- **RFI diversity:** about 7 effective period families per survey; the largest family
  is 25% (AO327) and 32% (GBNCC).
- **Balance:** rows overstate independent evidence by 10–100×. AO327 has 500 pulsar
  rows from 42 sources and 500 noise rows from 5 observations; GBNCC has 500 noise
  rows from 19 observations.
- **Labels:**
  - **One grader** for 90% of AO327 pulsar rows, 93% of AO327 RFI, 86% of GBNCC
    pulsars and 73% of GBNCC RFI;
  - 35 "known pulsar" rows with profile S/N below 5;
  - 9 rows still label-uncertain;
  - 33 pulsar rows with no ATNF match.
- **Data requirements:** a 95% half-width of 0.015 on typical AUC, enough to resolve
  differences of about 0.03, needs roughly **300 AO327 and 1,000 GBNCC independent
  pulsar sources**. The current data has 42 and 62. This is a rough extrapolation
  from subsampling.

## 5. Final reporting (test folds, 3 assignments; fold-0 benchmark)

Pulsar vs RFI, typical AUC T with 95% interval.
- **A1 final:** S/N₉₀ ≤ 8, AO327 and GBNCC.
- **A3 final:** share of ranks moving more than 10 points under phase roll and
  frequency reversal.

| Candidate | AO327 T | GBNCC T | GBNCC W | A1 final | A3 final | Burst ordering final |
|---|---|---|---|---|---|---|
| twin_v1 (= features_val, baseline) | 0.981 | 0.864 | 0.795 | pass | pass | fail |
| twin_v2 (**pre-specified, flagged**) | 0.970 | 0.891 | 0.632 | pass | pass | fail (+0.13 / −0.36) |
| LR_v2 | 0.983 | 0.913 | 0.637 | pass (5.8 / 4.6) | pass (0%) | fail |
| hybrid_base_v1 (= deployed hybrid_E2) | 0.994 | 0.916 | 0.831 | pass | **fail** (45% rev GB) | fail |
| hybrid_area_rownorm_v1 | 0.989 | **0.928** | 0.831 | pass | pass (≤ 10%) | fail |
| hybrid_area_rownorm_v2 | 0.986 | 0.923 | 0.754 | pass | fail (10.3% rev GB) | **pass** (+0.61 / +0.27) |
| **hybrid_robust_pcnn64_v1** | 0.990 | 0.916 | 0.792 | pass (6.0 / 6.1) | **pass** (2 / 6 / 1 / 0%) | fail |
| cnn_base | 0.981 | 0.884 | 0.752 | fail | fail (86% rev GB) | fail |
| cnn_area_rownorm | 0.989 | 0.929 | 0.807 | fail (> 35 GB) | fail | fail |
| cnn_robust_pcnn64 | 0.990 | 0.900 | 0.735 | fail (> 35 GB) | **pass** | fail |

**Key contrasts (GBNCC, test folds):**

| Contrast | T | W | X |
|---|---|---|---|
| hybrid_area_rownorm_v1 − twin_v1 | **+0.063 [+0.025, +0.109]** | +0.036 [−0.030, +0.111] | **+0.045 [+0.016, +0.080]** |
| hybrid_robust_pcnn64_v1 − twin_v1 | **+0.051 [+0.025, +0.081]** | −0.003 [−0.077, +0.071] | **+0.039 [+0.019, +0.060]** |
| cnn_area_rownorm − cnn_base | +0.045 [−0.009, +0.101] | +0.055 [−0.124, +0.211] | **+0.046 [+0.003, +0.095]** |
| twin_v2 − twin_v1 | +0.027 [−0.014, +0.073] | **−0.163 [−0.276, −0.038]** | +0.027 [−0.003, +0.062] |

As in EXP-014, every CNN-related gain over features is significant only in
**cross-shape** pairs. No configuration shows a significant **within-shape**
improvement.

## 6. Consolidated picture

**What worked:**
- **Artifact reliance can be removed without losing accuracy.**
  `hybrid_robust_pcnn64_v1` matches the deployed hybrid_E2 on test T (0.990 /
  0.916 vs 0.994 / 0.916). Its fold-0 share of ranks moving more than 10 points drops
  from 11 / 8 / 5 / 45% to 2 / 6 / 1 / 0%, and it keeps the hybrid's sensitivity
  (S/N₉₀ 6.0 / 6.1).
- **Area resampling with robust per-row normalization** gives the best GBNCC accuracy
  of any CNN (test T 0.929) and, inside a hybrid (0.928), passes A1 and A3 on the
  final benchmark.
- **The v2 features** give the most sensitive and fully invariant features-only
  model (`LR_v2`: S/N₉₀ 5.8 / 4.6, A3 0%, GBNCC test T 0.913).
- **Infrastructure:** a reusable, bit-exact, checkpointed runner with shared
  benchmark and evaluation modules.

**What failed or stayed unresolved:**
- **No CNN shows morphology value** beyond physical features: within-shape gains are
  never significant.
- **CNNs stay insensitive to injected pulses on GBNCC backgrounds** (S/N₉₀ > 35),
  except the mask-channel model, which then fails on real data.
- **Every model prefers bursty injections** except one hybrid
  (`hybrid_area_rownorm_v2`) on the final benchmark.
- **v2 features lose within-shape accuracy** on GBNCC, a sign of shape dependence.
- **Augmentation alone,** masking augmentation especially, did not help.
- **The recommendation rule's fallback** produced a weaker model than a candidate
  that missed by 0.0006.

**What limits everything:**
- class is nearly recoverable from acquisition artifacts alone (0.99);
- labels mostly rest on one grader;
- the data has 42 / 62 independent pulsar sources against about 300 / 1,000 needed
  to resolve 0.03 differences;
- each survey has about 7 RFI families.

## 7. Decision needed, and recommended next model

The pre-specified result is `twin_v2` (flagged). Two exploratory observations argue
against treating it as the next model:
- it is dominated by `LR_v2` on development and test data;
- the rule's threshold came from a model that failed its own criteria.

**Recommended course,** a scientific decision for the owner: freeze a small set of
candidates and let EXP-012, on independent data, decide. No more selection on these
rows.

| Candidate | Why |
|---|---|
| deployed hybrid_E2 | Incumbent reference |
| `hybrid_robust_pcnn64_v1` | Same accuracy as hybrid_E2, artifact-invariant. The most defensible replacement if one must be named now |
| `LR_v2` | Features-only; most sensitive and fully invariant. A simple, browser-friendly alternative |
| `hybrid_area_rownorm_v1` | Best GBNCC accuracy among models passing A1 and A3 on the final benchmark |

**What EXP-012's data must have** (from Track C):
- pulsars and RFI with matched array shapes;
- RFI not selected by DM;
- noise from several nights;
- at least two graders per label;
- as many independent sources as possible. Hundreds would be needed for 0.03-level
  claims, so aim for large effects or pool across collection rounds.

Nothing deployed changes until EXP-012 is run and a separate decision is made.
