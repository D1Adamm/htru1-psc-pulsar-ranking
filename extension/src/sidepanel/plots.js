// Side panel plots (Milestone 6, ported from design/prototypes/assistant/plots.js). Display only: nothing here feeds a feature or score.
//
// - phaseView: profile, FvP and TvP on one shared phase axis, with a synchronized cursor,
//   drag-to-zoom, keyboard stepping and preset ranges. Heatmaps use the extension's own
//   display grid (src/core/display.js) at native resolution and are drawn without smoothing,
//   in PSC orientation (row 0 at the bottom, two cycles, high values dark, masked rows tinted).
// - dmPlot: the DM curve over the searched range with the best DM marked and a hover readout.
// - priorityRuler: the held-out reference of the candidate's survey as two rows of unit
//   marks, the candidate as an ink tick, and the Lower / Unclear / Higher zones that the
//   EXP-017 band rule defines from those same marks.
// Colours come from CSS custom properties, read at draw time.

import { heatmapGrid, maskedRows } from "../core/display.js";
import { mark, stackLevels } from "./rulers.js";

export const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const FONT = () => `11px ${css("--font") || "system-ui, sans-serif"}`;
const SVG = "http://www.w3.org/2000/svg";
const svgEl = (name, attrs = {}) => {
  const node = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
};
export const minus = (s) => String(s).replace(/^-/, "−");

function setup(canvas, height) {
  const width = Math.max(120, Math.round(canvas.getBoundingClientRect().width || canvas.parentElement.clientWidth || 300));
  const ratio = Math.min(Math.max(globalThis.devicePixelRatio || 1, 1), 3);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  canvas.style.height = `${height}px`;
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);
  ctx.font = FONT();
  return { ctx, width, height };
}

const rgb = (hex, fallback) => {
  const m = /^#([0-9a-f]{6})$/i.exec(hex) ? hex.slice(1) : fallback;
  return [0, 2, 4].map((i) => parseInt(m.slice(i, i + 2), 16));
};

function niceStep(span, target = 4) {
  const raw = span / target;
  const p = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw) ?? 10 * p;
}
const fmtTick = (v, step) => minus(v.toFixed(Math.max(0, -Math.floor(Math.log10(step) + 1e-9))));

/** Native-resolution heatmap image for both cycles (one pixel per bin and row). */
function heatImage(array) {
  const rows = array.length;
  const bins = array[0].length;
  const grid = heatmapGrid(array, { width: bins * 2, height: Math.min(rows, 512), cycles: 2 });
  const off = document.createElement("canvas");
  off.width = grid.width;
  off.height = grid.height;
  const ctx = off.getContext("2d");
  const img = ctx.createImageData(grid.width, grid.height);
  const tint = rgb(css("--masked"), "e8d9b0");
  for (let y = 0; y < grid.height; y++) {
    for (let x = 0; x < grid.width; x++) {
      const p = y * grid.width + x;
      const i = 4 * p;
      if (grid.masked[y]) [img.data[i], img.data[i + 1], img.data[i + 2]] = tint;
      else img.data[i] = img.data[i + 1] = img.data[i + 2] = grid.shades[p];
      img.data[i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  return { off, bins, rows, masked: maskedRows(array).filter(Boolean).length };
}

export function profileOf(payload) {
  const bins = payload.FvP[0].length;
  if (Array.isArray(payload.profile) && payload.profile.length === bins) return Array.from(payload.profile, Number);
  const out = new Array(bins).fill(0);
  for (const row of payload.FvP) row.forEach((v, i) => (out[i] += v / payload.FvP.length));
  return out;
}

/** Bins at or above half the peak (above the minimum), as the native duty cycle measures them. */
export function halfPeakBins(profile) {
  const lo = Math.min(...profile);
  const hi = Math.max(...profile);
  const half = lo + 0.5 * (hi - lo);
  return profile.map((v) => hi > lo && v >= half);
}

export const peakBin = (profile) => profile.reduce((best, v, i) => (v > profile[best] ? i : best), 0);

/** A compact two-cycle profile for the Overview: line only, cycle divider, no axes. */
export function miniProfile(canvas, profile) {
  const { ctx, width, height } = setup(canvas, 56);
  const n = profile.length;
  const series = [...profile, ...profile];
  const lo = Math.min(...series);
  const hi = Math.max(...series);
  const x = (i) => ((i + 0.5) / (2 * n)) * width;
  const y = (v) => height - 4 - ((v - lo) / (hi - lo || 1)) * (height - 8);
  ctx.strokeStyle = css("--rule");
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(Math.round(width / 2) + 0.5, 0);
  ctx.lineTo(Math.round(width / 2) + 0.5, height);
  ctx.stroke();
  ctx.strokeStyle = css("--plot-ink");
  ctx.lineWidth = 1.5;
  ctx.lineJoin = "round";
  ctx.beginPath();
  series.forEach((v, i) => (i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v))));
  ctx.stroke();
}

/**
 * Linked phase view. `figures` = {profile, fvp, tvp} canvases; `readout` = element for the
 * cursor reading. Returns {redraw, setRange, reset, state}.
 */
export function phaseView({ payload, summary, figures, readout, onChange = () => {} }) {
  const profile = profileOf(payload);
  const bins = profile.length;
  const half = halfPeakBins(profile);
  const images = {};
  const state = { lo: 0, hi: 2, cursor: null, pinned: false, drag: null, large: false };
  const M = { left: 34, right: 6, top: 6 };

  const heights = () => (state.large ? { profile: 140, fvp: 220, tvp: 200 } : { profile: 96, fvp: 132, tvp: 120 });
  const plotX = (phase, w) => M.left + ((phase - state.lo) / (state.hi - state.lo)) * (w - M.left - M.right);
  const phaseAt = (px, w) => state.lo + ((px - M.left) / (w - M.left - M.right)) * (state.hi - state.lo);
  const clampPhase = (p) => Math.min(Math.max(p, 0), 2);

  function xTicks(ctx, w, y0, y1, labels) {
    const step = niceStep(state.hi - state.lo, w < 260 ? 3 : 4);
    ctx.fillStyle = css("--ink-3");
    ctx.strokeStyle = css("--rule");
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (let t = Math.ceil(state.lo / step - 1e-9) * step; t <= state.hi + 1e-9; t += step) {
      const x = Math.round(plotX(t, w)) + 0.5;
      ctx.beginPath();
      ctx.moveTo(x, y1);
      ctx.lineTo(x, y1 + 3);
      ctx.stroke();
      if (labels) ctx.fillText(fmtTick(t, step), Math.min(Math.max(x, M.left + 6), w - 8), y1 + 4);
    }
    // The boundary between the two cycles.
    if (state.lo < 1 && state.hi > 1) {
      const x = Math.round(plotX(1, w)) + 0.5;
      ctx.setLineDash([2, 3]);
      ctx.beginPath();
      ctx.moveTo(x, y0);
      ctx.lineTo(x, y1);
      ctx.stroke();
      ctx.setLineDash([]);
    }
  }

  function yLabels(ctx, y0, y1, top, bottom) {
    ctx.fillStyle = css("--ink-3");
    ctx.textAlign = "right";
    ctx.textBaseline = "top";
    ctx.fillText(top, M.left - 4, y0);
    ctx.textBaseline = "bottom";
    ctx.fillText(bottom, M.left - 4, y1);
  }

  function overlays(ctx, w, y0, y1) {
    if (state.drag && Math.abs(state.drag.b - state.drag.a) > 0) {
      const a = plotX(Math.min(state.drag.a, state.drag.b), w);
      const b = plotX(Math.max(state.drag.a, state.drag.b), w);
      ctx.fillStyle = css("--ink");
      ctx.globalAlpha = 0.12;
      ctx.fillRect(a, y0, b - a, y1 - y0);
      ctx.globalAlpha = 1;
    }
    if (state.cursor !== null && state.cursor >= state.lo && state.cursor <= state.hi) {
      const x = Math.round(plotX(state.cursor, w)) + 0.5;
      ctx.lineWidth = 3;
      ctx.strokeStyle = css("--sheet");
      ctx.beginPath();
      ctx.moveTo(x, y0);
      ctx.lineTo(x, y1);
      ctx.stroke();
      ctx.lineWidth = 1;
      ctx.strokeStyle = css("--ink");
      ctx.beginPath();
      ctx.moveTo(x, y0);
      ctx.lineTo(x, y1);
      ctx.stroke();
    }
  }

  function drawProfile() {
    const { ctx, width: w, height: h } = setup(figures.profile, heights().profile);
    const y0 = M.top;
    const y1 = h - 4;
    const lo = Math.min(...profile);
    const hi = Math.max(...profile);
    const y = (v) => y1 - 2 - ((v - lo) / (hi - lo || 1)) * (y1 - y0 - 6);
    ctx.save();
    ctx.beginPath();
    ctx.rect(M.left, 0, w - M.left - M.right, h);
    ctx.clip();
    // Bins above half the peak: the native pulse-width measurement, shown where it is taken.
    ctx.fillStyle = css("--halfpeak");
    for (let c = 0; c < 2; c++) {
      half.forEach((on, i) => {
        if (!on) return;
        const a = plotX(c + i / bins, w);
        const b = plotX(c + (i + 1) / bins, w);
        ctx.fillRect(a, y0, Math.max(1, b - a), y1 - y0);
      });
    }
    ctx.strokeStyle = css("--plot-ink");
    ctx.lineWidth = 1.5;
    ctx.lineJoin = "round";
    ctx.beginPath();
    for (let i = 0; i < 2 * bins; i++) {
      const px = plotX((i + 0.5) / bins, w);
      const py = y(profile[i % bins]);
      i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
    }
    ctx.stroke();
    ctx.restore();
    ctx.strokeStyle = css("--rule-strong");
    ctx.lineWidth = 1;
    ctx.strokeRect(M.left + 0.5, y0 + 0.5, w - M.left - M.right - 1, y1 - y0 - 1);
    yLabels(ctx, y0 + 1, y1 - 1, "peak", "min");
    xTicks(ctx, w, y0, y1, false);
    overlays(ctx, w, y0, y1);
  }

  function drawHeat(key, array, topLabel, bottomLabel, labels) {
    images[key] ??= heatImage(array);
    const img = images[key];
    const { ctx, width: w, height: h } = setup(figures[key], heights()[key]);
    const y0 = M.top;
    const y1 = h - (labels ? 18 : 4);
    ctx.imageSmoothingEnabled = false;
    const sx = state.lo * img.bins;
    const sw = (state.hi - state.lo) * img.bins;
    ctx.drawImage(img.off, sx, 0, sw, img.off.height, M.left, y0, w - M.left - M.right, y1 - y0);
    ctx.strokeStyle = css("--rule-strong");
    ctx.lineWidth = 1;
    ctx.strokeRect(M.left + 0.5, y0 + 0.5, w - M.left - M.right - 1, y1 - y0 - 1);
    yLabels(ctx, y0 + 1, y1 - 1, topLabel, bottomLabel);
    xTicks(ctx, w, y0, y1, labels);
    overlays(ctx, w, y0, y1);
  }

  const [f0, f1] = summary.frequencyMHz ?? [null, null];
  function redraw() {
    drawProfile();
    drawHeat("fvp", payload.FvP, f1 != null ? String(Math.round(f1)) : "top", f0 != null ? String(Math.round(f0)) : "bottom", false);
    drawHeat("tvp", payload.TvP, String(payload.TvP.length), "1", true);
    writeReadout();
  }

  function writeReadout() {
    if (!readout) return;
    if (state.cursor === null) {
      readout.textContent = "Point at a plot to read phase. Drag across a plot to zoom.";
      return;
    }
    const p = state.cursor;
    const bin = Math.min(bins - 1, Math.floor((p % 1) * bins));
    const lo = Math.min(...profile);
    const hi = Math.max(...profile);
    const rel = (profile[bin] - lo) / (hi - lo || 1);
    readout.textContent = `Phase ${p.toFixed(3)} (bin ${bin + 1} of ${bins}): profile at ${Math.round(100 * rel)}% of its peak${half[bin] ? ", inside the half-peak width" : ""}.`;
  }

  function setRange(lo, hi) {
    const minSpan = Math.max(2 / bins, 0.02);
    let a = clampPhase(Math.min(lo, hi));
    let b = clampPhase(Math.max(lo, hi));
    if (b - a < minSpan) {
      const mid = (a + b) / 2;
      a = clampPhase(mid - minSpan / 2);
      b = Math.min(2, a + minSpan);
    }
    state.lo = a;
    state.hi = b;
    redraw();
    onChange(state);
  }

  const peak = (peakBin(profile) + 0.5) / bins;
  const presets = {
    two: () => setRange(0, 2),
    pulse: () => {
      const width = Math.max(4, half.filter(Boolean).length) / bins;
      const c = peak < 0.25 ? peak + 1 : peak;
      setRange(c - 2.5 * width, c + 2.5 * width);
    },
  };
  // One cycle centred on the pulse, kept inside the two drawn cycles.
  presets.one = () => {
    const c = peak < 0.5 ? peak + 1 : peak;
    const a = Math.min(Math.max(c - 0.5, 0), 1);
    setRange(a, a + 1);
  };

  for (const [key, canvas] of Object.entries(figures)) {
    canvas.tabIndex = 0;
    const local = (ev) => {
      const r = canvas.getBoundingClientRect();
      return phaseAt(ev.clientX - r.left, r.width);
    };
    canvas.addEventListener("pointerdown", (ev) => {
      canvas.setPointerCapture(ev.pointerId);
      state.drag = { a: clampPhase(local(ev)), b: clampPhase(local(ev)), x: ev.clientX };
    });
    canvas.addEventListener("pointermove", (ev) => {
      const p = clampPhase(local(ev));
      if (state.drag) state.drag.b = p;
      if (!state.pinned || state.drag) state.cursor = p;
      redraw();
    });
    canvas.addEventListener("pointerup", (ev) => {
      const d = state.drag;
      state.drag = null;
      if (d && Math.abs(ev.clientX - d.x) > 6) setRange(d.a, d.b);
      else {
        state.pinned = !state.pinned || Math.abs((state.cursor ?? -1) - clampPhase(local(ev))) > 0.01;
        state.cursor = clampPhase(local(ev));
        redraw();
      }
    });
    canvas.addEventListener("pointerleave", () => {
      if (!state.pinned && !state.drag) {
        state.cursor = null;
        redraw();
      }
    });
    canvas.addEventListener("dblclick", () => presets.two());
    canvas.addEventListener("keydown", (ev) => {
      const step = (ev.shiftKey ? 10 : 1) / bins;
      if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
        state.cursor = clampPhase((state.cursor ?? (state.lo + state.hi) / 2) + (ev.key === "ArrowRight" ? step : -step));
        state.pinned = true;
        redraw();
        ev.preventDefault();
      } else if (ev.key === "+" || ev.key === "=") {
        const c = state.cursor ?? (state.lo + state.hi) / 2;
        const span = (state.hi - state.lo) / 2;
        setRange(c - span / 2, c + span / 2);
        ev.preventDefault();
      } else if (ev.key === "-") {
        const c = (state.lo + state.hi) / 2;
        const span = (state.hi - state.lo) * 2;
        setRange(c - span / 2, c + span / 2);
        ev.preventDefault();
      } else if (ev.key === "Escape" && state.cursor !== null) {
        state.cursor = null;
        state.pinned = false;
        redraw();
      }
    });
    void key;
  }

  return {
    state,
    redraw,
    setRange,
    presets,
    setLarge(on) {
      state.large = on;
      redraw();
    },
    info: () => ({ bins, peak, halfBins: half.filter(Boolean).length, fvpMasked: (images.fvp ??= heatImage(payload.FvP)).masked, fvpRows: payload.FvP.length, tvpMasked: (images.tvp ??= heatImage(payload.TvP)).masked, tvpRows: payload.TvP.length }),
    resetImages() {
      for (const k of Object.keys(images)) delete images[k];
    },
  };
}

/** DM curve with the best DM marked; returns a function that writes the hover reading. */
export function dmPlot(canvas, payload, summary, readout) {
  const values = Array.from(payload.DMc, Number);
  const [d0, d1] = summary.dmRange ?? [0, values.length - 1];
  const best = summary.bestDm;
  const M = { left: 34, right: 8, top: 6, bottom: 18 };
  let cursor = null;
  const dmAt = (i) => d0 + (i / (values.length - 1)) * (d1 - d0);
  const peakIdx = values.reduce((b, v, i) => (v > values[b] ? i : b), 0);

  function draw() {
    const { ctx, width: w, height: h } = setup(canvas, 96);
    const x = (dm) => M.left + ((dm - d0) / (d1 - d0 || 1)) * (w - M.left - M.right);
    const lo = Math.min(...values);
    const hi = Math.max(...values);
    const y = (v) => h - M.bottom - 2 - ((v - lo) / (hi - lo || 1)) * (h - M.top - M.bottom - 6);
    ctx.strokeStyle = css("--rule-strong");
    ctx.lineWidth = 1;
    ctx.strokeRect(M.left + 0.5, M.top + 0.5, w - M.left - M.right - 1, h - M.top - M.bottom - 1);
    if (Number.isFinite(best) && best >= d0 && best <= d1) {
      ctx.strokeStyle = css("--ink-3");
      ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(Math.round(x(best)) + 0.5, M.top);
      ctx.lineTo(Math.round(x(best)) + 0.5, h - M.bottom);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    ctx.strokeStyle = css("--plot-ink");
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    values.forEach((v, i) => (i ? ctx.lineTo(x(dmAt(i)), y(v)) : ctx.moveTo(x(dmAt(i)), y(v))));
    ctx.stroke();
    const step = niceStep(d1 - d0, w < 260 ? 3 : 4);
    ctx.fillStyle = css("--ink-3");
    ctx.strokeStyle = css("--rule");
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (let t = Math.ceil(d0 / step - 1e-9) * step; t <= d1 + 1e-9; t += step) {
      const px = Math.round(x(t)) + 0.5;
      ctx.beginPath();
      ctx.moveTo(px, h - M.bottom);
      ctx.lineTo(px, h - M.bottom + 3);
      ctx.stroke();
      ctx.fillText(fmtTick(t, step), Math.min(Math.max(px, M.left + 6), w - 10), h - M.bottom + 4);
    }
    ctx.textAlign = "right";
    ctx.textBaseline = "top";
    ctx.fillText("peak", M.left - 4, M.top + 1);
    ctx.textBaseline = "bottom";
    ctx.fillText("min", M.left - 4, h - M.bottom - 1);
    if (cursor !== null) {
      const px = Math.round(x(dmAt(cursor))) + 0.5;
      ctx.lineWidth = 3;
      ctx.strokeStyle = css("--sheet");
      ctx.beginPath();
      ctx.moveTo(px, M.top);
      ctx.lineTo(px, h - M.bottom);
      ctx.stroke();
      ctx.lineWidth = 1;
      ctx.strokeStyle = css("--ink");
      ctx.beginPath();
      ctx.moveTo(px, M.top);
      ctx.lineTo(px, h - M.bottom);
      ctx.stroke();
    }
    if (readout) {
      readout.textContent =
        cursor === null
          ? `Peak at DM ${dmAt(peakIdx).toFixed(1)}; PSC's best DM ${Number.isFinite(best) ? best.toFixed(1) : "not given"}.`
          : `DM ${dmAt(cursor).toFixed(1)} pc cm⁻³: ${Math.round((100 * (values[cursor] - lo)) / (hi - lo || 1))}% of the curve's range.`;
    }
  }
  canvas.tabIndex = 0;
  const idxAt = (ev) => {
    const r = canvas.getBoundingClientRect();
    const f = (ev.clientX - r.left - M.left) / (r.width - M.left - M.right);
    return Math.round(Math.min(Math.max(f, 0), 1) * (values.length - 1));
  };
  canvas.addEventListener("pointermove", (ev) => ((cursor = idxAt(ev)), draw()));
  canvas.addEventListener("pointerleave", () => ((cursor = null), draw()));
  canvas.addEventListener("keydown", (ev) => {
    if (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft") return;
    cursor = Math.min(values.length - 1, Math.max(0, (cursor ?? peakIdx) + (ev.key === "ArrowRight" ? 1 : -1) * (ev.shiftKey ? 10 : 1)));
    draw();
    ev.preventDefault();
  });
  draw();
  return { redraw: draw, peakDm: dmAt(peakIdx), range: [d0, d1], trials: values.length };
}

/**
 * Review-priority ruler. priority = priorityBand(...) result (or null with value for an
 * out-of-coverage score). Two rows: held-out known-pulsar units; held-out RFI and noise
 * units. Zones under the axis: Lower | Unclear | Higher, from the same marks.
 */
export function priorityRuler({ value, priority, struck = false, label, numeric = false, width = 320 }) {
  const pad = 8;
  // One row per class. Within a row, units closer than one mark width are spread over
  // three sub-rows (Milestone 6: dense RFI clusters no longer merge into one smudge).
  const rows = { known_pulsar: 13, rfi: 33, noise: 52 };
  const sub = [0, -5.5, 5.5];
  const axisY = 64;
  const height = numeric ? 106 : 90;
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, width: "100%", role: "img", "aria-label": label, class: "pruler", preserveAspectRatio: "none" });
  svg.style.height = `${height}px`;
  const all = [...priority.pulsar.values, ...priority.other.rfi, ...priority.other.noise];
  const refLo = Math.min(...all);
  const refHi = Math.max(...all);
  const span = refHi - refLo || 1;
  const lo = refLo - 0.12 * span;
  const hi = refHi + 0.12 * span;
  const x = (v) => pad + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo)) * (width - 2 * pad);

  // Zones (EXP-017 A5): Lower below a, Higher from b, Unclear between.
  const a = Math.min(priority.pulsar.min, priority.other.max);
  const b = Math.max(priority.pulsar.min, priority.other.max);
  const zoneY = axisY + 8;
  const zones = [
    ["Lower", pad, x(a)],
    ["Unclear", x(a), x(b)],
    ["Higher", x(b), width - pad],
  ];
  for (const [name, x0, x1] of zones) {
    if (x1 - x0 < 2) continue;
    const g = svgEl("g", { class: `zone zone-${name.toLowerCase()}${priority.band === name.toLowerCase() && !struck ? " is-here" : ""}` });
    g.append(svgEl("line", { x1: x0 + 1.5, x2: x1 - 1.5, y1: zoneY, y2: zoneY }));
    g.append(svgEl("line", { x1: x0 + 1.5, x2: x0 + 1.5, y1: zoneY - 3, y2: zoneY }), svgEl("line", { x1: x1 - 1.5, x2: x1 - 1.5, y1: zoneY - 3, y2: zoneY }));
    if (x1 - x0 > 44) {
      const t = svgEl("text", { x: (x0 + x1) / 2, y: zoneY + 12, "text-anchor": "middle" });
      t.textContent = name;
      g.append(t);
    }
    svg.append(g);
  }

  svg.append(svgEl("line", { x1: pad, x2: width - pad, y1: axisY + 0.5, y2: axisY + 0.5, class: "axis" }));
  for (const [key, values, r] of [["known_pulsar", priority.pulsar.values, 3.4], ["rfi", priority.other.rfi, 3], ["noise", priority.other.noise, 3.4]]) {
    const xs = values.map(x);
    const levels = stackLevels(xs, 2 * r + 1.5, sub.length - 1);
    xs.forEach((px, i) => mark(svg, key, px, rows[key] + sub[levels[i]], r));
  }

  if (Number.isFinite(value)) {
    const off = value < lo ? "low" : value > hi ? "high" : null;
    const tx = Math.round(x(value)) + 0.5;
    svg.append(svgEl("line", { x1: tx, x2: tx, y1: 4, y2: axisY + 6, class: `tick${struck ? " struck" : ""}` }));
    if (off) {
      const dir = off === "low" ? -1 : 1;
      svg.append(svgEl("path", { d: `M${tx + dir * 6} ${axisY - 4} l${dir * 5} 4 l${-dir * 5} 4`, class: "tick-arrow" }));
    }
  }
  if (numeric) {
    const step = niceStep(hi - lo, 5);
    for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) {
      const tx = x(t);
      const tt = svgEl("text", { x: tx, y: height - 2, "text-anchor": "middle", class: "num" });
      tt.textContent = fmtTick(t, step);
      svg.append(tt);
    }
  }
  return svg;
}
