"""Tests for EXP-011: physical features, scoring helpers, the v0 rule and export."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_resampling import area_tensor
from src.psc_features import (
    ALL_FEATURES,
    IMAGE_FEATURES,
    candidate_features,
    coherence,
    dm_features,
    leave_one_out_correlations,
    nonblank_rows,
    profile_snr,
)
from src.psc_metrics import duty_cycle
from src.psc_source_metrics import profile_duty_cycle


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _pulsar(rows=64, bins=100, seed=0, width=3):
    rng = np.random.default_rng(seed)
    array = rng.normal(size=(rows, bins))
    array[:, 40 : 40 + width] += 5.0
    return array


def _payload(fvp, tvp, dmc, bestdm=20.0):
    return {"FvP": fvp.tolist(), "TvP": tvp.tolist(), "DMc": list(dmc), "meta": {"bestdm": bestdm}}


class FeatureTest(unittest.TestCase):
    def test_profile_snr(self):
        self.assertEqual(profile_snr(np.ones(50)), 0.0)
        strong = profile_snr(_pulsar().mean(0))
        weak = profile_snr(np.random.default_rng(1).normal(size=100))
        self.assertGreater(strong, weak)
        self.assertGreater(strong, 1.0)

    def test_leave_one_out_correlation(self):
        rows = np.tile(np.sin(np.linspace(0, 6, 32)), (4, 1))
        np.testing.assert_allclose(leave_one_out_correlations(rows), 1.0)
        rows[2] = 0.0  # constant row: correlation undefined -> 0
        self.assertEqual(leave_one_out_correlations(rows)[2], 0.0)

    def test_coherence_pulsar_vs_noise_vs_narrowband(self):
        coh, cov = coherence(_pulsar())
        self.assertGreater(coh, 0.8)
        self.assertEqual(cov, 1.0)
        noise_coh, noise_cov = coherence(np.random.default_rng(2).normal(size=(64, 100)))
        self.assertLess(abs(noise_coh), 0.3)
        narrow = np.random.default_rng(3).normal(size=(64, 100))
        narrow[:8, 40:43] += 20.0  # signal in one band only
        self.assertLess(coherence(narrow)[1], 0.5)

    def test_blank_rows_are_ignored(self):
        array = _pulsar()
        masked = array.copy()
        masked[20:30] = 0.0
        self.assertEqual(len(nonblank_rows(masked)), 54)
        self.assertGreater(coherence(masked)[0], 0.8)
        self.assertEqual(coherence(np.zeros((10, 50))), (0.0, 0.0))

    def test_dm_features(self):
        low_peak = dm_features({"DMc": [5.0, 4.0, 3.0, 1.0], "meta": {"bestdm": 0.0}})
        self.assertEqual(low_peak["dmc_peak_fraction"], 0.0)
        self.assertEqual(low_peak["dmc_low_contrast"], 0.0)
        self.assertEqual(low_peak["log_bestdm"], 0.0)
        mid = dm_features({"DMc": [1.0, 3.0, 5.0, 3.0, 1.0], "meta": {"bestdm": 99.0}})
        self.assertEqual(mid["dmc_peak_fraction"], 0.5)
        self.assertEqual(mid["dmc_low_contrast"], 1.0)
        self.assertAlmostEqual(mid["log_bestdm"], 2.0)
        with self.assertRaises(ValueError):
            dm_features({"DMc": [1.0], "meta": {"bestdm": 1.0}})

    def test_candidate_features_match_earlier_definitions(self):
        fvp, tvp = _pulsar(128, 200), _pulsar(24, 200, seed=4)
        features = candidate_features(_payload(fvp, tvp, [1, 2, 5, 2, 1]))
        self.assertEqual(tuple(features), ALL_FEATURES)
        self.assertEqual(features["duty_native"], profile_duty_cycle(fvp.mean(0)))  # EXP-009
        self.assertEqual(features["duty_area32"], duty_cycle(area_tensor(fvp, tvp)))  # EXP-010
        self.assertTrue(all(np.isfinite(v) for v in features.values()))


def _records(n, seed=0):
    rng = np.random.default_rng(seed)
    categories = ["known_pulsar", "rfi", "noise"]
    out = []
    for i in range(n):
        c = categories[i % 3]
        out.append({"category": c, "source_id": f"S{i % 9}" if c == "known_pulsar" else None, "survey": "gbncc", "night": int(rng.integers(0, 5)), "obs": f"o{i % 7}"})
    return out


class ScriptHelperTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = _load("run_exp011_feature_baselines")
        cls.baselines = _load("run_exp009_baselines")

    def test_log_odds(self):
        p = np.array([[0.7, 0.2, 0.1], [0.1, 0.45, 0.45]])
        got = self.script.pulsar_log_odds_from_log_proba(np.log(p))
        np.testing.assert_allclose(got, np.log(p[:, 0] / (1 - p[:, 0])))

    def test_choose_v0_prefers_simplest_within_margin_on_both(self):
        def results(values):
            return {p: {"models": {m: {"T": {"value": values[m][i]}} for m in values}} for i, p in enumerate(self.script.PRIMARY)}

        base = {m: (0.95, 0.85) for m in self.script.SIMPLICITY}
        base["E1"] = (0.97, 0.87)
        self.assertEqual(self.script.choose_v0(results(base))["chosen"], "duty_area32")
        base["duty_area32"] = (0.97, 0.80)  # fails GBNCC by more than 0.02
        self.assertEqual(self.script.choose_v0(results(base))["chosen"], "LR_img")

    def test_most_common_smallest(self):
        self.assertEqual(self.script.most_common_smallest([1.0, 10.0, 10.0, 1.0, 0.1]), 1.0)

    def test_exported_logistic_reproduces_sklearn_scores(self):
        n = 90
        records = _records(n)
        labels = np.array([i % 3 for i in range(n)])
        rng = np.random.default_rng(5)
        features = rng.normal(size=(n, len(ALL_FEATURES))) + labels[:, None] * 0.5
        chosen = {"LR_img": [1.0, 1.0, 10.0]}
        uncertain = np.zeros(n, dtype=bool)
        v0 = self.script.export_v0("LR_img", features, labels, records, uncertain, chosen, self.baselines)
        self.assertEqual(v0["features"], list(IMAGE_FEATURES))
        x = features[:, [ALL_FEATURES.index(f) for f in IMAGE_FEATURES]]
        z = (x - np.array(v0["scaler_mean"])) / np.array(v0["scaler_scale"])
        logits = z @ np.array(v0["coef"]).T + np.array(v0["intercept"])
        log_p = logits - np.logaddexp.reduce(logits, axis=1, keepdims=True)
        from_json = log_p[:, 0] - np.logaddexp(log_p[:, 1], log_p[:, 2])
        scaler, model = self.script.fit_logistic(x, labels, self.baselines.balanced_weights(np.arange(n), records, labels), 1.0)
        np.testing.assert_allclose(from_json, self.script.logistic_scores(scaler, model, x), atol=1e-9)

    def test_duty_export_has_no_fit(self):
        v0 = self.script.export_v0("duty_area32", None, None, [], np.zeros(0, dtype=bool), {}, self.baselines)
        self.assertIsNone(v0["fit"])


if __name__ == "__main__":
    unittest.main()
