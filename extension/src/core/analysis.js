// One entry point from a raw plot JSON payload to everything the panel shows.
// Pure apart from the scorer, which is async (ONNX inference).

import { coverageWarnings, scorePolicy } from "./coverage.js";
import { FEATURE_VERSION, candidateFeatures } from "./features.js";
import { buildIndicators } from "./indicators.js";
import { interpretScore } from "./interpret.js";
import { summarizePayload, validatePayload } from "./payload.js";
import { getScorer, indicatorsOnly } from "./scorers.js";

/**
 * @param {object} options
 * @param {string} [options.scorerId]          default: indicators only
 * @param {object} [options.scoreReference]    held-out reference for interpretation
 * @param {boolean} [options.computeWithheld]  reviewer asked to score despite major coverage warnings
 */
export async function analyzePayload(raw, reference, { scorerId, scoreReference, computeWithheld = false } = {}) {
  const payload = validatePayload(raw);
  const summary = summarizePayload(payload);
  const features = candidateFeatures(payload);
  const { survey, warnings } = coverageWarnings(summary, reference);
  const indicators = buildIndicators(features, summary, reference, survey);
  const policy = scorePolicy(warnings);
  const modelScorer = scorerId && scorerId !== indicatorsOnly.id;

  let score;
  if (modelScorer && policy.decision === "withhold" && !computeWithheld) {
    score = {
      available: false,
      withheld: true,
      reason: "Score withheld: this candidate is outside the model's training coverage.",
      majors: policy.majors,
    };
  } else {
    try {
      score = await getScorer(scorerId).score({ payload, features, summary, survey });
    } catch (error) {
      score = { available: false, reason: `The model could not score this candidate: ${error.message}` };
    }
    if (score.available) {
      score.minorWarnings = policy.minors;
      score.outOfCoverage = policy.decision === "withhold";
      // Held-out comparisons only make sense inside coverage.
      score.interpretation = score.outOfCoverage ? null : interpretScore(score.value, scoreReference, survey);
    }
  }
  return { featureVersion: FEATURE_VERSION, payload, summary, features, survey, warnings, policy, indicators, score };
}
