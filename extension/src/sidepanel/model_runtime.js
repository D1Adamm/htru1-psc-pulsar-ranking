// Load the locally vendored ONNX Runtime Web and create the deployed model's scorer.
//
// Everything comes from inside the extension package: vendor/ort/ (pinned, hash-checked
// copy of onnxruntime-web) and the files named in core/model_config.js, read through
// extension-local URLs and checked against their sha256 before use (core/model_loader.js).
// Single-threaded wasm, no proxy worker. The extension CSP (connect-src 'self') keeps the
// runtime and these reads inside the extension.
//
// Which model: DEPLOYED_MODEL in core/model_config.js (rollback: point it at
// ROLLBACK_MODEL). The model manager (core/model_manager.js) calls loadDeployedModel once
// per panel, retries after failures and disposes the old scorer on replacement.

import { DEPLOYED_MODEL } from "../core/model_config.js";
import { loadModel } from "../core/model_loader.js";
import { registerScorer } from "../core/scorers.js";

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

/** Read a file packaged with the extension; rejects if it is missing. */
async function readPackaged(path) {
  const response = await fetch(chrome.runtime.getURL(path));
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

/**
 * Load the runtime, create the deployed scorer and its session (warm start), register it.
 * Resolves to `{ scorer, loadMs }`; rejects with a message suitable for the panel.
 */
export async function loadDeployedModel() {
  const started = performance.now();
  const scorer = await loadModel(DEPLOYED_MODEL, { ort: await runtime(), readFile: readPackaged });
  await scorer.warmup();
  registerScorer(scorer);
  return { scorer, loadMs: performance.now() - started };
}
