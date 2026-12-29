// Milestone 5: the EXP-016-selected hybrid_area_rownorm_v1 is deployed, hybrid_E2 is kept as
// the rollback model, and model files are loaded only after their sha256 is checked.
//
// The deployed model's ONNX file, stacker and score reference are fitted on PSC data, so
// they are built locally (python scripts/export_extension_model.py) and not committed.
// Tests that need them are skipped, with the reason, when they are absent; the rollback
// model's files are committed, so its tests always run.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import reference from "../src/core/reference_v1.json" with { type: "json" };
import { FEATURE_VERSION, candidateFeatures } from "../src/core/features.js";
import { stackerInput, stackerScore, surveyIndicator, validateStacker } from "../src/core/hybrid.js";
import { sha256Hex, verifiedBytes } from "../src/core/integrity.js";
import { MODELS, ROLLBACK_MODEL as LIVE_ROLLBACK, modelKey, referenceMatches } from "../src/core/model_config.js";
import { FACTORIES, loadModel } from "../src/core/model_loader.js";
import { validatePayload } from "../src/core/payload.js";
import { AREA_ROWNORM_SIZE, areaRownormInput, rownorm } from "../src/core/preprocess_area_rownorm.js";
import { createAnalysisService } from "../src/core/service.js";

// The two models of Milestone 5. hybrid_dm_v2 replaced the first on 2026-12-29 (m8.test.mjs);
// both are kept and still have to work.
const DEPLOYED_MODEL = MODELS.hybrid_area_rownorm_v1;
const ROLLBACK_MODEL = MODELS.hybrid_E2;

const root = fileURLToPath(new URL("..", import.meta.url));
const read = (p) => readFileSync(join(root, p));
const readJson = (p) => JSON.parse(read(p));
const sha256 = (p) => createHash("sha256").update(read(p)).digest("hex");
const readFile = async (p) => new Uint8Array(read(p)); // rejects (throws) when missing, like the panel's reader

const payloads = Object.fromEntries(readJson("tests/fixtures/features_v1.json").cases.map((c) => [c.name, c.payload]));
const fixtures = readJson("tests/fixtures/hybrid_area_rownorm_v1.json");
const e2Fixtures = readJson("tests/fixtures/hybrid_e2_v1.json");
const withTelescope = (p, telescope) => ({ ...p, meta: { ...p.meta, telescope } });
const payloadFor = (c) => (c.name === "unseen_telescope" ? withTelescope(payloads.narrow_pulse_200_bins, "FAST") : c.payload ?? payloads[c.name]);

const deployedFiles = [DEPLOYED_MODEL.files.onnx, DEPLOYED_MODEL.files.stacker, DEPLOYED_MODEL.files.scoreReference];
const deployedBuilt = deployedFiles.every((p) => existsSync(join(root, p)));
const notBuilt = !deployedBuilt && `the deployed model's local files are not built (${DEPLOYED_MODEL.build})`;

let ort = null;
try {
  ort = await import("onnxruntime-web");
  ort.env.wasm.numThreads = 1;
} catch {
  // Not installed: run `npm ci` in extension/. Reported as skipped below.
}
const noOrt = !ort && "onnxruntime-web not installed (npm ci)";

// --- configuration -------------------------------------------------------------------------

test("M5: hybrid_area_rownorm_v1 is the rollback model, and every model is configured completely", () => {
  assert.equal(LIVE_ROLLBACK, DEPLOYED_MODEL);
  assert.equal(DEPLOYED_MODEL.scorer, "hybrid_area_rownorm_v1");
  assert.equal(ROLLBACK_MODEL.scorer, "hybrid_E2");
  assert.notEqual(DEPLOYED_MODEL, ROLLBACK_MODEL);
  for (const m of Object.values(MODELS)) {
    assert.ok(Object.isFrozen(m) && Object.isFrozen(m.files) && Object.isFrozen(m.artifacts), m.scorer);
    assert.ok(FACTORIES[m.scorer], `a factory for ${m.scorer}`);
    for (const key of ["onnx_sha256", "stacker_sha256", "score_reference_sha256"]) assert.match(m.artifacts[key], /^[0-9a-f]{64}$/, `${m.scorer} ${key}`);
  }
  assert.equal(DEPLOYED_MODEL.committed, false, "fitted on PSC data: not committed (DATA_USE.md)");
  assert.equal(ROLLBACK_MODEL.committed, true);
});

test("M5: the committed model card names the configured artifacts", () => {
  const card = readJson(DEPLOYED_MODEL.files.card);
  assert.equal(card.scorer, DEPLOYED_MODEL.scorer);
  assert.equal(card.cnn.onnx_sha256, DEPLOYED_MODEL.artifacts.onnx_sha256);
  assert.equal(card.stacker.sha256, DEPLOYED_MODEL.artifacts.stacker_sha256);
  assert.equal(card.score_reference.sha256, DEPLOYED_MODEL.artifacts.score_reference_sha256);
  assert.match(card.status, /not a probability/);
  assert.match(card.selection, /exploratory/i);
  assert.match(card.selection, /not independently validated/i);
  for (const k of ["P1_stacker_copy_and_json_math_vs_frozen_max_abs", "P3_exported_path_vs_frozen_score_max_abs", "P4_held_out_vs_exp015_test_scores_max_abs"]) {
    assert.ok(card.parity[k] <= 1e-4, `${k} ${card.parity[k]}`);
  }
});

test("M5: rollback (hybrid_E2) files are the committed, unchanged Milestone 2-4 files", () => {
  assert.equal(sha256(ROLLBACK_MODEL.files.onnx), ROLLBACK_MODEL.artifacts.onnx_sha256);
  assert.equal(sha256(ROLLBACK_MODEL.files.stacker), ROLLBACK_MODEL.artifacts.stacker_sha256);
  assert.equal(sha256(ROLLBACK_MODEL.files.scoreReference), ROLLBACK_MODEL.artifacts.score_reference_sha256);
  assert.equal(ROLLBACK_MODEL.artifacts.onnx_sha256, "78b88d0f84d42e2865b6124e37a825d4404e1419764dd686b0acc53de53b7aef");
  assert.equal(ROLLBACK_MODEL.artifacts.stacker_sha256, "2b8b811066f2cfb6ccc7df8fe7fcb979a967d29e033e3dfdb86c46914377507c");
});

test("M5: deployed local files match the configuration and each other", { skip: notBuilt }, () => {
  assert.equal(sha256(DEPLOYED_MODEL.files.onnx), DEPLOYED_MODEL.artifacts.onnx_sha256);
  assert.equal(sha256(DEPLOYED_MODEL.files.stacker), DEPLOYED_MODEL.artifacts.stacker_sha256);
  assert.equal(sha256(DEPLOYED_MODEL.files.scoreReference), DEPLOYED_MODEL.artifacts.score_reference_sha256);
  const stacker = readJson(DEPLOYED_MODEL.files.stacker);
  assert.doesNotThrow(() => validateStacker(stacker, FEATURE_VERSION, DEPLOYED_MODEL.scorer));
  assert.equal(stacker.source_run, DEPLOYED_MODEL.sourceRun);
  const ref = readJson(DEPLOYED_MODEL.files.scoreReference);
  assert.ok(referenceMatches(ref, { id: DEPLOYED_MODEL.scorer, artifacts: DEPLOYED_MODEL.artifacts }));
  assert.ok(!referenceMatches(ref, { id: ROLLBACK_MODEL.scorer, artifacts: ROLLBACK_MODEL.artifacts }));
});

test("M5: the fixtures were made from the configured artifacts", () => {
  assert.equal(fixtures.model, DEPLOYED_MODEL.scorer);
  assert.equal(fixtures.onnx_sha256, DEPLOYED_MODEL.artifacts.onnx_sha256);
  assert.equal(fixtures.stacker_sha256, DEPLOYED_MODEL.artifacts.stacker_sha256);
  assert.ok(fixtures.cases.some((c) => c.name === "zero_mad_rows") && fixtures.cases.some((c) => c.name === "masked_channels_gbncc_like"));
});

// --- preprocessing parity (no model files needed) -------------------------------------------------

test("M5 rownorm: blank rows are neutral, zero-MAD rows fall back to the standard deviation, z is clipped", () => {
  const [blank, spike, wide] = rownorm([
    [3, 3, 3, 3],
    [2, 2, 2, 9],
    [0, 1, 2, 1000],
  ]);
  assert.deepEqual(blank, [0.25, 0.25, 0.25, 0.25]);
  // MAD 0 -> std of [2,2,2,9] = sqrt(9.1875); z(9) = 7 / 3.0311 = 2.309
  assert.ok(Math.abs(spike[3] - (7 / Math.sqrt(9.1875) + 4) / 16) < 1e-12);
  assert.equal(spike[0], 0.25);
  assert.equal(wide[3], 1, "clipped at z = 12");
  for (const row of [blank, spike, wide]) for (const v of row) assert.ok(v >= 0 && v <= 1);
});

test("M5 rownorm: the selection median gives exactly the sorted-median result (random rows with ties)", () => {
  const sortMedian = (xs) => {
    const s = Float64Array.from(xs).sort();
    const n = s.length;
    return n % 2 ? s[n >> 1] : (s[(n >> 1) - 1] + s[n >> 1]) / 2;
  };
  const reference = (row) => {
    if (Math.max(...row) - Math.min(...row) === 0) return row.map(() => 0.25);
    const med = sortMedian(row);
    let scale = 1.4826 * sortMedian(row.map((v) => Math.abs(v - med)));
    if (!(scale > 1e-12)) {
      const mean = row.reduce((a, b) => a + b, 0) / row.length;
      const std = Math.sqrt(row.reduce((a, v) => a + (v - mean) ** 2, 0) / row.length);
      scale = std > 1e-12 ? std : 1;
    }
    return row.map((v) => (Math.min(Math.max((v - med) / scale, -4), 12) + 4) / 16);
  };
  let seed = 12345;
  const rand = () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31);
  for (let t = 0; t < 2000; t++) {
    const n = 1 + Math.floor(rand() * 64);
    const row = Array.from({ length: n }, () => (rand() < 0.3 ? Math.round(rand() * 3) : rand() * 10 - 5));
    assert.deepEqual(rownorm([row])[0], reference(row), `trial ${t}`);
  }
});

for (const c of fixtures.cases.filter((x) => x.available)) {
  test(`M5 P4 CNN input matches src/exp015/preprocess.py (area32_rownorm): ${c.name}`, () => {
    const p = validatePayload(payloadFor(c));
    const tensor = areaRownormInput(p.FvP, p.TvP);
    assert.equal(tensor.length, 2 * AREA_ROWNORM_SIZE * AREA_ROWNORM_SIZE);
    let worst = 0;
    tensor.forEach((v, i) => (worst = Math.max(worst, Math.abs(v - c.tensor[i]))));
    assert.ok(worst <= 1e-6, `max |diff| ${worst}`);
  });
}

test("M5 P5 stacker arithmetic matches Python on every fixture", { skip: notBuilt }, () => {
  const stacker = readJson(DEPLOYED_MODEL.files.stacker);
  for (const c of fixtures.cases.filter((x) => x.available)) {
    const p = validatePayload(payloadFor(c));
    const x = stackerInput(c.cnn_pulsar_log_odds, candidateFeatures(p), surveyIndicator(p.meta.telescope, stacker));
    x.forEach((v, i) => assert.ok(Math.abs(v - c.stacker_input[i]) <= 1e-9, `${c.name} input ${i}: ${v} vs ${c.stacker_input[i]}`));
    assert.ok(Math.abs(stackerScore(stacker, x) - c.score) <= 1e-9, c.name);
  }
});

// --- integrity -------------------------------------------------------------------------------------

test("M5 integrity: sha256 in Web Crypto equals node:crypto, and a changed byte is refused", async () => {
  const bytes = new Uint8Array(read(ROLLBACK_MODEL.files.stacker));
  assert.equal(await sha256Hex(bytes), ROLLBACK_MODEL.artifacts.stacker_sha256);
  const tampered = bytes.slice();
  tampered[10] ^= 1;
  await assert.rejects(verifiedBytes(tampered, ROLLBACK_MODEL.artifacts.stacker_sha256, "the stacker"), /not the tested version/);
  await assert.rejects(verifiedBytes(bytes, "not-a-hash", "the stacker"), /no expected sha256/);
});

test("M5 loader: a tampered model file is refused before any session is created", async () => {
  const fakeOrt = { InferenceSession: { create: () => assert.fail("must not create a session") } };
  const tamperedRead = async (p) => {
    const b = await readFile(p);
    if (p === ROLLBACK_MODEL.files.onnx) b[100] ^= 1;
    return b;
  };
  await assert.rejects(loadModel(ROLLBACK_MODEL, { ort: fakeOrt, readFile: tamperedRead }), /hybrid_E2 model file is not the tested version/);
});

test("M5 loader: a missing local build says how to build it; a stacker for another model is refused", async () => {
  const fakeOrt = { InferenceSession: { create: () => assert.fail("must not create a session") } };
  const missing = async () => {
    throw new Error("ENOENT");
  };
  await assert.rejects(loadModel(DEPLOYED_MODEL, { ort: fakeOrt, readFile: missing }), /not installed in this build.*python scripts\/export_extension_model\.py/);
  // The rollback stacker under the deployed name: the hash check catches it first.
  const swapped = async (p) => readFile(p === DEPLOYED_MODEL.files.stacker ? ROLLBACK_MODEL.files.stacker : p === DEPLOYED_MODEL.files.onnx ? ROLLBACK_MODEL.files.onnx : p);
  const sameHashes = { ...DEPLOYED_MODEL, artifacts: { ...ROLLBACK_MODEL.artifacts } };
  await assert.rejects(loadModel(sameHashes, { ort: fakeOrt, readFile: swapped }), /stacker does not match the model configuration/);
});

test("M5 loader: without its score reference the model still loads, with no held-out comparison", { skip: noOrt }, async () => {
  const noReference = async (p) => {
    if (p === ROLLBACK_MODEL.files.scoreReference) throw new Error("ENOENT");
    return readFile(p);
  };
  const scorer = await loadModel(ROLLBACK_MODEL, { ort, readFile: noReference });
  assert.equal(scorer.scoreReference, null);
  const service = createAnalysisService({ reference, scoreReference: null, fetchPlot: async () => structuredClone(payloads.narrow_pulse_200_bins), getScorer: async () => scorer });
  const result = await service.analyze("1", { computeWithheld: true });
  assert.equal(result.score.available, true);
  assert.equal(result.score.interpretation, null);
  await scorer.dispose();
});

// --- full path with ONNX Runtime Web (the runtime the browser bundles) -------------------------------

const logitClose = (a, b) => Math.abs(a - b) <= 1e-4 * Math.max(1, Math.abs(b));

test("M5 P6 deployed model through the real loader matches Python: logits and final scores", { skip: notBuilt || noOrt }, async () => {
  const scorer = await loadModel(DEPLOYED_MODEL, { ort, readFile });
  assert.equal(scorer.id, "hybrid_area_rownorm_v1");
  for (const c of fixtures.cases) {
    const p = validatePayload(payloadFor(c));
    const result = await scorer.score({ payload: p, features: candidateFeatures(p), summary: { telescope: p.meta.telescope } });
    assert.equal(result.available, c.available, c.name);
    if (!c.available) {
      assert.match(result.reason, /trained only on Arecibo \(AO327\) and GBT \(GBNCC\)/);
      continue;
    }
    result.details.cnnLogits.forEach((v, i) => assert.ok(logitClose(v, c.cnn_logits[i]), `${c.name} logit ${i}: ${v} vs ${c.cnn_logits[i]}`));
    assert.ok(Math.abs(result.value - c.score) <= 1e-4, `${c.name}: ${result.value} vs ${c.score}`);
    assert.equal(result.kind, "priority-score");
    assert.match(result.label, /experimental/i);
    assert.doesNotMatch(result.label, /probab/i);
    // The only mention of probability is the disclaimer.
    assert.deepEqual(result.notes.join(" ").match(/[^.]*probab[^.]*/gi).map((s) => s.trim()), ["Not a probability"]);
    assert.ok(result.notes.some((n) => /Not a probability/.test(n)));
    assert.ok(result.notes.some((n) => /EXP-016/.test(n) && /exploratory/.test(n) && /not confirmed on new data/.test(n)));
    assert.equal(result.details.model, "hybrid_area_rownorm_v1");
  }
  await scorer.dispose();
});

test("M5 deployed model through the service: held-out comparison from its own reference, separate cache key", { skip: notBuilt || noOrt }, async () => {
  const deployed = await loadModel(DEPLOYED_MODEL, { ort, readFile });
  const rollback = await loadModel(ROLLBACK_MODEL, { ort, readFile });
  assert.notEqual(modelKey(deployed), modelKey(rollback));
  const payload = () => structuredClone(payloads.masked_channels_gbncc_like);
  for (const scorer of [deployed, rollback]) {
    const service = createAnalysisService({ reference, scoreReference: null, fetchPlot: async () => payload(), getScorer: async () => scorer });
    const result = await service.analyze("1", { computeWithheld: true });
    assert.equal(result.score.available, true, scorer.id);
    assert.ok(result.score.interpretation, `${scorer.id}: interpretation from its own reference`);
    assert.ok(!result.score.minorWarnings.some((w) => w.code === "reference-mismatch"), scorer.id);
  }
  // The rollback model's reference never interprets the deployed model's score.
  const crossed = createAnalysisService({ reference, scoreReference: rollback.scoreReference, fetchPlot: async () => payload(), getScorer: async () => ({ ...deployed, scoreReference: null }) });
  const crossedResult = await crossed.analyze("1", { computeWithheld: true });
  assert.equal(crossedResult.score.interpretation, null);
  assert.ok(crossedResult.score.minorWarnings.some((w) => w.code === "reference-mismatch"));
  await deployed.dispose();
  await rollback.dispose();
});

test("M5 rollback: hybrid_E2 through the real loader still reproduces its Milestone 2 fixtures", { skip: noOrt }, async () => {
  const scorer = await loadModel(ROLLBACK_MODEL, { ort, readFile });
  assert.equal(scorer.id, "hybrid_E2");
  assert.ok(referenceMatches(scorer.scoreReference, scorer));
  for (const c of e2Fixtures.cases) {
    const p = validatePayload(c.name === "unseen_telescope" ? withTelescope(payloads.narrow_pulse_200_bins, "FAST") : payloads[c.name]);
    const result = await scorer.score({ payload: p, features: candidateFeatures(p), summary: { telescope: p.meta.telescope } });
    assert.equal(result.available, c.available, c.name);
    if (c.available) assert.ok(Math.abs(result.value - c.score) <= 1e-4, `${c.name}: ${result.value} vs ${c.score}`);
  }
  await scorer.dispose();
});

test("M5: the panel loads DEPLOYED_MODEL through the hash-checking loader", () => {
  const runtime = read("src/sidepanel/model_runtime.js").toString();
  assert.match(runtime, /loadModel\(DEPLOYED_MODEL, \{ ort: await runtime\(\), readFile: readPackaged \}\)/);
  assert.doesNotMatch(runtime, /import stacker from/, "no static import of a model file (the deployed files may be absent in a fresh clone)");
  const panel = read("src/sidepanel/sidepanel.js").toString();
  assert.doesNotMatch(panel, /score_reference_v1\.json/, "the reference comes with the loaded model");
});
