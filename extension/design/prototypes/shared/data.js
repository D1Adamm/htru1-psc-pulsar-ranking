// Shared synthetic data layer for the Milestone 6 design prototypes.
//
// Runs the extension's real analysis pipeline (src/core: payload validation, EXP-011
// features, coverage policy, indicators, score presentation and interpretation) on the
// committed SYNTHETIC fixtures (tests/fixtures/features_v1.json). Scores are the deployed
// model's own outputs on those synthetic payloads, as committed in
// tests/fixtures/hybrid_area_rownorm_v1.json (computed in Python, parity-checked in JS).
//
// The held-out comparison uses SYNTHETIC stand-in values in the real schema: the real
// reference is fitted on PSC data and stays local (DATA_USE.md). Every prototype must say so.
// No PSC data, no network beyond this local server, no model weights loaded.

import { createAnalysisService } from "/src/core/service.js";
import { DEPLOYED_MODEL, ROLLBACK_MODEL } from "/src/core/model_config.js";
import { HYBRID_AREA_ROWNORM_LABEL, HYBRID_AREA_ROWNORM_NOTES } from "/src/core/scorers/hybrid_area_rownorm.js";
import { HYBRID_E2_LABEL, HYBRID_E2_NOTES } from "/src/core/scorers/hybrid_e2.js";
import { heatmapGrid, maskedRows, repeatCycles } from "/src/core/display.js";

export { heatmapGrid, maskedRows, repeatCycles };

const json = async (path) => {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`could not load ${path} (HTTP ${r.status})`);
  return r.json();
};

/** Deterministic synthetic stand-in for the held-out score reference (real schema). */
function syntheticScoreReference(model = DEPLOYED_MODEL, ranges = null) {
  let s = 20261207;
  const rand = () => ((s = (s * 1103515245 + 12345) % 2147483648) / 2147483648);
  const spread = (n, lo, hi) =>
    Array.from({ length: n }, () => Math.round((lo + (hi - lo) * (rand() * 0.5 + rand() * 0.5)) * 1000) / 1000).sort((a, b) => a - b);
  const block = (np, nr, nn, [plo, phi], [rlo, rhi], [nlo, nhi]) => ({
    known_pulsar: { units: np, values: spread(np, plo, phi) },
    rfi: { units: nr, values: spread(nr, rlo, rhi) },
    noise: { units: nn, values: spread(nn, nlo, nhi) },
  });
  return {
    scorer: model.scorer,
    reference_version: "prototype-synthetic",
    min_units_for_text: 10,
    unit: "one value per source, RFI night or noise observation",
    caveat: "Prototype: synthetic stand-in comparison values in the real format. The real held-out reference is local only.",
    surveys: ranges ?? {
      ao327: block(11, 24, 3, [2.5, 9], [-13, -4.5], [-9, -6]),
      gbncc: block(12, 12, 4, [0.5, 8], [-9, 3.5], [-8, -5.5]),
    },
  };
}

const CATALOGUE = [
  { id: "SYN-1041", fixture: "narrow_pulse_200_bins", meta: { candidate: "ACCEL_Cand_3", lowdm: 20.1, highdm: 29.9, ra_hms: "19:21:44.8", dec_dms: "+21:53:02" } },
  { id: "SYN-1042", fixture: "masked_channels_gbncc_like", meta: { candidate: "ACCEL_Cand_1", lowdm: 15, highdm: 35, ra_hms: "05:34:31.9", dec_dms: "+22:00:52" } },
  { id: "SYN-1043", fixture: "narrowband_signal", meta: { candidate: "ACCEL_Cand_7", lowdm: 0, highdm: 12, ra_hms: "17:45:40.0", dec_dms: "-28:59:58" } },
  { id: "SYN-1044", fixture: "bursty_in_time", meta: { candidate: "ACCEL_Cand_2", lowdm: 2, highdm: 18, ra_hms: "08:35:20.6", dec_dms: "-45:10:35" } },
  { id: "SYN-1045", fixture: "flat_arrays", meta: { candidate: "ACCEL_Cand_9", lowdm: 90, highdm: 140, ra_hms: "12:01:07.3", dec_dms: "+14:11:20" } },
  { id: "SYN-1046", fixture: "many_subbands_24_bins", meta: { candidate: "ACCEL_Cand_4", lowdm: 10, highdm: 30, ra_hms: "03:32:59.4", dec_dms: "+54:34:44" } },
  { id: "SYN-1047", fixture: "broad_sinusoid_50_bins", meta: { candidate: "ACCEL_Cand_1", lowfreq: 720, highfreq: 920, lowdm: 0, highdm: 40, ra_hms: "18:12:05.1", dec_dms: "-17:44:12" }, note: "GBT 820 MHz: outside training coverage" },
  { id: "SYN-1048", error: "image-only" },
  { id: "SYN-1049", error: "single-pulse" },
  { id: "SYN-1050", error: "http-404" },
  { id: "SYN-1051", error: "signed-out" },
];

/** What a reviewer would see in a PSC list: ID plus a few facts (no class labels). */
export const LIST = CATALOGUE.map(({ id, error, note }) => ({ id, kind: error ? "error" : "candidate", note: note ?? null }));

/**
 * @returns {Promise<{list, analyze, medians, model, trainingRanges, scoreReferenceCaveat, isSynthetic: true}>}
 * analyze(id, {computeWithheld, noModel, delayMs, signal}) resolves to the extension's
 * result object (summary, features, warnings, policy, indicators, score, timing, cache,
 * payload) or rejects with an Error whose message is the panel's text.
 */
/**
 * options.model: "deployed" (default; hybrid_area_rownorm_v1 committed fixture outputs) or
 * "rollback" (hybrid_E2: its committed fixture outputs AND its committed stacker, so the
 * three class logits and the exact per-input explanation can be computed in the browser).
 */
export async function loadPrototypeData({ model = "deployed" } = {}) {
  const rollback = model === "rollback";
  const MODEL = rollback ? ROLLBACK_MODEL : DEPLOYED_MODEL;
  const [fixtures, scored, stacker, reference] = await Promise.all([
    json("/tests/fixtures/features_v1.json"),
    json(rollback ? "/tests/fixtures/hybrid_e2_v1.json" : "/tests/fixtures/hybrid_area_rownorm_v1.json"),
    rollback ? json("/models/hybrid_e2/stacker.json") : null,
    json("/src/core/reference_v1.json"),
  ]);
  const payloads = Object.fromEntries(fixtures.cases.map((c) => [c.name, c.payload]));
  const scores = Object.fromEntries(scored.cases.map((c) => [c.name, c]));
  const scoreReference = syntheticScoreReference(MODEL);

  const payloadFor = (entry) => {
    if (entry.error === "image-only") return { meta: { telescope: "Arecibo", bestdm: 30 }, FvP: [], TvP: [], image: "plot.png" };
    if (entry.error === "single-pulse") return { meta: { telescope: "GBT", bestdm: 55 }, spp: { events: [] } };
    const base = structuredClone(payloads[entry.fixture]);
    base.meta = { ...base.meta, ...entry.meta, syn_case: entry.fixture };
    return base;
  };

  // A stand-in scorer with the deployed scorer's interface. It replays the deployed model's
  // committed outputs for these synthetic payloads; no model file is loaded.
  const artifacts = { onnx_sha256: MODEL.artifacts.onnx_sha256, stacker_sha256: MODEL.artifacts.stacker_sha256 };
  Object.assign(scoreReference, artifacts);
  const fakeScorer = {
    id: MODEL.scorer,
    version: `${MODEL.sourceRun}/${MODEL.featureVersion}`,
    artifacts,
    scoreReference,
    async score({ payload, summary }) {
      if (summary.telescope !== "Arecibo" && summary.telescope !== "GBT") {
        return { available: false, reason: `${MODEL.scorer} gives no score for telescope "${summary.telescope ?? "unknown"}": it was trained only on Arecibo (AO327) and GBT (GBNCC) data.` };
      }
      const ref = scores[payload.meta.syn_case];
      if (!ref?.available) throw new Error("no committed output for this synthetic case");
      return {
        available: true,
        value: ref.score,
        kind: "priority-score",
        label: rollback ? HYBRID_E2_LABEL : HYBRID_AREA_ROWNORM_LABEL,
        notes: [...(rollback ? HYBRID_E2_NOTES : HYBRID_AREA_ROWNORM_NOTES)],
        details: { model: MODEL.scorer, version: fakeScorer.version, cnnLogits: ref.cnn_logits, cnnLogOdds: ref.cnn_pulsar_log_odds, stackerInput: ref.stacker_input, stackerLogits: ref.stacker_logits, timing: { sessionLoadMs: 0, preprocessMs: 2.1, inferenceMs: 0.6, stackerMs: 0.1 } },
      };
    },
  };

  const services = new Map();
  const serviceFor = ({ noModel = false, delayMs = 350 } = {}) => {
    const key = `${noModel}|${delayMs}`;
    if (!services.has(key)) {
      services.set(
        key,
        createAnalysisService({
          reference,
          scoreReference,
          scorerUnavailableReason: () => "the model files are not installed in this build",
          getScorer: async () => (noModel ? null : fakeScorer),
          fetchPlot: async (id, { signal } = {}) => {
            await new Promise((resolve, reject) => {
              const t = setTimeout(resolve, delayMs);
              signal?.addEventListener("abort", () => (clearTimeout(t), reject(new DOMException("cancelled", "AbortError"))), { once: true });
            });
            const entry = CATALOGUE.find((c) => c.id === id);
            if (!entry || entry.error === "http-404") throw Object.assign(new Error("PSC returned HTTP 404."), { status: 404, code: "not-found" });
            if (entry.error === "signed-out") throw Object.assign(new Error("PSC refused the request. Sign in with an account that can view this candidate."), { status: 403, code: "signed-out" });
            return payloadFor(entry);
          },
        }),
      );
    }
    return services.get(key);
  };

  return {
    isSynthetic: true,
    list: LIST,
    model: { id: MODEL.scorer, version: fakeScorer.version, rollback: rollback ? null : "hybrid_E2", deployed: DEPLOYED_MODEL.scorer, isRollback: rollback },
    /** The committed stacker (rollback mode only), for the exact explanation. */
    stacker,
    scoreReference,
    reference,
    scoreReferenceCaveat: scoreReference.caveat,
    /** Training medians per class for a feature (the comparison-ruler marks). */
    medians: (survey, feature) => {
      const m = reference.feature_medians?.[survey];
      return m ? { known_pulsar: m.known_pulsar?.[feature], rfi: m.rfi?.[feature], noise: m.noise?.[feature] } : null;
    },
    trainingRanges: reference.surveys,
    analyze: (id, opts = {}) => serviceFor(opts).analyze(id, { computeWithheld: opts.computeWithheld, signal: opts.signal }),
    invalidate: () => services.forEach((s) => s.invalidate()),
  };
}
