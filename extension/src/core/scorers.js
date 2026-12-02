// Pluggable model scorers.
//
// Scorer contract:
//   id:       string, e.g. "hybrid_E2"
//   version:  string tied to a frozen model artifact
//   async score({ payload, features, summary, survey }) ->
//       { available: false, reason: string }
//     | { available: true, value: number, kind: "priority-score", label: string, notes: string[], details?: object }
//
// hybrid_E2 (scorers/hybrid_e2.js) is created by sidepanel/model_runtime.js (from core/model_config.js) and
// used automatically from Milestone 3, under the coverage policy in analysis.js.
// `indicatorsOnly` remains the fallback when no model is loaded. Scores must stay
// labelled as experimental priority scores, never probabilities.

export const SCORER_API_VERSION = 1;

export const indicatorsOnly = {
  id: "indicators-only",
  version: "m2",
  async score() {
    return {
      available: false,
      reason: "No model score is shown yet. The hybrid_E2 scorer (CNN + physical features, chosen in EXP-011) is bundled and tested; showing its score to reviewers comes in Milestone 3.",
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
