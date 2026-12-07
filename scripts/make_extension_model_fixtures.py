#!/usr/bin/env python3
"""Synthetic fixtures pinning the extension's hybrid_area_rownorm_v1 path to Python (Milestone 5).

For each synthetic payload in ``extension/tests/fixtures/features_v1.json`` (no PSC
data), plus two edge cases added here, records what ``src/extension_models.py``
computes with the locally built artifacts in ``extension/models/hybrid_area_rownorm_v1/``:
the CNN input tensor, CNN logits (ONNX Runtime), CNN log-odds, stacker input and logits,
and the final score. One payload from an unseen telescope must get no score.

Edge cases added here:
- ``zero_mad_rows``: rows that are constant except one spike, so the median absolute
  deviation is 0 and robust normalization falls back to the row's standard deviation;
- ``blank_and_spiky_tvp``: blank time rows mixed with zero-MAD rows.

The fixture holds synthetic inputs and the model's outputs on them, no PSC data and no
parameters. Writes ``extension/tests/fixtures/hybrid_area_rownorm_v1.json``; ``--check``
compares instead.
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

from src.extension_models import MODELS, model_dir, score_payload  # noqa: E402

NAME = "hybrid_area_rownorm_v1"
FEATURE_FIXTURES = REPO_ROOT / "extension" / "tests" / "fixtures" / "features_v1.json"
OUTPUT = REPO_ROOT / "extension" / "tests" / "fixtures" / f"{NAME}.json"
SEED = 20261207


def edge_cases() -> list[dict]:
    rng = np.random.default_rng(SEED)
    meta = {"telescope": "GBT", "lowfreq": 300.0, "highfreq": 400.0, "period": 0.5, "bestdm": 30.0, "lowdm": 0.0, "highdm": 100.0, "MJD": 57000.5, "sigma": 8.0}

    def spiky(rows, bins, blank_every=0):
        a = np.zeros((rows, bins))
        for i in range(rows):
            if blank_every and i % blank_every == 1:
                continue  # blank row (constant)
            a[i, :] = 2.0
            a[i, (7 + 3 * i) % bins] = 2.0 + 5.0 * (1 + rng.random())
        return np.round(a, 4)

    fvp = np.round(rng.normal(size=(40, 50)) + np.r_[np.zeros(20), 4 * np.ones(3), np.zeros(27)], 4)
    return [
        {"name": "zero_mad_rows", "payload": {"FvP": spiky(32, 50).tolist(), "TvP": spiky(20, 50).tolist(), "DMc": list(np.round(np.linspace(1, 2, 21), 4)), "meta": dict(meta)}},
        {"name": "blank_and_spiky_tvp", "payload": {"FvP": fvp.tolist(), "TvP": spiky(24, 50, blank_every=3).tolist(), "DMc": list(np.round(np.linspace(2, 1, 21), 4)), "meta": dict(meta, telescope="Arecibo")}},
    ]


def build() -> dict:
    m = MODELS[NAME]
    directory = model_dir(NAME)
    onnx_bytes = (directory / m["onnx"]).read_bytes()
    stacker = json.loads((directory / "stacker.json").read_text())
    session = onnxruntime.InferenceSession(onnx_bytes, providers=["CPUExecutionProvider"])
    cases = json.loads(FEATURE_FIXTURES.read_text())["cases"]
    unseen = dict(cases[0], name="unseen_telescope")
    unseen["payload"] = dict(cases[0]["payload"], meta=dict(cases[0]["payload"]["meta"], telescope="FAST"))
    out = []
    extra = edge_cases()
    for case in [*cases, *extra, unseen]:
        result = score_payload(case["payload"], session, stacker, m["spec"])
        entry = {"name": case["name"], "available": result["available"]}
        if case in extra:
            entry["payload"] = case["payload"]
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
        "generator": "scripts/make_extension_model_fixtures.py",
        "model": NAME,
        "payloads_from": "extension/tests/fixtures/features_v1.json (synthetic) and the edge cases embedded here",
        "onnx_sha256": hashlib.sha256(onnx_bytes).hexdigest(),
        "stacker_sha256": hashlib.sha256((directory / "stacker.json").read_bytes()).hexdigest(),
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
        print("model fixtures are up to date" if same else "model fixtures differ; rerun without --check")
        return 0 if same else 1
    OUTPUT.write_text(text)
    print(f"Wrote {OUTPUT} ({len(text) / 1e3:.0f} kB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
