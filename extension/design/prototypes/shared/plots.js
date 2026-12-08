// Shared drawing primitives for the Milestone 6 prototypes. Display only.
// Heatmaps use the extension's own display grid (src/core/display.js): PSC orientation
// (row 0 at the bottom), two phase cycles, linear grey with high values dark, masked rows
// tinted. Colours come from CSS custom properties (DESIGN.md §5), read at draw time, so
// a theme change only needs a redraw.

import { heatmapGrid, maskedRows, repeatCycles } from "./data.js";

export const css = (name, el = document.documentElement) => getComputedStyle(el).getPropertyValue(name).trim();

const rgb = (value, fallback) => {
  const m = /^#([0-9a-f]{6})$/i.exec(value) ? value.slice(1) : fallback;
  return [0, 2, 4].map((i) => parseInt(m.slice(i, i + 2), 16));
};

/** Size a canvas's backing store to its laid-out CSS width × devicePixelRatio, keeping its aspect attribute. */
function prepare(canvas) {
  canvas.dataset.aspect ??= String(canvas.height / canvas.width);
  canvas.dataset.baseWidth ??= String(canvas.width);
  const width = canvas.clientWidth || Number(canvas.dataset.baseWidth);
  const height = Math.round(width * Number(canvas.dataset.aspect));
  const ratio = Math.min(Math.max(globalThis.devicePixelRatio || 1, 1), 3);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  return { width, height, ratio };
}

/** Grey heatmap in PSC orientation. Returns {masked, range} for captions. */
export function heatmap(canvas, array) {
  const { width, height, ratio } = prepare(canvas);
  const grid = heatmapGrid(array, { width: Math.round(width * ratio), height: Math.round(height * ratio), cycles: 2 });
  const ctx = canvas.getContext("2d");
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const tint = rgb(css("--masked"), "e8d9b0");
  const image = ctx.createImageData(grid.width, grid.height);
  for (let y = 0; y < grid.height; y++) {
    for (let x = 0; x < grid.width; x++) {
      const p = y * grid.width + x;
      const i = 4 * p;
      if (grid.masked[y]) [image.data[i], image.data[i + 1], image.data[i + 2]] = tint;
      else image.data[i] = image.data[i + 1] = image.data[i + 2] = grid.shades[p];
      image.data[i + 3] = 255;
    }
  }
  ctx.putImageData(image, 0, 0);
  return { maskedCount: maskedRows(array).filter(Boolean).length, rows: array.length };
}

/**
 * Line plot (profile or DM curve). Options: cycles (2 for a profile), marker (x index to
 * mark with a vertical rule, e.g. the best DM), axis labels are left to the caption.
 */
export function linePlot(canvas, values, { cycles = 1, marker = null } = {}) {
  const { width, height, ratio } = prepare(canvas);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);
  if (!values || values.length < 2) return;
  const series = cycles > 1 ? repeatCycles(Array.from(values), cycles) : Array.from(values);
  const lo = Math.min(...series);
  const hi = Math.max(...series);
  const span = hi - lo || 1;
  const pad = 4;
  const x = (i) => pad + (i / (series.length - 1)) * (width - 2 * pad);
  const y = (v) => height - pad - ((v - lo) / span) * (height - 2 * pad);
  ctx.lineWidth = 1;
  ctx.strokeStyle = css("--rule-strong");
  ctx.strokeRect(0.5, 0.5, width - 1, height - 1);
  if (cycles > 1) {
    ctx.strokeStyle = css("--rule");
    ctx.beginPath();
    const mid = Math.round(x(series.length / cycles - 0.5)) + 0.5;
    ctx.moveTo(mid, 2);
    ctx.lineTo(mid, height - 2);
    ctx.stroke();
  }
  if (marker !== null) {
    ctx.strokeStyle = css("--ink-3");
    ctx.setLineDash([2, 2]);
    ctx.beginPath();
    const mx = Math.round(x(marker)) + 0.5;
    ctx.moveTo(mx, 2);
    ctx.lineTo(mx, height - 2);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  ctx.strokeStyle = css("--plot-ink");
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  series.forEach((v, i) => (i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v))));
  ctx.stroke();
}

/** Mean over rows (the pulse profile, summed over frequency as PSC does). */
export function profileOf(fvp) {
  const out = new Array(fvp[0].length).fill(0);
  for (const row of fvp) row.forEach((v, i) => (out[i] += v / fvp.length));
  return out;
}

/** Phase (0–1) of the profile peak, for plot labels. */
export function peakPhase(profile) {
  let best = 0;
  profile.forEach((v, i) => (v > profile[best] ? (best = i) : null));
  return (best + 0.5) / profile.length;
}

export const CLASSES = [
  { key: "known_pulsar", name: "Known pulsar", short: "Pulsar", glyph: "●", color: "--class-pulsar" },
  { key: "rfi", name: "RFI", short: "RFI", glyph: "✕", color: "--class-rfi" },
  { key: "noise", name: "Noise", short: "Noise", glyph: "○", color: "--class-noise" },
];

const SVG = "http://www.w3.org/2000/svg";
const el = (name, attrs = {}) => {
  const node = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
};

/** A class mark: filled circle, cross or ring, coloured by class with currentColor fallback. */
export function mark(svg, key, cx, cy, r = 3.5) {
  const color = `var(${CLASSES.find((c) => c.key === key).color})`;
  if (key === "known_pulsar") svg.append(el("circle", { cx, cy, r, fill: color, class: `m m-${key}` }));
  else if (key === "noise") svg.append(el("circle", { cx, cy, r: r - 0.5, fill: "none", stroke: color, "stroke-width": 1.5, class: `m m-${key}` }));
  else {
    const g = el("g", { stroke: color, "stroke-width": 1.6, class: `m m-${key}` });
    g.append(el("line", { x1: cx - r, y1: cy - r, x2: cx + r, y2: cy + r }), el("line", { x1: cx - r, y1: cy + r, x2: cx + r, y2: cy - r }));
    svg.append(g);
  }
}

/**
 * The signature comparison ruler (DESIGN.md §2): one axis, a mark per class, the
 * candidate as an ink tick. `refs` is {known_pulsar, rfi, noise} → number or number[]
 * (dots per unit for the score strip). Returns an <svg> with role="img" and the given
 * label; the caller also writes the comparison as a sentence.
 *
 * options: width (CSS px, default fills container via viewBox), domain [lo, hi], rows
 * (one row per class, for strips) or a single line, tickLabel (text above the tick),
 * format (axis end labels), height.
 */
export function ruler({ value, refs, domain, label, rows = false, width = 300, format = (v) => String(v), tickLabel = null, endLabels = true, struck = false }) {
  const rowH = rows ? 14 : 0;
  const top = tickLabel ? 14 : 4;
  const axisY = top + (rows ? rowH * 3 : 10);
  const height = axisY + (endLabels ? 14 : 4);
  const svg = el("svg", { viewBox: `0 0 ${width} ${height}`, width: "100%", role: "img", "aria-label": label, class: "ruler", preserveAspectRatio: "none" });
  svg.style.height = `${height}px`;
  const [lo, hi] = domain;
  const pad = 6;
  const x = (v) => pad + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo || 1)) * (width - 2 * pad);
  svg.append(el("line", { x1: pad, x2: width - pad, y1: axisY + 0.5, y2: axisY + 0.5, stroke: "var(--rule-strong)", "stroke-width": 1, class: "axis" }));
  CLASSES.forEach((c, i) => {
    const v = refs[c.key];
    if (v === undefined || v === null) return;
    const cy = rows ? top + rowH * i + rowH / 2 : axisY - 5;
    for (const one of [].concat(v)) if (Number.isFinite(one)) mark(svg, c.key, x(one), cy, rows ? 3.2 : 4);
  });
  if (Number.isFinite(value)) {
    const tx = Math.round(x(value)) + 0.5;
    svg.append(el("line", { x1: tx, x2: tx, y1: top - 2, y2: axisY + 5, stroke: struck ? "var(--ink-3)" : "var(--ink)", "stroke-width": 2, "stroke-dasharray": struck ? "3 2" : "none", class: "tick" }));
    if (tickLabel) {
      const t = el("text", { x: Math.min(Math.max(tx, 18), width - 18), y: 10, "text-anchor": "middle", class: "tick-label", fill: "var(--ink)" });
      t.textContent = tickLabel;
      svg.append(t);
    }
  }
  if (endLabels) {
    const a = el("text", { x: pad, y: height - 2, class: "end", fill: "var(--ink-3)" });
    a.textContent = format(lo);
    const b = el("text", { x: width - pad, y: height - 2, "text-anchor": "end", class: "end", fill: "var(--ink-3)" });
    b.textContent = format(hi);
    svg.append(a, b);
  }
  return svg;
}

/** Shared feature formatting, matching src/core/indicators.js. */
export const FEATURE_VIEWS = {
  duty_area32: { name: "Pulse width", unit: "of phase above half peak", domain: [0, 1], fmt: (v) => `${(100 * v).toFixed(v < 0.1 ? 1 : 0)}%`, question: "Is the pulse narrow in phase?" },
  profile_snr: { name: "Profile signal-to-noise", unit: "robust noise units", domain: [0, 2.5], fmt: (v) => (10 ** v - 1).toFixed(1), question: "Is there a clear pulse at all?" },
  fvp_coherence: { name: "Consistency across frequency", unit: "median band correlation", domain: [-0.2, 1], fmt: (v) => v.toFixed(2), question: "Is the signal broadband?" },
  tvp_coherence: { name: "Persistence over time", unit: "median block correlation", domain: [-0.2, 1], fmt: (v) => v.toFixed(2), question: "Is it there throughout the observation?" },
  dmc_peak_fraction: { name: "DM curve", unit: "peak position in searched DM range", domain: [0, 1], fmt: (v) => `${(100 * v).toFixed(0)}%`, question: "Is the signal dispersed?", unvalidated: true },
};
