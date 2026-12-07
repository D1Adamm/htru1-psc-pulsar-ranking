// CNN input for hybrid_area_rownorm_v1 (Milestone 5): a port of src/exp015/preprocess.py
// with spec {resize: "area", size: 32, norm: "rownorm", mask_channels: false}.
//
// Per array (FvP, then TvP):
//   1. robust per-row normalization, in float64 like numpy:
//        z = (x - median) / (1.4826 * MAD); MAD = 0 -> the row's (population) standard
//        deviation; that also 0 -> 1. Blank (constant) rows -> z = 0.
//        z is clipped to [-4, 12] and mapped to [0, 1]: (z + 4) / 16.
//   2. exact area resampling to 32 x 32 (resample.js, as src/datasets/psc_resampling.py).
//   3. no min-max; the result is rounded to float32 once (numpy .astype(np.float32)).
// Parity with Python is checked on synthetic fixtures
// (extension/tests/fixtures/hybrid_area_rownorm_v1.json).
//
// hybrid_E2's input (preprocess.js) is unchanged; it stays the rollback model's input.

import { areaResize } from "./resample.js";

export const AREA_ROWNORM_SIZE = 32;
const Z_CLIP = [-4.0, 12.0];
const MAD_SCALE = 1.4826;

/**
 * numpy.median of `buf` (a Float64Array it may reorder), by selection instead of a full
 * sort: the same order statistics, so exactly the same value, in linear expected time.
 */
function selectMedian(buf) {
  const n = buf.length;
  const select = (k) => {
    let lo = 0;
    let hi = n - 1;
    while (hi > lo) {
      const pivot = buf[(lo + hi) >> 1];
      let i = lo;
      let j = hi;
      while (i <= j) {
        while (buf[i] < pivot) i++;
        while (buf[j] > pivot) j--;
        if (i <= j) {
          const t = buf[i];
          buf[i] = buf[j];
          buf[j] = t;
          i++;
          j--;
        }
      }
      if (k <= j) hi = j;
      else if (k >= i) lo = i;
      else return buf[k];
    }
    return buf[k];
  };
  const mid = n >> 1;
  const upper = select(mid);
  if (n % 2) return upper;
  // After selecting `mid`, every value left of it is <= upper: the lower middle is their max.
  let lower = -Infinity;
  for (let i = 0; i < mid; i++) if (buf[i] > lower) lower = buf[i];
  return (lower + upper) / 2;
}

function rowStd(row) {
  let mean = 0;
  for (const v of row) mean += v;
  mean /= row.length;
  let ss = 0;
  for (const v of row) ss += (v - mean) ** 2;
  return Math.sqrt(ss / row.length);
}

/** Robust per-row normalization (src/exp015/preprocess.rownorm). Returns rows of numbers in [0, 1]. */
export function rownorm(rows) {
  const [lo, hi] = Z_CLIP;
  return rows.map((row) => {
    let rmin = Infinity;
    let rmax = -Infinity;
    for (const v of row) {
      if (v < rmin) rmin = v;
      if (v > rmax) rmax = v;
    }
    if (rmax - rmin === 0) return Array.from(row, () => (0 - lo) / (hi - lo)); // blank row: z = 0
    const buf = Float64Array.from(row);
    const med = selectMedian(buf);
    for (let i = 0; i < buf.length; i++) buf[i] = Math.abs(row[i] - med);
    let scale = MAD_SCALE * selectMedian(buf);
    if (!(scale > 1e-12)) {
      const std = rowStd(row);
      scale = std > 1e-12 ? std : 1.0;
    }
    return Array.from(row, (v) => {
      const z = Math.min(Math.max((v - med) / scale, lo), hi);
      return (z - lo) / (hi - lo);
    });
  });
}

/** The (1, 2, 32, 32) CNN input as a flat Float32Array, channel 0 = FvP, channel 1 = TvP. */
export function areaRownormInput(fvp, tvp) {
  const n = AREA_ROWNORM_SIZE;
  const out = new Float32Array(2 * n * n);
  [fvp, tvp].forEach((array, channel) => {
    areaResize(rownorm(array), [n, n]).forEach((row, r) =>
      row.forEach((v, c) => {
        out[channel * n * n + r * n + c] = v;
      }),
    );
  });
  return out;
}
