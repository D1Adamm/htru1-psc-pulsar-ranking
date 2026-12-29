// Side panel controller. Talks only to the content script in the active PSC tab;
// it makes no network requests itself (its CSP allows connect-src 'self' only).
//
// Milestone 7: one screen and an All details sheet, drawn by render.js; the graph is in
// lines.js. This file only runs the flow.
//
// Milestone 4 layout (see extension/MILESTONE4.md):
//   core/requests.js       de-duplicated, cancellable plot requests with timeouts and retries
//   core/service.js        plot ID -> analysis, with bounded in-memory LRU caches
//   core/model_manager.js  one model session per panel, retried after failures
//   core/diagnostics.js    local timings shown under "Performance diagnostics"
// This file wires them to the DOM and to the browser tab.

import reference from "../core/reference_v1.json" with { type: "json" };
import { PSC_ORIGIN, isPlotId } from "../core/detect.js";
import { createDiagnostics } from "../core/diagnostics.js";
import { createModelManager } from "../core/model_manager.js";
import { createRequester, isAbort } from "../core/requests.js";
import { createAnalysisService } from "../core/service.js";
import { DEPLOYED_MODEL } from "../core/model_config.js";
import { loadDeployedModel } from "./model_runtime.js";
import { initPanel, openDetails, redraw, refreshDiagnostics, setCandidates, showGraph, showLoading, showMessage, showResult } from "./render.js";

const $ = (id) => document.getElementById(id);
// `shown` is the plot whose results are on screen. `generation` increases with every
// request, so a slower, older request can never overwrite a newer one; `controller`
// cancels the request the reviewer moved away from.
const state = { tabId: null, pageUrl: null, selected: null, shown: null, generation: 0, controller: null };
const MAX_CANDIDATES = 100;
const RETRIES = 2;

const diagnostics = createDiagnostics();
const models = createModelManager({ load: loadDeployedModel, onEvent: (e) => diagnostics.record(e) });

async function askTab(message, tabId = state.tabId) {
  try {
    return await chrome.tabs.sendMessage(tabId, message);
  } catch {
    return { ok: false, error: "The extension cannot reach this tab. Reload the PSC page and try again." };
  }
}

let requestSeq = 0;
/** One attempt: ask the PSC tab's content script for the plot JSON; cancellable. */
async function transport(id, { signal }) {
  const requestId = `r${++requestSeq}`;
  const tabId = state.tabId;
  const cancel = () => chrome.tabs.sendMessage(tabId, { type: "psc:cancel-fetch", requestId }).catch(() => {});
  signal.addEventListener("abort", cancel, { once: true });
  try {
    return (await askTab({ type: "psc:fetch-plot", id, requestId }, tabId)) ?? { ok: false, error: "No response from the PSC page." };
  } finally {
    signal.removeEventListener("abort", cancel);
  }
}

const requester = createRequester({ transport, retries: RETRIES, onEvent: (e) => diagnostics.record(e) });

function makeService(fetchPlot, { getScorer = () => models.get(), unavailable = () => models.status().error ?? "the model is not loaded" } = {}) {
  // The held-out score reference comes with the loaded model (core/model_loader.js).
  return createAnalysisService({ reference, scoreReference: null, fetchPlot, getScorer, scorerUnavailableReason: unavailable, diagnostics });
}
let service = makeService((id, { signal }) => requester.request(id, { signal }));

/** Training medians per class for one feature (the comparison-ruler marks). */
function medians(survey, feature) {
  const m = reference.feature_medians?.[survey];
  return m ? { known_pulsar: m.known_pulsar?.[feature], rfi: m.rfi?.[feature], noise: m.noise?.[feature] } : null;
}

/** Show a message in place of a result (no PSC page, no plot, a failure). */
function setStatus(title, { text = "", error = false, retry = null } = {}) {
  showMessage({ title, text, error, retry });
  state.shown = null;
}

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  return tab;
}

const onPsc = (tab) => typeof tab?.url === "string" && tab.url.startsWith(`${PSC_ORIGIN}/`);

function renderCandidates(candidates) {
  setCandidates(candidates.slice(0, MAX_CANDIDATES).map(({ id, sources }) => ({ id, own: sources.some((x) => x.startsWith("page URL")) })));
}

const ownPlot = (candidates) => candidates.find((c) => c.sources.some((s) => s.startsWith("page URL")));

async function refresh() {
  const tab = await activeTab();
  state.tabId = tab?.id ?? null;
  if (!onPsc(tab)) {
    renderCandidates([]);
    if (!state.shown) setStatus("No PSC page in this tab", { text: "Open a candidate page on pulsars.nanograv.org and the assistant analyzes its plot." });
    return;
  }
  const reply = await askTab({ type: "psc:get-candidates" });
  if (!reply?.ok) {
    if (!state.shown) setStatus("Can't read this PSC page", { text: reply?.error || "No response from the PSC page.", error: true, retry: refresh });
    return;
  }
  const pageChanged = reply.url !== state.pageUrl;
  state.pageUrl = reply.url;
  // A new page in the same tab (e.g. Grade a plot moving to the next plot) starts a
  // fresh choice; otherwise the panel kept showing the previous plot (live test 2026-12-15).
  if (pageChanged) state.selected = null;
  renderCandidates(reply.candidates);
  // A candidate page (/plots/view/<id>) always shows its own plot, including after
  // navigating from another candidate page in the same tab (found in live testing).
  const own = ownPlot(reply.candidates);
  if (own && (pageChanged || !state.selected) && own.id !== state.shown) {
    analyze(own.id);
    return;
  }
  if (!reply.candidates.length) {
    if (!state.shown) setStatus("No candidate on this page", { text: "Open a PSC candidate page, or look up a plot by its ID." });
    return;
  }
  if (reply.candidates.length === 1 && !state.selected) analyze(reply.candidates[0].id);
  else if (!state.shown && !state.selected) setStatus(`${reply.candidates.length} plots on this page`, { text: "Pick one with the arrows above, or look up a plot by its ID." });
}

function failureMessage(id, error) {
  const tried = error?.transient ? ` (tried ${RETRIES + 1} times)` : "";
  return `${error?.message || "The analysis failed."}${tried}`;
}

const failureTitle = (error) => (error?.status === 403 ? "Sign-in needed" : error?.status === 404 ? "Plot not found" : `This plot can't be analyzed`);

async function analyze(id, { computeWithheld = false } = {}) {
  id = String(id).trim();
  if (!isPlotId(id)) {
    setStatus("A plot ID is digits only", { text: `“${id.slice(0, 40)}” is not a PSC plot ID.`, error: true });
    return;
  }
  if (state.tabId === null || !onPsc(await activeTab())) {
    setStatus("Switch to a PSC tab first", { text: "The plot is fetched through a pulsars.nanograv.org tab, with your sign-in.", error: true });
    return;
  }
  const generation = ++state.generation;
  const current = () => generation === state.generation;
  state.controller?.abort(); // the reviewer moved on: stop waiting for the previous plot
  const controller = new AbortController();
  state.controller = controller;
  state.selected = id;
  const loading = models.status().status === "loading" ? " The model is still loading." : "";
  if (state.shown !== id || !computeWithheld) showLoading(id, service.cached(id) ? `Analyzing it in this browser.${loading}` : `Fetching its arrays from PSC, then analyzing them in this browser.${loading}`);
  state.shown = null;
  let result;
  try {
    result = await service.analyze(id, { computeWithheld, signal: controller.signal });
  } catch (error) {
    if (isAbort(error) || !current()) return;
    setStatus(failureTitle(error), { text: `Plot ${id}: ${failureMessage(id, error)}`, error: true, retry: () => analyze(id, { computeWithheld }) });
    return;
  }
  if (!current()) return;
  await show(id, result, () => analyze(id, { computeWithheld: true }));
}

async function retryModel() {
  await models.retry();
  if (state.selected) analyze(state.selected);
  return models.status().status === "ready" ? "Model loaded." : `The model did not load: ${models.status().error}`;
}

/** What the views need beyond the result: the loaded model's stacker and reference. */
async function contextFor(result, onComputeAnyway) {
  const scorer = models.status().status === "ready" ? await models.get() : null;
  const status = models.status();
  return {
    stacker: scorer?.stacker ?? null,
    scoreReference: scorer?.scoreReference ?? null,
    artifacts: scorer?.artifacts ?? null,
    medians,
    trainingRanges: reference.surveys,
    model: { ...status, isRollback: status.id !== null && status.id !== DEPLOYED_MODEL.scorer },
    onComputeAnyway,
    onRetryModel: status.status === "failed" ? retryModel : null,
    diagnostics: diagnosticsSnapshot,
  };
}

async function show(id, result, onComputeAnyway) {
  result.model = models.status();
  try {
    showResult(id, result, await contextFor(result, onComputeAnyway));
  } catch (error) {
    diagnostics.record({ kind: "error", stage: "render", message: error.message });
    setStatus("Analyzed, but not displayed", { text: `Plot ${id} was analyzed but could not be displayed: ${error.message}`, error: true });
    return;
  }
  state.shown = id;
  window.__pscLast = { id, score: result.score, totalMs: result.timing?.totalMs, timing: result.timing, cache: result.cache, model: result.model }; // read by test harnesses only
}

// --- Local performance diagnostics ------------------------------------------------------

function diagnosticsSnapshot() {
  const heap = performance.memory ? { usedMB: performance.memory.usedJSHeapSize / 2 ** 20, limitMB: performance.memory.jsHeapSizeLimit / 2 ** 20 } : null;
  return { summary: diagnostics.summary(), caches: service.stats(), model: models.status(), inflight: requester.inflightCount(), heap };
}

window.__pscDiagnostics = diagnosticsSnapshot; // read by test harnesses only

// --- Theme (for this panel session only: the extension persists nothing) --------------

function applyTheme(theme) {
  if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
  else delete document.documentElement.dataset.theme;
  redraw(); // canvases read their colours at draw time
}

initPanel({
  // In the synthetic preview, the candidate bar steps through the fixture cases instead.
  analyze: (id) => (String(id).startsWith("synthetic-") ? previewCase(String(id).slice("synthetic-".length)) : analyze(id)),
  theme: applyTheme,
  clearCache: () => {
    service.invalidate();
    diagnostics.record({ kind: "cache-cleared" });
    refreshDiagnostics();
  },
  reloadModel: async () => {
    const scorer = await models.replace();
    if (scorer) service.retainModel(scorer);
    refreshDiagnostics();
    if (state.selected) analyze(state.selected);
    return scorer ? "Model reloaded." : `The model did not load: ${models.status().error}`;
  },
});

// Synthetic preview for UI work without PSC access: sidepanel.html?preview=<case name>.
// Uses the committed synthetic fixtures only; no tab or network access. The model runs
// as it does live; add &scorer=indicators-only to turn it off, &telescope=<name> or
// &band=<lo>-<hi> to try the coverage policy, and &theme=light|dark, &graph=time|band|profile|dm,
// &sec=top|<details section> or &force=1 (compute a withheld score) for screenshots.
const params = new URLSearchParams(location.search);
const preview = params.get("preview");
function previewCase(name) {
  params.set("preview", name);
  params.delete("force");
  location.search = params.toString();
}
if (preview) {
  const { default: fixtures } = await import("../../tests/fixtures/features_v1.json", { with: { type: "json" } });
  const found = fixtures.cases.find((c) => c.name === preview) ?? fixtures.cases[0];
  const payload = structuredClone(found.payload);
  payload.meta = { lowdm: 0, highdm: 100, ...payload.meta }; // the older fixtures give no DM range
  if (params.get("telescope")) payload.meta.telescope = params.get("telescope");
  if (params.get("band")) [payload.meta.lowfreq, payload.meta.highfreq] = params.get("band").split("-").map(Number);
  const modelOff = params.get("scorer") === "indicators-only";
  service = makeService(async () => structuredClone(payload), modelOff ? { getScorer: async () => null, unavailable: () => "turned off in this preview" } : {});
  applyTheme(params.get("theme"));
  const id = `synthetic-${found.name}`;
  setCandidates(fixtures.cases.map((c) => ({ id: `synthetic-${c.name}`, own: c.name === found.name })));
  const render = async (computeWithheld) => {
    const result = await service.analyze(id, { computeWithheld });
    result.model = models.status();
    state.shown = id;
    showResult(id, result, await contextFor(result, () => render(true)));
    window.__pscPreviewResult = { score: result.score, totalMs: result.timing.totalMs, timing: result.timing, model: result.model }; // read by browser checks
  };
  await models.get();
  await render(params.get("force") === "1");
  if (params.get("graph")) showGraph(params.get("graph"));
  if (params.get("sec")) openDetails(params.get("sec") === "top" ? null : params.get("sec"));
} else {
  models.get(); // warm start: load the model while the reviewer picks a candidate
  chrome.runtime.onMessage.addListener((message, sender) => {
    if (sender.id === chrome.runtime.id && message?.type === "psc:detected" && sender.tab?.id === state.tabId) refresh();
  });
  chrome.tabs.onActivated.addListener(() => {
    state.selected = null;
    refresh();
  });
  chrome.tabs.onUpdated.addListener((tabId, info) => {
    if (tabId === state.tabId && info.status === "complete") refresh();
  });
  refresh();
}
