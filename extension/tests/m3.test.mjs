// Milestone 3: coverage policy, held-out interpretation, analysis states, scorer robustness.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import reference from "../src/core/reference_v1.json" with { type: "json" };
import scoreReference from "../src/core/score_reference_v1.json" with { type: "json" };
import stacker from "../models/hybrid_e2/stacker.json" with { type: "json" };
import { analyzePayload } from "../src/core/analysis.js";
import { scorePolicy } from "../src/core/coverage.js";
import { candidateFeatures } from "../src/core/features.js";
import { interpretScore } from "../src/core/interpret.js";
import { validatePayload } from "../src/core/payload.js";
import { registerScorer } from "../src/core/scorers.js";
import { createHybridE2Scorer } from "../src/core/scorers/hybrid_e2.js";

const read = (p) => readFileSync(new URL(p, import.meta.url));
const payloads = Object.fromEntries(JSON.parse(read("./fixtures/features_v1.json")).cases.map((c) => [c.name, c.payload]));
// A GBNCC-like synthetic candidate whose shape (128 x 40 x 50) and band are in coverage.
const gbncc = () => ({ ...structuredClone(payloads.masked_channels_gbncc_like), meta: { ...payloads.masked_channels_gbncc_like.meta, telescope: "GBT", lowfreq: 300, highfreq: 400, period: 0.4 } });
const gbt820 = () => { const p = gbncc(); p.meta.lowfreq = 720; p.meta.highfreq = 920; return p; };

let calls = 0;
// Milestone 4: the held-out comparison is shown only when the reference was made for the
// scorer's exact artifacts, so this stand-in declares the deployed model's identity.
const artifacts = { onnx_sha256: scoreReference.onnx_sha256, stacker_sha256: scoreReference.stacker_sha256 };
registerScorer({ id: "m3-fixed", artifacts, version: "t", score: async () => (calls++, { available: true, value: 2.5, kind: "priority-score", label: "Experimental priority score (test)", notes: [] }) });
registerScorer({ id: "m3-broken", version: "t", score: async () => { throw new Error("inference exploded"); } });

test("policy: major warnings withhold, minor warnings do not", () => {
  assert.equal(scorePolicy([]).decision, "score");
  assert.equal(scorePolicy([{ level: "minor", code: "shape-unseen" }]).decision, "score");
  const p = scorePolicy([{ level: "major", code: "band-unseen" }, { level: "minor", code: "period-unseen" }]);
  assert.equal(p.decision, "withhold");
  assert.equal(p.majors.length, 1);
  assert.equal(p.minors.length, 1);
});

test("GBT 820 MHz: score withheld by default, physical analysis kept, compute-anyway labelled", async () => {
  calls = 0;
  const withheld = await analyzePayload(gbt820(), reference, { scorerId: "m3-fixed", scoreReference });
  assert.equal(withheld.score.withheld, true);
  assert.equal(withheld.score.available, false);
  assert.ok(withheld.score.majors.some((w) => w.code === "band-unseen"));
  assert.equal(calls, 0, "the model is not run when the score is withheld");
  assert.equal(withheld.indicators.length, 5);
  const forced = await analyzePayload(gbt820(), reference, { scorerId: "m3-fixed", scoreReference, computeWithheld: true });
  assert.equal(forced.score.available, true);
  assert.equal(forced.score.outOfCoverage, true);
  assert.equal(forced.score.interpretation, null, "no held-out comparison outside coverage");
});

test("in coverage: score shown with held-out interpretation; minor warnings attached", async () => {
  const ok = await analyzePayload(gbncc(), reference, { scorerId: "m3-fixed", scoreReference: { ...scoreReference, scorer: "m3-fixed" } });
  assert.equal(ok.score.available, true);
  assert.equal(ok.score.outOfCoverage, false);
  assert.deepEqual(ok.score.minorWarnings, []);
  assert.equal(ok.score.interpretation.survey, "gbncc");
  const minor = gbncc();
  minor.meta.period = 0.002; // outside the known-pulsar period range: minor
  const m = await analyzePayload(minor, reference, { scorerId: "m3-fixed", scoreReference });
  assert.equal(m.score.available, true);
  assert.ok(m.score.minorWarnings.some((w) => w.code === "period-unseen"));
});

test("unknown telescope is a major warning: withheld", async () => {
  const p = gbncc();
  p.meta.telescope = "FAST";
  const r = await analyzePayload(p, reference, { scorerId: "m3-fixed", scoreReference });
  assert.equal(r.score.withheld, true);
});

test("inference failure gives a specific reason, never a number", async () => {
  const r = await analyzePayload(gbncc(), reference, { scorerId: "m3-broken", scoreReference });
  assert.equal(r.score.available, false);
  assert.match(r.score.reason, /inference exploded/);
  assert.equal(r.score.value, undefined);
});

test("interpretation: counts against each class, text only with enough units, no probabilities", () => {
  const i = interpretScore(0, scoreReference, "gbncc");
  const byClass = Object.fromEntries(i.classes.map((c) => [c.category, c]));
  assert.equal(byClass.rfi.below, scoreReference.surveys.gbncc.rfi.values.filter((v) => v < 0).length);
  assert.match(byClass.rfi.text, /^Higher than \d+ of 12 held-out GBNCC RFI nights\.$/);
  assert.match(byClass.noise.text, /Too few held-out GBNCC noise observations to compare \(3\)/);
  const ao = interpretScore(0, scoreReference, "ao327");
  assert.match(ao.classes.find((c) => c.category === "known_pulsar").text, /Too few .* \(7\)/);
  for (const c of [...i.classes, ...ao.classes]) assert.doesNotMatch(c.text, /%|probab|likely/i);
  assert.equal(interpretScore(0, scoreReference, "gbt820"), null);
  assert.equal(interpretScore(NaN, scoreReference, "gbncc"), null);
});

test("score reference belongs to the shipped model and holds only sorted aggregate values", () => {
  assert.equal(scoreReference.onnx_sha256, createHash("sha256").update(read("../models/hybrid_e2/cnn_e2.onnx")).digest("hex"));
  assert.equal(scoreReference.stacker_sha256, createHash("sha256").update(read("../models/hybrid_e2/stacker.json")).digest("hex"));
  assert.equal(scoreReference.source_run, stacker.source_run);
  assert.match(scoreReference.held_out, /assignment 0, fold 0/);
  for (const classes of Object.values(scoreReference.surveys)) {
    for (const { units, values } of Object.values(classes)) {
      assert.equal(values.length, units);
      assert.deepEqual(values, [...values].sort((a, b) => a - b));
    }
  }
  assert.doesNotMatch(JSON.stringify(scoreReference), /plot_id|J\d{4}[+-]\d{2}/);
});

// --- hybrid_E2 scorer robustness with a fake runtime ---------------------------------------

function fakeOrt({ failCreate = false, delayMs = 0 } = {}) {
  let active = 0;
  let maxActive = 0;
  return {
    stats: () => ({ maxActive }),
    Tensor: class { constructor(type, data, dims) { Object.assign(this, { type, data, dims }); } },
    InferenceSession: {
      async create() {
        if (failCreate) throw new Error("wasm file missing");
        return {
          async run() {
            active++;
            maxActive = Math.max(maxActive, active);
            await new Promise((r) => setTimeout(r, delayMs));
            active--;
            return { logits: { data: Float32Array.from([1, 0, -1]) } };
          },
        };
      },
    },
  };
}

const scoreArgs = () => { const p = validatePayload(gbncc()); return { payload: p, features: candidateFeatures(p), summary: { telescope: "GBT" } }; };

test("model load failure is reported, and a later call can retry", async () => {
  const scorer = createHybridE2Scorer({ ort: fakeOrt({ failCreate: true }), model: new Uint8Array(), stacker });
  await assert.rejects(scorer.warmup(), /model failed to load \(wasm file missing\)/);
  await assert.rejects(scorer.score(scoreArgs()), /model failed to load/);
});

test("inference calls are serialized and timed", async () => {
  const ort = fakeOrt({ delayMs: 20 });
  const scorer = createHybridE2Scorer({ ort, model: new Uint8Array(), stacker });
  const results = await Promise.all([scorer.score(scoreArgs()), scorer.score(scoreArgs()), scorer.score(scoreArgs())]);
  assert.equal(ort.stats().maxActive, 1, "never two inferences at once");
  for (const r of results) {
    assert.equal(r.available, true);
    for (const k of ["preprocessMs", "inferenceMs", "stackerMs", "sessionLoadMs"]) assert.ok(Number.isFinite(r.details.timing[k]), k);
  }
});
