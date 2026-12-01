"""Tests for the frozen EXP-012 candidate scorer (src/exp012/frozen.py)."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import frozen
from src.exp012.frozen import CANDIDATES, FROZEN_ROOT, SIMPLICITY_ORDER, FrozenCandidate, code_hashes, feature_names, feature_vector, sha256_file, stacker_log_proba


def fitted(n_features, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(90, n_features))
    y = np.repeat([0, 1, 2], 30)
    X[y == 0, 0] += 2.0
    scaler = StandardScaler().fit(X)
    model = LogisticRegression(C=1.0, max_iter=5000).fit(scaler.transform(X), y)
    return X, scaler, model


def stacker_dict(scaler, model):
    return {"scaler_mean": scaler.mean_.tolist(), "scaler_scale": scaler.scale_.tolist(), "coef": model.coef_.tolist(), "intercept": model.intercept_.tolist()}


def arrays(seed=0):
    rng = np.random.default_rng(seed)
    return rng.random((64, 100)), rng.random((16, 100))


class StackerMathTest(unittest.TestCase):
    def test_matches_sklearn_predict_log_proba(self):
        X, scaler, model = fitted(8)
        np.testing.assert_allclose(stacker_log_proba(stacker_dict(scaler, model), X), model.predict_log_proba(scaler.transform(X)), atol=1e-10)

    def test_pulsar_log_odds(self):
        lp = np.log(np.array([[0.5, 0.25, 0.25]]))
        self.assertAlmostEqual(float(frozen.pulsar_log_odds(lp)[0]), 0.0)


class DefinitionTest(unittest.TestCase):
    def test_four_candidates_and_simplicity_order(self):
        self.assertEqual(set(CANDIDATES), set(SIMPLICITY_ORDER))
        self.assertEqual(len(CANDIDATES), 4)
        self.assertIsNone(CANDIDATES["LR_v2"]["cnn"])
        self.assertEqual(CANDIDATES["hybrid_E2"]["cnn"], "base")

    def test_defining_code_exists(self):
        self.assertTrue(all(len(h) == 64 for h in code_hashes().values()))

    def test_feature_vectors(self):
        f, t = arrays()
        for s in ("v1", "v2"):
            v = feature_vector(f, t, s)
            self.assertEqual(len(v), len(feature_names(s)))


class SyntheticFreezeTest(unittest.TestCase):
    """A synthetic LR_v2 instance in a temporary root: loading, scoring and tamper checks."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        d = self.root / "artifacts" / "LR_v2" / "a0_f0"
        d.mkdir(parents=True)
        _, self.scaler, self.model = fitted(len(feature_names("v2")))
        (d / "stacker.json").write_text(json.dumps(stacker_dict(self.scaler, self.model)))
        (d / "config.json").write_text(json.dumps({"candidate": "LR_v2"}))
        files = {p.name: sha256_file(p) for p in d.iterdir()}
        self.manifest = {"code_sha256": code_hashes(), "candidates": {"LR_v2": {"instances": {"a0_f0": {"files": files}}}}}
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        self.dir = d

    def tearDown(self):
        shutil.rmtree(self.root)

    def test_scores_raw_arrays(self):
        f, t = arrays()
        out = FrozenCandidate("LR_v2", root=self.root).score([(f, t)], ["ao327"])
        X = feature_vector(f, t, "v2")[None]
        np.testing.assert_allclose(out["log_proba"], self.model.predict_log_proba(self.scaler.transform(X)), atol=1e-10)

    def test_tampered_parameters_refused(self):
        s = json.loads((self.dir / "stacker.json").read_text())
        s["intercept"][0] += 1.0
        (self.dir / "stacker.json").write_text(json.dumps(s))
        with self.assertRaises(RuntimeError):
            FrozenCandidate("LR_v2", root=self.root)

    def test_changed_code_refused(self):
        self.manifest["code_sha256"]["src/psc_features_v2.py"] = "0" * 64
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        with self.assertRaises(RuntimeError):
            FrozenCandidate("LR_v2", root=self.root)


@unittest.skipUnless((FROZEN_ROOT / "artifacts").exists(), "frozen artifacts are local only (git-ignored)")
class RealFrozenArtifactsTest(unittest.TestCase):
    def test_primary_instances_load_and_score(self):
        f, t = arrays(3)
        for name in CANDIDATES:
            out = FrozenCandidate(name).score([(f, t), (f, t)], ["ao327", "gbncc"])
            self.assertEqual(out["log_proba"].shape, (2, 3))
            self.assertTrue(np.isfinite(out["pulsar_log_odds"]).all())

    def test_out_of_scope_survey_refused(self):
        f, t = arrays(4)
        with self.assertRaises(ValueError):
            FrozenCandidate("hybrid_E2").score([(f, t)], ["gbt820"])


if __name__ == "__main__":
    unittest.main()
