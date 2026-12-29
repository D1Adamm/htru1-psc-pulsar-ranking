// Load one configured model (Milestone 5): read its files, check their sha256, check the
// stacker and score reference belong to it, and create its scorer. Pure: file reading and
// ONNX Runtime are injected (sidepanel/model_runtime.js in the extension, node:fs in tests),
// so the deployed and rollback paths are tested exactly as the panel runs them.

import { verifiedBytes } from "./integrity.js";
import { createHybridAreaRownormScorer } from "./scorers/hybrid_area_rownorm.js";
import { createHybridDmScorer } from "./scorers/hybrid_dm.js";
import { createHybridE2Scorer } from "./scorers/hybrid_e2.js";

export const FACTORIES = Object.freeze({
  hybrid_E2: createHybridE2Scorer,
  hybrid_area_rownorm_v1: createHybridAreaRownormScorer,
  hybrid_dm_v2: createHybridDmScorer,
});

const decode = (bytes) => JSON.parse(new TextDecoder().decode(bytes));

/**
 * @param {object} config        an entry of MODELS (core/model_config.js)
 * @param {object} o.ort         ONNX Runtime (web)
 * @param {(path: string) => Promise<Uint8Array>} o.readFile  extension-relative path -> bytes; rejects if missing
 * @returns {Promise<object>} the scorer (not yet warmed up)
 */
export async function loadModel(config, { ort, readFile }) {
  const factory = FACTORIES[config.scorer];
  if (!factory) throw new Error(`no loader for the model "${config.scorer}"`);
  const read = async (key, hashKey, what) => {
    let bytes;
    try {
      bytes = await readFile(config.files[key]);
    } catch {
      const how = config.build ? ` Build it with \`${config.build}\` in the repository, then reload the extension.` : "";
      throw new Error(`the ${config.scorer} ${what} is not installed in this build (${config.files[key]}).${how}`);
    }
    return verifiedBytes(bytes, config.artifacts[hashKey], `the ${config.scorer} ${what}`);
  };
  const [model, stackerBytes] = await Promise.all([read("onnx", "onnx_sha256", "model file"), read("stacker", "stacker_sha256", "stacker file")]);
  const stacker = decode(stackerBytes);
  if (stacker.scorer !== config.scorer || stacker.source_run !== config.sourceRun || stacker.feature_version !== config.featureVersion) {
    throw new Error(`the ${config.scorer} stacker does not match the model configuration`);
  }
  // A missing or mismatched reference costs only the held-out comparison, never the score.
  let scoreReference = null;
  try {
    scoreReference = decode(await read("scoreReference", "score_reference_sha256", "score reference"));
  } catch {
    scoreReference = null;
  }
  return factory({ ort, model, stacker, artifacts: { onnx_sha256: config.artifacts.onnx_sha256, stacker_sha256: config.artifacts.stacker_sha256 }, scoreReference });
}
