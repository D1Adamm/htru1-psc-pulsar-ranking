// Find PSC plot IDs on a page. Pure: takes strings, returns candidates.
//
// Verified live on 2026-12-01 against signed-in PSRsearch pages:
//   candidate page     /psrsearch/plots/view/<id>
//   on that page       /psrsearch/plots/json/<id>, /plots/presto/<id>,
//                      /plots/grade/plot/<id>, hub notebooks with ?p.plot_id=<id>
//   grading page       /psrsearch/plots/grade/psc-survey/<survey>/<id> (seen live 2026-12-15)
//   activity/search    tables linking to /psrsearch/plots/view/<id>
// Other signals (data attributes, "Plot ID: <id>" labels) are kept as fallbacks, and
// the side panel also accepts a plot ID typed by the user.

export const PSC_ORIGIN = "https://pulsars.nanograv.org";
export const PLOT_JSON_PATH = (id) => `/api/psrsearch/plots/${id}/json`;

const ID = "(\\d{4,10})";
const PATTERNS = [
  // /psrsearch/plots/view/123, /plots/grade/plot/123, /plots/grade/psc-survey/gbncc/123, /api/psrsearch/plots/123/json, /plot/123
  // Only these routes: /psrsearch/activity/plots/<category>/<member number> must not match.
  { source: "plot path", re: new RegExp(`/plots?/(?:(?:view|json|presto|post|grade/plot|grade/[\\w-]+/[\\w.-]+)/)?${ID}(?:[/?#.]|$)`, "gi") },
  // ?plot_id=123, ?p.plot_id=123 (PSC hub notebooks), ?pid=123, ?plot=123, ?candidate=123
  { source: "query parameter", re: new RegExp(`[?&#](?:p\\.)?(?:plot_?id|pid|plot|candidate_?id|candidate)=${ID}\\b`, "gi") },
];
const TEXT_PATTERN = new RegExp(`\\bplot\\s*(?:id)?\\s*[:#]\\s*${ID}\\b`, "gi");

/** True when a value is a plausible plot ID (digits only). */
export function isPlotId(value) {
  return typeof value === "string" ? /^\d{1,10}$/.test(value) : Number.isInteger(value) && value > 0;
}

function scan(text, origin, out) {
  for (const { source, re } of PATTERNS) {
    re.lastIndex = 0;
    for (const match of text.matchAll(re)) add(out, match[1], `${origin}: ${source}`);
  }
}

function add(out, id, source) {
  if (!out.has(id)) out.set(id, new Set());
  out.get(id).add(source);
}

/**
 * @param {object} page
 * @param {string} page.url            location.href
 * @param {string[]} [page.links]      href/src attribute values on the page
 * @param {string[]} [page.dataIds]    values of data-plot-id / data-plotid attributes
 * @param {string} [page.text]         visible text (only "Plot ID: 123"-style labels are used)
 * @returns {{id: string, sources: string[]}[]} The page's own plot first, then in page order.
 */
export function extractPlotIds({ url = "", links = [], dataIds = [], text = "" }) {
  const found = new Map();
  scan(url, "page URL", found);
  for (const link of links) scan(String(link), "link", found);
  for (const value of dataIds) if (isPlotId(String(value).trim())) add(found, String(value).trim(), "data attribute");
  TEXT_PATTERN.lastIndex = 0;
  for (const match of String(text).matchAll(TEXT_PATTERN)) add(found, match[1], "page text");
  // Array.sort is stable, so everything after the page's own plot keeps page order
  // (the order PSC lists candidates in its tables).
  const own = ({ sources }) => (sources.some((s) => s.startsWith("page URL")) ? 1 : 0);
  return [...found.entries()]
    .map(([id, sources]) => ({ id, sources: [...sources].sort() }))
    .sort((a, b) => own(b) - own(a));
}

/** The only URL the extension ever requests. */
export function plotJsonUrl(id) {
  if (!isPlotId(String(id))) throw new Error(`invalid plot ID: ${id}`);
  return `${PSC_ORIGIN}${PLOT_JSON_PATH(String(id))}`;
}
