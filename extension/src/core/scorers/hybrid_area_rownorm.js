// hybrid_area_rownorm_v1 scorer (Milestone 5): the frozen EXP-012 candidate selected in
// EXP-016. Same structure as hybrid_E2 (CNN log-odds + the seven EXP-011 image features +
// survey indicator -> three-class logistic regression); the CNN was trained on area
// resampling with robust per-row normalization (preprocess_area_rownorm.js).
//
// The selection is exploratory: it used existing EXP-013 to EXP-015 evidence on reused
// rows, and no independent data. The notes say so next to every score.

import { AREA_ROWNORM_SIZE, areaRownormInput } from "../preprocess_area_rownorm.js";
import { createHybridCnnScorer } from "./hybrid_cnn.js";

export const HYBRID_AREA_ROWNORM_ID = "hybrid_area_rownorm_v1";
export const HYBRID_AREA_ROWNORM_LABEL = "Experimental priority score (hybrid_area_rownorm_v1)";
export const HYBRID_AREA_ROWNORM_NOTES = Object.freeze([
  "Uncalibrated log-odds from one frozen model pair; higher means review sooner. Not a probability.",
  "Chosen in EXP-016 from reused AO327/GBNCC data only (exploratory); not confirmed on new data.",
]);

export function createHybridAreaRownormScorer({ ort, model, stacker, artifacts = null, scoreReference = null }) {
  return createHybridCnnScorer({
    id: HYBRID_AREA_ROWNORM_ID,
    label: HYBRID_AREA_ROWNORM_LABEL,
    notes: HYBRID_AREA_ROWNORM_NOTES,
    cnnInput: areaRownormInput,
    size: AREA_ROWNORM_SIZE,
    ort,
    model,
    stacker,
    artifacts,
    scoreReference,
  });
}
