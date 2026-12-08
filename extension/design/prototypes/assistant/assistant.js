// Pulsar Assistant: consolidated Milestone 6 prototype (synthetic data only).
//
// Overview answers "what is this and should I look now?"; Signals is the interactive evidence;
// Details holds everything else (raw score, reference, model output, metadata, coverage,
// model information, diagnostics). The assessment follows the EXP-017 rule exactly
// (../shared/assess.js); nothing here adds a threshold, a probability or a confidence.
//
// The analysis itself is the extension's real pipeline, run by ../shared/data.js on the
// committed synthetic fixtures. No PSC data, no network beyond this local server.

import { loadPrototypeData } from "../shared/data.js";
import { CLASS_WORDS, assess, priorityBand } from "../shared/assess.js";
import { CLASSES, mark, ruler } from "../shared/plots.js";
import { dmPlot, halfPeakBins, miniProfile, minus, phaseView, priorityRuler, profileOf } from "./plots.js";

const $ = (sel, root = document) => root.querySelector(sel);
const SVGNS = "http://www.w3.org/2000/svg";

/** Element builder: h("p.class#id", {attrs}, ...children). Strings become text nodes. */
function h(spec, attrs = {}, ...children) {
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
    else if (k === "html") node.innerHTML = v;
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
/** The class data glyph (● ✕ ○) as SVG, or a neutral mark for inconclusive / unsupported. */
function glyph(kind) {
  const s = document.createElementNS(SVGNS, "svg");
  s.setAttribute("viewBox", "0 0 14 14");
  s.setAttribute("class", "glyph");
  s.setAttribute("aria-hidden", "true");
  if (CLASS_WORDS[kind]) mark(s, kind, 7, 7, 5);
  else {
    const c = document.createElementNS(SVGNS, "circle");
    for (const [k, v] of Object.entries({ cx: 7, cy: 7, r: 5, fill: "none", stroke: "var(--ink-2)", "stroke-width": 1.5, "stroke-dasharray": kind === "inconclusive" ? "2.4 2" : "none" })) c.setAttribute(k, v);
    s.append(c);
    if (kind === "unsupported") {
      const l = document.createElementNS(SVGNS, "line");
      for (const [k, v] of Object.entries({ x1: 4, x2: 10, y1: 7, y2: 7, stroke: "var(--ink-2)", "stroke-width": 1.5 })) l.setAttribute(k, v);
      s.append(l);
    }
  }
  return s;
}

const SURVEY = { ao327: { name: "AO327", site: "Arecibo" }, gbncc: { name: "GBNCC", site: "Green Bank" } };
const fmtPeriod = (ms) => (Number.isFinite(ms) ? (ms >= 1000 ? `${(ms / 1000).toFixed(3)} s` : `${ms.toFixed(ms < 10 ? 3 : ms < 100 ? 2 : 1)} ms`) : "not given");
const fmtDm = (dm) => (Number.isFinite(dm) ? dm.toFixed(1) : "not given");
const fmtNum = (v, d = 2) => (Number.isFinite(v) ? minus(v.toFixed(d)) : "–");
/** Usable width inside a view (panel width capped at 560, minus 12 px padding each side). */
const contentWidth = () => Math.min(document.documentElement.clientWidth, 560) - 24;
const band = (s) => (s.frequencyMHz ? `${Math.round(s.frequencyMHz[0])}–${Math.round(s.frequencyMHz[1])} MHz` : "band not given");

// ------------------------------------------------------------------------------- state

const S = {
  data: {},
  hash: {},
  view: "overview",
  id: null,
  result: null,
  assessment: null,
  error: null,
  loading: false,
  controller: null,
  signals: null,
  signalsFor: null,
  seen: new Map(),
};

function parseHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  return {
    c: p.get("c"),
    force: p.get("force") === "1",
    noModel: p.get("model") === "off",
    scorer: p.get("scorer") === "deployed" ? "deployed" : "rollback",
    delay: p.has("delay") ? Math.max(0, Number(p.get("delay")) || 0) : 300,
    empty: p.get("state") === "empty",
    view: ["overview", "signals", "details"].includes(p.get("view")) ? p.get("view") : "overview",
    theme: ["light", "dark"].includes(p.get("theme")) ? p.get("theme") : "system",
    open: p.get("open"),
    sec: p.get("sec"),
    range: p.get("range"),
  };
}

function writeHash(changes) {
  const p = new URLSearchParams(location.hash.slice(1));
  for (const [k, v] of Object.entries(changes)) (v === null || v === false || v === undefined ? p.delete(k) : p.set(k, String(v)));
  const next = `#${p.toString().replaceAll("%2C", ",")}`;
  if (next !== location.hash) location.hash = next;
}

const tell = (text) => {
  $("#status").textContent = text;
};

async function dataFor(scorer) {
  S.data[scorer] ??= loadPrototypeData({ model: scorer });
  return S.data[scorer];
}

// ------------------------------------------------------------------------------- flow

async function route() {
  const prev = S.hash;
  const next = parseHash();
  S.hash = next;
  document.documentElement.dataset.theme = next.theme;
  if (next.theme === "system") delete document.documentElement.dataset.theme;
  const data = await dataFor(next.scorer);
  S.cur = data;
  S.list = data.list;
  if (next.view !== S.view) showView(next.view, false);

  const needsLoad = next.empty !== prev.empty || next.c !== prev.c || next.force !== prev.force || next.noModel !== prev.noModel || next.scorer !== prev.scorer || next.delay !== prev.delay || (!S.result && !S.error && !S.loading);
  if (next.theme !== prev.theme && !needsLoad) redrawPlots();
  if (needsLoad) await load(data);
  if (next.open === "settings" && !$("#settings").open) openSettings();
  if (next.open === "search") toggleSearch(true);
  parent !== window && parent.postMessage({ type: "assistant-hash", hash: location.hash }, location.origin);
}

async function load(data) {
  S.controller?.abort();
  S.signals = null;
  S.signalsFor = null;
  if (S.hash.empty) {
    Object.assign(S, { id: null, result: null, assessment: null, error: null, loading: false });
    renderAll();
    tell("No candidate plot on this page.");
    return;
  }
  const id = S.hash.c ?? data.list[0].id;
  const controller = new AbortController();
  Object.assign(S, { id, controller, result: null, assessment: null, error: null, loading: true });
  renderAll();
  tell(`Loading plot ${id}.`);
  try {
    const result = await data.analyze(id, { delayMs: S.hash.delay, computeWithheld: S.hash.force, noModel: S.hash.noModel, signal: controller.signal });
    if (controller.signal.aborted) return;
    S.result = result;
    S.assessment = assess(result, { stacker: data.stacker, medians: data.medians, scoreReference: data.scoreReference });
    S.seen.set(`${S.hash.scorer}|${id}`, S.assessment);
    tell(`Showing plot ${id}: ${S.assessment.headline}.`);
  } catch (err) {
    if (err?.name === "AbortError") return;
    S.error = err;
    tell(`Plot ${id}: ${err.message}`);
  } finally {
    if (S.controller === controller) S.loading = false;
  }
  renderAll();
}

function go(id) {
  writeHash({ c: id, force: null, state: null, open: null });
}

function step(delta) {
  const ids = S.list.map((c) => c.id);
  const i = Math.max(0, ids.indexOf(S.id));
  go(ids[(i + delta + ids.length) % ids.length]);
}

// ------------------------------------------------------------------------------- shell

function showView(view, updateHash = true) {
  S.view = view;
  for (const tab of document.querySelectorAll('[role="tab"]')) {
    const on = tab.dataset.view === view;
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
  }
  for (const v of ["overview", "signals", "details"]) $(`#view-${v}`).hidden = v !== view;
  if (updateHash) writeHash({ view: view === "overview" ? null : view });
  if (view === "signals") ensureSignals();
  if (view === "details") openSection(S.hash.sec);
  scrollTo(0, 0);
}

function renderAll() {
  renderCand();
  renderOverview();
  renderDetails();
  $("#view-signals").replaceChildren();
  S.signals = null;
  S.signalsFor = null;
  if (S.view === "signals") ensureSignals();
  if (S.view === "details") openSection(S.hash.sec);
}

function renderCand() {
  const nav = $("#cand");
  nav.hidden = S.hash.empty;
  if (S.hash.empty) return nav.replaceChildren();
  const ids = S.list.map((c) => c.id);
  const i = ids.indexOf(S.id);
  const s = S.result?.summary;
  const sv = SURVEY[S.result?.survey];
  const sub = s ? (sv ? `${sv.name} survey, ${sv.site}` : `${s.telescope ?? "Unknown telescope"}, ${band(s)}`) : S.loading ? "Loading…" : S.error ? "Not analyzed" : "";
  const count = h(
    "button.cand-count",
    { type: "button", "aria-expanded": "false", "aria-controls": "queue", "aria-label": i >= 0 ? `Candidate ${i + 1} of ${ids.length} on this page. Show all` : `Show the ${ids.length} candidates on this page`, onclick: (e) => toggleQueue(e.currentTarget) },
    i >= 0 ? `${i + 1} of ${ids.length}` : `${ids.length} on page`,
  );
  nav.replaceChildren(
    h("button.icon-btn", { type: "button", "aria-label": "Previous candidate on this page", onclick: () => step(-1) }, icon("prev")),
    h("div.cand-id", h("span.cand-label", "Candidate"), h("span.mono.cand-plot", S.id ?? ""), h("span.cand-sub", sub)),
    count,
    h("button.icon-btn", { type: "button", "aria-label": "Next candidate on this page", onclick: () => step(1) }, icon("next")),
    h(
      "div.queue#queue",
      { hidden: true },
      h(
        "ul",
        { "aria-label": "Candidates on this page" },
        S.list.map((c) => {
          const seen = S.seen.get(`${S.hash.scorer}|${c.id}`);
          return h(
            "li",
            h(
              "button.queue-item",
              { type: "button", "aria-current": c.id === S.id ? "true" : null, onclick: () => go(c.id) },
              h("span.mono", c.id),
              h("span.queue-note", seen ? queueNote(seen) : ""),
            ),
          );
        }),
      ),
    ),
  );
}

const queueNote = (a) => (a.state === "assessed" ? `${CLASS_WORDS[a.modelClass].short}, ${a.priority ? `${a.priority.label.toLowerCase()} priority` : "no band"}` : a.state === "inconclusive" ? "inconclusive" : "not assessed");

function toggleQueue(btn) {
  const q = $("#queue");
  const open = q.hidden;
  q.hidden = !open;
  btn.setAttribute("aria-expanded", String(open));
  if (open) q.querySelector("[aria-current]")?.focus() ?? q.querySelector("button")?.focus();
}

function toggleSearch(force) {
  const form = $("#search");
  const open = force ?? form.hidden;
  form.hidden = !open;
  $("#search-toggle").setAttribute("aria-expanded", String(open));
  if (open) $("#search-input").focus();
}

// ------------------------------------------------------------------------------- shared blocks

function stateBlock() {
  if (S.hash.empty) {
    return h(
      "div.state",
      h("h2.state-title", "No candidate on this page"),
      h("p", "Open a PSC candidate page and the assistant analyzes its plot. You can also look up a plot by its ID."),
      h("div.actions", h("button.btn", { type: "button", onclick: () => toggleSearch(true) }, icon("search"), "Find a plot ID")),
    );
  }
  if (S.loading) return h("div.state.is-loading", { "aria-busy": "true" }, h("p.state-title", `Loading plot ${S.id}…`), h("p.hint", "Fetching its arrays from PSC, then analyzing them in this browser."));
  if (S.error) {
    const code = S.error.code;
    const title = code === "signed-out" ? "Sign-in needed" : code === "not-found" ? "Plot not found" : "This plot can't be analyzed";
    const retry = code === "signed-out" || code === "not-found" || code === "network";
    return h(
      "div.state.is-error",
      { role: "alert" },
      h("h2.state-title", icon("out"), title),
      h("p", S.error.message),
      h(
        "div.actions",
        retry ? h("button.btn", { type: "button", onclick: retryLoad }, "Retry") : null,
        h("button.btn", { type: "button", onclick: () => step(1) }, "Next candidate"),
      ),
    );
  }
  return null;
}

async function retryLoad() {
  await load(await dataFor(S.hash.scorer));
}

function notice(c) {
  return h(`div.notice.${c.level === "major" ? "is-out" : "is-caution"}`, icon(c.level === "major" ? "out" : "caution"), h("p", c.text));
}

// ------------------------------------------------------------------------------- overview

function renderOverview() {
  const view = $("#view-overview");
  const state = stateBlock();
  if (state) return view.replaceChildren(state);
  const r = S.result;
  const a = S.assessment;
  const majors = a.cautions.filter((c) => c.level === "major");
  const minors = a.cautions.filter((c) => c.level !== "major" && !c.code.startsWith("counter-"));
  view.replaceChildren(
    ...[...majors.map(notice),
    assessmentBlock(r, a),
    minors.length ? h("section.cautions", { "aria-labelledby": "cautions-h" }, h("h2.sr-only#cautions-h", "Cautions for this candidate"), minors.map(notice)) : null,
    h(
      "dl.vitals",
      h("div", h("dt", "Period"), h("dd", fmtPeriod(r.summary.periodMs))),
      h("div", h("dt", "Dispersion measure"), h("dd", fmtDm(r.summary.bestDm), h("span.unit", " pc cm⁻³"))),
    ),
    profileBlock(r),
    measurementsBlock(a),
    h("p.footnote", "Analyzed in this browser. Only the plot request goes to PSC."),
  ].filter(Boolean));
  const c = $("#mini-profile", view);
  if (c) miniProfile(c, profileOf(r.payload));
}

function assessmentBlock(r, a) {
  const kind = a.state === "assessed" ? a.modelClass : a.state;
  const sub =
    a.state === "assessed"
      ? `The model's output is most similar to ${CLASS_WORDS[a.modelClass].noun} in its training data.`
      : a.state === "inconclusive"
        ? a.inconclusiveBecause.join(" ")
        : a.why;
  return h(
    "section.assess",
    { "aria-labelledby": "assess-h" },
    h("h2.kicker#assess-h", "Candidate assessment"),
    h(`p.headline.is-${kind}`, glyph(kind), h("span", a.headline)),
    h("p.sub", sub),
    a.state !== "unsupported" && a.why ? h("p.why", a.why) : null,
    a.state !== "unsupported" && !a.explanation ? h("p.why.is-muted", "No per-input explanation for this model in the prototype.") : null,
    a.cautions.filter((c) => c.code.startsWith("counter-")).map((c) => h("p.inline-caution", icon("caution"), h("span", c.text))),
    priorityBlock(r, a),
  );
}

function priorityBlock(r, a) {
  const score = r.score;
  const data = S.cur;
  const head = (label, cls = "") => h("div.priority-head", h("h3", "Review priority"), h(`strong.band${cls}`, label));
  if (!score.available) {
    return h(
      "div.priority",
      head("None", ".is-none"),
      score.withheld ? h("div.actions", h("button.btn", { type: "button", onclick: () => writeHash({ force: 1 }) }, "Compute score anyway")) : null,
      !score.withheld ? h("div.actions", h("button.btn", { type: "button", onclick: () => writeHash({ model: null }) }, "Retry loading the model")) : null,
    );
  }
  // For an out-of-coverage score the band rule does not apply; the ruler is still drawn, struck.
  const p = a.priority ?? priorityBandFor(score.value, data, r.survey);
  if (!p) return h("div.priority", head("None", ".is-none"), h("p.band-text", `No held-out reference for ${r.summary.telescope ?? "this telescope"}.`));
  const sv = SURVEY[r.survey]?.name ?? r.survey;
  const label = a.priority ? a.priority.label : "No band";
  return h(
    "div.priority",
    head(label, a.priority ? `.is-${a.priority.band}` : ".is-none"),
    priorityRuler({ value: score.value, priority: p, struck: !a.priority, width: contentWidth() - 26, label: `${a.priority ? a.priority.text : "Computed outside the training coverage, so no band."} Ruler of held-out ${sv} examples: ${p.pulsar.units} known-pulsar sources, ${p.other.units} RFI nights and noise observations.` }),
    h(
      "p.legend",
      h("span.lg.lg-note", `Held-out ${sv} examples:`),
      h("span.lg", legendMark("known_pulsar"), `known-pulsar sources (${p.pulsar.units})`),
      h("span.lg", legendMark("rfi"), `RFI nights (${p.other.rfi.length})`),
      h("span.lg", legendMark("noise"), `noise (${p.other.noise.length})`),
    ),
    h("p.band-text", a.priority ? a.priority.text : "Computed outside the training coverage on request, so no band is given and the tick is dashed."),
  );
}

const priorityBandFor = (value, data, survey) => priorityBand(value, data.scoreReference, survey);

function legendMark(key) {
  const s = document.createElementNS(SVGNS, "svg");
  s.setAttribute("viewBox", "0 0 10 10");
  s.setAttribute("class", "lg-mark");
  s.setAttribute("aria-hidden", "true");
  mark(s, key, 5, 5, 3.5);
  return s;
}

function profileBlock(r) {
  return h(
    "section.profile",
    { "aria-labelledby": "profile-h" },
    h("div.section-head", h("h2#profile-h", "Pulse profile"), h("button.link", { type: "button", onclick: () => showView("signals") }, "Inspect signals")),
    h("canvas#mini-profile.mini", { role: "img", "aria-label": profileLabel(r) }),
    h("p.caption", "Two cycles, summed over frequency."),
  );
}

function profileLabel(r) {
  const profile = profileOf(r.payload);
  const n = profile.length;
  const peak = profile.reduce((b, v, i) => (v > profile[b] ? i : b), 0);
  const half = halfPeakBins(profile).filter(Boolean).length;
  return `Pulse profile, two cycles: peak near phase ${((peak + 0.5) / n).toFixed(2)}, ${half} of ${n} bins at or above half the peak.`;
}

function measurementsBlock(a) {
  const sv = SURVEY[S.result.survey]?.name;
  const rw = Math.round(Math.min(180, Math.max(88, contentWidth() * 0.36)));
  return h(
    "section.measures",
    { "aria-labelledby": "measures-h" },
    h("div.section-head", h("h2#measures-h", "Key measurements"), h("button.link", { type: "button", onclick: () => (showView("signals"), $("#sig-measures")?.scrollIntoView()) }, "Compare in detail")),
    sv
      ? h("p.legend", h("span.lg.lg-note", `Typical ${sv} training values:`), h("span.lg", legendMark("known_pulsar"), "pulsar"), h("span.lg", legendMark("rfi"), "RFI"), h("span.lg", legendMark("noise"), "noise"), h("span.lg", tickMark(), "this candidate"))
      : h("p.hint", "No training reference for this telescope."),
    h(
      "ul.mrows",
      { style: `--rw:${rw}px` },
      a.measurements.map((m) =>
        h(
          "li",
          h("span.m-name", m.label),
          m.medians
            ? ruler({
                value: m.value,
                refs: m.medians,
                domain: m.domain,
                endLabels: false,
                width: rw,
                label: `${m.label} ${m.display}. Typical ${sv} training values: known pulsars ${m.fmt(m.medians.known_pulsar)}, RFI ${m.fmt(m.medians.rfi)}, noise ${m.fmt(m.medians.noise)}.`,
              })
            : h("span"),
          h("span.m-value", m.display),
        ),
      ),
    ),
  );
}

function tickMark() {
  const s = document.createElementNS(SVGNS, "svg");
  s.setAttribute("viewBox", "0 0 10 10");
  s.setAttribute("class", "lg-mark");
  s.setAttribute("aria-hidden", "true");
  const l = document.createElementNS(SVGNS, "line");
  for (const [k, v] of Object.entries({ x1: 5, x2: 5, y1: 0, y2: 10, stroke: "var(--ink)", "stroke-width": 2 })) l.setAttribute(k, v);
  s.append(l);
  return s;
}

// ------------------------------------------------------------------------------- signals

function ensureSignals() {
  const view = $("#view-signals");
  const state = stateBlock();
  if (state) {
    view.replaceChildren(state);
    return;
  }
  if (S.signalsFor === S.result) return;
  S.signalsFor = S.result;
  const r = S.result;
  const a = S.assessment;
  const s = r.summary;
  const figs = { profile: h("canvas.plot", { role: "img" }), fvp: h("canvas.plot", { role: "img" }), tvp: h("canvas.plot", { role: "img" }) };
  const readout = h("p.readout", { "aria-live": "off" });
  const dmCanvas = h("canvas.plot", { role: "img" });
  const dmReadout = h("p.readout");
  const presetBtn = (key, text) => h("button.seg", { type: "button", "data-preset": key, "aria-pressed": key === "two" ? "true" : "false", onclick: () => applyPreset(key) }, text);
  const sizeBtn = h("button.btn.btn-small", { type: "button", "aria-pressed": "false", onclick: (e) => setLarge(e.currentTarget) }, "Larger plots");
  const unseen = a.cautions.some((c) => c.level === "major");

  view.replaceChildren(
    h(
      "section.phase",
      { "aria-labelledby": "phase-h" },
      h("div.section-head", h("h2#phase-h", "Pulse phase")),
      h("div.toolbar", h("div.segs", { role: "group", "aria-label": "Phase range" }, presetBtn("two", "2 cycles"), presetBtn("one", "1 cycle"), presetBtn("pulse", "Pulse")), sizeBtn),
      readout,
      h("figure", figs.profile, h("figcaption#cap-profile")),
      h("figure", figs.fvp, h("figcaption#cap-fvp")),
      h("figure", figs.tvp, h("figcaption#cap-tvp")),
      h("p.hint.kbd", "The three plots share one phase axis. Drag across any of them to zoom; double-click to reset. With a plot focused: arrow keys move the cursor, + and − zoom."),
    ),
    h("section.dm", { "aria-labelledby": "dm-h" }, h("div.section-head", h("h2#dm-h", "DM curve")), dmReadout, h("figure", dmCanvas, h("figcaption#cap-dm"))),
    h(
      "section.sig-measures#sig-measures",
      { "aria-labelledby": "sm-h" },
      h("div.section-head", h("h2#sm-h", "Measurements against training")),
      h(
        "p.legend",
        h("span.lg.lg-note", `${SURVEY[r.survey]?.name ?? "No"} training medians:`),
        h("span.lg", legendMark("known_pulsar"), "known pulsars"),
        h("span.lg", legendMark("rfi"), "RFI"),
        h("span.lg", legendMark("noise"), "noise"),
      ),
      unseen ? h("p.hint", "Training did not include this band, so the medians may not apply.") : null,
      signalMeasurements(r, a),
    ),
  );

  const pv = phaseView({ payload: r.payload, summary: s, figures: figs, readout, onChange: syncPresets });
  S.signals = { pv, dm: null };
  const info = pv.info();
  const fr = s.frequencyMHz ? `${Math.round(s.frequencyMHz[0])}–${Math.round(s.frequencyMHz[1])} MHz` : "frequency";
  figs.profile.setAttribute("aria-label", profileLabel(r));
  figs.fvp.setAttribute("aria-label", `Frequency against phase: ${info.fvpRows} channels over ${fr}, ${info.fvpMasked} masked; consistency across frequency ${fmtNum(r.features.fvp_coherence)}.`);
  figs.tvp.setAttribute("aria-label", `Time against phase: ${info.tvpRows} subintegrations, ${info.tvpMasked} blank; persistence over time ${fmtNum(r.features.tvp_coherence)}.`);
  $("#cap-profile").replaceChildren(h("span.swatch.sw-half", { "aria-hidden": "true" }), `Profile summed over frequency. Shaded: ${info.halfBins} of ${info.bins} bins at or above half the peak (${((100 * info.halfBins) / info.bins).toFixed(1)}% of phase, native resolution).`);
  $("#cap-fvp").replaceChildren(
    `Frequency against phase, ${fr} (lowest at the bottom), ${info.fvpRows} channels. `,
    info.fvpMasked ? h("span", h("span.swatch.sw-masked", { "aria-hidden": "true" }), `${info.fvpMasked} masked channels tinted.`) : "No masked channels.",
  );
  $("#cap-tvp").replaceChildren(`Time against phase: subintegration 1 at the bottom, ${info.tvpRows} in all. `, info.tvpMasked ? h("span", h("span.swatch.sw-masked", { "aria-hidden": "true" }), `${info.tvpMasked} blank tinted.`) : "None blank.");
  const dm = dmPlot(dmCanvas, r.payload, s, dmReadout);
  S.signals.dm = dm;
  dmCanvas.setAttribute("aria-label", `DM curve over ${dm.range[0]}–${dm.range[1]} pc cm⁻³, ${dm.trials} trials; peak at DM ${dm.peakDm.toFixed(1)}; best DM ${fmtDm(s.bestDm)}.`);
  $("#cap-dm").textContent = `Trial DM ${dm.range[0]}–${dm.range[1]} pc cm⁻³ (${dm.trials} trials). Dashed: PSC's best DM.`;
  if (S.hash.range === "pulse" || S.hash.range === "one") applyPreset(S.hash.range);
  else pv.redraw();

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

function signalMeasurements(r, a) {
  const med = (f) => S.cur.medians(r.survey, f);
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
          h("p.small", m.ind ? (m.ind.detail.startsWith("of ") ? `${m.display} ${m.ind.detail}.` : `${capital(m.ind.detail)}.`) : `${capital(m.relation)}.`),
          m.ind?.help ? h("p.small.ink2", m.ind.help) : null,
          m.ind?.caution ? h("p.small.caution-text", icon("caution"), m.ind.caution) : null,
        ),
      );
    }),
  );
}

const capital = (t) => t.charAt(0).toUpperCase() + t.slice(1);

function redrawPlots() {
  if (S.result && !S.loading) {
    renderOverview();
    const open = [...document.querySelectorAll("#view-details details[open]")].map((d) => d.dataset.sec);
    renderDetails();
    for (const id of open) $(`#sec-${id}`) && ($(`#sec-${id}`).open = true);
  }
  if (S.view === "signals" && S.signals) {
    const list = $("#view-signals .mlist");
    if (list) {
      const open = [...list.querySelectorAll("details")].map((d) => d.open);
      const next = signalMeasurements(S.result, S.assessment);
      next.querySelectorAll("details").forEach((d, i) => (d.open = open[i]));
      list.replaceWith(next);
    }
    S.signals.pv.resetImages();
    S.signals.pv.redraw();
    S.signals.dm?.redraw();
  }
}

// ------------------------------------------------------------------------------- details

function section(id, title, peek, ...body) {
  return h("details.dsec", { id: `sec-${id}`, "data-sec": id }, h("summary", h("h2", title), peek ? h("span.peek", peek) : null), h("div.dbody", ...body));
}

function openSection(id) {
  if (!id) return;
  const el = $(`#sec-${id}`);
  if (el) {
    el.open = true;
    el.scrollIntoView({ block: "start" });
  }
}

function renderDetails() {
  const view = $("#view-details");
  const data = S.cur;
  const model = modelSection(data);
  const state = stateBlock();
  if (state) return view.replaceChildren(state, model);
  const r = S.result;
  const a = S.assessment;
  view.replaceChildren(...[scoreSection(r, a, data), outputSection(r, a, data), metadataSection(r), coverageSection(r, a, data), featureSection(r, data), model, diagnosticsSection(r, data)].filter(Boolean));
}

function scoreSection(r, a, data) {
  const sc = r.score;
  if (!sc.available) return section("score", "Score and held-out reference", "no score", h("p", sc.withheld ? "Withheld: the candidate is outside the training coverage. Use “Compute score anyway” on the Overview to see it, struck through." : sc.reason));
  const p = a.priority ?? priorityBand(sc.value, data.scoreReference, r.survey);
  const sv = SURVEY[r.survey]?.name ?? r.survey;
  return section(
    "score",
    "Score and held-out reference",
    `raw ${fmtNum(sc.value, 1)}`,
    h("p.readout-num", { class: sc.outOfCoverage ? "readout-num is-struck" : "readout-num" }, fmtNum(sc.value, 1)),
    h("p.small", sc.notes[0]),
    sc.outOfCoverage ? h("p.small.caution-text", icon("caution"), "Computed outside the training coverage on request; not comparable with the reference.") : null,
    p
      ? h(
          "div.ref",
          priorityRuler({ value: sc.value, priority: p, struck: !a.priority, numeric: true, width: contentWidth() - 18, label: `Held-out ${sv} reference with numeric axis; candidate at ${fmtNum(sc.value, 1)}.` }),
          h("ul.small", (sc.interpretation?.classes ?? []).map((c) => h("li", c.text))),
        )
      : null,
    h("h3", "How the priority band is set"),
    h(
      "ul.small",
      h("li", h("strong", "Higher: "), "above every held-out RFI night and noise observation, and at or above the lowest held-out known pulsar."),
      h("li", h("strong", "Lower: "), "below every held-out known pulsar, and at or below the highest RFI or noise example."),
      h("li", h("strong", "Unclear: "), "anything between, where the held-out groups overlap or leave a gap."),
    ),
    h("p.small.ink2", `The bands come only from the held-out examples of the candidate's survey (one value per source, RFI night or noise observation). No cut-off was tuned. ${sc.notes[1] ?? ""}`),
    data.isSynthetic ? h("p.small.proto-note", data.scoreReferenceCaveat) : null,
  );
}

function outputSection(r, a, data) {
  const sc = r.score;
  if (!sc.available) return section("output", "Model output", "none", h("p.small", "No model output for this candidate."));
  const e = a.explanation;
  const logits = e?.logits ?? sc.details.stackerLogits;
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
    e ? decomposition(e) : h("p.small.ink2", "The per-input explanation needs this model's stacker coefficients. They are local only, so the prototype cannot show it for the deployed model."),
    h(
      "table.kv",
      h("caption.small", "CNN (image part)"),
      h(
        "tbody",
        h("tr", h("th", { scope: "row" }, "Pulsar log-odds"), h("td", fmtNum(sc.details.cnnLogOdds))),
        h("tr", h("th", { scope: "row" }, "Raw outputs (pulsar, RFI, noise)"), h("td", (sc.details.cnnLogits ?? []).map((v) => fmtNum(v)).join(", "))),
      ),
    ),
    rival ? h("p.small.ink2", `The bars split “pulsar minus ${CLASS_WORDS[rival].noun}” exactly. The priority score (${fmtNum(sc.value, 2)}) is log P(pulsar) minus log P(RFI or noise), so it also counts the weaker class and is never larger than that difference.`) : null,
  );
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
          h("span.d-name", INPUT_NAMES[t.input] ?? t.input),
          h("span.d-track", { "aria-hidden": "true" }, h("span.d-bar", { style: `--w:${(50 * Math.abs(t.term)) / max}%;--c:${t.term >= 0 ? "var(--class-pulsar)" : rivalColor}`, class: t.term >= 0 ? "d-bar is-pos" : "d-bar is-neg" })),
          h("span.d-val", minus(t.term >= 0 ? `+${t.term.toFixed(2)}` : t.term.toFixed(2))),
        ),
      ),
      h("li.d-total", h("span.d-name", "Baseline (intercepts)"), h("span.d-track"), h("span.d-val", minus(e.intercept >= 0 ? `+${e.intercept.toFixed(2)}` : e.intercept.toFixed(2)))),
      h("li.d-total", h("span.d-name", h("strong", `Pulsar minus ${CLASS_WORDS[e.rival].noun}`)), h("span.d-track"), h("span.d-val", h("strong", fmtNum(total)))),
    ),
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
};

function metadataSection(r) {
  const s = r.summary;
  const m = r.payload.meta;
  const rows = [
    ["Plot ID", h("span.mono", S.id)],
    ["Candidate", h("span.mono", s.candidate ?? "–")],
    ["Telescope", s.telescope ?? "–"],
    ["Band", band(s)],
    ["RA, Dec", s.raDec ? `${s.raDec[0]}, ${minus(s.raDec[1])}` : "–"],
    ["MJD", s.mjd ?? "–"],
    ["Period", fmtPeriod(s.periodMs)],
    ["Best DM", `${fmtDm(s.bestDm)} pc cm⁻³`],
    ["DM searched", s.dmRange ? `${s.dmRange[0]}–${s.dmRange[1]} pc cm⁻³` : "–"],
    ["Sigma (PSC)", s.sigma ?? "–"],
    ["Arrays", `FvP ${s.shape.subbands} × ${s.shape.phaseBins}, TvP ${s.shape.subints} × ${s.shape.phaseBins}, DM curve ${s.shape.dmTrials}`],
    ["Observation length", s.observationSeconds ? `${s.observationSeconds} s` : "not given"],
  ];
  void m;
  return section("metadata", "Candidate metadata", null, h("dl.facts", rows.map(([k, v]) => h("div", h("dt", k), h("dd", v)))));
}

function coverageSection(r, a, data) {
  const t = data.trainingRanges?.[r.survey];
  const warn = [...r.policy.majors.map((w) => ({ ...w, level: "major" })), ...r.policy.minors.map((w) => ({ ...w, level: "minor" })), ...(r.score.minorWarnings ?? []).map((w) => ({ ...w, level: "minor" }))].filter((w, i, all) => all.findIndex((x) => x.code === w.code) === i);
  return section(
    "coverage",
    "Coverage",
    warn.length ? `${warn.length} ${warn.length === 1 ? "warning" : "warnings"}` : "within training",
    warn.length ? h("ul.small", warn.map((w) => h("li", h("strong", w.level === "major" ? "Major: " : "Minor: "), w.message))) : h("p.small", "Telescope, band, period and array shape are all within the training data."),
    t
      ? h(
          "dl.facts",
          h("div", h("dt", "Training survey"), h("dd", `${SURVEY[r.survey].name} (${t.telescopes.join(", ")}), ${t.rows} rows`)),
          h("div", h("dt", "Training band"), h("dd", `${t.frequency_mhz[0]}–${t.frequency_mhz[1]} MHz`)),
          h("div", h("dt", "Training pulsar periods"), h("dd", `${t.pulsar_period_ms[0]}–${t.pulsar_period_ms[1]} ms`)),
        )
      : h("p.small", "This telescope is not in the training data."),
    h("p.small.ink2", "Major warnings withhold the score. Minor warnings keep it, with the warning shown on the Overview."),
  );
}

function featureSection(r, data) {
  const m = (f) => data.medians(r.survey, f);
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

function modelSection(data) {
  const m = data.model;
  return section(
    "model",
    "Model information",
    m.id,
    h("p", h("strong", "Research preview. "), "The assistant helps you choose where to look first. It never grades, hides or rejects a candidate, and its score is not a probability."),
    h(
      "dl.facts",
      h("div", h("dt", "Model"), h("dd", h("span.mono", m.id), m.isRollback ? " (rollback)" : " (deployed)")),
      h("div", h("dt", "Version"), h("dd", h("span.mono", m.version))),
      h("div", h("dt", "Structure"), h("dd", "A CNN on the frequency and time plots, plus a three-class logistic stacker over the CNN output, seven plot measurements and a survey flag.")),
      h("div", h("dt", "Trained on"), h("dd", "Labeled AO327 (Arecibo) and GBNCC (Green Bank) candidates.")),
    ),
    h("h3", "What the panel says, and how"),
    h(
      "ul.small",
      h("li", h("strong", "Assessment: "), "the stacker's most similar class (known pulsar, RFI or noise). It is inconclusive when the plot measurements point elsewhere, when the class and the priority band disagree, or when the score was computed outside coverage."),
      h("li", h("strong", "Review priority: "), "where the score falls among held-out examples of the same survey (Higher, Unclear or Lower)."),
      h("li", h("strong", "Why: "), "the two largest terms in an exact split of the stacker's pulsar-versus-rival score."),
      h("li", h("strong", "Measurements: "), "described relative to training medians, never as a class on their own."),
    ),
    h("h3", "Known limits"),
    h(
      "ul.small",
      h("li", "Evaluated only on reused AO327 and GBNCC data; not yet confirmed on new PSC data."),
      h("li", "Training noise comes from one night per survey, so “noise-like” versus “interference-like” rests on thin evidence."),
      h("li", "Training RFI was partly selected by low DM."),
      h("li", "Injection tests found bursty and some narrowband signals ranked above steady broadband pulses."),
      h("li", "Scores are uncalibrated log-odds from one frozen model pair."),
    ),
    h("p.small.ink2", "Selection: EXP-016 chose hybrid_area_rownorm_v1 and kept hybrid_E2 as rollback. The assessment rule is EXP-017."),
    data.isSynthetic ? h("p.small.proto-note", "Prototype: synthetic candidates and a synthetic held-out reference. Scores are the model's committed outputs for the synthetic plots.") : null,
  );
}

function diagnosticsSection(r, data) {
  const t = r.timing;
  return section(
    "diagnostics",
    "Diagnostics",
    `${t.totalMs.toFixed(0)} ms`,
    h(
      "table.kv",
      h(
        "tbody",
        h("tr", h("th", { scope: "row" }, "Fetch"), h("td", `${t.fetchMs.toFixed(1)} ms`)),
        h("tr", h("th", { scope: "row" }, "Prepare and measure"), h("td", `${t.prepareMs.toFixed(1)} ms`)),
        h("tr", h("th", { scope: "row" }, "Model wait and score"), h("td", `${(t.modelWaitMs + t.scoreMs).toFixed(1)} ms`)),
        h("tr", h("th", { scope: "row" }, "Cache"), h("td", `candidate ${r.cache.candidate}, score ${r.cache.score}`)),
        h("tr", h("th", { scope: "row" }, "Feature version"), h("td", h("span.mono", r.featureVersion ?? "–"))),
        h("tr", h("th", { scope: "row" }, "Artifacts"), h("td", h("span.mono", `${data.scoreReference.onnx_sha256?.slice(0, 12)}…`))),
      ),
    ),
  );
}

// ------------------------------------------------------------------------------- settings

function openSettings() {
  const d = $("#settings");
  for (const i of d.querySelectorAll('input[name="theme"]')) i.checked = i.value === S.hash.theme;
  for (const i of d.querySelectorAll('input[name="scorer"]')) i.checked = i.value === S.hash.scorer;
  $("#settings-note").textContent = "";
  d.showModal();
}

function wire() {
  for (const tab of document.querySelectorAll('[role="tab"]')) {
    tab.addEventListener("click", () => showView(tab.dataset.view));
    tab.addEventListener("keydown", (ev) => {
      const tabs = [...document.querySelectorAll('[role="tab"]')];
      const i = tabs.indexOf(tab);
      const j = ev.key === "ArrowRight" ? (i + 1) % tabs.length : ev.key === "ArrowLeft" ? (i - 1 + tabs.length) % tabs.length : ev.key === "Home" ? 0 : ev.key === "End" ? tabs.length - 1 : -1;
      if (j < 0) return;
      ev.preventDefault();
      tabs[j].focus();
      showView(tabs[j].dataset.view);
    });
  }
  $("#preview-mark").addEventListener("click", () => {
    S.hash.sec = "model";
    showView("details");
    openSection("model");
    $("#sec-model summary")?.focus();
  });
  $("#search-toggle").addEventListener("click", () => toggleSearch());
  $("#search").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const id = $("#search-input").value.trim().toUpperCase();
    if (!id) return;
    toggleSearch(false);
    go(id);
  });
  $("#search").addEventListener("keydown", (ev) => ev.key === "Escape" && (toggleSearch(false), $("#search-toggle").focus()));
  $("#settings-open").addEventListener("click", openSettings);
  $("#settings").addEventListener("change", (ev) => {
    if (ev.target.name === "theme") writeHash({ theme: ev.target.value === "system" ? null : ev.target.value });
    if (ev.target.name === "scorer") writeHash({ scorer: ev.target.value === "deployed" ? "deployed" : null });
  });
  $("#settings").addEventListener("close", () => S.hash.open === "settings" && writeHash({ open: null }));
  $("#model-retry").addEventListener("click", () => {
    $("#settings-note").textContent = S.hash.noModel ? "Model loaded." : "The model is already loaded.";
    writeHash({ model: null });
  });
  $("#cache-clear").addEventListener("click", async () => {
    (await dataFor(S.hash.scorer)).invalidate();
    S.seen.clear();
    $("#settings-note").textContent = "Cached results cleared. The next view fetches the plot again.";
  });
  document.addEventListener("click", (ev) => {
    const q = $("#queue");
    if (q && !q.hidden && !ev.target.closest("#queue, .cand-count")) {
      q.hidden = true;
      $(".cand-count")?.setAttribute("aria-expanded", "false");
    }
  });
  document.addEventListener("keydown", (ev) => {
    const q = $("#queue");
    if (ev.key === "Escape" && q && !q.hidden) {
      q.hidden = true;
      $(".cand-count")?.setAttribute("aria-expanded", "false");
      $(".cand-count")?.focus();
    }
  });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", redrawPlots);
  let width = innerWidth;
  new ResizeObserver(() => {
    if (Math.abs(innerWidth - width) < 2) return;
    width = innerWidth;
    redrawPlots();
  }).observe(document.body);
  addEventListener("hashchange", route);
}

wire();
route();
