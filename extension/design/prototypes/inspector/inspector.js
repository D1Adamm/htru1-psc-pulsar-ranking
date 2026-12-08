// Scientific Inspector prototype (Milestone 6, synthetic data only).
// One continuous scroll of open `details` sections under a sticky candidate selector.
// All panel text that makes a claim comes from the extension's own code via
// ../shared/data.js; this file adds connective UI copy only. textContent throughout.

import { loadPrototypeData, maskedRows } from "../shared/data.js";
import { CLASSES, FEATURE_VIEWS, heatmap, linePlot, peakPhase, profileOf } from "../shared/plots.js";
import { STACKER_FEATURES } from "/src/core/hybrid.js";
import { chevron, glyph, icon, legend, miniRuler, scoreStrip, signed } from "./draw.js";

const $ = (id) => document.getElementById(id);

function h(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "text") node.textContent = value;
    else if (key === "class") node.className = value;
    else if (key === "on") for (const [ev, fn] of Object.entries(value)) node.addEventListener(ev, fn);
    else if (key === "hidden") node.hidden = Boolean(value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of [].concat(children)) if (child !== null && child !== undefined && child !== false) node.append(child);
  return node;
}

const DEFAULT_DELAY = 300;
const pct = (x) => `${(100 * x).toFixed(x < 0.1 ? 1 : 0)}%`;
const ms = (v) => (Number.isFinite(v) ? `${v.toFixed(1)} ms` : "—");
const minus = (t) => String(t).replace(/^-/, "−");
const surveyName = (survey) => (survey ? survey.toUpperCase() : null);
const narrow = () => document.documentElement.clientWidth < 340;

const CASES = [
  ["c=SYN-1041", "SYN-1041 typical (AO327)"],
  ["c=SYN-1042", "SYN-1042 GBNCC, masked channels"],
  ["c=SYN-1043", "SYN-1043 narrowband signal"],
  ["c=SYN-1044", "SYN-1044 bursty in time"],
  ["c=SYN-1045", "SYN-1045 flat arrays"],
  ["c=SYN-1046", "SYN-1046 minor warning"],
  ["c=SYN-1047", "SYN-1047 withheld"],
  ["c=SYN-1047&force=1", "SYN-1047 computed anyway"],
  ["c=SYN-1048", "SYN-1048 image-only error"],
  ["c=SYN-1049", "SYN-1049 single-pulse error"],
  ["c=SYN-1050", "SYN-1050 HTTP 404"],
  ["c=SYN-1051", "SYN-1051 not signed in"],
  ["state=empty", "Empty (no plot ID)"],
];

const INDICATOR_FEATURE = {
  "pulse-width": "duty_area32",
  "profile-snr": "profile_snr",
  "frequency-coherence": "fvp_coherence",
  "time-persistence": "tvp_coherence",
  "dm-curve": "dmc_peak_fraction",
};
const CLASS_PLURAL = { known_pulsar: "known pulsars", rfi: "RFI", noise: "noise" };
const CLASS_ADJ = { known_pulsar: "known-pulsar", rfi: "RFI", noise: "noise" };
const CACHE_TEXT = { hit: "reused from this panel's memory", miss: "computed now", withheld: "not run (withheld)", none: "no model" };

const state = { data: null, controller: null, generation: 0, result: null, id: null, chipsBuilt: false };

// ---------------------------------------------------------------- hash contract

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const delay = Number(p.get("delay"));
  return {
    empty: p.get("state") === "empty",
    c: p.get("c")?.trim() || null,
    delay: p.has("delay") && Number.isFinite(delay) && delay >= 0 ? delay : DEFAULT_DELAY,
    modelOff: p.get("model") === "off",
    force: p.get("force") === "1",
  };
}

function writeHash(change) {
  const next = { ...readHash(), ...change };
  const p = new URLSearchParams();
  if (next.empty) p.set("state", "empty");
  if (next.c) p.set("c", next.c);
  if (next.force) p.set("force", "1");
  if (next.modelOff) p.set("model", "off");
  if (next.delay !== DEFAULT_DELAY) p.set("delay", String(next.delay));
  const hash = `#${p.toString()}`;
  if (hash === location.hash) apply();
  else location.hash = hash;
}

// ---------------------------------------------------------------- prototype controls

function buildControls() {
  const select = $("proto-case");
  select.replaceChildren(h("option", { value: "", text: "Other plot ID" }), ...CASES.map(([value, text]) => h("option", { value, text })));
  select.addEventListener("change", () => {
    if (!select.value) return;
    if (select.value === "state=empty") return writeHash({ empty: true, c: null, force: false });
    const p = new URLSearchParams(select.value);
    writeHash({ empty: false, c: p.get("c"), force: p.get("force") === "1" });
  });
  $("proto-slow").addEventListener("change", (e) => writeHash({ delay: e.target.checked ? 600000 : DEFAULT_DELAY }));
  $("proto-model").addEventListener("change", (e) => writeHash({ modelOff: !e.target.checked }));
}

function syncControls(hs) {
  const key = hs.empty && !hs.c ? "state=empty" : hs.c ? `c=${hs.c}${hs.force ? "&force=1" : ""}` : "c=SYN-1041";
  $("proto-case").value = CASES.some(([v]) => v === key) ? key : "";
  $("proto-slow").checked = hs.delay >= 600000;
  $("proto-model").checked = !hs.modelOff;
}

// ---------------------------------------------------------------- selector strip

function buildChips() {
  const chips = $("chips");
  chips.replaceChildren(
    ...state.data.list.map((item) =>
      h("button", { type: "button", class: "chip", "data-id": item.id, "aria-pressed": "false", tabindex: "-1", translate: "no", text: item.id, on: { click: () => writeHash({ c: item.id, force: false }) } }),
    ),
  );
  // Roving tabindex: arrows move focus only while focus is inside the chip group.
  chips.addEventListener("keydown", (e) => {
    const all = [...chips.querySelectorAll(".chip")];
    const i = all.indexOf(document.activeElement);
    if (i < 0) return;
    const to = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: all.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    const next = all[(to + all.length) % all.length];
    all.forEach((b) => (b.tabIndex = b === next ? 0 : -1));
    next.focus();
  });
  state.chipsBuilt = true;
}

function showChips(hs, id) {
  const empty = hs.empty;
  $("chips").hidden = empty;
  $("found-none").hidden = !empty;
  $("found-count").textContent = empty ? "" : `(${state.data.list.length})`;
  const all = [...$("chips").querySelectorAll(".chip")];
  let roving = null;
  for (const b of all) {
    const on = b.dataset.id === id;
    b.setAttribute("aria-pressed", String(on));
    if (on) roving = b;
  }
  roving ??= all[0];
  all.forEach((b) => (b.tabIndex = b === roving ? 0 : -1));
  if (roving && roving.getAttribute("aria-pressed") === "true") roving.scrollIntoView({ block: "nearest", inline: "nearest" });
}

function setStatus(text, kind = "info") {
  const status = $("status");
  status.classList.toggle("error", kind === "error");
  const mark = kind === "error" ? icon("out") : kind === "wait" ? icon("wait") : null;
  status.replaceChildren(...[mark, h("span", { text })].filter(Boolean));
}

function focusChips() {
  const target = $("chips").hidden ? null : $("chips").querySelector('.chip[tabindex="0"]');
  (target ?? $("plot-id")).focus();
}

function focusField(value = "") {
  const input = $("plot-id");
  if (value) input.value = value;
  input.focus();
  input.select();
}

// ---------------------------------------------------------------- the flow

async function apply() {
  const hs = readHash();
  syncControls(hs);
  state.controller?.abort();
  const generation = ++state.generation;
  state.result = null;
  const id = hs.c ?? (hs.empty ? null : state.data.list[0].id);
  showChips(hs, id);
  const view = $("view");
  const main = $("main");

  if (!id) {
    document.title = "No plot: PSC Candidate Assistant (Inspector prototype)";
    view.replaceChildren(
      h("div", { class: "placeholder" }, [
        h("h2", { text: "No candidate selected" }),
        h("p", { text: "Open a candidate page on pulsars.nanograv.org to use the assistant, or enter a plot ID above and choose Analyze." }),
      ]),
    );
    setStatus("No plot ID found on this page. Enter one in the Plot ID field.");
    return;
  }

  document.title = `${id}: PSC Candidate Assistant (Inspector prototype)`;
  // No stale results: the previous candidate disappears before this one loads.
  view.replaceChildren(identity(id, null), h("p", { class: "placeholder", text: "Results appear here when the plot has loaded." }));
  main.setAttribute("aria-busy", "true");
  setStatus(hs.force ? `Computing the score for plot ${id} outside training coverage…` : `Fetching plot ${id} from PSC${hs.modelOff ? "" : " and scoring it"}…`, "wait");

  const controller = new AbortController();
  state.controller = controller;
  try {
    const result = await state.data.analyze(id, { delayMs: hs.delay, noModel: hs.modelOff, computeWithheld: hs.force, signal: controller.signal });
    if (generation !== state.generation) return;
    state.result = result;
    state.id = id;
    renderResult(id, result);
    const tail = result.score.withheld ? " Score withheld: outside training coverage." : result.score.outOfCoverage ? " Score computed outside training coverage." : !result.score.available ? " No model score." : "";
    setStatus(`Showing plot ${id}.${tail}`);
  } catch (error) {
    if (error?.name === "AbortError" || generation !== state.generation) return;
    renderError(id, error);
    setStatus(`Plot ${id}: ${error?.message || "the analysis failed."}`, "error");
  } finally {
    if (generation === state.generation) main.removeAttribute("aria-busy");
  }
}

// ---------------------------------------------------------------- blocks

function identity(id, r) {
  const s = r?.summary;
  const line = h("p", { class: "identity-line" }, [h("span", { class: "id", translate: "no", text: id }), s?.candidate ? h("span", { class: "identity-cand", translate: "no", text: s.candidate }) : null]);
  if (!s) return h("div", { class: "identity" }, [line]);
  const band = s.frequencyMHz ? `, ${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)} MHz` : "";
  const group = r.survey ? `Compared with ${surveyName(r.survey)} training data${r.warnings.some((w) => w.code === "band-unseen") ? " (different observing band)" : ""}.` : "No matching training survey.";
  return h("div", { class: "identity" }, [line, h("p", { class: "identity-ctx", text: `${s.telescope ?? "Telescope not stated"}${band}. ${group}` })]);
}

function majorNotice(majors) {
  if (!majors.length) return null;
  return h("div", { class: "notice out" }, [
    icon("out"),
    h("div", {}, [h("p", {}, [h("strong", { text: "Outside the model's training coverage." })]), ...majors.map((w) => h("p", { text: w.message }))]),
  ]);
}

function section(key, title, digest, body, { open = true } = {}) {
  const headingId = `h-${key}`;
  return h("details", { class: `sec sec-${key}`, open: open || null, id: `sec-${key}` }, [
    h("summary", {}, [chevron(), h("h2", { id: headingId, text: title }), digest ? h("span", { class: "digest", text: digest }) : null]),
    h("div", { class: "sec-body", role: "group", "aria-labelledby": headingId }, body),
  ]);
}

function renderResult(id, r) {
  const score = r.score;
  const scoreDigest = score.withheld ? "Withheld" : score.outOfCoverage ? "Outside coverage" : score.available ? (score.interpretation ? `Held-out ${surveyName(r.survey)}` : "") : "No model";
  const unvalidated = r.indicators.filter((i) => i.caution).length;
  $("view").replaceChildren(
    identity(id, r),
    majorNotice(r.policy.majors) ?? "",
    section("score", "Experimental priority score", scoreDigest, scoreBody(r)),
    section("indicators", "Physical indicators", `${r.indicators.length}${unvalidated ? `, ${unvalidated} unvalidated` : ""}`, indicatorsBody(r)),
    section("plots", "Plots", "FvP, TvP, profile, DM", plotsBody(r)),
    section("facts", "Candidate facts", r.summary.telescope ?? "", factsBody(id, r)),
    section("tech", "Technical details", "Model, timing, cache", techBody(id, r), { open: false }),
  );
  drawAll();
}

// ---------------------------------------------------------------- score

function minorList(warnings) {
  if (!warnings?.length) return null;
  return h("div", { class: "notice caution" }, [icon("caution"), h("div", {}, warnings.map((w, i) => h("p", { text: i === 0 ? `Worth knowing: ${w.message}` : w.message })))]);
}

function scoreBody(r) {
  const score = r.score;
  const box = h("div", { class: "score" });

  if (score.withheld) {
    const button = h("button", { type: "button", class: "secondary", text: "Compute anyway" });
    button.addEventListener("click", () => {
      button.disabled = true;
      button.textContent = "Computing…";
      writeHash({ force: true });
    });
    box.append(
      h("div", { class: "score-msg" }, [
        icon("info"),
        h("p", { text: score.reason }),
        h("p", { class: "hint", text: withheldHint(r.policy.majors) }),
        h("div", { class: "actions", style: "grid-column: 2" }, [button]),
      ]),
      minorList(r.policy.minors) ?? "",
    );
    return [box];
  }

  if (!score.available) {
    const button = h("button", { type: "button", class: "secondary", text: "Retry loading the model" });
    button.addEventListener("click", () => {
      button.disabled = true;
      button.textContent = "Loading…";
      setStatus("Loading the model…", "wait");
      apply();
    });
    box.append(h("div", { class: "score-msg" }, [icon("info"), h("p", { text: score.reason }), h("div", { class: "actions", style: "grid-column: 2" }, [button])]), minorList(r.policy.minors) ?? "");
    return [box];
  }

  const [primaryNote, ...otherNotes] = score.notes ?? [];
  const value = signed(score.value, 1);
  const readout = h("div", { class: "readout" }, [
    score.outOfCoverage
      ? h("p", { class: "readout-value" }, [h("s", { text: value }), h("span", { class: "vh", text: " (struck through: computed outside training coverage)" })])
      : h("p", { class: "readout-value", text: value }),
    h("p", { class: "readout-caption", text: primaryNote ?? "" }),
  ]);
  box.append(readout);

  if (score.outOfCoverage) {
    const button = h("button", { type: "button", class: "secondary", text: "Withhold the score again" });
    button.addEventListener("click", () => writeHash({ force: false }));
    box.append(
      h("div", { class: "score-msg out" }, [
        icon("out"),
        h("p", { text: "Computed outside the model's training coverage on request. Treat it as unreliable; it is not compared with held-out examples." }),
        h("div", { class: "actions", style: "grid-column: 2" }, [button]),
      ]),
    );
  }

  const interp = score.interpretation;
  if (interp) {
    const name = surveyName(interp.survey);
    box.append(
      h("div", { class: "strip-wrap" }, [
        h("p", { class: "strip-head", text: `Compared with this model's own held-out ${name} examples (data it never trained on). Each dot is one source, RFI night or noise observation.` }),
        h("div", { class: "strip-host", id: "score-strip" }),
        h("ul", { class: "compare" }, interp.classes.map((c) => h("li", {}, [h("span", { class: "glyph" }, [glyph(c.category)]), h("span", { text: c.text })]))),
        h("p", { class: "caveat" }, [icon("info"), h("span", { text: interp.caveat })]),
      ]),
    );
  }
  // Minor warnings sit with the score, after its comparison (DESIGN.md §6).
  const minors = minorList(score.minorWarnings);
  if (minors) box.append(minors);
  for (const note of otherNotes) box.append(h("p", { class: "model-note", text: note }));
  return [box];
}

// ---------------------------------------------------------------- indicators

function compareSentence(label, view, value, medians, survey) {
  const v = view.fmt(value);
  const [lo, hi] = view.domain;
  const off = value < lo || value > hi ? " It is off the ruler's scale and drawn at the end." : "";
  const scale = ` Ruler: ${minus(view.fmt(lo))} to ${view.fmt(hi)}${view === FEATURE_VIEWS.profile_snr ? ", logarithmic" : ""}.`;
  if (!medians) return `${label} ${v}. No training medians to compare with: the telescope matches neither training survey.${scale}${off}`;
  const groups = [];
  for (const c of [...CLASSES].filter((k) => Number.isFinite(medians[k.key])).sort((a, b) => medians[a.key] - medians[b.key])) {
    const f = view.fmt(medians[c.key]);
    const g = groups.find((x) => x.f === f);
    if (g) g.keys.push(c.key);
    else groups.push({ f, m: medians[c.key], keys: [c.key] });
  }
  const names = (g) => g.keys.map((k) => CLASS_ADJ[k]).join(" and ");
  const noun = (g) => (g.keys.length > 1 ? "medians" : "median");
  let where;
  const same = groups.find((g) => g.f === v);
  if (same) where = `at the ${names(same)} ${noun(same)}`;
  else if (value < groups[0].m) where = "below all three training medians";
  else if (value > groups.at(-1).m) where = "above all three training medians";
  else {
    const i = groups.findIndex((g) => g.m > value);
    where = `between the ${names(groups[i - 1])} and ${names(groups[i])} medians`;
  }
  const list = CLASSES.filter((c) => Number.isFinite(medians[c.key])).map((c) => `${CLASS_PLURAL[c.key]} ${view.fmt(medians[c.key])}`).join(", ");
  return `${label} ${v} is ${where} (${survey} training: ${list}).${scale}${off}`;
}

function indicatorsBody(r) {
  const survey = surveyName(r.survey);
  const rows = r.indicators.map((item) => {
    const feature = INDICATOR_FEATURE[item.id];
    const view = FEATURE_VIEWS[feature];
    const value = r.features[feature];
    const medians = r.survey ? state.data.medians(r.survey, feature) : null;
    const sentence = compareSentence(item.label, view, value, medians, survey);
    const moreId = `more-${item.id}`;
    const more = h("div", { class: "ind-more", id: moreId, hidden: true }, [
      h("dl", {}, [
        h("dt", { text: "Measured" }),
        h("dd", { text: item.detail ? `${item.value}: ${item.detail}` : item.value }),
        h("dt", { text: "Compared" }),
        h("dd", { text: sentence }),
        h("dt", { text: "Typical" }),
        h("dd", { text: item.typical.join("; ") }),
        h("dt", { text: "Meaning" }),
        h("dd", { text: item.help }),
      ]),
      item.caution ? h("p", { class: "caution-line" }, [icon("caution"), h("span", { text: item.caution })]) : null,
    ]);
    const button = h("button", { type: "button", class: "disc", "aria-expanded": "false", "aria-controls": moreId, "aria-label": `Explain ${item.label.toLowerCase()}` }, [chevron()]);
    button.addEventListener("click", () => {
      const open = button.getAttribute("aria-expanded") !== "true";
      button.setAttribute("aria-expanded", String(open));
      more.hidden = !open;
    });
    const host = h("div", { class: "ruler-host" });
    host._ruler = { value, medians, domain: view.domain, label: sentence };
    return h("div", { class: "ind" }, [
      h("div", { class: "ind-row" }, [
        h("div", { class: "ind-name" }, [h("h3", { text: item.label }), item.caution ? h("span", { class: "ind-flag" }, [icon("caution"), h("span", { text: "Unvalidated" })]) : null]),
        h("span", { class: "ind-value", text: view.fmt(value) }),
        host,
        button,
      ]),
      more,
    ]);
  });
  return [
    h("p", { class: "lead", text: "Measured from the plot data. Typical values are medians of the labelled training candidates. They are context, not thresholds." }),
    legend(survey),
    h("div", { class: "inds" }, rows),
  ];
}

// ---------------------------------------------------------------- plots

function plotsBody(r) {
  const { FvP, TvP, DMc } = r.payload;
  const s = r.summary;
  const f = r.features;
  const profile = profileOf(FvP);
  const pp = peakPhase(profile).toFixed(2);
  const mF = maskedRows(FvP).filter(Boolean).length;
  const mT = maskedRows(TvP).filter(Boolean).length;
  const maskedText = (m) => (m ? `${m} masked (tinted)` : "none masked");
  const band = s.frequencyMHz ? `${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)} MHz` : null;

  let peakIdx = 0;
  DMc.forEach((v, i) => (v > DMc[peakIdx] ? (peakIdx = i) : null));
  const range = s.dmRange;
  const dmAt = (i) => range[0] + (i / (DMc.length - 1)) * (range[1] - range[0]);
  const marker = range && s.bestDm !== null && s.bestDm >= range[0] && s.bestDm <= range[1] && range[1] > range[0] ? ((s.bestDm - range[0]) / (range[1] - range[0])) * (DMc.length - 1) : null;
  const dmLabel = range
    ? `DM curve over trial DM ${range[0].toFixed(1)}–${range[1].toFixed(1)} pc cm⁻³: peak at ${dmAt(peakIdx).toFixed(1)} pc cm⁻³ (${pct(peakIdx / (DMc.length - 1))} of the searched range); best DM ${s.bestDm.toFixed(1)}.`
    : `DM curve over ${DMc.length} trial DMs: peak at trial ${peakIdx + 1}.`;

  const canvas = (id, label, kind) => h("canvas", { id, role: "img", "aria-label": label, width: 160, height: 120, "data-kind": kind });
  const phaseEnds = () => h("div", { class: "axis-ends", "aria-hidden": "true" }, [h("span", { text: "0" }), h("span", { text: "1" }), h("span", { text: "2" })]);

  const grid = h("div", { class: "plots" }, [
      h("figure", { class: "fig-fvp" }, [
        h("div", { class: "frame" }, [canvas("cv-fvp", `Frequency versus phase heatmap, ${FvP.length} subbands by ${FvP[0].length} phase bins, two cycles. Brightest phase near ${pp}. Pulse seen in ${Math.round(f.fvp_coverage * 8)} of 8 frequency bands. ${mF} masked rows.`, "heat")]),
        phaseEnds(),
        h("figcaption", { text: `Frequency vs phase. Frequency${band ? ` ${band}` : ""} upward, low at the bottom; phase 0–2, two cycles. ${FvP.length} subbands, ${maskedText(mF)}.` }),
      ]),
      h("figure", { class: "fig-tvp" }, [
        h("div", { class: "frame" }, [canvas("cv-tvp", `Time versus phase heatmap, ${TvP.length} subintegrations by ${TvP[0].length} phase bins, two cycles. Pulse seen in ${Math.round(f.tvp_persistence * 8)} of 8 time blocks. ${mT} masked rows.`, "heat")]),
        phaseEnds(),
        h("figcaption", { text: `Time vs phase. Time upward, first subintegration at the bottom; phase 0–2, two cycles. ${TvP.length} subintegrations, ${maskedText(mT)}.` }),
      ]),
      h("figure", { class: "fig-prof" }, [
        h("div", { class: "line-frame" }, [canvas("cv-prof", `Pulse profile, two cycles: peak near phase ${pp}, width ${pct(f.duty_area32)} of phase above half peak.`, "line")]),
        phaseEnds(),
        h("figcaption", { text: `Pulse profile: mean over frequency, ${FvP[0].length} native phase bins, two cycles. Peak near phase ${pp}.` }),
      ]),
      h("figure", { class: "fig-dm" }, [
        h("div", { class: "line-frame" }, [canvas("cv-dm", dmLabel, "line")]),
        range ? h("div", { class: "axis-ends", "aria-hidden": "true" }, [h("span", { text: range[0].toFixed(1) }), h("span", { text: `${range[1].toFixed(1)} pc cm⁻³` })]) : null,
        h("figcaption", { text: range ? `DM curve: trial DM left to right, ${DMc.length} trials. Dashed line at best DM ${s.bestDm.toFixed(1)} pc cm⁻³.` : `DM curve: trial DM increasing left to right, ${DMc.length} trials.` }),
      ]),
  ]);
  grid._plot = { FvP, TvP, profile, DMc, marker };
  return [
    grid,
    h("p", { class: "plots-note", text: "Drawn like PSC's own plots: low frequency and the first subintegration at the bottom, darker means brighter signal. Display only; the analysis uses the arrays as PSC stores them." }),
  ];
}

// ---------------------------------------------------------------- facts and technical details

function factsBody(id, r) {
  const s = r.summary;
  const fx = (v, d, unit = "") => (v === null || v === undefined ? "—" : `${Number(v).toFixed(d)}${unit}`);
  const rows = [
    ["Plot ID", id, true],
    ["Telescope", s.telescope ?? "—"],
    ["Candidate", s.candidate ?? "—", true],
    ["Period", s.periodMs === null ? "—" : `${s.periodMs.toFixed(s.periodMs < 10 ? 3 : 1)} ms`],
    ["Best DM", fx(s.bestDm, 2, " pc cm⁻³")],
    ["DM searched", s.dmRange ? `${s.dmRange[0].toFixed(1)}–${s.dmRange[1].toFixed(1)} pc cm⁻³` : "—"],
    ["PRESTO sigma", fx(s.sigma, 1)],
    ["Band", s.frequencyMHz ? `${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)} MHz` : "—"],
    ["MJD", fx(s.mjd, 3)],
    ["RA, Dec", s.raDec ? `${s.raDec[0]}, ${minus(s.raDec[1])}` : "—"],
    ["Arrays", `${s.shape.subbands} subbands × ${s.shape.subints} subints × ${s.shape.phaseBins} bins`],
    ["DM trials", String(s.shape.dmTrials)],
    ["Compared with", r.survey ? `${surveyName(r.survey)} training data${r.warnings.some((w) => w.code === "band-unseen") ? " (different observing band)" : ""}` : "no matching training survey"],
  ];
  return [h("dl", { class: "facts" }, rows.flatMap(([k, v, isId]) => [h("dt", { text: k }), h("dd", { class: isId ? "id" : null, translate: isId ? "no" : null, text: v })]))];
}

function techBody(id, r) {
  const d = r.score.details;
  const t = d?.timing ?? {};
  const cache = r.cache ?? {};
  const model = state.data.model;
  const row = (k, v, { codeKey = false, codeVal = false } = {}) => h("tr", {}, [h("th", { scope: "row", class: codeKey ? "code" : null, text: k }), h("td", { class: codeVal ? "code" : null, text: v })]);
  const group = (title, rows) => h("tbody", {}, [h("tr", { class: "group" }, [h("th", { colspan: "2", scope: "colgroup", text: title })]), ...rows]);
  const logits = d?.cnnLogits;
  const stacker = d?.stackerInput;
  return [
    h("table", { class: "tech" }, [
      h("caption", { class: "vh", text: `Technical details for plot ${id}` }),
      group("Model", [
        row("Model", d?.model ?? model.id, { codeVal: true }),
        row("Version", d?.version ?? model.version, { codeVal: true }),
        row("Rollback model", model.rollback, { codeVal: true }),
        row("Feature version", r.featureVersion, { codeVal: true }),
        row("Score", r.score.withheld ? "withheld by the coverage policy" : r.score.available ? (r.score.outOfCoverage ? "computed outside coverage on request" : "computed") : "not available"),
      ]),
      group(
        "CNN",
        logits
          ? [
              row("Logits: known pulsar, RFI, noise", logits.map((v) => signed(v, 3)).join(", ")),
              row("Pulsar log-odds", Number.isFinite(d.cnnLogOdds) ? signed(d.cnnLogOdds, 3) : "—"),
            ]
          : [row("Logits", "not run")],
      ),
      group("Stacker input", stacker ? STACKER_FEATURES.map((name, i) => row(name, signed(stacker[i], 4), { codeKey: true })) : [row("Input vector", "not run")]),
      group("Timing", [
        row("Fetch from PSC", cache.candidate === "hit" ? "reused" : ms(r.timing?.fetchMs)),
        row("Features and indicators", cache.candidate === "hit" ? "reused" : ms(r.timing?.prepareMs)),
        row("CNN input preparation", ms(t.preprocessMs)),
        row("CNN inference", ms(t.inferenceMs)),
        row("Stacker", ms(t.stackerMs)),
        row("Whole analysis", ms(r.timing?.totalMs)),
      ]),
      group("Cache", [
        row("Plot data", cache.candidate === "hit" ? "reused from this panel's memory" : "fetched now"),
        row("Model score", CACHE_TEXT[cache.score] ?? "—"),
        row("Data source", `synthetic fixture ${r.payload.meta?.syn_case ?? ""}`.trim()),
      ]),
    ]),
    h("p", { class: "tech-note", text: "Computed in this browser. Nothing was sent anywhere." }),
  ];
}

// ---------------------------------------------------------------- errors

function renderError(id, error) {
  const msg = error?.message ?? "";
  const retry = h("button", { type: "button", class: "secondary", text: "Try again", on: { click: () => writeHash({ c: id }) } });
  let text;
  let actions;
  if (error?.code === "signed-out") {
    text = "Sign in to PSC in the candidate tab, then try again.";
    actions = [retry];
  } else if (error?.code === "not-found") {
    text = "Check that the plot ID is correct. PSC may also have removed this plot.";
    actions = [retry, h("button", { type: "button", class: "secondary", text: "Edit the plot ID", on: { click: () => focusField(id) } })];
  } else if (/single-pulse|image-only/i.test(msg)) {
    text = "The assistant cannot analyze this plot. Choose another plot from this page, or enter another plot ID.";
    actions = [
      $("chips").hidden ? null : h("button", { type: "button", class: "secondary", text: "Choose another plot", on: { click: focusChips } }),
      h("button", { type: "button", class: "secondary", text: "Enter a plot ID", on: { click: () => focusField() } }),
    ].filter(Boolean);
  } else {
    text = "Try again. If it fails again, reload the PSC page.";
    actions = [retry];
  }
  $("view").replaceChildren(
    identity(id, null),
    h("div", { class: "notice out" }, [icon("out"), h("div", {}, [h("h2", { class: "notice-title", text: `Plot ${id} was not analyzed` }), h("p", { text }), h("div", { class: "actions" }, actions)])]),
  );
}

// ---------------------------------------------------------------- drawing

function drawAll() {
  const r = state.result;
  if (!r) return;
  const small = narrow();

  const strip = $("score-strip");
  if (strip && r.score.interpretation) {
    const width = Math.max(200, Math.floor(strip.clientWidth));
    strip.replaceChildren(scoreStrip({ value: r.score.value, classes: r.score.interpretation.classes, width, short: small, survey: surveyName(r.survey) }));
  }

  for (const host of document.querySelectorAll(".ruler-host")) {
    const width = Math.max(48, Math.floor(host.clientWidth));
    host.replaceChildren(miniRuler({ ...host._ruler, width }));
  }

  const plots = document.querySelector(".plots");
  if (plots?._plot) {
    const { FvP, TvP, profile, DMc, marker } = plots._plot;
    const set = (canvas, aspect) => {
      canvas.dataset.aspect = String(aspect);
      canvas.style.aspectRatio = `1 / ${aspect}`;
    };
    const heatAspect = small ? 0.56 : 0.8;
    const lineAspect = small ? 0.3 : 0.42;
    for (const [id, array] of [["cv-fvp", FvP], ["cv-tvp", TvP]]) {
      const c = $(id);
      set(c, heatAspect);
      heatmap(c, array);
    }
    set($("cv-prof"), lineAspect);
    linePlot($("cv-prof"), profile, { cycles: 2 });
    set($("cv-dm"), lineAspect);
    linePlot($("cv-dm"), DMc, { marker });
  }
}

let lastWidth = 0;
let frame = 0;
const resizeObserver = new ResizeObserver((entries) => {
  const width = Math.round(entries[0].contentRect.width);
  if (width === lastWidth) return;
  lastWidth = width;
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(drawAll);
});

// Keep focused controls clear of the sticky selector.
const stripObserver = new ResizeObserver(() => {
  document.documentElement.style.scrollPaddingTop = `${$("strip").offsetHeight + 8}px`;
});

// ---------------------------------------------------------------- start

async function start() {
  buildControls();
  setStatus("Loading the prototype data…", "wait");
  $("manual").addEventListener("submit", (e) => {
    e.preventDefault();
    const value = $("plot-id").value.trim();
    if (!value) {
      setStatus("Enter a plot ID, for example SYN-1041.", "error");
      $("plot-id").focus();
      return;
    }
    writeHash({ c: value, force: false });
  });
  try {
    state.data = await loadPrototypeData();
  } catch (error) {
    setStatus(`The prototype data did not load: ${error.message}`, "error");
    return;
  }
  buildChips();
  resizeObserver.observe($("view"));
  stripObserver.observe($("strip"));
  for (const query of ["(prefers-color-scheme: dark)", "(forced-colors: active)"]) matchMedia(query).addEventListener("change", drawAll);
  window.addEventListener("hashchange", apply);
  apply();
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
