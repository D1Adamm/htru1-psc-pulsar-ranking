// The panel's signal graph: one stage, four views (Time, Band, Profile, DM), drawn as lines.
// Display only: nothing here feeds a feature or a score.
//
// - Time and Band draw the plot arrays as stacked lines, in PSC orientation (first
//   subintegration / lowest frequency at the bottom, two turns of phase). Each line is
//   measured from its own median; all lines of a view share one height scale. Arrays with
//   more than MAX_LINES rows are averaged into MAX_LINES lines (the caption says so).
//   Likewise more than MAX_BINS phase bins per turn are averaged into MAX_BINS, so noise does
//   not fill the panel; the greyscale plots in the details keep every bin. Masked rows are flat, faint, dashed lines.
// - Profile and DM are single curves over their own range.
// - Changing view, plot or theme morphs the lines from what is on screen to the new shape.
//   Values in between are motion, not data; with reduced motion the change is immediate.

import { sparseAreaWeights } from "../core/display.js";
import { halfPeakBins, profileOf } from "./plots.js";

export const MAX_LINES = 20;
export const MAX_BINS = 64;
export const VIEWS = [
  { key: "time", label: "Time" },
  { key: "band", label: "Band" },
  { key: "profile", label: "Profile" },
  { key: "dm", label: "DM" },
];
const DURATION_MS = 420;

const median = (v) => {
  const s = [...v].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

/** Area-average a periodic series into at most `max` bins. */
const coarse = (values, max = MAX_BINS) =>
  values.length <= max
    ? values
    : sparseAreaWeights(values.length, max).map((taps) => {
        const total = taps.reduce((s, [, w]) => s + w, 0);
        return taps.reduce((s, [j, w]) => s + w * values[j], 0) / total;
      });

/** Average the unmasked rows of `array` into at most `max` lines, row 0 first. */
export function stackRows(array, max = MAX_LINES) {
  const masked = array.map((row) => row.every((v) => v === row[0]));
  const count = Math.min(max, array.length);
  const lines = sparseAreaWeights(array.length, count).map((taps) => {
    const total = taps.reduce((s, [, w]) => s + w, 0);
    const kept = taps.filter(([j]) => !masked[j]);
    const weight = kept.reduce((s, [, w]) => s + w, 0);
    if (weight < 0.5 * total) return null;
    const out = new Array(array[0].length).fill(0);
    for (const [j, w] of kept) for (let c = 0; c < out.length; c++) out[c] += (w * array[j][c]) / weight;
    const mid = median(out);
    return coarse(out).map((v) => v - mid);
  });
  return { lines, rows: array.length, masked: masked.filter(Boolean).length };
}

/** Two turns of a periodic series, with one wrapped point at each end so lines reach the edges. */
function twoTurns(values) {
  const n = values.length;
  return [values[n - 1], ...values, ...values, values[0]];
}

const unit = (values) => {
  const lo = Math.min(...values);
  const span = Math.max(...values) - lo;
  return values.map((v) => (span > 0 ? (v - lo) / span : 0));
};

/**
 * A view as resolution-free geometry. rows: [{base, y: [0..1 heights], faint}] bottom first,
 * where base is the line's resting place (0 bottom, 1 top of the stack); x0/x1 are the
 * fractions of the width at which the first and last point fall; stacked = many lines.
 */
export function viewShape(payload, summary, view) {
  if (view === "time" || view === "band") {
    const { lines, rows, masked } = stackRows(view === "time" ? payload.TvP : payload.FvP);
    const bins = Math.min(MAX_BINS, payload.TvP[0].length);
    // One scale for all lines: the highest point, or six times the bin-to-bin noise when nothing
    // stands out, so that plain noise looks like noise and not like a row of pulses.
    const seen = lines.filter(Boolean);
    const steps = seen.flatMap((l) => l.map((v, i) => Math.abs(v - l.at(i - 1))));
    const scatter = steps.length ? (1.4826 / Math.SQRT2) * median(steps) : 0;
    const scale = Math.max(...seen.map((l) => Math.max(...l)), 6 * scatter, 0) || 1;
    return {
      view,
      stacked: true,
      x0: -0.25 / bins,
      x1: 1 + 0.25 / bins,
      rows: lines.map((l, i) => ({ base: lines.length > 1 ? i / (lines.length - 1) : 0, faint: !l, y: twoTurns(l ? l.map((v) => v / scale) : new Array(bins).fill(0)) })),
      count: rows,
      masked,
    };
  }
  if (view === "profile") {
    const profile = profileOf(payload);
    const bins = profile.length;
    return { view, stacked: false, x0: -0.25 / bins, x1: 1 + 0.25 / bins, rows: [{ base: 0, faint: false, y: twoTurns(unit(profile)) }], half: halfPeakBins(profile).filter(Boolean).length, bins };
  }
  const values = Array.from(payload.DMc, Number);
  const range = summary.dmRange ?? [0, values.length - 1];
  const peak = values.indexOf(Math.max(...values));
  const inRange = Number.isFinite(summary.bestDm) && range[1] > range[0] && summary.bestDm >= range[0] && summary.bestDm <= range[1];
  return { view, stacked: false, x0: 0, x1: 1, rows: [{ base: 0, faint: false, y: unit(values) }], range, peakDm: range[0] + (peak / (values.length - 1)) * (range[1] - range[0]), marker: inRange ? (summary.bestDm - range[0]) / (range[1] - range[0]) : null };
}

/** The resting shape while a plot loads or none is open: quiet, evenly spaced lines. */
export const restShape = () => ({ view: null, stacked: true, x0: 0, x1: 1, rows: Array.from({ length: MAX_LINES }, (_, i) => ({ base: i / (MAX_LINES - 1), faint: false, y: [0, 0] })) });

export function caption(shape, summary) {
  if (!shape?.view) return "";
  if (shape.view === "profile") return "The whole signal added together, over two turns.";
  if (shape.view === "dm") return `Peak at DM ${shape.peakDm.toFixed(1)}.${shape.marker === null ? "" : ` Dashed: PSC's best, ${summary.bestDm.toFixed(1)}.`}`;
  const time = shape.view === "time";
  const per = shape.count / shape.rows.length;
  const noun = time ? "time slice" : "channel";
  const what = per === 1 ? `One ${noun}` : `${Number.isInteger(per) ? per : `About ${Math.max(2, Math.round(per))}`} ${noun}s`;
  return `${what} per line, ${time ? "first" : "lowest"} at the bottom.${shape.masked ? ` ${shape.masked} of ${shape.count} masked (dashed).` : ""}`;
}

/** Linear resampling, used only while lines are moving between two shapes. */
export function resample(y, n) {
  if (y.length === n) return y;
  return Array.from({ length: n }, (_, i) => {
    const t = (i / (n - 1)) * (y.length - 1);
    const j = Math.min(y.length - 2, Math.floor(t));
    return y[j] + (y[j + 1] - y[j]) * (t - j);
  });
}

const mix = (a, b, k) => a + (b - a) * k;
const mixAll = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
const ease = (p) => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2);
const parse = (c) => {
  const hex = /^#([0-9a-f]{6})$/i.exec(c.trim());
  return hex ? [0, 2, 4].map((i) => parseInt(hex[1].slice(i, i + 2), 16)) : [0, 0, 0];
};
const rgb = (c) => `rgb(${c.map(Math.round).join(",")})`;

/** What is on screen between two frames, as plain numbers. k from 0 to 1. */
export function between(from, to, k) {
  if (k >= 1) return to;
  const n = Math.max(from.rows.length, to.rows.length);
  const pick = (rows, i) => rows[Math.min(rows.length - 1, Math.floor((i * rows.length) / n))];
  return {
    ...to,
    x0: mix(from.x0, to.x0, k),
    x1: mix(from.x1, to.x1, k),
    width: mix(from.width, to.width, k),
    markerAlpha: mix(from.markerAlpha, to.markerAlpha, k),
    marker: to.marker ?? from.marker,
    field: mixAll(from.field, to.field, k),
    ink: mixAll(from.ink, to.ink, k),
    rows: Array.from({ length: n }, (_, i) => {
      const a = pick(from.rows, i);
      const b = pick(to.rows, i);
      const points = Math.max(a.y.length, b.y.length);
      return { y: mixAll(resample(a.y, points), resample(b.y, points), k), alpha: mix(a.alpha, b.alpha, k), dash: b.dash && a.dash };
    }),
  };
}

/**
 * The stage. canvas = the graph; host = the coloured field around it (its background and
 * text colour move with the lines). show(shape, colours) starts from whatever is drawn now.
 */
export function createStage(canvas, host, { onCursor = () => {} } = {}) {
  let now = null;
  let goal = null;
  let raf = 0;
  let cursor = null;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const size = () => ({ w: canvas.clientWidth || 360, h: canvas.clientHeight || 196 });

  /** Shape heights (0..1) to pixels down the canvas. */
  function place(shape, { field, ink }) {
    const { h } = size();
    const lift = shape.view === null ? 0 : 38;
    const bottom = shape.stacked ? h - 8 : h - 20;
    const run = shape.stacked ? h - 8 - 46 : 0;
    const tall = shape.stacked ? lift : h - 44;
    return {
      x0: shape.x0,
      x1: shape.x1,
      width: shape.stacked ? 1.2 : 2,
      marker: shape.marker ?? null,
      markerAlpha: shape.marker == null ? 0 : 1,
      field: parse(field),
      ink: parse(ink),
      rows: shape.rows.map((r) => ({ y: r.y.map((v) => bottom - r.base * run - v * tall), alpha: r.faint ? 0.5 : shape.view === null ? 0.35 : 1, dash: r.faint })),
    };
  }

  function draw() {
    if (!now) return;
    const { w, h } = size();
    const ratio = Math.min(Math.max(devicePixelRatio || 1, 1), 3);
    if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
      canvas.width = Math.round(w * ratio);
      canvas.height = Math.round(h * ratio);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const field = rgb(now.field);
    const ink = rgb(now.ink);
    host.style.background = field;
    host.style.color = ink;
    ctx.lineJoin = "round";
    // Top line first, so each line hides what is behind it.
    for (let i = now.rows.length - 1; i >= 0; i--) {
      const { y, alpha, dash } = now.rows[i];
      const step = ((now.x1 - now.x0) * w) / (y.length - 1);
      ctx.beginPath();
      y.forEach((v, j) => (j ? ctx.lineTo(now.x0 * w + j * step, v) : ctx.moveTo(now.x0 * w, v)));
      const line = new Path2D();
      y.forEach((v, j) => (j ? line.lineTo(now.x0 * w + j * step, v) : line.moveTo(now.x0 * w, v)));
      ctx.lineTo(now.x1 * w, h + 4);
      ctx.lineTo(now.x0 * w, h + 4);
      ctx.closePath();
      ctx.fillStyle = field;
      ctx.fill();
      ctx.globalAlpha = alpha;
      ctx.strokeStyle = ink;
      ctx.lineWidth = now.width;
      ctx.setLineDash(dash ? [2, 4] : []);
      ctx.stroke(line);
      ctx.globalAlpha = 1;
    }
    ctx.lineWidth = 1;
    ctx.strokeStyle = ink;
    if (now.markerAlpha > 0 && now.marker !== null) vertical(ctx, now.marker * w, h, [4, 4], now.markerAlpha);
    if (cursor !== null) vertical(ctx, cursor * w, h, [], 1);
  }
  function vertical(ctx, x, h, dash, alpha) {
    ctx.globalAlpha = alpha;
    ctx.setLineDash(dash);
    ctx.beginPath();
    ctx.moveTo(Math.round(x) + 0.5, 4);
    ctx.lineTo(Math.round(x) + 0.5, h - 2);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
  }

  function show(shape, colours, { instant = false } = {}) {
    cancelAnimationFrame(raf);
    goal = { shape, colours };
    const to = place(shape, colours);
    const from = now;
    if (!from || instant || still()) {
      now = to;
      return draw();
    }
    const begun = performance.now();
    const tick = (t) => {
      const p = Math.min(1, Math.max(0, (t - begun) / DURATION_MS));
      now = between(from, to, ease(p));
      draw();
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }

  const setCursor = (f) => {
    cursor = f === null ? null : Math.min(1, Math.max(0, f));
    draw();
    onCursor(cursor);
  };
  canvas.addEventListener("pointermove", (ev) => {
    const r = canvas.getBoundingClientRect();
    if (goal?.shape.view) setCursor((ev.clientX - r.left) / r.width);
  });
  canvas.addEventListener("pointerleave", () => setCursor(null));
  canvas.addEventListener("blur", () => setCursor(null));
  canvas.addEventListener("keydown", (ev) => {
    if ((ev.key !== "ArrowRight" && ev.key !== "ArrowLeft") || !goal?.shape.view) return;
    ev.preventDefault();
    setCursor((cursor ?? 0.5) + (ev.key === "ArrowRight" ? 1 : -1) * (ev.shiftKey ? 0.05 : 0.005));
  });
  return { show, redraw: (colours) => goal && show(goal.shape, colours ?? goal.colours, { instant: true }), clearCursor: () => setCursor(null) };
}

/** The cursor in words: phase and height, or trial DM and height. */
export function readout(shape, at) {
  if (at === null || !shape?.view) return null;
  if (shape.stacked) return `Phase ${(2 * at).toFixed(2)} of two turns.`;
  const y = shape.rows[0].y;
  const i = Math.min(y.length - 1, Math.max(0, Math.round(((at - shape.x0) / (shape.x1 - shape.x0)) * (y.length - 1))));
  const height = `${Math.round(100 * y[i])}% of peak height.`;
  return shape.view === "dm" ? `DM ${(shape.range[0] + at * (shape.range[1] - shape.range[0])).toFixed(1)} pc cm⁻³, ${height}` : `Phase ${(2 * at).toFixed(2)}, ${height}`;
}
