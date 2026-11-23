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

  async function fetchPlot(id) {
    const { plotJsonUrl } = await load();
    let url;
    try {
      url = plotJsonUrl(id);
    } catch (error) {
      return { ok: false, error: error.message };
    }
    try {
      const response = await fetch(url, { credentials: "same-origin", cache: "no-store", headers: { Accept: "application/json" } });
      if (response.status === 401 || response.status === 403) {
        return { ok: false, status: response.status, error: "PSC refused the request. Sign in with an account that can view this candidate." };
      }
      if (!response.ok) return { ok: false, status: response.status, error: `PSC returned HTTP ${response.status}.` };
      if (!(response.headers.get("content-type") || "").includes("json")) {
        return { ok: false, error: "PSC did not return JSON. You may need to sign in." };
      }
      return { ok: true, payload: await response.json() };
    } catch (error) {
      return { ok: false, error: `Request failed: ${error.message}` };
    }
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id || !message) return false;
    if (message.type === "psc:get-candidates") {
      detect().then((candidates) => sendResponse({ ok: true, url: location.href, candidates }));
      return true;
    }
    if (message.type === "psc:fetch-plot") {
      fetchPlot(message.id).then(sendResponse);
      return true;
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
