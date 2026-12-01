// Render one analysis result into the side panel DOM. Uses textContent only, so
// strings from PSC metadata can never inject markup.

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

export function renderResult(id, result) {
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

  $("score").textContent = result.score.available ? `${result.score.label}: ${result.score.value.toFixed(2)}` : result.score.reason;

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

  linePlot($("profile-plot"), Array.from(columnMean(result.payload.FvP)));
  heatmap($("fvp-plot"), result.payload.FvP);
  heatmap($("tvp-plot"), result.payload.TvP);
  linePlot($("dm-plot"), result.payload.DMc);
  $("dm-caption").textContent = s.dmRange
    ? `DM curve, trial DM ${s.dmRange[0].toFixed(1)} → ${s.dmRange[1].toFixed(1)} pc cm⁻³ (left to right)`
    : "DM curve (trial DM increasing left to right)";
  $("result").hidden = false;
}
