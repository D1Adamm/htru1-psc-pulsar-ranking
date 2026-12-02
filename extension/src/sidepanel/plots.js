// Canvas plots for the side panel. Display only; no analysis happens here.
// The grids come from core/display.js (pure, tested in Node): PSC orientation (row 0 at
// the bottom), two phase cycles, high values dark in both themes, masked rows tinted.

import { heatmapGrid, repeatCycles } from "../core/display.js";

const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/**
 * Size the backing store to the canvas's laid-out width times the device pixel ratio,
 * keeping the aspect ratio of its width/height attributes (CSS sets width: 100%,
 * height: auto). Returns the CSS size and the ratio.
 */
function prepare(canvas) {
  canvas.dataset.aspect ??= String(canvas.height / canvas.width);
  canvas.dataset.baseWidth ??= String(canvas.width); // used while the canvas is not laid out
  const width = canvas.clientWidth || Number(canvas.dataset.baseWidth);
  const height = Math.round(width * Number(canvas.dataset.aspect));
  const ratio = Math.min(Math.max(globalThis.devicePixelRatio || 1, 1), 3);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  return { width, height, ratio };
}

export function linePlot(canvas, values, { cycles = 1 } = {}) {
  const { width, height, ratio } = prepare(canvas);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, width, height);
  if (!values || values.length < 2) return;
  const series = cycles > 1 ? repeatCycles(Array.from(values), cycles) : Array.from(values);
  let lo = Infinity;
  let hi = -Infinity;
  for (const v of series) {
    lo = Math.min(lo, v);
    hi = Math.max(hi, v);
  }
  const span = hi - lo || 1;
  const pad = 6;
  const x = (i) => pad + (i / (series.length - 1)) * (width - 2 * pad);
  if (cycles > 1) {
    // A faint line where the second cycle starts.
    ctx.strokeStyle = cssVar("--border") || "#d9dde3";
    ctx.lineWidth = 1;
    ctx.beginPath();
    const mid = x(series.length / cycles - 0.5);
    ctx.moveTo(mid, 2);
    ctx.lineTo(mid, height - 2);
    ctx.stroke();
  }
  ctx.strokeStyle = cssVar("--plot-line") || "#3b5bdb";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  series.forEach((v, i) => {
    const y = height - pad - ((v - lo) / span) * (height - 2 * pad);
    if (i === 0) ctx.moveTo(x(i), y);
    else ctx.lineTo(x(i), y);
  });
  ctx.stroke();
}

const hex = (value, fallback) => {
  const m = /^#([0-9a-f]{6})$/i.exec(value) ? value.slice(1) : fallback;
  return [0, 2, 4].map((i) => parseInt(m.slice(i, i + 2), 16));
};

/** Grey-scale heatmap in PSC's orientation (two cycles, masked rows tinted). */
export function heatmap(canvas, array) {
  const { width, height, ratio } = prepare(canvas);
  const grid = heatmapGrid(array, { width: Math.round(width * ratio), height: Math.round(height * ratio), cycles: 2 });
  const ctx = canvas.getContext("2d");
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const tint = hex(cssVar("--plot-masked"), "e8d9b0");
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
  // No divider between the cycles: PSC draws none, and it would hide a pulse at phase 0.
}
