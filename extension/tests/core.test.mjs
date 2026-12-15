// Detection, payload validation, coverage warnings, indicators and the analysis entry point.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import reference from "../src/core/reference_v1.json" with { type: "json" };
import { analyzePayload } from "../src/core/analysis.js";
import { coverageWarnings } from "../src/core/coverage.js";
import { extractPlotIds, isPlotId, plotJsonUrl } from "../src/core/detect.js";
import { summarizePayload, validatePayload } from "../src/core/payload.js";
import { getScorer, registerScorer } from "../src/core/scorers.js";

const fixtures = JSON.parse(readFileSync(new URL("./fixtures/features_v1.json", import.meta.url), "utf8"));
const sample = () => structuredClone(fixtures.cases[0].payload);

test("plot IDs from URL paths, query strings, links, data attributes and labels", () => {
  const found = extractPlotIds({
    url: "https://pulsars.nanograv.org/psrsearch/plots/11732926",
    links: ["/api/psrsearch/plots/10057641/json", "/psrsearch/view?plot_id=2302283", "/kb/members", "https://example.org/plot/77"],
    dataIds: ["9886890", "not-a-number"],
    text: "Grade this candidate. Plot ID: 4502281",
  });
  const ids = found.map((c) => c.id);
  assert.equal(ids[0], "11732926", "the page URL ranks first");
  assert.deepEqual(new Set(ids), new Set(["11732926", "10057641", "2302283", "9886890", "4502281"]));
  assert.ok(found[0].sources.some((s) => s.startsWith("page URL")));
});

test("real PSRsearch routes (verified live 2026-12-01; IDs here are made up)", () => {
  const view = extractPlotIds({
    url: "https://pulsars.nanograv.org/psrsearch/plots/view/1234567",
    links: [
      "/psrsearch/plots/json/1234567",
      "https://hub.pulsars.nanograv.org/services/nbtemplate/?filename=viewplot_prep-1234567.ipynb&p.plot_id=1234567&template=view_prep.ipynb",
      "/psrsearch/plots/presto/1234567",
      "/psrsearch/plots/grade/plot/1234567?return=L3BzcnNlYXJjaC9kYXNoYm9hcmQ=  ",
      "/psrsearch/plots/grade/psc-survey/AO327",
      "/members/1234",
    ],
  });
  assert.deepEqual(view.map((c) => c.id), ["1234567"]);
  assert.ok(view[0].sources.includes("page URL: plot path"));
  assert.ok(view[0].sources.includes("link: query parameter"));

  const grading = extractPlotIds({
    url: "https://pulsars.nanograv.org/psrsearch/plots/grade/psc-survey/gbncc/7654321",
    links: ["/psrsearch/plots/grade/psc-survey/AO327", "/psrsearch/plots/json/7654321"],
  });
  assert.deepEqual(grading.map((c) => c.id), ["7654321"], "the survey grading page's own plot");
  assert.ok(grading[0].sources.includes("page URL: plot path"));

  const activity = extractPlotIds({
    url: "https://pulsars.nanograv.org/psrsearch/activity/plots/rfi/54321",
    links: ["/psrsearch/activity/54321/rfi", "/psrsearch/plots/view/7000003", "/psrsearch/plots/view/7000001", "/psrsearch/plots/view/7000002"],
  });
  assert.deepEqual(activity.map((c) => c.id), ["7000003", "7000001", "7000002"], "member number ignored; page order kept");
});

test("pages without plot IDs find nothing", () => {
  assert.deepEqual(extractPlotIds({ url: "https://pulsars.nanograv.org/psrsearch", links: ["/login?return=L3BzcnNlYXJjaA==", "/kb/members"] }), []);
});

test("the request URL is fixed to PSC and rejects anything but digits", () => {
  assert.equal(plotJsonUrl("11732926"), "https://pulsars.nanograv.org/api/psrsearch/plots/11732926/json");
  for (const bad of ["../x", "1/2", "12a", "", "https://evil.example/1"]) assert.throws(() => plotJsonUrl(bad));
  assert.ok(isPlotId("123") && !isPlotId("12.5"));
});

test("payload validation catches the problems the Python preprocessing rejects", () => {
  assert.doesNotThrow(() => validatePayload(sample()));
  const cases = {
    missing: (p) => delete p.FvP,
    ragged: (p) => p.FvP[1].pop(),
    nonfinite: (p) => (p.TvP[0][0] = "NaN"),
    phaseMismatch: (p) => (p.TvP = p.TvP.map((row) => row.slice(1))),
    shortDmc: (p) => (p.DMc = [1]),
    noBestDm: (p) => delete p.meta.bestdm,
  };
  for (const [name, mutate] of Object.entries(cases)) {
    const p = sample();
    mutate(p);
    assert.throws(() => validatePayload(p), undefined, name);
  }
  assert.throws(() => validatePayload([1, 2]));
});

test("image-only plots (empty arrays, seen live) get a clear message", () => {
  const imageOnly = { meta: { telescope: "", bestdm: 343.8, period: 50.05 }, FvP: [], TvP: [], profile: [], DMc: [] };
  assert.throws(() => validatePayload(imageOnly), /image-only plot/);
  assert.throws(() => validatePayload({ meta: { telescope: "GBT" } }), /image-only plot/);
});

test("single-pulse plots (spp block, no prepfold arrays, seen live) are named as such", () => {
  assert.throws(() => validatePayload({ meta: { telescope: "GBT" }, spp: {} }), /single-pulse plot/);
});

test("blank metadata strings are treated as missing", () => {
  const p = sample();
  p.meta.telescope = "";
  p.meta.candidate = "  ";
  const s = summarizePayload(validatePayload(p));
  assert.equal(s.telescope, null);
  assert.equal(s.candidate, null);
  assert.ok(coverageWarnings(s, reference).warnings.some((w) => w.code === "telescope-unknown"));
});

test("summary reports shapes and units", () => {
  const s = summarizePayload(validatePayload(sample()));
  assert.deepEqual(s.shape, { subbands: 64, subints: 16, phaseBins: 200, dmTrials: 401 });
  assert.equal(s.periodMs, 500);
  assert.equal(s.telescope, "Arecibo");
});

test("coverage warns for an unseen telescope, band and shape", () => {
  const base = summarizePayload(validatePayload(sample()));
  const gbt820 = { ...base, telescope: "GBT", frequencyMHz: [720, 920] };
  const codes = coverageWarnings(gbt820, reference).warnings.map((w) => w.code);
  assert.ok(codes.includes("band-unseen"), "GBT 820 MHz data is outside the trained band");
  const unknown = { ...base, telescope: "FAST", frequencyMHz: [1050, 1450] };
  assert.ok(coverageWarnings(unknown, reference).warnings.some((w) => w.code === "telescope-unseen"));
  const seen = { ...base, telescope: "GBT", frequencyMHz: [300, 400], shape: { subbands: 128, subints: 40, phaseBins: 50, dmTrials: 101 }, periodMs: 400 };
  assert.deepEqual(coverageWarnings(seen, reference).warnings, []);
});

test("analysis returns facts, indicators and an honest 'no score' in Milestone 1", async () => {
  const result = await analyzePayload(sample(), reference);
  assert.equal(result.featureVersion, reference.feature_version);
  assert.equal(result.indicators.length, 5);
  for (const item of result.indicators) assert.ok(item.typical.length >= 1 && item.help);
  assert.equal(result.score.available, false);
  assert.match(result.score.reason, /no model scorer is loaded/);
  assert.ok(result.indicators.find((i) => i.id === "dm-curve").caution);
});

test("a registered scorer is used, and a failing one degrades to 'no score'", async () => {
  registerScorer({ id: "test-fixed", version: "t", score: async () => ({ available: true, value: 1.5, kind: "priority-score", label: "Test", notes: [] }) });
  registerScorer({ id: "test-broken", version: "t", score: async () => { throw new Error("boom"); } });
  assert.equal((await analyzePayload(sample(), reference, { scorerId: "test-fixed" })).score.value, 1.5);
  assert.match((await analyzePayload(sample(), reference, { scorerId: "test-broken" })).score.reason, /boom/);
  assert.throws(() => getScorer("missing"));
  assert.throws(() => registerScorer({ id: "x" }));
});
