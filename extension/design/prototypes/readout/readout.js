// Instrument Readout prototype (Milestone 6, synthetic data only).
//
// The panel is one aligned column of comparison rulers: a label column, a shared ruler
// track and a right-aligned value column. The score is the first row; the indicators
// follow against the training medians of the candidate's survey. Plots support it below.
// All text about the candidate comes from the extension's own result object.

import { loadPrototypeData, maskedRows } from "../shared/data.js";
import { CLASSES, FEATURE_VIEWS, heatmap, linePlot, peakPhase, profileOf } from "../shared/plots.js";
import { LANE, indicatorRuler, legendGlyph, minus, readingSentence, scoreStrip } from "./ruler.js";

const $ = (id) => document.getElementById(id);
function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) node.append(c);
  return node;
}

// Icons: authored inline SVG, one 1.5 px stroke, decorative (words always accompany them).
const ICONS = {
  caution: '<path d="M8 2.2 14.3 13.3H1.7Z"/><path d="M8 6.4v3.2"/><path d="M8 11.4v.1"/>',
  out: '<circle cx="8" cy="8" r="6"/><path d="M3.8 12.2 12.2 3.8"/>',
  error: '<circle cx="8" cy="8" r="6"/><path d="M8 4.8v3.8"/><path d="M8 10.9v.1"/>',
};
function icon(name) {
  const span = document.createElement("span");
  span.className = `icon icon-${name}`;
  span.setAttribute("aria-hidden", "true");
  span.innerHTML = `<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" focusable="false">${ICONS[name]}</svg>`;
  return span;
}

const SCORE_DOMAIN = [-24, 12];
const DEFAULT_DELAY = 300;
const SLOW_DELAY = 3000;
const INDICATOR_FEATURE = {
  "pulse-width": "duty_area32",
  "profile-snr": "profile_snr",
  "frequency-coherence": "fvp_coherence",
  "time-persistence": "tvp_coherence",
  "dm-curve": "dmc_peak_fraction",
};
const LOADING_ROWS = ["duty_area32", "profile_snr", "fvp_coherence", "tvp_coherence", "dmc_peak_fraction"];
const SHORT_QUESTION = {
  duty_area32: "Narrow in phase?",
  profile_snr: "A clear pulse?",
  fvp_coherence: "Broadband?",
  tvp_coherence: "Present throughout?",
  dmc_peak_fraction: "Dispersed?",
};
// Axis end labels: as few digits as the scale needs.
const END_FMT = {
  duty_area32: (v) => `${Math.round(100 * v)}%`,
  dmc_peak_fraction: (v) => `${Math.round(100 * v)}%`,
  profile_snr: (v) => (10 ** v - 1).toFixed(0),
  fvp_coherence: (v) => v.toFixed(1),
  tvp_coherence: (v) => v.toFixed(1),
};
// Profile S/N is placed on a log axis (features store log10(S/N + 1)); the far label says so.
const endsFor = (feature) => FEATURE_VIEWS[feature].domain.map((v, i) => minus(END_FMT[feature](v)) + (feature === "profile_snr" && i === 1 ? " (log)" : ""));
const fmtScore = (v) => minus(v.toFixed(1));
const fixed = (v, d = 1) => (Number.isFinite(v) ? minus(v.toFixed(d)) : "—");

// ---------------------------------------------------------------------------------------
// Hash contract (README): #c=<id>&force=1&model=off&delay=N, or #state=empty.

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const delay = Number(p.get("delay"));
  return {
    empty: p.get("state") === "empty",
    id: p.get("c"),
    force: p.get("force") === "1",
    model: p.get("model") !== "off",
    delay: p.has("delay") && Number.isFinite(delay) && delay >= 0 ? delay : DEFAULT_DELAY,
    hasDelay: p.has("delay"),
  };
}
function writeHash(changes) {
  const p = new URLSearchParams(location.hash.slice(1));
  for (const [k, v] of Object.entries(changes)) (v === null ? p.delete(k) : p.set(k, v));
  const next = `#${p.toString()}`;
  if (next === location.hash) route();
  else location.hash = next;
}

// ---------------------------------------------------------------------------------------
// Redraw registry: every ruler and canvas registers a draw function that measures its
// container, so resize and theme changes only need to call them again.

let drawers = [];
const addDrawer = (fn) => {
  drawers.push(fn);
  fn();
};
let pendingFrame = 0;
const redraw = () => {
  cancelAnimationFrame(pendingFrame);
  pendingFrame = requestAnimationFrame(() => drawers.forEach((fn) => fn()));
};

/** A track that holds one SVG ruler, redrawn at its laid-out width. */
function track(make) {
  const box = h("div", { class: "track" });
  addDrawer(() => {
    const width = Math.floor(box.clientWidth);
    if (width) box.replaceChildren(make(width));
  });
  return box;
}

// ---------------------------------------------------------------------------------------

const state = { data: null, generation: 0, controller: null };

function setStatus(message, { error = false } = {}) {
  const status = $("status");
  status.replaceChildren(...(error ? [icon("error")] : []), h("span", { text: message }));
  status.classList.toggle("error", error);
}

function clearResult() {
  drawers = [];
  $("identity").replaceChildren();
  $("notices").replaceChildren();
  $("recovery").replaceChildren();
  $("legend").replaceChildren();
  $("readout").replaceChildren();
  $("plots-body").replaceChildren();
  $("details-body").replaceChildren();
  for (const id of ["measure", "plots", "details"]) $(id).hidden = true;
}

function renderStepper(id) {
  const list = state.data.list;
  const index = list.findIndex((c) => c.id === id);
  $("stepper").hidden = list.length === 0;
  $("prev").disabled = index <= 0;
  $("next").disabled = index < 0 || index >= list.length - 1;
  $("position").replaceChildren(
    h("span", { class: "plot-id", translate: "no", text: id }),
    h("span", { class: "of", text: index >= 0 ? `${index + 1} of ${list.length} on this page` : "entered by hand" }),
  );
  document.title = `${id}: candidate readout (prototype)`;
}

function step(delta) {
  const list = state.data.list;
  const { id } = readHash();
  const index = list.findIndex((c) => c.id === (id ?? list[0]?.id));
  const next = list[index + delta];
  if (next) writeHash({ c: next.id, force: null, state: null });
}

// ---------------------------------------------------------------------------------------
// Header pieces

function renderIdentity(result) {
  const s = result.summary;
  const band = s.frequencyMHz ? `${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)} MHz` : "band not stated";
  const group = result.survey ? `compared with ${result.survey.toUpperCase()} training data` : "no matching training survey";
  $("identity").replaceChildren(
    h("p", { class: "ident-main" }, h("span", { class: "cand", text: s.candidate ?? "Unnamed candidate" }), " ", h("span", { class: "tele", text: `${s.telescope ?? "Telescope not stated"}, ${band}` })),
    h("p", { class: "ident-group", text: `Measurements ${group}.` }),
  );
}

function majorNotice(result) {
  const majors = result.policy.majors;
  if (!majors.length) return null;
  const bandOnly = majors.some((w) => w.code === "band-unseen");
  const consequence = [
    result.score.withheld ? "The score is withheld." : result.score.outOfCoverage ? "The score was computed anyway and is not compared with held-out examples." : null,
    bandOnly || !result.survey ? "Dashed rulers: medians may not apply." : null,
  ].filter(Boolean).join(" ");
  return h(
    "div",
    { class: "notice out", role: "note", "aria-labelledby": "notice-h" },
    icon("out"),
    h("div", {},
      h("p", { class: "notice-title", id: "notice-h", text: "Outside training coverage" }),
      h("ul", { class: "notice-list" }, majors.map((w) => h("li", { text: w.message }))),
      consequence ? h("p", { class: "notice-means", text: consequence }) : null,
    ),
  );
}

// ---------------------------------------------------------------------------------------
// The readout column

function legend(result) {
  const items = [...CLASSES.map((c) => [c.key, c.name]), ["candidate", "This candidate"]];
  if (result && (result.policy.majors.some((w) => w.code === "band-unseen") || !result.survey)) items.push(["dashed", "May not apply"]);
  return h("ul", { class: "legend-marks", "aria-label": "Legend" }, items.map(([k, name]) => h("li", {}, legendGlyph(k), h("span", { text: name }))));
}

function scoreAria(value, interp, struck) {
  const [lo, hi] = SCORE_DOMAIN;
  const base = `Priority score ${fmtScore(value)} on a scale from ${minus(lo)} (lower) to ${hi} (higher)`;
  if (struck) return `${base}, computed outside training coverage, not compared with held-out examples.`;
  if (!interp) return `${base}.`;
  const parts = interp.classes.map((c) => {
    const vs = c.values;
    return `${c.units} ${c.label} from ${fmtScore(Math.min(...vs))} to ${fmtScore(Math.max(...vs))}`;
  });
  return `${base}. Held-out ${interp.survey.toUpperCase()} examples: ${parts.join("; ")}.`;
}

function aboutScore(result) {
  const s = result.score;
  const d = s.details ?? {};
  const t = d.timing ?? {};
  const ms = (v) => (Number.isFinite(v) ? `${v.toFixed(1)} ms` : "—");
  const rows = [
    ["Score", s.label],
    ["Model", `${d.model ?? state.data.model.id} ${d.version ?? state.data.model.version}`],
    ["Rollback model", state.data.model.rollback],
    ["CNN pulsar log-odds", Number.isFinite(d.cnnLogOdds) ? minus(d.cnnLogOdds.toFixed(3)) : "—"],
    ["CNN input preparation", ms(t.preprocessMs)],
    ["CNN inference", ms(t.inferenceMs)],
    ["Stacker", ms(t.stackerMs)],
  ];
  return h("details", { class: "more" },
    h("summary", { text: "About this score" }),
    ...(s.notes ?? []).slice(1).map((n) => h("p", { class: "small", text: n })),
    h("dl", { class: "facts compact" }, rows.flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: v })])),
    h("p", { class: "small", text: "Computed in this browser. Nothing was sent anywhere." }),
  );
}

function scoreRow(result, { loading = false } = {}) {
  const s = result?.score;
  const li = h("li", { class: "row score-row" });
  li.append(
    h("h3", { class: "name", id: "score-h", tabindex: "-1", text: "Priority score" }),
    h("p", { class: "q" }, h("span", { class: "q-long", text: "Where does it rank among held-out examples?" }), h("span", { class: "q-short", text: "Rank among held-out examples?" })),
  );
  if (loading) {
    li.append(h("p", { class: "readout-slot loading-text", text: "Loading…" }));
    li.append(laneLabels(null), track((w) => scoreStrip({ width: w, domain: SCORE_DOMAIN, label: "Priority score ruler, loading", empty: true })));
    return li;
  }
  if (s.withheld) {
    li.classList.add("withheld");
    const button = h("button", { type: "button", class: "secondary", text: "Compute anyway" });
    button.addEventListener("click", () => {
      button.disabled = true;
      button.textContent = "Computing…";
      writeHash({ force: "1" });
      state.focusScore = true;
    });
    li.append(
      h("div", { class: "readout-slot withheld-slot" },
        h("p", { class: "slot-reason" }, icon("out"), h("span", { text: s.reason })),
        h("p", { class: "small", text: withheldHint(s.majors) }),
        button,
      ),
    );
    return li;
  }
  if (!s.available) {
    li.classList.add("unavailable");
    li.append(
      h("div", { class: "readout-slot withheld-slot" },
        h("p", { class: "slot-reason" }, h("span", { text: s.reason })),
        h("p", { class: "small", text: "The indicators and plots below do not depend on the model." }),
      ),
    );
    return li;
  }

  const out = s.outOfCoverage;
  const value = h("p", { class: `readout-slot score-value${out ? " struck" : ""}` },
    out ? h("s", { text: fmtScore(s.value) }) : h("span", { text: fmtScore(s.value) }),
    out ? h("span", { class: "visually-hidden", text: " (struck through: computed outside training coverage)" }) : null,
  );
  li.append(value, h("p", { class: "note", text: s.notes?.[0] ?? "" }));

  const minors = s.minorWarnings ?? [];
  const warns = [];
  if (out) warns.push(h("p", { class: "out-line" }, icon("out"), h("span", { text: "Computed outside the model's training coverage on request. Treat it as unreliable; it is not compared with held-out examples." })));
  if (minors.length) warns.push(h("p", { class: "caution-line" }, icon("caution"), h("span", { text: `Worth knowing: ${minors.map((w) => w.message).join(" ")}` })));
  if (warns.length) li.append(h("div", { class: "warn" }, warns));
  const interp = s.interpretation;
  if (out) {
    li.append(
      track((w) => scoreStrip({ width: w, value: s.value, domain: SCORE_DOMAIN, label: scoreAria(s.value, null, true), struck: true, lanes: false })),
    );
  } else if (interp) {
    li.append(
      laneLabels(interp),
      track((w) => scoreStrip({ width: w, value: s.value, classes: interp.classes, domain: SCORE_DOMAIN, label: scoreAria(s.value, interp, false) })),
      h("div", { class: "cmp" },
        h("p", { class: "small", text: `Compared with this model's own held-out ${interp.survey.toUpperCase()} examples (data it never trained on). Each mark is one source, RFI night or noise observation.` }),
        h("ul", { class: "cmp-list" }, interp.classes.map((c) => h("li", { class: /^Too few/.test(c.text) ? "few" : null, text: c.text }))),
        h("p", { class: "caveat", text: interp.caveat }),
      ),
    );
  } else {
    li.append(track((w) => scoreStrip({ width: w, value: s.value, domain: SCORE_DOMAIN, label: scoreAria(s.value, null, false), lanes: false })));
  }
  li.append(aboutScore(result));
  return li;
}

function laneLabels(interp) {
  const byKey = Object.fromEntries((interp?.classes ?? []).map((c) => [c.category, c]));
  return h("ul", { class: "lanes", style: `--lane:${LANE}px`, "aria-hidden": "true" },
    CLASSES.map((c) => h("li", {},
      h("span", { class: "lane-long", text: byKey[c.key] ? `${c.name} (${byKey[c.key].units})` : c.name }),
      h("span", { class: "lane-short", text: c.short }),
    )),
  );
}

function rulerAria(feature, value, refs, survey, uncertain, noRefs) {
  const view = FEATURE_VIEWS[feature];
  const f = (v) => minus(view.fmt(v));
  const head = `${view.name} ruler: this candidate ${f(value)}`;
  const [a, b] = endsFor(feature);
  const scale = `Scale ${a} to ${b}.`;
  if (noRefs) return `${head}. No training medians for this telescope. ${scale}`;
  const meds = CLASSES.filter((c) => Number.isFinite(refs[c.key])).map((c) => `${c.key === "rfi" ? c.name : c.name.toLowerCase()} ${f(refs[c.key])}`).join(", ");
  return `${head}. ${survey.toUpperCase()} training medians: ${meds}${uncertain ? ", which may not apply to this candidate" : ""}. ${scale}`;
}

function indicatorRow(result, indicator) {
  const feature = INDICATOR_FEATURE[indicator.id];
  const view = FEATURE_VIEWS[feature];
  const value = result.features[feature];
  const refs = result.survey ? state.data.medians(result.survey, feature) : null;
  const uncertain = result.policy.majors.some((w) => w.code === "band-unseen");
  const noRefs = !refs;
  const f = (v) => minus(view.fmt(v));
  const reading = noRefs ? null : readingSentence(value, refs, view.fmt, view.domain);
  const li = h("li", { class: `row ind-row${indicator.caution ? " caution" : ""}${uncertain || noRefs ? " uncertain" : ""}` });
  const headingId = `h-${indicator.id}`;
  li.setAttribute("aria-labelledby", headingId);
  li.append(
    h("h3", { class: "name", id: headingId }, indicator.caution ? icon("caution") : null, h("span", { text: indicator.label })),
    h("p", { class: "q" }, h("span", { class: "q-long", text: view.question }), h("span", { class: "q-short", text: SHORT_QUESTION[feature] })),
    track((w) => indicatorRuler({ width: w, value, refs, domain: view.domain, label: rulerAria(feature, value, refs, result.survey, uncertain, noRefs), ends: endsFor(feature), refsUncertain: uncertain || noRefs })),
    h("p", { class: "value", text: f(value) }),
  );
  const lines = [];
  if (indicator.caution) lines.push(h("p", { class: "caution-line" }, icon("caution"), h("span", { text: indicator.caution })));
  if (noRefs) lines.push(h("p", { class: "reading", text: "No training medians for this telescope; only the candidate is marked." }));
  else if (uncertain) lines.push(h("p", { class: "reading" }, h("span", { class: "maybe", text: "Medians may not apply here. " }), h("span", { text: `On them: ${reading.charAt(0).toLowerCase()}${reading.slice(1)}` })));
  else lines.push(h("p", { class: "reading", text: reading }));
  li.append(h("div", { class: "read" }, lines));
  const join = indicator.id === "dm-curve" ? "; " : " ";
  li.append(
    h("details", { class: "more" },
      h("summary", { text: "How it is measured" }),
      h("p", { class: "small", text: `${indicator.value}${indicator.detail ? join + indicator.detail : ""}.`.replace(/\.\.$/, ".") }),
      h("p", { class: "small", text: indicator.help }),
    ),
  );
  return li;
}

function groupRow(result) {
  const survey = result?.survey ? result.survey.toUpperCase() : null;
  const label = result ? (survey ? `Indicators, against ${survey} training medians` : "Indicators (no training survey matches)") : "Indicators";
  return h("li", { class: "group-row" }, h("p", { text: label }));
}

function loadingRow(feature) {
  const view = FEATURE_VIEWS[feature];
  return h("li", { class: "row ind-row loading" },
    h("h3", { class: "name", text: view.name }),
    h("p", { class: "q" }, h("span", { class: "q-long", text: view.question }), h("span", { class: "q-short", text: SHORT_QUESTION[feature] })),
    track((w) => indicatorRuler({ width: w, domain: view.domain, label: `${view.name} ruler, loading`, ends: endsFor(feature), empty: true })),
    h("p", { class: "value", "aria-hidden": "true", text: "" }),
  );
}

// ---------------------------------------------------------------------------------------
// Plots

function axisRow(labels) {
  return h("div", { class: "axis-row", "aria-hidden": "true" }, labels.map((t) => h("span", { text: t })));
}

function figure({ canvasClass, width, height, draw, aria, caption, axis }) {
  const canvas = h("canvas", { width, height, role: "img", "aria-label": aria, class: canvasClass });
  addDrawer(() => draw(canvas));
  return h("figure", { class: "plot" }, h("div", { class: "plot-frame" }, canvas), axis ? axisRow(axis) : null, h("figcaption", { text: caption }));
}

function renderPlots(result) {
  const { payload, summary: s, features } = result;
  const profile = payload.profile?.length ? payload.profile : profileOf(payload.FvP);
  const peak = peakPhase(profile);
  const fvpMasked = maskedRows(payload.FvP).filter(Boolean).length;
  const tvpMasked = maskedRows(payload.TvP).filter(Boolean).length;
  const band = s.frequencyMHz ? `${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)} MHz, ` : "";
  const masked = (n) => (n ? `${n} masked row${n === 1 ? "" : "s"} tinted.` : "No masked rows.");
  const fvp = figure({
    canvasClass: "heat",
    width: 160,
    height: 200,
    draw: (c) => heatmap(c, payload.FvP),
    aria: `Frequency–phase plot, ${s.shape.subbands} subbands by ${s.shape.phaseBins} phase bins, two cycles; pulse seen in ${Math.round(features.fvp_coverage * 8)} of 8 bands, peak near phase ${peak.toFixed(2)}.`,
    caption: `Frequency (y, ${band}lowest at the bottom) against pulse phase (x, two cycles). ${s.shape.subbands} subbands × ${s.shape.phaseBins} phase bins native, resampled for display; high values dark. ${masked(fvpMasked)}`,
    axis: ["0", "1", "2"],
  });
  const tvp = figure({
    canvasClass: "heat",
    width: 160,
    height: 200,
    draw: (c) => heatmap(c, payload.TvP),
    aria: `Time–phase plot, ${s.shape.subints} subintegrations by ${s.shape.phaseBins} phase bins, two cycles; pulse seen in ${Math.round(features.tvp_persistence * 8)} of 8 time blocks.`,
    caption: `Time (y, first subintegration at the bottom) against pulse phase (x, two cycles). ${s.shape.subints} subintegrations × ${s.shape.phaseBins} phase bins native, resampled for display; high values dark. ${masked(tvpMasked)}`,
    axis: ["0", "1", "2"],
  });

  const width = `${(100 * features.duty_area32).toFixed(0)}%`;
  const prof = figure({
    canvasClass: "line",
    width: 320,
    height: 80,
    draw: (c) => linePlot(c, profile, { cycles: 2 }),
    aria: `Pulse profile, two cycles: peak near phase ${peak.toFixed(2)}, ${width} of phase above half peak.`,
    caption: `Pulse profile: mean over frequency (y, arbitrary units) against pulse phase (x, two cycles); faint line between cycles. Peak near phase ${peak.toFixed(2)}.`,
    axis: ["0", "1", "2"],
  });

  const dm = payload.DMc;
  const range = s.dmRange;
  const inRange = range && s.bestDm !== null && range[1] > range[0] && s.bestDm >= range[0] && s.bestDm <= range[1];
  const marker = inRange ? ((s.bestDm - range[0]) / (range[1] - range[0])) * (dm.length - 1) : null;
  const outside = range && s.bestDm !== null && !inRange ? ` Best DM ${fixed(s.bestDm)} pc cm⁻³ lies outside the stated range, so it is not marked.` : "";
  const dmPeak = features.dmc_peak_fraction;
  const dmc = figure({
    canvasClass: "line",
    width: 320,
    height: 80,
    draw: (c) => linePlot(c, dm, { marker }),
    aria: `DM curve over ${dm.length} trial DMs: peak at ${(100 * dmPeak).toFixed(0)}% of the searched range${s.bestDm !== null ? `, best DM ${s.bestDm.toFixed(1)} pc cm⁻³` : ""}.`,
    caption: range
      ? `Signal strength (y, arbitrary units) against trial DM (x, ${fixed(range[0])}–${fixed(range[1])} pc cm⁻³, ${dm.length} trials).${marker !== null ? ` Dashed line: best DM ${fixed(s.bestDm)} pc cm⁻³.` : outside}`
      : `Signal strength (y, arbitrary units) against ${dm.length} trial DMs (x); the searched range is not stated.`,
    axis: range ? [`${fixed(range[0])}`, `${fixed(range[1])} pc cm⁻³`] : null,
  });

  $("plots-body").replaceChildren(
    h("p", { class: "small plots-intro", text: "PSC orientation: frequency upward, first subintegration at the bottom, two pulse cycles." }),
    h("div", { class: "heat-pair" }, fvp, tvp),
    prof,
    dmc,
  );
  $("plots").hidden = false;
}

// ---------------------------------------------------------------------------------------
// Details

function renderDetails(result) {
  const s = result.summary;
  const rows = [
    ["Candidate", s.candidate ?? "—"],
    ["Telescope", s.telescope ?? "—"],
    ["Band", s.frequencyMHz ? `${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)} MHz` : "—"],
    ["Period", s.periodMs !== null ? `${s.periodMs.toFixed(1)} ms` : "—"],
    ["Best DM", s.bestDm !== null ? `${fixed(s.bestDm)} pc cm⁻³` : "—"],
    ["DM searched", s.dmRange ? `${fixed(s.dmRange[0])}–${fixed(s.dmRange[1])} pc cm⁻³` : "—"],
    ["Sigma", fixed(s.sigma)],
    ["MJD", s.mjd !== null ? s.mjd.toFixed(1) : "—"],
    ["RA, Dec", s.raDec ? `${s.raDec[0]}, ${minus(s.raDec[1])}` : "—"],
    ["Arrays", `${s.shape.subbands} × ${s.shape.subints} × ${s.shape.phaseBins} (subbands × subints × phase bins), ${s.shape.dmTrials} DM trials`],
  ];
  const t = result.timing ?? {};
  const ms = (v) => (Number.isFinite(v) ? `${v.toFixed(1)} ms` : "—");
  const tech = [
    ["Plot data", result.cache?.candidate === "hit" ? "reused from this panel's memory" : `fetched in ${ms(t.fetchMs)}`],
    ["Features and indicators", result.cache?.candidate === "hit" ? "reused" : ms(t.prepareMs)],
    ["Whole analysis", ms(t.totalMs)],
  ];
  $("details-body").replaceChildren(
    h("dl", { class: "facts" }, rows.flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: v })])),
    h("details", { class: "more tech" },
      h("summary", { text: "Technical details" }),
      h("dl", { class: "facts compact" }, tech.flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { text: v })])),
    ),
  );
  $("details").hidden = false;
}

// ---------------------------------------------------------------------------------------
// States

function renderEmpty() {
  clearResult();
  $("stepper").hidden = true;
  document.title = "No plot found: candidate readout (prototype)";
  setStatus("No plot ID found on this page. Enter one in the plot ID field.");
  $("identity").replaceChildren(h("p", { class: "ident-group", text: "On a PSC candidate or list page, the plots found there appear here, one at a time, with the score and indicators measured against training data." }));
  if (!$("goto").open) state.gotoOpenedByEmpty = true;
  $("goto").open = true;
}

function renderLoading(id) {
  clearResult();
  if (state.gotoOpenedByEmpty) {
    state.gotoOpenedByEmpty = false;
    $("goto").open = false;
  }
  renderStepper(id);
  $("identity").replaceChildren(h("p", { class: "ident-group", text: `Plot ${id}` }));
  $("legend").replaceChildren(legend(null));
  $("readout").replaceChildren(scoreRow(null, { loading: true }), groupRow(null), ...LOADING_ROWS.map(loadingRow));
  $("measure").hidden = false;
  $("measure").setAttribute("aria-busy", "true");
  redraw();
}

function recoveryFor(id, error) {
  const message = error?.message ?? "";
  const actions = [];
  const retry = h("button", { type: "button", class: "secondary", text: "Retry", onclick: () => route() });
  const another = h("button", { type: "button", class: "secondary", text: "Enter another plot ID", onclick: () => openGoto() });
  const list = state.data.list;
  const index = list.findIndex((c) => c.id === id);
  const next = index >= 0 && index < list.length - 1 ? h("button", { type: "button", class: "secondary", text: "Analyze the next plot", onclick: () => step(1) }) : null;
  let hint = null;
  if (error?.code === "signed-out" || error?.status === 403) {
    actions.push(retry);
  } else if (error?.code === "not-found" || error?.status === 404) {
    hint = "Check the plot ID; it may have been removed from PSC.";
    actions.push(retry, another);
  } else if (/single-pulse|image-only/.test(message)) {
    hint = "This plot cannot be measured. Grade it from the PSC page itself.";
    actions.push(next, another);
  } else {
    actions.push(retry, another);
  }
  return [hint ? h("p", { class: "small", text: hint }) : null, h("div", { class: "actions" }, actions)].filter(Boolean);
}

function renderError(id, error) {
  clearResult();
  renderStepper(id);
  setStatus(`Plot ${id}: ${error?.message || "the analysis failed."}`, { error: true });
  $("recovery").replaceChildren(...recoveryFor(id, error));
}

function renderResult(id, result) {
  clearResult();
  renderStepper(id);
  renderIdentity(result);
  const notice = majorNotice(result);
  if (notice) $("notices").replaceChildren(notice);
  $("legend").replaceChildren(legend(result));
  $("readout").replaceChildren(
    scoreRow(result),
    groupRow(result),
    ...result.indicators.map((ind) => indicatorRow(result, ind)),
  );
  $("measure").hidden = false;
  $("measure").removeAttribute("aria-busy");
  renderPlots(result);
  renderDetails(result);
  const s = result.score;
  const tail = s.withheld ? " Score withheld." : s.outOfCoverage ? " Score computed outside training coverage." : !s.available ? " No model score." : "";
  setStatus(`Plot ${id} analyzed.${tail}`);
  redraw();
  if (state.focusScore) {
    state.focusScore = false;
    $("score-h")?.focus();
  }
}

function openGoto() {
  const goto = $("goto");
  goto.open = true;
  $("plot-id").focus();
}

// ---------------------------------------------------------------------------------------

function syncControls(hash) {
  const select = $("pc-case");
  select.value = hash.empty ? "" : hash.id ?? state.data.list[0].id;
  $("pc-slow").checked = hash.delay === SLOW_DELAY;
  $("pc-model").checked = hash.model;
}

async function route() {
  const hash = readHash();
  syncControls(hash);
  const generation = ++state.generation;
  state.controller?.abort();
  if (hash.empty) {
    renderEmpty();
    return;
  }
  const id = hash.id ?? state.data.list[0]?.id;
  const controller = new AbortController();
  state.controller = controller;
  renderLoading(id);
  setStatus(`Fetching plot ${id} from PSC…`);
  let result;
  try {
    result = await state.data.analyze(id, { delayMs: hash.delay, noModel: !hash.model, computeWithheld: hash.force, signal: controller.signal });
  } catch (error) {
    if (error?.name === "AbortError" || generation !== state.generation) return;
    renderError(id, error);
    return;
  }
  if (generation !== state.generation) return;
  renderResult(id, result);
}

function wireControls() {
  const select = $("pc-case");
  select.append(h("option", { value: "", text: "Empty state (no plot ID)" }));
  for (const c of state.data.list) select.append(h("option", { value: c.id, text: `${c.id}${c.note ? `: ${c.note}` : c.kind === "error" ? " (error case)" : ""}` }));
  select.addEventListener("change", () => (select.value ? writeHash({ c: select.value, state: null, force: null }) : (location.hash = "#state=empty")));
  $("pc-slow").addEventListener("change", (e) => writeHash({ delay: e.target.checked ? String(SLOW_DELAY) : null, state: null }));
  $("pc-model").addEventListener("change", (e) => writeHash({ model: e.target.checked ? null : "off", state: null }));
  $("prev").addEventListener("click", () => step(-1));
  $("next").addEventListener("click", () => step(1));
  $("goto-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const id = $("plot-id").value.trim();
    if (!id) {
      setStatus("Enter a plot ID first.", { error: true });
      $("plot-id").focus();
      return;
    }
    writeHash({ c: id, state: null, force: null });
  });
}

async function start() {
  try {
    state.data = await loadPrototypeData();
  } catch (error) {
    setStatus(`The prototype data did not load: ${error.message}`, { error: true });
    return;
  }
  wireControls();
  window.addEventListener("hashchange", route);
  new ResizeObserver(redraw).observe($("panel"));
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", redraw);
  matchMedia("(forced-colors: active)").addEventListener("change", redraw);
  route();
}

start();

// The live panel says the indicators "still apply" in every withheld case, which
// contradicts the band warning ("typical values may not apply"). Prototype fix: say it
// only when no major warning concerns the indicator reference (found in the M6 critique).
function withheldHint(majors = []) {
  const bandUnseen = majors.some((w) => w.code === "band-unseen");
  const first = bandUnseen ? "The plots below still show the data, but the indicators' typical values may not apply in this band." : "The physical indicators and plots below still apply.";
  return `${first} A score computed here would look as precise as one inside coverage while meaning something unknown.`;
}
