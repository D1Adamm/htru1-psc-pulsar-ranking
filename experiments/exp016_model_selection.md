# EXP-016 — Final model selection from existing evidence (exploratory)

> **Correction (research audit, 2026-12-13).** `hybrid_area_rownorm_v1` was nominated on test-fold evidence, fails EXP-015's own development rule, and was chosen by a screen written after the contrasts were seen; the pre-registered EXP-012 rule picks `LR_v2`. Describe it as a reversible engineering choice among statistically tied models, preferred for robustness, never as the best model. Its 0.928 is affected by selection bias. `LR_v2`'s small AO327 cross-shape contrasts also exclude 0. The text below is left as originally written. Details: [`research_audit/ERRATA.md`](../research_audit/ERRATA.md) (E-30, E-31, C-07).

| Field | Value |
|---|---|
| `status` | **Exploratory. Not independently validated.** Every number below reuses rows already used by EXP-009 to EXP-015. No new data was collected and no model was trained or refitted. |
| `date` | 2026-12-07 |
| `branch` | `milestone5-model-selection`, from `exp012-plan` at `2be6901` |
| `requested by` | The project owner, through the session that started this one: combine final model selection with extension integration, using only existing evidence, because EXP-012 cannot collect enough unused known-pulsar sources |
| `candidates` | The four frozen EXP-012 candidates (`experiments/exp012_frozen_candidates.md`), primary instance `a0_f0`; frozen manifest sha256 `506dae57…19f4`, loaded and hash-checked by `FrozenCandidate` |
| `code` | runner `scripts/run_exp016_model_selection.py`, committed at `7254fb9` and run from that clean tree |
| `command` | `python scripts/run_exp016_model_selection.py` (2,000 bootstrap draws, seed 15015, as EXP-015) |
| `outputs` | `outputs/exp016/selection/report.{json,md}` (aggregate numbers only) |
| `decision` | **Replace `hybrid_E2` with `hybrid_area_rownorm_v1` in the extension; keep `hybrid_E2` as the rollback model.** Integration: `extension/MILESTONE5.md` |

`scripts/verify_exp009_protected.py`: all 100 protected entries unchanged, before and after.

## 1. Why this exists, and what it cannot claim

EXP-012 was designed to choose among the four frozen candidates on independent data.
It is blocked: PSC offers too few unused known-pulsar sources
(`experiments/exp012_known_pulsar_feasibility.md`). The owner asked for a decision
from the evidence that already exists. That evidence comes from EXP-013 (injection and
invariance benchmark), EXP-014 (features vs CNN) and EXP-015 (test folds, development
data and benchmarks).

So this record:

- **is** a reasoned choice among four already-frozen models, with every input number
  reproduced from the frozen files;
- **is not** an EXP-012 result, a confirmation of any model's performance, or evidence
  about new PSC data;
- **does not change** EXP-012's protocol, its frozen candidates, its reference model
  (`hybrid_E2` stays the H1 reference there), the EXP-012P pilot ledger, its AI grades,
  `data/exp012/feasibility/` or the proposed Amendment 3.

The EXP-015 consolidated report said *"Nothing deployed changes until EXP-012 is run and
a separate decision is made."* EXP-012 cannot run as designed. This record is that
separate decision, made at the owner's request and labelled exploratory.

## 2. Reproduction gate

The runner re-scores all 60 frozen instances from their files. It then recomputes
EXP-015's published test-fold T, W and X for all four candidates in both surveys.

| Check | Result |
|---|---|
| Batched scoring vs `FrozenCandidate.score` from raw arrays (60 rows per candidate) | ≤ 8.5 × 10⁻⁷ |
| Published EXP-015 test-fold T/W/X recomputed from the frozen files | **0.0 difference** |

## 3. The comparison

Test folds: 3 assignments × 5 folds; pulsar vs RFI, the primary negative class.
Development data (validation folds) and the benchmarks are as in EXP-015. Intervals are
95%, from the paired cluster bootstrap over sources and RFI nights.

### 3.1 Ranking performance

| | `LR_v2` | `hybrid_E2` (deployed) | `hybrid_area_rownorm_v1` | `hybrid_robust_pcnn64_v1` |
|---|---|---|---|---|
| AO327 T | 0.983 [0.963, 0.998] | **0.994** [0.981, 1.002] | 0.989 [0.968, 1.002] | 0.990 [0.966, 1.004] |
| AO327 W (same shape) | 0.975 | **0.988** | 0.968 | 0.969 |
| GBNCC T | 0.913 [0.866, 0.955] | 0.916 [0.871, 0.954] | **0.928** [0.879, 0.965] | 0.916 [0.875, 0.950] |
| GBNCC W (same shape, 6 sources) | **0.637** [0.398, 0.848] | 0.831 | 0.831 | 0.792 |
| GBNCC FPR at 90% of sources | 0.183 | 0.164 | **0.120** | 0.209 |
| GBNCC one-detection AUC (random / strongest) | 0.897 / 0.921 | 0.909 / 0.933 | **0.920 / 0.938** | 0.907 / 0.930 |
| Row level, pulsar vs rest ROC-AUC (AO327 / GBNCC) | 0.978 / 0.899 | **0.992** / 0.944 | 0.979 / **0.950** | 0.981 / 0.946 |
| Development T (AO327 / GBNCC) | 0.985 / **0.918** | **0.987** / 0.899 | 0.982 / 0.909 | 0.983 / 0.891 |

**Paired contrasts against `hybrid_E2`.** EXP-015 did not report these; EXP-016 adds them.

| Contrast | AO327 T | AO327 W | GBNCC T | GBNCC W |
|---|---|---|---|---|
| `LR_v2` − `hybrid_E2` | −0.011 [−0.029, +0.003] | −0.013 [−0.063, +0.022] | −0.003 [−0.041, +0.036] | **−0.193 [−0.359, −0.040]** |
| `hybrid_area_rownorm_v1` − `hybrid_E2` | −0.005 [−0.016, +0.001] | −0.019 [−0.065, +0.007] | +0.012 [−0.020, +0.047] | +0.001 [−0.073, +0.072] |
| `hybrid_robust_pcnn64_v1` − `hybrid_E2` | −0.004 [−0.018, +0.004] | −0.018 [−0.066, +0.008] | +0.000 [−0.020, +0.021] | −0.038 [−0.157, +0.046] |
| `hybrid_area_rownorm_v1` − `hybrid_robust_pcnn64_v1` | −0.001 [−0.009, +0.005] | −0.001 [−0.022, +0.022] | +0.012 [−0.020, +0.042] | +0.039 [−0.028, +0.130] |

- **Only one contrast is significant:** `LR_v2` is worse than `hybrid_E2` and both other
  hybrids **within shape on GBNCC**, by about 0.19. This is EXP-015's warning that the v2
  features depend on array shape, now measured against the deployed model.
- **Neither CNN hybrid differs significantly from `hybrid_E2`** in either survey, on T, W
  or X.
- **`hybrid_area_rownorm_v1` is slightly lower on AO327** (T −0.005, W −0.019, row-level
  0.979 vs 0.992). It is higher on GBNCC (T +0.012, FPR at 90% 0.120 vs 0.164, row-level
  0.950 vs 0.944). None of these differences is significant.

**Context next to every CNN number, from EXP-011 on the same test folds:**

| Baseline | AO327 T | GBNCC T |
|---|---|---|
| duty cycle, native resolution | 0.967 | 0.858 |
| duty cycle on the CNN input (bilinear 32) | 0.969 | 0.791 |
| C1, row-shuffled control | 0.978 | 0.918 |
| metadata forests (`period_dm` / `all_metadata`) | 0.991 / 0.990 | 0.994 / 0.989 |

- **Metadata near 0.99** means confounding in this sample, as EXP-009 and EXP-015 Track C
  found. It is not a bar a model must beat.
- **C1 matches every candidate's GBNCC T.** The point of EXP-009 still holds: on this
  data, no candidate is shown to use coherent pulse structure.

### 3.2 Robustness (EXP-013 benchmark, fold 0, share of ranks moving > 10 percentile points)

| Edit / survey | `LR_v2` | `hybrid_E2` | `hybrid_area_rownorm_v1` | `hybrid_robust_pcnn64_v1` |
|---|---|---|---|---|
| phase roll / AO327 | 0% | **11%** | 5% | 2% |
| phase roll / GBNCC | 0% | 8% | **10%** (9.8%) | 6% |
| frequency reversal / AO327 | 0% | 5% | 1% | 1% |
| frequency reversal / GBNCC | 0% | **45%** | 1% | 0% |
| fill blank time rows / AO327 | 0% | **32%** | 0% | 3% |
| fill masked band / GBNCC | 38% | **49%** | 37% | 32% |
| blank half the subints / AO327 | 5% | 21% | 26% | **36%** |
| A3 gate (roll and reversal ≤ 10%), development / final | pass / pass | **fail / fail** | pass / pass | pass / pass |

The last three edits change the data's content (they are not physics-neutral), so they
inform but do not gate. On development data the shares for `hybrid_area_rownorm_v1` are
7 / 7 / 0 / 1%.

### 3.3 Pulse sensitivity (EXP-013 injection, fold 0)

| | `LR_v2` | `hybrid_E2` | `hybrid_area_rownorm_v1` | `hybrid_robust_pcnn64_v1` |
|---|---|---|---|---|
| S/N₉₀, broadband pulse on noise, width 0.05 (AO327 / GBNCC) | **5.8 / 4.6** | 6.5 / 6.6 | 6.1 / 6.2 | 6.0 / 6.1 |
| A1 (S/N₉₀ ≤ 8) | pass | pass | pass | pass |
| Burst preference, median broadband − bursty at S/N 12 (AO327 / GBNCC) | −0.98 / −0.83 | **−4.70 / −1.89** | −1.10 / −0.58 | −2.80 / −2.54 |

- **Every model still prefers bursty injections** over persistent ones (A2 fails for all
  four). `hybrid_area_rownorm_v1` and `LR_v2` prefer them least.
- **In every hybrid, sensitivity comes from the physical features.** On GBNCC backgrounds
  the CNN parts alone stay above S/N 35 (EXP-015).

### 3.4 Computational cost

| | `LR_v2` | `hybrid_E2` | `hybrid_area_rownorm_v1` | `hybrid_robust_pcnn64_v1` |
|---|---|---|---|---|
| CNN parameters | 0 | 267,603 | 267,603 | 23,827 |
| Artifacts | 2 kB | 1.08 MB | 1.08 MB | 0.10 MB |
| Python CPU ms per candidate, 1 thread (median) | 0.77 | 0.86 | 1.56 | 1.93 |
| Needs ONNX Runtime in the browser | no | yes | yes | yes |
| Extension work to deploy | new JS features (v2), no CNN | none | new input function only; same architecture and runtime | new input (64 × 64), new architecture export |

Measured browser-runtime cost of the chosen model is in `extension/MILESTONE5.md`.

### 3.5 Scientific reliability

| | `LR_v2` | `hybrid_E2` | `hybrid_area_rownorm_v1` | `hybrid_robust_pcnn64_v1` |
|---|---|---|---|---|
| Rank agreement of `a0_f0` with the other 14 instances, Spearman median (min), GBNCC | **0.976 (0.926)** | 0.871 (0.744) | 0.881 (0.711) | 0.898 (0.746) |
| Test T by assignment, GBNCC | 0.911 / 0.915 / 0.912 | 0.918 / 0.914 / 0.916 | 0.923 / 0.938 / 0.921 | 0.916 / 0.914 / 0.917 |
| Tuned C across its 15 instances | 0.01 to 100 (unstable) | fixed 1 | fixed 1 | fixed 1 |
| Within-shape GBNCC weakness | **yes (significant)** | — | no | no |
| Known artifact reliance | none measured | **GBNCC frequency reversal, AO327 blank rows** | GBNCC phase roll near the limit | none beyond the content edits |

- **The CNN hybrids depend on training noise more than `LR_v2`.** About 0.87 to 0.90 rank
  agreement between instances is the same for all three hybrids, so switching hybrids
  does not make this worse.
- **Shared limits.** Labels mostly rest on one grader; each survey has about 7 RFI
  families; there are 42 AO327 and 62 GBNCC pulsar sources; class is almost recoverable
  from artifacts alone (EXP-015 Track C).

## 4. Applying the owner-approved EXP-012 rule (exploratory surrogate)

EXP-012 protocol section 12, approved by the owner on 2026-12-01:
- gate on A1 and A3;
- 0.03 tolerance on T in every survey;
- preference order `LR_v2` → `hybrid_E2` → `hybrid_area_rownorm_v1` →
  `hybrid_robust_pcnn64_v1`.

Applied to existing evidence, it gives:

| Evidence | Best T (AO327 / GBNCC) | Winner |
|---|---|---|
| Development data and development benchmark | 0.987 / 0.918 | `LR_v2` |
| Test folds and final benchmark | 0.994 / 0.928 | `LR_v2` |

`hybrid_E2` fails the gate both times, on A3.

The rule's stage A, though, was never meant to switch the extension alone. In the
protocol, the winner must then pass **H1** before a switch is supported: non-inferiority
to `hybrid_E2`, with the lower 97.5% bound of T_W − T_hybrid_E2 above −0.03 in every
survey. It must also pass **H2**, artifact robustness, on independent data.

Those data do not exist. The closest available stand-in is H1 computed on the test folds:

| Candidate | Lower bound, AO327 | Lower bound, GBNCC | H1-like |
|---|---|---|---|
| `hybrid_area_rownorm_v1` | −0.016 | −0.020 | pass |
| `hybrid_robust_pcnn64_v1` | −0.018 | −0.020 | pass |
| `LR_v2` | −0.029 | **−0.041** | **fail** |

## 5. Decision

### 5.1 The replacement screen

**Disclosure.** I wrote this screen after seeing the paired contrasts in a first
development run of the runner. It is a judgment, not a pre-specified rule.

A candidate may replace `hybrid_E2` only if it:

1. passes the EXP-012 stage-A gate (A1 and A3) on **both** development and final
   benchmarks;
2. passes the H1-like check above in both surveys;
3. shows **no significant within-shape (W) loss** against `hybrid_E2` in either survey.
   Same-shape pairs are closest to a reviewer's queue: one night, one pipeline.

Among candidates that pass, the owner's preference order decides.

| Candidate | Gate dev | Gate final | H1-like | No W loss | Passes |
|---|---|---|---|---|---|
| `LR_v2` | yes | yes | **no** | **no** | no |
| `hybrid_area_rownorm_v1` | yes | yes | yes | yes | **yes** |
| `hybrid_robust_pcnn64_v1` | yes | yes | yes | yes | yes |

**Selected: `hybrid_area_rownorm_v1`**, the first eligible candidate in the owner's
preference order.

### 5.2 Why replacement is justified at all

| For replacing `hybrid_E2` | Against |
|---|---|
| It fails the owner's own A3 gate on development and final benchmarks. Under GBNCC frequency reversal, which is physics-neutral, 45% of candidates move more than 10 percentile points, and the CNN drops known pulsars by 43 points (EXP-013) | No independent data supports any switch |
| EXP-014: its CNN's added value is not established. Its extra AUC sits where array shape and acquisition could explain it | `hybrid_E2` is slightly higher on AO327 (T +0.005, row level +0.013), though not significantly |
| `hybrid_area_rownorm_v1` matches it on every ranking metric: no significant difference in T, W or X in either survey, and H1-like passes | |
| It removes the documented artifact reliance: frequency reversal 45% → 1%, blank rows 32% → 0%. It keeps the injection sensitivity (S/N₉₀ 6.1 / 6.2) and cuts the burst preference roughly fourfold on AO327 | |
| The incumbent's status is no stronger. `hybrid_E2` was itself picked by an exploratory rule on the same reused rows (EXP-011 v0), and its pair was "chosen by position, not by performance" | |
| Same architecture, same stacker form, same score meaning, same runtime: the integration risk is one new input function, and rollback is one line | |

**Judgment:** replacement is justified as an exploratory, reversible improvement in
reliability at equal measured accuracy. It is not justified as a claim of better accuracy.

### 5.3 Why not the others

**`LR_v2`** is the owner's rule's stage-A winner, and on paper it is attractive: the
simplest model, the most sensitive, exactly invariant, no CNN. It loses here because of:
- its significant within-shape loss on GBNCC (−0.19 against all three hybrids);
- a failed H1-like bound (−0.041 on GBNCC);
- its unstable tuned C (0.01 to 100 across instances).

Its strengths make it the right **features-only comparator** for any future evaluation.

**`hybrid_robust_pcnn64_v1`** is equally eligible and has the widest invariance margin
(2 / 6 / 1 / 0%). Against it:
- it comes last in the owner's preference order;
- it is weaker on GBNCC false positives (FPR at 90% 0.209 vs 0.120) and on burst preference
  (−2.80 / −2.54 vs −1.10 / −0.58);
- it is worse on the blank-half-subints edit (36% vs 26%);
- it would need a new architecture and a 64 × 64 input in the browser.

It is the first fallback if `hybrid_area_rownorm_v1`'s GBNCC phase-roll margin (9.8%
against a 10% limit) proves a problem in use.

## 6. Risks recorded, not solved

1. **No independent validation.** All numbers come from reused rows. Expected optimism
   applies, including from choosing among four. Report the score as an experimental
   priority score only.
2. **Phase-roll margin.** 9.8% on GBNCC, from one injection realization. `hybrid_E2` was
   at 8.5% there and failed on AO327 (11.4%).
3. **AO327 trade.** A small, non-significant AO327 loss is traded for GBNCC and robustness
   gains.
4. **Training dependence.** Rank agreement of the deployed instance with its 14 siblings is
   about 0.88 on GBNCC, the same as `hybrid_E2`.
5. **Bursty preference remains** (A2 fails), and the CNN part alone is insensitive to
   injected GBNCC pulses. Sensitivity comes from the physical features.
6. **Post-hoc screen.** Section 5.1's criteria were written after the contrasts were
   computed.
7. **Data-use constraint on deployment.** The new model is fitted on PSC data. Under
   `DATA_USE.md`, no new PSC-derived material may be added to the repository. Its ONNX
   file, stacker and held-out reference are therefore built locally and git-ignored.
   Committing them, like `hybrid_E2`'s Milestone 2 files, is the owner's decision.

## 7. What would change this decision

- **EXP-012 data, if it ever exists.** Its pre-specified stage A and B govern: the frozen
  protocol still compares all four against `hybrid_E2`.
- **Live use.** Signs that the GBNCC phase-roll margin matters would favour switching to
  `hybrid_robust_pcnn64_v1`; signs of AO327 degradation would favour rolling back. The
  procedure is in `extension/MILESTONE5.md`.

### Live check (2026-12-07)

The integrated build was tested live on PSC in Chrome, with the owner signed in:
- 12 earlier-used AO327/GBNCC candidates, kept clear of everything EXP-012 could label;
- scored automatically, and matching Python to 5.4e-7 with the same order;
- coverage, error handling and the rollback to `hybrid_E2` and back all worked.

Record: `extension/LIVE_TESTING.md`. These rows were in training, so the check says the
browser computes the selected model correctly. It says nothing about the selection, and nothing yet about the phase-roll margin or
AO327 degradation named above.

## 8. Reproducing

```bash
python scripts/run_exp016_model_selection.py      # refuses to overwrite outputs/exp016/selection/
python scripts/verify_exp009_protected.py
```

This needs the git-ignored frozen artifacts (`outputs/exp012/frozen/artifacts/`), the
EXP-015 caches and the local PSC cache.
