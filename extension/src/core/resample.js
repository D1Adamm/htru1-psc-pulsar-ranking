// Exact area resampling, ported from src/datasets/psc_resampling.py.
// Pure functions on plain arrays (rows of numbers); no browser APIs.

/**
 * (nOut x nIn) weights: output bin i averages the input bins it overlaps,
 * weighted by overlap, so each row sums to 1 and every input bin contributes.
 */
export function areaWeights(nIn, nOut) {
  if (!(nIn >= 1 && nOut >= 1)) throw new Error(`sizes must be positive, got ${nIn} -> ${nOut}`);
  const scale = nIn / nOut;
  const weights = [];
  for (let i = 0; i < nOut; i++) {
    const row = new Float64Array(nIn);
    const start = i * scale;
    const stop = (i + 1) * scale;
    const last = Math.min(Math.ceil(stop), nIn);
    for (let j = Math.floor(start); j < last; j++) {
      const overlap = Math.min(stop, j + 1) - Math.max(start, j);
      if (overlap > 0) row[j] = overlap / scale;
    }
    weights.push(row);
  }
  return weights;
}

/** Area-resample a 2-D array (array of equal-length rows) to [rows, cols]. */
export function areaResize(array, shape = [32, 32]) {
  const nRows = array.length;
  if (!nRows || !Array.isArray(array[0]) && !ArrayBuffer.isView(array[0])) {
    throw new Error("expected a non-empty 2-D array");
  }
  const nCols = array[0].length;
  const [outRows, outCols] = shape;
  const rowW = areaWeights(nRows, outRows);
  const colW = areaWeights(nCols, outCols);
  // (rowW @ array) first, then @ colW^T, matching numpy's left-to-right order.
  const tmp = rowW.map((w) => {
    const out = new Float64Array(nCols);
    for (let j = 0; j < nRows; j++) {
      const wj = w[j];
      if (wj === 0) continue;
      const src = array[j];
      for (let c = 0; c < nCols; c++) out[c] += wj * src[c];
    }
    return out;
  });
  return tmp.map((row) =>
    Array.from(colW, (w) => {
      let sum = 0;
      for (let c = 0; c < nCols; c++) sum += row[c] * w[c];
      return sum;
    }),
  );
}
