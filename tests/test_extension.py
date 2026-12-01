"""Keep the browser extension pinned to the Python feature code.

- The committed synthetic fixtures must equal what ``src/psc_features.py`` produces now.
- The committed training reference must equal what the committed reports produce
  (skipped without the local PSC cache, which supplies band min/max).
- The JavaScript test suite (``node --test``) must pass (skipped without Node).
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
EXTENSION = REPO_ROOT / "extension"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ExtensionSyncTest(unittest.TestCase):
    def test_fixtures_match_python_features(self):
        fixtures = _load("make_extension_fixtures")
        self.assertEqual(
            fixtures.OUTPUT.read_text(),
            fixtures.render(fixtures.build()),
            "extension fixtures are stale: run python scripts/make_extension_fixtures.py",
        )

    def test_reference_matches_committed_reports(self):
        reference = _load("make_extension_reference")
        if not reference.CACHE.is_dir():
            self.skipTest("local PSC cache not present")
        self.assertEqual(
            reference.OUTPUT.read_text(),
            reference.render(reference.build()),
            "extension reference is stale: run python scripts/make_extension_reference.py",
        )

    def test_hybrid_fixtures_match_python_reference(self):
        try:
            import onnxruntime  # noqa: F401
        except ImportError:
            self.skipTest("onnxruntime not installed (pip install -r requirements-extension.txt)")
        fixtures = _load("make_hybrid_e2_fixtures")
        self.assertEqual(
            fixtures.OUTPUT.read_text(),
            fixtures.render(fixtures.build()),
            "hybrid_E2 fixtures are stale: run python scripts/make_hybrid_e2_fixtures.py",
        )

    def test_score_reference_matches_held_out_fold(self):
        try:
            import onnxruntime  # noqa: F401
        except ImportError:
            self.skipTest("onnxruntime not installed (pip install -r requirements-extension.txt)")
        reference = _load("make_score_reference")
        if not reference.CACHE.is_dir():
            self.skipTest("local PSC cache not present")
        built, _ = reference.build()
        self.assertEqual(
            reference.OUTPUT.read_text(),
            reference.render(built),
            "score reference is stale: run python scripts/make_score_reference.py",
        )

    def test_fixtures_hold_no_psc_plot_ids(self):
        text = (EXTENSION / "tests" / "fixtures" / "features_v1.json").read_text()
        self.assertIn("Synthetic data only", text)
        self.assertNotIn("input_file", text)

    def test_javascript_suite_passes(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node not installed")
        result = subprocess.run(
            [node, "--test", "tests/*.test.mjs"], cwd=EXTENSION, capture_output=True, text=True, timeout=120
        )
        self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
