"""Tests for EXP-010: area resampling, shape-split AUCs, the shape probe, and rules."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np
import torch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_controls import row_shuffled_tensor
from src.datasets.psc_preprocessing import arrays_to_tensor
from src.datasets.psc_resampling import PIPELINES, area_resize, area_tensor, area_weights, control_tensor
from src.geometry_audit import (
    build_shape_population,
    concordant,
    paired_shape_bootstrap,
    point_statistics,
    probe_score,
    split_aucs,
)
from src.psc_source_metrics import pair_auc


def _load_script():
    spec = importlib.util.spec_from_file_location("run_exp010", REPO_ROOT / "scripts" / "run_exp010_geometry_audit.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AreaResamplingTest(unittest.TestCase):
    def test_weights_rows_sum_to_one_and_columns_count_equally(self):
        for n_in, n_out in ((200, 32), (50, 32), (128, 32), (16, 32), (6, 32), (32, 32), (24, 32)):
            w = area_weights(n_in, n_out)
            self.assertEqual(w.shape, (n_out, n_in))
            np.testing.assert_allclose(w.sum(1), 1.0, atol=1e-12)
            np.testing.assert_allclose(w.sum(0), n_out / n_in, atol=1e-12)

    def test_same_size_is_identity(self):
        np.testing.assert_allclose(area_weights(32, 32), np.eye(32))

    def test_integer_factor_is_block_mean(self):
        x = np.arange(128.0)
        np.testing.assert_allclose(area_weights(128, 32) @ x, x.reshape(32, 4).mean(1))

    def test_every_narrow_pulse_survives(self):
        # Bilinear without antialiasing misses most 1-bin pulses in 200 bins; area never does.
        for position in range(200):
            array = np.zeros((4, 200))
            array[:, position] = 1.0
            out = area_resize(array)
            # A bin straddling two output bins splits between them, so at least half survives.
            self.assertGreaterEqual(out.max(), 0.5 * 32 / 200 - 1e-12)
            self.assertAlmostEqual(out.sum() * 200 / 32 * 4 / 32, array.sum(), places=9)

    def test_upsampling_is_piecewise_constant(self):
        x = np.array([[1.0], [2.0]])
        np.testing.assert_allclose(area_resize(x, (4, 1)).ravel(), [1, 1, 2, 2])

    def test_area_tensor_shape_range_and_constant_input(self):
        rng = np.random.default_rng(0)
        image = area_tensor(rng.normal(size=(128, 200)), rng.normal(size=(24, 200)))
        self.assertEqual(image.shape, (2, 32, 32))
        self.assertEqual(image.dtype, torch.float32)
        self.assertAlmostEqual(float(image.min()), 0.0, places=6)
        self.assertAlmostEqual(float(image.max()), 1.0, places=6)
        self.assertTrue(torch.equal(area_tensor(np.ones((64, 50)), np.ones((12, 50))), torch.zeros(2, 32, 32)))

    def test_rejects_non_2d(self):
        with self.assertRaises(ValueError):
            area_resize(np.zeros(10))

    def test_control_matches_exp009_c1_input_exactly(self):
        rng = np.random.default_rng(1)
        fvp, tvp = rng.normal(size=(64, 200)), rng.normal(size=(16, 200))
        self.assertTrue(torch.equal(control_tensor(fvp, tvp, "12345", arrays_to_tensor), row_shuffled_tensor(fvp, tvp, "12345")))

    def test_bilinear_pipeline_is_the_frozen_function(self):
        self.assertIs(PIPELINES["bilinear32"], arrays_to_tensor)


def _records(rows):
    """rows: (category, source_id, night, key)."""
    out = []
    for category, source, night, key in rows:
        out.append(
            {
                "category": category,
                "source_id": source,
                "survey": "gbncc",
                "night": night,
                "obs": f"obs{night}",
                "subbands": key[0],
                "subints": key[1],
                "phase_bins": key[2],
            }
        )
    return out


A, B = (128, 40, 50), (128, 30, 100)


class ShapeSplitTest(unittest.TestCase):
    def setUp(self):
        self.records = _records(
            [
                ("known_pulsar", "S1", 1, A),
                ("known_pulsar", "S1", 2, B),
                ("known_pulsar", "S2", 3, B),
                ("rfi", None, 10, A),
                ("rfi", None, 10, A),
                ("rfi", None, 11, A),
            ]
        )
        category = np.array([r["category"] for r in self.records])
        self.population = build_shape_population(self.records, category == "known_pulsar", category == "rfi")

    def test_source_seen_in_two_shapes_becomes_two_units(self):
        self.assertEqual(len(self.population.source_rows), 2)
        self.assertEqual([len(u) for u in self.population.source_units], [2, 1])
        self.assertEqual(len(self.population.matched_keys()), 1)

    def test_shape_only_score_is_half_within_shape(self):
        shape_only = np.array([[0.0, 1.0, 1.0, 0.0, 0.0, 0.0]])
        t, w, x = point_statistics(shape_only, self.population)[0]
        self.assertEqual(w, 0.5)
        self.assertEqual(x, 1.0)

    def test_perfect_score(self):
        perfect = np.array([[3.0, 3.0, 3.0, 0.0, 1.0, 2.0]])
        np.testing.assert_allclose(point_statistics(perfect, self.population)[0], [1.0, 1.0, 1.0])

    def test_hand_computed_split(self):
        scores = np.array([[0.5, 2.0, 0.0, 1.0, 0.2, 0.6]])
        t, w, x = point_statistics(scores, self.population)[0]
        # Units: S1/A = 0.5, S1/B = 2.0, S2/B = 0.0. Negatives (all A): 1.0, 0.2, 0.6.
        self.assertAlmostEqual(w, 1 / 3)  # within shape A: 0.5 beats 0.2 only
        self.assertAlmostEqual(x, 3 / 6)  # cross shape: 2.0 beats all three; 0.0 beats none
        # T uses source medians: S1 = 1.25, S2 = 0.0.
        self.assertAlmostEqual(t, pair_auc(np.array([1.25, 0.0]), np.array([1.0, 0.2, 0.6])))

    def test_concordant_counts_ties_as_half(self):
        self.assertEqual(concordant(np.array([1.0]), np.array([1.0, 0.0])), 1.5)

    def test_missing_within_pairs_give_nan(self):
        t, w, x = split_aucs(np.array([1.0]), np.array([1.0]), np.array([0]), np.array([0.0]), np.array([1]))
        self.assertTrue(np.isnan(w))
        self.assertEqual(x, 1.0)

    def test_bootstrap_is_paired_and_deterministic(self):
        scores = {"a": np.array([[0.5, 2.0, 0.0, 1.0, 0.2, 0.6]]), "b": np.array([[3.0, 3.0, 3.0, 0.0, 1.0, 2.0]])}
        first = paired_shape_bootstrap(scores, self.population, n_boot=20, seed=3)
        second = paired_shape_bootstrap(scores, self.population, n_boot=20, seed=3)
        self.assertEqual(first["a"].shape, (20, 3))
        np.testing.assert_array_equal(first["a"], second["a"])
        np.testing.assert_allclose(first["b"][:, 0], 1.0)

    def test_unscored_rows_are_rejected(self):
        with self.assertRaises(ValueError):
            point_statistics(np.array([[np.nan, 1, 1, 0, 0, 0]]), self.population)


class ProbeTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.n = 200
        self.folds = np.arange(self.n) % 5
        self.target = rng.integers(0, 3, self.n)
        self.noise = rng.normal(size=(self.n, 10))

    def test_encoded_target_is_recovered(self):
        features = np.c_[np.eye(3)[self.target] * 5, self.noise]
        result = probe_score(features, self.target, np.arange(self.n), self.folds, binary=False)
        self.assertGreater(result["score"], 0.95)
        self.assertAlmostEqual(result["chance"], 1 / 3)

    def test_unrelated_features_stay_near_chance(self):
        result = probe_score(self.noise, self.target, np.arange(self.n), self.folds, binary=False)
        self.assertLess(abs(result["excess"]), 0.15)

    def test_binary_probe_reports_auc(self):
        target = self.target == 0
        features = np.c_[target * 3.0, self.noise]
        result = probe_score(features, target, np.arange(self.n), self.folds, binary=True)
        self.assertGreater(result["score"], 0.95)
        self.assertEqual(result["chance"], 0.5)


class DecisionRuleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = _load_script()

    def _probe(self, area_excess):
        entry = lambda e: {"excess": e}  # noqa: E731
        targets = [*self.script.MULTICLASS_TARGETS, *self.script.BINARY_TARGETS]
        return {"bilinear32": {t: entry(0.4) for t in targets}, "area32": {t: entry(area_excess[t]) for t in targets}}

    def test_r1_needs_two_multiclass_and_both_binary(self):
        names = list(self.script.MULTICLASS_TARGETS)
        binary = list(self.script.BINARY_TARGETS)
        met = self._probe({names[0]: 0.1, names[1]: 0.2, names[2]: 0.4, binary[0]: 0.1, binary[1]: 0.2})
        self.assertTrue(self.script.rule_r1(met)["met"])
        one_binary = self._probe({names[0]: 0.1, names[1]: 0.2, names[2]: 0.4, binary[0]: 0.1, binary[1]: 0.3})
        self.assertFalse(self.script.rule_r1(one_binary)["met"])

    def test_r2_arithmetic(self):
        def results(gbncc_area, ao327_area):
            stats = lambda bil, nat, area: {  # noqa: E731
                "duty_bilinear32": {"T": {"value": bil}},
                "duty_native": {"T": {"value": nat}},
                "duty_area32": {"T": {"value": area}},
            }
            return {"GBNCC": {"statistics": stats(0.79, 0.86, gbncc_area)}, "AO327": {"statistics": stats(0.97, 0.97, ao327_area)}}

        self.assertTrue(self.script.rule_r2(results(0.83, 0.965))["met"])
        self.assertFalse(self.script.rule_r2(results(0.81, 0.965))["met"])
        self.assertFalse(self.script.rule_r2(results(0.85, 0.95))["met"])

    def test_verdict_table(self):
        yes, no = {"met": True}, {"met": False}
        self.assertTrue(self.script.verdict(yes, yes).startswith("Adopt area32 as the default"))
        self.assertTrue(self.script.verdict(no, yes).startswith("Adopt area32 for information"))
        self.assertTrue(self.script.verdict(yes, no).startswith("Adopt area32 provisionally"))
        self.assertTrue(self.script.verdict(no, no).startswith("Keep bilinear32"))


if __name__ == "__main__":
    unittest.main()
