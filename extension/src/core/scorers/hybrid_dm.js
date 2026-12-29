// hybrid_dm_v2 scorer: the EXP-018 retrained model, which also reads the DM graph.
//
// Five CNNs (same input as hybrid_area_rownorm_v1), each trained without one fifth of the
// pulsar sources and RFI nights; their clipped log-odds are averaged. That average, the seven
// EXP-011 image features, seven pulse features and eight DM-graph shape features go to a
// three-class logistic regression. The telescope is used only to check coverage, never as
// an input.

import { IMAGE_FEATURES } from "../features.js";
import { DM_SHAPE_FEATURES, PULSE_FEATURES, dmInputsMissing, dmShapeFeatures, pulseFeatures } from "../features_v2.js";
import { pulsarLogOdds } from "../hybrid.js";
import { AREA_ROWNORM_SIZE, areaRownormInput } from "../preprocess_area_rownorm.js";
import { createHybridCnnScorer } from "./hybrid_cnn.js";

export const HYBRID_DM_ID = "hybrid_dm_v2";
export const HYBRID_DM_LABEL = "Experimental priority score (hybrid_dm_v2)";
export const HYBRID_DM_NOTES = Object.freeze([
  "Uncalibrated log-odds from the retrained model; higher means review sooner. Not a probability.",
  "EXP-018 did not show it clearly better than the model it replaced: fewer false alarms overall, but it may miss a few more faint Green Bank pulsars.",
]);
export const HYBRID_DM_FEATURES = Object.freeze(["cnn_pulsar_log_odds", ...IMAGE_FEATURES, ...PULSE_FEATURES, ...DM_SHAPE_FEATURES]);
const CNN_CLIP = 10;

/** Mean over the CNNs of each one's pulsar log-odds, limited to +-10 (src/exp018/model.py). */
export function ensembleLogOdds(logits) {
  let sum = 0;
  for (let i = 0; i < logits.length; i += 3) sum += Math.min(Math.max(pulsarLogOdds(logits.slice(i, i + 3)), -CNN_CLIP), CNN_CLIP);
  return sum / (logits.length / 3);
}

export function dmModelInput(cnnLogOdds, features, payload) {
  const all = { cnn_pulsar_log_odds: cnnLogOdds, ...features, ...pulseFeatures(payload.FvP, payload.TvP), ...dmShapeFeatures(payload) };
  return HYBRID_DM_FEATURES.map((name) => all[name]);
}

export function createHybridDmScorer({ ort, model, stacker, artifacts = null, scoreReference = null }) {
  return createHybridCnnScorer({
    id: HYBRID_DM_ID,
    label: HYBRID_DM_LABEL,
    notes: HYBRID_DM_NOTES,
    cnnInput: areaRownormInput,
    size: AREA_ROWNORM_SIZE,
    stackerFeatures: HYBRID_DM_FEATURES,
    logOdds: ensembleLogOdds,
    buildInput: dmModelInput,
    unusable: dmInputsMissing,
    ort,
    model,
    stacker,
    artifacts,
    scoreReference,
  });
}
