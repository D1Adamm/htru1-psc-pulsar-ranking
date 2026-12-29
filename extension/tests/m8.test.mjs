// The EXP-018 retrained model (hybrid_dm_v2) is deployed and hybrid_area_rownorm_v1 is the
// rollback. Synthetic payloads only. The deployed model's files are committed, so a fresh
// clone can score plots.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { candidateFeatures } from "../src/core/features.js";
import { dmInputsMissing, dutyInterp, zeroDmRatio } from "../src/core/features_v2.js";
import { stackerLogits, stackerScore } from "../src/core/hybrid.js";
import { DEPLOYED_MODEL, MODELS, ROLLBACK_MODEL } from "../src/core/model_config.js";
import { loadModel } from "../src/core/model_loader.js";
import { validatePayload } from "../src/core/payload.js";
import { HYBRID_DM_FEATURES, dmModelInput, ensembleLogOdds } from "../src/core/scorers/hybrid_dm.js";
import { assess, explain, mixedSentence, reasons } from "../src/sidepanel/assess.js";

const root = fileURLToPath(new URL("..", import.meta.url));
const readJson = (p) => JSON.parse(readFileSync(join(root, p)));
const readFile = async (p) => new Uint8Array(readFileSync(join(root, p)));
const fixtures = readJson("tests/fixtures/hybrid_dm_v2.json");
const payloads = Object.fromEntries(["features_v1", "hybrid_area_rownorm_v1"].flatMap((f) => readJson(`tests/fixtures/${f}.json`).cases.filter((c) => c.payload).map((c) => [c.name, c.payload])));
const payloadOf = (name) => validatePayload({ ...payloads[name], meta: { ...fixtures.meta_defaults, ...payloads[name].meta } });

const files = DEPLOYED_MODEL.files;
const notBuilt = ![files.onnx, files.stacker, files.scoreReference].every((p) => existsSync(join(root, p))) && `the model's local files are not built (${DEPLOYED_MODEL.build})`;
let ort = null;
try {
  ort = await import("onnxruntime-web");
  ort.env.wasm.numThreads = 1;
} catch {
  // reported as skipped below
}

test("the retrained model is deployed and the previous one is the rollback", () => {
  assert.equal(DEPLOYED_MODEL, MODELS.hybrid_dm_v2);
  assert.equal(ROLLBACK_MODEL, MODELS.hybrid_area_rownorm_v1);
  assert.equal(DEPLOYED_MODEL.committed, true);
  for (const p of [files.onnx, files.stacker, files.scoreReference]) assert.ok(existsSync(join(root, p)), `${p} ships with the extension`);
  const card = readJson(files.card);
  assert.equal(card.cnn.onnx_sha256, DEPLOYED_MODEL.artifacts.onnx_sha256);
  assert.equal(card.stacker.sha256, DEPLOYED_MODEL.artifacts.stacker_sha256);
  assert.equal(card.score_reference.sha256, DEPLOYED_MODEL.artifacts.score_reference_sha256);
  assert.equal(fixtures.onnx_sha256, DEPLOYED_MODEL.artifacts.onnx_sha256);
  assert.equal(fixtures.stacker_sha256, DEPLOYED_MODEL.artifacts.stacker_sha256);
  assert.match(card.status, /not a probability/);
  assert.match(card.selection, /Not clearly better/);
  assert.doesNotMatch(JSON.stringify(card), /plot_id|"\d{7,9}"/);
});

for (const c of fixtures.cases) {
  test(`all 23 inputs match Python: ${c.name}`, () => {
    const p = payloadOf(c.name);
    const x = dmModelInput(ensembleLogOdds(c.cnn_logits), candidateFeatures(p), p);
    assert.equal(x.length, HYBRID_DM_FEATURES.length);
    x.forEach((v, i) => assert.ok(Math.abs(v - c.stacker_input[i]) <= 1e-9, `${HYBRID_DM_FEATURES[i]}: ${v} vs ${c.stacker_input[i]}`));
  });
}

test("through the real loader, scores match Python and the DM graph counts", { skip: notBuilt || (!ort && "onnxruntime-web not installed (npm ci)") }, async () => {
  const scorer = await loadModel(DEPLOYED_MODEL, { ort, readFile });
  const run = (p) => scorer.score({ payload: p, features: candidateFeatures(p), summary: { telescope: p.meta.telescope } });
  for (const c of fixtures.cases) {
    const r = await run(payloadOf(c.name));
    assert.ok(Math.abs(r.value - c.score) <= 1e-4, `${c.name}: ${r.value} vs ${c.score}`);
    assert.match(r.notes.join(" "), /Not a probability.*EXP-018 did not show it clearly better/);
    const e = explain(scorer.stacker, r.details.stackerInput);
    assert.equal(e.terms.length, 6); // 23 inputs shown as six exact sums
    const total = e.terms.reduce((s, t) => s + t.term, 0) + e.intercept;
    assert.ok(Math.abs(total - (e.logits[0] - Math.max(e.logits[1], e.logits[2]))) < 1e-9);
    assert.deepEqual(e.logits, stackerLogits(scorer.stacker, r.details.stackerInput));
    assert.equal(r.value, stackerScore(scorer.stacker, r.details.stackerInput));
  }
  const p = payloadOf("narrow_pulse_200_bins");
  const curve = (centre) => p.DMc.map((_, i) => 1 + 4 * Math.exp(-0.5 * ((i / (p.DMc.length - 1) - centre) / 0.08) ** 2));
  const [middle, zero] = [await run({ ...p, DMc: curve(0.5) }), await run({ ...p, DMc: curve(0) })];
  assert.ok(middle.value > zero.value + 1, `${middle.value} vs ${zero.value}`);
  const noRange = await run({ ...p, meta: { ...p.meta, lowdm: null } });
  assert.equal(noRange.available, false);
  assert.match(noRange.reason, /PSC gives no lowdm/);
  const elsewhere = await run({ ...p, meta: { ...p.meta, telescope: "FAST" } });
  assert.equal(elsewhere.available, false);
  await scorer.dispose();
});

test("each network's log-odds are limited before averaging", () => {
  assert.equal(ensembleLogOdds([500, 0, 0, -500, 0, 0]), 0);
  assert.equal(ensembleLogOdds([500, 0, 0]), 10);
});

test("a plot without what the model needs is refused, with the reason", () => {
  const meta = { period: 0.5, bestdm: 3, lowdm: 0, highdm: 9, lowfreq: 300, highfreq: 400 };
  const DMc = [1, 2, 3, 4, 3, 2];
  assert.equal(dmInputsMissing({ DMc, meta }), null);
  assert.match(dmInputsMissing({ DMc: [1, 2], meta }), /only 2 points/);
  assert.match(dmInputsMissing({ DMc, meta: { ...meta, period: null } }), /no period/);
  assert.match(dmInputsMissing({ DMc, meta: { ...meta, period: 0 } }), /not usable/);
});

test("feature edge cases: a flat profile, and no shift at DM 0", () => {
  assert.equal(dutyInterp([2, 2, 2, 2]), 1);
  const rows = Array.from({ length: 6 }, (_, r) => Array.from({ length: 32 }, (_, c) => (c === 9 ? 20 : ((r * 7 + c * 5) % 11) / 10)));
  assert.ok(Math.abs(zeroDmRatio(rows, 0, 0.5, 300, 400) - 1) < 1e-12);
  assert.ok(zeroDmRatio(rows, 60, 0.5, 300, 400) < 0.9);
});

/** A stacker with the real input names whose class and terms are set by hand. */
function panel({ curve, dmTerm = 0, cls = 0, score = 5, features = {} }) {
  const n = HYBRID_DM_FEATURES.length;
  const row = (k) => HYBRID_DM_FEATURES.map((f) => (k === 0 && f === "dm_low_drop" ? dmTerm : 0));
  const stacker = { features: HYBRID_DM_FEATURES, scaler_mean: Array(n).fill(0), scaler_scale: Array(n).fill(1), coef: [row(0), row(1), row(2)], intercept: [0, 1, 2].map((k) => (k === cls ? 20 : 0)) };
  const f = { duty_area32: 0.1, profile_snr: Math.log10(21), fvp_coherence: 0.9, tvp_coherence: 0.9, fvp_coverage: 1, tvp_persistence: 1, ...features };
  const result = { survey: "gbncc", features: f, payload: { DMc: curve, TvP: [[0, 1]] }, summary: { dmRange: [0, 40] }, policy: { majors: [], minors: [] }, score: { available: true, value: score, details: { stackerInput: Array(n).fill(1) } } };
  const medians = () => ({ known_pulsar: 0.9, rfi: 0.8, noise: 0.7 });
  const a = assess(result, { stacker, medians, scoreReference: { surveys: { gbncc: { known_pulsar: { values: [2, 6], units: 2 }, rfi: { values: [-5, 1], units: 2 } } } } });
  return { ...a, codes: a.cautions.map((c) => c.code) };
}

test("the DM warnings fit a model that reads the DM graph", () => {
  const zero = panel({ curve: [9, 7, 5, 3, 2, 1] });
  assert.ok(zero.codes.includes("dm-zero"));
  assert.match(zero.check, /peaks at zero/);
  assert.match(zero.cautions.find((c) => c.code === "dm-zero").text, /reads the DM graph but still/);
  const clear = panel({ curve: [1, 2, 9, 3, 2, 1], cls: 1, score: -3 });
  assert.ok(!clear.codes.includes("dm-clear"));
  assert.equal(clear.check, null);
  // Bursty signals still rank too high in injection tests; narrowband ones no longer do.
  const part = panel({ curve: [1, 2, 9, 3, 2, 1], features: { tvp_persistence: 0.2, fvp_coverage: 0.2 } });
  assert.ok(part.codes.includes("intermittent") && !part.codes.includes("narrowband"));
});

test("the summary names the DM graph, and calls a peak clear only when it helped", () => {
  assert.match(panel({ curve: [1, 2, 9, 3, 2, 1], dmTerm: 3 }).why, /^A clear peak in the DM graph .*raise|^A clear peak in the DM graph raises/);
  assert.match(panel({ curve: [9, 7, 5, 3, 2, 1], dmTerm: -3, cls: 1, score: -3 }).why, /^A DM graph highest at zero lower/);
  const ragged = reasons({ terms: [{ input: "dm_shape", z: 0, term: -2 }] }, "clear")[0];
  assert.deepEqual([ragged.phrase, ragged.counterPhysical], ["the shape of the DM graph", false]);
});

test("an Inconclusive summary is plain, and names only what really lowered the score", () => {
  const all = (...terms) => reasons({ terms: terms.map(([input, z, term]) => ({ input, z, term })) }, "zero", Infinity);
  const say = (o) => mixedSentence({ modelClass: "rfi", majority: "known_pulsar", band: "lower", ...o });
  // Patchy over time, but that input raised the score: only the DM graph is named.
  assert.equal(say({ all: all(["dm_shape", 0, -4.8], ["tvp_coherence", -2, 0.6]) }), "Parts of it look like a pulsar, but a DM graph highest at zero counts against it.");
  assert.equal(say({ all: all(["tvp_coherence", -2, -3], ["dm_shape", 0, -1]) }), "Parts of it look like a pulsar, but patchiness over time counts against it.");
  // The largest mark runs against what is normal for a pulsar: not presented as a fault.
  assert.equal(say({ all: all(["tvp_coherence", 1, -3], ["dm_shape", 0, -1]) }), "Parts of it look like a pulsar, but the model leans toward interference.");
  // Never contradicts the measurement row.
  assert.match(say({ all: all(["profile_snr", -0.1, -3]), words: { "profile-snr": "Strong" } }), /but its signal strength counts/);
  assert.equal(say({ majority: "noise", all: all(["profile_snr", -1, -3]) }), "It looks more like interference or noise than a pulsar: a weak profile counts against it.");
  assert.match(say({ modelClass: "known_pulsar", majority: "noise" }), /leans toward a pulsar, but the measurements look more like noise/);
  assert.match(say({ modelClass: "known_pulsar" }), /isn't high enough/);
  assert.match(say({ majority: null, band: "higher" }), /as high as a known pulsar's/);
  assert.match(say({ outOfCoverage: true }), /never trained/);
});
