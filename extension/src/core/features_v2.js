// Extra inputs of the retrained model (EXP-018): seven pulse features (src/psc_features_v2.py)
// and eight numbers describing the shape of the DM graph (src/exp018/dm_features.py).
// Pure functions; parity with Python is checked on synthetic fixtures
// (extension/tests/fixtures/hybrid_dm_v2.json).
//
// The candidate's DM and period are never inputs on their own: in the labelled sample either
// one nearly separates the classes, which comes from how that sample was picked.

import { columnMean, median, nonblankRows } from "./features.js";
import { areaWeights } from "./resample.js";

export const PULSE_FEATURES = ["duty_interp", "onpulse_snr", "onpulse_width", "band_coverage", "band_max_frac", "time_persistence", "time_max_frac"];
export const DM_SHAPE_FEATURES = ["dm_depth", "dm_offcentre", "dm_low_drop", "dm_high_drop", "dm_roughness", "dm_width", "dm_width_duty", "dm_zero_ratio"];
export const MIN_DM_TRIALS = 6;

const GROUPS = 8;
const SNR_THRESHOLD = 2.0;
const UPSAMPLE = 8;
const MAD = 1.4826;
const K_DM_S = 4.148808e3; // seconds MHz^2 / (pc cm^-3)
const EDGE_POINTS = 3;

const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;
const std = (xs) => {
  const m = mean(xs);
  return Math.sqrt(xs.reduce((a, v) => a + (v - m) ** 2, 0) / xs.length);
};
const clip = (v, lo, hi) => Math.min(Math.max(v, lo), hi);
const pick = (xs, on, want) => Array.from(xs).filter((_, i) => on[i] === want);

/** Per-row (x - median) / (1.4826 MAD); zero MAD uses the row's std; blank rows are dropped. */
export function robustRows(array) {
  return nonblankRows(array).map((row) => {
    const med = median(row);
    let scale = MAD * median(row.map((v) => Math.abs(v - med)));
    if (!(scale > 1e-12)) {
      const s = std(row);
      scale = s > 1e-12 ? s : 1.0;
    }
    return row.map((v) => (v - med) / scale);
  });
}

/** Share of an 8x periodically interpolated profile above half of (max - median). */
export function dutyInterp(profile) {
  const n = profile.length;
  const fine = [];
  for (let i = 0; i < n * UPSAMPLE; i++) {
    const j = Math.floor(i / UPSAMPLE);
    fine.push((profile[(j + 1) % n] - profile[j]) * (i / UPSAMPLE - j) + profile[j]);
  }
  const base = median(fine);
  const peak = Math.max(...fine);
  if (peak - base < 1e-12) return 1.0;
  return fine.filter((v) => (v - base) / (peak - base) > 0.5).length / fine.length;
}

/** Contiguous circular window around the peak of the 3-bin-smoothed profile, above half maximum. */
export function onpulseWindow(profile) {
  const n = profile.length;
  const smooth = Array.from(profile, (v, i) => (profile[(i - 1 + n) % n] + v + profile[(i + 1) % n]) / 3.0);
  const base = median(smooth);
  const peak = smooth.indexOf(Math.max(...smooth));
  const half = base + 0.5 * (smooth[peak] - base);
  const on = new Array(n).fill(false);
  on[peak] = true;
  for (const step of [1, -1]) {
    let i = peak;
    for (let k = 0; k < n >> 1; k++) {
      i = (i + step + n) % n;
      if (smooth[i] < half || on[i]) break;
      on[i] = true;
    }
  }
  return on;
}

/** (mean on-pulse - mean off-pulse) / (off-pulse std / sqrt(on-pulse bins)). */
function onOffSnr(profile, on, off = pick(profile, on, false)) {
  const inside = pick(profile, on, true);
  return (mean(inside) - mean(off)) / ((std(off) + 1e-12) / Math.sqrt(inside.length));
}

/** [share of 8 row groups with on-pulse S/N above 2, largest group's share of the positive S/N]. */
function groupShares(z, on) {
  let snr = new Array(GROUPS).fill(0);
  if (z.length && on.includes(false)) {
    snr = areaWeights(z.length, GROUPS).map((w) => {
      const g = new Float64Array(on.length);
      z.forEach((row, j) => w[j] && row.forEach((v, c) => (g[c] += w[j] * v)));
      return onOffSnr(g, on);
    });
  }
  const positive = snr.map((v) => Math.max(v, 0));
  const total = positive.reduce((a, b) => a + b, 0);
  return [snr.filter((v) => v > SNR_THRESHOLD).length / GROUPS, total > 1e-12 ? Math.max(...positive) / total : 1.0];
}

export function pulseFeatures(fvp, tvp) {
  const zf = robustRows(fvp);
  const profile = columnMean(zf.length ? zf : fvp);
  const on = onpulseWindow(profile);
  const snr = onOffSnr(profile, on, on.includes(false) ? pick(profile, on, false) : Array.from(profile));
  const [bandCoverage, bandMax] = groupShares(zf, on);
  const [timePersistence, timeMax] = groupShares(robustRows(tvp), on);
  return {
    duty_interp: dutyInterp(columnMean(fvp)),
    onpulse_snr: Math.sign(snr) * Math.log10(1 + Math.abs(snr)),
    onpulse_width: on.filter(Boolean).length / on.length,
    band_coverage: bandCoverage,
    band_max_frac: bandMax,
    time_persistence: timePersistence,
    time_max_frac: timeMax,
  };
}

const profileSnr = (profile) => {
  const on = onpulseWindow(profile);
  return on.filter((v) => !v).length < 2 ? 0 : onOffSnr(profile, on);
};

/** S/N of the profile with the subbands shifted back to DM 0, over the S/N as folded. */
export function zeroDmRatio(fvp, dm, periodS, lowMHz, highMHz) {
  const nSub = fvp.length;
  const n = fvp[0].length;
  const keep = fvp.map((row, i) => [row, i]).filter(([row]) => nonblankRows([row]).length).map(([, i]) => i);
  if (keep.length < 2) return 1.0;
  const z = robustRows(fvp);
  const moved = z.map((row, k) => {
    const centre = lowMHz + ((keep[k] + 0.5) * (highMHz - lowMHz)) / nSub;
    const shift = ((K_DM_S * dm * (centre ** -2 - highMHz ** -2)) / periodS) * n;
    return row.map((_, g) => {
      const x = (((g - shift) % n) + n) % n;
      const j = Math.min(Math.floor(x), n - 1);
      return (row[(j + 1) % n] - row[j]) * (x - j) + row[j];
    });
  });
  const best = profileSnr(columnMean(z));
  return best <= 1e-9 ? 1.0 : clip(profileSnr(columnMean(moved)) / best, 0.0, 1.5);
}

/** numpy.percentile(values, q) with linear interpolation. */
function percentile(values, q) {
  const s = Float64Array.from(values).sort();
  const at = (q / 100) * (s.length - 1);
  const j = Math.floor(at);
  return j + 1 < s.length ? s[j] + (s[j + 1] - s[j]) * (at - j) : s[j];
}

/** Why the DM features cannot be computed for this plot, or null. */
export function dmInputsMissing({ DMc, meta }) {
  if (DMc.length < MIN_DM_TRIALS) return `its DM graph has only ${DMc.length} points`;
  const missing = ["period", "lowdm", "highdm", "lowfreq", "highfreq", "bestdm"].filter((k) => meta[k] === null || meta[k] === undefined || meta[k] === "" || !Number.isFinite(Number(meta[k])));
  if (missing.length) return `PSC gives no ${missing.join(", ")} for it`;
  if (!(Number(meta.period) > 0 && Number(meta.lowfreq) > 0 && Number(meta.highfreq) > Number(meta.lowfreq))) return "its period or band is not usable";
  return null;
}

export function dmShapeFeatures({ FvP, DMc: c, meta }) {
  const [low, high, period, fLow, fHigh, best] = ["lowdm", "highdm", "period", "lowfreq", "highfreq", "bestdm"].map((k) => Number(meta[k]));
  const top = Math.max(...c);
  const span = top - Math.min(...c);
  const peak = c.indexOf(top);
  const duty = Math.max(dutyInterp(columnMean(FvP)), 1e-3);
  const bandTurnsPerDm = (K_DM_S * (fLow ** -2 - fHigh ** -2)) / period;
  let [width, lowDrop, highDrop, rough, depth] = [1.0, 0.0, 0.0, 1.0, 0.0];
  if (span >= 1e-12) {
    const half = top - 0.5 * span;
    let left = peak;
    let right = peak;
    while (left > 0 && c[left - 1] >= half) left--;
    while (right < c.length - 1 && c[right + 1] >= half) right++;
    width = (right - left + 1) / c.length;
    lowDrop = (top - mean(c.slice(0, EDGE_POINTS))) / span;
    highDrop = (top - mean(c.slice(-EDGE_POINTS))) / span;
    const bends = [];
    for (let i = 2; i < c.length; i++) bends.push(Math.abs(c[i] - c[i - 1] - (c[i - 1] - c[i - 2])));
    rough = median(bends) / span;
    depth = top > 0 ? 1.0 - clip(percentile(c, 5) / top, 0.0, 1.0) : 0.0;
  }
  const turns = Math.max(width * Math.abs(high - low) * bandTurnsPerDm, 1e-4);
  return {
    dm_depth: depth,
    dm_offcentre: Math.abs((2.0 * peak) / (c.length - 1) - 1.0),
    dm_low_drop: lowDrop,
    dm_high_drop: highDrop,
    dm_roughness: rough,
    dm_width: clip(Math.log10(turns), -2.0, 1.5),
    dm_width_duty: clip(Math.log10(turns / duty), -2.0, 2.5),
    dm_zero_ratio: zeroDmRatio(FvP, best, period, fLow, fHigh),
  };
}
