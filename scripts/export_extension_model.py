#!/usr/bin/env python3
"""Export the EXP-016-selected model for the browser extension (Milestone 5) and check parity.

Builds ``extension/models/hybrid_area_rownorm_v1/`` from the frozen EXP-012 candidate
``hybrid_area_rownorm_v1``, instance ``a0_f0`` (hash-checked by ``FrozenCandidate``).
Nothing is trained or refitted: the CNN weights and the stacker are the frozen ones.

Checks (all must pass, or nothing is written):

- **P1** the extension stacker file carries the frozen stacker's numbers unchanged, and
  its JSON arithmetic matches the frozen scorer's to 1e-12;
- **P2** ONNX Runtime matches PyTorch on the CNN logits of every local row;
- **P3** the full exported path (``src/extension_models.score_payload``: ONNX CNN, EXP-011
  features, JSON stacker) matches ``FrozenCandidate.score`` on every local row, and every
  GBT row is a GBNCC row (the extension codes the survey by telescope);
- **P4** the held-out rows (assignment 0, fold 0, never used to train, select or fit this
  pair) reproduce the EXP-015 test-fold scores.

Writes, refusing to overwrite:

- ``cnn_area_rownorm.onnx``, ``stacker.json``, ``score_reference.json``: fitted on or
  derived from PSC data, so **git-ignored and local only** (DATA_USE.md: no new
  PSC-derived material in the repository);
- ``model_card.json``: provenance, hashes and aggregate parity numbers (committed);
- ``outputs/exp016/parity/expected_rows.json``: per-row expected values for the
  browser-runtime parity check (``extension/tools/parity_real.mjs``); git-ignored.

    python scripts/export_extension_model.py [--dry-run]
"""

from __future__ import annotations

import argparse
import collections
import hashlib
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

from src.datasets.psc_folds import attach_identity, fold_vector, load_candidate_records, read_identity, sha256_file, write_exclusive  # noqa: E402
from src.exp012.frozen import FROZEN_ROOT, FrozenCandidate  # noqa: E402
from src.extension_models import CLASS_ORDER, FEATURE_VERSION, MODELS, STACKER_FEATURES, cnn_input, model_dir, score_payload  # noqa: E402
from src.hybrid_e2 import stacker_score  # noqa: E402

NAME = "hybrid_area_rownorm_v1"
MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
CACHE = REPO_ROOT / "data" / "psc" / "raw"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
EXP015_RUNNER = REPO_ROOT / "scripts" / "run_exp015.py"
PARITY_OUT = REPO_ROOT / "outputs" / "exp016" / "parity" / "expected_rows.json"
ASSIGNMENT, HELD_OUT_FOLD = 0, 0
MIN_UNITS_FOR_TEXT = 10
OPSET = 17
TOLERANCE = {"P1": 1e-12, "P2": 1e-4, "P3": 1e-4, "P4": 1e-4}


def load_script(name: str):
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def unit_of(rec: dict) -> tuple:
    """As scripts/make_score_reference.py: one unit per source, RFI night or noise observation."""
    if rec["category"] == "known_pulsar":
        return ("source", rec["source_id"])
    if rec["category"] == "rfi":
        return ("rfi_night", rec["survey"], rec["night"])
    return ("noise_obs", rec["obs"])


def extension_stacker(frozen: dict) -> dict:
    if list(frozen["features"]) != list(STACKER_FEATURES) or list(frozen["classes"]) != list(CLASS_ORDER):
        raise RuntimeError("frozen stacker feature or class order differs from the extension's")
    return {
        "scorer": NAME,
        "source_run": MODELS[NAME]["source_run"],
        "feature_version": FEATURE_VERSION,
        "features": list(STACKER_FEATURES),
        "classes": list(CLASS_ORDER),
        "scaler_mean": frozen["scaler_mean"],
        "scaler_scale": frozen["scaler_scale"],
        "coef": frozen["coef"],
        "intercept": frozen["intercept"],
        "C": frozen["C"],
        "fit_rows": frozen["fit_rows"],
        "fit_on": frozen["fit_on"],
        "frozen_from": f"outputs/exp012/frozen/artifacts/{NAME}/a0_f0/stacker.json",
        "score": "log P(known_pulsar) - log(P(rfi) + P(noise)) of softmax(coef @ ((x - mean) / scale) + intercept)",
        "survey_indicator": {"GBT": 1.0, "Arecibo": 0.0},
        "note": "Experimental priority score; not calibrated; not a probability.",
    }


def export_onnx(model: torch.nn.Module, size: int) -> bytes:
    buffer = io.BytesIO()
    torch.onnx.export(
        model,
        (torch.zeros(1, 2, size, size),),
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
    parser.add_argument("--dry-run", action="store_true", help="run every check; write nothing")
    args = parser.parse_args(argv)
    out_dir = model_dir(NAME)
    m = MODELS[NAME]
    targets = [out_dir / m["onnx"], out_dir / "stacker.json", out_dir / "score_reference.json", out_dir / "model_card.json", PARITY_OUT]
    if not args.dry_run and any(p.exists() for p in targets):
        print(f"Refusing to overwrite: {[str(p) for p in targets if p.exists()]}")
        return 1

    torch.set_num_threads(1)
    cand = FrozenCandidate(m["frozen_candidate"], m["frozen_instance"])
    spec = m["spec"]
    if cand.spec != spec:
        raise RuntimeError(f"frozen CNN spec {cand.spec} differs from the extension's {spec}")
    frozen_dir = FROZEN_ROOT / "artifacts" / m["frozen_candidate"] / m["frozen_instance"]

    # --- P1: stacker -------------------------------------------------------------------------
    stacker = extension_stacker(cand.stacker)
    copied = max(float(np.max(np.abs(np.array(stacker[k], dtype=float) - np.array(cand.stacker[k], dtype=float)))) for k in ("scaler_mean", "scaler_scale", "coef", "intercept"))
    records = load_candidate_records(MANIFEST, CACHE)
    attach_identity(records, read_identity(IDENTITY))
    n = len(records)
    print(f"{n} rows; loading payloads", flush=True)
    payloads = [json.loads((CACHE / f"{r['plot_id']}.json").read_text()) for r in records]
    surveys = [r["survey"] for r in records]
    arrays = [(np.asarray(p["FvP"], float), np.asarray(p["TvP"], float)) for p in payloads]
    X = cand.design_matrix(arrays, surveys)
    json_math = np.array([stacker_score(stacker, x) for x in X])
    frozen_math = cand.score(arrays, surveys)["pulsar_log_odds"]  # also recomputes the CNN from cnn.pt
    p1 = max(copied, float(np.max(np.abs(json_math - frozen_math))))
    print(f"P1 stacker copy and JSON arithmetic vs frozen scorer: max |diff| {p1:.2e}", flush=True)
    if p1 > TOLERANCE["P1"]:
        print("P1 failed; nothing written.")
        return 1

    # --- P2: ONNX vs PyTorch ------------------------------------------------------------------------
    onnx_bytes = export_onnx(cand.model, spec["size"])
    onnx.checker.check_model(onnx.load_from_string(onnx_bytes))
    session = onnxruntime.InferenceSession(onnx_bytes, providers=["CPUExecutionProvider"])
    tensors = np.concatenate([cnn_input(f, t, spec) for f, t in arrays])
    with torch.no_grad():
        torch_logits = cand.model(torch.from_numpy(tensors)).numpy().astype(np.float64)
    onnx_logits = session.run(["logits"], {"image": tensors})[0].astype(np.float64)
    p2 = float(np.max(np.abs(torch_logits - onnx_logits)))
    # This CNN's logits reach a few hundred (unbounded rownorm-trained head), so float32
    # rounding alone is ~3e-5 there: the check is relative to the logit's size.
    p2_rel = float(np.max(np.abs(torch_logits - onnx_logits) / np.maximum(1.0, np.abs(torch_logits))))
    print(f"P2 ONNX vs PyTorch logits, {n} rows: max |diff| {p2:.2e}, relative {p2_rel:.2e}, max |logit| {np.abs(torch_logits).max():.1f}", flush=True)
    if p2_rel > TOLERANCE["P2"]:
        print("P2 failed; nothing written.")
        return 1

    # --- P3: full exported path vs the frozen scorer --------------------------------------------------
    results = [score_payload(p, session, stacker, spec) for p in payloads]
    unscorable = sum(not r["available"] for r in results)
    mismatched = sum(1 for p, s in zip(payloads, surveys) if (p["meta"]["telescope"] == "GBT") != (s == "gbncc"))
    if unscorable or mismatched:
        print(f"P3 failed: {unscorable} unscorable rows, {mismatched} telescope/survey mismatches; nothing written.")
        return 1
    deployed = np.array([r["score"] for r in results])
    p3 = float(np.max(np.abs(deployed - frozen_math)))
    print(f"P3 exported path vs FrozenCandidate.score, {n} rows: max |diff| {p3:.2e}", flush=True)
    if p3 > TOLERANCE["P3"]:
        print("P3 failed; nothing written.")
        return 1

    # --- P4 and the held-out score reference ------------------------------------------------------------
    folds = json.loads(FOLDS.read_text())
    fold = fold_vector(folds, ASSIGNMENT, [r["plot_id"] for r in records])
    r15 = load_script("run_exp015")
    ctx_order = [r["plot_id"] for r in records]
    stored = {}
    # EXP-015's runner reconstructs this candidate's assignment-0 test scores from stored logits.
    thorough_ctx = r15.Ctx()
    if thorough_ctx.plot_ids != ctx_order:
        raise RuntimeError("row order differs from the EXP-015 context")
    exp011, baselines = load_script("run_exp011_feature_baselines"), load_script("run_exp009_baselines")
    _, test_scores, _ = r15.hybrid_scores(thorough_ctx, exp011, baselines, "area_rownorm", r15.features_matrix(thorough_ctx, "v1"), assignments=[ASSIGNMENT])
    units: dict[tuple, dict[tuple, list[float]]] = collections.defaultdict(lambda: collections.defaultdict(list))
    held = []
    for i, (rec, f) in enumerate(zip(records, fold)):
        if f != HELD_OUT_FOLD or rec["label_uncertain"]:
            continue
        held.append(i)
        stored[i] = float(test_scores[0, i])
        units[(rec["survey"], rec["category"])][unit_of(rec)].append(float(deployed[i]))
    p4 = max(abs(deployed[i] - stored[i]) for i in held)
    print(f"P4 held-out rows {len(held)}: exported path vs EXP-015 test-fold scores: max |diff| {p4:.2e}", flush=True)
    if p4 > TOLERANCE["P4"]:
        print("P4 failed; nothing written.")
        return 1

    stacker_text = json.dumps(stacker, indent=2) + "\n"
    reference = {
        "reference_version": "v1",
        "scorer": NAME,
        "source_run": m["source_run"],
        "held_out": f"assignment {ASSIGNMENT}, fold {HELD_OUT_FOLD} of data/psc/folds/folds_v1.json: never used to train, select or fit this model pair",
        "unit": "one value per known-pulsar source, RFI night or noise observation: the median score of its rows; label-uncertain rows excluded",
        "min_units_for_text": MIN_UNITS_FOR_TEXT,
        "onnx_sha256": hashlib.sha256(onnx_bytes).hexdigest(),
        "stacker_sha256": hashlib.sha256(stacker_text.encode()).hexdigest(),
        "caveat": "Reused EXP-009 data with limited RFI types and one noise night per survey. Shows how the score behaved on data this model did not train on; not a calibration and not evidence about new PSC data.",
        "surveys": {},
    }
    for (survey, category), groups in sorted(units.items()):
        values = sorted(round(float(np.median(v)), 3) for v in groups.values())
        reference["surveys"].setdefault(survey, {})[category] = {"units": len(values), "rows": sum(len(v) for v in groups.values()), "values": values}
    reference_text = json.dumps(reference, indent=2, sort_keys=True) + "\n"

    config = cand.config
    card = {
        "scorer": NAME,
        "status": "Experimental decision support. Score is an uncalibrated priority score (pulsar log-odds), not a probability.",
        "selection": "EXP-016 (experiments/exp016_model_selection.md): exploratory selection among the four frozen EXP-012 candidates from existing EXP-013 to EXP-015 evidence only. Not independently validated: EXP-012 could not collect new data. Replaces hybrid_E2, which is kept as the rollback model.",
        "frozen_candidate": {"name": m["frozen_candidate"], "instance": m["frozen_instance"], "manifest_sha256": sha256_file(FROZEN_ROOT / "manifest.json"),
                             "files_sha256": {p.name: sha256_file(p) for p in sorted(frozen_dir.iterdir())}},
        "cnn": {
            "architecture": f"{config['cnn']['arch']} (src/exp015/models.py), EXP-015 config area_rownorm, no augmentation",
            "source_checkpoint": config["cnn"]["source_checkpoint"],
            "source_checkpoint_sha256": config["cnn"]["source_sha256"],
            "training": config["cnn"]["training"],
            "parameters": int(sum(p.numel() for p in cand.model.parameters())),
            "input": "per array (FvP, TvP): robust per-row normalization (x - median) / (1.4826 MAD), std fallback, blank rows set to z = 0, clipped to [-4, 12] and mapped to [0, 1]; then exact area resampling to 32x32; no min-max; float32, shape (1, 2, 32, 32), channel 0 = FvP (src/exp015/preprocess.py, spec area32_rownorm)",
            "output": "logits over [known_pulsar, rfi, noise]",
            "onnx_file": m["onnx"],
            "onnx_opset": OPSET,
            "onnx_sha256": reference["onnx_sha256"],
            "onnx_bytes": len(onnx_bytes),
        },
        "stacker": {"file": "stacker.json", "sha256": reference["stacker_sha256"], "fit_on": stacker["fit_on"], "fit_rows": stacker["fit_rows"], "features": list(STACKER_FEATURES)},
        "score_reference": {"file": "score_reference.json", "sha256": hashlib.sha256(reference_text.encode()).hexdigest(), "held_out_rows": len(held)},
        "held_out_boundaries": "Folds 2-4 trained the CNN; fold 1 chose its epoch and fit the stacker; fold 0 is the pair's untouched test fold (assignment 0 of data/psc/folds/folds_v1.json), the same fold as hybrid_E2's.",
        "local_only": "The ONNX file, stacker.json and score_reference.json are fitted on or derived from PSC data and are not committed (DATA_USE.md). Rebuild them with scripts/export_extension_model.py; the extension checks their sha256 before loading.",
        "data_sha256": {"manifest": sha256_file(MANIFEST), "identity": sha256_file(IDENTITY), "folds": sha256_file(FOLDS)},
        "parity": {
            "P1_stacker_copy_and_json_math_vs_frozen_max_abs": p1,
            "P2_onnx_vs_pytorch_logits_max_abs": p2,
            "P2_onnx_vs_pytorch_logits_max_relative": p2_rel,
            "P2_max_abs_logit": float(np.abs(torch_logits).max()),
            "P2_rows": n,
            "P3_exported_path_vs_frozen_score_max_abs": p3,
            "P3_rows": n,
            "P4_held_out_vs_exp015_test_scores_max_abs": p4,
            "P4_rows": len(held),
        },
        "versions": {"python": platform.python_version(), "torch": torch.__version__, "onnx": onnx.__version__, "onnxruntime": onnxruntime.__version__, "sklearn": sklearn.__version__, "numpy": np.__version__},
    }
    if args.dry_run:
        print(json.dumps(card["parity"], indent=2))
        print("Dry run: all checks passed; nothing written.")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / m["onnx"], "xb") as f:
        f.write(onnx_bytes)
    write_exclusive(out_dir / "stacker.json", stacker_text)
    write_exclusive(out_dir / "score_reference.json", reference_text)
    write_exclusive(out_dir / "model_card.json", json.dumps(card, indent=2) + "\n")
    expected = {
        "model": NAME, "onnx_sha256": reference["onnx_sha256"], "stacker_sha256": reference["stacker_sha256"],
        "note": "Per-row expected values from the Python reference; PSC-derived, local only (git-ignored).",
        "rows": [{"plot_id": records[i]["plot_id"], "cnn_logits": results[i]["cnn_logits"].tolist(), "score": results[i]["score"]} for i in range(n)],
    }
    PARITY_OUT.parent.mkdir(parents=True, exist_ok=True)
    gitignore = PARITY_OUT.parent.parent / ".gitignore"
    if not gitignore.exists():
        write_exclusive(gitignore, "# PSC-derived per-row values: keep local (DATA_USE.md).\nparity/\n")
    write_exclusive(PARITY_OUT, json.dumps(expected) + "\n")
    print(f"Wrote {out_dir.relative_to(REPO_ROOT)} and {PARITY_OUT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
