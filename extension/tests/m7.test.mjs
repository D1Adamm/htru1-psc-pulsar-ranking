// The one-screen panel's graph shapes, captions, motion and plain words (synthetic arrays only).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { assess, dmShape, plainWord, reasons, timeSeen, whySentence } from "../src/sidepanel/assess.js";
import { MAX_BINS, MAX_LINES, between, caption, readout, stackRows, viewShape } from "../src/sidepanel/lines.js";

const array = (rows, bins, f) => Array.from({ length: rows }, (_, r) => Array.from({ length: bins }, (_, c) => f(r, c)));
const summary = { bestDm: 20, dmRange: [0, 40] };
const payload = (rows, bins, f) => ({ TvP: array(rows, bins, f), FvP: array(rows, bins, f), DMc: [0, 1, 4, 1, 0] });

test("rows keep their order, first row at the bottom, and small arrays are not averaged", () => {
  const p = payload(8, 32, (r, c) => (c === r ? 5 : c % 2));
  const shape = viewShape(p, summary, "time");
  assert.equal(shape.rows.length, 8);
  assert.equal(shape.rows[0].base, 0);
  assert.equal(shape.rows.at(-1).base, 1);
  // Two turns with one wrapped point in front: bin c of row r is at c + 1.
  shape.rows.forEach((row, r) => assert.equal(row.y.indexOf(Math.max(...row.y)), r + 1));
  assert.match(caption(shape, summary), /^One time slice per line, first at the bottom\.$/);
});

test("large arrays are averaged to the line and bin limits without moving the pulse", () => {
  const shape = viewShape(payload(100, 256, (r, c) => (c >= 128 && c < 136 ? 10 : (r + c) % 2)), summary, "band");
  assert.equal(shape.rows.length, MAX_LINES);
  assert.equal(shape.rows[0].y.length, 2 * MAX_BINS + 2);
  for (const row of shape.rows) assert.ok([33, 34].includes(row.y.indexOf(Math.max(...row.y))));
  assert.match(caption(shape, summary), /^5 channels per line, lowest at the bottom\.$/);
});

test("masked rows are drawn as gaps and counted, never averaged into their neighbours", () => {
  const rows = array(10, 32, (r, c) => (r === 3 ? 900 : c === 5 ? 9 : c % 3));
  const stack = stackRows(rows);
  assert.equal(stack.lines[3], null);
  assert.equal(stack.masked, 1);
  assert.deepEqual(stack.lines[2], stack.lines[4]);
  assert.match(caption(viewShape({ TvP: rows, FvP: rows }, summary, "band"), summary), /1 of 10 masked/);
});

test("noise is not stretched to full height, and flat arrays do not break", () => {
  let seed = 7;
  const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const gauss = () => Math.sqrt(-2 * Math.log(rand())) * Math.cos(2 * Math.PI * rand());
  const noise = viewShape(payload(20, 64, gauss), summary, "time");
  assert.ok(Math.max(...noise.rows.flatMap((r) => r.y)) < 0.9);
  const flat = viewShape(payload(4, 32, () => 1), summary, "time");
  assert.ok(flat.rows.flatMap((r) => r.y).every((v) => v === 0));
});

test("the DM marker appears only inside the trial range", () => {
  assert.equal(viewShape(payload(4, 32, (r, c) => c), summary, "dm").marker, 0.5);
  assert.equal(viewShape(payload(4, 32, (r, c) => c), { ...summary, bestDm: 90 }, "dm").marker, null);
  assert.match(readout(viewShape(payload(4, 32, (r, c) => c), summary, "dm"), 0.5), /DM 20\.0 .*100%/);
});

test("a transition starts at the old shape and ends exactly at the new one", () => {
  const a = { x0: 0, x1: 1, width: 1, marker: null, markerAlpha: 0, field: [0, 0, 0], ink: [255, 255, 255], rows: [{ y: [1, 2, 3], alpha: 1, dash: false }, { y: [4, 5, 6], alpha: 1, dash: false }] };
  const b = { ...a, width: 2, field: [100, 0, 0], rows: [{ y: [0, 0, 0, 0, 9], alpha: 1, dash: false }] };
  assert.equal(between(a, b, 1), b);
  const start = between(a, b, 0);
  assert.equal(start.rows.length, 2);
  assert.deepEqual([start.rows[0].y[0], start.rows[0].y.at(-1), start.rows[1].y.at(-1)], [1, 3, 6]);
  assert.deepEqual(between(a, b, 0.5).field, [50, 0, 0]);
});

test("plain words follow the midpoint between the training medians, and never name a class", () => {
  const medians = { known_pulsar: 6, rfi: 46, noise: 50 };
  assert.equal(plainWord({ id: "pulse-width", value: 3, medians }), "Narrow");
  assert.equal(plainWord({ id: "pulse-width", value: 27.9, medians }), "Narrow");
  assert.equal(plainWord({ id: "pulse-width", value: 28.1, medians }), "Wide");
  assert.equal(plainWord({ id: "profile-snr", value: 40, medians: { known_pulsar: 50, rfi: 10, noise: 5 } }), "Strong");
  assert.equal(plainWord({ id: "pulse-width", value: 3, medians: null }), null);
  assert.equal(plainWord({ id: "dm-peak", value: 3, medians }), null);
});

test("motion can be switched off, and the font ships with its licence", () => {
  const css = readFileSync(new URL("../src/sidepanel/sidepanel.css", import.meta.url), "utf8");
  const outside = css.slice(0, css.indexOf("@media (prefers-reduced-motion: no-preference)"));
  assert.doesNotMatch(outside, /transition:|animation:/);
  assert.match(readFileSync(new URL("../src/sidepanel/lines.js", import.meta.url), "utf8"), /prefers-reduced-motion: reduce/);
  assert.match(readFileSync(new URL("../src/sidepanel/fonts/OFL.txt", import.meta.url), "utf8"), /SIL OPEN FONT LICENSE/i);
});

test("the summary never presents a pulsar-like measurement as a plain mark against the plot", () => {
  const term = (input, z, value) => ({ input, z, value: 0, term: value });
  // The live case that prompted this: AO327 plot, narrow pulse, steady over time (0.86).
  const rs = reasons({ terms: [term("duty_native", -1.2, 3.6), term("duty_area32", -1.2, 1.8), term("tvp_coherence", 0.7, -1.7), term("profile_snr", 0.6, 0.5)] });
  assert.equal(rs[1].counterPhysical, true);
  const words = { "pulse-width": "Narrow", "time-persistence": "Steady" };
  assert.equal(whySentence(rs, { words }), "A narrow pulse raises its priority. The model counts steadiness over time against this plot, but pulsars are normally steady.");
  // A caution already says it: not repeated.
  assert.equal(whySentence(rs, { words, cautioned: ["tvp_coherence"] }), "A narrow pulse raises its priority.");
  // The row says Patchy while the model's side is "high": the summary does not contradict the row.
  assert.doesNotMatch(whySentence(rs, { words: { ...words, "time-persistence": "Patchy" } }), /steadiness|normally/);
  // Reasons that agree with the physics keep their short form.
  const plain = reasons({ terms: [term("duty_native", 1, -3), term("fvp_coverage", -1, -1)] });
  assert.equal(whySentence(plain), "A broad pulse and a signal in few frequency bands lower its priority.");
});

test("the DM graph is read as zero, edge, clear or nothing", () => {
  const at = (curve, dmRange) => dmShape({ DMc: curve }, { dmRange })?.kind ?? null;
  assert.equal(at([9, 7, 5, 3, 2], [0, 40]), "zero");
  assert.equal(at([9, 7, 5, 3, 2], [15, 40]), "edge");
  assert.equal(at([2, 5, 9, 5, 2], [0, 40]), "clear");
  assert.equal(at([2, 9, 5, 3, 2], [0, 12]), "clear"); // a nearby pulsar at DM 3 is not "zero"
  assert.equal(at([9, 9, 8.9, 9, 8.8], [0, 40]), null); // flat
  assert.equal(at([1, 2], null), null);
});

/** A minimal result whose stacker has one input, so the model class and score are set by hand. */
function verdict({ cls, score, curve, dmRange = [0, 40], snr = 20 }) {
  const stacker = { features: ["survey_gbncc"], scaler_mean: [0], scaler_scale: [1], coef: [[0], [0], [0]], intercept: ["known_pulsar", "rfi", "noise"].map((c) => (c === cls ? 5 : 0)) };
  const features = { duty_area32: 0.1, profile_snr: Math.log10(1 + snr), fvp_coherence: 0.9, tvp_coherence: 0.9, fvp_coverage: 1, tvp_persistence: 1 };
  const result = { survey: "gbncc", features, payload: { DMc: curve, TvP: array(8, 4, (r, c) => c) }, summary: { dmRange }, policy: { majors: [], minors: [] }, score: { available: true, value: score, details: { stackerInput: [0] } } };
  const scoreReference = { surveys: { gbncc: { known_pulsar: { values: [2, 6], units: 2 }, rfi: { values: [-5, 1], units: 2 } } } };
  const a = assess(result, { stacker, scoreReference });
  return { check: a.check, codes: a.cautions.map((c) => c.code), state: a.state, value: a.priority.value, band: a.priority.band };
}

test("a DM graph that contradicts the headline softens it; one that agrees does not", () => {
  const zero = [9, 7, 5, 3, 2];
  const clear = [2, 5, 9, 5, 2];
  const doubtful = verdict({ cls: "known_pulsar", score: 5, curve: zero });
  assert.match(doubtful.check, /peaks at zero/);
  assert.deepEqual(doubtful.codes, ["dm-zero"]);
  assert.deepEqual([doubtful.value, doubtful.band], [5, "higher"]); // the score and band are untouched
  assert.deepEqual(verdict({ cls: "known_pulsar", score: 5, curve: clear }), { check: null, codes: [], state: "assessed", value: 5, band: "higher" });
  const missed = verdict({ cls: "rfi", score: -3, curve: clear });
  assert.match(missed.check, /peaks clearly at 20\.0/);
  assert.deepEqual(missed.codes, ["dm-clear"]);
  const unsure = verdict({ cls: "known_pulsar", score: 1.5, curve: clear }); // class and band disagree
  assert.equal(unsure.state, "inconclusive");
  assert.match(unsure.check, /peaks clearly/);
  assert.deepEqual(verdict({ cls: "rfi", score: -3, curve: clear, snr: 8 }).codes, []);
  assert.deepEqual(verdict({ cls: "rfi", score: -3, curve: zero }).codes, []); // already Lower: nothing to add
});

test("time coverage counts only slices that have data", () => {
  const TvP = array(10, 4, (r, c) => (r < 6 ? 1 : c));
  assert.equal(timeSeen({ features: { tvp_persistence: 0.25 }, payload: { TvP } }), "about 25% of the 4 unmasked time slices");
  assert.equal(timeSeen({ features: { tvp_persistence: 0.25 }, payload: { TvP: array(10, 4, (r, c) => c) } }), "2 of 8 time blocks");
});
