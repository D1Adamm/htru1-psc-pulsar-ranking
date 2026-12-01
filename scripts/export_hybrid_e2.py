#!/usr/bin/env python3
"""Export the deployed hybrid_E2 pair (extension Milestone 2) and check parity.

Follows the plan in ``extension/MILESTONE2.md``:

1. Load the E2 checkpoint of run ``E2_a0_f0_s42`` (sha256 checked against its metadata).
2. Refit that run's stacker exactly as EXP-011 did, and require it to reproduce the
   stored EXP-011 ``hybrid_E2`` scores on the run's test rows (P1).
3. Export the CNN to ONNX, and require ONNX Runtime to match PyTorch on every local
   row (P2).
4. Score the run's test rows end to end through the exported artifacts, and require
   agreement with EXP-011 (P3).
5. Write ``extension/models/hybrid_e2/``: ``cnn_e2.onnx``, ``stacker.json`` and
   ``model_card.json``. The model card holds provenance and aggregate parity numbers
   only, with no candidate data.

Reads EXP-009 runs and the local EXP-011 per-row file; writes nothing else. Refuses
to overwrite existing artifacts.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import platform
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import onnx
import onnxruntime
import sklearn
import torch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_folds import attach_identity, load_candidate_records, read_identity, sha256_file, write_exclusive
from src.hybrid_e2 import CLASS_ORDER, STACKER_FEATURES, cnn_input, pulsar_log_odds, stacker_score
from src.models.three_class_head import CLASS_NAMES, ThreeClassCNN
from src.psc_features import ALL_FEATURES, FEATURE_VERSION, IMAGE_FEATURES

RUN_ID = "E2_a0_f0_s42"
RUN_DIR = REPO_ROOT / "outputs" / "exp009" / "runs" / RUN_ID
MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
CACHE = REPO_ROOT / "data" / "psc" / "raw"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
EXP011_ROWS = REPO_ROOT / "outputs" / "exp011" / "main" / "rows" / "features_and_scores.csv"
OUT_DIR = REPO_ROOT / "extension" / "models" / "hybrid_e2"
OPSET = 17
TOLERANCE = {"P1": 1e-5, "P2": 1e-4, "P3": 1e-3}


def load_script(name: str):
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def stacker_json(scaler, model, rows: int) -> dict:
    if list(model.classes_) != [0, 1, 2]:
        raise RuntimeError(f"unexpected class order {model.classes_}")
    return {
        "scorer": "hybrid_E2",
        "source_run": RUN_ID,
        "feature_version": FEATURE_VERSION,
        "features": list(STACKER_FEATURES),
        "classes": list(CLASS_ORDER),
        "scaler_mean": scaler.mean_.tolist(),
        "scaler_scale": scaler.scale_.tolist(),
        "coef": model.coef_.tolist(),
        "intercept": model.intercept_.tolist(),
        "C": float(model.C),
        "fit_rows": rows,
        "score": "log P(known_pulsar) - log(P(rfi) + P(noise)) of softmax(coef @ ((x - mean) / scale) + intercept)",
        "survey_indicator": {"GBT": 1.0, "Arecibo": 0.0},
        "note": "Experimental priority score; not calibrated; not a probability.",
    }


def export_onnx(model: torch.nn.Module) -> bytes:
    buffer = io.BytesIO()
    torch.onnx.export(
        model,
        (torch.zeros(1, 2, 32, 32),),
        buffer,
        input_names=["image"],
        output_names=["logits"],
        dynamic_axes={"image": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=OPSET,
        dynamo=False,
    )
    return buffer.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="Run all checks; write nothing")
    args = parser.parse_args(argv)
    if not args.dry_run and OUT_DIR.exists() and any(OUT_DIR.iterdir()):
        print(f"Refusing to overwrite {OUT_DIR}.")
        return 1

    exp011 = load_script("run_exp011_feature_baselines")
    evaluation = load_script("evaluate_exp009")
    baselines = load_script("run_exp009_baselines")

    metadata = json.loads((RUN_DIR / "metadata.json").read_text())
    checkpoint_sha = sha256_file(RUN_DIR / "best.pt")
    if checkpoint_sha != metadata["checkpoint_sha256"] or metadata["arm"] != "E2":
        raise RuntimeError("checkpoint does not match the run's metadata")

    records = load_candidate_records(MANIFEST, CACHE)
    attach_identity(records, read_identity(IDENTITY))
    folds = json.loads(FOLDS.read_text())
    runs, missing = evaluation.read_run_scores([RUN_ID], records, folds)
    if missing:
        raise RuntimeError(f"missing run {RUN_ID}")
    run = runs[RUN_ID]
    labels = np.array([CLASS_NAMES.index(r["category"]) for r in records])
    uncertain = np.array([r["label_uncertain"] for r in records])
    index = {r["plot_id"]: i for i, r in enumerate(records)}
    print(f"{len(records)} rows; computing features", flush=True)
    features = exp011.compute_features(records, CACHE)
    image = features[:, [ALL_FEATURES.index(f) for f in IMAGE_FEATURES]]
    survey = np.array([[r["survey"] == "gbncc"] for r in records], dtype=float)

    # --- Stacker, exactly as EXP-011 hybrid_models() -------------------------------
    val = np.array(sorted(index[p] for p in run["val"]))
    test = np.array(sorted(index[p] for p in run["test"]))
    fit = val[~uncertain[val]]
    cnn_stored = np.zeros(len(records))
    cnn_stored[val] = [run["val"][records[i]["plot_id"]] for i in val]
    cnn_stored[test] = [run["test"][records[i]["plot_id"]] for i in test]
    X = np.c_[cnn_stored, image, survey]
    scaler, model = exp011.fit_logistic(X[fit], labels[fit], baselines.balanced_weights(fit, records, labels), 1.0)
    stacker = stacker_json(scaler, model, int(len(fit)))
    refit = exp011.logistic_scores(scaler, model, X[test])
    numpy_scores = np.array([stacker_score(stacker, X[i]) for i in test])

    with open(EXP011_ROWS, newline="") as f:
        stored = {row["plot_id"]: float(row["hybrid_E2_a0"]) for row in csv.DictReader(f)}
    expected = np.array([stored[records[i]["plot_id"]] for i in test])
    p1 = float(np.abs(refit - expected).max())
    p1_numpy = float(np.abs(numpy_scores - refit).max())
    print(f"P1 refit stacker vs EXP-011: max |diff| {p1:.2e}; JSON-math vs sklearn {p1_numpy:.2e}", flush=True)
    if p1 > TOLERANCE["P1"] or p1_numpy > 1e-9:
        print("P1 failed; nothing written.")
        return 1

    # --- CNN to ONNX ------------------------------------------------------------------
    cnn = ThreeClassCNN()
    cnn.load_state_dict(torch.load(RUN_DIR / "best.pt", map_location="cpu", weights_only=True)["model_state_dict"])
    cnn.eval()
    onnx_bytes = export_onnx(cnn)
    onnx.checker.check_model(onnx.load_from_string(onnx_bytes))
    session = onnxruntime.InferenceSession(onnx_bytes, providers=["CPUExecutionProvider"])

    print("P2 scoring all rows with PyTorch and ONNX Runtime", flush=True)
    tensors = []
    for rec in records:
        payload = json.loads((CACHE / f"{rec['plot_id']}.json").read_text())
        tensors.append(cnn_input(payload["FvP"], payload["TvP"])[0])
    tensors = np.stack(tensors)
    with torch.no_grad():
        torch_logits = cnn(torch.from_numpy(tensors)).numpy().astype(np.float64)
    onnx_logits = session.run(["logits"], {"image": tensors})[0].astype(np.float64)
    p2 = float(np.abs(torch_logits - onnx_logits).max())
    stored_logit_check = float(np.abs(pulsar_log_odds(torch_logits[test]) - cnn_stored[test]).max())
    print(f"P2 ONNX vs PyTorch logits: max |diff| {p2:.2e}; PyTorch log-odds vs stored EXP-009 test scores {stored_logit_check:.2e}", flush=True)
    if p2 > TOLERANCE["P2"]:
        print("P2 failed; nothing written.")
        return 1

    # --- End to end through the exported artifacts ------------------------------------------
    x_deployed = np.c_[pulsar_log_odds(onnx_logits), image, survey]
    deployed = np.array([stacker_score(stacker, x_deployed[i]) for i in test])
    p3 = float(np.abs(deployed - expected).max())
    print(f"P3 deployed scores vs EXP-011 on the run's test rows: max |diff| {p3:.2e}", flush=True)
    if p3 > TOLERANCE["P3"]:
        print("P3 failed; nothing written.")
        return 1

    model_card = {
        "scorer": "hybrid_E2",
        "status": "Experimental decision support. Score is an uncalibrated priority score (pulsar log-odds), not a probability.",
        "selection": "EXP-011 pre-specified v0 rule chose hybrid_E2; the deployed pair is run E2_a0_f0_s42, chosen by position (first in the EXP-009 plan), not by performance.",
        "cnn": {
            "architecture": "ThreeClassCNN (src/models/three_class_head.py), random initialization (E2)",
            "source_checkpoint": f"outputs/exp009/runs/{RUN_ID}/best.pt",
            "source_checkpoint_sha256": checkpoint_sha,
            "training": {k: metadata[k] for k in ("recipe", "best_epoch", "best_val_accuracy", "split_sizes", "model_seed")},
            "trained_at_commit": metadata["git"]["commit"],
            "input": "arrays_to_tensor: bilinear resize (align_corners=False, no antialias) of FvP and TvP to 32x32, per-channel min-max, float32, shape (1, 2, 32, 32), channel 0 = FvP",
            "output": "logits over [known_pulsar, rfi, noise]",
            "onnx_file": "cnn_e2.onnx",
            "onnx_opset": OPSET,
            "onnx_sha256": __import__("hashlib").sha256(onnx_bytes).hexdigest(),
        },
        "stacker": {"file": "stacker.json", "fit_on": "non-uncertain rows of validation fold 1 (assignment 0)", "fit_rows": int(len(fit))},
        "held_out_boundaries": "Folds 2-4 trained the CNN; fold 1 chose its epoch and fit the stacker; fold 0 is the pair's untouched test fold (assignment 0 of data/psc/folds/folds_v1.json).",
        "data_sha256": {"manifest": sha256_file(MANIFEST), "identity": sha256_file(IDENTITY), "folds": sha256_file(FOLDS)},
        "parity": {
            "P1_refit_stacker_vs_exp011_max_abs": p1,
            "P1_json_math_vs_sklearn_max_abs": p1_numpy,
            "P2_onnx_vs_pytorch_logits_max_abs": p2,
            "P2_rows": int(len(records)),
            "P3_deployed_vs_exp011_score_max_abs": p3,
            "P3_rows": int(len(test)),
            "pytorch_log_odds_vs_stored_exp009_max_abs": stored_logit_check,
        },
        "versions": {"python": platform.python_version(), "torch": torch.__version__, "onnx": onnx.__version__, "onnxruntime": onnxruntime.__version__, "sklearn": sklearn.__version__, "numpy": np.__version__},
    }
    if args.dry_run:
        print(json.dumps(model_card["parity"], indent=2))
        print("Dry run: all checks passed; nothing written.")
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_DIR / "cnn_e2.onnx", "xb") as f:
        f.write(onnx_bytes)
    write_exclusive(OUT_DIR / "stacker.json", json.dumps(stacker, indent=2) + "\n")
    write_exclusive(OUT_DIR / "model_card.json", json.dumps(model_card, indent=2) + "\n")
    print(f"Wrote {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
