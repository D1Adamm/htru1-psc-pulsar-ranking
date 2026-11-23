// One entry point from a raw plot JSON payload to everything the panel shows.
// Pure apart from the scorer, which is async so Milestone 2 can run ONNX inference.

import { coverageWarnings } from "./coverage.js";
import { FEATURE_VERSION, candidateFeatures } from "./features.js";
import { buildIndicators } from "./indicators.js";
import { summarizePayload, validatePayload } from "./payload.js";
import { getScorer } from "./scorers.js";

export async function analyzePayload(raw, reference, { scorerId } = {}) {
  const payload = validatePayload(raw);
  const summary = summarizePayload(payload);
  const features = candidateFeatures(payload);
  const { survey, warnings } = coverageWarnings(summary, reference);
  const indicators = buildIndicators(features, summary, reference, survey);
  let score;
  try {
    score = await getScorer(scorerId).score({ payload, features, summary, survey });
  } catch (error) {
    score = { available: false, reason: `Scorer failed: ${error.message}` };
  }
  return { featureVersion: FEATURE_VERSION, payload, summary, features, survey, warnings, indicators, score };
}
