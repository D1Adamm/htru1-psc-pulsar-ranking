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

## Results (2026-12-01)

The plan above was implemented without changes. No model was retrained, and the
artifacts are byte-identical to Milestone 2's: the hashes are checked by tests, and
the score reference records them.

### Implementation validation

| # | Check | Where | Result |
|---|---|---|---|
| E1 | Browser vs Python, **live PSC candidates** through the reviewer path (open the candidate page; the panel analyzes automatically) | Chrome 158, signed in | **12 candidates** (AO327 and GBNCC × known pulsar, RFI, noise, 2 each): score max \|diff\| **9.3e-7**, CNN logits **1.9e-6** (tolerance 1e-4) |
| E1′ | Same, synthetic candidates | headless Brave | 12 cases, max \|diff\| 1.8e-6 |
| E2 | GBT 820 MHz candidate | Chrome, live | Score **withheld** (major: band 720–920 MHz); indicators and plots shown. "Compute anyway" gives an out-of-coverage score with no held-out comparison |
| E2′ | Unknown telescope | headless Brave | Withheld (telescope-unseen, band-unseen) |
| E3 | Single-pulse plot | Chrome, live | "This is a single-pulse plot …"; previous result hidden |
| E3 | Missing runtime files | headless Brave | "No model score: the model runtime is not installed …"; all 5 indicators shown |
| E3 | Four candidate clicks within milliseconds; two navigations 0.3 s apart | Chrome, live | Only the last request's result, status and highlight shown; no stale result |
| E3 | Model load failure, inference failure, serialized inference | unit tests (fake runtime) | Specific reasons, retry after a load failure, never two inferences at once |
| E4 | Toolbar button opens the panel | Chrome, by the owner | Works |
| — | Side panel network traffic (reload, then 3 analyses) | Chrome, live | 24 requests, **all extension files**; nothing outside the extension |
| — | PSC tab during testing | Chrome, live | Plot JSON by GET only, no request bodies; no grading or posting URL; third-party requests only PSC's own Google Fonts |

### Performance

| Measurement | Value | How |
|---|---|---|
| Model load: runtime, wasm, ONNX session (once per panel) | 175 ms live in Chrome; 53–64 ms warm and 177 ms cold in headless Brave | `performance.now()` around runtime import and session creation |
| CNN input preparation | about 0.7 ms (median) | per candidate |
| CNN inference | about 0.5 ms median; up to 9 ms on the first call | per candidate |
| Stacker | < 0.1 ms | per candidate |
| Whole analysis: validation, features, input, inference, stacker, interpretation | 3.5 ms median, 18 ms max (Chrome, live); 4.1 / 15.6 ms (headless Brave) | per candidate, excluding the PSC fetch |
| Memory added by the model | JS heap +4.1 MB (2.6 → 6.7 MB after forced GC); WebAssembly memory 16 MB | headless Brave; WebAssembly memory read through test-harness instrumentation |

### Decisions

- **Interpretation source.** Only the deployed pair's own held-out fold, as planned.
  The 521 non-uncertain held-out rows give 58 units. Text comparisons appear for
  AO327 RFI (23), GBNCC known pulsars (12) and GBNCC RFI (12). The other classes say
  "too few to compare" and still show their dots.
- **Display.** One number to one decimal, with "Higher means look at it sooner …
  not a probability and not a classification". There is no colour scale, threshold
  or label.
- **Withheld scores stay one click away** ("Compute anyway"). When computed, the
  number is shown dimmed and struck through, with an out-of-coverage note and no
  comparison.
- **Warm start.** The model loads when the panel opens, so the first candidate
  doesn't wait for it. If loading fails, the analysis continues without a score.
- **Cache.** In-memory only, per panel. Keys include the scorer and whether the
  reviewer asked to compute a withheld score. Raw payloads are kept per plot so that
  "Compute anyway" doesn't fetch again.

### Implementation validation is not scientific validation

Everything above shows that the browser computes **the same number** as the Python
reference, quickly and safely. None of it shows the number is **useful on new PSC
data**. The scientific evidence is unchanged from EXP-011:
- reused AO327/GBNCC data;
- limited RFI types;
- noise from one night per survey;
- 9 labels awaiting expert review.

### Limitations and unresolved issues

- **Edge was not tested live**, and Brave was not tested live this milestone:
  - their test windows were open, but the extension was not loaded in Edge and
    neither was signed in;
  - Edge 158 does not accept `--load-extension`, so it needs a manual
    **Load unpacked**;
  - Brave was covered headlessly with synthetic candidates.
- **Small held-out reference.** AO327 known pulsars (7), AO327 noise (1) and GBNCC
  noise (3) are too few for text comparisons.
- **Candidates from the model's own training data** are compared against held-out
  examples just like new candidates, which flatters them. The panel can't tell which
  candidates were in training without shipping a list of PSC plot IDs, which
  `DATA_USE.md` currently rules out.
- **GBT 350 MHz data from another survey** with a band overlapping GBNCC's would be
  scored as GBNCC-like. The policy only checks telescope, band, shape and period.
- **Memory** was measured in headless Brave only. The WebAssembly memory figure comes
  from test-harness instrumentation, not from the product.

### Remaining work (not started)

- Live checks in Edge and Brave when the extension can be loaded and signed in.
- The new-data test (EXP-012 in the audit plan). It is the only way to establish
  whether the score helps reviewers.
- Resolve the `DATA_USE.md` permission question before sharing the extension or its
  model beyond the team.
