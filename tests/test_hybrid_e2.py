"""Tests for the hybrid_E2 reference scorer and its exported artifacts (extension Milestone 2)."""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.hybrid_e2 import STACKER_FEATURES, pulsar_log_odds, stacker_score, survey_indicator
from src.psc_features import FEATURE_VERSION, IMAGE_FEATURES

MODEL_DIR = REPO_ROOT / "extension" / "models" / "hybrid_e2"


class ReferenceMathTest(unittest.TestCase):
    def test_log_odds_matches_probability_form(self):
        logits = np.array([1.2, -0.3, 0.4])
        p = np.exp(logits) / np.exp(logits).sum()
        self.assertAlmostEqual(float(pulsar_log_odds(logits)), float(np.log(p[0] / (1 - p[0]))), places=12)

    def test_stacker_score_matches_sklearn(self):
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler

        rng = np.random.default_rng(0)
        X = rng.normal(size=(120, len(STACKER_FEATURES)))
        y = np.arange(120) % 3
        scaler = StandardScaler().fit(X)
        model = LogisticRegression(C=1.0, max_iter=5000).fit(scaler.transform(X), y)
        stacker = {"scaler_mean": scaler.mean_.tolist(), "scaler_scale": scaler.scale_.tolist(), "coef": model.coef_.tolist(), "intercept": model.intercept_.tolist()}
        log_p = model.predict_log_proba(scaler.transform(X[:5]))
        expected = log_p[:, 0] - np.logaddexp(log_p[:, 1], log_p[:, 2])
        got = [stacker_score(stacker, x) for x in X[:5]]
        np.testing.assert_allclose(got, expected, atol=1e-10)

    def test_survey_indicator(self):
        self.assertEqual(survey_indicator("GBT"), 1.0)
        self.assertEqual(survey_indicator(" Arecibo "), 0.0)
        self.assertIsNone(survey_indicator("FAST"))
        self.assertIsNone(survey_indicator(""))
        self.assertIsNone(survey_indicator(None))


class ArtifactTest(unittest.TestCase):
    def test_stacker_matches_frozen_feature_order(self):
        stacker = json.loads((MODEL_DIR / "stacker.json").read_text())
        self.assertEqual(stacker["features"], ["cnn_pulsar_log_odds", *IMAGE_FEATURES, "survey_gbncc"])
        self.assertEqual(stacker["feature_version"], FEATURE_VERSION)
        self.assertEqual(stacker["classes"], ["known_pulsar", "rfi", "noise"])
        self.assertEqual(stacker["source_run"], "E2_a0_f0_s42")
        self.assertEqual(np.array(stacker["coef"]).shape, (3, len(STACKER_FEATURES)))

    def test_model_card_matches_files_and_records_parity(self):
        card = json.loads((MODEL_DIR / "model_card.json").read_text())
        self.assertEqual(hashlib.sha256((MODEL_DIR / "cnn_e2.onnx").read_bytes()).hexdigest(), card["cnn"]["onnx_sha256"])
        checkpoint = REPO_ROOT / "outputs" / "exp009" / "runs" / "E2_a0_f0_s42" / "best.pt"
        if checkpoint.is_file():
            self.assertEqual(hashlib.sha256(checkpoint.read_bytes()).hexdigest(), card["cnn"]["source_checkpoint_sha256"])
        parity = card["parity"]
        self.assertLessEqual(parity["P1_refit_stacker_vs_exp011_max_abs"], 1e-5)
        self.assertLessEqual(parity["P2_onnx_vs_pytorch_logits_max_abs"], 1e-4)
        self.assertLessEqual(parity["P3_deployed_vs_exp011_score_max_abs"], 1e-3)
        self.assertIn("not a probability", card["status"])

    def test_onnx_model_reproduces_pytorch_checkpoint(self):
        try:
            import onnxruntime
            import torch
        except ImportError:
            self.skipTest("onnxruntime not installed (pip install -r requirements-extension.txt)")
        checkpoint = REPO_ROOT / "outputs" / "exp009" / "runs" / "E2_a0_f0_s42" / "best.pt"
        if not checkpoint.is_file():
            self.skipTest("EXP-009 checkpoint not present locally")
        from src.models.three_class_head import ThreeClassCNN

        model = ThreeClassCNN()
        model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True)["model_state_dict"])
        model.eval()
        x = np.random.default_rng(1).random((8, 2, 32, 32), dtype=np.float32)
        with torch.no_grad():
            expected = model(torch.from_numpy(x)).numpy()
        session = onnxruntime.InferenceSession(str(MODEL_DIR / "cnn_e2.onnx"), providers=["CPUExecutionProvider"])
        np.testing.assert_allclose(session.run(["logits"], {"image": x})[0], expected, atol=1e-4)


if __name__ == "__main__":
    unittest.main()
