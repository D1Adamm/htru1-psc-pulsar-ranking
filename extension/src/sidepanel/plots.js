// Small canvas plots for the side panel. Display only; no analysis happens here.

import { areaResize } from "../core/resample.js";

const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

export function linePlot(canvas, values) {
  const ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  ctx.clearRect(0, 0, width, height);
  if (!values || values.length < 2) return;
  let lo = Infinity;
  let hi = -Infinity;
  for (const v of values) {
    lo = Math.min(lo, v);
    hi = Math.max(hi, v);
  }
  const span = hi - lo || 1;
  const pad = 6;
  ctx.strokeStyle = cssVar("--plot-line") || "#3b5bdb";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  values.forEach((v, i) => {
    const x = pad + (i / (values.length - 1)) * (width - 2 * pad);
    const y = height - pad - ((v - lo) / span) * (height - 2 * pad);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

/** Grayscale heatmap, rows top to bottom as stored (first row at the top). */
export function heatmap(canvas, array) {
  const ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  const grid = areaResize(array, [height, width]);
  let lo = Infinity;
  let hi = -Infinity;
  for (const row of grid) for (const v of row) {
    lo = Math.min(lo, v);
    hi = Math.max(hi, v);
  }
  const span = hi - lo || 1;
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  const image = ctx.createImageData(width, height);
  grid.forEach((row, y) =>
    row.forEach((v, x) => {
      const t = (v - lo) / span;
      const shade = Math.round(255 * (dark ? t : 1 - t));
      const i = 4 * (y * width + x);
      image.data[i] = image.data[i + 1] = image.data[i + 2] = shade;
      image.data[i + 3] = 255;
    }),
  );
  ctx.putImageData(image, 0, 0);
}
