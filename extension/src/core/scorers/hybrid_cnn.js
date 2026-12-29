// Shared hybrid scorer: a CNN through ONNX Runtime + a stacker over the EXP-011 features.
// hybrid_E2 and hybrid_area_rownorm_v1 differ only in their id, CNN input function and
// artifacts; hybrid_dm_v2 adds its own stacker inputs. All use this one implementation.
//
// The runtime is injected, so the same code runs in Node tests (onnxruntime-web from
// node_modules) and in the extension (the locally vendored copy). It never fetches
// anything itself: `model` is either the model bytes (what the extension passes, after
// checking their sha256) or an extension-local URL.
//
// Inference calls are serialized on the one session, so rapid candidate switching
// never runs two inferences at once. Timings are reported with each score.
//
// Session lifecycle (Milestone 4): the session is created once and reused. If an
// inference throws, the session is released and recreated on the next call, so a
// wedged runtime recovers without reloading the panel. dispose() releases it for good
// (used when the deployed model is replaced).

import { FEATURE_VERSION } from "../features.js";
import { STACKER_FEATURES, pulsarLogOdds, stackerInput, stackerScore, surveyIndicator, validateStacker } from "../hybrid.js";

const now = () => (globalThis.performance ?? Date).now();

/**
 * @param {object} o
 * @param {string} o.id                 scorer id; must equal stacker.scorer
 * @param {string} o.label              shown with the score; never says "probability"
 * @param {string[]} o.notes            shown with the score
 * @param {(fvp, tvp) => Float32Array} o.cnnInput
 * @param {number} o.size               CNN input height and width
 * @param {object} o.ort                ONNX Runtime (web)
 * @param {Uint8Array|string} o.model   model bytes or an extension-local URL
 * @param {object} o.stacker            the model's stacker.json
 * @param {object} [o.artifacts]        artifact hashes from model_config.js (part of the cache key)
 * @param {object} [o.scoreReference]   this model's held-out score reference, if installed
 * @param {string[]} [o.stackerFeatures]  the stacker's input names, in order
 * @param {(logits: number[]) => number} [o.logOdds]  CNN output -> pulsar log-odds
 * @param {(cnnLogOdds, features, payload, survey) => number[]} [o.buildInput]  stacker input
 * @param {(payload) => string|null} [o.unusable]  why this plot lacks something the model needs
 */
export function createHybridCnnScorer({ id, label, notes, cnnInput, size, ort, model, stacker, artifacts = null, scoreReference = null, stackerFeatures = STACKER_FEATURES, logOdds = pulsarLogOdds, buildInput = (cnn, features, _payload, survey) => stackerInput(cnn, features, survey), unusable = () => null }) {
  validateStacker(stacker, FEATURE_VERSION, id, stackerFeatures);
  let sessionPromise = null;
  let sessionLoadMs = null;
  let queue = Promise.resolve();
  let disposed = false;
  let sessionsCreated = 0;
  const version = `${stacker.source_run}/${stacker.feature_version}`;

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
    id,
    version,
    /** Artifact hashes ({onnx_sha256, stacker_sha256}) from model_config.js; part of the cache key. */
    artifacts,
    /** The held-out reference made with exactly these artifacts (analysis.js checks the hashes). */
    scoreReference,
    /** The stacker this scorer runs (read-only use: the panel's exact per-input explanation). */
    stacker,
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
          reason: `${id} gives no score for telescope "${summary?.telescope ?? "unknown"}": it was trained only on Arecibo (AO327) and GBT (GBNCC) data.`,
        };
      }
      const lacking = unusable(payload);
      if (lacking) return { available: false, reason: `No score for this plot: ${lacking}, and the model needs it.` };
      return serialized(async () => {
        // Inside the queue, so a reset by an earlier failed call is seen here.
        const session = await getSession();
        const t0 = now();
        const input = new ort.Tensor("float32", cnnInput(payload.FvP, payload.TvP), [1, 2, size, size]);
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
        const cnnLogOdds = logOdds(cnnLogits);
        const x = buildInput(cnnLogOdds, features, payload, survey);
        const value = stackerScore(stacker, x);
        const t3 = now();
        if (!Number.isFinite(value)) throw new Error("non-finite score");
        return {
          available: true,
          value,
          kind: "priority-score",
          label,
          notes: [...notes],
          details: {
            model: id,
            cnnLogits,
            cnnLogOdds,
            stackerInput: x,
            version,
            timing: { sessionLoadMs, preprocessMs: t1 - t0, inferenceMs: t2 - t1, stackerMs: t3 - t2 },
          },
        };
      });
    },
  };
}
