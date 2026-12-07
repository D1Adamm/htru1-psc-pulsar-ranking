// Local performance benchmark for the panel's analysis path (Node, synthetic data only).
//
//   node --expose-gc tools/bench.mjs [--out perf/<name>.json] [--driver legacy|service] [--model deployed|rollback|m4]
//
// Drivers:
//   legacy   replicates the Milestone 3 side-panel controller (sidepanel.js at 3521351):
//            unbounded Maps of raw payloads and analyses, analyzePayload per new key.
//   service  the Milestone 4 analysis service (src/core/service.js), when present.
// Models (Milestone 5): `deployed` (default) and `rollback` load DEPLOYED_MODEL / ROLLBACK_MODEL
// through the hash-checking loader, as the panel does; `m4` reproduces the Milestone 4 setup
// (hybrid_E2 created directly from its files).
// Payloads are seeded synthetic arrays in PSC's shapes. No PSC data, no network.

import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const root = fileURLToPath(new URL("..", import.meta.url));
const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith("--") ? [...acc, [a.slice(2), all[i + 1]]] : acc), []));
const readJson = (p) => JSON.parse(readFileSync(join(root, p), "utf8"));

const reference = readJson("src/core/reference_v1.json");
const scoreReference = readJson("src/core/score_reference_v1.json");
const stacker = readJson("models/hybrid_e2/stacker.json");
const { analyzePayload } = await import(join(root, "src/core/analysis.js"));
const { areaResize } = await import(join(root, "src/core/resample.js"));
const { registerScorer } = await import(join(root, "src/core/scorers.js"));
const { createHybridE2Scorer, HYBRID_E2_ID } = await import(join(root, "src/core/scorers/hybrid_e2.js"));
const hasService = existsSync(join(root, "src/core/service.js"));
const driverName = args.driver ?? (hasService ? "service" : "legacy");

// --- synthetic payloads ------------------------------------------------------------
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export const SHAPES = {
  "ao327_512x40x200": { telescope: "Arecibo", band: [292.6, 361.4], subbands: 512, subints: 40, bins: 200, dm: 401 },
  "ao327_64x16x200": { telescope: "Arecibo", band: [292.6, 361.4], subbands: 64, subints: 16, bins: 200, dm: 401 },
  "gbncc_128x40x50": { telescope: "GBT", band: [300, 400], subbands: 128, subints: 40, bins: 50, dm: 101 },
  "gbt820_128x40x50 (withheld)": { telescope: "GBT", band: [720, 920], subbands: 128, subints: 40, bins: 50, dm: 101 },
};
export function syntheticPayload(shapeName, seed) {
  const s = SHAPES[shapeName];
  const r = rng(seed);
  const phase = r();
  const width = 0.02 + 0.05 * r();
  const pulse = (j) => {
    const d = Math.min(Math.abs(j / s.bins - phase), 1 - Math.abs(j / s.bins - phase));
    return Math.exp(-0.5 * (d / width) ** 2);
  };
  const grid = (rows, maskEvery) =>
    Array.from({ length: rows }, (_, i) =>
      maskEvery && i % maskEvery === 3 ? new Array(s.bins).fill(0) : Array.from({ length: s.bins }, (_, j) => 0.3 * r() + 0.5 * pulse(j)),
    );
  return {
    meta: { telescope: s.telescope, lowfreq: s.band[0], highfreq: s.band[1], period: 0.5, bestdm: 25, lowdm: 0, highdm: 100, MJD: 57000.5, sigma: 9 },
    FvP: grid(s.subbands, 9),
    TvP: grid(s.subints, 0),
    DMc: Array.from({ length: s.dm }, (_, i) => Math.exp(-0.5 * ((i - s.dm / 4) / 10) ** 2) + 0.05 * r()),
    profile: null,
  };
}

// --- statistics ---------------------------------------------------------------------
const now = () => performance.now();
const quantile = (xs, q) => {
  const s = [...xs].sort((a, b) => a - b);
  return s.length ? s[Math.min(s.length - 1, Math.floor(q * s.length))] : null;
};
const summary = (xs) => ({ n: xs.length, median: +quantile(xs, 0.5).toFixed(3), p95: +quantile(xs, 0.95).toFixed(3) });
const gc = () => globalThis.gc?.();
const heapMB = () => (gc(), gc(), process.memoryUsage().heapUsed / 2 ** 20);

// --- drivers --------------------------------------------------------------------------
function legacyDriver(transport, scorerId) {
  // sidepanel.js (3521351): state.payloads / state.analyses, never evicted.
  const payloads = new Map();
  const analyses = new Map();
  return {
    async analyze(id, { computeWithheld = false } = {}) {
      if (!payloads.has(id)) payloads.set(id, await transport(id));
      const key = `${id}|${scorerId}|${computeWithheld}`;
      if (analyses.has(key)) return analyses.get(key);
      const result = await analyzePayload(payloads.get(id), reference, { scorerId, scoreReference, computeWithheld });
      analyses.set(key, result);
      return result;
    },
    cacheStats: () => ({ payloads: payloads.size, analyses: analyses.size }),
  };
}

async function serviceDriver(transport, scorer) {
  const { createAnalysisService } = await import(join(root, "src/core/service.js"));
  const { createRequester } = await import(join(root, "src/core/requests.js"));
  // As in sidepanel.js: requests go through the de-duplicating requester.
  const requester = createRequester({ transport: async (id) => ({ ok: true, payload: await transport(id) }) });
  const service = createAnalysisService({
    reference,
    scoreReference,
    fetchPlot: (id, { signal } = {}) => requester.request(id, { signal }),
    getScorer: async () => scorer,
  });
  return { analyze: (id, opts) => service.analyze(id, opts), cacheStats: () => service.stats() };
}

// --- run ------------------------------------------------------------------------------
const ort = await import("onnxruntime-web");
ort.env.wasm.numThreads = 1;
const modelChoice = args.model ?? "deployed";
const t0 = now();
let scorer;
if (modelChoice === "m4") {
  scorer = createHybridE2Scorer({ ort, model: readFileSync(join(root, "models/hybrid_e2/cnn_e2.onnx")), stacker });
} else {
  const { DEPLOYED_MODEL, ROLLBACK_MODEL } = await import(join(root, "src/core/model_config.js"));
  const { loadModel } = await import(join(root, "src/core/model_loader.js"));
  const config = { deployed: DEPLOYED_MODEL, rollback: ROLLBACK_MODEL }[modelChoice];
  if (!config) throw new Error(`--model must be deployed, rollback or m4, not ${modelChoice}`);
  scorer = await loadModel(config, { ort, readFile: async (p) => new Uint8Array(readFileSync(join(root, p))) });
}
await scorer.warmup();
const modelLoadMs = now() - t0;
registerScorer(scorer);

let transportCalls = 0;
const transport = async (id) => {
  transportCalls++;
  const [shape, seed] = id.split("#");
  // A fresh object each call, as message passing delivers a structured clone.
  return syntheticPayload(shape, Number(seed));
};
const makeDriver = () => (driverName === "legacy" ? legacyDriver(transport, scorer.id) : serviceDriver(transport, scorer));

const results = { driver: driverName, model: scorer.id, model_option: modelChoice, node: process.version, date: new Date().toISOString().slice(0, 10), model_load_ms: +modelLoadMs.toFixed(1), shapes: {} };

// Warm the JIT so the first shape is not penalized.
{
  const d = await makeDriver();
  for (let i = 0; i < 20; i++) await d.analyze(`gbncc_128x40x50#${9000 + i}`);
}

const N = 40;
for (const shape of Object.keys(SHAPES)) {
  const d = await makeDriver();
  const first = [];
  const repeat = [];
  const anyway = [];
  for (let i = 0; i < N; i++) {
    const id = `${shape}#${i + 1}`;
    let t = now();
    await d.analyze(id);
    first.push(now() - t);
    t = now();
    await d.analyze(id);
    repeat.push(now() - t);
    t = now();
    await d.analyze(id, { computeWithheld: true });
    anyway.push(now() - t);
  }
  // Heatmap preparation for the two canvases (150 x 120), pure part only.
  const display = [];
  const payload = syntheticPayload(shape, 1);
  let displayFn;
  if (existsSync(join(root, "src/core/display.js"))) {
    const { heatmapGrid } = await import(join(root, "src/core/display.js"));
    displayFn = (a) => heatmapGrid(a, { width: 150, height: 120 });
  } else {
    displayFn = (a) => {
      const g = areaResize(a, [120, 150]);
      let lo = Infinity, hi = -Infinity;
      for (const row of g) for (const v of row) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
      return g.map((row) => row.map((v) => Math.round(255 * (1 - (v - lo) / (hi - lo || 1)))));
    };
  }
  for (let i = 0; i < 30; i++) {
    const t = now();
    displayFn(payload.FvP);
    displayFn(payload.TvP);
    display.push(now() - t);
  }
  results.shapes[shape] = { first_view_ms: summary(first), repeat_view_ms: summary(repeat), compute_anyway_ms: summary(anyway), heatmaps_ms: summary(display) };
}

// Duplicate requests: the same candidate asked for twice before the first reply.
{
  const d = await makeDriver();
  transportCalls = 0;
  await Promise.all([d.analyze("gbncc_128x40x50#777"), d.analyze("gbncc_128x40x50#777")]);
  results.concurrent_same_candidate_fetches = transportCalls;
}

// Memory retained after a long review session of large candidates.
{
  const VIEWS = Number(args.views ?? 300);
  const before = heapMB();
  const d = await makeDriver();
  const samples = [];
  for (let i = 0; i < VIEWS; i++) {
    await d.analyze(`ao327_512x40x200#${10000 + i}`);
    if ((i + 1) % 50 === 0) samples.push({ views: i + 1, heap_mb: +(heapMB() - before).toFixed(1) });
  }
  results.memory = { views: VIEWS, shape: "ao327_512x40x200", retained_heap_mb: samples, cache: d.cacheStats(), gc_exposed: typeof globalThis.gc === "function" };
}

const text = JSON.stringify(results, null, 2);
console.log(text);
if (args.out) writeFileSync(join(root, args.out), text + "\n");
