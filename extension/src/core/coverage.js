// Training-coverage checks: how unlike the EXP-009..011 training data is this candidate?
// Warnings are information for the reviewer, never a reason to hide a candidate.

const TELESCOPE_TO_SURVEY = { Arecibo: "ao327", GBT: "gbncc" };

function overlaps([a0, a1], [b0, b1]) {
  return Math.min(a1, b1) - Math.max(a0, b0) > 0;
}

/**
 * Milestone 3 coverage policy (extension/MILESTONE3.md, section 1): any major warning
 * withholds the model score by default; minor warnings are shown beside it.
 */
export function scorePolicy(warnings) {
  const majors = warnings.filter((w) => w.level === "major");
  const minors = warnings.filter((w) => w.level !== "major");
  return { decision: majors.length ? "withhold" : "score", majors, minors };
}

/** The training survey a candidate most resembles, by telescope; null if none. */
export function matchSurvey(summary, reference) {
  const survey = TELESCOPE_TO_SURVEY[summary.telescope];
  return survey && reference.surveys[survey] ? survey : null;
}

/**
 * @returns {{survey: string|null, warnings: {level: string, code: string, message: string}[]}}
 *   level is "major" (results may not apply) or "minor" (worth knowing).
 */
export function coverageWarnings(summary, reference) {
  const warnings = [];
  const survey = matchSurvey(summary, reference);
  const known = Object.values(reference.surveys).flatMap((s) => s.telescopes);
  if (!summary.telescope) {
    warnings.push({ level: "major", code: "telescope-unknown", message: "The telescope is not stated, so training coverage cannot be checked." });
  } else if (!survey) {
    warnings.push({ level: "major", code: "telescope-unseen", message: `Telescope "${summary.telescope}" is not in the training data (${known.join(", ")}).` });
  }
  if (summary.frequencyMHz) {
    const bands = survey ? [reference.surveys[survey].frequency_mhz] : Object.values(reference.surveys).map((s) => s.frequency_mhz);
    if (!bands.some((band) => overlaps(summary.frequencyMHz, band))) {
      const [lo, hi] = summary.frequencyMHz.map((f) => f.toFixed(0));
      const trained = bands.map(([a, b]) => `${a.toFixed(0)}–${b.toFixed(0)} MHz`).join(", ");
      warnings.push({ level: "major", code: "band-unseen", message: `Observed at ${lo}–${hi} MHz; training data covers ${trained}. Indicator typical values may not apply (e.g. GBT 820 MHz drift data).` });
    }
  }
  const key = [summary.shape.subbands, summary.shape.subints, summary.shape.phaseBins];
  if (!reference.shapes_seen.some((s) => s[0] === key[0] && s[1] === key[1] && s[2] === key[2])) {
    warnings.push({ level: "minor", code: "shape-unseen", message: `Array shape ${key.join(" × ")} (subbands × subints × phase bins) never appeared in training.` });
  }
  if (survey && summary.periodMs !== null) {
    const [lo, hi] = reference.surveys[survey].pulsar_period_ms;
    if (summary.periodMs < lo || summary.periodMs > hi) {
      warnings.push({ level: "minor", code: "period-unseen", message: `Period ${summary.periodMs.toFixed(1)} ms is outside the known-pulsar periods in training (${lo}–${hi} ms).` });
    }
  }
  return { survey, warnings };
}
