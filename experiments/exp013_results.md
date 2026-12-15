# EXP-013 — Injection–recovery and invariance benchmark (results)

> **Correction (research audit, 2026-12-13).** The measurements stand. The A2 "physics ordering" check encodes a modelling prior (bursty = RFI), so A2 failures are not model defects by themselves. AO327 noise backgrounds come from one observation, so their intervals are too narrow. AO327 `blank_half_tvp` results also exist (hybrid 20.9%, CNN 37.7%). The text below is left as originally written. Details: [`research_audit/ERRATA.md`](../research_audit/ERRATA.md) (E-24, E-25, C-08).

Results of [`exp013_injection_invariance_protocol.md`](exp013_injection_invariance_protocol.md).

**Status.** Exploratory implementation science.
- Synthetic pulses were injected into real arrays from the deployed pair's held-out
  fold, and real held-out candidates were edited.
- No model was trained or changed.
- This is not a measure of accuracy on real PSC candidates, and not independent
  validation.

| Field | Value |
|---|---|
| `experiment_id` | `EXP-013` |
| `date` | 2026-12-01 |
| `branch` | `exp013-injection-benchmark`, from Milestone 3 at `3521351` |
| `protocol` | frozen at `8f23f0f`, sha256 `7cdf3fc8…`; no amendments |
| `code` | `d723811`, clean tree |
| `command` | `python scripts/run_exp013_injection.py --name main` |
| `models` | Deployed hybrid_E2: ONNX sha256 `78b88d0f…` and stacker, unchanged |
| `data` | 521 held-out rows (assignment 0, fold 0; non-uncertain); 370 noise and RFI backgrounds × 30 injection conditions |
| `runtime` | 23 s on CPU |
| `outputs` | `outputs/exp013/main/report.{json,md}`, `metadata.json`; per-candidate rows in `rows/` (git-ignored) |

`verify_exp009_protected.py` was OK before and after the run, and no earlier output
changed.

## Headline

1. **The hybrid's sensitivity to genuine pulses comes from the physical features,
   not the CNN.** Broadband persistent pulses at width 0.05 on noise backgrounds
   reach recovery AUC 0.90 (S/N₉₀) at:

   | | hybrid | duty_native | duty_area32 | CNN alone |
   |---|---|---|---|---|
   | AO327 | 6.5 | 7.0 | 6.9 | 13.1 |
   | GBNCC | 6.6 | 7.1 | 7.6 | **never by S/N 35** |

   On GBNCC noise the CNN's recovery AUC is 0.68 at S/N 12 and 0.86 at S/N 35.
2. **The CNN responds strongly to acquisition artifacts.**
   - Reversing GBNCC frequency order, which is physics-neutral for an aligned pulse
     but moves the masked band, shifts the CNN's percentile rank by a median 34
     points. 86% of candidates move more than 10 points, and **known pulsars drop
     43 points** on average.
   - Filling AO327's blank time rows lifts AO327 RFI by 20 points; filling GBNCC's
     masked band lifts GBNCC RFI by 39 points.
3. **The CNN prefers concentrated energy over the broadband, persistent signature of
   a pulsar.** At equal profile S/N, a pulse confined to 20% of the subints
   ("bursty") outscores the persistent pulse by a median of **11.8 log-odds** on
   AO327 noise.
   - The hybrid inherits this: bursty beats persistent by 4.7 on AO327 noise and
     1.9 on GBNCC noise.
   - The CNN appears to respond to bright local pixels, not integrated signal.
4. **`duty_native` is the only scorer that is fully invariant to phase roll and
   frequency reversal.** It is also blind, by construction, to where in frequency or
   time the energy sits.
5. **Every scorer struggles to see a pulse on top of RFI:** S/N₉₀ above 20 on RFI
   backgrounds.

These results support, and now quantify, the 2026-12-01 signal-pipeline audit and
EXP-009's finding: the row-shuffled control matched the CNN, which was not shown to
use coherent pulse structure.

## Acceptance criteria (pre-specified)

| Scorer | A1 sensitivity (S/N₉₀ ≤ 8, noise, w 0.05) | A2 physics ordering (broadband > narrowband and > bursty, S/N 12) | A3 invariance (roll, frequency reversal) |
|---|---|---|---|
| hybrid | **pass** (6.5 / 6.6) | **fail**: bursty outscores broadband everywhere; narrowband outscores it on RFI backgrounds | **fail**: frequency reversal on GBNCC (median 8.7 points, 45% > 10); roll on AO327 (11% > 10, limit 10%) |
| cnn | **fail** (13.1 / > 35) | **fail**: in 7 of 8 comparisons | **fail**: all four (roll 19–24% > 10; reversal AO327 29%, GBNCC 86%) |
| duty_area32 | **pass** (6.9 / 7.6) | **fail**: no difference (blind by construction) | **fail**: roll (12% AO327, 22% GBNCC > 10), from 32-bin quantization |
| duty_native | **pass** (7.0 / 7.1) | **fail**: no difference (blind by construction) | **pass**: exactly invariant |

**How to read A2 for the duty scorers.** Duty is measured on the row-averaged
profile, so it cannot tell where in frequency or time the signal was. Its "fail" is
a limitation by design, not a malfunction. A2 is meant for scorers that use the
FvP/TvP structure: the CNN, the hybrid, and the coherence features.

## Part I: injection–recovery

### S/N₉₀, broadband persistent pulses

| Background | Scorer | w 0.02 | w 0.05 | w 0.10 | w 0.20 |
|---|---|---|---|---|---|
| AO327 noise (97) | hybrid | 6.7 | 6.5 | 5.7 | 7.0 |
| | cnn | 17.8 | 13.1 | 11.6 | 11.2 |
| | duty_area32 | 9.5 | 6.9 | 6.3 | 6.8 |
| | duty_native | 6.8 | 7.0 | 6.6 | 6.9 |
| GBNCC noise (85) | hybrid | 7.0 | 6.6 | 6.5 | 8.0 |
| | cnn | > 35 | > 35 | > 35 | > 35 |
| | duty_area32 | 10.3 | 7.6 | 8.1 | 11.4 |
| | duty_native | 6.9 | 7.1 | 7.3 | 9.4 |
| AO327 RFI (109) | hybrid / duty_native / cnn | 24.8 / 23.1 / > 35 | 24.7 / 22.6 / > 35 | 23.0 / 20.1 / > 35 | 29.4 / 28.6 / > 35 |
| GBNCC RFI (79) | hybrid / duty_native / cnn | 31.2 / 19.9 / > 35 | 32.6 / 25.7 / > 35 | > 35 / 30.4 / > 35 | > 35 / > 35 / > 35 |

- `duty_area32` loses sensitivity for narrow pulses (w 0.02: 9.5 / 10.3), where
  32 bins can't resolve them. `duty_native` does not.
- **Feature diagnostics (noise backgrounds, w 0.05):**
  - frequency and time coherence respond at S/N₉₀ 5.7–7.5;
  - `profile_snr` only at about 16;
  - `tvp_persistence` saturates on AO327 noise, whose 12-subint arrays already score
    high, so it never reaches 0.90 there.

### Physics ordering at S/N 12, w 0.05 (median paired difference, 95% interval)

| Background | Scorer | broadband − narrowband | broadband − bursty |
|---|---|---|---|
| AO327 noise | hybrid | **+0.32** [+0.14, +0.50] | **−4.70** [−4.90, −4.42] |
| | cnn | −1.25 [−2.17, −0.61] | **−11.82** [−12.85, −11.29] |
| GBNCC noise | hybrid | **+0.48** [+0.33, +0.83] | −1.89 [−2.12, −1.67] |
| | cnn | +0.57 [−0.05, +1.05] | −3.00 [−3.37, −2.31] |
| AO327 RFI | hybrid | −1.26 [−1.60, −0.65] | −1.82 [−2.45, −1.37] |
| GBNCC RFI | hybrid | −0.27 [−0.70, +0.21] | −1.19 [−1.74, −0.80] |

- On noise backgrounds the hybrid correctly prefers broadband over narrowband. That
  comes from the coherence/coverage features in its stacker.
- The bursty preference is strong and consistent; it is the clearest physics
  failure.

## Part II: invariance (percentile-rank shift)

| Edit | Survey | hybrid: median \|Δ\|, % > 10 | cnn | duty_area32 | duty_native |
|---|---|---|---|---|---|
| phase_roll | AO327 | 2.2, 11% | 4.5, 24% | 1.7, 12% | 0.0, 0% |
| phase_roll | GBNCC | 2.5, 8% | 3.8, 19% | 4.2, 22% | 0.0, 0% |
| freq_reverse | AO327 | 1.9, 5% | 5.2, 29% | 0.0, 0% | 0.0, 0% |
| freq_reverse | GBNCC | **8.7, 45%** | **34.2, 86%** | 0.0, 0% | 0.0, 0% |
| fill_blank_tvp (artifact) | AO327 | 6.2, 32% | 18.0, 65% | 0.0, 0% | 0.0, 0% |
| blank_half_tvp (artifact) | GBNCC | 4.2, 22% | 15.0, 59% | 0.0, 0% | 0.0, 0% |
| fill_masked_fvp (artifact) | GBNCC | 9.4, 49% | 11.8, 59% | 7.0, 44% | 6.7, 39% |

**Mean CNN shift by class:**
- Frequency reversal, GBNCC: pulsars −43, RFI +17, noise −34.
- Filling AO327 blank time rows: RFI +20.
- Filling the GBNCC mask: RFI +39.

The duty statistics move under mask filling only because copying neighbouring rows
into the masked band genuinely changes the averaged profile.

## What this does and does not support

**Supported (exploratory, synthetic, reused rows):**
- On these inputs, the deployed CNN is a weak detector of genuine broadband periodic
  pulses, especially for GBNCC.
- It is strongly affected by mask position, blank rows and the concentration of
  pixel brightness.
- The hybrid's pulse sensitivity is carried by the physical features. The CNN adds
  artifact sensitivity: GBNCC frequency reversal moves the hybrid by a median 8.7
  percentile points.
- This puts EXP-011's +0.05 GBNCC hybrid gain in question. Part of it may reflect
  survey artifacts that happen to correlate with class in that sample.

**Not supported:**
- Any statement about accuracy on new PSC data.
- That the injected Gaussian pulses represent real pulsars. Real profiles have
  scattering tails, scintillation (narrowband and patchy in time, which A2 would
  partly penalize), nulling and DM smearing.
- That `duty_native` is the best scorer overall. Invariance and sensitivity are
  necessary, not sufficient, and duty ignores frequency/time structure entirely.

## Limitations

- **One injection realization** per background and condition. Bootstrap intervals
  resample background rows, not units: AO327 noise is a single observation.
- **The injected pulse inherits the background's array geometry.** A scorer keyed to
  geometry, which EXP-010 showed the CNN input encodes, will not respond. That is
  part of what is being measured, but it means "insensitive" may partly mean "anchored
  to the background's acquisition fingerprint".
- **The S/N definition** is per array, using MAD-based row noise. On RFI backgrounds,
  structure inflates the noise estimate, so RFI S/N₉₀ values are not comparable with
  noise S/N₉₀.
- **Rank shift is harsh for quantized scorers.** `duty_area32` takes multiples of 1/32,
  so one bin step can move many percentile points. Its roll "failure" partly reflects
  that.
- **The invariance edits were looked at informally** in the audit before the protocol
  was frozen.
- **All rows were reused** from EXP-009–011.

## Recommended next experiments

1. **Artifact-robust CNN retraining** (audit item 2), judged first on this benchmark.
   It retrains small CNNs on the EXP-009 folds without touching the deployed model.
   - **Arms:**
     - area resampling;
     - per-row robust normalization with masked rows set to neutral;
     - augmentation with random phase rolls, frequency reversal and synthetic masks
       (random blank subbands and subints in every class);
     - circular padding along phase and pooling over phase position.
   - **Targets** (pre-specified next time): CNN A1 S/N₉₀ ≤ 8 in both surveys; A3 pass;
     broadband ≥ bursty. No source-level AUC loss beyond 0.02 on the EXP-009 folds,
     which stays exploratory.
2. **Pulse-specific features.**
   - Fix `duty_area32`'s quantization (sub-bin interpolation, or native-resolution
     duty).
   - Measure coherence, coverage and persistence over the on-pulse window, with
     robust row weighting.
   - Add a per-subint on-pulse energy fraction to penalize bursty signals.
   - Judge on A2 and A3 here.
3. **Re-run the v0 selection with invariance included.** Freeze a features-only
   logistic regression on the deployed pair's split (train folds 2–4, validation
   fold 1), and compare it with hybrid_E2 on this benchmark and on EXP-011's
   metrics. The deployed model stays as is until a pre-specified rule says
   otherwise.
4. **Make the benchmark itself stronger.**
   - Several realizations per condition.
   - Realistic profiles: scattering tails, multi-component profiles, scintillation,
     DM smearing.
   - Injection into a geometry-matched mix of backgrounds.
   - Unit-level bootstrap.
   - A tie-aware invariance metric.
5. **New independent data (EXP-012),** unchanged and still the only route to a claim
   about real accuracy.
