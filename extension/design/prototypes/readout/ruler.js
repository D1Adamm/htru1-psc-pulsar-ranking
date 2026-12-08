// Instrument Readout: ruler renderers and reading sentences.
//
// Same grammar as ruler() in ../shared/plots.js (one axis, a mark per class in class
// colour and shape, the candidate as an ink tick), but drawn at the track's real pixel
// width so marks stay round, with two extra states the shared primitive lacks:
//   - refsUncertain: dashed axis, the reference marks may not apply (out of coverage);
//   - empty: axis only, for the loading state.
// Every ruler is an <svg role="img"> with a label; the caller writes the reading as text.

import { CLASSES, mark } from "../shared/plots.js";

const NS = "http://www.w3.org/2000/svg";
const el = (name, attrs = {}) => {
  const node = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
};
const text = (attrs, content) => {
  const t = el("text", attrs);
  t.textContent = content;
  return t;
};

/** Unicode minus for display numbers (DESIGN §3). Only call on formatted numbers. */
export const minus = (s) => String(s).replace(/^-|(?<=[\s(])-/g, "−");

const PAD = 7;
const scaleFor = ([lo, hi], width) => (v) => PAD + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo || 1)) * (width - 2 * PAD);

function frame(width, height, label, extraClass = "") {
  return el("svg", { width, height, viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label, class: `ruler ${extraClass}`.trim(), focusable: "false" });
}

function axis(svg, width, y, dashed) {
  const attrs = { x1: PAD, x2: width - PAD, y1: y + 0.5, y2: y + 0.5, stroke: "var(--rule-strong)", "stroke-width": 1, class: "axis" };
  if (dashed) attrs["stroke-dasharray"] = "4 3";
  svg.append(el("line", attrs));
  // End stops: short verticals, so the axis reads as a bounded scale.
  for (const x of [PAD, width - PAD]) svg.append(el("line", { x1: x + 0.5, x2: x + 0.5, y1: y - 2, y2: y + 3, stroke: "var(--rule-strong)", "stroke-width": 1, class: "stop" }));
}

function candidateTick(svg, x, y1, y2, struck) {
  const tx = Math.round(x) + 0.5;
  const attrs = { x1: tx, x2: tx, y1, y2, stroke: struck ? "var(--ink-3)" : "var(--ink)", "stroke-width": 2, class: "tick" };
  if (struck) attrs["stroke-dasharray"] = "3 2";
  svg.append(el("line", attrs));
}

function endLabels(svg, width, y, [a, b], middle = null) {
  svg.append(text({ x: PAD, y, class: "end", fill: "var(--ink-3)" }, a));
  svg.append(text({ x: width - PAD, y, "text-anchor": "end", class: "end", fill: "var(--ink-3)" }, b));
  if (middle) {
    svg.append(el("line", { x1: Math.round(middle.x) + 0.5, x2: Math.round(middle.x) + 0.5, y1: middle.axisY, y2: middle.axisY + 4, stroke: "var(--rule-strong)", "stroke-width": 1 }));
    svg.append(text({ x: middle.x, y, "text-anchor": "middle", class: "end", fill: "var(--ink-3)" }, middle.label));
  }
}

/**
 * One indicator ruler: three training-median marks on one line, the candidate as a tick.
 * Marks that would touch are lifted one level, so none hides another.
 */
export function indicatorRuler({ width, value, refs, domain, label, ends, refsUncertain = false, empty = false }) {
  const axisY = 22;
  const height = 40;
  const svg = frame(width, height, label, refsUncertain ? "uncertain" : "");
  axis(svg, width, axisY, refsUncertain);
  if (!empty) {
    const x = scaleFor(domain, width);
    const placed = [];
    for (const c of CLASSES) {
      const m = refs?.[c.key];
      if (!Number.isFinite(m)) continue;
      const mx = x(m);
      const level = placed.some((p) => p.level === 0 && Math.abs(p.x - mx) < 9) ? 1 : 0;
      const finalLevel = level === 1 && placed.some((p) => p.level === 1 && Math.abs(p.x - mx) < 9) ? 2 : level;
      placed.push({ x: mx, level: finalLevel });
      mark(svg, c.key, mx, axisY - 6 - 8 * finalLevel, 3.6);
    }
    if (Number.isFinite(value)) candidateTick(svg, x(value), 1, axisY + 5, false);
  }
  endLabels(svg, width, height - 2, ends);
  return svg;
}

/**
 * The score strip: one lane per class (16 px, aligned with the HTML lane labels), one
 * mark per held-out unit, dodged within the lane so overlapping units stay countable.
 * With lanes = false it is a single axis (out of coverage: no held-out comparison).
 */
export const LANE = 16;
export function scoreStrip({ width, value, classes = [], domain, label, struck = false, lanes = true, empty = false }) {
  const axisY = lanes ? LANE * 3 + 4 : 14;
  const height = axisY + 20;
  const svg = frame(width, height, label, struck ? "uncertain" : "");
  const x = scaleFor(domain, width);
  if (lanes) {
    for (let i = 0; i < 3; i++) svg.append(el("line", { x1: PAD, x2: width - PAD, y1: LANE * i + LANE / 2 + 0.5, y2: LANE * i + LANE / 2 + 0.5, stroke: "var(--rule)", "stroke-width": 1, class: "lane" }));
  }
  axis(svg, width, axisY, struck);
  if (!empty && lanes) {
    classes.forEach((c, i) => {
      const lane = CLASSES.findIndex((k) => k.key === c.category);
      const cy = LANE * (lane < 0 ? i : lane) + LANE / 2;
      const taken = { 0: [], [-4]: [], 4: [] };
      for (const v of [...c.values].sort((a, b) => a - b)) {
        const vx = x(v);
        const offset = [0, -4, 4].find((o) => !taken[o].some((t) => Math.abs(t - vx) < 5)) ?? 0;
        taken[offset].push(vx);
        mark(svg, c.category, vx, cy + offset, 2.7);
      }
    });
  }
  if (!empty && Number.isFinite(value)) candidateTick(svg, x(value), 0, axisY + 5, struck);
  const zero = domain[0] < 0 && domain[1] > 0 ? { x: x(0), axisY, label: "0" } : null;
  endLabels(svg, width, height - 2, ["lower", "higher"], zero);
  return svg;
}

/** Small inline glyph for the legend (aria-hidden; the text beside it names the class). */
export function legendGlyph(key) {
  const svg = el("svg", { width: 12, height: 12, viewBox: "0 0 12 12", "aria-hidden": "true", focusable: "false", class: "glyph" });
  if (key === "candidate") svg.append(el("line", { x1: 6.5, x2: 6.5, y1: 0, y2: 12, stroke: "var(--ink)", "stroke-width": 2 }));
  else if (key === "dashed") svg.append(el("line", { x1: 0, x2: 12, y1: 6.5, y2: 6.5, stroke: "var(--rule-strong)", "stroke-width": 1, "stroke-dasharray": "3 2" }));
  else mark(svg, key, 6, 6, 4);
  return svg;
}

const ADJ = { known_pulsar: "known-pulsar", rfi: "RFI", noise: "noise" };
const NOUN = { known_pulsar: "known pulsars", rfi: "RFI", noise: "noise" };
const join = (items, word) => (items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} ${word} ${items.at(-1)}`);

/**
 * Where the candidate sits relative to the class medians, measured on the ruler's own
 * scale. Positional only: it never names a class as the answer.
 */
export function readingSentence(value, refs, fmt, domain) {
  if (!Number.isFinite(value)) return null;
  const tol = (domain[1] - domain[0]) * 0.01;
  const items = CLASSES.filter((c) => Number.isFinite(refs?.[c.key]))
    .map((c) => ({ key: c.key, m: refs[c.key], d: Math.abs(value - refs[c.key]) }))
    .sort((a, b) => a.d - b.d);
  if (!items.length) return null;
  const f = (i) => minus(fmt(i.m));
  const near = items.filter((i) => i.d - items[0].d <= tol);
  const rest = items.filter((i) => !near.includes(i));
  const all = items.length === 3 ? "all three medians" : "every median";
  const ms = items.map((i) => i.m);
  const lead = value > Math.max(...ms) + tol ? `Above ${all}` : value < Math.min(...ms) - tol ? `Below ${all}` : null;
  const sameValue = near.every((n) => f(n) === f(near[0]));
  const nearPhrase =
    near.length === 1
      ? `the ${ADJ[near[0].key]} median (${f(near[0])})`
      : `the ${join(near.map((n) => ADJ[n.key]), "and")} medians (${sameValue ? f(near[0]) : near.map(f).join(", ")})`;
  const restList = rest.map((r) => `${NOUN[r.key]} ${f(r)}`).join(", ");
  if (!rest.length) return `Equally near ${nearPhrase}.`;
  if (lead) return `${lead}, nearest ${nearPhrase}; ${restList}.`;
  if (near.length === 1 && near[0].d <= tol) return `At ${nearPhrase}; ${restList}.`;
  if (near.length > 1) return `Equally near ${nearPhrase}; ${restList}.`;
  return `Nearer ${nearPhrase} than ${join(rest.map((r) => `${NOUN[r.key]} (${f(r)})`), "or")}.`;
}
