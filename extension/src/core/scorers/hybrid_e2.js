// hybrid_E2 scorer (EXP-011 v0): E2 CNN via ONNX Runtime + stacker over physical features.
//
// The runtime is injected, so the same code runs in Node tests (onnxruntime-web from
// node_modules) and in the extension (the locally vendored copy). It never fetches
// anything itself: `model` is either the model bytes or an extension-local URL that
// ONNX Runtime loads under the extension's connect-src 'self' policy.
//
// Inference calls are serialized on the one session, so rapid candidate switching
// never runs two inferences at once. Timings are reported with each score.
//
// Session lifecycle (Milestone 4): the session is created once and reused. If an
// inference throws, the session is released and recreated on the next call, so a
// wedged runtime recovers without reloading the panel. dispose() releases it for good
// (used when the deployed model is replaced).

import { FEATURE_VERSION } from "../features.js";
import { pulsarLogOdds, stackerInput, stackerScore, surveyIndicator, validateStacker } from "../hybrid.js";
import { CNN_SIZE, cnnInput } from "../preprocess.js";

export const HYBRID_E2_ID = "hybrid_E2";
export const HYBRID_E2_LABEL = "Experimental priority score (hybrid_E2)";

const now = () => (globalThis.performance ?? Date).now();

export function createHybridE2Scorer({ ort, model, stacker, artifacts = null }) {
  validateStacker(stacker, FEATURE_VERSION);
  let sessionPromise = null;
  let sessionLoadMs = null;
  let queue = Promise.resolve();
  let disposed = false;
  let sessionsCreated = 0;

  const release = async () => {
    const pending = sessionPromise;
    sessionPromise = null;
    try {
      const session = await pending;
      await session?.release?.();
    } catch {
      // a session that failed to load, or is already gone, has nothing to release
    }
  };

  const getSession = () => {
    if (disposed) return Promise.reject(new Error("the model was unloaded"));
    return (sessionPromise ??= (async () => {
      const started = now();
      try {
        const session = await ort.InferenceSession.create(model, { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
        sessionLoadMs = now() - started;
        sessionsCreated++;
        return session;
      } catch (error) {
        sessionPromise = null; // allow a retry
        throw new Error(`model failed to load (${error.message})`);
      }
    })());
  };

  const serialized = (task) => {
    const run = queue.then(task, task);
    queue = run.catch(() => {});
    return run;
  };

  return {
    id: HYBRID_E2_ID,
    version: `${stacker.source_run}/${stacker.feature_version}`,
    /** Artifact hashes ({onnx_sha256, stacker_sha256}) from model_config.js; part of the cache key. */
    artifacts,
    /** Create the session ahead of the first candidate; resolves to the load time in ms. */
    async warmup() {
      await getSession();
      return sessionLoadMs;
    },
    /** Release the session; the next score() creates a new one. */
    reset: release,
    /** Release the session for good (model replacement). */
    async dispose() {
      disposed = true;
      await release();
    },
    stats: () => ({ sessionsCreated, sessionLoadMs, sessionOpen: sessionPromise !== null }),
    async score({ payload, features, summary }) {
      const survey = surveyIndicator(summary?.telescope ?? payload.meta?.telescope, stacker);
      if (survey === null) {
        return {
          available: false,
          reason: `hybrid_E2 gives no score for telescope "${summary?.telescope ?? "unknown"}": it was trained only on Arecibo (AO327) and GBT (GBNCC) data.`,
        };
      }
      return serialized(async () => {
        // Inside the queue, so a reset by an earlier failed call is seen here.
        const session = await getSession();
        const t0 = now();
        const input = new ort.Tensor("float32", cnnInput(payload.FvP, payload.TvP), [1, 2, CNN_SIZE, CNN_SIZE]);
        const t1 = now();
        let output;
        try {
          output = await session.run({ image: input });
        } catch (error) {
          await release(); // recreate on the next call
          throw new Error(`inference failed (${error.message})`);
        }
        const t2 = now();
        const cnnLogits = Array.from(output.logits.data, Number);
        output.logits.dispose?.();
        input.dispose?.();
        const cnnLogOdds = pulsarLogOdds(cnnLogits);
        const x = stackerInput(cnnLogOdds, features, survey);
        const value = stackerScore(stacker, x);
        const t3 = now();
        if (!Number.isFinite(value)) throw new Error("non-finite score");
        return {
          available: true,
          value,
          kind: "priority-score",
          label: HYBRID_E2_LABEL,
          notes: [
            "Uncalibrated log-odds from one EXP-011 model pair; higher means review sooner. Not a probability.",
            "Evaluated only on reused AO327/GBNCC data; not confirmed on new data.",
          ],
          details: {
            cnnLogits,
            cnnLogOdds,
            stackerInput: x,
            version: `${stacker.source_run}/${stacker.feature_version}`,
            timing: { sessionLoadMs, preprocessMs: t1 - t0, inferenceMs: t2 - t1, stackerMs: t3 - t2 },
          },
        };
      });
    },
  };
}
