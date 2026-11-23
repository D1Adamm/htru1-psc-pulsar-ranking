// Side panel controller. Talks only to the content script in the active PSC tab;
// it makes no network requests itself (its CSP allows connect-src 'self' only).

import reference from "../core/reference_v1.json" with { type: "json" };
import { analyzePayload } from "../core/analysis.js";
import { PSC_ORIGIN, isPlotId } from "../core/detect.js";
import { el, renderResult } from "./render.js";

const $ = (id) => document.getElementById(id);
const state = { tabId: null, selected: null, results: new Map() }; // in memory only, cleared when the panel closes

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
  box.replaceChildren(
    ...candidates.slice(0, 12).map(({ id, sources }) =>
      el("button", { type: "button", "data-id": id, "aria-pressed": String(id === state.selected), title: `Found via ${sources.join("; ")}` }, [
        `${id} `,
        el("small", { text: sources.some((s) => s.startsWith("page URL")) ? "(this page)" : "" }),
      ]),
    ),
  );
  box.querySelectorAll("button").forEach((button) => button.addEventListener("click", () => analyze(button.dataset.id)));
}

async function refresh() {
  const tab = await activeTab();
  state.tabId = tab?.id ?? null;
  if (!onPsc(tab)) {
    renderCandidates([]);
    setStatus("Open a candidate page on pulsars.nanograv.org to use the assistant.");
    return;
  }
  const reply = await askTab({ type: "psc:get-candidates" });
  if (!reply?.ok) {
    setStatus(reply?.error || "No response from the PSC page.", true);
    return;
  }
  renderCandidates(reply.candidates);
  if (!reply.candidates.length) {
    setStatus("No plot ID found on this page. Enter one below.");
    return;
  }
  setStatus(`Found ${reply.candidates.length} plot ID${reply.candidates.length > 1 ? "s" : ""} on this page.`);
  if (reply.candidates.length === 1 && !state.selected) analyze(reply.candidates[0].id);
}

async function analyze(id) {
  id = String(id).trim();
  if (!isPlotId(id)) {
    setStatus("A plot ID is digits only.", true);
    return;
  }
  if (state.tabId === null || !onPsc(await activeTab())) {
    setStatus("Switch to a pulsars.nanograv.org tab first; the plot is fetched through it with your sign-in.", true);
    return;
  }
  state.selected = id;
  document.querySelectorAll("#detected button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === id)));
  if (!state.results.has(id)) {
    setStatus(`Fetching plot ${id} from PSC…`);
    const reply = await askTab({ type: "psc:fetch-plot", id });
    if (!reply?.ok) {
      setStatus(reply?.error || "Fetch failed.", true);
      return;
    }
    try {
      state.results.set(id, await analyzePayload(reply.payload, reference));
    } catch (error) {
      setStatus(`Plot ${id} could not be analyzed: ${error.message}`, true);
      return;
    }
  }
  renderResult(id, state.results.get(id));
  setStatus(`Showing plot ${id}.`);
}

$("manual").addEventListener("submit", (event) => {
  event.preventDefault();
  analyze($("plot-id").value);
});

// Synthetic preview for UI work without PSC access: sidepanel.html?preview=<case name>.
// Uses the committed synthetic fixtures only; no tab or network access.
const preview = new URLSearchParams(location.search).get("preview");
if (preview) {
  const { default: fixtures } = await import("../../tests/fixtures/features_v1.json", { with: { type: "json" } });
  const found = fixtures.cases.find((c) => c.name === preview) ?? fixtures.cases[0];
  renderResult(`synthetic: ${found.name}`, await analyzePayload(found.payload, reference));
  setStatus(`Synthetic preview (${found.name}). Not PSC data.`);
} else {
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
