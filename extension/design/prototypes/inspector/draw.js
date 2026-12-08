// Inspector-specific drawing: the score's held-out strip and the dense indicator rulers.
// Both keep the comparison-ruler grammar of DESIGN.md §2 (one axis, ● known pulsar,
// ✕ RFI, ○ noise, the candidate as an ink tick) and are built at the container's real
// pixel width, so they are redrawn on resize rather than stretched.

import { CLASSES, mark } from "../shared/plots.js";

const SVG = "http://www.w3.org/2000/svg";

export function s(name, attrs = {}, text = null) {
  const node = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (text !== null) node.textContent = text;
  return node;
}

/** Number with a true minus sign. */
export const signed = (v, digits = 1) => {
  const t = Math.abs(v).toFixed(digits);
  return v < 0 && Number(t) !== 0 ? `−${t}` : t;
};

// One stroke weight (1.5), 14 px box. Decorative: always aria-hidden.
const ICONS = {
  info: [["circle", { cx: 7, cy: 7, r: 5.75 }], ["path", { d: "M7 6.5v3.5M7 4.4v.1" }]],
  caution: [["path", { d: "M7 1.6 12.8 12H1.2Z" }], ["path", { d: "M7 5.6v3M7 10.3v.1" }]],
  out: [["circle", { cx: 7, cy: 7, r: 5.75 }], ["path", { d: "M4.9 4.9l4.2 4.2M9.1 4.9l-4.2 4.2" }]],
  wait: [["circle", { cx: 7, cy: 7, r: 5.75 }], ["path", { d: "M7 3.9V7l2.1 1.4" }]],
  ok: [["circle", { cx: 7, cy: 7, r: 5.75 }], ["path", { d: "M4.6 7.2 6.3 8.9 9.5 5.3" }]],
};

export function icon(name) {
  const svg = s("svg", { viewBox: "0 0 14 14", class: "icon", "aria-hidden": "true", focusable: "false" });
  for (const [tag, attrs] of ICONS[name]) svg.append(s(tag, attrs));
  return svg;
}

export function chevron() {
  const svg = s("svg", { viewBox: "0 0 12 12", class: "chev", "aria-hidden": "true", focusable: "false" });
  svg.append(s("path", { d: "M2.5 4.25 6 7.75l3.5-3.5" }));
  return svg;
}

/** A single class mark as a tiny inline SVG (legend, sentences). */
export function glyph(key) {
  const svg = s("svg", { viewBox: "0 0 12 12", width: 12, height: 12, "aria-hidden": "true", focusable: "false" });
  mark(svg, key, 6, 6, 3.6);
  return svg;
}

/**
 * Held-out score strip: one row per class, one dot per unit, counts in the labels,
 * the candidate as an ink tick across all rows with its value above.
 */
export function scoreStrip({ value, classes, width, short, survey }) {
  const labW = short ? 46 : 108;
  const rowH = 16;
  const top = 16;
  const axisY = top + rowH * classes.length + 3;
  const height = axisY + 15;
  const all = classes.flatMap((c) => c.values).concat(value);
  const min = Math.min(...all);
  const max = Math.max(...all);
  const pad = (max - min || 1) * 0.05;
  const [lo, hi] = [min - pad, max + pad];
  const x0 = labW + 6;
  const x1 = width - 6;
  const x = (v) => x0 + ((v - lo) / (hi - lo)) * (x1 - x0);
  const label = `Held-out ${survey} scores by class. ${classes
    .map((c) => `${CLASSES.find((k) => k.key === c.category).name}: ${c.units} values from ${signed(Math.min(...c.values))} to ${signed(Math.max(...c.values))}`)
    .join("; ")}. This candidate: ${signed(value)}.`;
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": label, class: "score-svg" });

  classes.forEach((c, i) => {
    const meta = CLASSES.find((k) => k.key === c.category);
    const cy = top + rowH * i + rowH / 2;
    const t = s("text", { x: 0, y: cy + 4, class: "lab" }, short ? meta.short : meta.name);
    if (!short) t.append(s("tspan", { class: "lab-n" }, ` (${c.units})`));
    svg.append(t);
    svg.append(s("line", { x1: x0, x2: x1, y1: cy + 0.5, y2: cy + 0.5, stroke: "var(--rule)", "stroke-width": 1 }));
    for (const v of c.values) mark(svg, c.category, x(v), cy, 3.2);
  });

  svg.append(s("line", { x1: x0, x2: x1, y1: axisY + 0.5, y2: axisY + 0.5, stroke: "var(--rule-strong)", "stroke-width": 1 }));
  for (const ex of [x0, x1]) svg.append(s("line", { x1: ex + 0.5, x2: ex + 0.5, y1: axisY - 2, y2: axisY + 3, stroke: "var(--rule-strong)", "stroke-width": 1 }));
  svg.append(s("text", { x: x0, y: height - 1, fill: "var(--ink-3)" }, signed(lo)));
  svg.append(s("text", { x: x1, y: height - 1, "text-anchor": "end", fill: "var(--ink-3)" }, signed(hi)));

  const tx = Math.round(x(value)) + 0.5;
  svg.append(s("line", { x1: tx, x2: tx, y1: top - 3, y2: axisY + 4, stroke: "var(--ink)", "stroke-width": 2 }));
  const lx = Math.min(Math.max(tx, x0 + 12), x1 - 12);
  svg.append(s("text", { x: lx, y: 10, "text-anchor": "middle", fill: "var(--ink)", "font-weight": 600 }, signed(value)));
  return svg;
}

/**
 * Dense indicator ruler: one axis, the three training medians, the candidate tick.
 * No end labels (the row is 24 px); the domain is written in the explanation.
 */
export function miniRuler({ value, medians, domain, width, label }) {
  const height = 18;
  const axisY = 12;
  const pad = 5;
  const [lo, hi] = domain;
  const x = (v) => pad + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo)) * (width - 2 * pad);
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": label, class: "mini" });
  svg.append(s("line", { x1: pad, x2: width - pad, y1: axisY + 0.5, y2: axisY + 0.5, stroke: "var(--rule-strong)", "stroke-width": 1 }));
  for (const ex of [pad, width - pad]) svg.append(s("line", { x1: ex + 0.5, x2: ex + 0.5, y1: axisY - 2, y2: axisY + 3, stroke: "var(--rule-strong)", "stroke-width": 1 }));
  if (medians) {
    // Noise first, pulsar last, so the filled pulsar mark is never hidden under a ring.
    for (const key of ["noise", "rfi", "known_pulsar"]) {
      const v = medians[key];
      if (Number.isFinite(v)) mark(svg, key, x(v), axisY - 5, 3.4);
    }
  }
  if (Number.isFinite(value)) {
    const tx = Math.round(x(value)) + 0.5;
    svg.append(s("line", { x1: tx, x2: tx, y1: 0, y2: height, stroke: "var(--ink)", "stroke-width": 2 }));
  }
  return svg;
}

/** Legend for the indicator rulers, built from the same marks. */
export function legend(surveyName) {
  const wrap = document.createElement("p");
  wrap.className = "legend";
  for (const c of CLASSES) {
    const item = document.createElement("span");
    item.append(glyph(c.key), document.createTextNode(c.name));
    wrap.append(item);
  }
  const tick = document.createElement("span");
  const bar = document.createElement("i");
  bar.className = "tickmark";
  bar.setAttribute("aria-hidden", "true");
  tick.append(bar, document.createTextNode("This candidate"));
  wrap.append(tick);
  const note = document.createElement("span");
  note.textContent = surveyName ? `Marks: ${surveyName} training medians` : "No training medians for this telescope";
  wrap.append(note);
  return wrap;
}
