"""Tests for the reusable benchmark modules (src/benchmark/)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.benchmark import injection as bench
from src.benchmark.source_eval import evaluate_population, row_level


def _records():
    recs = []
    keys = [(128, 40, 50), (64, 16, 200)]
    for i in range(24):
        cat = "known_pulsar" if i < 8 else "rfi"
        recs.append({"category": cat, "source_id": f"S{i % 4}" if cat == "known_pulsar" else None, "survey": "gbncc", "night": i % 5, "obs": f"o{i}",
                     "subbands": keys[i % 2][0], "subints": keys[i % 2][1], "phase_bins": keys[i % 2][2]})
    return recs


class SourceEvalTest(unittest.TestCase):
    def test_perfect_and_contrast(self):
        recs = _records()
        y = np.array([r["category"] == "known_pulsar" for r in recs])
        perfect = np.where(y, 2.0, 0.0)[None] + np.linspace(0, 0.1, len(recs))[None]
        noisy = np.random.default_rng(0).normal(size=(1, len(recs)))
        res = evaluate_population(recs, (y, ~y), {"perfect": perfect, "noisy": noisy}, [("perfect", "noisy")], n_boot=50, seed=1)
        self.assertAlmostEqual(res["models"]["perfect"]["T"]["value"], 1.0)
        self.assertIn("perfect - noisy", res["contrasts"])
        self.assertEqual(set(res["contrasts"]["perfect - noisy"]), {"T", "W", "X"})
        rl = row_level(recs, {"perfect": perfect}, "gbncc")
        self.assertAlmostEqual(rl["perfect"]["roc_auc"], 1.0)

    def test_population_without_shape_matched_pairs_gives_nan_interval_not_error(self):
        recs = _records()
        for r in recs:  # pulsars only in shape A, RFI only in shape B: no within-shape pairs
            key = (128, 40, 50) if r["category"] == "known_pulsar" else (64, 16, 200)
            r["subbands"], r["subints"], r["phase_bins"] = key
        y = np.array([r["category"] == "known_pulsar" for r in recs])
        res = evaluate_population(recs, (y, ~y), {"a": np.where(y, 1.0, 0.0)[None]}, n_boot=20)
        self.assertTrue(np.isnan(res["models"]["a"]["W"]["low"]))
        self.assertEqual(res["models"]["a"]["T"]["value"], 1.0)

    def test_no_bootstrap_mode(self):
        recs = _records()
        y = np.array([r["category"] == "known_pulsar" for r in recs])
        res = evaluate_population(recs, (y, ~y), {"a": np.where(y, 1.0, 0.0)[None]}, n_boot=0)
        self.assertNotIn("low", res["models"]["a"]["T"])


class InjectionBenchmarkTest(unittest.TestCase):
    def test_matches_exp013_definitions(self):
        self.assertEqual(len(bench.conditions()), 30)
        self.assertAlmostEqual(bench.snr90({3: 0.6, 5: 0.8, 8: 1.0}), 6.5)
        np.testing.assert_allclose(bench.percentile_rank(np.array([1.0, 2.0, 2.0, 3.0]), np.array([2.0])), [50.0])

    def test_runs_end_to_end_with_a_toy_scorer(self):
        rng = np.random.default_rng(0)
        arrays = [(rng.normal(0.5, 0.1, (16, 50)), rng.normal(0.5, 0.1, (8, 50)), "GBT") for _ in range(6)]
        survey = np.array(["gbncc"] * 6)
        category = np.array(["noise"] * 3 + ["rfi"] * 3)

        def toy(items):  # peak of the mean profile: rises with injected S/N
            return {"peak": np.array([f.mean(0).max() - np.median(f.mean(0)) for f, _, _ in items])}

        p1, _ = bench.run_injection(toy, arrays, survey, category, ["peak"])
        self.assertGreater(p1["gbncc_noise"]["scorers"]["peak"]["recovery_auc"]["w0.05"][35], 0.9)
        p2, _ = bench.run_invariance(toy, arrays, survey, category, ["peak"])
        self.assertEqual(p2["phase_roll"]["surveys"]["gbncc"]["peak"]["median_abs_shift"], 0.0)


if __name__ == "__main__":
    unittest.main()
