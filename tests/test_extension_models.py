"""Milestone 5: the extension's deployed hybrid_area_rownorm_v1 and its rollback hybrid_E2.

- ``src/extension_models.py`` composes the frozen definitions without changing them;
  hybrid_E2's input through it equals ``src/hybrid_e2.cnn_input`` exactly.
- The deployed model's files are local only (fitted on PSC data): git must ignore them,
  and the committed model card must hold no candidate data.
- The export refuses to overwrite, and the committed fixtures equal what Python computes
  now (skipped when the local build is absent).
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012.frozen import code_hashes  # noqa: E402
from src.exp015.preprocess import BASE_SPEC  # noqa: E402
from src.extension_models import DEPLOYED, MODELS, ROLLBACK, STACKER_FEATURES, cnn_input, model_dir, score_payload  # noqa: E402
from src.hybrid_e2 import cnn_input as e2_cnn_input  # noqa: E402

DEPLOYED_DIR = model_dir(DEPLOYED)
LOCAL_FILES = [DEPLOYED_DIR / MODELS[DEPLOYED]["onnx"], DEPLOYED_DIR / "stacker.json", DEPLOYED_DIR / "score_reference.json"]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _arrays(seed=0, rows=40, subints=12, bins=50):
    rng = np.random.default_rng(seed)
    fvp = rng.normal(size=(rows, bins))
    fvp[3] = 1.5  # blank channel
    tvp = rng.normal(size=(subints, bins))
    tvp[:, 10:13] += 4.0
    return fvp, tvp


class RegistryTest(unittest.TestCase):
    def test_deployed_and_rollback(self):
        self.assertEqual(DEPLOYED, "hybrid_area_rownorm_v1")
        self.assertEqual(ROLLBACK, "hybrid_E2")
        self.assertEqual(MODELS[ROLLBACK]["spec"], BASE_SPEC)
        self.assertEqual(MODELS[DEPLOYED]["spec"], {"resize": "area", "size": 32, "norm": "rownorm", "mask_channels": False})
        self.assertFalse(MODELS[DEPLOYED]["committed"])
        self.assertTrue(MODELS[ROLLBACK]["committed"])
        self.assertEqual(STACKER_FEATURES[0], "cnn_pulsar_log_odds")
        self.assertEqual(STACKER_FEATURES[-1], "survey_gbncc")

    def test_frozen_defining_code_is_unchanged(self):
        manifest = json.loads((REPO_ROOT / "outputs" / "exp012" / "frozen" / "manifest.json").read_text())
        self.assertEqual(code_hashes(), manifest["code_sha256"])


class InputTest(unittest.TestCase):
    def test_rollback_input_equals_hybrid_e2_reference_exactly(self):
        fvp, tvp = _arrays()
        np.testing.assert_array_equal(cnn_input(fvp, tvp, MODELS[ROLLBACK]["spec"]), e2_cnn_input(fvp, tvp))

    def test_deployed_input_shape_range_and_blank_rows(self):
        fvp, tvp = _arrays(1)
        x = cnn_input(fvp, tvp, MODELS[DEPLOYED]["spec"])
        self.assertEqual(x.shape, (1, 2, 32, 32))
        self.assertEqual(x.dtype, np.float32)
        self.assertTrue(np.all((x >= 0) & (x <= 1)))
        flat = np.full((32, 50), 2.0)
        x = cnn_input(flat, flat, MODELS[DEPLOYED]["spec"])
        np.testing.assert_allclose(x, 0.25, atol=1e-7)  # every row blank -> z = 0 -> 0.25

    def test_unseen_telescope_gets_no_score(self):
        fvp, tvp = _arrays()
        session = mock.Mock()
        out = score_payload({"FvP": fvp, "TvP": tvp, "meta": {"telescope": "FAST"}}, session, {}, MODELS[DEPLOYED]["spec"])
        self.assertFalse(out["available"])
        session.run.assert_not_called()


class ExportTest(unittest.TestCase):
    def test_extension_stacker_refuses_another_feature_order(self):
        export = _load("export_extension_model")
        frozen = {"features": list(reversed(STACKER_FEATURES)), "classes": ["known_pulsar", "rfi", "noise"]}
        with self.assertRaises(RuntimeError):
            export.extension_stacker(frozen)

    def test_refuses_to_overwrite(self):
        export = _load("export_extension_model")
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "expected_rows.json"
            existing.write_text("{}")
            with mock.patch.object(export, "PARITY_OUT", existing), mock.patch.object(export, "FrozenCandidate", side_effect=AssertionError("must not load")):
                self.assertEqual(export.main([]), 1)

    def test_fixtures_match_python_reference(self):
        if not all(p.exists() for p in LOCAL_FILES):
            self.skipTest("deployed model not built locally (python scripts/export_extension_model.py)")
        try:
            import onnxruntime  # noqa: F401
        except ImportError:
            self.skipTest("onnxruntime not installed (pip install -r requirements-extension.txt)")
        fixtures = _load("make_extension_model_fixtures")
        self.assertEqual(fixtures.OUTPUT.read_text(), fixtures.render(fixtures.build()), "run python scripts/make_extension_model_fixtures.py")


class DataUseTest(unittest.TestCase):
    def test_local_model_files_are_git_ignored(self):
        for path in [*LOCAL_FILES, REPO_ROOT / "outputs" / "exp016" / "parity" / "expected_rows.json"]:
            result = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=REPO_ROOT)
            self.assertEqual(result.returncode, 0, f"{path.relative_to(REPO_ROOT)} must be git-ignored (DATA_USE.md)")
        card = DEPLOYED_DIR / "model_card.json"
        self.assertNotEqual(subprocess.run(["git", "check-ignore", "-q", str(card)], cwd=REPO_ROOT).returncode, 0, "the model card is committed")

    def test_model_card_holds_no_candidate_data(self):
        text = (DEPLOYED_DIR / "model_card.json").read_text()
        card = json.loads(text)
        self.assertIn("not a probability", card["status"])
        self.assertIn("not independently validated", card["selection"].lower())
        self.assertNotIn("plot_id", text)
        self.assertNotRegex(text, r'"\d{7,9}"')
        self.assertNotIn("values", card.get("score_reference", {}))


if __name__ == "__main__":
    unittest.main()
