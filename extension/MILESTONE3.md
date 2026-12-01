# Milestone 3: reviewer-facing hybrid_E2

## Plan (written 2026-12-01, before implementation)

Builds on Milestone 2 (`1304dfb`). **No retraining and no change to the scientific
method.** The deployed pair, its preprocessing, the features and the stacker are as
exported and parity-checked in Milestone 2.

### 1. When the score is computed and shown: coverage policy

| Coverage outcome | Examples | Physical indicators and plots | Model score |
|---|---|---|---|
| **Supported** | AO327 (Arecibo, 327 MHz), GBNCC (GBT, 350 MHz); shape and period seen in training | Shown | **Computed automatically and shown**, with the held-out comparison |
| **Minor warning** | Array shape never seen in training; period outside the known-pulsar range in training | Shown | Computed and shown; the warning is listed next to the score |
| **Major warning: score withheld** | Telescope missing or not in training; observing band with no overlap with training (**GBT 820 MHz drift**) | Shown, with the warning | **Withheld by default.** A reviewer can click "Compute anyway". The result is then labelled out-of-coverage, with no held-out comparison |
| **Unsupported plot** | Single-pulse plots; image-only legacy plots | Not available (no arrays) | Not available |

**Why these are major:**
- The stacker's survey indicator only exists for Arecibo (0) and GBT at 350 MHz (1).
- At 820 MHz pulse widths, scattering, RFI environment and array layouts differ from
  anything in training.
- A score there would look as precise as an in-coverage one while meaning something
  unknown.

**Why these are minor:** EXP-010 showed the CNN input encodes array shape, but no
shape shortcut was shown. Some training pulsars also fall outside the period range
of the main sample. Both conditions are common in-survey and are worth flagging, but
not worth hiding the score for.

### 2. How the score is presented

- **Name:** "Experimental priority score". The number is the model's pulsar
  log-odds, shown to one decimal. **Higher means look sooner.**
- **Not a probability, and no class verdict.** There is no threshold, no
  "pulsar/RFI" label, and no percentage presented as a chance of being a pulsar.
- **Shown with** the physical indicators and plots, which are unchanged.

### 3. Interpreting the score without leakage

- **Clean reference data.** The only candidates this exact model pair has never seen
  are its own test fold: fold 0 of assignment 0 in `folds_v1.json` (522 rows). Every
  other labelled row trained the CNN or fit the stacker, so comparing against those
  would flatter the model.
- **No pooling across EXP-011's other 14 pairs.** They are different models with
  different score scales.
- **Units.** As in EXP-009, each held-out source, RFI night or noise observation
  counts once: the median score of its rows. Label-uncertain rows are left out of the
  reference.
- **Available units** (non-uncertain):

  | Survey | Known-pulsar sources | RFI nights | Noise observations |
  |---|---|---|---|
  | AO327 | 7 | 23 | 1 |
  | GBNCC | 12 | 12 | 3 |

- **Display:**
  - A strip of **every held-out unit as a dot**, by class, from the matching survey,
    with the candidate's score marked. Small samples are visible as small samples.
  - A sentence such as "higher than 10 of 12 held-out GBNCC RFI nights" **only for
    classes with at least 10 units**. Smaller classes say "too few held-out examples
    to compare (7)".
  - No percentiles, and no "probability" wording.
- **Stated plainly:** these are the model's own held-out examples from reused
  EXP-009 data. They show what the score looked like on data it did not train on,
  not how it will behave on new PSC data.

### 4. Robustness requirements

- **Startup.** The model loads when the panel opens (warm start). If loading fails,
  the score area says why and the physical analysis continues.
- **Failure cases.** A missing runtime, a model load failure, an inference failure or
  an unsupported candidate each produce a specific "no score" reason, never a stale
  number.
- **Rapid switching.** Every analysis carries a generation number. Results, scores
  and errors from an older request are dropped. Inference calls on the shared
  session are serialized.

### 5. Measurements

- Model load time (session creation), and per-candidate time for preprocessing,
  inference and the stacker, measured with `performance.now()`. Shown under
  "Technical details" and recorded in testing.
- Memory: JS heap (`performance.memory`) before and after load, and the
  WebAssembly memory size, captured by test-harness instrumentation only.

### 6. Validation (implementation, not science)

- **E1.** Browser score vs `src/hybrid_e2.py` on authorized real PSC candidates,
  fetched live in the browser and compared with the Python reference on the same
  plots' local cached copies. AO327 and GBNCC, known pulsar, RFI and noise. About 12
  candidates, no batch fetching. Tolerance 1e-4.
- **E2.** GBT 820 candidates: score withheld by default; "Compute anyway" works and
  is labelled.
- **E3.** Failure handling: missing runtime, unsupported plots, rapid switching.
- **E4.** Chrome, Edge and Brave where they can be driven; the owner signs in or
  loads the extension when needed.
- **Scientific validation is unchanged.** The evidence for the score remains
  EXP-011's, on reused data, until a new-data test.
