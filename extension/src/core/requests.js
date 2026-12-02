// Plot requests: de-duplication, cancellation, timeouts and controlled retries.
// Pure; the transport (the message to the PSC tab's content script) is injected.
//
// Policy for PSC (one GET per plot the reviewer opens):
// - concurrent requests for the same plot share one transport call;
// - a caller that gives up (AbortSignal) stops waiting at once; the shared request is
//   cancelled only when no caller is still waiting for it;
// - each attempt has a timeout;
// - only transient failures are retried (network error, timeout, HTTP 408/425/429/5xx),
//   at most `retries` times with fixed backoff. Sign-in problems (401/403), missing
//   plots (404) and non-JSON replies are never retried.

export const TRANSIENT_STATUS = new Set([408, 425, 429, 500, 502, 503, 504]);

export class RequestError extends Error {
  constructor(message, { status = null, transient = false, code = "failed" } = {}) {
    super(message);
    this.name = "RequestError";
    this.status = status;
    this.transient = transient;
    this.code = code;
  }
}

export const isAbort = (error) => error?.name === "AbortError";
const abortError = () => new DOMException("The request was cancelled.", "AbortError");

/** Turn a transport reply ({ok, payload} | {ok:false, status?, error?, transient?, aborted?}) into a payload or a RequestError. */
export function classifyReply(reply) {
  if (reply?.ok) return reply.payload;
  if (reply?.aborted) throw abortError();
  const status = Number.isInteger(reply?.status) ? reply.status : null;
  const transient = Boolean(reply?.transient) || (status !== null && TRANSIENT_STATUS.has(status));
  throw new RequestError(reply?.error || "The request failed.", { status, transient, code: transient ? "transient" : "failed" });
}

function sleep(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(abortError());
    const timer = setTimeout(done, ms);
    function done() {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }
    function onAbort() {
      clearTimeout(timer);
      reject(abortError());
    }
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

/** Resolve with `promise`, or reject when `signal` aborts (the promise keeps running). */
function untilAborted(promise, signal) {
  if (!signal) return promise;
  if (signal.aborted) return Promise.reject(abortError());
  return new Promise((resolve, reject) => {
    const onAbort = () => reject(abortError());
    signal.addEventListener("abort", onAbort, { once: true });
    promise.then(
      (v) => (signal.removeEventListener("abort", onAbort), resolve(v)),
      (e) => (signal.removeEventListener("abort", onAbort), reject(e)),
    );
  });
}

/**
 * @param {object} options
 * @param {(key: string, ctx: {signal: AbortSignal}) => Promise<object>} options.transport  resolves to a reply
 * @param {number} [options.timeoutMs=20000]  per attempt
 * @param {number} [options.retries=2]        extra attempts for transient failures
 * @param {number[]} [options.backoffMs=[600, 1800]]
 * @param {(event: object) => void} [options.onEvent]  diagnostics hook (no payload data)
 */
export function createRequester({ transport, timeoutMs = 20000, retries = 2, backoffMs = [600, 1800], wait = sleep, onEvent = () => {} }) {
  const inflight = new Map(); // key -> { promise, controller, waiters }

  async function attempt(key, shared) {
    const controller = new AbortController();
    const cancel = () => controller.abort();
    shared.addEventListener("abort", cancel, { once: true });
    let timer;
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => {
        // Reject first: aborting can make the transport reject synchronously, and the
        // timeout must win the race so it is classified (and retried) as a timeout.
        reject(new RequestError(`PSC did not answer within ${Math.round(timeoutMs / 1000)} s.`, { transient: true, code: "timeout" }));
        controller.abort();
      }, timeoutMs);
    });
    try {
      const reply = await Promise.race([transport(key, { signal: controller.signal }), timeout]);
      return classifyReply(reply);
    } finally {
      clearTimeout(timer);
      shared.removeEventListener("abort", cancel);
    }
  }

  async function run(key, shared) {
    for (let n = 0; ; n++) {
      const started = Date.now();
      try {
        const payload = await attempt(key, shared);
        onEvent({ kind: "fetch", ok: true, attempt: n + 1, ms: Date.now() - started });
        return payload;
      } catch (error) {
        if (shared.aborted) throw abortError();
        const retryable = error instanceof RequestError && error.transient && n < retries;
        onEvent({ kind: "fetch", ok: false, attempt: n + 1, ms: Date.now() - started, code: error.code ?? "failed", status: error.status ?? null, retrying: retryable });
        if (!retryable) throw error;
        await wait(backoffMs[Math.min(n, backoffMs.length - 1)], shared);
      }
    }
  }

  return {
    /** Resolves to the payload; rejects with RequestError or an AbortError. */
    request(key, { signal } = {}) {
      if (signal?.aborted) return Promise.reject(abortError());
      let entry = inflight.get(key);
      if (!entry) {
        const controller = new AbortController();
        entry = { controller, waiters: 0, promise: null };
        entry.promise = run(key, controller.signal).finally(() => {
          if (inflight.get(key) === entry) inflight.delete(key);
        });
        entry.promise.catch(() => {}); // observed by the callers below
        inflight.set(key, entry);
      } else {
        onEvent({ kind: "dedupe" });
      }
      entry.waiters++;
      const mine = untilAborted(entry.promise, signal);
      let settled = false;
      const release = () => {
        if (settled) return;
        settled = true;
        if (--entry.waiters === 0 && inflight.get(key) === entry) {
          entry.controller.abort();
          inflight.delete(key);
        }
      };
      return mine.then(
        (payload) => ((settled = true), payload),
        (error) => {
          if (isAbort(error)) release();
          else settled = true;
          throw error;
        },
      );
    },
    inflightCount: () => inflight.size,
  };
}
