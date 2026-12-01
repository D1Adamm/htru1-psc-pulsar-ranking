"""Tests for EXP-013 injection and invariance edits."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.injection import (
    _inject,
    blank_every_other,
    blank_rows,
    fill_blank,
    freq_reverse,
    inject_pulse,
    measured_profile_snr,
    phase_roll,
    profile_sigma,
    pulse_shape,
)


def _script():
    spec = importlib.util.spec_from_file_location("run_exp013", REPO_ROOT / "scripts" / "run_exp013_injection.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def noise(rows=64, bins=100, seed=0):
    return np.random.default_rng(seed).normal(0.5, 0.1, size=(rows, bins))


class PulseShapeTest(unittest.TestCase):
    def test_peak_and_fwhm(self):
        shape = pulse_shape(2000, 0.05, 0.3)
        self.assertAlmostEqual(shape.max(), 1.0)
        self.assertAlmostEqual((np.argmax(shape) + 0.5) / 2000, 0.3, places=3)
        self.assertAlmostEqual((shape >= 0.5).mean(), 0.05, places=2)

    def test_wraps_around_phase_edge(self):
        shape = pulse_shape(200, 0.05, 0.995)
        self.assertGreater(shape[0], 0.5)
        self.assertGreater(shape[-1], 0.5)


class InjectionTest(unittest.TestCase):
    def test_target_profile_snr_is_met_exactly(self):
        a = noise()
        shape = pulse_shape(a.shape[1], 0.05, 0.4)
        for snr in (3, 8, 20):
            out = _inject(a, snr, shape, np.ones(a.shape[0], bool))
            self.assertAlmostEqual(measured_profile_snr(out, shape, a), snr, places=9)

    def test_narrowband_keeps_profile_snr_and_confines_signal(self):
        a = noise()
        shape = pulse_shape(a.shape[1], 0.05, 0.4)
        active = np.zeros(a.shape[0], bool)
        active[10:26] = True
        out = _inject(a, 12, shape, active)
        self.assertAlmostEqual(measured_profile_snr(out, shape, a), 12, places=9)
        changed = np.any(out != a, axis=1)
        self.assertTrue(np.array_equal(changed, active))

    def test_masked_rows_stay_blank_and_output_is_0_to_1(self):
        f, t = noise(), noise(30, 100, 1)
        f[20:30] = 0.0
        t[::3] = 0.0
        f2, t2, info = inject_pulse(f, t, 12, 0.05, np.random.default_rng(3))
        self.assertTrue(np.array_equal(blank_rows(f2), blank_rows(f)))
        self.assertTrue(np.array_equal(blank_rows(t2), blank_rows(t)))
        for arr in (f2, t2):
            self.assertAlmostEqual(arr.min(), 0.0)
            self.assertAlmostEqual(arr.max(), 1.0)
        self.assertTrue(0 <= info["phase"] < 1)

    def test_zero_snr_returns_background_rescaled(self):
        f, t = noise(), noise(30, 100, 1)
        f2, t2, _ = inject_pulse(f, t, 0, 0.05, np.random.default_rng(0))
        np.testing.assert_allclose(f2, (f - f.min()) / np.ptp(f))

    def test_same_seed_same_injection(self):
        f, t = noise(), noise(30, 100, 1)
        a = inject_pulse(f, t, 8, 0.1, np.random.default_rng([13013, 2, 5]), band_fraction=0.25)
        b = inject_pulse(f, t, 8, 0.1, np.random.default_rng([13013, 2, 5]), band_fraction=0.25)
        np.testing.assert_array_equal(a[0], b[0])
        np.testing.assert_array_equal(a[1], b[1])

    def test_profile_sigma_ignores_nothing_it_is_given(self):
        a = noise()
        self.assertGreater(profile_sigma(a, np.ones(64, bool)), 0)


class EditTest(unittest.TestCase):
    def test_edits(self):
        f, t = noise(8, 10), noise(4, 10, 1)
        r_f, r_t = phase_roll(f, t, 0.3)
        np.testing.assert_array_equal(r_f, np.roll(f, 3, axis=1))
        np.testing.assert_array_equal(freq_reverse(f, t)[0], f[::-1])
        g = f.copy()
        g[2] = 0.0
        np.testing.assert_array_equal(fill_blank(g)[2], g[1])
        self.assertTrue(blank_rows(blank_every_other(t))[1::2].all())


class ScriptHelperTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = _script()

    def test_snr90_interpolation(self):
        self.assertAlmostEqual(self.s.snr90({3: 0.6, 5: 0.8, 8: 1.0}), 6.5)
        self.assertIsNone(self.s.snr90({3: 0.5, 35: 0.85}))
        self.assertEqual(self.s.snr90({3: 0.95}), 0.0 + (0.9 - 0.5) * 3 / (0.95 - 0.5))

    def test_percentile_rank_handles_ties(self):
        ref = np.array([1.0, 2.0, 2.0, 3.0])
        np.testing.assert_allclose(self.s.percentile_rank(ref, np.array([2.0, 0.0, 4.0])), [50.0, 0.0, 100.0])

    def test_conditions_cover_the_frozen_grid(self):
        names = [c["name"] for c in self.s.conditions()]
        self.assertEqual(len(names), 4 * 6 + 3 * 2)
        self.assertIn("narrowband_w0.05_s12", names)
        self.assertIn("bursty_w0.05_s12", names)


if __name__ == "__main__":
    unittest.main()
