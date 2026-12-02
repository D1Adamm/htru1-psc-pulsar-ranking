// Validation and summary of one PSC plot JSON payload ({meta, FvP, TvP, profile, DMc}).
// Mirrors the checks in src/datasets/psc_preprocessing.py.

// Size limits. The largest training shape is 512 subbands x 200 bins (DMc 401 points);
// these leave ample headroom while stopping a malformed or hostile reply from making
// the panel allocate without bound.
export const LIMITS = Object.freeze({ rows: 4096, bins: 4096, cells: 4_000_000, dmTrials: 100_000 });

function to2d(value, name) {
  if (!Array.isArray(value) || value.length === 0) throw new Error(`${name} is missing or empty`);
  const width = Array.isArray(value[0]) ? value[0].length : -1;
  if (width <= 0) throw new Error(`${name} must be a 2-D array`);
  if (value.length > LIMITS.rows || width > LIMITS.bins || value.length * width > LIMITS.cells) {
    throw new Error(`${name} is too large (${value.length} x ${width}); the assistant accepts up to ${LIMITS.rows} x ${LIMITS.bins}`);
  }
  return value.map((row, i) => {
    if (!Array.isArray(row) || row.length !== width) throw new Error(`${name} has ragged rows (row ${i})`);
    return row.map((v) => {
      const x = Number(v);
      if (!Number.isFinite(x)) throw new Error(`${name} contains NaN or infinite values`);
      return x;
    });
  });
}

function to1d(value, name) {
  if (!Array.isArray(value) || value.length === 0) throw new Error(`${name} is missing or empty`);
  if (value.length > LIMITS.dmTrials) throw new Error(`${name} is too long (${value.length} points)`);
  return value.map((v) => {
    const x = Number(v);
    if (!Number.isFinite(x)) throw new Error(`${name} contains NaN or infinite values`);
    return x;
  });
}

/** Returns a cleaned copy, or throws with a message suitable for the panel. */
export function validatePayload(payload) {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new Error("response is not a JSON object");
  }
  const meta = payload.meta && typeof payload.meta === "object" ? payload.meta : {};
  // Seen live (2026-12-01): single-pulse plots carry an `spp` block and no prepfold
  // arrays; legacy drift plots that exist only as images return empty arrays.
  const absent = (v) => v === undefined || v === null || (Array.isArray(v) && v.length === 0);
  if (absent(payload.FvP) && absent(payload.TvP) && payload.spp !== undefined) {
    throw new Error("This is a single-pulse plot. The assistant analyzes periodicity (prepfold) plots only.");
  }
  if (absent(payload.FvP) && absent(payload.TvP)) {
    throw new Error("PSC has no plot arrays for this candidate (it looks like an image-only plot), so it cannot be analyzed.");
  }
  const FvP = to2d(payload.FvP, "FvP");
  const TvP = to2d(payload.TvP, "TvP");
  if (FvP[0].length !== TvP[0].length) {
    throw new Error(`FvP and TvP disagree on phase bins (${FvP[0].length} vs ${TvP[0].length})`);
  }
  const DMc = to1d(payload.DMc, "DMc");
  if (DMc.length < 2) throw new Error("DMc needs at least 2 points");
  if (!Number.isFinite(Number(meta.bestdm))) throw new Error("meta.bestdm is missing");
  const profile = Array.isArray(payload.profile) ? to1d(payload.profile, "profile") : null;
  return { meta, FvP, TvP, DMc, profile };
}

const num = (v) => (v !== null && v !== "" && Number.isFinite(Number(v)) ? Number(v) : null);
const text = (v) => (typeof v === "string" && v.trim() !== "" ? v.trim() : null);

/** Candidate facts for display. Nothing here is a model output. */
export function summarizePayload(clean) {
  const m = clean.meta;
  return {
    telescope: text(m.telescope),
    candidate: text(m.candidate),
    periodMs: num(m.period) === null ? null : num(m.period) * 1000,
    bestDm: num(m.bestdm),
    dmRange: num(m.lowdm) !== null && num(m.highdm) !== null ? [num(m.lowdm), num(m.highdm)] : null,
    sigma: num(m.sigma),
    mjd: num(m.MJD),
    observationSeconds: num(m.observation_length),
    frequencyMHz: num(m.lowfreq) !== null && num(m.highfreq) !== null ? [num(m.lowfreq), num(m.highfreq)] : null,
    raDec: text(m.ra_hms) && text(m.dec_dms) ? [text(m.ra_hms), text(m.dec_dms)] : null,
    shape: { subbands: clean.FvP.length, subints: clean.TvP.length, phaseBins: clean.FvP[0].length, dmTrials: clean.DMc.length },
  };
}
