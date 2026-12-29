// Side panel views (Milestone 7, DESIGN.md §14).
//
// One screen answers "what does this look like, and should I look at it now?": a coloured
// field with the assessment and one graph (lines.js), then the review priority, any
// cautions, and four measurements that open to a comparison. The All details sheet holds
// everything else: the greyscale plots, raw score, held-out reference, model output,
// metadata, coverage, all features, model information, diagnostics and settings.
// The assessment follows the EXP-017 rule exactly (./assess.js); nothing here adds a
// threshold, a probability or a confidence.
//
// Text from PSC metadata only ever reaches the DOM as text nodes (no innerHTML).

import { CLASS_WORDS, assess, plainWord, timeSeen, priorityBand } from "./assess.js";
import { VIEWS, caption, createStage, readout, restShape, viewShape } from "./lines.js";
import { css, dmPlot, halfPeakBins, minus, phaseView, priorityRuler, profileOf } from "./plots.js";
import { CLASSES, mark, ruler } from "./rulers.js";

const $ = (sel, root = document) => root.querySelector(sel);
const SVGNS = "http://www.w3.org/2000/svg";

/** Element builder: h("p.class#id", {attrs}, ...children). Strings become text nodes. */
export function h(spec, attrs = {}, ...children) {
  const [, tag = "div", rest = ""] = /^([a-z0-9]+)?(.*)$/i.exec(spec);
  const node = document.createElement(tag);
  for (const part of rest.match(/[.#][^.#]+/g) ?? []) part[0] === "." ? node.classList.add(part.slice(1)) : (node.id = part.slice(1));
  if (attrs && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) {
    children.unshift(attrs);
    attrs = {};
  }
  for (const [k, v] of Object.entries(attrs ?? {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of children.flat(Infinity)) if (c !== null && c !== undefined && c !== false) node.append(c instanceof Node ? c : String(c));
  return node;
}

const icon = (name, cls = "icon") => {
  const s = document.createElementNS(SVGNS, "svg");
  s.setAttribute("class", cls);
  s.setAttribute("aria-hidden", "true");
  const u = document.createElementNS(SVGNS, "use");
  u.setAttribute("href", `#i-${name}`);
  s.append(u);
  return s;
};

function legendMark(key) {
  const s = document.createElementNS(SVGNS, "svg");
  s.setAttribute("viewBox", "0 0 10 10");
  s.setAttribute("class", "lg-mark");
  s.setAttribute("aria-hidden", "true");
  mark(s, key, 5, 5, 3.5);
  return s;
}

const SURVEY = { ao327: { name: "AO327", site: "Arecibo" }, gbncc: { name: "GBNCC", site: "Green Bank" } };
const fmtPeriod = (ms) => (Number.isFinite(ms) ? (ms >= 1000 ? `${(ms / 1000).toFixed(3)} s` : `${ms.toFixed(ms < 10 ? 3 : ms < 100 ? 2 : 1)} ms`) : "not given");
const fmtDm = (dm) => (Number.isFinite(dm) ? dm.toFixed(1) : "not given");
const fmtNum = (v, d = 2) => (Number.isFinite(v) ? minus(v.toFixed(d)) : "–");
const capital = (t) => t.charAt(0).toUpperCase() + t.slice(1);
/** Usable width inside the details sheet (panel width capped at 560, minus 20 px padding each side). */
const contentWidth = () => Math.min(document.documentElement.clientWidth, 560) - 40;
const band = (s) => (s.frequencyMHz ? `${Math.round(s.frequencyMHz[0])}–${Math.round(s.frequencyMHz[1])} MHz` : "band not given");

// ------------------------------------------------------------------------------- state

/**
 * S.page: what is on screen. One of
 *   {kind: "message", title, text, error, retry}  no result (not a PSC page, no plot, failure)
 *   {kind: "loading", id}
 *   {kind: "result", id, result, assessment, ctx}
 * S.candidates: plot IDs found on the PSC page. S.view: the graph shown, kept between plots.
 */
const S = {
  view: "time",
  page: { kind: "message", title: "Looking for a PSC page", text: "" },
  candidates: [],
  seen: new Map(),
  handlers: {},
  shapes: {},
  stage: null,
  signals: null,
};

/** Wire the static shell (graph, search, details, settings) once. */
export function initPanel(handlers) {
  S.handlers = handlers;
  S.stage = createStage($("#stage"), $("#field"), { onCursor: writeCaption });
  $("#views").prepend(...VIEWS.map((v) => h("button", { type: "button", "data-view": v.key, onclick: () => showGraph(v.key) }, v.label)));
  $("#prev").addEventListener("click", () => step(-1));
  $("#next").addEventListener("click", () => step(1));
  $("#queue-toggle").addEventListener("click", () => toggleQueue());
  $("#queue").addEventListener("keydown", (ev) => ev.key === "Escape" && (toggleQueue(false), $("#queue-toggle").focus()));
  $("#search-toggle").addEventListener("click", () => toggleSearch());
  $("#search").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const id = $("#search-input").value.trim();
    if (!id) return;
    toggleSearch(false);
    S.handlers.analyze?.(id);
  });
  $("#search").addEventListener("keydown", (ev) => ev.key === "Escape" && (toggleSearch(false), $("#search-toggle").focus()));
  $("#details-open").addEventListener("click", () => openDetails());
  $("#details-close").addEventListener("click", () => $("#details").close());
  $("#settings").addEventListener("change", (ev) => ev.target.name === "theme" && S.handlers.theme?.(ev.target.value));
  $("#model-retry").addEventListener("click", async () => {
    $("#settings-note").textContent = "Loading the model…";
    $("#settings-note").textContent = (await S.handlers.reloadModel?.()) ?? "";
  });
  $("#cache-clear").addEventListener("click", () => {
    S.handlers.clearCache?.();
    $("#settings-note").textContent = "Cached plots and scores cleared.";
  });
  let width = document.documentElement.clientWidth;
  new ResizeObserver(() => {
    const now = document.documentElement.clientWidth;
    if (Math.abs(now - width) < 2) return;
    width = now;
    redraw();
  }).observe(document.documentElement);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", redraw);
  renderAll();
}

export function toggleSearch(force) {
  const form = $("#search");
  const open = force ?? form.hidden;
  form.hidden = !open;
  $("#search-toggle").setAttribute("aria-expanded", String(open));
  if (open) $("#search-input").focus();
}

const tell = (text) => {
  $("#status").textContent = text;
};

/** Open the details sheet, optionally at one section (sec-<id>). */
export function openDetails(section = null) {
  const sheet = $("#details");
  for (const i of sheet.querySelectorAll('input[name="theme"]')) i.checked = i.value === (document.documentElement.dataset.theme ?? "system");
  $("#settings-note").textContent = "";
  if (!sheet.open) sheet.showModal();
  sheet.scrollTop = 0;
  const target = section && $(`#sec-${section}`);
  if (target) {
    target.open = true;
    target.scrollIntoView({ block: "start" });
  }
}

/** The plot IDs found on the PSC page ({id, own}). */
export function setCandidates(candidates) {
  S.candidates = candidates;
  renderBar();
}

export function showMessage({ title, text = "", error = false, retry = null }) {
  S.page = { kind: "message", title, text, error, retry };
  tell(text ? `${title}. ${text}` : title);
  renderAll();
}

export function showLoading(id, text) {
  S.page = { kind: "loading", id, text };
  tell(`Loading plot ${id}.`);
  renderAll();
}

/**
 * ctx: {stacker, scoreReference, medians(survey, feature), trainingRanges, model, artifacts,
 *       onComputeAnyway, onRetryModel, diagnostics()}
 */
export function showResult(id, result, ctx) {
  const assessment = assess(result, { stacker: ctx.stacker, medians: ctx.medians, scoreReference: ctx.scoreReference });
  S.page = { kind: "result", id, result, assessment, ctx };
  S.seen.set(id, assessment);
  tell(`Showing plot ${id}: ${assessment.headline}.`);
  renderAll();
  return assessment;
}

/** Re-render the diagnostics section (after cache or model changes), keeping it open or shut. */
export function refreshDiagnostics() {
  const sec = $("#sec-diagnostics");
  if (!sec || S.page.kind !== "result") return;
  const open = sec.open;
  sec.replaceWith(diagnosticsSection(S.page.result, S.page.ctx));
  $("#sec-diagnostics").open = open;
}

function renderAll() {
  S.shapes = {};
  S.stage.clearCursor();
  renderBar();
  renderField();
  renderBody();
  renderDetails();
}

/** Redraw size- and theme-dependent pieces, keeping what is open. */
export function redraw() {
  S.stage?.redraw(fieldColours());
  if (S.page.kind !== "result") return;
  const open = [...document.querySelectorAll("#view-details details.dsec[open]")].map((d) => d.dataset.sec);
  renderDetails(open);
}

// ------------------------------------------------------------------------------- plot bar

const queueNote = (a) => (a.state === "assessed" ? `${CLASS_WORDS[a.modelClass].short}${a.check ? " but check" : ""}, ${a.priority ? `${a.priority.label.toLowerCase()} priority` : "no band"}` : a.state === "inconclusive" ? "inconclusive" : "not assessed");

const currentId = () => (S.page.kind === "result" || S.page.kind === "loading" ? S.page.id : null);

function step(delta) {
  const ids = S.candidates.map((c) => c.id);
  const i = ids.indexOf(currentId());
  S.handlers.analyze?.(ids[i < 0 ? (delta > 0 ? 0 : ids.length - 1) : (i + delta + ids.length) % ids.length]);
}

function renderBar() {
  const id = currentId();
  const ids = S.candidates.map((c) => c.id);
  const i = ids.indexOf(id);
  const several = ids.length > 1 || (ids.length === 1 && id !== null && i < 0);
  $("#prev").hidden = $("#next").hidden = $("#queue-toggle").hidden = !several;
  $("#plot-id").hidden = several;
  $("#plot-id").textContent = id ? `Plot ${id}` : "Pulsar Assistant";
  const toggle = $("#queue-toggle");
  toggle.replaceChildren(id ? `Plot ${id}` : "Plots on this page", h("span.queue-count", i >= 0 ? `${i + 1} of ${ids.length}` : String(ids.length)));
  toggleQueue(false);
  $("#queue").replaceChildren(
    h(
      "ul",
      { "aria-label": "Plots on this page" },
      S.candidates.map((c) => {
        const seen = S.seen.get(c.id);
        return h("li", h("button.queue-item", { type: "button", "aria-current": c.id === id ? "true" : null, onclick: () => S.handlers.analyze?.(c.id) }, h("span", c.id), h("span.queue-note", seen ? queueNote(seen) : c.own ? "this page" : "")));
      }),
    ),
  );
}

function toggleQueue(force) {
  const q = $("#queue");
  const open = force ?? q.hidden;
  q.hidden = !open;
  $("#queue-toggle").setAttribute("aria-expanded", String(open));
  if (open) (q.querySelector("[aria-current]") ?? q.querySelector("button"))?.focus();
}

// ------------------------------------------------------------------------------- field

const HEADLINES = { known_pulsar: "Pulsar-like", rfi: "Interference-like", noise: "Noise-like" };

/** The field's colour: the model's class when assessed and not contradicted, neutral for everything else. */
const fieldKind = () => (S.page.kind === "result" && S.page.assessment.state === "assessed" && !S.page.assessment.check ? S.page.assessment.modelClass : "none");
const fieldColours = () => ({ field: css(`--field-${fieldKind()}`), ink: css(fieldKind() === "none" ? "--field-none-ink" : "--field-ink") });

function renderField() {
  const p = S.page;
  const a = p.assessment;
  const text = {
    loading: () => [`Reading plot ${p.id}`, p.text ?? "Fetching it from PSC, then analyzing it in this browser."],
    message: () => [p.title, p.text],
    result: () => [
      a.state === "assessed" ? `${HEADLINES[a.modelClass]}${a.check ? ", but check" : ""}` : a.headline,
      a.state === "assessed" ? (a.check ?? a.why) : a.state === "inconclusive" ? (a.check ?? a.inconclusiveBecause[0]) : p.result.score.withheld ? "The model never trained on plots like this one, so judge it from the graphs." : a.why,
    ],
  }[p.kind]();
  $("#headline").textContent = text[0];
  $("#line").textContent = text[1] ?? "";
  $("#field").dataset.kind = fieldKind();
  $("#field").setAttribute("aria-busy", String(p.kind === "loading"));
  showGraph(S.view);
}

const shapeOf = (view) => (S.shapes[view] ??= viewShape(S.page.result.payload, S.page.result.summary, view));

/** Show one graph; the lines flow from what is on screen to the new view. */
export function showGraph(view) {
  S.view = VIEWS.some((v) => v.key === view) ? view : "time";
  const ready = S.page.kind === "result";
  const canvas = $("#stage");
  $("#views").hidden = !ready;
  $("#views .ink").style.transform = `translateX(${100 * VIEWS.findIndex((v) => v.key === S.view)}%)`;
  for (const b of document.querySelectorAll("#views button")) b.setAttribute("aria-pressed", String(b.dataset.view === S.view));
  canvas.tabIndex = ready ? 0 : -1;
  if (ready) canvas.setAttribute("aria-label", graphLabel(S.view));
  else canvas.setAttribute("aria-label", "No plot yet");
  S.stage.show(ready ? shapeOf(S.view) : restShape(), fieldColours());
  writeCaption(null);
}

function writeCaption(at) {
  const el = $("#caption");
  if (S.page.kind !== "result") el.textContent = "";
  else el.textContent = readout(shapeOf(S.view), at) ?? caption(shapeOf(S.view), S.page.result.summary);
}

function graphLabel(view) {
  const r = S.page.result;
  const shape = shapeOf(view);
  if (view === "profile") return profileLabel(r);
  if (view === "dm") return `DM curve over ${shape.range[0]}–${shape.range[1]} pc cm⁻³: peak at DM ${shape.peakDm.toFixed(1)}; best DM ${fmtDm(r.summary.bestDm)}.`;
  if (view === "time") return `Time against phase, two turns: ${shape.count} slices, ${shape.masked} masked; steadiness over time ${fmtNum(r.features.tvp_coherence)}.`;
  return `Frequency against phase, two turns: ${shape.count} channels over ${band(r.summary)}, ${shape.masked} masked; steadiness across the band ${fmtNum(r.features.fvp_coherence)}.`;
}

// ------------------------------------------------------------------------------- body

function renderBody() {
  const p = S.page;
  const body = $("#body");
  if (p.kind === "loading") return body.replaceChildren();
  if (p.kind === "message") {
    return body.replaceChildren(
      h("div.actions.pad", p.retry ? h("button.btn", { type: "button", onclick: p.retry }, "Try again") : null, h("button.btn", { type: "button", onclick: () => toggleSearch(true) }, "Find a plot ID")),
    );
  }
  const { result: r, assessment: a, ctx } = p;
  body.replaceChildren(h("section.pad", { "aria-labelledby": "priority-h" }, priorityBlock(r, a, ctx), cautionList(a)), measurementsBlock(a));
}

function priorityBlock(r, a, ctx) {
  const score = r.score;
  const head = (label) => h("div.priority-head", h("h2#priority-h", "Review priority"), h("strong", label));
  if (!score.available) {
    return [
      head("None"),
      score.withheld
        ? ctx.onComputeAnyway && h("div.actions", h("button.btn", { type: "button", onclick: (e) => ((e.currentTarget.disabled = true), (e.currentTarget.textContent = "Computing…"), ctx.onComputeAnyway()) }, "Compute score anyway"))
        : ctx.onRetryModel && h("div.actions", h("button.btn", { type: "button", onclick: (e) => ((e.currentTarget.disabled = true), ctx.onRetryModel()) }, "Retry loading the model")),
    ];
  }
  // For an out-of-coverage score the band rule does not apply; the scale is still drawn, dashed.
  const p = a.priority ?? priorityBand(score.value, ctx.scoreReference, r.survey);
  if (!p) return [head("None"), h("p.hint", `No held-out reference for ${r.summary.telescope ?? "this telescope"} in this build.`)];
  return [head(a.priority ? p.label : "No band"), priorityScale(p, !a.priority), a.priority ? null : h("p.hint", "Computed outside the training data, so no band is given.")];
}

/** The candidate against the range of each held-out group. Every example is in All details. */
function priorityScale(p, struck) {
  const lo = Math.min(p.other.min, p.pulsar.min, p.value);
  const hi = Math.max(p.other.max, p.pulsar.max, p.value);
  const at = (v) => 1 + (98 * (v - lo)) / (hi - lo || 1);
  const overlap = p.other.max >= p.pulsar.min;
  const range = (cls, g) => h(`span.range.${cls}`, { style: `left:${at(g.min)}%;width:${Math.max(2, at(g.max) - at(g.min))}%` });
  return h(
    `div.scale${overlap ? ".is-split" : ""}`,
    h("div.track", { role: "img", "aria-label": `${struck ? "Computed outside the training coverage, so no band." : p.text} Compared with ${p.pulsar.units} known-pulsar sources and ${p.other.units} RFI nights and noise observations.` }, range("is-other", p.other), range("is-pulsar", p.pulsar), h(`span.pin${struck ? ".is-struck" : ""}`, { style: `left:${at(p.value)}%` })),
    h("div.scale-names", { "aria-hidden": "true" }, h("span", "Interference, noise"), h("span", "Known pulsars")),
  );
}

/** A caution in a few words; the full sentence opens underneath. */
function shortCaution(c, f, s) {
  if (c.code.startsWith("counter-")) return `${c.text.split(" usually points")[0]}: priority may be too ${/too high/.test(c.text) ? "high" : "low"}`;
  return {
    "band-unseen": () => `${band(s)} was not in the training data`,
    "telescope-unseen": () => `${s.telescope} was not in the training data`,
    "telescope-unknown": () => "The telescope is not stated",
    "shape-unseen": () => "This plot's array size was not in training",
    "period-unseen": () => `Period ${fmtPeriod(s.periodMs)} is outside the training pulsars`,
    intermittent: () => `Seen in ${timeSeen(S.page.result)}: priority may be too high`,
    "dm-zero": () => `DM peaks at zero${S.page.assessment.priority ? ": priority may be too high" : ""}`,
    "dm-edge": () => "DM graph peaks at the lowest DM tried",
    "dm-clear": () => "Clear DM peak: priority may be too low",
    narrowband: () => `Seen in ${Math.round(f.fvp_coverage * 8)} of 8 bands: priority may be too high`,
  }[c.code]?.();
}

function cautionList(a) {
  if (!a.cautions.length) return null;
  const { features, summary } = S.page.result;
  return h(
    "div.cautions",
    a.cautions.map((c) => {
      const short = shortCaution(c, features, summary);
      const cls = c.level === "major" ? ".is-out" : "";
      const mark = icon(c.level === "major" ? "out" : "caution");
      return short ? h(`details.caution${cls}`, h("summary", mark, h("span", short)), h("p", c.text)) : h(`p.caution${cls}`, mark, h("span", c.text));
    }),
  );
}

const PLAIN_LABELS = { "pulse-width": "Pulse width", "profile-snr": "Signal strength", "frequency-coherence": "Across the band", "time-persistence": "Over time" };

function measurementsBlock(a) {
  // Outside the trained band the medians may not apply, so no word and no comparison.
  const unseen = a.cautions.some((c) => c.level === "major");
  return h(
    "section.measures",
    { "aria-label": "Measurements" },
    a.measurements.map((m, i) => {
      const compare = m.medians && !unseen;
      const id = `m-${m.id}`;
      const toggle = h("button.m-row", { type: "button", "aria-expanded": "false", "aria-controls": id }, h("span", PLAIN_LABELS[m.id]), h("strong", compare ? plainWord(m) : null), h("span.m-num", m.display));
      const share = (v) => Math.max(0, Math.min(100, (100 * (m.log ? 10 ** v - 1 : v)) / top));
      const values = [m.value, ...(compare ? [m.medians.known_pulsar, m.medians.rfi, m.medians.noise] : [])];
      const top = Math.max(m.log ? 0 : m.domain[1] === 1 && m.id !== "pulse-width" ? 1 : 0, ...values.map((v) => (m.log ? 10 ** v - 1 : v))) || 1;
      const bar = (name, v, cls) => h(`div.m-bar.${cls}`, h("span", name), h("span.m-track", { "aria-hidden": "true" }, h("span", { style: `width:${share(v)}%` })), h("span.m-num", m.fmt(v)));
      const fold = h(
        "div.fold",
        { id },
        h(
          "div",
          h(
            "div.m-bars",
            bar("This plot", m.value, "is-this"),
            compare ? [bar("Typical pulsar", m.medians.known_pulsar, "is-pulsar"), bar("Interference", m.medians.rfi, "is-other"), bar("Noise", m.medians.noise, "is-noise")] : h("p.hint", m.medians ? "This band was not in training, so there is no fair comparison." : "There is no training data from this telescope to compare with."),
          ),
        ),
      );
      toggle.addEventListener("click", () => {
        const open = toggle.getAttribute("aria-expanded") !== "true";
        for (const b of document.querySelectorAll(".m-row")) if (b !== toggle) b.setAttribute("aria-expanded", "false");
        toggle.setAttribute("aria-expanded", String(open));
      });
      return h("div", { "data-i": i }, toggle, fold);
    }),
  );
}

function profileLabel(r) {
  const profile = profileOf(r.payload);
  const n = profile.length;
  const peak = profile.reduce((b, v, i) => (v > profile[b] ? i : b), 0);
  const half = halfPeakBins(profile).filter(Boolean).length;
  return `Pulse profile, two cycles: peak near phase ${((peak + 0.5) / n).toFixed(2)}, ${half} of ${n} bins at or above half the peak.`;
}


// ------------------------------------------------------------------------------- greyscale plots

/** The greyscale plots, drawn when their section is first opened (a canvas needs its width). */
function plotsSection() {
  const sec = section("plots", "Greyscale plots", null);
  sec.addEventListener("toggle", () => sec.open && !S.signals && drawSignals(sec.querySelector(".dbody")));
  return sec;
}

function drawSignals(view) {
  const { result: r } = S.page;
  const s = r.summary;
  const figs = { profile: h("canvas.plot", { role: "img" }), fvp: h("canvas.plot", { role: "img" }), tvp: h("canvas.plot", { role: "img" }) };
  const readout = h("p.readout", { "aria-live": "off" });
  const dmCanvas = h("canvas.plot", { role: "img" });
  const dmReadout = h("p.readout");
  const presetBtn = (key, text) => h("button.seg", { type: "button", "data-preset": key, "aria-pressed": key === "two" ? "true" : "false", onclick: () => applyPreset(key) }, text);
  const sizeBtn = h("button.btn.btn-small", { type: "button", "aria-pressed": "false", onclick: (e) => setLarge(e.currentTarget) }, "Larger plots");

  view.replaceChildren(
    h(
      "section.phase",
      { "aria-labelledby": "phase-h" },
      h("h4#phase-h", "Pulse phase"),
      h("div.toolbar", h("div.segs", { role: "group", "aria-label": "Phase range" }, presetBtn("two", "2 cycles"), presetBtn("one", "1 cycle"), presetBtn("pulse", "Pulse")), sizeBtn),
      readout,
      h("figure", figs.profile, h("figcaption#cap-profile")),
      h("figure", figs.fvp, h("figcaption#cap-fvp")),
      h("figure", figs.tvp, h("figcaption#cap-tvp")),
      h("p.hint.kbd", "The three plots share one phase axis. Drag across any of them to zoom; double-click to reset. With a plot focused: arrow keys move the cursor, + and − zoom."),
    ),
    h("section.dm", { "aria-labelledby": "dm-h" }, h("h4#dm-h", "DM curve"), dmReadout, h("figure", dmCanvas, h("figcaption#cap-dm"))),
  );

  const pv = phaseView({ payload: r.payload, summary: s, figures: figs, readout, onChange: syncPresets });
  S.signals = { pv, dm: null };
  const info = pv.info();
  const fr = s.frequencyMHz ? `${Math.round(s.frequencyMHz[0])}–${Math.round(s.frequencyMHz[1])} MHz` : "frequency";
  figs.profile.setAttribute("aria-label", profileLabel(r));
  figs.fvp.setAttribute("aria-label", `Frequency against phase: ${info.fvpRows} channels over ${fr}, ${info.fvpMasked} masked; consistency across frequency ${fmtNum(r.features.fvp_coherence)}.`);
  figs.tvp.setAttribute("aria-label", `Time against phase: ${info.tvpRows} subintegrations, ${info.tvpMasked} blank; persistence over time ${fmtNum(r.features.tvp_coherence)}.`);
  $("#cap-profile").replaceChildren(h("span.swatch.sw-half", { "aria-hidden": "true" }), `Profile summed over frequency. Shaded: ${info.halfBins} of ${info.bins} bins at or above half the peak (${((100 * info.halfBins) / info.bins).toFixed(1)}% of phase, native resolution).`);
  $("#cap-fvp").replaceChildren(`Frequency against phase, ${fr} (lowest at the bottom), ${info.fvpRows} channels. `, info.fvpMasked ? h("span", h("span.swatch.sw-masked", { "aria-hidden": "true" }), `${info.fvpMasked} masked channels tinted.`) : "No masked channels.");
  $("#cap-tvp").replaceChildren(`Time against phase: subintegration 1 at the bottom, ${info.tvpRows} in all. `, info.tvpMasked ? h("span", h("span.swatch.sw-masked", { "aria-hidden": "true" }), `${info.tvpMasked} blank tinted.`) : "None blank.");
  const dm = dmPlot(dmCanvas, r.payload, s, dmReadout);
  S.signals.dm = dm;
  dmCanvas.setAttribute("aria-label", `DM curve over ${dm.range[0]}–${dm.range[1]} pc cm⁻³, ${dm.trials} trials; peak at DM ${dm.peakDm.toFixed(1)}; best DM ${fmtDm(s.bestDm)}.`);
  $("#cap-dm").textContent = `Trial DM ${dm.range[0]}–${dm.range[1]} pc cm⁻³ (${dm.trials} trials). Dashed: PSC's best DM.`;
  pv.redraw();

  function applyPreset(key) {
    pv.presets[key]();
    for (const b of view.querySelectorAll("[data-preset]")) b.setAttribute("aria-pressed", String(b.dataset.preset === key));
  }
  function syncPresets(st) {
    const full = st.lo === 0 && st.hi === 2;
    if (!full) for (const b of view.querySelectorAll("[data-preset]")) if (b.dataset.preset === "two") b.setAttribute("aria-pressed", "false");
  }
  function setLarge(btn) {
    const on = btn.getAttribute("aria-pressed") !== "true";
    btn.setAttribute("aria-pressed", String(on));
    pv.setLarge(on);
  }
}

function measuresSection(r, a, ctx) {
  const unseen = a.cautions.some((c) => c.level === "major");
  return section(
    "measures",
    "How each measurement works",
    null,
    h("p.legend", h("span.lg", `${SURVEY[r.survey]?.name ?? "No"} training medians:`), h("span.lg", legendMark("known_pulsar"), "known pulsars"), h("span.lg", legendMark("rfi"), "RFI"), h("span.lg", legendMark("noise"), "noise")),
    unseen ? h("p.hint", "Training did not include this band, so the medians may not apply.") : null,
    signalMeasurements(r, a, ctx),
  );
}

function signalMeasurements(r, a, ctx) {
  const med = (f) => (r.survey ? ctx.medians(r.survey, f) : null);
  const ind = Object.fromEntries(r.indicators.map((i) => [i.id, i]));
  const rows = [
    ...a.measurements.map((m) => ({ id: m.id, label: m.label, display: m.display, relation: m.relation, feature: m.feature, domain: m.domain, fmt: m.fmt, log: m.log, ind: ind[m.id] })),
    { id: "frequency-coverage", label: "Frequency coverage", display: `${Math.round(r.features.fvp_coverage * 8)} of 8 bands`, feature: "fvp_coverage", domain: [0, 1], fmt: (v) => `${Math.round(v * 8)}/8`, relation: "frequency bands where the pulse lines up with the rest" },
    { id: "time-coverage", label: "Time coverage", display: `${Math.round(r.features.tvp_persistence * 8)} of 8 blocks`, feature: "tvp_persistence", domain: [0, 1], fmt: (v) => `${Math.round(v * 8)}/8`, relation: "time blocks where the pulse lines up with the rest" },
    { id: "dm-curve", label: "DM curve peak", display: `${Math.round(100 * r.features.dmc_peak_fraction)}%`, feature: "dmc_peak_fraction", domain: [0, 1], fmt: (v) => `${Math.round(100 * v)}%`, relation: "position of the curve's peak in the searched DM range", ind: ind["dm-curve"], unvalidated: true },
  ];
  return h(
    "div.mlist",
    rows.map((m) => {
      const ref = med(m.feature);
      const value = r.features[m.feature];
      const svg = ref
        ? ruler({
            value,
            refs: ref,
            domain: m.domain,
            label: `${m.label} ${m.display}; training medians: known pulsars ${m.fmt(ref.known_pulsar)}, RFI ${m.fmt(ref.rfi)}, noise ${m.fmt(ref.noise)}.`,
            format: (v) => (m.log && v > m.domain[0] ? `${m.fmt(v)} (log)` : m.fmt(v)),
            width: contentWidth() - 18,
          })
        : null;
      return h(
        "details.mrow",
        h("summary", h("span.m-name", m.label, m.unvalidated ? h("span.tag", " not validated") : null), h("span.m-value", m.display)),
        h(
          "div.mbody",
          svg,
          ref ? h("p.small", `Training medians: known pulsars ${m.fmt(ref.known_pulsar)}, RFI ${m.fmt(ref.rfi)}, noise ${m.fmt(ref.noise)}.`) : h("p.small", "No training reference for this telescope."),
          h("p.small", m.ind?.detail ? (m.ind.detail.startsWith("of ") ? `${m.display} ${m.ind.detail}.` : `${capital(m.ind.detail)}.`) : `${capital(m.relation)}.`),
          m.ind?.help ? h("p.small.ink2", m.ind.help) : null,
          m.ind?.caution ? h("p.small.caution-text", icon("caution"), m.ind.caution) : null,
        ),
      );
    }),
  );
}

// ------------------------------------------------------------------------------- details

function section(id, title, peek, ...body) {
  return h("details.dsec", { id: `sec-${id}`, "data-sec": id }, h("summary", h("h3", title), peek ? h("span.peek", peek) : null), h("div.dbody", ...body));
}

function renderDetails(keepOpen = []) {
  const view = $("#view-details");
  S.signals = null;
  if (S.page.kind !== "result") {
    $("#details-title").textContent = "Pulsar Assistant";
    return view.replaceChildren(modelSection(null));
  }
  const { result: r, assessment: a, ctx, id } = S.page;
  const s = r.summary;
  $("#details-title").textContent = `Plot ${id}`;
  const facts = [
    ["Survey", SURVEY[r.survey] ? `${SURVEY[r.survey].name}, ${SURVEY[r.survey].site}` : `${s.telescope ?? "Unknown telescope"}, ${band(s)}`],
    ["Period", fmtPeriod(s.periodMs)],
    ["Dispersion (DM)", `${fmtDm(s.bestDm)} pc cm⁻³`],
    ["Raw score", r.score.available ? fmtNum(r.score.value, 1) : "none"],
  ];
  view.replaceChildren(
    h("dl.vitals", facts.map(([k, v]) => h("div", h("dt", k), h("dd", v)))),
    ...[scoreSection(r, a, ctx), plotsSection(), measuresSection(r, a, ctx), outputSection(r, a), metadataSection(r, id), coverageSection(r, ctx), featureSection(r, ctx), modelSection(ctx), diagnosticsSection(r, ctx)],
  );
  for (const key of keepOpen) if ($(`#sec-${key}`)) $(`#sec-${key}`).open = true;
}

function scoreSection(r, a, ctx) {
  const sc = r.score;
  if (!sc.available) return section("score", "Score and held-out reference", "no score", h("p", sc.withheld ? "Withheld: the candidate is outside the training coverage. Use “Compute score anyway” on the main screen to see it, struck through." : sc.reason));
  const p = a.priority ?? priorityBand(sc.value, ctx.scoreReference, r.survey);
  const sv = SURVEY[r.survey]?.name ?? r.survey;
  return section(
    "score",
    "Score and held-out reference",
    `raw ${fmtNum(sc.value, 1)}`,
    h(`p.readout-num${sc.outOfCoverage ? ".is-struck" : ""}`, fmtNum(sc.value, 1)),
    sc.notes?.[0] ? h("p.small", sc.notes[0]) : null,
    sc.outOfCoverage ? h("p.small.caution-text", icon("caution"), "Computed outside the training coverage on request; not comparable with the reference.") : null,
    p
      ? h(
          "div.ref",
          priorityRuler({ value: sc.value, priority: p, struck: !a.priority, numeric: true, width: contentWidth() - 18, label: `Held-out ${sv} reference with numeric axis; candidate at ${fmtNum(sc.value, 1)}.` }),
          h("ul.small", (sc.interpretation?.classes ?? []).map((c) => h("li", c.text))),
        )
      : h("p.small", "No held-out reference is installed for this model and survey."),
    h("h4", "How the priority band is set"),
    h(
      "ul.small",
      h("li", h("strong", "Higher: "), "above every held-out RFI night and noise observation, and at or above the lowest held-out known pulsar."),
      h("li", h("strong", "Lower: "), "below every held-out known pulsar, and at or below the highest RFI or noise example."),
      h("li", h("strong", "Unclear: "), "anything between, where the held-out groups overlap or leave a gap."),
    ),
    h("p.small.ink2", `The bands come only from the held-out examples of the candidate's survey (one value per source, RFI night or noise observation). No cut-off was tuned. ${sc.notes?.[1] ?? ""}`),
    sc.interpretation?.caveat ? h("p.small.ink2", sc.interpretation.caveat) : null,
  );
}

const INPUT_NAMES = {
  cnn_pulsar_log_odds: "Image pattern (CNN)",
  duty_native: "Duty cycle, native",
  duty_area32: "Duty cycle, 32 bins",
  profile_snr: "Profile S/N",
  fvp_coherence: "Frequency consistency",
  fvp_coverage: "Frequency coverage",
  tvp_coherence: "Time persistence",
  tvp_persistence: "Time coverage",
  survey_gbncc: "Survey (GBNCC)",
  dm_shape: "DM graph",
};

function outputSection(r, a) {
  const sc = r.score;
  if (!sc.available) return section("output", "Model output", "none", h("p.small", "No model output for this candidate."));
  const e = a.explanation;
  const logits = e?.logits ?? sc.details?.stackerLogits;
  const names = ["known_pulsar", "rfi", "noise"];
  const top = logits ? names[logits.indexOf(Math.max(...logits))] : null;
  const rival = e ? e.rival : null;
  return section(
    "output",
    "Model output and explanation",
    top ? `most similar: ${CLASS_WORDS[top].noun}` : null,
    logits
      ? h(
          "table.kv",
          h("caption.small", "Stacker class scores (log scale; only differences matter, not probabilities)"),
          h("tbody", names.map((c, i) => h("tr", { class: c === top ? "is-top" : null }, h("th", { scope: "row" }, legendMark(c), " ", CLASSES[i].name), h("td", fmtNum(logits[i]))))),
        )
      : null,
    a.inconclusiveBecause.map((t) => h("p.small", t)),
    e ? decomposition(e) : null,
    e ? againstNote(e, a) : h("p.small.ink2", "The per-input explanation needs the model's stacker, which this build did not expose."),
    h(
      "table.kv",
      h("caption.small", sc.details?.cnnLogits?.length > 3 ? "CNN (image part): average of 5 networks, each limited to ±10" : "CNN (image part)"),
      h(
        "tbody",
        h("tr", h("th", { scope: "row" }, "Pulsar log-odds"), h("td", fmtNum(sc.details?.cnnLogOdds))),
        sc.details?.cnnLogits?.length > 3 ? null : h("tr", h("th", { scope: "row" }, "Raw outputs (pulsar, RFI, noise)"), h("td", (sc.details?.cnnLogits ?? []).map((v) => fmtNum(v)).join(", "))),
      ),
    ),
    rival ? h("p.small.ink2", `The bars split “pulsar minus ${CLASS_WORDS[rival].noun}” exactly. The priority score (${fmtNum(sc.value, 2)}) is log P(pulsar) minus log P(RFI or noise), so it also counts the weaker class and is never larger than that difference.`) : null,
  );
}

/** Why the model counts steadiness against a candidate: the training medians, side by side. */
function againstNote(e, a) {
  const steady = { fvp_coherence: "frequency-coherence", tvp_coherence: "time-persistence" };
  const notes = a.reasons
    .filter((r) => r.counterPhysical && !r.raises && steady[r.input])
    .map((r) => {
      const m = a.measurements.find((x) => x.id === steady[r.input]);
      const ref = m.medians;
      if (!ref || !Number.isFinite(ref[e.rival]) || !Number.isFinite(ref.known_pulsar)) return null;
      return `${INPUT_NAMES[r.input]} lowers this score although pulsars are normally steady. In training the typical value was ${m.fmt(ref.known_pulsar)} for known pulsars and ${m.fmt(ref[e.rival])} for ${CLASS_WORDS[e.rival].noun}. The weight is what the model learned from all its inputs together; it does not mean that steadiness argues against a pulsar.`;
    })
    .filter(Boolean);
  return notes.length ? notes.map((t) => h("p.small", t)) : null;
}

function decomposition(e) {
  const max = Math.max(...e.terms.map((t) => Math.abs(t.term)), 1e-9);
  const rows = [...e.terms].sort((a, b) => Math.abs(b.term) - Math.abs(a.term));
  const total = e.terms.reduce((s, t) => s + t.term, 0) + e.intercept;
  const rivalColor = e.rival === "rfi" ? "var(--class-rfi)" : "var(--class-noise)";
  return h(
    "figure.decomp",
    h("figcaption.small", `What moves the pulsar class score against ${CLASS_WORDS[e.rival].noun}. Right raises priority, left lowers it.`),
    h(
      "ul",
      rows.map((t) =>
        h(
          "li",
          h("span.d-name", t.label ?? INPUT_NAMES[t.input] ?? t.input),
          h("span.d-track", { "aria-hidden": "true" }, h(`span.d-bar.${t.term >= 0 ? "is-pos" : "is-neg"}`, { style: `--w:${(50 * Math.abs(t.term)) / max}%;--c:${t.term >= 0 ? "var(--class-pulsar)" : rivalColor}` })),
          h("span.d-val", minus(t.term >= 0 ? `+${t.term.toFixed(2)}` : t.term.toFixed(2))),
        ),
      ),
      h("li.d-total", h("span.d-name", "Baseline (intercepts)"), h("span.d-track"), h("span.d-val", minus(e.intercept >= 0 ? `+${e.intercept.toFixed(2)}` : e.intercept.toFixed(2)))),
      h("li.d-total", h("span.d-name", h("strong", `Pulsar minus ${CLASS_WORDS[e.rival].noun}`)), h("span.d-track"), h("span.d-val", h("strong", fmtNum(total)))),
    ),
  );
}

function metadataSection(r, id) {
  const s = r.summary;
  const rows = [
    ["Plot ID", h("span.mono", id)],
    ["Candidate", h("span.mono", s.candidate ?? "–")],
    ["Telescope", s.telescope ?? "–"],
    ["Band", band(s)],
    ["RA, Dec", s.raDec ? `${s.raDec[0]}, ${minus(s.raDec[1])}` : "–"],
    ["MJD", Number.isFinite(s.mjd) ? s.mjd.toFixed(3) : "–"],
    ["Period", fmtPeriod(s.periodMs)],
    ["Best DM", `${fmtDm(s.bestDm)} pc cm⁻³`],
    ["DM searched", s.dmRange ? `${s.dmRange[0]}–${s.dmRange[1]} pc cm⁻³` : "–"],
    ["Sigma (PSC)", s.sigma ?? "–"],
    ["Arrays", `FvP ${s.shape.subbands} × ${s.shape.phaseBins}, TvP ${s.shape.subints} × ${s.shape.phaseBins}, DM curve ${s.shape.dmTrials ?? "–"}`],
  ];
  return section("metadata", "Candidate metadata", null, h("dl.facts", rows.map(([k, v]) => h("div", h("dt", k), h("dd", v)))));
}

function coverageSection(r, ctx) {
  const t = r.survey ? ctx.trainingRanges?.[r.survey] : null;
  const warn = [...r.policy.majors.map((w) => ({ ...w, level: "major" })), ...r.policy.minors.map((w) => ({ ...w, level: "minor" })), ...(r.score.minorWarnings ?? []).map((w) => ({ ...w, level: "minor" }))].filter((w, i, all) => all.findIndex((x) => x.code === w.code) === i);
  return section(
    "coverage",
    "Coverage",
    warn.length ? `${warn.length} ${warn.length === 1 ? "warning" : "warnings"}` : "within training",
    warn.length ? h("ul.small", warn.map((w) => h("li", h("strong", w.level === "major" ? "Major: " : "Minor: "), w.message))) : h("p.small", "Telescope, band, period and array shape are all within the training data."),
    t
      ? h(
          "dl.facts",
          h("div", h("dt", "Training survey"), h("dd", `${SURVEY[r.survey].name}${t.telescopes ? ` (${t.telescopes.join(", ")})` : ""}${t.rows ? `, ${t.rows} rows` : ""}`)),
          t.frequency_mhz ? h("div", h("dt", "Training band"), h("dd", `${t.frequency_mhz[0]}–${t.frequency_mhz[1]} MHz`)) : null,
          t.pulsar_period_ms ? h("div", h("dt", "Training pulsar periods"), h("dd", `${t.pulsar_period_ms[0]}–${t.pulsar_period_ms[1]} ms`)) : null,
        )
      : h("p.small", "This telescope is not in the training data."),
    h("p.small.ink2", "Major warnings withhold the score. Minor warnings keep it, with the warning shown on the main screen."),
  );
}

function featureSection(r, ctx) {
  const m = (f) => (r.survey ? ctx.medians(r.survey, f) : null);
  const feats = Object.keys(r.features);
  return section(
    "features",
    "All measured features",
    `${feats.length} features`,
    h(
      "div.table-scroll",
      { tabindex: "0", role: "region", "aria-label": "All measured features" },
      h(
        "table.grid",
        h("caption.small", `Values for this candidate and training medians (${SURVEY[r.survey]?.name ?? "none"}), in stored units.`),
        h("thead", h("tr", h("th", { scope: "col" }, "Feature"), h("th", { scope: "col" }, "Value"), h("th", { scope: "col" }, "Pulsar"), h("th", { scope: "col" }, "RFI"), h("th", { scope: "col" }, "Noise"))),
        h(
          "tbody",
          feats.map((f) => {
            const ref = m(f);
            return h("tr", h("th", { scope: "row" }, h("span.mono", f)), h("td", fmtNum(r.features[f], 3)), h("td", fmtNum(ref?.known_pulsar, 3)), h("td", fmtNum(ref?.rfi, 3)), h("td", fmtNum(ref?.noise, 3)));
          }),
        ),
      ),
    ),
  );
}

/** What the panel says about the loaded model. The older two share one description. */
const RETRAINED = {
  structure: "Five CNNs on the frequency and time plots, plus a three-class logistic stacker over their average, 14 plot measurements and 8 describing the shape of the DM graph. It is never given the DM or the period on their own.",
  limits: [
    "Tested on 592 AO327 and GBNCC plots it had never seen (EXP-018). It was not clearly better than the previous model under the rule set beforehand.",
    "Only 8 of those plots were Green Bank pulsars. It ranked 6 Higher and 2 Lower; those 2 are weak catalogue matches with no pulse visible by eye.",
    "It ranked 12 of 133 new Green Bank interference and noise plots Higher. Most peak at zero DM, which the panel points out.",
    "Injection tests found bursty signals ranked above steady ones.",
    "Scores are uncalibrated log-odds.",
  ],
  selection: "Deployed by the owner's decision on 2026-12-29, with hybrid_area_rownorm_v1 kept as rollback. The assessment rule is EXP-017.",
};
const EARLIER = {
  structure: "A CNN on the frequency and time plots, plus a three-class logistic stacker over the CNN output, seven plot measurements and a survey flag.",
  limits: [
    "Evaluated only on reused AO327 and GBNCC data; not yet confirmed on new PSC data.",
    "Training noise comes from one night per survey, so “noise-like” versus “interference-like” rests on thin evidence.",
    "Training RFI was partly selected by low DM.",
    "Injection tests found bursty and some narrowband signals ranked above steady broadband pulses.",
    "Scores are uncalibrated log-odds from one frozen model pair.",
  ],
  selection: "EXP-016 chose hybrid_area_rownorm_v1 over hybrid_E2. The assessment rule is EXP-017.",
};

function modelSection(ctx) {
  const m = ctx?.model ?? {};
  const about = !m.id || m.id === "hybrid_dm_v2" ? RETRAINED : EARLIER;
  return section(
    "model",
    "Model information",
    m.id ?? (m.status === "loading" ? "loading" : null),
    h("p", h("strong", "Research preview. "), "The assistant helps you choose where to look first. It never grades, hides or rejects a candidate, and its score is not a probability."),
    h(
      "dl.facts",
      h("div", h("dt", "Model"), h("dd", m.id ? h("span.mono", m.id) : (m.status ?? "–"), m.id ? (m.isRollback ? " (rollback)" : " (deployed)") : null)),
      m.version ? h("div", h("dt", "Version"), h("dd", h("span.mono", m.version))) : null,
      m.error ? h("div", h("dt", "Load error"), h("dd", m.error)) : null,
      h("div", h("dt", "Structure"), h("dd", about.structure)),
      h("div", h("dt", "Trained on"), h("dd", "Labeled AO327 (Arecibo) and GBNCC (Green Bank) candidates.")),
    ),
    h("h4", "What the panel says, and how"),
    h(
      "ul.small",
      h("li", h("strong", "Assessment: "), "the stacker's most similar class (known pulsar, RFI or noise). It is inconclusive when the plot measurements point elsewhere, when the class and the priority band disagree, or when the score was computed outside coverage."),
      h("li", h("strong", "Review priority: "), "where the score falls among held-out examples of the same survey (Higher, Unclear or Lower)."),
      h("li", h("strong", "Why: "), "the two largest terms in an exact split of the stacker's pulsar-versus-rival score."),
      h("li", h("strong", "Measurements: "), "described relative to training medians, never as a class on their own."),
    ),
    h("h4", "Known limits"),
    h(
      "ul.small",
      about.limits.map((t) => h("li", t)),
    ),
    h("p.small.ink2", about.selection),
  );
}

const ms = (v) => (Number.isFinite(v) ? `${v.toFixed(1)} ms` : "–");
const msText = (d) => (d ? `${d.median.toFixed(1)} ms median · ${d.p95.toFixed(1)} ms p95 (n=${d.n})` : "–");
const mb = (bytes) => `${(bytes / 2 ** 20).toFixed(1)} MB`;

function diagnosticsSection(r, ctx) {
  const t = r.timing ?? {};
  const d = r.score.details?.timing ?? {};
  const snap = ctx.diagnostics?.();
  const row = (k, v) => h("tr", h("th", { scope: "row" }, k), h("td", v));
  const session = snap
    ? [
        row("First view of a plot", msText(snap.summary.firstViewMs)),
        row("Repeat view (cached)", msText(snap.summary.repeatViewMs)),
        row("Requests", `${snap.summary.counts.fetches} sent, ${snap.summary.counts.fetchRetries} retried, ${snap.summary.counts.dedupes} merged, ${snap.summary.counts.cancelled} cancelled, ${snap.inflight} in flight`),
        row("Cached plots", `${snap.caches.candidates.entries} of ${snap.caches.candidates.maxEntries}, ${mb(snap.caches.candidates.bytes)} of ${mb(snap.caches.candidates.maxBytes)}`),
        row("Cached scores", `${snap.caches.scores.entries} of ${snap.caches.scores.maxEntries}`),
        row("JS heap", snap.heap ? `${snap.heap.usedMB.toFixed(1)} MB used` : "not reported by this browser"),
        row("Errors", snap.summary.counts.errors ? `${snap.summary.counts.errors}; last: ${snap.summary.recentErrors.at(-1)?.message ?? "–"}` : "none"),
      ]
    : [];
  return section(
    "diagnostics",
    "Diagnostics",
    Number.isFinite(t.totalMs) ? `${t.totalMs.toFixed(0)} ms` : null,
    h(
      "table.kv",
      h("caption.small", "This plot"),
      h(
        "tbody",
        row("Plot data", r.cache?.candidate === "hit" ? "reused from this panel's memory" : `fetched in ${ms(t.fetchMs)}`),
        row("Features and indicators", r.cache?.candidate === "hit" ? "reused" : ms(t.prepareMs)),
        row("Model wait and score", ms((t.modelWaitMs ?? 0) + (t.scoreMs ?? 0))),
        row("CNN input, inference, stacker", `${ms(d.preprocessMs)}, ${ms(d.inferenceMs)}, ${ms(d.stackerMs)}`),
        row("Whole analysis", ms(t.totalMs)),
        row("Feature version", h("span.mono", r.featureVersion ?? "–")),
        ctx.artifacts?.onnx_sha256 ? row("Model file", h("span.mono", `${ctx.artifacts.onnx_sha256.slice(0, 12)}…`)) : null,
      ),
    ),
    session.length ? h("table.kv", h("caption.small", "This panel session"), h("tbody", ...session)) : null,
    h("p.small.ink2", "Measured in this browser and kept in memory until the panel closes. Never stored or sent. Settings can clear the cache or reload the model."),
  );
}
