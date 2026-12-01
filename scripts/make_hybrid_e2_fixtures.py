#!/usr/bin/env python3
"""Synthetic fixtures pinning the extension's hybrid_E2 path to the Python reference.

For each synthetic payload in ``extension/tests/fixtures/features_v1.json`` (no PSC
data), records what ``src/hybrid_e2.py`` computes with the committed artifacts in
``extension/models/hybrid_e2/``: the CNN input tensor, CNN logits (ONNX Runtime),
CNN log-odds, stacker input and logits, and the final score. Also includes one
payload from an unseen telescope, which must get no score.

Writes ``extension/tests/fixtures/hybrid_e2_v1.json``; ``--check`` compares instead.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.hybrid_e2 import score_payload

FEATURE_FIXTURES = REPO_ROOT / "extension" / "tests" / "fixtures" / "features_v1.json"
MODEL_DIR = REPO_ROOT / "extension" / "models" / "hybrid_e2"
OUTPUT = REPO_ROOT / "extension" / "tests" / "fixtures" / "hybrid_e2_v1.json"


def build() -> dict:
    onnx_bytes = (MODEL_DIR / "cnn_e2.onnx").read_bytes()
    stacker = json.loads((MODEL_DIR / "stacker.json").read_text())
    session = onnxruntime.InferenceSession(onnx_bytes, providers=["CPUExecutionProvider"])
    cases = json.loads(FEATURE_FIXTURES.read_text())["cases"]
    unseen = dict(cases[0], name="unseen_telescope")
    unseen["payload"] = dict(cases[0]["payload"], meta=dict(cases[0]["payload"]["meta"], telescope="FAST"))
    out = []
    for case in [*cases, unseen]:
        result = score_payload(case["payload"], session, stacker)
        entry = {"name": case["name"], "available": result["available"]}
        if result["available"]:
            entry.update(
                tensor=[round(float(v), 9) for v in result["tensor"].ravel()],
                cnn_logits=result["cnn_logits"].tolist(),
                cnn_pulsar_log_odds=result["cnn_pulsar_log_odds"],
                stacker_input=result["stacker_input"].tolist(),
                stacker_logits=result["stacker_logits"].tolist(),
                score=result["score"],
            )
        out.append(entry)
    return {
        "generator": "scripts/make_hybrid_e2_fixtures.py",
        "payloads_from": "extension/tests/fixtures/features_v1.json (synthetic)",
        "onnx_sha256": hashlib.sha256(onnx_bytes).hexdigest(),
        "stacker_sha256": hashlib.sha256((MODEL_DIR / "stacker.json").read_bytes()).hexdigest(),
        "onnxruntime": onnxruntime.__version__,
        "cases": out,
    }


def render(fixtures: dict) -> str:
    return json.dumps(fixtures, separators=(",", ":"), sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render(build())
    if args.check:
        same = OUTPUT.read_text() == text
        print("hybrid fixtures are up to date" if same else "hybrid fixtures differ; rerun without --check")
        return 0 if same else 1
    OUTPUT.write_text(text)
    print(f"Wrote {OUTPUT} ({len(text) / 1e3:.0f} kB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
