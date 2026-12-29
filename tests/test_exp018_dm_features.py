import unittest

import numpy as np

from src.exp018.dm_features import DM_SHAPE_FEATURES, K_DM_S, dm_shape_features

LOW, HIGH, P = 300.0, 400.0, 0.5


def payload(dm, best, lo, hi, sigma=0.02, noise=0.0, seed=0, n_sub=64, n_bin=100, n_dm=201):
    """A broadband pulse of true DM ``dm``, folded at ``best``."""
    rng = np.random.default_rng(seed)
    f = LOW + (np.arange(n_sub) + 0.5) * (HIGH - LOW) / n_sub
    phase = (np.arange(n_bin) + 0.5) / n_bin

    def fold(trial):
        shift = K_DM_S * (dm - trial) * (f**-2 - HIGH**-2) / P
        d = (phase[None] - 0.5 - shift[:, None] + 0.5) % 1 - 0.5
        return np.exp(-0.5 * (d / sigma) ** 2)

    curve = [1 + 50 * np.var(fold(t).mean(0)) / np.var(fold(dm).mean(0)) for t in np.linspace(lo, hi, n_dm)]
    fvp = fold(best) + noise * rng.normal(size=(n_sub, n_bin)) + 1e-6 * rng.normal(size=(n_sub, n_bin))
    return {"FvP": fvp, "DMc": curve, "meta": {"period": P, "bestdm": best, "lowfreq": LOW, "highfreq": HIGH, "lowdm": lo, "highdm": hi}}


class DmFeatureTests(unittest.TestCase):
    def test_dispersed_pulse(self):
        f = dm_shape_features(payload(50, 50, 20, 80, noise=0.1))
        self.assertEqual(tuple(f), DM_SHAPE_FEATURES)
        self.assertLess(f["dm_offcentre"], 0.05)
        self.assertGreater(f["dm_depth"], 0.8)
        self.assertGreater(min(f["dm_low_drop"], f["dm_high_drop"]), 0.8)
        self.assertLess(f["dm_zero_ratio"], 0.5)

    def test_zero_dm_interference(self):
        f = dm_shape_features(payload(0, 0, 0, 60, noise=0.1))
        self.assertAlmostEqual(f["dm_offcentre"], 1.0)
        self.assertLess(f["dm_low_drop"], 0.1)
        self.assertAlmostEqual(f["dm_zero_ratio"], 1.0, places=6)

    def test_zero_ratio_finds_undispersed_signal_folded_at_a_wrong_dm(self):
        # Interference at DM 0 folded at DM 40: re-aligning to DM 0 must sharpen it.
        f = dm_shape_features(payload(0, 40, 20, 60, noise=0.1))
        self.assertGreater(f["dm_zero_ratio"], 1.0)

    def test_flat_curve_and_rejects_bad_input(self):
        p = payload(50, 50, 20, 80)
        p["DMc"] = [1.0] * 50
        self.assertEqual(dm_shape_features(p)["dm_depth"], 0.0)
        p["DMc"] = [1.0, float("nan")] * 5
        with self.assertRaises(ValueError):
            dm_shape_features(p)


if __name__ == "__main__":
    unittest.main()
