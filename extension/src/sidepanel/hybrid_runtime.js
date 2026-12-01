// Load the locally vendored ONNX Runtime Web and register the hybrid_E2 scorer.
//
// Everything comes from inside the extension package: vendor/ort/ (pinned, hash-checked
// copy of onnxruntime-web) and models/hybrid_e2/. Single-threaded wasm, no proxy
// worker. The extension CSP (connect-src 'self') keeps the runtime off the network.

import stacker from "../../models/hybrid_e2/stacker.json" with { type: "json" };
import { registerScorer } from "../core/scorers.js";
import { HYBRID_E2_ID, createHybridE2Scorer } from "../core/scorers/hybrid_e2.js";

let ready = null;

/**
 * Load the runtime, register the scorer and create its session (warm start).
 * Resolves to `{ id, loadMs }`; rejects with a message suitable for the panel.
 * A failed load can be retried by calling again.
 */
export function loadHybridE2() {
  ready ??= (async () => {
    const started = performance.now();
    let ort;
    try {
      ort = await import("../../vendor/ort/ort.wasm.bundle.min.mjs");
    } catch {
      throw new Error("the model runtime is not installed in this build (run `npm ci && npm run vendor` in extension/, then reload the extension)");
    }
    ort.env.wasm.wasmPaths = { wasm: chrome.runtime.getURL("vendor/ort/ort-wasm-simd-threaded.wasm") };
    ort.env.wasm.numThreads = 1;
    ort.env.wasm.proxy = false;
    const scorer = createHybridE2Scorer({ ort, model: chrome.runtime.getURL("models/hybrid_e2/cnn_e2.onnx"), stacker });
    await scorer.warmup();
    registerScorer(scorer);
    return { id: HYBRID_E2_ID, loadMs: performance.now() - started };
  })().catch((error) => {
    ready = null;
    throw error;
  });
  return ready;
}
