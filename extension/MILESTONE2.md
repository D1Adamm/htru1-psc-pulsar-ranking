# Milestone 2: hybrid_E2 prepared for local browser inference

## Plan (written 2026-12-01, before any artifact was produced)

### What is being deployed

EXP-011's pre-specified rule chose `hybrid_E2` as the extension's first scorer. In
EXP-011, `hybrid_E2` is not one model but 15 pairs, one per fold and assignment:

1. An **E2 CNN** (`ThreeClassCNN`, random initialization, EXP-009 recipe: Adam,
   lr 1e-3, batch 32, 40 epochs, class-weighted cross-entropy, epoch chosen by
   validation accuracy). It is trained on three folds, with the epoch chosen on the
   validation fold. Input is `arrays_to_tensor` (bilinear 2 × 32 × 32,
   per-channel min-max), unchanged since EXP-009.
2. A **stacker**: `StandardScaler`, then three-class `LogisticRegression(C=1,
   lbfgs)`, with EXP-009 unit-balanced sample weights. It is fit on the same
   validation fold's non-uncertain rows.
   - Input order: `[CNN pulsar log-odds, duty_native, duty_area32, profile_snr,
     fvp_coherence, fvp_coverage, tvp_coherence, tvp_persistence, survey]`.
   - `survey` is 1 for GBNCC and 0 for AO327.
   - Output: pulsar log-odds, `log P(pulsar) − log(P(rfi) + P(noise))`.

### Decision: reuse one evaluated pair; no retraining

- **Deploy the pair from run `E2_a0_f0_s42`.** That is assignment 0, test fold 0,
  the first run in the pre-specified EXP-009 plan. It is chosen by position, **not**
  by test performance, so no held-out result is used to pick it.
- **The checkpoint is reused as is.** Its sha256 is checked against the run's
  metadata.
- **The stacker is refit deterministically**, with the EXP-011 code and data. It must
  reproduce EXP-011's stored `hybrid_E2` test scores for that run; if it doesn't,
  the export stops.
- **Why not retrain on all the data:** a model fit on all 2,746 rows would be a
  different model from any EXP-011 evaluated, and nothing would be left to check it
  against. The deployed pair saw folds 2–4 (training) and fold 1 (validation and
  stacker). Fold 0 remains its untouched test fold, so EXP-011's held-out
  boundaries are kept exactly.
- **Cost of this choice:** the model learned from about 60% of the labelled rows
  plus about 20% for the stacker. A model trained on all the data would need its own
  evaluation, on new data.
- **Not changed:** EXP-009, EXP-010 and EXP-011 code, outputs and records; the
  architecture; the input preprocessing; the stacker features and their order.

### Export and parity checks (each must pass, or the export stops)

| # | Check | Tolerance |
|---|---|---|
| P1 | Refit stacker vs EXP-011 stored `hybrid_E2` scores, run's test rows | 1e-5 (CSV stored to 6 decimals) |
| P2 | ONNX Runtime (Python) vs PyTorch CNN logits, all 2,746 local rows | 1e-4 |
| P3 | End-to-end deployed score (ONNX logits, unrounded) vs EXP-011 stored score, run's test rows | 1e-3 (EXP-011 rounded logits to 6 decimals before stacking) |
| P4 | JavaScript bilinear preprocessing vs `arrays_to_tensor`, synthetic fixtures | 1e-6 per pixel |
| P5 | JavaScript stacker vs Python, synthetic fixtures | 1e-9 |
| P6 | ONNX Runtime Web (in Node) logits and final score vs Python, synthetic fixtures | 1e-4 |
| P7 | Extension loaded in a Chromium browser: runtime loads under the extension CSP and scores a synthetic candidate the same as P6 | 1e-4 |

Real PSC rows are used only locally (P2, P3). Committed fixtures are synthetic.

### Runtime packaging

- **ONNX Runtime Web 1.31.1, wasm backend, single thread, no proxy worker.** It is
  bundled from the npm package into `extension/vendor/ort/`, with pinned sha256
  hashes. It is never loaded from a CDN.
- **The vendored files (about 14 MB) are not committed.** `npm ci && npm run vendor`
  recreates them and verifies the hashes.
- **The only CSP change:** add `'wasm-unsafe-eval'` to `script-src` for extension
  pages. `connect-src 'self'` stays, so the runtime cannot reach the network.
- **Survey indicator:** taken from the telescope (`GBT` → 1, `Arecibo` → 0). For any
  other telescope the scorer returns no score. The coverage warnings already flag
  other bands, such as GBT 820 MHz.

### Scope

- Milestone 2 makes the scorer work and proves parity. **The panel keeps showing no
  model score to reviewers.** Displaying the score (rank against known pulsars,
  wording, gating on coverage warnings) is Milestone 3.
- The scorer can be exercised in the synthetic preview with `&scorer=hybrid_E2`.
- The score is an **experimental priority score**. It is not calibrated and must
  never be presented as a probability.

## Results (2026-12-01)

All seven pre-specified parity checks passed. The plan above was followed with no
changes.

| # | Check | Tolerance | Result |
|---|---|---|---|
| P1 | Refit stacker vs EXP-011 stored scores, 522 test rows of the run | 1e-5 | **5.0e-7**. The JSON arithmetic matches sklearn to 7e-15 |
| P2 | ONNX Runtime (Python) vs PyTorch logits, all 2,746 local rows | 1e-4 | **9.3e-6** |
| P3 | Deployed end-to-end score vs EXP-011, 522 test rows | 1e-3 | **2.4e-6** |
| P4 | JavaScript CNN input vs `arrays_to_tensor`, 12 synthetic candidates (24,576 pixels) | 1e-6 | **1.8e-7** |
| P5 | JavaScript stacker vs Python, 12 synthetic candidates | 1e-9 | **3.6e-15** |
| P6 | ONNX Runtime Web (Node) vs Python: logits / final score | 1e-4 | **4.2e-6 / 1.9e-6** |
| P7 | Extension in headless Brave: vendored runtime under the extension CSP, 12 synthetic previews | 1e-4 | **1.8e-6**; no console errors; no requests outside the extension |

**Two further observations:**
- The PyTorch log-odds also match the EXP-009 stored test scores to 5.5e-6.
- If the runtime is not vendored, the scorer fails safely. The browser only tries
  the missing local file (no external fallback), and the panel shows no score with
  the install instruction.

### What was built

| Piece | Where |
|---|---|
| Python reference scorer: the definition the browser must match | `src/hybrid_e2.py` |
| Export with checks P1–P3; refuses to overwrite | `scripts/export_hybrid_e2.py` |
| CNN as ONNX (opset 17, 1.07 MB), stacker, model card | `extension/models/hybrid_e2/` |
| CNN input preprocessing in JavaScript (PyTorch float32 bilinear and min-max) | `extension/src/core/preprocess.js` |
| Stacker arithmetic and stacker-file validation | `extension/src/core/hybrid.js` |
| `hybrid_E2` scorer, with the runtime injected | `extension/src/core/scorers/hybrid_e2.js` |
| Local ONNX Runtime loader (single thread, no proxy) | `extension/src/sidepanel/hybrid_runtime.js` |
| Pinned runtime vendoring with sha256 checks | `extension/tools/vendor-ort.mjs`, `extension/vendor-ort.lock.json` |
| Synthetic fixtures | `scripts/make_hybrid_e2_fixtures.py`, `extension/tests/fixtures/hybrid_e2_v1.json` |
| Tests | `extension/tests/hybrid.test.mjs`, the additions to `security.test.mjs`, `tests/test_hybrid_e2.py`, `tests/test_extension.py` |

### Implementation decisions

- **Runtime version.** ONNX Runtime 1.31.1 is used for both Python and the browser
  (released 2026-10-26), so parity is tested against one runtime version. `onnx`
  is 1.23.2.
- **Runtime build.** `ort.wasm.bundle.min.mjs` is the wasm-only ES module with its
  glue code built in. Only the `.wasm` binary is loaded beside it. The WebGPU and
  WebNN builds are not shipped.
- **Single thread.** Threads would need cross-origin isolation and worker scripts.
  The model takes milliseconds, so threading buys nothing.
- **Vendored files are not committed** (about 15 MB). `npm ci` installs the exact
  version from `package-lock.json`, and `npm run vendor` copies the two files only
  if their sha256 matches the lock. The security test re-checks the hashes whenever
  the files are present.
- **CSP.** The only change is `'wasm-unsafe-eval'` in `script-src` for extension
  pages. `connect-src 'self'` is unchanged, so neither the runtime nor the panel can
  reach the network. The content script and its single PSC fetch are untouched.
- **Survey indicator from the telescope.** `GBT` → 1, `Arecibo` → 0; any other
  telescope gets no score. GBT data from other receivers, such as 820 MHz, still
  gets the indicator 1, but the coverage warnings already flag the band. Milestone 3
  should decide whether to withhold the score there.
- **Logit precision.** EXP-011 fit the stacker on CNN logits rounded to 6 decimals,
  as stored in `scores.csv`; the browser uses unrounded logits. The effect is
  measured by P3 (2.4e-6).
- **Default scorer.** The panel still uses `indicators-only`. The model runs only in
  the synthetic preview with `&scorer=hybrid_E2`. Turning it on for reviewers, and
  deciding how to show it, is Milestone 3.

### Limitations

- **The score is uncalibrated pulsar log-odds from one model pair**, trained on about
  60% of the labelled rows. It is a ranking signal, not a probability, and its
  scale has no meaning outside comparison with other candidates.
- **The evidence is EXP-011's**, on reused AO327/GBNCC data with limited RFI types
  and noise from one night per survey. The deployed pair's only untouched data is
  fold 0 of assignment 0, which EXP-011 already reported as part of its pooled
  evaluation. Nothing here is new validation.
- **Parity on real PSC data was checked in Python only** (P2 and P3, all local rows).
  The JavaScript path was checked on synthetic candidates (P4–P7) plus the 7 live
  candidates from Milestone 1's feature check. It has not yet been run end to end on
  live PSC candidates in the browser.
- **Distribution question.** The ONNX weights were trained on PSC data. Whether
  distributing them needs PSC's permission belongs with the open `DATA_USE.md`
  question.
- **Live testing scope.** Chrome and Edge were not tested live. P7 used headless
  Brave with the same Chromium extension APIs.

### Remaining work (Milestone 3, not started)

- Turn on `hybrid_E2` in the live panel for reviewers, with a clear "experimental
  priority score" presentation, such as rank against known pulsars in training.
- Decide how coverage warnings gate or qualify the score (other telescopes, other
  bands, unseen shapes).
- Run the live browser path on real PSC candidates and compare with
  `src/hybrid_e2.py` on the same plots.
- Test Chrome and Edge.
