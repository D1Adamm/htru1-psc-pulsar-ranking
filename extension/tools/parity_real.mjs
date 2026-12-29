// Python-to-browser parity and inference timing on the local PSC rows (Milestone 5).
//
//   node tools/parity_real.mjs [--limit N] [--out perf/<name>.json]
//
// Runs the extension's own code (payload validation, EXP-011 features, the hash-checking
// loader and ONNX Runtime Web, single-threaded wasm) on every locally cached PSC payload
// (data/psc/raw/, git-ignored) and compares with the Python reference values written by
// scripts/export_retrained_model.py (data/processed/exp018/extension_expected.json, git-ignored):
// the 2,746 labelled plots and the 592 fresh ones of EXP-018.
// Also times the rollback model on the same payloads.
//
// Local only: needs the PSC cache, prints and writes aggregate numbers only (no plot IDs,
// no per-candidate values). No network.

import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { candidateFeatures } from "../src/core/features.js";
import { DEPLOYED_MODEL, ROLLBACK_MODEL } from "../src/core/model_config.js";
import { loadModel } from "../src/core/model_loader.js";
import { validatePayload } from "../src/core/payload.js";

const root = fileURLToPath(new URL("..", import.meta.url));
const repo = process.env.PSC_ROOT ?? join(root, "..");
const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith("--") ? [...acc, [a.slice(2), all[i + 1]]] : acc), []));
const ort = await import("onnxruntime-web");
ort.env.wasm.numThreads = 1;
const readFile = async (p) => new Uint8Array(readFileSync(join(root, p)));

const expected = JSON.parse(readFileSync(join(repo, "data", "processed", "exp018", "extension_expected.json"), "utf8"));
if (expected.onnx_sha256 !== DEPLOYED_MODEL.artifacts.onnx_sha256 || expected.stacker_sha256 !== DEPLOYED_MODEL.artifacts.stacker_sha256) {
  throw new Error("extension_expected.json was made with different artifacts than DEPLOYED_MODEL");
}
const rows = expected.rows.slice(0, args.limit ? Number(args.limit) : undefined);
const quantile = (xs, q) => {
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.floor(q * s.length))];
};
const summary = (xs) => ({ median: quantile(xs, 0.5), p95: quantile(xs, 0.95), max: Math.max(...xs), n: xs.length });

const models = { deployed: await loadModel(DEPLOYED_MODEL, { ort, readFile }), rollback: await loadModel(ROLLBACK_MODEL, { ort, readFile }) };
const loadMs = {};
for (const [k, m] of Object.entries(models)) loadMs[k] = await m.warmup();

const now = () => performance.now();
let worstScore = 0;
let worstLogitRel = 0;
let worstLogitAbs = 0;
let maxRank = 0;
const timing = { features: [], deployed: { preprocess: [], inference: [], total: [] }, rollback: { preprocess: [], inference: [], total: [] } };
const jsScores = [];
for (const row of rows) {
  const payload = validatePayload(JSON.parse(readFileSync(join(repo, "data", ...(row.fresh ? ["processed", "exp018", "fresh_raw"] : ["psc", "raw"]), `${row.plot_id}.json`), "utf8")));
  const t0 = now();
  const features = candidateFeatures(payload);
  timing.features.push(now() - t0);
  const summaryIn = { telescope: payload.meta.telescope };
  for (const [k, m] of Object.entries(models)) {
    const t = now();
    const out = await m.score({ payload, features, summary: summaryIn });
    const total = now() - t;
    if (!out.available) throw new Error(`${k}: a training-survey row was not scored`);
    timing[k].preprocess.push(out.details.timing.preprocessMs);
    timing[k].inference.push(out.details.timing.inferenceMs);
    timing[k].total.push(total);
    if (k === "deployed") {
      worstScore = Math.max(worstScore, Math.abs(out.value - row.score));
      out.details.cnnLogits.forEach((v, i) => {
        const d = Math.abs(v - row.cnn_logits[i]);
        worstLogitAbs = Math.max(worstLogitAbs, d);
        worstLogitRel = Math.max(worstLogitRel, d / Math.max(1, Math.abs(row.cnn_logits[i])));
      });
      jsScores.push(out.value);
    }
  }
}
// Ranking agreement: the share of candidate pairs whose order differs between JS and Python.
const py = rows.map((r) => r.score);
const order = (xs) => xs.map((_, i) => i).sort((a, b) => xs[a] - xs[b]);
const pyOrder = order(py);
const jsRank = new Array(jsScores.length);
order(jsScores).forEach((idx, r) => (jsRank[idx] = r));
pyOrder.forEach((idx, r) => (maxRank = Math.max(maxRank, Math.abs(jsRank[idx] - r))));

const result = {
  tool: "extension/tools/parity_real.mjs",
  runtime: { node: process.version, onnxruntime_web: ort.env.versions?.web ?? "see package.json", threads: 1, backend: "wasm" },
  model: DEPLOYED_MODEL.scorer,
  rollback: ROLLBACK_MODEL.scorer,
  rows: rows.length,
  parity_vs_python: { score_max_abs: worstScore, cnn_logit_max_abs: worstLogitAbs, cnn_logit_max_relative: worstLogitRel, max_rank_displacement: maxRank },
  session_load_ms: loadMs,
  ms_per_candidate: {
    features: summary(timing.features),
    deployed: Object.fromEntries(Object.entries(timing.deployed).map(([k, v]) => [k, summary(v)])),
    rollback: Object.fromEntries(Object.entries(timing.rollback).map(([k, v]) => [k, summary(v)])),
  },
  machine_note: "Node on the development machine; the browser side panel runs the same wasm backend. Indicative only.",
};
console.log(JSON.stringify(result, null, 2));
if (args.out) writeFileSync(join(root, args.out), JSON.stringify(result, null, 2) + "\n", { flag: "wx" });
for (const m of Object.values(models)) await m.dispose();
