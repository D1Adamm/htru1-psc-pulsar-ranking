#!/usr/bin/env python3
"""Export the EXP-018 retrained model (``B_dm``, corrected labels) for the browser extension.

Nothing is trained or refitted. The five CNNs and the stacker are those of
``data/processed/exp018/final_corrected.pkl``. Checks, before anything is written:

- P1 the JSON stacker's arithmetic matches ``src/exp018/model.predict`` on every plot;
- P2 ONNX Runtime matches PyTorch on the logits of every CNN and plot;
- P3 the exported path (ONNX, JSON stacker) matches ``predict`` on every plot.

"Every plot" is the 2,746 labelled and the 592 fresh ones. Writes to
``extension/models/hybrid_dm_v2/`` (the ONNX, stacker and score reference are fitted on or
derived from PSC data, so they are git-ignored; the model card is committed), the synthetic
fixtures the JavaScript is tested against, and local per-plot expected values for
``extension/tools/parity_real.mjs``. Refuses to overwrite.

    PSC_ROOT=<checkout with the local data> python scripts/export_retrained_model.py
    python scripts/export_retrained_model.py --fixtures   # only compare the fixtures
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import pickle
import sys
from pathlib import Path

os.environ.setdefault("EXP018_LABELS", "corrected")
import numpy as np  # noqa: E402
import onnxruntime  # noqa: E402
import torch  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO_ROOT), str(REPO_ROOT / "scripts")]

import run_exp018 as R  # noqa: E402
from src.exp018 import model as M  # noqa: E402
from src.hybrid_e2 import stacker_score  # noqa: E402
from src.psc_features import FEATURE_VERSION  # noqa: E402

NAME = "hybrid_dm_v2"
SOURCE_RUN = "exp018_final_corrected"
DIR = REPO_ROOT / "extension" / "models" / NAME
FIXTURE_DIR = REPO_ROOT / "extension" / "tests" / "fixtures"
FIXTURES = FIXTURE_DIR / f"{NAME}.json"
PARITY = R.OUT / "extension_expected.json"
META_DEFAULTS = {"lowdm": 0.0, "highdm": 100.0}  # the older synthetic payloads give no DM range
FEATURES = ("cnn_pulsar_log_odds", *M.FEATURES)
TOLERANCE = {"P1": 1e-9, "P2": 1e-4, "P3": 1e-4}


class Ensemble(torch.nn.Module):
    """All CNNs on one input: logits of shape (batch, networks, 3)."""

    def __init__(self, nets):
        super().__init__()
        self.nets = torch.nn.ModuleList(nets)

    def forward(self, image):
        return torch.stack([net(image) for net in self.nets], dim=1)


def ensemble_log_odds(logits: np.ndarray) -> np.ndarray:
    return np.mean([np.clip(M.log_odds(logits[:, k]), -M.CNN_CLIP, M.CNN_CLIP) for k in range(logits.shape[1])], axis=0)


def build_stacker(fitted: dict) -> dict:
    scaler, lr = fitted["linear"]["B_dm"]
    if list(lr.classes_) != [0, 1, 2]:
        raise RuntimeError("unexpected class order")
    return {
        "scorer": NAME, "source_run": SOURCE_RUN, "feature_version": FEATURE_VERSION,
        "features": list(FEATURES), "classes": list(M.CLASSES),
        "scaler_mean": scaler.mean_.tolist(), "scaler_scale": scaler.scale_.tolist(),
        "coef": lr.coef_.tolist(), "intercept": lr.intercept_.tolist(), "C": lr.C,
        "survey_indicator": {"GBT": 1.0, "Arecibo": 0.0},
        "note": "Experimental priority score; not calibrated; not a probability. The survey indicator is used for coverage only.",
    }


def build_reference(onnx_sha: str, stacker_sha: str) -> dict:
    """One value per source, RFI night or noise observation, each scored by the copy of the recipe that never saw it."""
    records = R.load_records()
    scores = np.load(R.OUT / "stage1_corrected_scores.npz")
    if list(scores["ids"]) != [r["plot_id"] for r in records]:
        raise RuntimeError("row order differs")
    units: dict = {}
    for r, s in zip(records, scores["B_dm"][0]):
        if not r["label_uncertain"]:
            units.setdefault((r["survey"], r["category"]), {}).setdefault(M.unit_of(r), []).append(float(s))
    surveys: dict = {}
    for (survey, category), groups in sorted(units.items()):
        values = sorted(round(float(np.median(v)), 3) for v in groups.values())
        surveys.setdefault(survey, {})[category] = {"units": len(values), "rows": sum(map(len, groups.values())), "values": values}
    return {
        "reference_version": "v2", "scorer": NAME, "source_run": SOURCE_RUN, "onnx_sha256": onnx_sha, "stacker_sha256": stacker_sha, "min_units_for_text": 10,
        "held_out": "EXP-018 Stage 1, assignment 0, corrected labels: each value comes from a copy of this recipe trained without that source, night or observation. The deployed model itself was then trained on all of them.",
        "unit": "one value per known-pulsar source, RFI night or noise observation: the median score of its rows; label-uncertain rows excluded",
        "caveat": "Each example was scored by a copy of the model that had not seen it. The examples are reused data with limited RFI types and little noise. Not a calibration, and not evidence about new PSC data.",
        "surveys": surveys,
    }


def build_fixtures(session, stacker: dict, onnx_sha: str, stacker_sha: str) -> str:
    cases = json.loads((FIXTURE_DIR / "features_v1.json").read_text())["cases"]
    extra = [c for c in json.loads((FIXTURE_DIR / "hybrid_area_rownorm_v1.json").read_text())["cases"] if "payload" in c]
    out = []
    for c in [*cases, *extra]:
        features, image = M.candidate_inputs({**c["payload"], "meta": {**META_DEFAULTS, **c["payload"]["meta"]}})
        logits = session.run(["logits"], {"image": image[None].astype(np.float32)})[0].astype(np.float64)
        x = np.r_[ensemble_log_odds(logits), features]
        out.append({"name": c["name"], "cnn_logits": logits.ravel().tolist(), "stacker_input": x.tolist(), "score": float(stacker_score(stacker, x))})
    body = {"generator": "scripts/export_retrained_model.py", "model": NAME, "payloads_from": "features_v1.json and hybrid_area_rownorm_v1.json (synthetic)", "meta_defaults": META_DEFAULTS, "onnx_sha256": onnx_sha, "stacker_sha256": stacker_sha, "cases": out}
    return json.dumps(body, separators=(",", ":"), sort_keys=True) + "\n"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fixtures", action="store_true", help="compare the committed fixtures with the built model")
    if parser.parse_args().fixtures:
        onnx, stacker = (DIR / "cnn_ensemble.onnx").read_bytes(), (DIR / "stacker.json").read_bytes()
        same = FIXTURES.read_text() == build_fixtures(onnxruntime.InferenceSession(onnx, providers=["CPUExecutionProvider"]), json.loads(stacker), sha(onnx), sha(stacker))
        print("fixtures are up to date" if same else "fixtures differ")
        return 0 if same else 1
    targets = [DIR / n for n in ("cnn_ensemble.onnx", "stacker.json", "score_reference.json", "model_card.json")] + [FIXTURES, PARITY]
    if existing := [str(p) for p in targets if p.exists()]:
        print("Refusing to overwrite:", existing)
        return 1

    source = (R.OUT / "final_corrected.pkl").read_bytes()
    fitted = pickle.loads(source)
    stacker = build_stacker(fitted)
    caches = [np.load(R.OUT / n) for n in ("labelled.npz", "fresh.npz")]
    ids = np.concatenate([c["ids"] for c in caches])
    features = np.concatenate([c["features"] for c in caches])
    images = np.concatenate([c["images"] for c in caches]).astype(np.float32)
    truth = M.predict(fitted, features, images)["B_dm"]
    if not np.allclose(truth[len(caches[0]["ids"]):], np.load(R.OUT / "fresh_scores_corrected.npz")["B_dm"], atol=1e-6):
        raise SystemExit("the fitted model does not reproduce the EXP-018 Stage 2 scores")

    net = Ensemble(fitted["nets"]).eval()
    buffer = io.BytesIO()
    torch.onnx.export(net, (torch.zeros(1, 2, 32, 32),), buffer, input_names=["image"], output_names=["logits"], dynamic_axes={"image": {0: "batch"}, "logits": {0: "batch"}}, opset_version=17, dynamo=False)
    onnx = buffer.getvalue()
    session = onnxruntime.InferenceSession(onnx, providers=["CPUExecutionProvider"])
    with torch.no_grad():
        torch_logits = torch.cat([net(b) for b in torch.from_numpy(images).split(256)]).numpy().astype(np.float64)  # as cnn_score batches them
    logits = session.run(["logits"], {"image": images})[0].astype(np.float64)

    def score(lg):
        return np.array([stacker_score(stacker, x) for x in np.c_[ensemble_log_odds(lg), features]])

    exported = score(logits)
    parity = {
        "P1": float(np.abs(score(torch_logits) - truth).max()),
        "P2": float((np.abs(torch_logits - logits) / np.maximum(1, np.abs(torch_logits))).max()),
        "P3": float(np.abs(exported - truth).max()),
    }
    print(parity, len(ids), "plots")
    if any(parity[k] > TOLERANCE[k] for k in parity):
        print("A parity check failed; nothing written.")
        return 1

    stacker_text = (json.dumps(stacker, indent=2) + "\n").encode()
    reference = build_reference(sha(onnx), sha(stacker_text))
    reference_text = (json.dumps(reference, indent=2, sort_keys=True) + "\n").encode()
    card = {
        "scorer": NAME,
        "status": "Experimental decision support. Score is an uncalibrated priority score (pulsar log-odds), not a probability.",
        "selection": "EXP-018 (experiments/exp018_results.md): retrained on the 2,746 labelled plots with 19 corrected labels, and compared with hybrid_area_rownorm_v1 on 592 fresh plots. Not clearly better under the pre-set rule. Deployed by the owner's decision on 2026-12-29; hybrid_area_rownorm_v1 is the rollback.",
        "source": {"file": "data/processed/exp018/final_corrected.pkl (local)", "sha256": sha(source)},
        "cnn": {"architecture": "five baseline CNNs (src/exp018/model.py), each trained without one fold", "input": "as hybrid_area_rownorm_v1", "output": "logits (batch, 5, 3) over [known_pulsar, rfi, noise]", "onnx_file": "cnn_ensemble.onnx", "onnx_opset": 17, "onnx_sha256": sha(onnx), "onnx_bytes": len(onnx)},
        "stacker": {"file": "stacker.json", "sha256": sha(stacker_text), "features": list(FEATURES)},
        "score_reference": {"file": "score_reference.json", "sha256": sha(reference_text)},
        "local_only": "The ONNX file, stacker.json and score_reference.json are fitted on or derived from PSC data and are not committed (DATA_USE.md). The extension checks their sha256 before loading.",
        "parity": {"P1_json_stacker_vs_python_max_abs": parity["P1"], "P2_onnx_vs_pytorch_logits_max_relative": parity["P2"], "P3_exported_path_vs_python_score_max_abs": parity["P3"], "rows": len(ids)},
        "versions": {"torch": torch.__version__, "onnxruntime": onnxruntime.__version__, "numpy": np.__version__},
    }
    DIR.mkdir(parents=True, exist_ok=True)
    fixtures = build_fixtures(session, stacker, sha(onnx), sha(stacker_text)).encode()
    expected = json.dumps({"model": NAME, "onnx_sha256": sha(onnx), "stacker_sha256": sha(stacker_text), "rows": [{"plot_id": str(p), "fresh": i >= len(caches[0]["ids"]), "cnn_logits": lg.ravel().tolist(), "score": float(s)} for i, (p, lg, s) in enumerate(zip(ids, logits, exported))]}).encode()
    for path, data in zip(targets, (onnx, stacker_text, reference_text, (json.dumps(card, indent=2) + "\n").encode(), fixtures, expected)):
        with open(path, "xb") as f:
            f.write(data)
    print("wrote", DIR, FIXTURES, PARITY)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
