// Load the locally vendored ONNX Runtime Web and create the deployed model's scorer.
//
// Everything comes from inside the extension package: vendor/ort/ (pinned, hash-checked
// copy of onnxruntime-web) and the files named in core/model_config.js. Single-threaded
// wasm, no proxy worker. The extension CSP (connect-src 'self') keeps the runtime off
// the network.
//
// Replacing the deployed model: add its factory to FACTORIES and update DEPLOYED_MODEL.
// The model manager (core/model_manager.js) calls loadDeployedModel once per panel,
// retries after failures and disposes the old scorer on replacement.

import stacker from "../../models/hybrid_e2/stacker.json" with { type: "json" };
import { DEPLOYED_MODEL } from "../core/model_config.js";
import { registerScorer } from "../core/scorers.js";
import { createHybridE2Scorer } from "../core/scorers/hybrid_e2.js";

const FACTORIES = {
  hybrid_E2: ({ ort, artifacts }) => {
    if (stacker.source_run !== DEPLOYED_MODEL.sourceRun || stacker.feature_version !== DEPLOYED_MODEL.featureVersion) {
      throw new Error("the bundled stacker does not match the deployed model configuration");
    }
    return createHybridE2Scorer({ ort, model: chrome.runtime.getURL(DEPLOYED_MODEL.files.onnx), stacker, artifacts });
  },
};

let ort = null;
async function runtime() {
  if (ort) return ort;
  try {
    ort = await import("../../vendor/ort/ort.wasm.bundle.min.mjs");
  } catch {
    throw new Error("the model runtime is not installed in this build (run `npm ci && npm run vendor` in extension/, then reload the extension)");
  }
  ort.env.wasm.wasmPaths = { wasm: chrome.runtime.getURL("vendor/ort/ort-wasm-simd-threaded.wasm") };
  ort.env.wasm.numThreads = 1;
  ort.env.wasm.proxy = false;
  return ort;
}

/**
 * Load the runtime, create the deployed scorer and its session (warm start), register it.
 * Resolves to `{ scorer, loadMs }`; rejects with a message suitable for the panel.
 */
export async function loadDeployedModel() {
  const started = performance.now();
  const factory = FACTORIES[DEPLOYED_MODEL.scorer];
  if (!factory) throw new Error(`no loader for the deployed model "${DEPLOYED_MODEL.scorer}"`);
  const scorer = factory({ ort: await runtime(), artifacts: DEPLOYED_MODEL.artifacts });
  await scorer.warmup();
  registerScorer(scorer);
  return { scorer, loadMs: performance.now() - started };
}
