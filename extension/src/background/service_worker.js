// Background service worker: opens the side panel from the toolbar button and shows
// how many plot IDs were detected on the current PSC tab. It handles no PSC data.

const enablePanelOnClick = () =>
  chrome.sidePanel?.setPanelBehavior({ openPanelOnActionClick: true }).catch((error) => console.warn(error));

chrome.runtime.onInstalled.addListener(enablePanelOnClick);
chrome.runtime.onStartup.addListener(enablePanelOnClick);

chrome.runtime.onMessage.addListener((message, sender) => {
  if (sender.id !== chrome.runtime.id || message?.type !== "psc:detected" || sender.tab?.id === undefined) return;
  const count = Array.isArray(message.candidates) ? message.candidates.length : 0;
  chrome.action.setBadgeText({ tabId: sender.tab.id, text: count ? String(Math.min(count, 99)) : "" });
  chrome.action.setBadgeBackgroundColor({ tabId: sender.tab.id, color: "#3b5bdb" });
});
