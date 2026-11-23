// Parity: JavaScript features and resampling must match the Python fixtures.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { ALL_FEATURES, FEATURE_VERSION, candidateFeatures, median, profileDutyCycle } from "../src/core/features.js";
import { validatePayload } from "../src/core/payload.js";
import { areaResize, areaWeights } from "../src/core/resample.js";

const fixtures = JSON.parse(readFileSync(new URL("./fixtures/features_v1.json", import.meta.url), "utf8"));
const TOLERANCE = 1e-9;
const EXACT = new Set(["duty_native", "duty_area32", "fvp_coverage", "tvp_persistence", "dmc_peak_fraction"]);

test("fixture and JavaScript feature versions agree", () => {
  assert.equal(fixtures.feature_version, FEATURE_VERSION);
});

for (const { name, payload, expected } of fixtures.cases) {
  test(`features match Python: ${name}`, () => {
    const got = candidateFeatures(validatePayload(payload));
    assert.deepEqual(Object.keys(got), ALL_FEATURES);
    for (const feature of ALL_FEATURES) {
      if (EXACT.has(feature)) {
        assert.equal(got[feature], expected[feature], `${name}.${feature}`);
      } else {
        assert.ok(Math.abs(got[feature] - expected[feature]) <= TOLERANCE, `${name}.${feature}: ${got[feature]} vs ${expected[feature]}`);
      }
    }
  });
}

fixtures.resample_cases.forEach(({ input, shape, expected }, i) => {
  test(`area resampling matches Python: case ${i} (${input.length}x${input[0].length} -> ${shape})`, () => {
    const got = areaResize(input, shape);
    assert.equal(got.length, expected.length);
    got.forEach((row, r) => row.forEach((v, c) => assert.ok(Math.abs(v - expected[r][c]) <= 1e-12, `[${r}][${c}]`)));
  });
});

test("area weights: rows sum to 1, columns count equally", () => {
  for (const [nIn, nOut] of [[200, 32], [50, 32], [6, 32], [32, 32], [24, 8]]) {
    const w = areaWeights(nIn, nOut);
    w.forEach((row) => assert.ok(Math.abs(row.reduce((a, b) => a + b, 0) - 1) < 1e-12));
    for (let j = 0; j < nIn; j++) {
      const column = w.reduce((a, row) => a + row[j], 0);
      assert.ok(Math.abs(column - nOut / nIn) < 1e-12);
    }
  }
});

test("numpy-style median and duty edge cases", () => {
  assert.equal(median([3, 1, 2]), 2);
  assert.equal(median([4, 1, 2, 3]), 2.5);
  assert.equal(profileDutyCycle([1, 1, 1]), 1.0);
  assert.equal(profileDutyCycle([0, 0, 10, 0]), 0.25);
});
