// CNN input for hybrid_E2: a port of arrays_to_tensor (src/datasets/psc_preprocessing.py).
//
// PyTorch's CPU bilinear resize (align_corners=False, no antialias) on float32 works
// in float32. This emulates it with Math.fround at each step, in PyTorch's order:
//   scale = in / out;  src = max(0, scale * (dst + 0.5) - 0.5)
//   i0 = min(floor(src), in - 1);  l1 = clamp(src - i0, 0, 1);  l0 = 1 - l1
//   i1 = i0 + (i0 < in - 1 ? 1 : 0)
//   out = (x[r0][c0]*w0 + x[r0][c1]*w1) * h0 + (x[r1][c0]*w0 + x[r1][c1]*w1) * h1
// then per-channel min-max in float32. Parity with Python is checked on synthetic
// fixtures (extension/tests/fixtures/hybrid_e2_v1.json).

const f32 = Math.fround;
export const CNN_SIZE = 32;
const EPS = 1e-6; // psc_preprocessing.EPS

function linearIndices(nIn, nOut) {
  const scale = f32(nIn / nOut);
  const out = [];
  for (let dst = 0; dst < nOut; dst++) {
    let src = f32(f32(scale * f32(dst + 0.5)) - 0.5);
    if (src < 0) src = 0;
    const i0 = Math.min(Math.floor(src), nIn - 1);
    const l1 = f32(Math.min(Math.max(f32(src - i0), 0), 1));
    const l0 = f32(1 - l1);
    out.push({ i0, i1: i0 + (i0 < nIn - 1 ? 1 : 0), l0, l1 });
  }
  return out;
}

/** Bilinear resize of a 2-D array to 32 x 32, emulating PyTorch float32. Returns rows of numbers. */
export function bilinearResize(array, size = CNN_SIZE) {
  const rows = linearIndices(array.length, size);
  const cols = linearIndices(array[0].length, size);
  const src = array.map((row) => row.map(f32)); // torch converts the float64 input to float32 first
  return rows.map(({ i0: r0, i1: r1, l0: h0, l1: h1 }) =>
    cols.map(({ i0: c0, i1: c1, l0: w0, l1: w1 }) => {
      const top = f32(f32(src[r0][c0] * w0) + f32(src[r0][c1] * w1));
      const bottom = f32(f32(src[r1][c0] * w0) + f32(src[r1][c1] * w1));
      return f32(f32(top * h0) + f32(bottom * h1));
    }),
  );
}

/** Per-channel min-max in float32 (psc_preprocessing._minmax_normalize). */
export function minMaxNormalize(grid) {
  let lo = Infinity;
  let hi = -Infinity;
  for (const row of grid) for (const v of row) {
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  const denom = hi - lo;
  if (denom < EPS) return grid.map((row) => row.map(() => 0));
  const d = f32(denom);
  return grid.map((row) => row.map((v) => f32(f32(v - lo) / d)));
}

/** The (1, 2, 32, 32) CNN input as a flat Float32Array, channel 0 = FvP, channel 1 = TvP. */
export function cnnInput(fvp, tvp) {
  const out = new Float32Array(2 * CNN_SIZE * CNN_SIZE);
  [fvp, tvp].forEach((array, channel) => {
    minMaxNormalize(bilinearResize(array)).forEach((row, r) =>
      row.forEach((v, c) => {
        out[channel * CNN_SIZE * CNN_SIZE + r * CNN_SIZE + c] = v;
      }),
    );
  });
  return out;
}
