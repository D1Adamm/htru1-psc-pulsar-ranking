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
  dm_shape: { name: "DM graph" }, // worded by DM_WORDS
  survey_gbncc: { low: null, high: null, pulsar: null, name: "Survey" },
};

// The DM graph as a reason, by what dmShape() reads off it. `pulsar`: the side a real pulsar is on.
const DM_WORDS = {
  clear: { phrase: "a clear peak in the DM graph", side: "high", pulsar: "high" },
  zero: { phrase: "a DM graph highest at zero", side: "low", pulsar: "high" },
  edge: { phrase: "a DM graph highest at its left edge", side: "low", pulsar: "high" },
  none: { phrase: "the shape of the DM graph", side: null, pulsar: null },
};

/** The retrained model reads the DM graph; its 23 inputs are shown as these six sums. */
const DM_INPUT = "dm_low_drop";
export const readsDmGraph = (stacker) => Boolean(stacker?.features?.includes(DM_INPUT));
const INPUT_GROUPS = [
  { rep: "cnn_pulsar_log_odds", label: "Image pattern (5 CNNs)", inputs: ["cnn_pulsar_log_odds"] },
  { rep: "duty_area32", label: "Pulse width", inputs: ["duty_native", "duty_area32", "duty_interp", "onpulse_width"] },
  { rep: "profile_snr", label: "Signal strength", inputs: ["profile_snr", "onpulse_snr"] },
  { rep: "fvp_coherence", label: "Across the band", inputs: ["fvp_coherence", "fvp_coverage", "band_coverage", "band_max_frac"] },
  { rep: "tvp_coherence", label: "Over time", inputs: ["tvp_coherence", "tvp_persistence", "time_persistence", "time_max_frac"] },
  { rep: "dm_shape", label: "DM graph", inputs: ["dm_depth", "dm_offcentre", "dm_low_drop", "dm_high_drop", "dm_roughness", "dm_width", "dm_width_duty", "dm_zero_ratio"] },
];

/** Sum the exact terms of related inputs; each group is worded by its representative input. */
function grouped(terms) {
  const by = new Map(terms.map((t) => [t.input, t]));
  return INPUT_GROUPS.map(({ rep, label, inputs }) => ({ input: rep, label, z: by.get(rep)?.z ?? 0, value: by.get(rep)?.value, term: inputs.reduce((s, i) => s + by.get(i).term, 0) }));
}

export const minus = (s) => String(s).replace(/^-/, "−");

/** Exact per-input terms of logit_pulsar − logit_rival (rival = stronger of RFI and noise). */
export function explain(stacker, stackerInput) {
  if (!stacker || !stackerInput) return null;
  const z = stackerInput.map((v, i) => (v - stacker.scaler_mean[i]) / stacker.scaler_scale[i]);
  const logits = stacker.coef.map((row, k) => row.reduce((s, w, i) => s + w * z[i], 0) + stacker.intercept[k]);
  const rival = logits[1] >= logits[2] ? 1 : 2;
  const terms = stacker.features.map((name, i) => ({ input: name, z: z[i], value: stackerInput[i], term: (stacker.coef[0][i] - stacker.coef[rival][i]) * z[i] }));
  return { logits, rival: ORDER[rival], terms: readsDmGraph(stacker) ? grouped(terms) : terms, intercept: stacker.intercept[0] - stacker.intercept[rival] };
}

/**
 * Plain-language reasons: the two largest signal terms (survey flag excluded), with direction.
 * Inputs that read the same in words (native and 32-bin duty cycle both say "narrow pulse")
 * are merged by summing their exact terms, so a reason is never repeated.
 */
export function reasons(explanation, dmKind = null, limit = 2) {
  if (!explanation) return [];
  const groups = new Map();
  for (const t of explanation.terms) {
    // A peak inside the range that still lowers the score is a ragged or broad one, so not "clear".
    const dm = t.input !== "dm_shape" ? null : DM_WORDS[dmKind === "clear" && t.term < 0 ? "none" : (dmKind ?? "none")];
    const w = dm ? { ...INPUT_WORDS.dm_shape, pulsar: dm.pulsar } : INPUT_WORDS[t.input];
    if (!dm && !w?.low) continue;
    const side = dm ? dm.side : t.z < 0 ? "low" : "high";
    const key = dm ? dm.phrase : w[side];
    const g = groups.get(key) ?? { inputs: [], names: [], phrase: key, side, pulsar: w.pulsar, term: 0 };
    g.inputs.push(t.input);
    g.names.push(w.name);
    g.term += t.term;
    groups.set(key, g);
  }
  return [...groups.values()]
    .sort((a, b) => Math.abs(b.term) - Math.abs(a.term))
    .slice(0, limit)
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
        counterPhysical: g.pulsar !== null && raises !== (g.side === g.pulsar), // raises priority from the non-pulsar side, or lowers it from the pulsar side
      };
    });
}

/** How much of the time the pulse shows. With under 8 unmasked slices, "of 8 blocks" would overstate the data. */
export function timeSeen({ features, payload }) {
  const live = payload?.TvP?.filter((row) => row.some((v) => v !== row[0])).length ?? 8;
  return live < 8 ? `about ${Math.round(100 * features.tvp_persistence)}% of the ${live} unmasked time slices` : `${Math.round(features.tvp_persistence * 8)} of 8 time blocks`;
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
  if (r.input === "dm_shape") return `The model counts ${r.phrase} ${how}, but a pulsar's DM graph normally peaks away from zero.`;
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

const PLAIN_CLASS = { rfi: "interference", noise: "noise" };

/** What lowered the score most, for a grader; null if that runs against what is normal for a pulsar. */
function mainMark(all, words) {
  const r = all.find((x) => !x.raises);
  if (!r || r.counterPhysical) return null;
  if (rowDisagrees(r, words)) return ROW_OF[r.input][1];
  if (r.input === "cnn_pulsar_log_odds") return "the pattern in its graphs";
  return AGAINST[r.input]?.[r.side] ?? r.phrase;
}

/**
 * The summary under an Inconclusive headline, in a grader's words (DESIGN.md §14.7). It names a
 * mark against the plot only when that is the largest thing that lowered the score.
 */
export function mixedSentence({ outOfCoverage = false, modelClass, majority = null, band = null, all = [], words = null }) {
  if (outOfCoverage) return "The model never trained on plots like this one, so don't rely on this score.";
  if (modelClass === "known_pulsar") {
    if (PLAIN_CLASS[majority]) return `The model leans toward a pulsar, but the measurements look more like ${PLAIN_CLASS[majority]}.`;
    return "The model leans toward a pulsar, but the score isn't high enough to be clear.";
  }
  const mark = mainMark(all, words);
  if (majority === "known_pulsar") return `Parts of it look like a pulsar, but ${mark ? `${mark} counts against it` : `the model leans toward ${PLAIN_CLASS[modelClass]}`}.`;
  if (band === "higher") return `The score is as high as a known pulsar's, but the model leans toward ${PLAIN_CLASS[modelClass]}.`;
  return `It looks more like interference or noise than a pulsar${mark ? `: ${mark} counts against it` : ""}.`;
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
 * What the DM graph shows, read the way a grader does (DESIGN.md §14.5). This reading never
 * feeds the score; the retrained model has its own DM-graph inputs (core/features_v2.js).
 *   "zero"  highest at DM 0 (within 1 pc cm⁻³): the signal is not dispersed, as for interference;
 *   "edge"  highest at the lowest trial DM, which is above 0: the true DM may be lower;
 *   "clear" highest well inside the searched range, at 2 pc cm⁻³ or more;
 *   null    anything else, a flat graph included.
 */
export function dmShape(payload, summary) {
  const curve = Array.from(payload?.DMc ?? [], Number);
  const range = summary?.dmRange;
  if (curve.length < 2 || !range || !(range[1] > range[0])) return null;
  const top = Math.max(...curve);
  if (!(top > 0) || Math.min(...curve) > 0.8 * top) return null;
  const at = curve.indexOf(top) / (curve.length - 1);
  const dm = range[0] + at * (range[1] - range[0]);
  const kind = dm < 1 ? "zero" : at === 0 ? "edge" : at > 0.05 && at < 0.95 && dm >= 2 ? "clear" : null;
  return kind && { kind, dm };
}
// Profile S/N from which a pulse with a "clear" DM peak contradicts a priority below Higher.
const STRONG_PULSE_SNR = 15;

/**
 * @returns {{state, headline, modelClass, priority, reasons, why, mixed, inconclusiveBecause, cautions, measurements, evidence, explanation}}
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
  const base = { measurements: ms, evidence, cautions, explanation: null, reasons: [], priority: null, modelClass: null, mixed: null, inconclusiveBecause: [], check: null };

  const dm = dmShape(result.payload, result.summary);
  const dmFact = {
    zero: "The DM graph is highest at zero, so the signal is not dispersed. That usually means interference from Earth, though a weak or very nearby pulsar can look like this too.",
    edge: `The DM graph is highest at the lowest DM that was tried (${dm?.dm.toFixed(1)}), so the true peak may be lower. Interference often looks like this.`,
  }[dm?.kind];

  if (!score.available) {
    if (dmFact) cautions.push({ level: "minor", code: `dm-${dm.kind}`, text: dmFact });
    const why = score.withheld ? "This band is outside the training data, so the model gives no score and no assessment." : score.reason;
    return { ...base, state: "unsupported", headline: score.withheld ? "Not assessed" : "No assessment", why };
  }

  const explanation = explain(stacker, score.details?.stackerInput);
  const logits = explanation?.logits ?? score.details?.stackerLogits;
  const modelClass = logits ? ORDER[logits.indexOf(Math.max(...logits))] : null;
  const readsDm = readsDmGraph(stacker);
  const rs = reasons(explanation, dm?.kind);
  const priority = score.outOfCoverage ? null : priorityBand(score.value, scoreReference, survey);
  // Ranking cautions, shown only where the documented weakness could mislead this candidate.
  // Injection tests (EXP-013, EXP-016 criterion A2) found bursty and narrowband signals
  // ranked above steady broadband ones, so these matter unless the band is already Lower.
  const mayBeTooHigh = priority?.band !== "lower";
  if (mayBeTooHigh && below("tvp_persistence")) cautions.push({ level: "minor", code: "intermittent", text: `Seen in only ${timeSeen(result)}, fewer than typical for any training class. In injection tests the model ranked bursty signals above steady ones, so this priority may be too high.` });
  // The retrained model still prefers bursty signals but no longer narrowband ones (EXP-018 follow-up).
  if (!readsDm && mayBeTooHigh && below("fvp_coverage")) cautions.push({ level: "minor", code: "narrowband", text: `Seen in only ${Math.round(f.fvp_coverage * 8)} of 8 frequency bands, fewer than typical for any training class. In injection tests the model ranked some narrowband signals above broadband ones, so this priority may be too high.` });
  // An explanation term against physical expectation matters when it pushes the priority the
  // misleading way: raising a candidate not already Lower, or lowering one not already Higher.
  for (const r of rs.filter((r) => r.counterPhysical && !(r.input === "dm_shape" && dm?.kind === "zero") && (r.raises ? priority?.band !== "lower" : priority?.band !== "higher"))) {
    cautions.push({ level: "minor", code: `counter-${r.input}`, text: `${cap(r.phrase)} usually points ${r.raises ? "away from" : "toward"} a pulsar, yet it ${r.raises ? "raised" : "lowered"} the priority, so the priority may be too ${r.raises ? "high" : "low"}.` });
  }

  // Where the DM graph disagrees with the priority. The older models never see it. The retrained
  // one does, and only the peak at zero still marks a mistake it makes (DESIGN.md §14.6).
  const strong = 10 ** f.profile_snr - 1 >= STRONG_PULSE_SNR;
  if (dmFact && mayBeTooHigh && (!readsDm || dm.kind === "zero")) cautions.unshift({ level: "minor", code: `dm-${dm.kind}`, text: `${dmFact} ${readsDm ? "The model reads the DM graph but still ranks some interference like this too high" : "The model does not look at the DM graph"}, so this priority may be too high.` });
  const missed = !readsDm && dm?.kind === "clear" && strong && priority && priority.band !== "higher";
  if (missed) cautions.unshift({ level: "minor", code: "dm-clear", text: `The pulse is strong and the DM graph peaks clearly at ${dm.dm.toFixed(1)} pc cm⁻³, as a real pulsar's does. The model does not look at the DM graph, and it often ranks a pulsar too low when several pulses show in one turn, so this priority may be too low.` });

  const because = [];
  if (score.outOfCoverage) because.push("The score was computed outside the training coverage on request.");
  if (evidence.majority && modelClass && evidence.majority !== modelClass) because.push(`Measured against typical training values, this plot is closest to ${CLASS_WORDS[evidence.majority].noun}, but the model's output is most similar to ${CLASS_WORDS[modelClass].noun}.`);
  if (modelClass === "known_pulsar" && priority && priority.band !== "higher") because.push("The model's output is most similar to known pulsars, but the score does not rank above every held-out RFI and noise example.");
  if (modelClass && modelClass !== "known_pulsar" && priority?.band === "higher") because.push(`The score ranks with held-out known pulsars, but the model's output is most similar to ${CLASS_WORDS[modelClass].noun}.`);

  const words = Object.fromEntries(ms.map((m) => [m.id, plainWord(m)]));
  const why = whySentence(rs, {
    words,
    cautioned: rs.filter((r) => cautions.some((c) => c.code === `counter-${r.input}`)).map((r) => r.input),
  });
  // A headline that the DM graph contradicts is softened, and the reason takes the summary's place.
  const check =
    modelClass === "known_pulsar" && dm?.kind === "zero"
      ? "The DM graph peaks at zero, which usually means interference from Earth."
      : missed
        ? `The pulse is strong and the DM graph peaks clearly at ${dm.dm.toFixed(1)}, as a real pulsar's does.`
        : null;
  const mixed = because.length ? mixedSentence({ outOfCoverage: score.outOfCoverage, modelClass, majority: evidence.majority, band: priority?.band, all: reasons(explanation, dm?.kind, Infinity), words }) : null;
  if (because.length) return { ...base, explanation, reasons: rs, priority, modelClass, state: "inconclusive", headline: "Inconclusive", why, mixed, inconclusiveBecause: because, check };
  return { ...base, explanation, reasons: rs, priority, modelClass, state: "assessed", headline: CLASS_WORDS[modelClass]?.headline ?? "Assessed", why, check };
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
