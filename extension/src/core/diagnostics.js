// Local performance diagnostics: a bounded ring of recent events, summarized on demand.
// In memory only and never sent anywhere. Events carry timings, shapes and outcomes,
// never plot IDs or plot data.

const quantile = (sorted, q) => (sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))] : null);

function describe(values) {
  const finite = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!finite.length) return null;
  return { n: finite.length, median: quantile(finite, 0.5), p95: quantile(finite, 0.95), max: finite[finite.length - 1] };
}

export const STAGES = ["fetchMs", "prepareMs", "scoreMs", "totalMs"];

export function createDiagnostics({ capacity = 200 } = {}) {
  let events = [];
  const counts = { analyses: 0, errors: 0, fetches: 0, fetchRetries: 0, dedupes: 0, cancelled: 0 };
  let model = null;

  return {
    record(event) {
      if (event.kind === "analysis") counts.analyses++;
      if (event.kind === "error") counts.errors++;
      if (event.kind === "fetch") {
        counts.fetches++;
        if (event.retrying) counts.fetchRetries++;
      }
      if (event.kind === "dedupe") counts.dedupes++;
      if (event.kind === "cancelled") counts.cancelled++;
      if (event.kind === "model") model = { ...event };
      events.push({ ...event, at: Date.now() });
      if (events.length > capacity) events = events.slice(-capacity);
    },
    summary() {
      const analyses = events.filter((e) => e.kind === "analysis");
      const stages = Object.fromEntries(STAGES.map((s) => [s, describe(analyses.map((e) => e[s]))]));
      const cold = analyses.filter((e) => e.cache?.candidate === "miss");
      const warm = analyses.filter((e) => e.cache?.candidate === "hit");
      return {
        counts: { ...counts },
        stages,
        firstViewMs: describe(cold.map((e) => e.totalMs)),
        repeatViewMs: describe(warm.map((e) => e.totalMs)),
        model,
        recentErrors: events.filter((e) => e.kind === "error").slice(-5).map(({ stage, message, at }) => ({ stage, message, at })),
        window: events.length,
      };
    },
    clear() {
      events = [];
      for (const k of Object.keys(counts)) counts[k] = 0;
    },
  };
}
