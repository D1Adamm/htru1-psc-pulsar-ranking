// Model lifecycle: load once, reuse the session, recover from failures.
// Pure; the loader is injected (sidepanel/model_runtime.js in the extension).
//
// - One load at a time; every caller shares it.
// - After a failed load the panel keeps working without a score. The next request
//   retries automatically once `retryDelayMs` has passed; retry({force}) retries now.
// - replace() disposes the old scorer (releasing its ONNX session) before loading anew.

export function createModelManager({ load, retryDelayMs = 15000, now = () => Date.now(), onEvent = () => {} }) {
  const state = { status: "idle", scorer: null, error: null, loadMs: null, attempts: 0, failedAt: null, promise: null };

  function start() {
    state.status = "loading";
    state.attempts++;
    const started = now();
    state.promise = Promise.resolve()
      .then(load)
      .then(
        ({ scorer, loadMs }) => {
          Object.assign(state, { status: "ready", scorer, error: null, loadMs: loadMs ?? now() - started, failedAt: null });
          onEvent({ kind: "model", status: "ready", loadMs: state.loadMs, attempts: state.attempts, id: scorer.id, version: scorer.version });
          return scorer;
        },
        (error) => {
          Object.assign(state, { status: "failed", scorer: null, error: error.message, failedAt: now() });
          onEvent({ kind: "model", status: "failed", attempts: state.attempts, error: error.message });
          return null;
        },
      );
    return state.promise;
  }

  return {
    /** The ready scorer, or null when there is none (after waiting for a load in progress). */
    async get({ force = false } = {}) {
      if (state.status === "ready") return state.scorer;
      if (state.status === "loading") return state.promise;
      if (state.status === "idle") return start();
      if (force || now() - state.failedAt >= retryDelayMs) return start();
      return null;
    },
    retry: () => (state.status === "loading" ? state.promise : start()),
    async replace() {
      const old = state.scorer;
      Object.assign(state, { status: "idle", scorer: null });
      try {
        await old?.dispose?.();
      } catch {
        // a failed release must not block loading the replacement
      }
      return start();
    },
    status: () => ({ status: state.status, error: state.error, loadMs: state.loadMs, attempts: state.attempts, id: state.scorer?.id ?? null, version: state.scorer?.version ?? null }),
  };
}
