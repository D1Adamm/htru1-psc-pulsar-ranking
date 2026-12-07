// Pluggable model scorers.
//
// Scorer contract:
//   id:       string, e.g. "hybrid_E2"
//   version:  string tied to a frozen model artifact
//   async score({ payload, features, summary, survey }) ->
//       { available: false, reason: string }
//     | { available: true, value: number, kind: "priority-score", label: string, notes: string[], details?: object }
//
// The deployed hybrid (core/model_config.js: hybrid_area_rownorm_v1 from Milestone 5, with
// hybrid_E2 as the rollback) is created by core/model_loader.js and used automatically,
// under the coverage policy in analysis.js.
// `indicatorsOnly` remains the fallback when no model is loaded. Scores must stay
// labelled as experimental priority scores, never probabilities.

export const SCORER_API_VERSION = 1;

export const indicatorsOnly = {
  id: "indicators-only",
  version: "m2",
  async score() {
    return {
      available: false,
      reason: "No model score: no model scorer is loaded.",
    };
  },
};

const registry = new Map([[indicatorsOnly.id, indicatorsOnly]]);

export function registerScorer(scorer) {
  for (const key of ["id", "version", "score"]) {
    if (!(key in scorer)) throw new Error(`scorer is missing ${key}`);
  }
  registry.set(scorer.id, scorer);
}

export function getScorer(id = indicatorsOnly.id) {
  const scorer = registry.get(id);
  if (!scorer) throw new Error(`unknown scorer ${id}`);
  return scorer;
}
