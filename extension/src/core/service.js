// Analysis service: plot ID -> analysis result, with bounded caches. Pure apart from
// the injected fetch and scorer, so it runs unchanged in Node tests and benchmarks.
//
// Caches (in memory only, gone when the panel closes; nothing is persisted):
//   candidates  plot ID -> prepared candidate (validated arrays, facts, features,
//               indicators). The raw JSON is not kept: validation makes a clean copy,
//               which is all later stages need. LRU, bounded by count, an estimated
//               byte budget and a time-to-live.
//   scores      plot ID + modelKey -> the scorer's output. Small, so bounded by count.
//               Keyed by model version, so a replaced model never reuses old scores.
// The prepared stage is keyed by FEATURE_VERSION and the reference version too, so
// changing either invalidates it.

import { isWithheld, prepareCandidate, presentScore, runScorer, withheldScore } from "./analysis.js";
import { FEATURE_VERSION } from "./features.js";
import { createLru } from "./lru.js";
import { modelKey } from "./model_config.js";

export const CACHE_DEFAULTS = Object.freeze({
  candidates: Object.freeze({ maxEntries: 40, maxBytes: 64 * 2 ** 20, ttlMs: 30 * 60 * 1000 }),
  scores: Object.freeze({ maxEntries: 500, ttlMs: 30 * 60 * 1000 }),
});

const now = () => (globalThis.performance ?? Date).now();

/** Approximate retained bytes of a prepared candidate: 8 per number plus per-row overhead. */
export function estimateBytes(prepared) {
  const { FvP, TvP, DMc, profile } = prepared.payload;
  const grid = (rows) => rows.length * (rows[0].length * 8 + 32);
  return grid(FvP) + grid(TvP) + DMc.length * 8 + (profile?.length ?? 0) * 8 + 4096;
}

/**
 * @param {object} options
 * @param {object} options.reference          training reference (reference_v1.json)
 * @param {object} [options.scoreReference]   held-out score reference, used when the scorer carries none
 * @param {(id: string, ctx: {signal?: AbortSignal}) => Promise<object>} options.fetchPlot  raw payload or throws
 * @param {() => Promise<object|null>} options.getScorer  the ready scorer, or null (score unavailable)
 * @param {() => string} [options.scorerUnavailableReason]
 * @param {{record: Function}} [options.diagnostics]
 */
export function createAnalysisService({ reference, scoreReference, fetchPlot, getScorer, scorerUnavailableReason = () => "the model is not loaded", diagnostics, cache = {} }) {
  const candidates = createLru({ ...CACHE_DEFAULTS.candidates, ...cache.candidates });
  const scores = createLru({ ...CACHE_DEFAULTS.scores, ...cache.scores });
  const prepKey = (id) => `${id}|${FEATURE_VERSION}|${reference.reference_version ?? "-"}`;
  const record = (event) => diagnostics?.record(event);

  async function candidate(id, signal, timing, cacheInfo) {
    const key = prepKey(id);
    const hit = candidates.get(key);
    if (hit) {
      cacheInfo.candidate = "hit";
      return hit;
    }
    cacheInfo.candidate = "miss";
    let t = now();
    const raw = await fetchPlot(id, { signal });
    timing.fetchMs = now() - t;
    // Another call may have prepared it while this one waited on the shared fetch.
    const again = candidates.get(key);
    if (again) return again;
    t = now();
    const prepared = prepareCandidate(raw, reference); // throws on an unusable payload; nothing is cached then
    timing.prepareMs = now() - t;
    candidates.set(key, prepared, { bytes: estimateBytes(prepared) });
    return prepared;
  }

  async function score(id, prepared, computeWithheld, timing, cacheInfo) {
    const waitStarted = now();
    const scorer = await getScorer();
    timing.modelWaitMs = now() - waitStarted; // a model still loading; excluded from totalMs
    if (!scorer) {
      cacheInfo.score = "none";
      return { available: false, reason: `No model score: ${String(scorerUnavailableReason()).replace(/\.+$/, "")}.` }; // one final period
    }
    if (isWithheld(prepared, computeWithheld)) {
      cacheInfo.score = "withheld";
      return withheldScore(prepared);
    }
    const key = `${id}|${modelKey(scorer)}|${FEATURE_VERSION}`;
    let output = scores.get(key);
    cacheInfo.score = output ? "hit" : "miss";
    if (!output) {
      const t = now();
      output = await runScorer(scorer, prepared);
      timing.scoreMs = now() - t;
      // Failures are not cached, so the next view tries again (the scorer recreates
      // its session after an inference error).
      if (!output.failed) scores.set(key, output);
      else record({ kind: "error", stage: "score", message: output.reason });
    }
    // The scorer carries the held-out reference made with its own artifacts (Milestone 5).
    return presentScore(output, prepared, { scorer, scoreReference: scorer.scoreReference ?? scoreReference });
  }

  return {
    /**
     * @returns {Promise<object>} the analyzePayload result plus `timing`, `cache`.
     *   Rejects with the fetch error, an AbortError, or a validation error.
     */
    async analyze(id, { computeWithheld = false, signal } = {}) {
      const started = now();
      const timing = { fetchMs: 0, prepareMs: 0, scoreMs: 0, modelWaitMs: 0, totalMs: 0 };
      const cacheInfo = { candidate: null, score: null };
      try {
        const prepared = await candidate(String(id), signal, timing, cacheInfo);
        if (signal?.aborted) throw new DOMException("The request was cancelled.", "AbortError");
        const result = { ...prepared, score: await score(String(id), prepared, computeWithheld, timing, cacheInfo) };
        timing.totalMs = now() - started - timing.modelWaitMs; // as in Milestone 3: excludes the one-time model load
        result.timing = timing;
        result.cache = cacheInfo;
        const { subbands, subints, phaseBins } = prepared.summary.shape;
        record({ kind: "analysis", ...timing, cache: { ...cacheInfo }, shape: `${subbands}x${subints}x${phaseBins}`, scored: Boolean(result.score.available) });
        return result;
      } catch (error) {
        if (error?.name === "AbortError") record({ kind: "cancelled" });
        else record({ kind: "error", stage: cacheInfo.candidate === "miss" && !timing.fetchMs ? "fetch" : "prepare", message: error.message });
        throw error;
      }
    },
    /** True when the plot's prepared candidate is cached (no fetch needed). */
    cached: (id) => candidates.has(prepKey(String(id))),
    /** Drop one plot's cached results, or everything. */
    invalidate({ plotId } = {}) {
      if (plotId === undefined) {
        candidates.clear();
        scores.clear();
        return;
      }
      const prefix = `${plotId}|`;
      candidates.deleteWhere((k) => k.startsWith(prefix));
      scores.deleteWhere((k) => k.startsWith(prefix));
    },
    /** Free scores computed by any model other than `scorer` (after a model replacement). */
    retainModel(scorer) {
      const current = `|${modelKey(scorer)}|`;
      return scores.deleteWhere((k) => !k.includes(current));
    },
    stats: () => ({ candidates: candidates.stats(), scores: scores.stats() }),
  };
}
