"""The extension's copy of the EXP-018 model: its files are committed, fixtures match Python."""

import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MODEL = REPO_ROOT / "extension" / "models" / "hybrid_dm_v2"
FILES = [MODEL / n for n in ("cnn_ensemble.onnx", "stacker.json", "score_reference.json")]


class RetrainedModelExportTest(unittest.TestCase):
    def test_model_files_ship_and_per_plot_values_do_not(self):
        ignored = lambda p: subprocess.run(["git", "check-ignore", "-q", str(p)], cwd=REPO_ROOT).returncode == 0  # noqa: E731
        for path in [*FILES, MODEL / "model_card.json"]:
            self.assertTrue(path.exists(), path.name)
            self.assertFalse(ignored(path), f"{path.name} must ship with the extension")
        self.assertTrue(ignored(REPO_ROOT / "data/processed/exp018/extension_expected.json"))

    def test_fixtures_match_python(self):
        if importlib.util.find_spec("onnxruntime") is None:
            self.skipTest("onnxruntime not installed (pip install -r requirements-extension.txt)")
        run = subprocess.run([sys.executable, "scripts/export_retrained_model.py", "--fixtures"], cwd=REPO_ROOT, capture_output=True, text=True, env=os.environ)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr[-1500:])


if __name__ == "__main__":
    unittest.main()
