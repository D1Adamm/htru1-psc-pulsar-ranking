// Render one analysis result into the side panel DOM. Uses textContent only, so
// strings from PSC metadata can never inject markup.

import { maskedRows } from "../core/display.js";
import { columnMean } from "../core/features.js";
import { heatmap, linePlot } from "./plots.js";

const $ = (id) => document.getElementById(id);

export function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "text") node.textContent = value;
    else if (key === "class") node.className = value;
    else node.setAttribute(key, value);
  }
  for (const child of [].concat(children)) if (child) node.append(child);
  return node;
}

const fmt = (v, digits = 2, unit = "") => (v === null || v === undefined ? "—" : `${Number(v).toFixed(digits)}${unit}`);

export function renderResult(id, result, { onComputeAnyway, onRetryModel } = {}) {
  const s = result.summary;
  const facts = [
    ["Plot ID", id],
    ["Telescope", s.telescope ?? "—"],
    ["Candidate", s.candidate ?? "—"],
    ["Period", fmt(s.periodMs, 3, " ms")],
    ["Best DM", fmt(s.bestDm, 2, " pc cm⁻³")],
    ["PRESTO sigma", fmt(s.sigma, 1)],
    ["Band", s.frequencyMHz ? `${s.frequencyMHz[0].toFixed(0)}–${s.frequencyMHz[1].toFixed(0)} MHz` : "—"],
    ["MJD", fmt(s.mjd, 3)],
    ["Arrays", `${s.shape.subbands} subbands × ${s.shape.subints} subints × ${s.shape.phaseBins} bins`],
    [
      "Compared with",
      (result.survey ? `${result.survey.toUpperCase()} training data` : "both training surveys") +
        (result.warnings.some((w) => w.code === "band-unseen") ? " (different observing band)" : ""),
    ],
  ];
  $("facts").replaceChildren(...facts.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));

  $("warnings-section").hidden = result.warnings.length === 0;
  $("warnings").replaceChildren(...result.warnings.map((w) => el("li", { class: w.level, text: w.message })));

  $("score").replaceChildren(...renderScore(result, onComputeAnyway, onRetryModel));

  $("indicators").replaceChildren(
    ...result.indicators.map((item) =>
      el("article", { class: "indicator" }, [
        el("div", { class: "head" }, [el("span", { text: item.label }), el("span", { class: "value", text: item.value })]),
        item.detail ? el("p", { class: "detail", text: item.detail }) : null,
        el("p", { class: "typical", text: `Typical in training. ${item.typical.join(" · ")}` }),
        item.caution ? el("p", { class: "caution", text: item.caution }) : null,
        el("details", {}, [el("summary", { text: "What this means" }), el("p", { text: item.help })]),
      ]),
    ),
  );

  $("result").hidden = false; // before drawing, so the canvases have their laid-out size
  linePlot($("profile-plot"), Array.from(columnMean(result.payload.FvP)), { cycles: 2 });
  heatmap($("fvp-plot"), result.payload.FvP);
  heatmap($("tvp-plot"), result.payload.TvP);
  const masked = (array, noun) => {
    const n = maskedRows(array).filter(Boolean).length;
    return n ? ` ${n} of ${array.length} ${noun} masked or blank (tinted).` : "";
  };
  $("fvp-caption").textContent = `Frequency vs phase: frequency increases upward, two pulse cycles.${masked(result.payload.FvP, "channels")}`;
  $("tvp-caption").textContent = `Time vs phase: time increases upward, two pulse cycles.${masked(result.payload.TvP, "subintegrations")}`;
  linePlot($("dm-plot"), result.payload.DMc);
  $("dm-caption").textContent = s.dmRange
    ? `DM curve, trial DM ${s.dmRange[0].toFixed(1)} → ${s.dmRange[1].toFixed(1)} pc cm⁻³ (left to right)`
    : "DM curve (trial DM increasing left to right)";
}

// --- Model score -----------------------------------------------------------------------

const SVG = "http://www.w3.org/2000/svg";
const CLASS_SHORT = { known_pulsar: "Known pulsars", rfi: "RFI", noise: "Noise" };

function svg(tag, attrs = {}, children = []) {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  for (const child of children) node.append(child);
  return node;
}

/** One row of dots per class (each dot is one held-out unit) with the candidate marked. */
function referenceStrip(value, interpretation) {
  const all = interpretation.classes.flatMap((c) => c.values).concat(value);
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const pad = (hi - lo || 1) * 0.06;
  const [x0, x1] = [lo - pad, hi + pad];
  const width = 320;
  const left = 92;
  const rowH = 22;
  const height = rowH * interpretation.classes.length + 26;
  const x = (v) => left + ((v - x0) / (x1 - x0)) * (width - left - 8);
  const rows = interpretation.classes.map((c, i) => {
    const y = 14 + i * rowH;
    return svg("g", { class: `strip-row ${c.category}` }, [
      svg("text", { x: 0, y: y + 4, class: "strip-label" }, [document.createTextNode(`${CLASS_SHORT[c.category]} (${c.units})`)]),
      svg("line", { x1: left, x2: width - 8, y1: y, y2: y, class: "strip-axis" }),
      ...c.values.map((v) => svg("circle", { cx: x(v).toFixed(1), cy: y, r: 3.2, class: "strip-dot" })),
    ]);
  });
  const mx = x(value).toFixed(1);
  const marker = svg("g", { class: "strip-marker" }, [
    svg("line", { x1: mx, x2: mx, y1: 4, y2: height - 16 }),
    svg("text", { x: mx, y: height - 4, "text-anchor": "middle" }, [document.createTextNode("this candidate")]),
  ]);
  return svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", class: "strip", "aria-label": "Held-out examples by class, with this candidate marked" }, [...rows, marker]);
}

const CACHE_TEXT = { hit: "reused from this panel's memory", miss: "computed now", withheld: "not run (withheld)", none: "no model" };

function technicalDetails(result) {
  const d = result.score.details;
  const t = d?.timing ?? {};
  const ms = (v) => (Number.isFinite(v) ? `${v.toFixed(1)} ms` : "—");
  const cache = result.cache ?? {};
  const rows = [
    ["Model", d?.version ? `${d.model ?? ""} ${d.version}`.trim() : "—"],
    ["Model load (once per panel)", ms(result.model?.loadMs ?? t.sessionLoadMs)],
    ["Plot data", cache.candidate === "hit" ? "reused from this panel's memory" : `fetched in ${ms(result.timing?.fetchMs)}`],
    ["Features and indicators", cache.candidate === "hit" ? "reused" : ms(result.timing?.prepareMs)],
    ["Model score", CACHE_TEXT[cache.score] ?? "—"],
    ["CNN input preparation", ms(t.preprocessMs)],
    ["CNN inference", ms(t.inferenceMs)],
    ["Stacker", ms(t.stackerMs)],
    ["Whole analysis", ms(result.timing?.totalMs ?? result.totalMs)],
    ...(result.timing?.modelWaitMs > 1 ? [["Waited for the model to load", ms(result.timing.modelWaitMs)]] : []),
    ["CNN pulsar log-odds", Number.isFinite(d?.cnnLogOdds) ? d.cnnLogOdds.toFixed(3) : "—"],
  ];
  return el("details", { class: "tech" }, [
    el("summary", { text: "Technical details" }),
    el("dl", { class: "facts" }, rows.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])),
    el("p", { class: "hint", text: "Computed in this browser. Nothing was sent anywhere." }),
  ]);
}

export function renderScore(result, onComputeAnyway, onRetryModel) {
  const score = result.score;
  if (score.withheld) {
    const button = el("button", { type: "button", class: "secondary", text: "Compute anyway" });
    button.addEventListener("click", () => {
      button.disabled = true;
      button.textContent = "Computing…";
      onComputeAnyway?.();
    });
    return [
      el("p", { class: "score-withheld", text: score.reason }),
      el("ul", { class: "score-reasons" }, score.majors.map((w) => el("li", { text: w.message }))),
      el("p", { class: "hint", text: "The physical indicators and plots below still apply. A score computed here would look as precise as one inside coverage while meaning something unknown." }),
      onComputeAnyway ? button : null,
    ];
  }
  if (!score.available) {
    if (!onRetryModel) return [el("p", { class: "score-unavailable", text: score.reason })];
    const button = el("button", { type: "button", class: "secondary", text: "Retry loading the model" });
    button.addEventListener("click", () => {
      button.disabled = true;
      button.textContent = "Loading…";
      onRetryModel();
    });
    return [el("p", { class: "score-unavailable", text: score.reason }), button];
  }

  const parts = [
    el("div", { class: `score-head${score.outOfCoverage ? " out" : ""}` }, [
      el("span", { class: "score-value", text: score.value.toFixed(1) }),
      el("span", { class: "score-caption", text: "Higher means look at it sooner. This is a ranking score from an experimental model, not a probability and not a classification." }),
    ]),
  ];
  if (score.outOfCoverage) {
    parts.push(el("p", { class: "score-out", text: "Computed outside the model's training coverage on request. Treat it as unreliable; it is not compared with held-out examples." }));
  }
  if (score.minorWarnings?.length) {
    parts.push(el("p", { class: "score-minor", text: `Worth knowing: ${score.minorWarnings.map((w) => w.message).join(" ")}` }));
  }
  const interp = score.interpretation;
  if (interp) {
    parts.push(
      el("p", { class: "hint", text: `Compared with this model's own held-out ${interp.survey.toUpperCase()} examples (data it never trained on). Each dot is one source, RFI night or noise observation.` }),
      referenceStrip(score.value, interp),
      el("ul", { class: "score-compare" }, interp.classes.map((c) => el("li", { text: c.text }))),
      el("p", { class: "hint", text: interp.caveat }),
    );
  }
  parts.push(technicalDetails(result));
  return parts;
}

// --- Local performance diagnostics -------------------------------------------------------

const msText = (d) => (d ? `${d.median.toFixed(1)} ms median · ${d.p95.toFixed(1)} ms p95 (n=${d.n})` : "—");
const mb = (bytes) => `${(bytes / 2 ** 20).toFixed(1)} MB`;

/** Render the diagnostics snapshot (timings, caches, model, memory). Local only. */
export function renderDiagnostics(container, snap) {
  const { summary, caches, model, heap, inflight } = snap;
  const c = summary.counts;
  const rows = [
    ["Model", model.status === "ready" ? `ready (${model.id} ${model.version}), loaded in ${model.loadMs?.toFixed(0)} ms` : `${model.status}${model.error ? `: ${model.error}` : ""}`],
    ["Model load attempts", String(model.attempts)],
    ["First view of a plot", msText(summary.firstViewMs)],
    ["Repeat view (cached)", msText(summary.repeatViewMs)],
    ["Fetch from PSC", msText(summary.stages.fetchMs)],
    ["Features and indicators", msText(summary.stages.prepareMs)],
    ["Model score", msText(summary.stages.scoreMs)],
    ["Requests", `${c.fetches} sent, ${c.fetchRetries} retried, ${c.dedupes} merged, ${c.cancelled} cancelled, ${inflight} in flight`],
    ["Cached plots", `${caches.candidates.entries} of ${caches.candidates.maxEntries}, ${mb(caches.candidates.bytes)} of ${mb(caches.candidates.maxBytes)} (hits ${caches.candidates.hits}, evicted ${caches.candidates.evictions})`],
    ["Cached scores", `${caches.scores.entries} of ${caches.scores.maxEntries} (hits ${caches.scores.hits})`],
    ["JS heap", heap ? `${heap.usedMB.toFixed(1)} MB used` : "not reported by this browser"],
    ["Errors", c.errors ? `${c.errors}; last: ${summary.recentErrors.at(-1)?.message ?? "—"}` : "none"],
  ];
  container.replaceChildren(el("dl", { class: "facts" }, rows.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])));
}
