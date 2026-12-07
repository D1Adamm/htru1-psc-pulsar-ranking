// One entry point from a raw plot JSON payload to everything the panel shows.
//
// Two stages, so the analysis service (service.js) can cache them separately:
//   prepareCandidate  validation, facts, features, coverage, indicators (pure, sync;
//                     depends only on the payload, FEATURE_VERSION and the reference)
//   scoring           the model (async ONNX inference), gated by the coverage policy,
//                     then presented next to the held-out reference
// analyzePayload runs both and is unchanged for callers.

import { coverageWarnings, scorePolicy } from "./coverage.js";
import { FEATURE_VERSION, candidateFeatures } from "./features.js";
import { buildIndicators } from "./indicators.js";
import { interpretScore } from "./interpret.js";
import { referenceMatches } from "./model_config.js";
import { summarizePayload, validatePayload } from "./payload.js";
import { getScorer, indicatorsOnly } from "./scorers.js";

/** Everything that does not depend on the model. Throws on an unusable payload. */
export function prepareCandidate(raw, reference) {
  const payload = validatePayload(raw);
  const summary = summarizePayload(payload);
  const features = candidateFeatures(payload);
  const { survey, warnings } = coverageWarnings(summary, reference);
  const indicators = buildIndicators(features, summary, reference, survey);
  const policy = scorePolicy(warnings);
  return { featureVersion: FEATURE_VERSION, payload, summary, features, survey, warnings, policy, indicators };
}

/** True when the coverage policy withholds the model score and the reviewer has not overridden it. */
export const isWithheld = (prepared, computeWithheld) => prepared.policy.decision === "withhold" && !computeWithheld;

export function withheldScore(prepared) {
  return {
    available: false,
    withheld: true,
    reason: "Score withheld: this candidate is outside the model's training coverage.",
    majors: prepared.policy.majors,
  };
}

/** Run a scorer; a thrown error becomes an unavailable score with the reason (and `failed: true`). */
export async function runScorer(scorer, prepared) {
  const { payload, features, summary, survey } = prepared;
  try {
    return await scorer.score({ payload, features, summary, survey });
  } catch (error) {
    return { available: false, failed: true, reason: `The model could not score this candidate: ${error.message}` };
  }
}

/**
 * Add the presentation fields to a scorer's output, without mutating it (it may be
 * cached). The held-out comparison is given only inside coverage, and only when the
 * score reference was made with this exact model.
 */
export function presentScore(raw, prepared, { scorer, scoreReference }) {
  if (!raw.available) return { ...raw };
  const outOfCoverage = prepared.policy.decision === "withhold";
  const matches = referenceMatches(scoreReference, scorer);
  const minorWarnings = [...prepared.policy.minors];
  if (!outOfCoverage && scoreReference && !matches) {
    minorWarnings.push({ level: "minor", code: "reference-mismatch", message: "The held-out comparison was made for a different model version, so it is not shown." });
  }
  return {
    ...raw,
    minorWarnings,
    outOfCoverage,
    interpretation: outOfCoverage || !matches ? null : interpretScore(raw.value, scoreReference, prepared.survey),
  };
}

/**
 * @param {object} options
 * @param {string} [options.scorerId]          default: indicators only
 * @param {object} [options.scoreReference]    held-out reference for interpretation
 * @param {boolean} [options.computeWithheld]  reviewer asked to score despite major coverage warnings
 */
export async function analyzePayload(raw, reference, { scorerId, scoreReference, computeWithheld = false } = {}) {
  const prepared = prepareCandidate(raw, reference);
  const modelScorer = scorerId && scorerId !== indicatorsOnly.id;
  if (modelScorer && isWithheld(prepared, computeWithheld)) return { ...prepared, score: withheldScore(prepared) };
  let scorer = null;
  let output;
  try {
    scorer = getScorer(scorerId);
  } catch (error) {
    output = { available: false, reason: `The model could not score this candidate: ${error.message}` };
  }
  output ??= await runScorer(scorer, prepared);
  return { ...prepared, score: presentScore(output, prepared, { scorer, scoreReference: scorer?.scoreReference ?? scoreReference }) };
}
