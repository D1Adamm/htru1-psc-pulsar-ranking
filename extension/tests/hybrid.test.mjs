// hybrid_E2 parity: JavaScript preprocessing, stacker and (with ONNX Runtime Web) the
// full score must match the Python reference (src/hybrid_e2.py) on synthetic fixtures.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import stacker from "../models/hybrid_e2/stacker.json" with { type: "json" };
import { FEATURE_VERSION, candidateFeatures } from "../src/core/features.js";
import { pulsarLogOdds, stackerInput, stackerScore, surveyIndicator, validateStacker } from "../src/core/hybrid.js";
import { validatePayload } from "../src/core/payload.js";
import { bilinearResize, cnnInput } from "../src/core/preprocess.js";
import { createHybridE2Scorer } from "../src/core/scorers/hybrid_e2.js";

const read = (path) => readFileSync(new URL(path, import.meta.url));
const payloads = Object.fromEntries(JSON.parse(read("./fixtures/features_v1.json")).cases.map((c) => [c.name, c.payload]));
const fixtures = JSON.parse(read("./fixtures/hybrid_e2_v1.json"));
const scored = fixtures.cases.filter((c) => c.available);
const payloadFor = (c) => (c.name === "unseen_telescope" ? { ...payloads.narrow_pulse_200_bins, meta: { ...payloads.narrow_pulse_200_bins.meta, telescope: "FAST" } } : payloads[c.name]);
const onnxBytes = read("../models/hybrid_e2/cnn_e2.onnx");

test("fixtures were made from the committed model files", () => {
  assert.equal(createHash("sha256").update(onnxBytes).digest("hex"), fixtures.onnx_sha256);
  assert.equal(createHash("sha256").update(read("../models/hybrid_e2/stacker.json")).digest("hex"), fixtures.stacker_sha256);
});

test("stacker file matches the features this code computes", () => {
  assert.doesNotThrow(() => validateStacker(stacker, FEATURE_VERSION));
  assert.throws(() => validateStacker({ ...stacker, feature_version: "other" }, FEATURE_VERSION));
  assert.throws(() => validateStacker({ ...stacker, features: [...stacker.features].reverse() }, FEATURE_VERSION));
});

for (const c of scored) {
  test(`P4 CNN input matches arrays_to_tensor: ${c.name}`, () => {
    const p = validatePayload(payloadFor(c));
    const tensor = cnnInput(p.FvP, p.TvP);
    let worst = 0;
    tensor.forEach((v, i) => (worst = Math.max(worst, Math.abs(v - c.tensor[i]))));
    assert.ok(worst <= 1e-6, `max |diff| ${worst}`);
  });

  test(`P5 stacker matches Python: ${c.name}`, () => {
    const p = validatePayload(payloadFor(c));
    const x = stackerInput(c.cnn_pulsar_log_odds, candidateFeatures(p), surveyIndicator(p.meta.telescope, stacker));
    x.forEach((v, i) => assert.ok(Math.abs(v - c.stacker_input[i]) <= 1e-9, `input ${i}: ${v} vs ${c.stacker_input[i]}`));
    assert.ok(Math.abs(stackerScore(stacker, x) - c.score) <= 1e-9);
    assert.ok(Math.abs(pulsarLogOdds(c.cnn_logits) - c.cnn_pulsar_log_odds) <= 1e-12);
  });
}

test("bilinear resize handles upsampling (6 rows) and identity sizes", () => {
  const grid = bilinearResize([[0, 1], [2, 3]], 4);
  assert.equal(grid.length, 4);
  assert.deepEqual(grid[0], [0, 0.25, 0.75, 1]);
  const same = Array.from({ length: 32 }, (_, r) => Array.from({ length: 32 }, (_, c) => r * 32 + c));
  assert.deepEqual(bilinearResize(same), same);
});

test("survey indicator: GBT 1, Arecibo 0, anything else none", () => {
  assert.equal(surveyIndicator("GBT", stacker), 1);
  assert.equal(surveyIndicator(" Arecibo ", stacker), 0);
  assert.equal(surveyIndicator("FAST", stacker), null);
  assert.equal(surveyIndicator("", stacker), null);
});

// --- With ONNX Runtime Web (the runtime the browser bundles), run in Node ------------------

let ort = null;
try {
  ort = await import("onnxruntime-web");
} catch {
  // Not installed: run `npm ci` in extension/. Reported as skipped below.
}

test("P6 ONNX Runtime Web logits and final scores match Python", { skip: !ort && "onnxruntime-web not installed (npm ci)" }, async () => {
  ort.env.wasm.numThreads = 1;
  const scorer = createHybridE2Scorer({ ort, model: new Uint8Array(onnxBytes), stacker });
  for (const c of fixtures.cases) {
    const p = validatePayload(payloadFor(c));
    const result = await scorer.score({ payload: p, features: candidateFeatures(p), summary: { telescope: p.meta.telescope } });
    assert.equal(result.available, c.available, c.name);
    if (!c.available) continue;
    result.details.cnnLogits.forEach((v, i) => assert.ok(Math.abs(v - c.cnn_logits[i]) <= 1e-4, `${c.name} logit ${i}: ${v} vs ${c.cnn_logits[i]}`));
    assert.ok(Math.abs(result.value - c.score) <= 1e-4, `${c.name}: ${result.value} vs ${c.score}`);
    assert.equal(result.kind, "priority-score");
    assert.match(result.label, /experimental/i);
    assert.doesNotMatch(result.label, /probab/i);
  }
});
