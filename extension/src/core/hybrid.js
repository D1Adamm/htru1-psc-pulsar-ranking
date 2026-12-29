// Hybrid arithmetic that needs no runtime: CNN log-odds, survey indicator, stacker.
// Mirrors src/hybrid_e2.py. Shared by hybrid_E2 (rollback) and hybrid_area_rownorm_v1
// (Milestone 5), which use the same stacker inputs and class order. hybrid_dm_v2 uses the same
// arithmetic with its own input list (scorers/hybrid_dm.js).

import { IMAGE_FEATURES } from "./features.js";

export const STACKER_FEATURES = ["cnn_pulsar_log_odds", ...IMAGE_FEATURES, "survey_gbncc"];

const logAddExp = (a, b) => {
  const m = Math.max(a, b);
  return m === -Infinity ? -Infinity : m + Math.log(Math.exp(a - m) + Math.exp(b - m));
};

/** logit_pulsar - logaddexp(logit_rfi, logit_noise), class order [known_pulsar, rfi, noise]. */
export function pulsarLogOdds(logits) {
  return logits[0] - logAddExp(logits[1], logits[2]);
}

/** 1 for GBT (GBNCC in training), 0 for Arecibo (AO327); null for anything else. */
export function surveyIndicator(telescope, stacker) {
  const key = typeof telescope === "string" ? telescope.trim() : null;
  return key && Object.hasOwn(stacker.survey_indicator, key) ? stacker.survey_indicator[key] : null;
}

/** Stacker input vector in the frozen feature order. */
export function stackerInput(cnnLogOdds, features, survey) {
  return [cnnLogOdds, ...IMAGE_FEATURES.map((name) => features[name]), survey];
}

export function stackerLogits(stacker, x) {
  const z = x.map((v, i) => (v - stacker.scaler_mean[i]) / stacker.scaler_scale[i]);
  return stacker.coef.map((row, k) => row.reduce((sum, w, i) => sum + w * z[i], 0) + stacker.intercept[k]);
}

/** Pulsar log-odds of the stacker's softmax (sklearn predict_log_proba). */
export function stackerScore(stacker, x) {
  const logits = stackerLogits(stacker, x);
  const norm = logits.reduce((a, b) => logAddExp(a, b), -Infinity);
  const logP = logits.map((v) => v - norm);
  return logP[0] - logAddExp(logP[1], logP[2]);
}

/** Check that a stacker file belongs to `scorerId` and matches the features this code computes. */
export function validateStacker(stacker, featureVersion, scorerId = "hybrid_E2", stackerFeatures = STACKER_FEATURES) {
  if (stacker.scorer !== scorerId) throw new Error(`not a ${scorerId} stacker`);
  if (stacker.feature_version !== featureVersion) throw new Error(`stacker was fit on ${stacker.feature_version}, code computes ${featureVersion}`);
  if (JSON.stringify(stacker.features) !== JSON.stringify(stackerFeatures)) throw new Error("stacker feature order differs");
  if (JSON.stringify(stacker.classes) !== JSON.stringify(["known_pulsar", "rfi", "noise"])) throw new Error("stacker class order differs");
  const n = stackerFeatures.length;
  if (stacker.scaler_mean.length !== n || stacker.scaler_scale.length !== n || stacker.coef.some((r) => r.length !== n)) {
    throw new Error("stacker shapes differ from the feature list");
  }
}
