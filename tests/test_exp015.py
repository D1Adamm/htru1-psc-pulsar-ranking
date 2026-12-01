"""Tests for EXP-015: preprocessing variants, models, augmentation, training parity, v2 features, runner rules."""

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

from src.datasets.psc_preprocessing import arrays_to_tensor
from src.exp015.augment import augment
from src.exp015.models import PhaseCNN, build_model
from src.exp015.preprocess import BASE_SPEC, mask_level, preprocess
from src.exp015.train import CONFIGS, make_model, train_run
from src.injection import inject_pulse
from src.psc_features_v2 import NEW_FEATURES, duty_interp, new_features, onpulse_window


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def arrays(seed=0, f_rows=64, t_rows=16, bins=100):
    rng = np.random.default_rng(seed)
    return rng.random((f_rows, bins)), rng.random((t_rows, bins))


class PreprocessTest(unittest.TestCase):
    def test_base_spec_is_arrays_to_tensor(self):
        f, t = arrays()
        np.testing.assert_array_equal(preprocess(f, t, BASE_SPEC), arrays_to_tensor(f, t).numpy())

    def test_every_config_spec_shape_and_range(self):
        f, t = arrays()
        f[10:20] = 0.0
        for name, cfg in CONFIGS.items():
            x = preprocess(f, t, cfg["spec"])
            c = 4 if cfg["spec"]["mask_channels"] else 2
            self.assertEqual(x.shape, (c, cfg["spec"]["size"], cfg["spec"]["size"]), name)
            self.assertTrue(np.isfinite(x).all())
            self.assertGreaterEqual(x.min(), 0.0)
            self.assertLessEqual(x.max(), 1.0 + 1e-6)

    def test_rownorm_puts_blank_rows_at_the_neutral_level_and_marks_them(self):
        f, t = arrays(f_rows=32, t_rows=32)
        f[8:16] = 0.0
        spec = {"resize": "area", "size": 32, "norm": "rownorm", "mask_channels": True}
        x = preprocess(f, t, spec)
        np.testing.assert_allclose(x[0, 8:16], mask_level(spec))
        np.testing.assert_allclose(x[2, 8:16], 1.0)
        np.testing.assert_allclose(x[2, :8], 0.0)


class ModelTest(unittest.TestCase):
    def test_every_config_builds_and_runs(self):
        for name, cfg in CONFIGS.items():
            m = make_model(cfg)
            c = 4 if cfg["spec"]["mask_channels"] else 2
            out = m(torch.zeros(3, c, cfg["spec"]["size"], cfg["spec"]["size"]))
            self.assertEqual(tuple(out.shape), (3, 3), name)

    def test_phasecnn_is_invariant_to_phase_rolls_of_four_bins(self):
        torch.manual_seed(0)
        m = PhaseCNN(2).eval()
        x = torch.rand(2, 2, 32, 32)
        with torch.no_grad():
            np.testing.assert_allclose(m(x).numpy(), m(torch.roll(x, 4, dims=-1)).numpy(), atol=1e-5)

    def test_phasecnn_is_small(self):
        self.assertLess(sum(p.numel() for p in build_model("phasecnn", 2, 32).parameters()), 30000)


class AugmentTest(unittest.TestCase):
    def test_deterministic_and_correct(self):
        x = torch.rand(4, 4, 16, 16)
        a = augment(x, {"phase": True, "freq": True, "mask": True}, 0.25, torch.Generator().manual_seed(1))
        b = augment(x, {"phase": True, "freq": True, "mask": True}, 0.25, torch.Generator().manual_seed(1))
        self.assertTrue(torch.equal(a, b))
        r = augment(x, {"phase": True}, 0.0, torch.Generator().manual_seed(2))
        for i in range(4):  # a roll keeps each row's values
            self.assertTrue(torch.allclose(torch.sort(r[i, 0], dim=-1).values, torch.sort(x[i, 0], dim=-1).values))
        start = torch.ones(64, 4, 16, 16)
        start[:, 2:] = 0.0  # mask channels start empty
        m = augment(start, {"mask": True}, 0.25, torch.Generator().manual_seed(3))
        self.assertTrue((m[:, 0] == 0.25).any())
        self.assertTrue(((m[:, 0] == 0.25) == (m[:, 2] == 1.0)).all())


class TrainingParityTest(unittest.TestCase):
    def test_base_training_matches_exp009_train_run(self):
        t9 = _load("train_exp009")
        torch.manual_seed(0)
        n = 90
        images = torch.rand(n, 2, 32, 32)
        labels = torch.tensor([i % 3 for i in range(n)])
        splits = {"train": np.arange(0, 60), "val": np.arange(60, 75), "val_scored": np.arange(60, 75), "test": np.arange(75, 90)}
        ours = train_run(CONFIGS["base"], images, labels, splits, seed=7, epochs=2)
        theirs = t9.train_run(type("S", (), {"model_seed": 7, "arm": "E2"})(), images, labels, splits, None, torch.device("cpu"), epochs=2)
        np.testing.assert_allclose(ours["test_logits"], theirs["test_logits"].numpy(), atol=1e-6)
        self.assertEqual(ours["best_epoch"], theirs["best_epoch"])


class V2FeatureTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(5)
        self.f = rng.normal(0.5, 0.1, (64, 100))
        self.t = rng.normal(0.5, 0.1, (20, 100))

    def test_finite_and_complete(self):
        out = new_features(self.f, self.t)
        self.assertEqual(tuple(out), NEW_FEATURES)

    def test_bursty_and_narrowband_are_separated_from_broadband(self):
        base = new_features(*inject_pulse(self.f, self.t, 15, 0.05, np.random.default_rng(1))[:2])
        bursty = new_features(*inject_pulse(self.f, self.t, 15, 0.05, np.random.default_rng(1), time_fraction=0.2)[:2])
        narrow = new_features(*inject_pulse(self.f, self.t, 15, 0.05, np.random.default_rng(1), band_fraction=0.25)[:2])
        self.assertGreater(bursty["time_max_frac"], base["time_max_frac"])
        self.assertLess(bursty["time_persistence"], base["time_persistence"])
        self.assertGreater(narrow["band_max_frac"], base["band_max_frac"])
        self.assertLess(narrow["band_coverage"], base["band_coverage"])

    def test_duty_interp_tracks_width_and_window_is_contiguous(self):
        x = np.arange(200) / 200
        prof = np.exp(-0.5 * ((x - 0.5) / (0.05 / 2.355)) ** 2)
        self.assertAlmostEqual(duty_interp(prof), 0.05, delta=0.01)
        on = onpulse_window(prof)
        idx = np.where(on)[0]
        self.assertTrue(np.all(np.diff(idx) == 1))

    def test_blank_rows_ignored(self):
        f = self.f.copy()
        f[10:30] = 0.0
        self.assertTrue(all(np.isfinite(v) for v in new_features(f, self.t).values()))


class RunnerRuleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = _load("run_exp015")

    def test_hybrid_names_with_underscored_configs(self):
        self.assertEqual(self.r.split_hybrid("hybrid_robust_pcnn64_v1"), ("robust_pcnn64", "v1"))
        self.assertEqual(self.r.split_hybrid("hybrid_base_v2"), ("base", "v2"))

    def test_selection_rule(self):
        dev = {p: {"a": {"value": v}, "b": {"value": v - 0.05}, "c": {"value": v - 0.01}} for p, v in (("AO327 RFI", 0.95), ("GBNCC RFI", 0.88))}
        acc = {"a": {"criteria_met": 1}, "b": {"criteria_met": 3}, "c": {"criteria_met": 2}}
        sel = self.r.select(dev, acc, ["a", "b", "c"], {"AO327 RFI": 0.95, "GBNCC RFI": 0.88}, top=2)
        self.assertEqual(sel["selected"], ["c", "a"])  # b is ineligible (too far below base); c meets more criteria than a
        self.assertFalse(sel["flagged_no_eligible"])


if __name__ == "__main__":
    unittest.main()
