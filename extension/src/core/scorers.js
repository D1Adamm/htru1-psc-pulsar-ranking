// Pluggable model scorers. Milestone 1 ships none; Milestone 2 adds hybrid_E2.
//
// Scorer contract (keep stable so Milestone 2 only adds a module):
//   id:       string, e.g. "hybrid_E2"
//   version:  string tied to a frozen model artifact
//   async score({ payload, features, summary, survey }) ->
//       { available: false, reason: string }
//     | { available: true, value: number, kind: "priority-score", label: string, notes: string[] }
//
// hybrid_E2 (EXP-011) will need: the bilinear32 2x32x32 tensor (a JavaScript port of
// arrays_to_tensor), the E2 CNN as ONNX (onnxruntime-web, bundled locally, never
// from a CDN), and the stacker coefficients over [CNN log-odds, 7 image features,
// survey indicator]. Scores must stay labelled as experimental priority scores,
// never probabilities.

export const SCORER_API_VERSION = 1;

export const indicatorsOnly = {
  id: "indicators-only",
  version: "m1",
  async score() {
    return {
      available: false,
      reason: "No model score in Milestone 1. The planned scorer (hybrid_E2: CNN + physical features, chosen in EXP-011) arrives in Milestone 2.",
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
