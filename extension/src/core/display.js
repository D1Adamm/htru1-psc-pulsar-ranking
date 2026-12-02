// Display grids for the side panel's FvP and TvP plots. Pure (no canvas); plots.js paints.
// Display only: nothing here feeds the features, the CNN input or the score.
//
// Matches PSC's own diagnostic plots (psrplots.js, read in the 2026-12-01 audit):
// - row 0 of the array (lowest frequency, first subintegration) is drawn at the BOTTOM;
// - phase is shown for TWO cycles, so a pulse near phase 0 is not split across edges;
// - linear grey scale over the array, high values dark, in light and dark themes alike.
// One deliberate difference: masked (constant) rows are flagged so the painter can tint
// them, instead of drawing them white like empty sky. Their stored value is excluded
// from the contrast range, which is otherwise PSC's min-max.

/** True for rows that are constant: masked channels or blank subintegrations (same rule as features.nonblankRows). */
export function maskedRows(array) {
  return array.map((row) => {
    let lo = Infinity;
    let hi = -Infinity;
    for (const v of row) {
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    return !(hi - lo > 0);
  });
}

/** Sparse area weights: output bin i averages the input bins it overlaps, by overlap. */
export function sparseAreaWeights(nIn, nOut) {
  if (!(nIn >= 1 && nOut >= 1)) throw new Error(`sizes must be positive, got ${nIn} -> ${nOut}`);
  const scale = nIn / nOut;
  const out = [];
  for (let i = 0; i < nOut; i++) {
    const start = i * scale;
    const stop = (i + 1) * scale;
    const taps = [];
    for (let j = Math.floor(start); j < Math.min(Math.ceil(stop), nIn); j++) {
      const overlap = Math.min(stop, j + 1) - Math.max(start, j);
      if (overlap > 1e-12) taps.push([j, overlap / scale]);
    }
    out.push(taps);
  }
  return out;
}

/**
 * @param {number[][]} array  rows x phase bins, as PSC stores it
 * @param {object} options
 * @param {number} options.width   output pixels across, for all cycles together
 * @param {number} options.height  output pixels down
 * @param {number} [options.cycles=2]
 * @returns {{width: number, height: number, cycles: number, shades: Uint8ClampedArray, masked: Uint8Array, range: [number, number] | null}}
 *   shades: one grey level per pixel (0 = black), row-major, top row first.
 *   masked: per output row, 1 when at least half of it comes from masked rows.
 */
export function heatmapGrid(array, { width, height, cycles = 2 }) {
  const nRows = array.length;
  const nCols = array[0]?.length ?? 0;
  if (!nRows || !nCols) throw new Error("expected a non-empty 2-D array");
  const perCycle = Math.max(1, Math.floor(width / cycles));
  const outWidth = perCycle * cycles;
  const isMasked = maskedRows(array);
  const rowTaps = sparseAreaWeights(nRows, height);
  const colTaps = sparseAreaWeights(nCols, perCycle);

  // Rows first (unmasked inputs only, weights renormalized), then columns.
  const grid = new Float64Array(height * perCycle);
  const masked = new Uint8Array(height);
  const tmp = new Float64Array(nCols);
  let lo = Infinity;
  let hi = -Infinity;
  for (let y = 0; y < height; y++) {
    // Output row y counts from the top; PSC's row 0 is at the bottom.
    const taps = rowTaps[height - 1 - y];
    tmp.fill(0);
    let kept = 0;
    let total = 0;
    for (const [j, w] of taps) {
      total += w;
      if (isMasked[j]) continue;
      kept += w;
      const src = array[j];
      for (let c = 0; c < nCols; c++) tmp[c] += w * src[c];
    }
    if (kept < 0.5 * total) {
      masked[y] = 1;
      continue;
    }
    for (let x = 0; x < perCycle; x++) {
      let v = 0;
      for (const [c, w] of colTaps[x]) v += w * tmp[c];
      v /= kept;
      grid[y * perCycle + x] = v;
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
  }

  const span = hi - lo;
  const shades = new Uint8ClampedArray(outWidth * height);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < perCycle; x++) {
      const v = masked[y] ? lo : grid[y * perCycle + x];
      const shade = masked[y] || !(span > 0) ? 255 : Math.round(255 * (1 - (v - lo) / span));
      for (let k = 0; k < cycles; k++) shades[y * outWidth + k * perCycle + x] = shade;
    }
  }
  return { width: outWidth, height, cycles, shades, masked, range: Number.isFinite(lo) ? [lo, hi] : null };
}

/** Repeat a 1-D series for `cycles` phase cycles (the profile drawn like PSC's). */
export function repeatCycles(values, cycles = 2) {
  const out = [];
  for (let k = 0; k < cycles; k++) for (const v of values) out.push(v);
  return out;
}
