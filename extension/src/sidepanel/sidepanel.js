// Side panel controller. Talks only to the content script in the active PSC tab;
// it makes no network requests itself (its CSP allows connect-src 'self' only).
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
import { loadDeployedModel } from "./model_runtime.js";
import { el, renderDiagnostics, renderResult } from "./render.js";

const $ = (id) => document.getElementById(id);
// `shown` is the plot whose results are on screen. `generation` increases with every
// request, so a slower, older request can never overwrite a newer one; `controller`
// cancels the request the reviewer moved away from.
const state = { tabId: null, pageUrl: null, selected: null, shown: null, generation: 0, controller: null };
const MAX_CHIPS = 100;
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

function clearResult() {
  $("result").hidden = true;
  state.shown = null;
}

function setStatus(message, { error = false, retry = null } = {}) {
  $("status").textContent = message;
  $("status").classList.toggle("error", error);
  $("retry").hidden = !retry;
  $("retry").onclick = retry;
}

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  return tab;
}

const onPsc = (tab) => typeof tab?.url === "string" && tab.url.startsWith(`${PSC_ORIGIN}/`);

function renderCandidates(candidates) {
  const box = $("detected");
  const extra = candidates.length - MAX_CHIPS;
  box.replaceChildren(
    ...candidates.slice(0, MAX_CHIPS).map(({ id, sources }) =>
      el("button", { type: "button", "data-id": id, "aria-pressed": String(id === state.selected), title: `Found via ${sources.join("; ")}` }, [
        `${id} `,
        el("small", { text: sources.some((s) => s.startsWith("page URL")) ? "(this page)" : "" }),
      ]),
    ),
  );
  if (extra > 0) box.append(el("small", { text: `+${extra} more on this page; type an ID below to analyze one of them.` }));
  box.querySelectorAll("button").forEach((button) => button.addEventListener("click", () => analyze(button.dataset.id)));
}

const ownPlot = (candidates) => candidates.find((c) => c.sources.some((s) => s.startsWith("page URL")));

async function refresh() {
  const tab = await activeTab();
  state.tabId = tab?.id ?? null;
  if (!onPsc(tab)) {
    renderCandidates([]);
    setStatus(`Open a candidate page on pulsars.nanograv.org to use the assistant.${state.shown ? ` Still showing plot ${state.shown}.` : ""}`);
    return;
  }
  const reply = await askTab({ type: "psc:get-candidates" });
  if (!reply?.ok) {
    setStatus(reply?.error || "No response from the PSC page.", { error: true, retry: refresh });
    return;
  }
  const pageChanged = reply.url !== state.pageUrl;
  state.pageUrl = reply.url;
  renderCandidates(reply.candidates);
  // A candidate page (/plots/view/<id>) always shows its own plot, including after
  // navigating from another candidate page in the same tab (found in live testing).
  const own = ownPlot(reply.candidates);
  if (own && (pageChanged || !state.selected) && own.id !== state.shown) {
    analyze(own.id);
    return;
  }
  if (!reply.candidates.length) {
    setStatus("No plot ID found on this page. Enter one below.");
    return;
  }
  setStatus(`Found ${reply.candidates.length} plot ID${reply.candidates.length > 1 ? "s" : ""} on this page.${state.shown ? ` Still showing plot ${state.shown}.` : ""}`);
  if (reply.candidates.length === 1 && !state.selected) analyze(reply.candidates[0].id);
}

function failureMessage(id, error) {
  const tried = error?.transient ? ` (tried ${RETRIES + 1} times)` : "";
  return `Plot ${id}: ${error?.message || "the analysis failed."}${tried}`;
}

async function analyze(id, { computeWithheld = false } = {}) {
  id = String(id).trim();
  if (!isPlotId(id)) {
    setStatus("A plot ID is digits only.", { error: true });
    return;
  }
  if (state.tabId === null || !onPsc(await activeTab())) {
    setStatus("Switch to a pulsars.nanograv.org tab first; the plot is fetched through it with your sign-in.", { error: true });
    return;
  }
  const generation = ++state.generation;
  const current = () => generation === state.generation;
  state.controller?.abort(); // the reviewer moved on: stop waiting for the previous plot
  const controller = new AbortController();
  state.controller = controller;
  state.selected = id;
  document.querySelectorAll("#detected button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === id)));
  if (state.shown !== id) clearResult(); // never leave another plot's results under this one's status
  const loading = models.status().status === "loading" ? " (loading the model)" : "";
  setStatus(service.cached(id) ? `Analyzing plot ${id}${loading}…` : `Fetching plot ${id} from PSC${loading}…`);
  let result;
  try {
    result = await service.analyze(id, { computeWithheld, signal: controller.signal });
  } catch (error) {
    if (isAbort(error) || !current()) return;
    setStatus(failureMessage(id, error), { error: true, retry: () => analyze(id, { computeWithheld }) });
    return;
  }
  if (!current()) return;
  show(id, result, () => analyze(id, { computeWithheld: true }));
}

async function retryModel() {
  setStatus("Loading the model…");
  await models.retry();
  if (state.selected) analyze(state.selected);
  else setStatus(models.status().status === "ready" ? "Model loaded." : `The model did not load: ${models.status().error}`, { error: models.status().status !== "ready" });
}

function show(id, result, onComputeAnyway) {
  result.model = models.status();
  try {
    renderResult(id, result, { onComputeAnyway, onRetryModel: result.model.status === "failed" ? retryModel : null });
  } catch (error) {
    diagnostics.record({ kind: "error", stage: "render", message: error.message });
    setStatus(`Plot ${id} was analyzed but could not be displayed: ${error.message}`, { error: true });
    return;
  }
  state.shown = id;
  window.__pscLast = { id, score: result.score, totalMs: result.timing?.totalMs, timing: result.timing, cache: result.cache, model: result.model }; // read by test harnesses only
  setStatus(`Showing plot ${id}.`);
  updateDiagnostics();
}

// --- Local performance diagnostics ------------------------------------------------------

function diagnosticsSnapshot() {
  const heap = performance.memory ? { usedMB: performance.memory.usedJSHeapSize / 2 ** 20, limitMB: performance.memory.jsHeapSizeLimit / 2 ** 20 } : null;
  return { summary: diagnostics.summary(), caches: service.stats(), model: models.status(), inflight: requester.inflightCount(), heap };
}

function updateDiagnostics() {
  if ($("diagnostics").open) renderDiagnostics($("diagnostics-body"), diagnosticsSnapshot());
}

window.__pscDiagnostics = diagnosticsSnapshot; // read by test harnesses only
$("diagnostics").addEventListener("toggle", updateDiagnostics);
$("clear-cache").addEventListener("click", () => {
  service.invalidate();
  diagnostics.record({ kind: "cache-cleared" });
  updateDiagnostics();
});
$("reload-model").addEventListener("click", async () => {
  $("reload-model").disabled = true;
  const scorer = await models.replace();
  if (scorer) service.retainModel(scorer);
  $("reload-model").disabled = false;
  updateDiagnostics();
});

$("manual").addEventListener("submit", (event) => {
  event.preventDefault();
  analyze($("plot-id").value);
});

// Synthetic preview for UI work without PSC access: sidepanel.html?preview=<case name>.
// Uses the committed synthetic fixtures only; no tab or network access. The model runs
// as it does live; add &scorer=indicators-only to turn it off, and &telescope=<name> or
// &band=<lo>-<hi> to try the coverage policy.
const params = new URLSearchParams(location.search);
const preview = params.get("preview");
if (preview) {
  const { default: fixtures } = await import("../../tests/fixtures/features_v1.json", { with: { type: "json" } });
  const found = fixtures.cases.find((c) => c.name === preview) ?? fixtures.cases[0];
  const payload = structuredClone(found.payload);
  if (params.get("telescope")) payload.meta.telescope = params.get("telescope");
  if (params.get("band")) [payload.meta.lowfreq, payload.meta.highfreq] = params.get("band").split("-").map(Number);
  const modelOff = params.get("scorer") === "indicators-only";
  service = makeService(async () => structuredClone(payload), modelOff ? { getScorer: async () => null, unavailable: () => "turned off in this preview" } : {});
  const id = `synthetic: ${found.name}`;
  const render = async (computeWithheld) => {
    const result = await service.analyze(id, { computeWithheld });
    result.model = models.status();
    renderResult(id, result, { onComputeAnyway: () => render(true) });
    window.__pscPreviewResult = { score: result.score, totalMs: result.timing.totalMs, timing: result.timing, model: result.model }; // read by browser checks
    setStatus(`Synthetic preview (${found.name}). Not PSC data.`);
    updateDiagnostics();
  };
  await render(false);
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
