#!/usr/bin/env python3
"""Held-out score reference for interpreting hybrid_E2 in the extension (Milestone 3).

The deployed pair (run E2_a0_f0_s42) never saw fold 0 of assignment 0: folds 2-4
trained its CNN, and fold 1 chose its epoch and fit its stacker. This scores exactly
those held-out rows with the committed artifacts (``src/hybrid_e2.py``: ONNX CNN plus
stacker). It then reduces them to one value per unit, as in EXP-009: the median score
of each source, RFI night or noise observation. Label-uncertain rows are excluded.

Writes ``extension/src/core/score_reference_v1.json``: sorted unit values per survey
and class, with no plot IDs, source names or nights. ``--check`` compares against
the committed file instead. Needs the local PSC cache.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_folds import attach_identity, fold_vector, load_candidate_records, read_identity
from src.hybrid_e2 import score_payload

MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
CACHE = REPO_ROOT / "data" / "psc" / "raw"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
MODEL_DIR = REPO_ROOT / "extension" / "models" / "hybrid_e2"
EXP011_ROWS = REPO_ROOT / "outputs" / "exp011" / "main" / "rows" / "features_and_scores.csv"
OUTPUT = REPO_ROOT / "extension" / "src" / "core" / "score_reference_v1.json"
ASSIGNMENT, HELD_OUT_FOLD = 0, 0
MIN_UNITS_FOR_TEXT = 10


def unit_of(rec: dict) -> tuple:
    if rec["category"] == "known_pulsar":
        return ("source", rec["source_id"])
    if rec["category"] == "rfi":
        return ("rfi_night", rec["survey"], rec["night"])
    return ("noise_obs", rec["obs"])


def build() -> tuple[dict, dict]:
    stacker = json.loads((MODEL_DIR / "stacker.json").read_text())
    if stacker["source_run"] != "E2_a0_f0_s42":
        raise RuntimeError("reference is defined for run E2_a0_f0_s42 only")
    onnx_bytes = (MODEL_DIR / "cnn_e2.onnx").read_bytes()
    session = onnxruntime.InferenceSession(onnx_bytes, providers=["CPUExecutionProvider"])
    records = load_candidate_records(MANIFEST, CACHE)
    attach_identity(records, read_identity(IDENTITY))
    folds = json.loads(FOLDS.read_text())
    fold = fold_vector(folds, ASSIGNMENT, [r["plot_id"] for r in records])

    scores: dict[str, float] = {}
    units: dict[tuple, dict[tuple, list[float]]] = collections.defaultdict(lambda: collections.defaultdict(list))
    for rec, f in zip(records, fold):
        if f != HELD_OUT_FOLD or rec["label_uncertain"]:
            continue
        payload = json.loads((CACHE / f"{rec['plot_id']}.json").read_text())
        result = score_payload(payload, session, stacker)
        if not result["available"]:
            raise RuntimeError("held-out row unexpectedly unscorable")
        scores[rec["plot_id"]] = result["score"]
        units[(rec["survey"], rec["category"])][unit_of(rec)].append(result["score"])

    reference = {
        "reference_version": "v1",
        "scorer": "hybrid_E2",
        "source_run": stacker["source_run"],
        "held_out": f"assignment {ASSIGNMENT}, fold {HELD_OUT_FOLD} of data/psc/folds/folds_v1.json: never used to train, select or fit this model pair",
        "unit": "one value per known-pulsar source, RFI night or noise observation: the median score of its rows; label-uncertain rows excluded",
        "min_units_for_text": MIN_UNITS_FOR_TEXT,
        "onnx_sha256": hashlib.sha256(onnx_bytes).hexdigest(),
        "stacker_sha256": hashlib.sha256((MODEL_DIR / "stacker.json").read_bytes()).hexdigest(),
        "caveat": "Reused EXP-009 data with limited RFI types and one noise night per survey. Shows how the score behaved on data this model did not train on; not a calibration and not evidence about new PSC data.",
        "surveys": {},
    }
    for (survey, category), groups in sorted(units.items()):
        values = sorted(round(float(np.median(v)), 3) for v in groups.values())
        reference["surveys"].setdefault(survey, {})[category] = {"units": len(values), "rows": sum(len(v) for v in groups.values()), "values": values}
    return reference, scores


def render(reference: dict) -> str:
    return json.dumps(reference, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    reference, scores = build()
    if EXP011_ROWS.is_file():
        with open(EXP011_ROWS, newline="") as f:
            stored = {row["plot_id"]: float(row["hybrid_E2_a0"]) for row in csv.DictReader(f)}
        worst = max(abs(scores[p] - stored[p]) for p in scores)
        print(f"held-out rows {len(scores)}; deployed scores vs EXP-011 stored: max |diff| {worst:.2e}")
        if worst > 1e-3:
            print("Scores disagree with EXP-011; not written.")
            return 1
    text = render(reference)
    if args.check:
        same = OUTPUT.read_text() == text
        print("score reference is up to date" if same else "score reference differs; rerun without --check")
        return 0 if same else 1
    OUTPUT.write_text(text)
    for survey, classes in reference["surveys"].items():
        print(survey, {c: (v["units"], v["values"][0], v["values"][-1]) for c, v in classes.items()})
    print(f"Wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
