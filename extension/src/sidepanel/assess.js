// Candidate assessment for the consolidated Milestone 6 prototype. Pure; no DOM.
//
// Implements the rule in experiments/exp017_results.md ("Assessment rule for the panel"),
// using only what EXP-017 found defensible:
//   - the model's own three-way output (arg-max of the stacker's class logits), worded as
//     "most similar to", never a probability or verdict (A1, A2);
//   - review priority as a band defined only by the held-out reference of the candidate's
//     survey: above every held-out RFI/noise unit, below every known-pulsar unit, or
//     unclear (A5). No tuned cut-off;
//   - an exact explanation: the two largest terms of logit_pulsar - logit_rival, which is
//     linear in the standardized stacker inputs (A4);
//   - measurements described relative to training medians, never as class verdicts (A3);
//     the majority of the four nearest-median classes is used only to flag disagreement.
// Candidate-specific cautions come from the coverage policy, from measurements below every
// class's training median (bursty / narrowband: the model's documented weakness, EXP-016
// criterion A2), and from explanations that contradict physical expectation.

export const CLASS_WORDS = {
  known_pulsar: { headline: "Pulsar-like signal", noun: "known pulsars", short: "pulsar-like" },
  rfi: { headline: "Interference-like signal", noun: "RFI", short: "interference-like" },
  noise: { headline: "Noise-like: no clear periodic signal", noun: "noise", short: "noise-like" },
};
const ORDER = ["known_pulsar", "rfi", "noise"];

/** The four key measurements on the Overview: feature, ruler domain, display formatting. */
export const KEY_MEASUREMENTS = [
  { id: "pulse-width", feature: "duty_area32", label: "Pulse width", domain: [0, 1], fmt: (v) => `${(100 * v).toFixed(v < 0.1 ? 1 : 0)}%`, low: "narrower", high: "wider" },
  { id: "profile-snr", feature: "profile_snr", label: "Profile S/N", domain: [0, 2.5], log: true, fmt: (v) => (10 ** v - 1).toFixed(1), low: "weaker", high: "stronger" },
  { id: "frequency-coherence", feature: "fvp_coherence", label: "Frequency consistency", domain: [-0.2, 1], fmt: (v) => minus(v.toFixed(2)), low: "less consistent", high: "more consistent" },
  { id: "time-persistence", feature: "tvp_coherence", label: "Time persistence", domain: [-0.2, 1], fmt: (v) => minus(v.toFixed(2)), low: "less persistent", high: "more persistent" },
];

// Plain words for each stacker input when its standardized value is low / high, and the
// direction that physically favours a pulsar ("low" or "high"); null = no physical meaning.
const INPUT_WORDS = {
  cnn_pulsar_log_odds: { low: "an image pattern unlike known pulsars", high: "an image pattern like known pulsars", pulsar: "high", name: "CNN image pattern" },
  duty_native: { low: "a narrow pulse", high: "a broad pulse", pulsar: "low", name: "Duty cycle (native)" },
  duty_area32: { low: "a narrow pulse", high: "a broad pulse", pulsar: "low", name: "Duty cycle (32 bins)" },
  profile_snr: { low: "a weak profile", high: "a strong profile", pulsar: "high", name: "Profile S/N" },
  fvp_coherence: { low: "inconsistency across frequency", high: "consistency across frequency", pulsar: "high", name: "Frequency consistency" },
  fvp_coverage: { low: "a signal in few frequency bands", high: "a signal across the band", pulsar: "high", name: "Frequency coverage" },
  tvp_coherence: { low: "inconsistency over time", high: "consistency over time", pulsar: "high", name: "Time persistence" },
  tvp_persistence: { low: "a signal present only part of the time", high: "a signal present throughout", pulsar: "high", name: "Time coverage" },
  survey_gbncc: { low: null, high: null, pulsar: null, name: "Survey" },
};

export const minus = (s) => String(s).replace(/^-/, "−");

/** Exact per-input terms of logit_pulsar − logit_rival (rival = stronger of RFI and noise). */
export function explain(stacker, stackerInput) {
  if (!stacker || !stackerInput) return null;
  const z = stackerInput.map((v, i) => (v - stacker.scaler_mean[i]) / stacker.scaler_scale[i]);
  const logits = stacker.coef.map((row, k) => row.reduce((s, w, i) => s + w * z[i], 0) + stacker.intercept[k]);
  const rival = logits[1] >= logits[2] ? 1 : 2;
  const terms = stacker.features.map((name, i) => ({ input: name, z: z[i], value: stackerInput[i], term: (stacker.coef[0][i] - stacker.coef[rival][i]) * z[i] }));
  return { logits, rival: ORDER[rival], terms, intercept: stacker.intercept[0] - stacker.intercept[rival] };
}

/**
 * Plain-language reasons: the two largest signal terms (survey flag excluded), with direction.
 * Inputs that read the same in words (native and 32-bin duty cycle both say "narrow pulse")
 * are merged by summing their exact terms, so a reason is never repeated.
 */
export function reasons(explanation) {
  if (!explanation) return [];
  const groups = new Map();
  for (const t of explanation.terms) {
    const w = INPUT_WORDS[t.input];
    if (!w?.low) continue;
    const side = t.z < 0 ? "low" : "high";
    const key = w[side];
    const g = groups.get(key) ?? { inputs: [], names: [], phrase: key, side, pulsar: w.pulsar, term: 0 };
    g.inputs.push(t.input);
    g.names.push(w.name);
    g.term += t.term;
    groups.set(key, g);
  }
  return [...groups.values()]
    .sort((a, b) => Math.abs(b.term) - Math.abs(a.term))
    .slice(0, 2)
    .map((g) => {
      const raises = g.term > 0;
      return {
        input: g.inputs[0],
        inputs: g.inputs,
        name: g.names.join(" + "),
        phrase: g.phrase,
        side: g.side,
        pulsarSide: g.pulsar,
        raises,
        term: g.term,
        counterPhysical: raises !== (g.side === g.pulsar), // raises priority from the non-pulsar side, or lowers it from the pulsar side
      };
    });
}

const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1);

const PLAIN = {
  "pulse-width": { like: "Narrow", unlike: "Wide" },
  "profile-snr": { like: "Strong", unlike: "Weak" },
  "frequency-coherence": { like: "Steady", unlike: "Patchy" },
  "time-persistence": { like: "Steady", unlike: "Patchy" },
};

// How a term that runs against physical expectation is said in the summary: the measurement
// at its low / high end, and what is normal for a pulsar.
const STEADY = "pulsars are normally steady";
const AGAINST = {
  duty_native: { low: "a narrow pulse", high: "a broad pulse", normal: "pulsars normally have narrow pulses" },
  duty_area32: { low: "a narrow pulse", high: "a broad pulse", normal: "pulsars normally have narrow pulses" },
  profile_snr: { low: "a weak profile", high: "a strong profile", normal: "a strong profile normally favors a pulsar" },
  fvp_coherence: { low: "patchiness across the band", high: "steadiness across the band", normal: STEADY },
  fvp_coverage: { low: "a signal in few bands", high: "a signal across the band", normal: "pulsars normally fill the band" },
  tvp_coherence: { low: "patchiness over time", high: "steadiness over time", normal: STEADY },
  tvp_persistence: { low: "gaps in time", high: "a signal present throughout", normal: "pulsars are normally there throughout" },
};
// The measurement row that shows the same input, and a neutral name for when the row's plain
// word (midpoint of the medians) and the model's side (training mean) disagree.
const ROW_OF = {
  duty_native: ["pulse-width", "its pulse width"],
  duty_area32: ["pulse-width", "its pulse width"],
  profile_snr: ["profile-snr", "its signal strength"],
  fvp_coherence: ["frequency-coherence", "how steady it is across the band"],
  tvp_coherence: ["time-persistence", "how steady it is over time"],
};

/** True when the panel's own row describes this input the other way round. */
function rowDisagrees(r, words) {
  const word = words?.[ROW_OF[r.input]?.[0]];
  const plain = PLAIN[ROW_OF[r.input]?.[0]];
  return Boolean(word) && (word === plain.like) !== (r.side === r.pulsarSide);
}

/** What the model did with a reason that runs against physical expectation, and what is normal. */
export function againstSentence(r, words = null) {
  const t = AGAINST[r.input];
  const how = r.raises ? "in this plot's favor" : "against this plot";
  if (!t) return `The model counts ${r.phrase} ${how}.`;
  if (rowDisagrees(r, words)) return `The model counts ${ROW_OF[r.input][1]} ${how}.`;
  return `The model counts ${t[r.side]} ${how}, but ${t.normal}.`;
}

/**
 * The summary: "A and b raise its priority." / "A raises its priority; b lowers it." Only
 * reasons that read the way the physics does are said so plainly. One that runs against it
 * gets a sentence of its own that says so, unless a caution already covers it (`cautioned`:
 * those inputs). words = {measurement id: plain word}.
 */
export function whySentence(rs, { words = null, cautioned = [] } = {}) {
  if (!rs.length) return "";
  const phrase = (r) => (rowDisagrees(r, words) ? ROW_OF[r.input][1] : r.phrase);
  const verb = (r, s = "s") => (r.raises ? `raise${s}` : `lower${s}`);
  const [a, b] = rs.filter((r) => !r.counterPhysical);
  const parts = [];
  if (a && !b) parts.push(`${cap(phrase(a))} ${verb(a)} its priority.`);
  else if (a && a.raises === b.raises) parts.push(`${cap(phrase(a))} and ${phrase(b)} ${verb(a, "")} its priority.`);
  else if (a) parts.push(`${cap(phrase(a))} ${verb(a)} its priority; ${phrase(b)} ${verb(b)} it.`);
  for (const r of rs) if (r.counterPhysical && !cautioned.includes(r.input)) parts.push(againstSentence(r, words));
  return parts.join(" ") || "The model's main reasons run against what is normal for a pulsar, so check the graphs.";
}

/** Nearest training-median class per key measurement, and the majority (EXP-017 A3). */
export function evidenceVotes(features, medians) {
  if (!medians) return { votes: [], majority: null };
  const votes = KEY_MEASUREMENTS.map((m) => {
    const ref = medians(m.feature);
    if (!ref) return { id: m.id, nearest: null };
    const span = m.domain[1] - m.domain[0];
    const d = ORDER.filter((c) => Number.isFinite(ref[c])).map((c) => [c, Math.abs(features[m.feature] - ref[c]) / span]);
    const best = Math.min(...d.map(([, v]) => v));
    const nearest = d.filter(([, v]) => Math.abs(v - best) < 1e-9).map(([c]) => c);
    return { id: m.id, nearest: nearest.length === 1 ? nearest[0] : null };
  });
  const count = {};
  for (const v of votes) if (v.nearest) count[v.nearest] = (count[v.nearest] ?? 0) + 1;
  const ranked = Object.entries(count).sort((a, b) => b[1] - a[1]);
  const majority = ranked.length && (ranked.length === 1 || ranked[0][1] > ranked[1][1]) ? ranked[0][0] : null;
  return { votes, majority };
}

/** Review-priority band from the held-out reference of this survey (EXP-017 A5). */
export function priorityBand(value, scoreReference, survey) {
  const s = scoreReference?.surveys?.[survey];
  if (!s || !Number.isFinite(value)) return null;
  const pulsar = s.known_pulsar?.values ?? [];
  const other = [...(s.rfi?.values ?? []), ...(s.noise?.values ?? [])];
  if (!pulsar.length || !other.length) return null;
  const pMin = Math.min(...pulsar);
  const oMax = Math.max(...other);
  const band = value > oMax && value >= pMin ? "higher" : value < pMin && value <= oMax ? "lower" : "unclear";
  const name = survey.toUpperCase();
  const text = {
    higher: `Ranks with held-out ${name} known pulsars: above every held-out RFI night and noise observation.`,
    lower: `Ranks with held-out ${name} RFI and noise: below every held-out known pulsar.`,
    unclear: value > oMax ? `Between the held-out ${name} groups: above every RFI and noise example, below every known pulsar.` : `In the range where held-out ${name} known pulsars and RFI or noise overlap.`,
  }[band];
  return {
    band,
    label: { higher: "Higher", lower: "Lower", unclear: "Unclear" }[band],
    text,
    value,
    pulsar: { min: pMin, max: Math.max(...pulsar), values: pulsar, units: s.known_pulsar.units },
    other: { min: Math.min(...other), max: oMax, rfi: s.rfi?.values ?? [], noise: s.noise?.values ?? [], units: (s.rfi?.units ?? 0) + (s.noise?.units ?? 0) },
  };
}

/** Measurement rows: value, ruler data and a relation to the survey's known-pulsar median. */
export function measurements(features, medians, survey) {
  return KEY_MEASUREMENTS.map((m) => {
    const ref = medians ? medians(m.feature) : null;
    const v = features[m.feature];
    const p = ref?.known_pulsar;
    const relation = Number.isFinite(p) && v !== p ? `${v < p ? m.low : m.high} than the typical ${survey?.toUpperCase()} known pulsar (${m.fmt(p)})` : Number.isFinite(p) ? `at the typical ${survey?.toUpperCase()} known pulsar (${m.fmt(p)})` : "no training reference for this telescope";
    return { ...m, value: v, display: m.fmt(v), medians: ref, relation };
  });
}

/**
 * @returns {{state, headline, modelClass, priority, reasons, why, inconclusiveBecause, cautions, measurements, evidence, explanation}}
 */
export function assess(result, { stacker = null, medians = null, scoreReference = null } = {}) {
  const survey = result.survey;
  const med = medians && survey ? (feature) => medians(survey, feature) : null;
  const score = result.score;
  const cautions = [];
  for (const w of result.policy.majors) cautions.push({ level: "major", code: w.code, text: w.message });
  for (const w of [...result.policy.minors, ...(score.minorWarnings ?? [])].filter((w, i, a) => a.findIndex((x) => x.code === w.code) === i)) {
    cautions.push({ level: "minor", code: w.code, text: w.message });
  }
  const f = result.features;
  const below = (feature) => med && ORDER.every((c) => Number.isFinite(med(feature)?.[c]) && f[feature] < med(feature)[c]);

  const ms = measurements(f, med, survey);
  const evidence = evidenceVotes(f, med);
  const base = { measurements: ms, evidence, cautions, explanation: null, reasons: [], priority: null, modelClass: null, inconclusiveBecause: [] };

  if (!score.available) {
    const why = score.withheld ? "This band is outside the training data, so the model gives no score and no assessment." : score.reason;
    return { ...base, state: "unsupported", headline: score.withheld ? "Not assessed" : "No assessment", why };
  }

  const explanation = explain(stacker, score.details?.stackerInput);
  const logits = explanation?.logits ?? score.details?.stackerLogits;
  const modelClass = logits ? ORDER[logits.indexOf(Math.max(...logits))] : null;
  const rs = reasons(explanation);
  const priority = score.outOfCoverage ? null : priorityBand(score.value, scoreReference, survey);
  // Ranking cautions, shown only where the documented weakness could mislead this candidate.
  // Injection tests (EXP-013, EXP-016 criterion A2) found bursty and narrowband signals
  // ranked above steady broadband ones, so these matter unless the band is already Lower.
  const mayBeTooHigh = priority?.band !== "lower";
  if (mayBeTooHigh && below("tvp_persistence")) cautions.push({ level: "minor", code: "intermittent", text: `Seen in only ${Math.round(f.tvp_persistence * 8)} of 8 time blocks, fewer than typical for any training class. In injection tests the model ranked bursty signals above steady ones, so this priority may be too high.` });
  if (mayBeTooHigh && below("fvp_coverage")) cautions.push({ level: "minor", code: "narrowband", text: `Seen in only ${Math.round(f.fvp_coverage * 8)} of 8 frequency bands, fewer than typical for any training class. In injection tests the model ranked some narrowband signals above broadband ones, so this priority may be too high.` });
  // An explanation term against physical expectation matters when it pushes the priority the
  // misleading way: raising a candidate not already Lower, or lowering one not already Higher.
  for (const r of rs.filter((r) => r.counterPhysical && (r.raises ? priority?.band !== "lower" : priority?.band !== "higher"))) {
    cautions.push({ level: "minor", code: `counter-${r.input}`, text: `${cap(r.phrase)} usually points ${r.raises ? "away from" : "toward"} a pulsar, yet it ${r.raises ? "raised" : "lowered"} the priority, so the priority may be too ${r.raises ? "high" : "low"}.` });
  }

  const because = [];
  if (score.outOfCoverage) because.push("The score was computed outside the training coverage on request.");
  if (evidence.majority && modelClass && evidence.majority !== modelClass) because.push(`The measurements are nearest the ${CLASS_WORDS[evidence.majority].noun} training medians, but the model's output is most similar to ${CLASS_WORDS[modelClass].noun}.`);
  if (modelClass === "known_pulsar" && priority && priority.band !== "higher") because.push("The model's output is most similar to known pulsars, but the score does not rank above every held-out RFI and noise example.");
  if (modelClass && modelClass !== "known_pulsar" && priority?.band === "higher") because.push(`The score ranks with held-out known pulsars, but the model's output is most similar to ${CLASS_WORDS[modelClass].noun}.`);

  const why = whySentence(rs, {
    words: Object.fromEntries(ms.map((m) => [m.id, plainWord(m)])),
    cautioned: rs.filter((r) => cautions.some((c) => c.code === `counter-${r.input}`)).map((r) => r.input),
  });
  if (because.length) return { ...base, explanation, reasons: rs, priority, modelClass, state: "inconclusive", headline: "Inconclusive", why, inconclusiveBecause: because };
  return { ...base, explanation, reasons: rs, priority, modelClass, state: "assessed", headline: CLASS_WORDS[modelClass]?.headline ?? "Assessed", why };
}

/**
 * One plain word for a key measurement: which end of the training medians it sits nearer,
 * the known-pulsar median or the class median farthest from it. A description of the
 * value, not a class verdict and not a tuned cut-off. Null without medians.
 */
export function plainWord(m) {
  const pulsar = m.medians?.known_pulsar;
  const others = [m.medians?.rfi, m.medians?.noise].filter(Number.isFinite);
  if (!PLAIN[m.id] || !Number.isFinite(pulsar) || !others.length || !Number.isFinite(m.value)) return null;
  const far = others.reduce((a, b) => (Math.abs(b - pulsar) > Math.abs(a - pulsar) ? b : a));
  if (far === pulsar) return null;
  const share = (m.value - pulsar) / (far - pulsar); // 0 at the pulsar median, 1 at the far one
  return share < 0.5 ? PLAIN[m.id].like : PLAIN[m.id].unlike;
}
