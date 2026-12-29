// Put a model score next to that model's own held-out examples.
//
// The reference (hybrid_E2: src/core/score_reference_v1.json, made by
// scripts/make_score_reference.py; hybrid_area_rownorm_v1: its local score_reference.json,
// made by scripts/export_extension_model.py; hybrid_dm_v2: scripts/export_retrained_model.py) holds one value per held-out source, RFI night
// or noise observation from the fold this exact model pair never saw. Sentences are given only where a class has
// enough units; there are no percentiles and no probabilities.

const CLASS_LABELS = { known_pulsar: "known-pulsar sources", rfi: "RFI nights", noise: "noise observations" };
const CLASS_ORDER = ["known_pulsar", "rfi", "noise"];

/**
 * @returns {null | {survey, classes: {category, label, units, values, below, text}[], caveat}}
 *   null when there is no reference for this survey.
 */
export function interpretScore(value, scoreReference, survey) {
  const bySurvey = scoreReference?.surveys?.[survey];
  if (!bySurvey || !Number.isFinite(value)) return null;
  const name = survey.toUpperCase();
  const classes = CLASS_ORDER.filter((c) => bySurvey[c]).map((category) => {
    const { units, values } = bySurvey[category];
    const below = values.filter((v) => v < value).length;
    const label = CLASS_LABELS[category];
    const text =
      units >= scoreReference.min_units_for_text
        ? `Higher than ${below} of ${units} held-out ${name} ${label}.`
        : `Too few held-out ${name} ${label} to compare (${units}).`;
    return { category, label, units, values, below, text };
  });
  return { survey, classes, caveat: scoreReference.caveat };
}
