// EXP-011 physical features, ported from src/psc_features.py (version exp011-v1).
// Pure functions; parity with Python is checked against synthetic fixtures in
// extension/tests/fixtures/features_v1.json.

import { areaResize } from "./resample.js";

export const FEATURE_VERSION = "exp011-v1";
export const IMAGE_FEATURES = [
  "duty_native",
  "duty_area32",
  "profile_snr",
  "fvp_coherence",
  "fvp_coverage",
  "tvp_coherence",
  "tvp_persistence",
];
export const DM_FEATURES = ["log_bestdm", "dmc_peak_fraction", "dmc_low_contrast"];
export const ALL_FEATURES = [...IMAGE_FEATURES, ...DM_FEATURES];

const COHERENCE_GRID = [8, 32];
const COVERAGE_THRESHOLD = 0.3;
const MAD_SCALE = 1.4826;
const f32 = Math.fround;

// --- small numeric helpers (numpy semantics) ---------------------------------

export function columnMean(rows) {
  const n = rows.length;
  const out = new Float64Array(rows[0].length);
  for (const row of rows) for (let c = 0; c < out.length; c++) out[c] += row[c];
  for (let c = 0; c < out.length; c++) out[c] /= n;
  return out;
}

/** numpy.median: mean of the two middle values for even lengths. */
export function median(values) {
  const sorted = Float64Array.from(values).sort();
  const n = sorted.length;
  if (n === 0) return NaN;
  const mid = n >> 1;
  return n % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function minMax(values) {
  let lo = Infinity;
  let hi = -Infinity;
  for (const v of values) {
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  return [lo, hi];
}

// --- duty cycle ----------------------------------------------------------------

/** Share of bins above half maximum (src/psc_source_metrics.profile_duty_cycle). */
export function profileDutyCycle(profile) {
  const [lo, hi] = minMax(profile);
  if (hi - lo < 1e-9) return 1.0;
  let above = 0;
  for (const v of profile) if ((v - lo) / (hi - lo) > 0.5) above++;
  return above / profile.length;
}

/**
 * Duty cycle on the area32 FvP channel (EXP-010). Python builds a float32 tensor and
 * min-max normalizes it in float32, so this emulates float32 rounding at each step.
 */
export function dutyArea32(fvp) {
  const grid = areaResize(fvp, [32, 32]).map((row) => row.map(f32));
  const [lo, hi] = minMax(grid.flat());
  const denom = hi - lo;
  if (denom < 1e-6) return 1.0; // normalized channel is all zeros -> flat profile
  const d = f32(denom);
  const normalized = grid.map((row) => row.map((v) => f32(f32(v - lo) / d)));
  const profile = Array.from(columnMean(normalized), f32);
  const [plo, phi] = minMax(profile);
  if (phi - plo < 1e-9) return 1.0;
  const pd = f32(phi - plo);
  let above = 0;
  for (const v of profile) if (f32(f32(v - plo) / pd) > 0.5) above++;
  return above / profile.length;
}

// --- profile S/N -----------------------------------------------------------------

export function profileSnr(profile) {
  const [lo, hi] = minMax(profile);
  if (hi - lo < 1e-12) return 0.0;
  const off = [];
  for (const v of profile) if ((v - lo) / (hi - lo) <= 0.5) off.push(v);
  if (off.length < 2) return 0.0;
  const med = median(off);
  let spread = MAD_SCALE * median(off.map((v) => Math.abs(v - med)));
  if (spread < 1e-12) {
    const mean = off.reduce((a, b) => a + b, 0) / off.length;
    spread = Math.sqrt(off.reduce((a, v) => a + (v - mean) ** 2, 0) / off.length);
  }
  if (spread < 1e-12) return 0.0;
  return Math.log10(1.0 + Math.max(0.0, (hi - med) / spread));
}

// --- coherence -------------------------------------------------------------------

/** Rows that are not constant (masked channels/subints are stored as constants). */
export function nonblankRows(rows) {
  return rows.filter((row) => {
    const [lo, hi] = minMax(row);
    return hi - lo > 0;
  });
}

export function leaveOneOutCorrelations(rows) {
  const n = rows.length;
  const width = rows[0].length;
  const total = new Float64Array(width);
  for (const row of rows) for (let c = 0; c < width; c++) total[c] += row[c];
  return rows.map((row) => {
    const rest = Array.from(total, (t, c) => (t - row[c]) / (n - 1));
    const meanA = row.reduce((a, b) => a + b, 0) / width;
    const meanB = rest.reduce((a, b) => a + b, 0) / width;
    let ab = 0;
    let aa = 0;
    let bb = 0;
    for (let c = 0; c < width; c++) {
      const a = row[c] - meanA;
      const b = rest[c] - meanB;
      ab += a * b;
      aa += a * a;
      bb += b * b;
    }
    const denominator = Math.sqrt(aa * bb);
    return denominator > 1e-12 ? ab / denominator : 0.0;
  });
}

/** [median leave-one-out correlation, share of rows above 0.3] on the 8 x 32 grid. */
export function coherence(array) {
  const rows = nonblankRows(array);
  if (rows.length < 2) return [0.0, 0.0];
  const r = leaveOneOutCorrelations(areaResize(rows, COHERENCE_GRID));
  return [median(r), r.filter((x) => x > COVERAGE_THRESHOLD).length / r.length];
}

// --- assembled features -------------------------------------------------------------

export function imageFeatures(fvp, tvp) {
  const profile = columnMean(fvp);
  const [fvpCoh, fvpCov] = coherence(fvp);
  const [tvpCoh, tvpPer] = coherence(tvp);
  return {
    duty_native: profileDutyCycle(profile),
    duty_area32: dutyArea32(fvp),
    profile_snr: profileSnr(profile),
    fvp_coherence: fvpCoh,
    fvp_coverage: fvpCov,
    tvp_coherence: tvpCoh,
    tvp_persistence: tvpPer,
  };
}

export function dmFeatures(payload) {
  const curve = (payload.DMc || []).map(Number);
  if (curve.length < 2 || !curve.every(Number.isFinite)) {
    throw new Error("DMc needs at least 2 finite points");
  }
  const [lo, hi] = minMax(curve);
  let peak = 0;
  for (let i = 1; i < curve.length; i++) if (curve[i] > curve[peak]) peak = i;
  return {
    log_bestdm: Math.log10(1.0 + Math.max(0.0, Number(payload.meta.bestdm))),
    dmc_peak_fraction: peak / (curve.length - 1),
    dmc_low_contrast: hi - lo > 1e-12 ? (hi - curve[0]) / (hi - lo) : 0.0,
  };
}

/** All EXP-011 features for one validated payload ({FvP, TvP, DMc, meta}). */
export function candidateFeatures(payload) {
  const features = { ...imageFeatures(payload.FvP, payload.TvP), ...dmFeatures(payload) };
  for (const [name, value] of Object.entries(features)) {
    if (!Number.isFinite(value)) throw new Error(`non-finite feature ${name}`);
  }
  return features;
}
