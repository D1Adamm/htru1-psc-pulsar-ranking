// Side panel controller. Talks only to the content script in the active PSC tab;
// it makes no network requests itself (its CSP allows connect-src 'self' only).
//
// Milestone 3: the hybrid_E2 model loads when the panel opens and scores every
// supported candidate automatically, under the coverage policy in analysis.js.

import reference from "../core/reference_v1.json" with { type: "json" };
import scoreReference from "../core/score_reference_v1.json" with { type: "json" };
import { analyzePayload } from "../core/analysis.js";
import { PSC_ORIGIN, isPlotId } from "../core/detect.js";
import { loadHybridE2 } from "./hybrid_runtime.js";
import { el, renderResult } from "./render.js";

const $ = (id) => document.getElementById(id);
// In memory only, cleared when the panel closes. `shown` is the plot whose results are
// on screen. `generation` increases with every request, so a slower, older request can
// never overwrite a newer one.
const state = { tabId: null, pageUrl: null, selected: null, shown: null, generation: 0, payloads: new Map(), analyses: new Map() };
const model = { status: "loading", id: null, loadMs: null, error: null, promise: null };
const MAX_CHIPS = 100;

function startModel() {
  model.status = "loading";
  model.promise = loadHybridE2().then(
    ({ id, loadMs }) => Object.assign(model, { status: "ready", id, loadMs, error: null }),
    (error) => Object.assign(model, { status: "failed", id: null, error: error.message }),
  );
  return model.promise;
}

function clearResult() {
  $("result").hidden = true;
  state.shown = null;
}

function setStatus(message, isError = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", isError);
}

async function activeTab() {
  const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  return tab;
}

const onPsc = (tab) => typeof tab?.url === "string" && tab.url.startsWith(`${PSC_ORIGIN}/`);

async function askTab(message) {
  try {
    return await chrome.tabs.sendMessage(state.tabId, message);
  } catch {
    return { ok: false, error: "The extension cannot reach this tab. Reload the PSC page and try again." };
  }
}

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
    setStatus(reply?.error || "No response from the PSC page.", true);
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

/** Analyze a payload with the model if it is available; `null` scorer means indicators only. */
async function analyzeWithModel(id, payload, { computeWithheld = false } = {}) {
  if (model.status === "loading") await model.promise;
  const scorerId = model.status === "ready" ? model.id : null;
  const key = `${id}|${scorerId}|${computeWithheld}`;
  if (state.analyses.has(key)) return state.analyses.get(key);
  const started = performance.now();
  const result = await analyzePayload(payload, reference, { scorerId: scorerId ?? undefined, scoreReference, computeWithheld });
  result.totalMs = performance.now() - started;
  result.model = { status: model.status, loadMs: model.loadMs };
  if (!scorerId) result.score = { available: false, reason: `No model score: ${model.error ?? "the model is not loaded"}.` };
  state.analyses.set(key, result);
  return result;
}

async function analyze(id, { computeWithheld = false } = {}) {
  id = String(id).trim();
  if (!isPlotId(id)) {
    setStatus("A plot ID is digits only.", true);
    return;
  }
  if (state.tabId === null || !onPsc(await activeTab())) {
    setStatus("Switch to a pulsars.nanograv.org tab first; the plot is fetched through it with your sign-in.", true);
    return;
  }
  const generation = ++state.generation;
  const current = () => generation === state.generation;
  state.selected = id;
  document.querySelectorAll("#detected button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === id)));
  if (state.shown !== id) clearResult(); // never leave another plot's results under this one's status
  if (!state.payloads.has(id)) {
    setStatus(`Fetching plot ${id} from PSC…`);
    const reply = await askTab({ type: "psc:fetch-plot", id });
    if (!current()) return; // the user moved on while this was loading
    if (!reply?.ok) {
      setStatus(`Plot ${id}: ${reply?.error || "fetch failed."}`, true);
      return;
    }
    state.payloads.set(id, reply.payload);
  }
  setStatus(model.status === "loading" ? `Analyzing plot ${id} (loading the model)…` : `Analyzing plot ${id}…`);
  let result;
  try {
    result = await analyzeWithModel(id, state.payloads.get(id), { computeWithheld });
  } catch (error) {
    if (current()) setStatus(`Plot ${id} could not be analyzed. ${error.message}`, true);
    return;
  }
  if (!current()) return;
  show(id, result);
}

function show(id, result) {
  renderResult(id, result, { onComputeAnyway: () => analyze(id, { computeWithheld: true }) });
  state.shown = id;
  window.__pscLast = { id, score: result.score, totalMs: result.totalMs, model: result.model }; // read by test harnesses only
  setStatus(`Showing plot ${id}.`);
}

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
  if (params.get("scorer") === "indicators-only") Object.assign(model, { status: "failed", error: "turned off in this preview" });
  else await startModel();
  const id = `synthetic: ${found.name}`;
  const render = async (computeWithheld) => {
    const result = await analyzeWithModel(id, payload, { computeWithheld });
    renderResult(id, result, { onComputeAnyway: () => render(true) });
    window.__pscPreviewResult = { score: result.score, totalMs: result.totalMs, model: result.model }; // read by browser checks
    setStatus(`Synthetic preview (${found.name}). Not PSC data.`);
  };
  await render(false);
} else {
  startModel();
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
