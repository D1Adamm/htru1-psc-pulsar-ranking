// Milestone 4: caching, requests, model lifecycle, diagnostics, display, model versioning.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

import reference from "../src/core/reference_v1.json" with { type: "json" };
import scoreReference from "../src/core/score_reference_v1.json" with { type: "json" };
import stacker from "../models/hybrid_e2/stacker.json" with { type: "json" };
import modelCard from "../models/hybrid_e2/model_card.json" with { type: "json" };
import { analyzePayload, prepareCandidate } from "../src/core/analysis.js";
import { createDiagnostics } from "../src/core/diagnostics.js";
import { heatmapGrid, maskedRows, repeatCycles, sparseAreaWeights } from "../src/core/display.js";
import { createLru } from "../src/core/lru.js";
// From Milestone 5, hybrid_E2 is the rollback model; these tests keep pinning its files.
import { MODELS, modelKey, referenceMatches } from "../src/core/model_config.js";
import { createModelManager } from "../src/core/model_manager.js";
import { LIMITS, validatePayload } from "../src/core/payload.js";
import { RequestError, classifyReply, createRequester, isAbort } from "../src/core/requests.js";
import { registerScorer } from "../src/core/scorers.js";
import { createHybridE2Scorer } from "../src/core/scorers/hybrid_e2.js";
import { CACHE_DEFAULTS, createAnalysisService, estimateBytes } from "../src/core/service.js";

const E2_MODEL = MODELS.hybrid_E2;

const read = (p) => readFileSync(new URL(p, import.meta.url));
const sha256 = (p) => createHash("sha256").update(read(p)).digest("hex");
const cases = JSON.parse(read("./fixtures/features_v1.json")).cases;
const payloads = Object.fromEntries(cases.map((c) => [c.name, c.payload]));
const gbncc = () => ({ ...structuredClone(payloads.masked_channels_gbncc_like), meta: { ...payloads.masked_channels_gbncc_like.meta, telescope: "GBT", lowfreq: 300, highfreq: 400, period: 0.4 } });
const gbt820 = () => {
  const p = gbncc();
  p.meta.lowfreq = 720;
  p.meta.highfreq = 920;
  return p;
};
const artifacts = { ...E2_MODEL.artifacts };

/** A stand-in scorer with hybrid_E2's identity; counts calls. */
function fakeScorer({ value = 1.5, version = "t1", fail = false, artifacts: a = artifacts } = {}) {
  const scorer = {
    id: "hybrid_E2",
    version,
    artifacts: a,
    calls: 0,
    async score() {
      scorer.calls++;
      if (fail) throw new Error("boom");
      return { available: true, value, kind: "priority-score", label: "test", notes: [] };
    },
  };
  return scorer;
}

function serviceWith({ scorer = fakeScorer(), payloadFor = () => gbncc(), cache, diagnostics, unavailable } = {}) {
  const fetched = [];
  const service = createAnalysisService({
    reference,
    scoreReference,
    fetchPlot: async (id, { signal } = {}) => {
      if (signal?.aborted) throw new DOMException("x", "AbortError");
      fetched.push(id);
      return payloadFor(id);
    },
    getScorer: async () => (typeof scorer === "function" ? scorer() : scorer),
    cache,
    diagnostics,
    ...(unavailable ? { scorerUnavailableReason: unavailable } : {}),
  });
  return { service, fetched, scorer };
}

// --- LRU ------------------------------------------------------------------------------

test("LRU: evicts the least recently used entry; get() refreshes recency", () => {
  const c = createLru({ maxEntries: 2 });
  c.set("a", 1);
  c.set("b", 2);
  assert.equal(c.get("a"), 1);
  c.set("c", 3);
  assert.equal(c.has("b"), false, "b was least recently used");
  assert.deepEqual(c.keys(), ["a", "c"]);
  assert.equal(c.stats().evictions, 1);
});

test("LRU: byte budget evicts, oversize values are rejected, TTL expires", () => {
  let t = 0;
  const c = createLru({ maxEntries: 10, maxBytes: 100, ttlMs: 50, now: () => t });
  c.set("a", 1, { bytes: 60 });
  c.set("b", 2, { bytes: 60 });
  assert.equal(c.has("a"), false);
  assert.equal(c.stats().bytes, 60);
  assert.equal(c.set("huge", 3, { bytes: 101 }), false);
  assert.equal(c.has("huge"), false);
  assert.equal(c.stats().rejected, 1);
  t = 51;
  assert.equal(c.get("b"), undefined, "expired");
  assert.equal(c.stats().expirations, 1);
  assert.equal(c.stats().bytes, 0);
});

test("LRU: deleteWhere, clear and counters", () => {
  const c = createLru({ maxEntries: 5 });
  for (const k of ["1|x", "1|y", "2|x"]) c.set(k, k);
  assert.equal(c.deleteWhere((k) => k.startsWith("1|")), 2);
  assert.equal(c.get("2|x"), "2|x");
  assert.equal(c.get("nope"), undefined);
  assert.deepEqual([c.stats().hits, c.stats().misses], [1, 1]);
  c.clear();
  assert.equal(c.size, 0);
  assert.throws(() => createLru({ maxEntries: 0 }));
});

// --- requests -----------------------------------------------------------------------

const noWait = (log) => async (ms) => log?.push(ms);

test("requests: concurrent requests for one plot share a single transport call", async () => {
  let calls = 0;
  const r = createRequester({ transport: async () => (calls++, await null, { ok: true, payload: { n: 1 } }) });
  const [a, b] = await Promise.all([r.request("1"), r.request("1")]);
  assert.equal(calls, 1);
  assert.deepEqual(a, b);
  await r.request("1");
  assert.equal(calls, 2, "completed requests are not memoized here (the service caches)");
});

test("requests: one caller cancelling does not cancel the others; the last one does", async () => {
  let release;
  let seen;
  const r = createRequester({
    transport: (_, { signal }) => {
      seen = signal;
      return new Promise((resolve) => (release = () => resolve({ ok: true, payload: 7 })));
    },
  });
  const c1 = new AbortController();
  const c2 = new AbortController();
  const p1 = r.request("9", { signal: c1.signal });
  const p2 = r.request("9", { signal: c2.signal });
  c1.abort();
  await assert.rejects(p1, (e) => isAbort(e));
  assert.equal(seen.aborted, false, "still wanted by the second caller");
  release();
  assert.equal(await p2, 7);

  const c3 = new AbortController();
  const p3 = r.request("10", { signal: c3.signal });
  c3.abort();
  await assert.rejects(p3, (e) => isAbort(e));
  assert.equal(seen.aborted, true, "nobody waits any more, so the transport is cancelled");
  assert.equal(r.inflightCount(), 0);
});

test("requests: transient failures are retried with backoff; then they succeed", async () => {
  const waits = [];
  const replies = [{ ok: false, status: 503, error: "busy" }, { ok: false, transient: true, error: "network" }, { ok: true, payload: "done" }];
  const events = [];
  const r = createRequester({ transport: async () => replies.shift(), wait: noWait(waits), onEvent: (e) => events.push(e) });
  assert.equal(await r.request("5"), "done");
  assert.deepEqual(waits, [600, 1800]);
  assert.deepEqual(events.map((e) => [e.ok, e.retrying ?? false]), [[false, true], [false, true], [true, false]]);
});

test("requests: sign-in, missing and malformed replies are never retried", async () => {
  for (const reply of [{ ok: false, status: 401, error: "a" }, { ok: false, status: 403, error: "b" }, { ok: false, status: 404, error: "c" }, { ok: false, error: "PSC did not return JSON." }]) {
    let calls = 0;
    const r = createRequester({ transport: async () => (calls++, reply), wait: noWait() });
    await assert.rejects(r.request("1"), (e) => e instanceof RequestError && !e.transient);
    assert.equal(calls, 1, JSON.stringify(reply));
  }
});

test("requests: each attempt times out; retries are bounded", async () => {
  let calls = 0;
  const r = createRequester({ transport: (_, { signal }) => (calls++, new Promise((_, reject) => signal.addEventListener("abort", () => reject(new Error("aborted"))))), timeoutMs: 15, retries: 2, wait: noWait() });
  await assert.rejects(r.request("1"), (e) => e instanceof RequestError && e.code === "timeout" && e.transient);
  assert.equal(calls, 3);
});

test("requests: a reply marked aborted rejects as a cancellation; replies classify", () => {
  assert.throws(() => classifyReply({ ok: false, aborted: true }), (e) => isAbort(e));
  assert.equal(classifyReply({ ok: true, payload: 3 }), 3);
  assert.throws(() => classifyReply(undefined), (e) => e instanceof RequestError && !e.transient);
  assert.throws(() => classifyReply({ ok: false, status: 429 }), (e) => e.transient);
});

// --- analysis service -----------------------------------------------------------------

test("service: same results as analyzePayload for every synthetic fixture", async () => {
  const scorer = fakeScorer({ value: 2.25 });
  registerScorer({ ...scorer, id: "m4-same", score: scorer.score });
  for (const c of cases) {
    const { service } = serviceWith({ scorer: { ...scorer, id: "m4-same" }, payloadFor: () => structuredClone(c.payload) });
    let expected;
    try {
      expected = await analyzePayload(structuredClone(c.payload), reference, { scorerId: "m4-same", scoreReference: { ...scoreReference, scorer: "m4-same" } });
    } catch (error) {
      await assert.rejects(service.analyze("1"), { message: error.message });
      continue;
    }
    const got = await service.analyze("1");
    assert.deepEqual(got.features, expected.features, c.name);
    assert.deepEqual(got.indicators, expected.indicators, c.name);
    assert.deepEqual(got.warnings, expected.warnings, c.name);
    assert.equal(got.score.available, expected.score.available, c.name);
    assert.equal(got.score.value, expected.score.value, c.name);
    assert.equal(got.score.withheld, expected.score.withheld, c.name);
  }
});

test("service: repeat views reuse the fetch, features and score", async () => {
  const { service, fetched, scorer } = serviceWith();
  const first = await service.analyze("11");
  const second = await service.analyze("11");
  assert.deepEqual(fetched, ["11"]);
  assert.equal(scorer.calls, 1);
  assert.deepEqual(first.cache, { candidate: "miss", score: "miss" });
  assert.deepEqual(second.cache, { candidate: "hit", score: "hit" });
  assert.equal(second.score.value, first.score.value);
  assert.equal(second.payload, first.payload, "one copy of the arrays, shared");
  assert.ok(service.cached("11"));
});

test("service: withheld scores run the model only on 'Compute anyway', once", async () => {
  const { service, fetched, scorer } = serviceWith({ payloadFor: () => gbt820() });
  const withheld = await service.analyze("12");
  assert.equal(withheld.score.withheld, true);
  assert.equal(scorer.calls, 0);
  const forced = await service.analyze("12", { computeWithheld: true });
  assert.equal(forced.score.outOfCoverage, true);
  assert.equal(forced.score.interpretation, null);
  await service.analyze("12", { computeWithheld: true });
  assert.equal(scorer.calls, 1);
  assert.deepEqual(fetched, ["12"]);
});

test("service: a failed inference is not cached, so the next view tries again", async () => {
  const scorer = fakeScorer({ fail: true });
  const { service } = serviceWith({ scorer });
  const r = await service.analyze("13");
  assert.equal(r.score.available, false);
  assert.match(r.score.reason, /could not score.*boom/);
  await service.analyze("13");
  assert.equal(scorer.calls, 2);
});

test("service: no model -> indicators only; once the model is ready the same plot is scored", async () => {
  let ready = null;
  const { service, fetched } = serviceWith({ scorer: () => ready });
  const r = await service.analyze("14");
  assert.equal(r.score.available, false);
  assert.match(r.score.reason, /^No model score: the model is not loaded\.$/);
  assert.equal(r.indicators.length, 5);
  ready = fakeScorer();
  const again = await service.analyze("14");
  assert.equal(again.score.available, true);
  assert.deepEqual(fetched, ["14"]);
});

test("service: a load-failure reason that ends in a period is shown with exactly one (found in live testing)", async () => {
  const { service } = serviceWith({ scorer: null, unavailable: () => "the model file is not installed in this build. Build it, then reload the extension." });
  const r = await service.analyze("14");
  assert.equal(r.score.reason, "No model score: the model file is not installed in this build. Build it, then reload the extension.");
});

test("service: a new model version never reuses old scores; retainModel frees them", async () => {
  let scorer = fakeScorer({ value: 1, version: "v1" });
  const { service } = serviceWith({ scorer: () => scorer });
  assert.equal((await service.analyze("15")).score.value, 1);
  scorer = fakeScorer({ value: 2, version: "v2" });
  assert.equal((await service.analyze("15")).score.value, 2);
  assert.equal(service.stats().scores.entries, 2);
  assert.equal(service.retainModel(scorer), 1);
  assert.equal(service.stats().scores.entries, 1);
  assert.notEqual(modelKey(fakeScorer({ version: "v1" })), modelKey(fakeScorer({ version: "v2" })));
  assert.notEqual(modelKey(fakeScorer()), modelKey(fakeScorer({ artifacts: { ...artifacts, onnx_sha256: "0".repeat(64) } })));
});

test("service: invalidation, LRU bound and unusable payloads", async () => {
  const { service, fetched } = serviceWith({ cache: { candidates: { maxEntries: 3 } } });
  for (const id of ["1", "2", "3", "4", "5"]) await service.analyze(id);
  assert.equal(service.stats().candidates.entries, 3);
  assert.equal(service.stats().candidates.evictions, 2);
  await service.analyze("1");
  assert.equal(fetched.filter((x) => x === "1").length, 2, "evicted, so fetched again");
  service.invalidate({ plotId: "5" });
  await service.analyze("5");
  assert.equal(fetched.filter((x) => x === "5").length, 2);
  service.invalidate();
  assert.equal(service.stats().candidates.entries, 0);

  const bad = serviceWith({ payloadFor: () => ({ meta: {}, spp: {} }) });
  await assert.rejects(bad.service.analyze("6"), /single-pulse/);
  await assert.rejects(bad.service.analyze("6"), /single-pulse/);
  assert.equal(bad.fetched.length, 2, "errors are not cached");
});

test("service: a cancelled analysis caches nothing and reports a cancellation", async () => {
  const diagnostics = createDiagnostics();
  const { service, fetched } = serviceWith({ diagnostics });
  const c = new AbortController();
  c.abort();
  await assert.rejects(service.analyze("16", { signal: c.signal }), (e) => isAbort(e));
  assert.deepEqual(fetched, []);
  assert.equal(diagnostics.summary().counts.cancelled, 1);
});

test("service: the held-out comparison needs the reference made for this exact model", async () => {
  const ok = await serviceWith().service.analyze("17");
  assert.ok(ok.score.interpretation);
  assert.ok(!ok.score.minorWarnings.some((w) => w.code === "reference-mismatch"));
  const other = await serviceWith({ scorer: fakeScorer({ artifacts: { ...artifacts, stacker_sha256: "f".repeat(64) } }) }).service.analyze("17");
  assert.equal(other.score.available, true);
  assert.equal(other.score.interpretation, null);
  assert.ok(other.score.minorWarnings.some((w) => w.code === "reference-mismatch"));
});

test("service: cache defaults and the byte estimate", () => {
  assert.equal(CACHE_DEFAULTS.candidates.maxEntries, 40);
  assert.equal(CACHE_DEFAULTS.candidates.maxBytes, 64 * 2 ** 20);
  const prepared = prepareCandidate(gbncc(), reference);
  const { FvP, TvP, DMc } = prepared.payload;
  const numbers = FvP.length * FvP[0].length + TvP.length * TvP[0].length + DMc.length;
  assert.ok(estimateBytes(prepared) >= 8 * numbers);
  assert.ok(estimateBytes(prepared) < 8 * numbers * 2 + 8192);
});

// --- diagnostics ------------------------------------------------------------------------

test("diagnostics: summaries of stages and caches, bounded, with no plot IDs", async () => {
  const diagnostics = createDiagnostics({ capacity: 5 });
  const { service } = serviceWith({ diagnostics });
  for (const id of ["987654321", "987654321", "123123123"]) await service.analyze(id);
  const s = diagnostics.summary();
  assert.equal(s.counts.analyses, 3);
  assert.equal(s.firstViewMs.n, 2);
  assert.equal(s.repeatViewMs.n, 1);
  assert.ok(s.stages.totalMs.median >= 0);
  assert.doesNotMatch(JSON.stringify(s), /987654321|123123123/);
  for (let i = 0; i < 10; i++) diagnostics.record({ kind: "fetch", ok: true });
  assert.equal(diagnostics.summary().window, 5);
  diagnostics.clear();
  assert.equal(diagnostics.summary().counts.analyses, 0);
});

// --- model lifecycle ----------------------------------------------------------------------

test("model manager: one shared load, retry after a delay or on request, replace disposes", async () => {
  let t = 0;
  let loads = 0;
  let fail = true;
  const disposed = [];
  const load = async () => {
    loads++;
    if (fail) throw new Error("no runtime");
    const scorer = { ...fakeScorer(), version: `v${loads}`, dispose: async () => disposed.push(loads) };
    return { scorer, loadMs: 5 };
  };
  const m = createModelManager({ load, retryDelayMs: 1000, now: () => t });
  assert.deepEqual(await Promise.all([m.get(), m.get()]), [null, null]);
  assert.equal(loads, 1);
  assert.equal(m.status().status, "failed");
  assert.equal(m.status().error, "no runtime");
  assert.equal(await m.get(), null);
  assert.equal(loads, 1, "no retry before the delay");
  fail = false;
  t = 1001;
  const s1 = await m.get();
  assert.equal(loads, 2);
  assert.equal(s1.version, "v2");
  assert.equal(await m.get(), s1, "session reused");
  const s2 = await m.replace();
  assert.equal(s2.version, "v3");
  assert.deepEqual(disposed, [2]);
  fail = true;
  await m.retry();
  assert.equal(m.status().attempts, 4);
});

function fakeOrt({ failRuns = 0 } = {}) {
  const ort = {
    created: 0,
    released: 0,
    Tensor: class {
      constructor(type, data, dims) {
        Object.assign(this, { type, data, dims });
      }
    },
    InferenceSession: {
      create: async () => {
        ort.created++;
        return {
          run: async () => {
            if (failRuns > 0) {
              failRuns--;
              throw new Error("wasm trap");
            }
            return { logits: { data: Float32Array.from([1, 0, -1]) } };
          },
          release: async () => ort.released++,
        };
      },
    },
  };
  return ort;
}

test("hybrid_E2 scorer: one session reused; recreated after an inference error; disposable", async () => {
  const prepared = prepareCandidate(gbncc(), reference);
  const input = { payload: prepared.payload, features: prepared.features, summary: prepared.summary };
  const ort = fakeOrt({ failRuns: 1 });
  const scorer = createHybridE2Scorer({ ort, model: new Uint8Array(1), stacker, artifacts });
  assert.deepEqual(scorer.artifacts, artifacts);
  await scorer.warmup();
  await assert.rejects(scorer.score(input), /inference failed \(wasm trap\)/);
  assert.equal(ort.released, 1, "the broken session was released");
  const ok = await scorer.score(input);
  assert.equal(ok.available, true);
  for (let i = 0; i < 5; i++) await scorer.score(input);
  assert.equal(ort.created, 2, "recreated once, then reused");
  assert.equal(scorer.stats().sessionsCreated, 2);
  await scorer.dispose();
  assert.equal(ort.released, 2);
  await assert.rejects(scorer.score(input), /unloaded/);
});

// --- display (visualization fixes) ----------------------------------------------------------

test("display: PSC orientation - array row 0 is drawn at the bottom", () => {
  const array = [
    [1, 1, 1, 1, 0.9],
    [0, 0, 0, 0, 0.5],
    [0, 0, 0, 0, 0.5],
  ];
  const g = heatmapGrid(array, { width: 10, height: 3, cycles: 2 });
  const row = (y) => Array.from(g.shades.slice(y * g.width, (y + 1) * g.width));
  assert.deepEqual(row(2).slice(0, 4), [0, 0, 0, 0], "brightest row (row 0) at the bottom, drawn black");
  assert.equal(row(0)[0], 255, "top row is the last array row");
});

test("display: two phase cycles; high values dark in every theme; masked rows tinted and excluded", () => {
  const array = [
    [0, 0, 0, 0],
    [0.2, 0.9, 0.2, 0.2],
    [0.1, 0.5, 0.1, 0.1],
  ];
  const g = heatmapGrid(array, { width: 8, height: 3, cycles: 2 });
  for (let y = 0; y < 3; y++) {
    const r = Array.from(g.shades.slice(y * 8, y * 8 + 8));
    assert.deepEqual(r.slice(0, 4), r.slice(4), "second cycle repeats the first");
  }
  assert.deepEqual(Array.from(g.masked), [0, 0, 1], "row 0 is constant (masked) and drawn at the bottom");
  assert.deepEqual(g.range, [0.1, 0.9], "masked row's stored 0 is not the contrast minimum");
  assert.equal(g.shades[1 * 8 + 1], 0, "maximum is black");
  assert.equal(g.shades[0 * 8 + 0], 255, "minimum is white");
  assert.deepEqual(maskedRows(array), [true, false, false]);
  assert.deepEqual(repeatCycles([1, 2], 2), [1, 2, 1, 2]);
});

test("display: downsampling keeps every row, handles all-masked and constant arrays, never mutates", () => {
  const taps = sparseAreaWeights(512, 120);
  const covered = new Set(taps.flatMap((t) => t.map(([j]) => j)));
  assert.equal(covered.size, 512, "every input row contributes (unlike the bilinear CNN resize)");
  for (const t of taps) assert.ok(Math.abs(t.reduce((a, [, w]) => a + w, 0) - 1) < 1e-9);
  const allMasked = Array.from({ length: 6 }, () => [0, 0, 0]);
  const g = heatmapGrid(allMasked, { width: 6, height: 4 });
  assert.ok(g.masked.every((m) => m === 1));
  assert.equal(g.range, null);
  const flat = heatmapGrid([[0.5, 0.5], [0.5, 0.6]], { width: 4, height: 2 });
  assert.ok(Array.from(flat.shades).every((v) => Number.isInteger(v) && v >= 0 && v <= 255));
  const input = payloads.masked_channels_gbncc_like.FvP;
  const copy = structuredClone(input);
  heatmapGrid(input, { width: 300, height: 240 });
  assert.deepEqual(input, copy);
});

test("display: the plots do not touch the analysis arrays or the features", async () => {
  const before = await analyzePayload(gbncc(), reference, {});
  const p = gbncc();
  heatmapGrid(p.FvP, { width: 150, height: 120 });
  heatmapGrid(p.TvP, { width: 150, height: 120 });
  const after = await analyzePayload(p, reference, {});
  assert.deepEqual(after.features, before.features);
});

// --- model versioning -----------------------------------------------------------------------

test("hybrid_E2 (rollback) config matches the files, the model card, the stacker and the score reference", () => {
  assert.equal(sha256(`../${E2_MODEL.files.onnx}`), E2_MODEL.artifacts.onnx_sha256);
  assert.equal(sha256(`../${E2_MODEL.files.stacker}`), E2_MODEL.artifacts.stacker_sha256);
  assert.equal(modelCard.cnn.onnx_sha256, E2_MODEL.artifacts.onnx_sha256);
  assert.equal(modelCard.scorer, E2_MODEL.scorer);
  assert.equal(stacker.source_run, E2_MODEL.sourceRun);
  assert.equal(stacker.feature_version, E2_MODEL.featureVersion);
  assert.ok(referenceMatches(scoreReference, { id: E2_MODEL.scorer, artifacts: E2_MODEL.artifacts }));
  assert.ok(!referenceMatches(scoreReference, { id: "other", artifacts: E2_MODEL.artifacts }));
  assert.ok(!referenceMatches(scoreReference, { id: E2_MODEL.scorer, artifacts: null }));
  assert.ok(Object.isFrozen(E2_MODEL) && Object.isFrozen(E2_MODEL.artifacts));
});

// --- security ---------------------------------------------------------------------------------

test("security: oversized payloads are refused before the arrays are copied", () => {
  const p = gbncc();
  p.FvP = new Array(LIMITS.rows + 1).fill(p.FvP[0]);
  assert.throws(() => validatePayload(p), /FvP is too large/);
  const q = gbncc();
  q.DMc = new Array(LIMITS.dmTrials + 1).fill(0);
  assert.throws(() => validatePayload(q), /DMc is too long/);
  assert.ok(LIMITS.rows >= 512 && LIMITS.bins >= 200, "every training shape is accepted");
});

/** Run the content script in a sandbox with stubbed browser APIs; returns its message handler. */
async function loadContentScript(fetchImpl) {
  let listener;
  const root = fileURLToPath(new URL("..", import.meta.url));
  const context = vm.createContext({
    window: {},
    location: { href: "https://pulsars.nanograv.org/psrsearch/plots/view/1234567" },
    document: { querySelectorAll: () => [], body: { innerText: "" }, documentElement: {} },
    MutationObserver: class {
      observe() {}
    },
    addEventListener() {},
    setTimeout,
    clearTimeout,
    AbortController,
    AbortSignal,
    JSON,
    Number,
    Map,
    Set,
    fetch: fetchImpl,
    chrome: {
      runtime: {
        id: "ext",
        getURL: (p) => new URL(p, `file://${root}/`).href,
        sendMessage: () => Promise.resolve(),
        onMessage: { addListener: (fn) => (listener = fn) },
      },
    },
  });
  context.window = context;
  const code = readFileSync(new URL("../src/content/detector.js", import.meta.url), "utf8");
  new vm.Script(code, { importModuleDynamically: vm.constants.USE_MAIN_CONTEXT_DEFAULT_LOADER }).runInContext(context);
  // Replies cross the sandbox boundary; compare them as plain JSON.
  const ask = (message) => new Promise((resolve) => listener(message, { id: "ext" }, (reply) => resolve(JSON.parse(JSON.stringify(reply)))));
  const tell = (message) => listener(message, { id: "ext" }, () => {});
  return { ask, tell };
}

const response = (status, body, headers = { "content-type": "application/json" }) => ({
  status,
  ok: status >= 200 && status < 300,
  headers: { get: (k) => headers[k.toLowerCase()] ?? null },
  text: async () => body,
});

test("content script: transient flags, sign-in errors, size cap and malformed JSON", async () => {
  const replies = {
    1001: response(200, JSON.stringify({ meta: {}, FvP: [[1]] })),
    1002: response(503, ""),
    1003: response(401, ""),
    1004: response(200, "x", { "content-type": "application/json", "content-length": String(64 * 2 ** 20) }),
    1005: response(200, "{not json"),
    1006: response(200, "<html>", { "content-type": "text/html" }),
  };
  const urls = [];
  const { ask } = await loadContentScript(async (url, init) => {
    urls.push([url, init.credentials, init.signal instanceof AbortSignal]);
    const id = url.match(/plots\/(\d+)\/json/)[1];
    if (id === "1007") throw new TypeError("Failed to fetch");
    return replies[id];
  });
  assert.deepEqual(await ask({ type: "psc:fetch-plot", id: "1001", requestId: "r1" }), { ok: true, payload: { meta: {}, FvP: [[1]] } });
  assert.equal((await ask({ type: "psc:fetch-plot", id: "1002" })).transient, true);
  const signIn = await ask({ type: "psc:fetch-plot", id: "1003" });
  assert.equal(signIn.status, 401);
  assert.ok(!signIn.transient);
  assert.match((await ask({ type: "psc:fetch-plot", id: "1004" })).error, /too large/);
  assert.match((await ask({ type: "psc:fetch-plot", id: "1005" })).error, /malformed/);
  assert.match((await ask({ type: "psc:fetch-plot", id: "1006" })).error, /did not return JSON/);
  assert.equal((await ask({ type: "psc:fetch-plot", id: "1007" })).transient, true);
  assert.match((await ask({ type: "psc:fetch-plot", id: "../x" })).error, /invalid plot ID/);
  for (const [url, credentials, hasSignal] of urls) {
    assert.match(url, /^https:\/\/pulsars\.nanograv\.org\/api\/psrsearch\/plots\/\d+\/json$/);
    assert.equal(credentials, "same-origin");
    assert.ok(hasSignal, "every fetch is cancellable and has a timeout");
  }
});

test("content script: the panel can cancel a fetch by request ID; bad IDs are ignored", async () => {
  const { ask, tell } = await loadContentScript(
    (url, { signal }) => new Promise((_, reject) => signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")))),
  );
  const pending = ask({ type: "psc:fetch-plot", id: "2001", requestId: "r-7" });
  tell({ type: "psc:cancel-fetch", requestId: "not valid!" });
  await new Promise((r) => setTimeout(r, 5));
  tell({ type: "psc:cancel-fetch", requestId: "r-7" });
  assert.deepEqual(await pending, { ok: false, aborted: true, error: "Cancelled." });
});

// --- performance budgets (generous; the benchmark in tools/bench.mjs measures properly) ----------

test("performance: repeat views are served from memory in well under a millisecond", async () => {
  const { service } = serviceWith();
  await service.analyze("31");
  const times = [];
  for (let i = 0; i < 50; i++) {
    const t = performance.now();
    await service.analyze("31");
    times.push(performance.now() - t);
  }
  times.sort((a, b) => a - b);
  assert.ok(times[25] < 1, `median ${times[25]} ms`);
});

test("performance: memory stays inside the byte budget over a long session of large plots", async () => {
  const big = () => {
    const p = gbncc();
    p.meta.telescope = "Arecibo";
    p.meta.lowfreq = 292.6;
    p.meta.highfreq = 361.4;
    p.FvP = Array.from({ length: 512 }, (_, i) => Array.from({ length: 200 }, (_, j) => ((i * 7 + j * 13) % 97) / 97));
    p.TvP = Array.from({ length: 40 }, (_, i) => Array.from({ length: 200 }, (_, j) => ((i + j) % 11) / 11));
    return p;
  };
  const maxBytes = 8 * 2 ** 20;
  const { service } = serviceWith({ payloadFor: big, cache: { candidates: { maxBytes } } });
  for (let i = 0; i < 30; i++) await service.analyze(String(5000 + i));
  const s = service.stats().candidates;
  assert.ok(s.bytes <= maxBytes, `${s.bytes} bytes`);
  assert.ok(s.entries < 30 && s.evictions > 0);
});

test("performance: heatmap grids for the largest training shape take milliseconds", () => {
  const array = Array.from({ length: 512 }, (_, i) => Array.from({ length: 200 }, (_, j) => ((i * 3 + j) % 17) / 17));
  heatmapGrid(array, { width: 300, height: 240 });
  const t = performance.now();
  for (let i = 0; i < 5; i++) heatmapGrid(array, { width: 300, height: 240 });
  const each = (performance.now() - t) / 5;
  assert.ok(each < 50, `${each.toFixed(1)} ms`);
});

// --- the deployed model through the Milestone 4 path ---------------------------------------------

let ort = null;
try {
  ort = await import("onnxruntime-web");
} catch {
  // Not installed: run `npm ci` in extension/. Reported as skipped below.
}

test("hybrid_E2 (rollback) through the service matches the Python reference scores", { skip: !ort && "onnxruntime-web not installed (npm ci)" }, async () => {
  ort.env.wasm.numThreads = 1;
  const fixtures = JSON.parse(read("./fixtures/hybrid_e2_v1.json"));
  const scorer = createHybridE2Scorer({ ort, model: new Uint8Array(read(`../${E2_MODEL.files.onnx}`)), stacker, artifacts });
  for (const c of fixtures.cases.filter((x) => x.available && payloads[x.name])) {
    // computeWithheld: the fixtures include out-of-band synthetic cases; parity is about the number.
    const { service } = serviceWith({ scorer, payloadFor: () => structuredClone(payloads[c.name]) });
    const first = await service.analyze("1", { computeWithheld: true });
    const again = await service.analyze("1", { computeWithheld: true });
    assert.ok(Math.abs(first.score.value - c.score) <= 1e-4, `${c.name}: ${first.score.value} vs ${c.score}`);
    assert.equal(again.score.value, first.score.value, "cached score is the same number");
    assert.equal(again.cache.score, "hit");
  }
  assert.equal(scorer.stats().sessionsCreated, 1, "one session for every candidate");
});
