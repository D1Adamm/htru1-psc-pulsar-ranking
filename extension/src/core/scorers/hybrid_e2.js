// hybrid_E2 scorer (EXP-011 v0): E2 CNN via ONNX Runtime + stacker over physical features.
//
// The runtime is injected, so the same code runs in Node tests (onnxruntime-web from
// node_modules) and in the extension (the locally vendored copy). It never fetches
// anything itself: `model` is either the model bytes or an extension-local URL that
// ONNX Runtime loads under the extension's connect-src 'self' policy.

import { FEATURE_VERSION } from "../features.js";
import { pulsarLogOdds, stackerInput, stackerScore, surveyIndicator, validateStacker } from "../hybrid.js";
import { CNN_SIZE, cnnInput } from "../preprocess.js";

export const HYBRID_E2_ID = "hybrid_E2";
export const HYBRID_E2_LABEL = "Experimental priority score (hybrid_E2)";

export function createHybridE2Scorer({ ort, model, stacker }) {
  validateStacker(stacker, FEATURE_VERSION);
  let session = null;
  const getSession = () => (session ??= ort.InferenceSession.create(model, { executionProviders: ["wasm"], graphOptimizationLevel: "all" }));

  return {
    id: HYBRID_E2_ID,
    version: `${stacker.source_run}/${stacker.feature_version}`,
    async score({ payload, features, summary }) {
      const survey = surveyIndicator(summary?.telescope ?? payload.meta?.telescope, stacker);
      if (survey === null) {
        return {
          available: false,
          reason: `hybrid_E2 gives no score for telescope "${summary?.telescope ?? "unknown"}": it was trained only on Arecibo (AO327) and GBT (GBNCC) data.`,
        };
      }
      const input = new ort.Tensor("float32", cnnInput(payload.FvP, payload.TvP), [1, 2, CNN_SIZE, CNN_SIZE]);
      const output = await (await getSession()).run({ image: input });
      const cnnLogits = Array.from(output.logits.data, Number);
      const cnnLogOdds = pulsarLogOdds(cnnLogits);
      const x = stackerInput(cnnLogOdds, features, survey);
      return {
        available: true,
        value: stackerScore(stacker, x),
        kind: "priority-score",
        label: HYBRID_E2_LABEL,
        notes: [
          "Uncalibrated log-odds from one EXP-011 model pair; higher means rank earlier. Not a probability.",
          "Evaluated only on reused AO327/GBNCC data; not confirmed on new data.",
        ],
        details: { cnnLogits, cnnLogOdds, stackerInput: x },
      };
    },
  };
}
