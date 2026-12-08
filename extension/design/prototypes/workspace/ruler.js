// Comparison rulers for the Research Workspace prototype. Same grammar as the shared
// ruler() in ../shared/plots.js (one axis, a mark per class, the candidate as an ink
// tick), but drawn at the container's real pixel width so text is never stretched, and
// with class labels at the left of the held-out strip. Display only.

import { CLASSES, mark } from "../shared/plots.js";

const SVG = "http://www.w3.org/2000/svg";
const node = (name, attrs = {}, text = null) => {
  const n = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  if (text !== null) n.textContent = text;
  return n;
};

/** One decimal with a true minus sign; no "−0.0". */
export const fmt1 = (v) => {
  const s = Math.abs(v).toFixed(1);
  return v < 0 && s !== "0.0" ? `−${s}` : s;
};

const clampX = (v, [lo, hi], x0, x1) => x0 + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo || 1)) * (x1 - x0);

/**
 * Held-out strip: one row per class, one mark per unit, the candidate as an ink tick
 * through every row. `classes` is score.interpretation.classes.
 */
export function strip({ width, value, classes, domain, short = false, label }) {
  const labelW = short ? 54 : 118;
  const rowH = 16;
  const top = 16;
  const axisY = top + rowH * classes.length + 2;
  const height = axisY + 15;
  const x0 = labelW + 6;
  const x1 = width - 8;
  const svg = node("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": label, class: "ruler strip" });
  classes.forEach((c, i) => {
    const meta = CLASSES.find((k) => k.key === c.category);
    const cy = top + rowH * i + rowH / 2;
    mark(svg, c.category, 5, cy, 3.5);
    svg.append(node("text", { x: 14, y: cy + 4, class: "r-label" }, short ? meta.short : `${meta.name} (${c.units})`));
    svg.append(node("line", { x1: x0, x2: x1, y1: cy + 0.5, y2: cy + 0.5, class: "r-guide" }));
    for (const v of c.values) if (Number.isFinite(v)) mark(svg, c.category, clampX(v, domain, x0, x1), cy, 3.2);
  });
  svg.append(node("line", { x1: x0, x2: x1, y1: axisY + 0.5, y2: axisY + 0.5, class: "r-axis" }));
  const tx = Math.round(clampX(value, domain, x0, x1)) + 0.5;
  svg.append(node("line", { x1: tx, x2: tx, y1: top - 3, y2: axisY + 4, class: "r-tick" }));
  svg.append(node("text", { x: Math.min(Math.max(tx, x0 + 12), x1 - 12), y: 11, "text-anchor": "middle", class: "r-tick-label" }, fmt1(value)));
  svg.append(node("text", { x: x0, y: height - 2, class: "r-end" }, fmt1(domain[0])));
  svg.append(node("text", { x: x1, y: height - 2, "text-anchor": "end", class: "r-end" }, fmt1(domain[1])));
  return svg;
}

/**
 * One-line indicator ruler: the three training medians as class marks on one axis, the
 * candidate as an ink tick. Marks that would overlap are lifted above the line, so a
 * shared median never hides a class.
 */
export function line({ width, value, medians, domain, format, label }) {
  const axisY = 17;
  const height = 33;
  const x0 = 6;
  const x1 = width - 6;
  const svg = node("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": label, class: "ruler line" });
  svg.append(node("line", { x1: x0, x2: x1, y1: axisY + 0.5, y2: axisY + 0.5, class: "r-axis" }));
  const placed = [];
  if (medians) {
    for (const c of CLASSES) {
      const v = medians[c.key];
      if (!Number.isFinite(v)) continue;
      const x = clampX(v, domain, x0, x1);
      const lifts = placed.filter((p) => Math.abs(p - x) < 8).length;
      placed.push(x);
      mark(svg, c.key, x, axisY + 0.5 - lifts * 8, 4);
    }
  }
  if (Number.isFinite(value)) {
    const tx = Math.round(clampX(value, domain, x0, x1)) + 0.5;
    svg.append(node("line", { x1: tx, x2: tx, y1: 1, y2: axisY + 6, class: "r-tick" }));
  }
  svg.append(node("text", { x: x0, y: height - 2, class: "r-end" }, format(domain[0])));
  svg.append(node("text", { x: x1, y: height - 2, "text-anchor": "end", class: "r-end" }, format(domain[1])));
  return svg;
}

/** Small inline legend glyph (a class mark) for running text. */
export function glyph(key) {
  const svg = node("svg", { viewBox: "0 0 10 10", width: 10, height: 10, "aria-hidden": "true", class: "glyph" });
  mark(svg, key, 5, 5, 3.6);
  return svg;
}

/** The candidate tick as a legend glyph. */
export function tickGlyph() {
  const svg = node("svg", { viewBox: "0 0 6 12", width: 6, height: 12, "aria-hidden": "true", class: "glyph" });
  svg.append(node("line", { x1: 3, x2: 3, y1: 0, y2: 12, class: "r-tick" }));
  return svg;
}
