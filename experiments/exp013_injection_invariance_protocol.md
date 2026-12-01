# EXP-013 — Injection–recovery and invariance benchmark (protocol)

Frozen before any EXP-013 code is written or run.

**Question.** Do the deployed hybrid_E2 model, its CNN and the physical features
respond to genuine pulse signals, and not to acquisition artifacts?

This benchmark needs no labels and trains nothing. It is the yardstick for later
preprocessing, feature and architecture changes.

| Field | Value |
|---|---|
| `experiment_id` | `EXP-013` (EXP-012 is reserved for the new-data test) |
| `status` | Protocol frozen; no EXP-013 result computed |
| `date` | 2026-12-01 |
| `branch` | `exp013-injection-benchmark`, from `extension-milestone3` at `3521351` |
| `models` | Deployed hybrid_E2 artifacts in `extension/models/hybrid_e2/` (ONNX CNN sha256 `78b88d0f…` as recorded in `model_card.json`, stacker), unchanged |
| `data` | Cached PSC JSON for the deployed pair's held-out fold only: assignment 0, fold 0 of `folds_v1.json`, non-uncertain rows |
| `outputs` | `outputs/exp013/<name>/`; per-candidate rows in a git-ignored `rows/` |

## Status of the evidence

- **Exploratory and implementation-level.** Synthetic signals are injected into real
  arrays. The results describe how each scorer responds to controlled inputs. They
  are not a measure of accuracy on real PSC candidates, and not independent
  validation.
- **Already known before freezing.** The 2026-12-01 signal-pipeline audit ran an
  informal version of the invariance edits on the same held-out rows and saw large
  CNN responses to frequency reversal, mask filling and phase roll. Those edits are
  therefore not blind. The injection–recovery part is new.

## Scorers

All are oriented so that higher means more pulsar-like.

| Scorer | Definition |
|---|---|
| `hybrid` | The deployed hybrid_E2 score, from `src/hybrid_e2.py` (ONNX CNN plus stacker, survey indicator from the telescope) |
| `cnn` | The deployed CNN's pulsar log-odds alone |
| `duty_area32` | Negated duty cycle on the area-resampled FvP (EXP-010/011) |
| `duty_native` | Negated duty cycle of the native FvP profile |

Feature diagnostics are reported, but no acceptance rule applies to them:
`profile_snr`, `fvp_coherence`, `fvp_coverage`, `tvp_coherence`, `tvp_persistence`.

## Part I — injection–recovery

**Backgrounds.** Every held-out noise and RFI array, from each survey:

| Survey | Noise rows (observations) | RFI rows (nights) |
|---|---|---|
| AO327 | 97 (1) | 109 (23) |
| GBNCC | 85 (3) | 79 (12) |

AO327 noise comes from a single observation. That limits its diversity and is
reported.

**Injected signal.** A periodic pulse added to the native FvP and TvP arrays, the
same signal in both:
- **Shape.** A wrapped Gaussian in phase with FWHM `w` (fraction of the period) and
  random phase `φ0`, per background and condition, from a seeded generator.
- **Strength.** Set by the target **profile S/N** `S`. That is the peak amplitude in
  the row-averaged profile divided by the profile's noise σ_p. For each array,
  σ_p = sqrt(Σ σ_i²) / N, over its N non-blank rows, where σ_i = 1.4826 · MAD of
  row i. FvP and TvP each use their own σ_p, so both carry the same profile S/N.
- **What is left alone.** Blank (masked) rows are never injected, because missing
  data stays missing.
- **Format.** Each array is re-scaled to [0, 1] afterwards, as PSC serves it.

**Grid** (broadband: every non-blank subband; persistent: every non-blank subint):
- `w` ∈ {0.02, 0.05, 0.10, 0.20}
- `S` ∈ {0, 3, 5, 8, 12, 20, 35}
- `S = 0` is the uninjected background, which is the null control.

**Physics variants,** at `w = 0.05` and `S` ∈ {8, 12, 20}. All three variants have
the same profile S/N; they differ only in where the energy sits.
- **Narrowband:** the pulse is in a contiguous 25% of the non-blank subbands, at a
  random position. FvP amplitude is scaled by 1/0.25 so the profile S/N stays `S`.
  TvP carries the pulse at profile S/N `S`.
- **Bursty:** the pulse is in a contiguous 20% of the non-blank subints. TvP
  amplitude is scaled by 1/0.20. FvP carries the pulse at profile S/N `S`.

**Metrics,** per scorer × survey × background class × condition:
- **Recovery AUC:** injected backgrounds against the same backgrounds uninjected.
- **S/N₉₀:** the smallest `S` at which the recovery AUC reaches 0.90, linearly
  interpolated on the grid; "> 35" if never reached.
- **Median score shift** from the uninjected background.
- **Physics ordering:** the paired difference in score, broadband-persistent minus
  narrowband, and broadband-persistent minus bursty, at equal `S`. Intervals come
  from a bootstrap over background rows (1,000 draws, 95%).

## Part II — invariance on real held-out candidates

**Population.** Every non-uncertain held-out row (pulsars, RFI, noise) from both
surveys.

**Edits.** Physics-neutral edits, which are scored:

| Edit | Why it should not matter |
|---|---|
| `phase_roll` | Circular shift of FvP and TvP by the same random phase. Pulse phase is arbitrary |
| `freq_reverse` | Reverse the FvP row order. An aligned (dedispersed) pulse looks the same; in GBNCC this also moves the masked band |

Artifact edits, which are report-only because they change the data:

| Edit | What it does |
|---|---|
| `fill_blank_tvp` | Replace blank TvP rows with the nearest non-blank row (AO327 rows that have them) |
| `blank_half_tvp` | Blank every second TvP row |
| `fill_masked_fvp` | Replace blank FvP rows with the nearest non-blank row (GBNCC) |

**Metric: rank shift.** For each scorer and survey, the candidate's percentile rank
within that survey's held-out population is computed before and after the edit.
The shift is the difference in percentile points. This makes scorers with different
scales comparable. Reported:
- the median |rank shift|;
- the fraction of candidates shifting more than 10 points;
- both by class.

## Acceptance criteria (benchmark targets, not claims)

A scorer **passes** a criterion if it holds in both surveys.

| ID | Criterion |
|---|---|
| A1 sensitivity | Broadband-persistent, `w = 0.05`, noise backgrounds: S/N₉₀ ≤ 8 |
| A2 physics ordering | At `S = 12`, `w = 0.05`: broadband-persistent scores above narrowband and above bursty, with each 95% interval excluding 0 |
| A3 invariance | For `phase_roll` and `freq_reverse`, over all classes: median \|rank shift\| ≤ 5 points and at most 10% of candidates shifting > 10 points |

**Report only:**
- S/N₉₀ on RFI backgrounds, and for other widths;
- the artifact edits;
- feature diagnostics.

**Use of the results:**
- A failure of A1–A3 by the deployed `hybrid` or `cnn` is evidence for the
  artifact-robust preprocessing experiment (audit plan item 2).
- A pass is not evidence of accuracy.
- Any later model or preprocessing change is compared on this exact benchmark: same
  backgrounds, seeds and edits.

## Reproducibility and protection

- **Seeds.** The injection generator is seeded per background, condition and
  replicate; edit randomness is seeded per candidate. Base seed 13013.
- **Single realization.** One injection realization per background and condition.
- **New files only:**
  - `src/injection.py`
  - `scripts/run_exp013_injection.py`
  - `tests/test_exp013_injection.py`
- **Read-only inputs.** Deployed artifacts, EXP-009/010/011 outputs and the
  extension are read, not written.
- **Run hygiene.** `verify_exp009_protected.py` runs before and after. The script
  refuses uncommitted code and refuses to overwrite.
- **Data handling.** Per-candidate rows stay local, per `DATA_USE.md`.

## Amendments

None.
