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
