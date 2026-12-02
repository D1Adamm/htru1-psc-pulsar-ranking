// Content script on pulsars.nanograv.org: detect plot IDs and fetch plot JSON.
//
// The fetch runs here, in the PSC page's own origin, so it uses the reviewer's
// existing PSC sign-in and nothing else. It requests only
// https://pulsars.nanograv.org/api/psrsearch/plots/<id>/json, one plot at a time,
// when the side panel asks. The JSON goes back to the side panel and nowhere else.
(() => {
  if (window.__pscAssistantLoaded) return;
  window.__pscAssistantLoaded = true;

  let detectModule;
  const load = () => (detectModule ??= import(chrome.runtime.getURL("src/core/detect.js")));

  function pageSignals() {
    const attr = (e) => e.getAttribute("href") || e.getAttribute("src") || e.getAttribute("data-href") || "";
    const links = Array.from(document.querySelectorAll("a[href], img[src], iframe[src], [data-href]"), attr).slice(0, 3000);
    const dataIds = Array.from(document.querySelectorAll("[data-plot-id], [data-plotid]"), (e) => e.dataset.plotId ?? e.dataset.plotid).slice(0, 300);
    const text = (document.body?.innerText || "").slice(0, 30000);
    return { url: location.href, links, dataIds, text };
  }

  let lastKey = "";
  async function detect() {
    const { extractPlotIds } = await load();
    const candidates = extractPlotIds(pageSignals());
    const key = JSON.stringify([location.href, candidates]);
    if (key !== lastKey) {
      lastKey = key;
      chrome.runtime.sendMessage({ type: "psc:detected", url: location.href, candidates }).catch(() => {});
    }
    return candidates;
  }

  // Milestone 4: each fetch can be cancelled by the panel (psc:cancel-fetch) and times
  // out on its own. Replies say whether a failure is transient, so the panel retries
  // only those (network errors, timeouts, HTTP 408/425/429/5xx), never sign-in errors.
  const FETCH_TIMEOUT_MS = 20000;
  const MAX_RESPONSE_CHARS = 32 * 1024 * 1024; // largest real plot JSON is about 1 MB
  const TRANSIENT = new Set([408, 425, 429, 500, 502, 503, 504]);
  const controllers = new Map(); // requestId -> AbortController
  const validRequestId = (value) => typeof value === "string" && /^[\w-]{1,64}$/.test(value);

  async function fetchPlot(id, requestId) {
    const { plotJsonUrl } = await load();
    let url;
    try {
      url = plotJsonUrl(id);
    } catch (error) {
      return { ok: false, error: error.message };
    }
    const controller = new AbortController();
    if (requestId) controllers.set(requestId, controller);
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(FETCH_TIMEOUT_MS)]);
    try {
      const response = await fetch(url, { credentials: "same-origin", cache: "no-store", headers: { Accept: "application/json" }, signal });
      if (response.status === 401 || response.status === 403) {
        return { ok: false, status: response.status, error: "PSC refused the request. Sign in with an account that can view this candidate." };
      }
      if (!response.ok) return { ok: false, status: response.status, transient: TRANSIENT.has(response.status), error: `PSC returned HTTP ${response.status}.` };
      if (!(response.headers.get("content-type") || "").includes("json")) {
        return { ok: false, error: "PSC did not return JSON. You may need to sign in." };
      }
      if (Number(response.headers.get("content-length")) > MAX_RESPONSE_CHARS) return { ok: false, error: "PSC's reply is too large to analyze." };
      const text = await response.text();
      if (text.length > MAX_RESPONSE_CHARS) return { ok: false, error: "PSC's reply is too large to analyze." };
      try {
        return { ok: true, payload: JSON.parse(text) };
      } catch {
        return { ok: false, error: "PSC returned malformed JSON." };
      }
    } catch (error) {
      if (controller.signal.aborted) return { ok: false, aborted: true, error: "Cancelled." };
      if (error.name === "TimeoutError") return { ok: false, transient: true, error: `PSC did not answer within ${FETCH_TIMEOUT_MS / 1000} s.` };
      return { ok: false, transient: true, error: `Request failed: ${error.message}` };
    } finally {
      if (requestId) controllers.delete(requestId);
    }
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id || !message) return false;
    if (message.type === "psc:get-candidates") {
      detect().then((candidates) => sendResponse({ ok: true, url: location.href, candidates }));
      return true;
    }
    if (message.type === "psc:fetch-plot") {
      fetchPlot(message.id, validRequestId(message.requestId) ? message.requestId : null).then(sendResponse);
      return true;
    }
    if (message.type === "psc:cancel-fetch") {
      if (validRequestId(message.requestId)) controllers.get(message.requestId)?.abort();
      return false;
    }
    return false;
  });

  // Re-detect when the page changes, including single-page navigation.
  let timer;
  const schedule = () => {
    clearTimeout(timer);
    timer = setTimeout(detect, 400);
  };
  new MutationObserver(schedule).observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", schedule);
  window.addEventListener("hashchange", schedule);
  detect();
})();
