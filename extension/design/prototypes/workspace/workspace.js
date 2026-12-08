// Research Workspace prototype (Milestone 6, synthetic data only).
// A candidate queue at the top, then one candidate in four views: Summary, Evidence,
// Plots, Details. Depth is one tap away; the first screen stays calm.
//
// Hash contract: see ../README.md. Extra keys used here: view=summary|evidence|plots|details
// and plot=fvp|tvp|profile|dm.

import { loadPrototypeData } from "../shared/data.js";
import { CLASSES, FEATURE_VIEWS } from "../shared/plots.js";
import { STACKER_FEATURES } from "/src/core/hybrid.js";
import { fmt1, glyph, line, strip, tickGlyph } from "./ruler.js";
import { buildPlots } from "./plotview.js";

// ---------------------------------------------------------------- small helpers

const h = (tag, attrs = {}, ...children) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : String(v));
  }
  n.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return n;
};
const $ = (id) => document.getElementById(id);
const NB = "\u00a0";
const signed = (v, d = 2) => (v < 0 ? `−${Math.abs(v).toFixed(d)}` : v.toFixed(d));
const ms = (v) => (!(v >= 0.05) ? `under${NB}0.1${NB}ms` : `${v.toFixed(v >= 10 ? 0 : 1)}${NB}ms`);

const ICONS = {
  // One 1.5 px stroke weight throughout; currentColor so states keep colour and forced colours work.
  caution: '<path d="M8 2.2 14.3 13.3H1.7Z"/><path d="M8 6.6v3.2"/><path d="M8 11.6v.1"/>',
  out: '<circle cx="8" cy="8" r="6.2"/><path d="M8 4.8v3.8"/><path d="M8 10.9v.1"/>',
  chevron: '<path d="m4.5 6.2 3.5 3.6 3.5-3.6"/>',
  prev: '<path d="m9.8 4.2-3.8 3.8 3.8 3.8"/>',
  next: '<path d="m6.2 4.2 3.8 3.8-3.8 3.8"/>',
};
const icon = (name, cls = "icon") => {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 16 16");
  s.setAttribute("aria-hidden", "true");
  s.setAttribute("class", cls);
  s.innerHTML = ICONS[name];
  return s;
};

const FEATURE_OF = { "pulse-width": "duty_area32", "profile-snr": "profile_snr", "frequency-coherence": "fvp_coherence", "time-persistence": "tvp_coherence", "dm-curve": "dmc_peak_fraction" };
const MEDIAN_NAME = { known_pulsar: "known pulsars", rfi: "RFI", noise: "noise" };
const VIEWS = [
  { id: "summary", label: "Summary" },
  { id: "evidence", label: "Evidence" },
  { id: "plots", label: "Plots" },
  { id: "details", label: "Details" },
];
const SLOW_MS = 2500;

// ---------------------------------------------------------------- hash state

function readHash() {
  const p = new URLSearchParams(location.hash.replace(/^#/, ""));
  const delay = p.has("delay") && Number.isFinite(Number(p.get("delay"))) ? Number(p.get("delay")) : 300;
  return {
    empty: p.get("state") === "empty",
    c: p.get("c"),
    delay,
    noModel: p.get("model") === "off",
    force: p.get("force") === "1",
    view: VIEWS.some((v) => v.id === p.get("view")) ? p.get("view") : "summary",
    plot: p.get("plot") ?? "fvp",
  };
}

function writeHash(next, { replace = false } = {}) {
  const p = new URLSearchParams();
  if (next.empty) p.set("state", "empty");
  if (next.c && !next.empty) p.set("c", next.c);
  if (next.force && !next.empty) p.set("force", "1");
  if (next.noModel) p.set("model", "off");
  if (next.delay !== 300) p.set("delay", String(next.delay));
  if (next.view && next.view !== "summary") p.set("view", next.view);
  if (next.plot && next.plot !== "fvp") p.set("plot", next.plot);
  const hash = `#${p.toString().replace(/%2C/g, ",")}`;
  if (replace) history.replaceState(null, "", hash);
  else location.hash = hash;
}

const hashFor = (patch) => {
  const s = { ...state, ...patch };
  const p = new URLSearchParams();
  if (s.c) p.set("c", s.c);
  if (s.force) p.set("force", "1");
  if (s.noModel) p.set("model", "off");
  if (s.delay !== 300) p.set("delay", String(s.delay));
  if (s.view !== "summary") p.set("view", s.view);
  if (s.plot !== "fvp") p.set("plot", s.plot);
  return `#${p}`;
};

// ---------------------------------------------------------------- app state

let data;
let state = readHash();
let mainKey = null; // c|delay|noModel|force of the analysis on screen
let mainSeq = 0;
let mainController = null;
let current = null; // {id, status: "loading"|"done"|"error", result?, error?}
let queue = { key: null, statuses: new Map(), controller: null, pumping: false, mainBusy: false };
let redrawers = []; // functions that rebuild rulers and canvases at the current size
let plotsView = null;

const pageList = () => (state.empty ? [] : data.list);
const selectedId = () => (state.empty ? null : state.c ?? data.list[0]?.id ?? null);

// ---------------------------------------------------------------- prototype controls

function setupControls() {
  const sel = $("p-case");
  for (const item of data.list) sel.append(h("option", { value: item.id, text: `${item.id}${item.note ? ` (${item.note})` : ""}` }));
  sel.append(h("option", { value: "SYN-1047|force", text: "SYN-1047 computed anyway (out of coverage)" }));
  sel.addEventListener("change", () => {
    const [c, force] = sel.value.split("|");
    writeHash({ ...state, empty: false, c, force: force === "force" });
  });
  $("p-slow").addEventListener("change", (e) => writeHash({ ...state, delay: e.target.checked ? SLOW_MS : 300 }));
  $("p-model").addEventListener("change", (e) => writeHash({ ...state, noModel: !e.target.checked }));
}

function syncControls() {
  const sel = $("p-case");
  const v = state.empty ? "" : `${selectedId()}${state.force && selectedId() === "SYN-1047" ? "|force" : ""}`;
  sel.value = [...sel.options].some((o) => o.value === v) ? v : "";
  $("p-slow").checked = state.delay >= 1000;
  $("p-model").checked = !state.noModel;
}

// ---------------------------------------------------------------- status line

function setStatus(text, kind = "") {
  const s = $("status");
  s.className = `status ${kind}`;
  s.replaceChildren(kind === "error" ? icon("out") : "", text);
}

// ---------------------------------------------------------------- queue

function statusFromResult(result) {
  const s = result.score;
  if (s.available && s.outOfCoverage) return { state: "struck", value: s.value };
  if (s.available) return { state: "score", value: s.value };
  if (s.withheld) return { state: "withheld" };
  return { state: "noscore" };
}

function statusNode(id) {
  const isSel = id === selectedId();
  let st = queue.statuses.get(id);
  if (isSel && current?.id === id && current.status === "loading") st = { state: "loading" };
  if (!st) return h("span", { class: "q-status q-muted", text: "not analyzed" });
  switch (st.state) {
    case "loading":
      return h("span", { class: "q-status q-muted", text: "loading…" });
    case "analyzing":
      return h("span", { class: "q-status q-muted", text: "analyzing…" });
    case "score":
      return h("span", { class: "q-status q-num", text: fmt1(st.value) });
    case "struck":
      return h("span", { class: "q-status q-num q-struck" }, h("s", { text: fmt1(st.value) }), h("span", { class: "sr-only", text: " (out of coverage)" }));
    case "withheld":
      return h("span", { class: "q-status", text: "withheld" });
    case "noscore":
      return h("span", { class: "q-status q-muted", text: "no score" });
    default:
      return h("span", { class: "q-status q-error", text: "error" });
  }
}

function renderQueue() {
  const list = pageList();
  const sel = selectedId();
  const nav = $("queue");
  nav.classList.toggle("is-empty", list.length === 0);
  $("queue-count").textContent = list.length ? `(${list.length})` : "";
  $("queue-heading-text").textContent = list.length ? "Found on this page" : "No plot IDs found on this page";
  const ul = $("queue-list");
  ul.hidden = list.length === 0;
  ul.replaceChildren(
    ...list.map((item) =>
      h(
        "li",
        {},
        h(
          "button",
          { type: "button", class: "q-row", "aria-current": item.id === sel ? "true" : null, onclick: () => goTo(item.id) },
          h("span", { class: "q-id" }, h("span", { class: "mono", translate: "no", text: item.id }), item.note ? h("span", { class: "q-note", text: item.note }) : null),
          statusNode(item.id),
        ),
      ),
    ),
  );
  // Compact bar (below 420 px): current candidate and "n of N".
  const idx = list.findIndex((i) => i.id === sel);
  $("q-current").textContent = sel ?? "";
  $("q-pos").textContent = idx >= 0 ? `${idx + 1} of ${list.length}` : sel ? "entered by hand" : "";
  $("q-current-status").replaceChildren(sel ? statusNode(sel) : "");
  $("q-prev").disabled = idx <= 0;
  $("q-next").disabled = idx < 0 || idx >= list.length - 1;
}

function goTo(id) {
  if (id === selectedId() && !state.empty) return;
  writeHash({ ...state, empty: false, c: id, force: false });
  if (narrow.matches) $("queue-disclosure").open = false;
}

function step(delta) {
  const list = pageList();
  const idx = list.findIndex((i) => i.id === selectedId());
  const next = list[idx + delta];
  if (next) goTo(next.id);
}

/** Background scoring for the queue: one plot at a time, never while the selected one loads. */
async function pump() {
  if (queue.pumping) return;
  queue.pumping = true;
  const q = queue;
  try {
    while (q === queue && !q.mainBusy) {
      const next = pageList().find((i) => !q.statuses.has(i.id));
      if (!next) break;
      q.statuses.set(next.id, { state: "analyzing" });
      renderQueue();
      q.controller = new AbortController();
      try {
        const r = await data.analyze(next.id, { delayMs: state.delay, noModel: state.noModel, signal: q.controller.signal });
        if (q === queue) q.statuses.set(next.id, statusFromResult(r));
      } catch (e) {
        if (e?.name === "AbortError") {
          q.statuses.delete(next.id);
          break;
        }
        q.statuses.set(next.id, { state: "error", message: e.message });
      }
      if (q === queue) renderQueue();
    }
  } finally {
    q.pumping = false;
    if (q !== queue) pump();
  }
}

function resetQueueIfNeeded() {
  const key = `${state.delay}|${state.noModel}|${state.empty}`;
  if (queue.key === key) return;
  queue.controller?.abort();
  queue = { key, statuses: new Map(), controller: null, pumping: false, mainBusy: false };
}

// ---------------------------------------------------------------- main analysis

async function analyzeSelected() {
  const id = selectedId();
  const key = `${id}|${state.delay}|${state.noModel}|${state.force}`;
  if (key === mainKey && current) return; // only the view changed
  mainKey = key;
  const seq = ++mainSeq;
  mainController?.abort();
  queue.controller?.abort(); // the selected plot goes first
  queue.mainBusy = true;
  mainController = new AbortController();
  current = { id, status: "loading" };
  setStatus(`Loading ${id} from PSC…`);
  renderCandidate();
  renderQueue();
  try {
    const result = await data.analyze(id, { delayMs: state.delay, noModel: state.noModel, computeWithheld: state.force, signal: mainController.signal });
    if (seq !== mainSeq) return;
    current = { id, status: "done", result };
    queue.statuses.set(id, statusFromResult(result));
    const scoreWord = result.score.available ? "" : result.score.withheld ? " The score is withheld." : " No model score.";
    setStatus(`${id} analyzed in ${ms(result.timing.totalMs)}.${scoreWord}`);
  } catch (error) {
    if (seq !== mainSeq || error?.name === "AbortError") return;
    current = { id, status: "error", error };
    queue.statuses.set(id, { state: "error", message: error.message });
    setStatus(`${id} could not be analyzed.`, "error");
  }
  renderCandidate();
  renderQueue();
  queue.mainBusy = false;
  pump();
}

// ---------------------------------------------------------------- candidate view

function identityBlock(id, result) {
  const s = result?.summary;
  const bits = [];
  if (s) {
    if (s.candidate) bits.push(s.candidate);
    if (s.telescope) bits.push(s.telescope);
    if (s.frequencyMHz) bits.push(`${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)}${NB}MHz`);
  }
  const group = result ? (result.survey ? `compared with ${result.survey.toUpperCase()} training data` : "no matching training survey") : null;
  return h(
    "div",
    { class: "identity" },
    h("h2", { id: "cand-heading" }, h("span", { class: "mono", translate: "no", text: id })),
    s ? h("p", { class: "ident-line", text: `${bits.join(", ")}; ${group}.` }) : null,
  );
}

function notice(kind, title, ...body) {
  return h("div", { class: `notice notice-${kind}` }, icon(kind === "out" ? "out" : "caution"), h("div", {}, h("p", { class: "notice-title", text: title }), ...body));
}

function majorNotice(result) {
  const majors = result.policy.majors;
  if (!majors.length) return null;
  const forced = result.score.available && result.score.outOfCoverage;
  const meaning = forced
    ? "The score below was computed on request and has no held-out comparison."
    : result.score.withheld
      ? "The model score is withheld by default. The indicators and plots are still shown."
      : "Indicator typical values may not apply.";
  return notice("out", "Outside training coverage", ...majors.map((w) => h("p", { text: w.message })), h("p", { class: "notice-meaning", text: meaning }));
}

function renderCandidate() {
  const root = $("candidate");
  redrawers = [];
  plotsView = null;
  if (state.empty) {
    root.replaceChildren(
      h(
        "div",
        { class: "empty" },
        h("h2", { id: "cand-heading", text: "No candidate to show" }),
        h("p", { text: "This page has no PSC plot ID. Open a candidate on PSC, or enter a plot ID above to analyze it." }),
      ),
    );
    document.title = "No candidate, PSC Candidate Assistant (prototype)";
    return;
  }
  const { id } = current;
  document.title = `${id}, PSC Candidate Assistant (prototype)`;
  if (current.status === "loading") {
    root.replaceChildren(identityBlock(id, null), h("p", { class: "loading", text: "Waiting for PSC. Nothing from the previous candidate is shown until this one is ready." }));
    return;
  }
  if (current.status === "error") {
    root.replaceChildren(identityBlock(id, null), errorBlock(id, current.error));
    return;
  }
  const result = current.result;
  root.replaceChildren(identityBlock(id, result), majorNotice(result) ?? "", tabs(result));
  requestAnimationFrame(redrawAll);
}

// ---------------------------------------------------------------- errors

function errorBlock(id, error) {
  const msg = error.message;
  const retry = h("button", { type: "button", class: "btn btn-secondary", text: "Retry", onclick: () => ((mainKey = null), analyzeSelected()) });
  const nextBtn = () => {
    const list = pageList();
    const idx = list.findIndex((i) => i.id === id);
    const next = list.slice(idx + 1).find((i) => i.kind === "candidate") ?? list.find((i) => i.kind === "candidate" && i.id !== id);
    return next ? h("button", { type: "button", class: "btn btn-secondary", text: `Analyze ${next.id}`, onclick: () => goTo(next.id) }) : null;
  };
  let title;
  let hint;
  let actions;
  if (error.code === "not-found") {
    title = "PSC has no plot with this ID";
    hint = "Check the plot ID, then try again.";
    actions = [
      h("button", {
        type: "button",
        class: "btn btn-secondary",
        text: "Check the plot ID",
        onclick: () => {
          const input = $("plot-id");
          if (narrow.matches) $("queue-disclosure").open = true;
          input.value = id;
          input.focus();
          input.select();
        },
      }),
      retry,
    ];
  } else if (error.code === "signed-out") {
    title = "Not signed in to PSC";
    hint = "Sign in on the PSC tab, then retry.";
    actions = [retry];
  } else if (/single-pulse|image-only/.test(msg)) {
    title = /single-pulse/.test(msg) ? "Single-pulse plot" : "Image-only plot";
    hint = "Review this candidate on the PSC page itself.";
    actions = [nextBtn()];
  } else {
    title = "Could not analyze this candidate";
    hint = "Try again. If it keeps failing, reload the PSC page.";
    actions = [retry];
  }
  return h("div", { class: "error-view" }, notice("out", title, h("p", { text: msg }), h("p", { class: "notice-meaning", text: hint })), h("div", { class: "actions" }, ...actions));
}

// ---------------------------------------------------------------- tabs

function tabs(result) {
  const tablist = h("div", { class: "tabs", role: "tablist", "aria-label": "Candidate views" });
  const panels = [];
  const tabEls = VIEWS.map((v) => {
    const selected = v.id === state.view;
    const tab = h("button", {
      type: "button",
      role: "tab",
      id: `tab-${v.id}`,
      "aria-controls": `panel-${v.id}`,
      "aria-selected": String(selected),
      tabindex: selected ? "0" : "-1",
      class: "tab",
      text: v.label,
      onclick: () => selectView(v.id),
    });
    const panel = h("div", { role: "tabpanel", id: `panel-${v.id}`, "aria-labelledby": `tab-${v.id}`, tabindex: "0", class: "panel", hidden: !selected });
    panels.push(panel);
    return tab;
  });
  tablist.append(...tabEls);
  tablist.addEventListener("keydown", (e) => {
    const i = tabEls.indexOf(document.activeElement);
    if (i < 0) return;
    const to = { ArrowRight: (i + 1) % tabEls.length, ArrowLeft: (i - 1 + tabEls.length) % tabEls.length, Home: 0, End: tabEls.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    selectView(VIEWS[to].id);
    tabEls[to].focus();
  });

  panels[0].append(...summaryPanel(result));
  panels[1].append(...evidencePanel(result));
  plotsView = buildPlots(result, { plot: state.plot, onPlotChange: (p) => ((state.plot = p), writeHash(state, { replace: true })) });
  panels[2].append(plotsView.root);
  panels[3].append(...detailsPanel(result));
  return h("div", { class: "views" }, tablist, ...panels);
}

function selectView(id) {
  state.view = id;
  writeHash(state, { replace: true });
  for (const v of VIEWS) {
    const tab = $(`tab-${v.id}`);
    const panel = $(`panel-${v.id}`);
    if (!tab) continue;
    const on = v.id === id;
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
    panel.hidden = !on;
  }
  redrawAll();
}

// ---------------------------------------------------------------- rulers

/** A container whose ruler is rebuilt at its own width (resize, theme). */
function rulerSlot(build, cls = "ruler-slot") {
  const slot = h("div", { class: cls });
  redrawers.push(() => {
    if (slot.offsetParent === null) return;
    const w = Math.floor(slot.clientWidth);
    if (w > 0 && Number(slot.dataset.w) !== w) {
      slot.dataset.w = String(w);
      slot.replaceChildren(build(w));
    }
  });
  return slot;
}

function indicatorRuler(result, ind) {
  const feature = FEATURE_OF[ind.id];
  const view = FEATURE_VIEWS[feature];
  const medians = result.survey ? data.medians(result.survey, feature) : null;
  const value = result.features[feature];
  const parts = medians ? CLASSES.filter((c) => Number.isFinite(medians[c.key])).map((c) => `${MEDIAN_NAME[c.key]} ${view.fmt(medians[c.key])}`) : [];
  const label = `${ind.label}: this candidate ${view.fmt(value)}. ${medians ? `${result.survey.toUpperCase()} training medians: ${parts.join(", ")}.` : "No training medians for this telescope."}`;
  // Profile S/N is placed on a log axis (features store log10(S/N + 1)); the far label says so.
  const format = feature === "profile_snr" ? (v) => (v === view.domain[1] ? `${view.fmt(v)} (log)` : view.fmt(v)) : view.fmt;
  return rulerSlot((w) => line({ width: w, value, medians, domain: view.domain, format, label: feature === "profile_snr" ? `${label} Logarithmic ruler.` : label }));
}

function nearestMedian(result, ind) {
  const feature = FEATURE_OF[ind.id];
  const medians = result.survey ? data.medians(result.survey, feature) : null;
  if (!medians) return null;
  const view = FEATURE_VIEWS[feature];
  const span = view.domain[1] - view.domain[0];
  const v = result.features[feature];
  let best = null;
  for (const c of CLASSES) {
    const m = medians[c.key];
    if (!Number.isFinite(m)) continue;
    const d = Math.abs(v - m) / span;
    if (!best || d < best.d) best = { key: c.key, d };
  }
  return best;
}

function legend() {
  return h(
    "p",
    { class: "legend" },
    h("span", {}, glyph("known_pulsar"), " known pulsar"),
    h("span", {}, glyph("rfi"), " RFI"),
    h("span", {}, glyph("noise"), " noise"),
    h("span", {}, tickGlyph(), " this candidate"),
  );
}

// ---------------------------------------------------------------- summary

function summaryPanel(result) {
  const out = [scoreBlock(result)];
  const minors = result.score.available ? result.score.minorWarnings ?? [] : result.policy.minors;
  if (minors.length && !result.policy.majors.length) {
    out.push(notice("caution", "Coverage note", ...minors.map((w) => h("p", { text: w.message })), h("p", { class: "notice-meaning", text: "The score is shown; read it with this difference in mind." })));
  }
  // The indicators furthest from every training median: what is unusual about this plot.
  const ranked = result.indicators
    .map((ind, i) => ({ ind, i, near: nearestMedian(result, ind) }))
    .sort((a, b) => (b.near?.d ?? 0) - (a.near?.d ?? 0) || a.i - b.i)
    .slice(0, 3);
  const section = h(
    "section",
    { class: "top-indicators", "aria-labelledby": "top-heading" },
    h("h3", { id: "top-heading", text: result.survey ? "Furthest from the training medians" : "Indicators" }),
    h("p", { class: "hint", text: result.survey ? "The three indicators where this plot sits furthest from all three class medians." : "No training survey matches this telescope, so there are no medians to rank by." }),
    legend(),
    ...ranked.map(({ ind }) => indicatorRow(result, ind, { compact: true })),
    h("p", { class: "see-all" }, h("a", { href: hashFor({ view: "evidence" }), onclick: (e) => (e.preventDefault(), selectView("evidence"), $("tab-evidence").focus()), text: "See all evidence" })),
  );
  out.push(section);
  return out;
}

function scoreBlock(result) {
  const s = result.score;
  const block = h("section", { class: "score-block", "aria-labelledby": "score-heading" }, h("h3", { id: "score-heading", text: "Experimental priority score" }));
  if (s.withheld) {
    block.classList.add("is-withheld");
    block.append(
      h("p", { class: "score-reason", text: s.reason }),
      h("p", { class: "hint", text: "You can compute it anyway. It will be shown struck through, without the held-out comparison." }),
      h("div", { class: "actions" }, h("button", { type: "button", class: "btn btn-secondary", text: "Compute anyway", onclick: () => writeHash({ ...state, force: true }) })),
    );
    return block;
  }
  if (!s.available) {
    block.append(
      h("p", { class: "score-reason", text: s.reason }),
      h("p", { class: "hint", text: "The indicators and plots do not need the model, so they are still shown." }),
      h("div", { class: "actions" }, h("button", { type: "button", class: "btn btn-secondary", text: "Retry loading the model", onclick: () => ((mainKey = null), analyzeSelected()) })),
    );
    return block;
  }
  const [probabilityNote, ...otherNotes] = s.notes ?? [];
  if (s.outOfCoverage) {
    block.classList.add("is-struck");
    block.append(
      h("p", { class: "readout" }, h("s", { class: "value", text: fmt1(s.value) }), h("span", { class: "sr-only", text: " (struck through: outside training coverage)" })),
      h("p", { class: "score-reason", text: "Computed anyway, outside the model's training coverage. The held-out comparison does not apply here, so it is not shown." }),
      probabilityNote ? h("p", { class: "score-note", text: probabilityNote }) : null,
      h("div", { class: "actions" }, h("button", { type: "button", class: "btn btn-secondary", text: "Withhold the score again", onclick: () => writeHash({ ...state, force: false }) })),
    );
    return block;
  }
  block.append(h("div", { class: "readout-row" }, h("p", { class: "readout" }, h("span", { class: "value", text: fmt1(s.value) })), probabilityNote ? h("p", { class: "score-note", text: probabilityNote }) : null));
  const interp = s.interpretation;
  if (interp) {
    const all = interp.classes.flatMap((c) => c.values).concat(s.value);
    const domain = [Math.floor(Math.min(...all)) - 1, Math.ceil(Math.max(...all)) + 1];
    const label = `Held-out ${interp.survey.toUpperCase()} comparison: this candidate at ${fmt1(s.value)}. ${interp.classes.map((c) => c.text).join(" ")}`;
    block.append(
      h(
        "figure",
        { class: "strip-figure" },
        rulerSlot((w) => strip({ width: w, value: s.value, classes: interp.classes, domain, short: w < 300, label }), "ruler-slot strip-slot"),
        h("figcaption", { class: "hint", text: `Held-out ${interp.survey.toUpperCase()} examples this model never saw: one mark per source, RFI night or noise observation.` }),
      ),
      h("ul", { class: "sentences" }, ...interp.classes.map((c) => h("li", {}, glyph(c.category), h("span", { text: c.text })))),
      h("p", { class: "synthetic-caveat" }, icon("caution"), h("span", { text: interp.caveat })),
    );
  } else {
    block.append(h("p", { class: "hint", text: "No held-out comparison is available for this telescope." }));
  }
  if (otherNotes.length) block.append(...otherNotes.map((n) => h("p", { class: "score-note", text: n })));
  return block;
}

function indicatorRow(result, ind, { compact }) {
  const head = h(
    "div",
    { class: ind.value.length > 12 ? "ind-head ind-head-long" : "ind-head" },
    h(compact ? "h4" : "h3", { class: "ind-name" }, ind.label, ind.caution ? h("span", { class: "caution-mark" }, icon("caution"), " unvalidated") : null),
    h("span", { class: "ind-value", text: ind.value }),
  );
  const typical = h("p", { class: "ind-typical" }, h("span", { class: "sr-only", text: "Typical values, " }), ind.typical.join("; "));
  if (compact) return h("div", { class: "ind ind-compact" }, head, indicatorRuler(result, ind), typical);
  return h(
    "article",
    { class: "ind" },
    head,
    ind.detail ? h("p", { class: "ind-detail", text: ind.detail }) : null,
    indicatorRuler(result, ind),
    typical,
    ind.caution ? notice("caution", "Unvalidated indicator", h("p", { text: ind.caution })) : null,
    h("details", { class: "disclosure" }, h("summary", {}, "How to read it", h("span", { class: "sr-only", text: `: ${ind.label}` })), h("p", { text: ind.help })),
  );
}

// ---------------------------------------------------------------- evidence

function evidencePanel(result) {
  return [
    h("p", { class: "hint", text: "Measured from the plot data. Typical values are medians of the labelled training candidates. They are context, not thresholds." }),
    legend(),
    ...result.indicators.map((ind) => indicatorRow(result, ind, { compact: false })),
  ];
}

// ---------------------------------------------------------------- details

function facts(rows) {
  return h("dl", { class: "facts" }, ...rows.filter(([, v]) => v !== null && v !== undefined && v !== "").flatMap(([k, v, mono]) => [h("dt", { text: k }), h("dd", { class: mono ? "mono" : null, translate: mono ? "no" : null, text: v })]));
}

function detailsPanel(result) {
  const s = result.summary;
  const sc = result.score;
  const d = sc.details;
  const t = result.timing;
  const out = [
    h("h3", { text: "Candidate facts" }),
    facts([
      ["Plot ID", current.id, true],
      ["Candidate", s.candidate],
      ["Telescope", s.telescope],
      ["Band", s.frequencyMHz ? `${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)}${NB}MHz` : null],
      ["Period", s.periodMs !== null ? `${s.periodMs.toFixed(1)}${NB}ms` : null],
      ["Best DM", s.bestDm !== null ? `${s.bestDm.toFixed(1)}${NB}pc${NB}cm⁻³${s.dmRange ? ` (searched ${s.dmRange[0].toFixed(1)}–${s.dmRange[1].toFixed(1)})` : ""}` : null],
      ["Sigma", s.sigma !== null ? s.sigma.toFixed(1) : null],
      ["MJD", s.mjd !== null ? s.mjd.toFixed(1) : null],
      ["RA, Dec", s.raDec ? `${s.raDec[0]}, ${s.raDec[1]}` : null],
      ["Array shape", `${s.shape.subbands} × ${s.shape.subints} × ${s.shape.phaseBins} (subbands × subints × phase bins)`],
      ["DM trials", String(s.shape.dmTrials)],
      ["Compared with", result.survey ? result.survey.toUpperCase() : "no training survey"],
    ]),
    h("h3", { text: "Model" }),
    facts([
      ["Model", d?.model ?? data.model.id, true],
      ["Version", d?.version ?? data.model.version, true],
      ["Rollback model", data.model.rollback, true],
      ["Score", sc.available ? `${signed(sc.value, 3)}${sc.outOfCoverage ? " (out of coverage)" : ""}` : sc.withheld ? "withheld" : "none"],
      ["CNN logits", d?.cnnLogits ? `${d.cnnLogits.map((v) => signed(v, 2)).join(", ")} (known pulsar, RFI, noise)` : null],
      ["CNN pulsar log-odds", Number.isFinite(d?.cnnLogOdds) ? signed(d.cnnLogOdds, 3) : null],
    ]),
  ];
  if (!sc.available) out.push(h("p", { class: "hint", text: sc.withheld ? "No model outputs: the score was withheld before the model ran." : "No model outputs for this candidate." }));
  if (d?.stackerInput) {
    out.push(
      h(
        "details",
        { class: "disclosure" },
        h("summary", {}, `Stacker input (${d.stackerInput.length} values)`),
        h(
          "table",
          { class: "kv" },
          h("caption", { class: "sr-only", text: "Stacker input, in the frozen feature order" }),
          h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "Feature" }), h("th", { scope: "col", text: "Value" }))),
          h("tbody", {}, ...d.stackerInput.map((v, i) => h("tr", {}, h("th", { scope: "row", class: "mono", translate: "no", text: STACKER_FEATURES[i] ?? `input ${i + 1}` }), h("td", { text: signed(v, 3) })))),
        ),
      ),
    );
  }
  out.push(
    h("h3", { text: "Timing and cache" }),
    facts([
      ["Fetch", ms(t.fetchMs)],
      ["Prepare", ms(t.prepareMs)],
      ["Score", ms(t.scoreMs)],
      ["Total", ms(t.totalMs)],
      ["Cache", `plot ${result.cache.candidate ?? "none"}, score ${result.cache.score ?? "none"}`],
    ]),
    h("h3", { text: "Prototype data" }),
    h("p", { class: "hint", text: "Synthetic plots from the test fixtures. The scores replay the deployed model's committed outputs for them; no model file is loaded and no PSC data is used." }),
  );
  return out;
}

// ---------------------------------------------------------------- redraw

function redrawAll() {
  redrawers.forEach((r) => r());
  plotsView?.draw();
}

const forceRedraw = () => {
  document.querySelectorAll(".ruler-slot").forEach((s) => delete s.dataset.w);
  redrawAll();
};

// ---------------------------------------------------------------- wiring

const narrow = matchMedia("(max-width: 419px)");

function syncDisclosure() {
  // Wide: the queue is always open (its summary is hidden). Narrow: collapsed by default.
  $("queue-disclosure").open = !narrow.matches || state.empty;
}

function onHash() {
  const prev = state;
  state = readHash();
  syncControls();
  resetQueueIfNeeded();
  if (state.empty) {
    mainKey = null;
    mainController?.abort();
    current = null;
    queue.mainBusy = false;
    setStatus("No plot ID found on this page.");
    renderQueue();
    renderCandidate();
    syncDisclosure();
    return;
  }
  if (prev.empty) syncDisclosure();
  const key = `${selectedId()}|${state.delay}|${state.noModel}|${state.force}`;
  if (key !== mainKey || !current) {
    analyzeSelected();
  } else if (current.status === "done") {
    if (prev.plot !== state.plot) plotsView?.setPlot(state.plot);
    if (prev.view !== state.view) selectView(state.view);
  }
}

async function start() {
  data = await loadPrototypeData();
  setupControls();
  $("q-prev").addEventListener("click", () => step(-1));
  $("q-next").addEventListener("click", () => step(1));
  $("plot-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = $("plot-id");
    const value = input.value.trim();
    const err = $("plot-id-error");
    if (!value) {
      err.hidden = false;
      input.setAttribute("aria-invalid", "true");
      input.focus();
      return;
    }
    err.hidden = true;
    input.removeAttribute("aria-invalid");
    input.value = "";
    if (narrow.matches) $("queue-disclosure").open = false;
    writeHash({ ...state, empty: false, c: value, force: false });
  });
  narrow.addEventListener("change", syncDisclosure);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", forceRedraw);
  matchMedia("(forced-colors: active)").addEventListener("change", forceRedraw);
  let pending = false;
  new ResizeObserver(() => {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => ((pending = false), redrawAll()));
  }).observe($("panel"));
  window.addEventListener("hashchange", onHash);
  syncDisclosure();
  onHash();
}

start().catch((e) => setStatus(`The prototype could not start: ${e.message}`, "error"));
