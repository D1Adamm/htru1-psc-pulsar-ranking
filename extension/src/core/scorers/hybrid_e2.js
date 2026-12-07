// hybrid_E2 scorer (EXP-011 v0): E2 CNN via ONNX Runtime + stacker over physical features.
//
// Deployed in Milestones 3 and 4; from Milestone 5 it is the rollback model (see
// core/model_config.js and MILESTONE5.md). Its behaviour, input (preprocess.js), notes
// and artifacts are unchanged; the session handling now lives in hybrid_cnn.js, shared
// with the deployed hybrid_area_rownorm_v1.

import { CNN_SIZE, cnnInput } from "../preprocess.js";
import { createHybridCnnScorer } from "./hybrid_cnn.js";

export const HYBRID_E2_ID = "hybrid_E2";
export const HYBRID_E2_LABEL = "Experimental priority score (hybrid_E2)";
export const HYBRID_E2_NOTES = Object.freeze([
  "Uncalibrated log-odds from one EXP-011 model pair; higher means review sooner. Not a probability.",
  "Evaluated only on reused AO327/GBNCC data; not confirmed on new data.",
]);

export function createHybridE2Scorer({ ort, model, stacker, artifacts = null, scoreReference = null }) {
  return createHybridCnnScorer({ id: HYBRID_E2_ID, label: HYBRID_E2_LABEL, notes: HYBRID_E2_NOTES, cnnInput, size: CNN_SIZE, ort, model, stacker, artifacts, scoreReference });
}
