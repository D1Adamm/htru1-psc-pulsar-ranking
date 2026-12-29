"""Python reference for the extension's hybrid scorers of Milestone 5.

The names "deployed" and "rollback" here are those of Milestone 5. Since 2026-12-29 the
extension runs ``hybrid_dm_v2`` (``scripts/export_retrained_model.py``).

The extension can run two hybrids, which differ only in the CNN and its input:

    hybrid_area_rownorm_v1  deployed from Milestone 5 (EXP-016, exploratory selection):
                            frozen EXP-012 candidate, instance a0_f0; CNN input = area
                            resampling to 32 x 32 after robust per-row normalization
    hybrid_E2               rollback: the Milestone 2-4 model, unchanged
                            (``src/hybrid_e2.py`` stays its definition)

Both stack the CNN's pulsar log-odds with the seven EXP-011 image features and a survey
indicator through a three-class logistic regression. The CNN runs from the exported ONNX
file, so this tests the artifact that ships. The defining code of both models is frozen
(``src/exp012/frozen.py``); this module only composes it and must not change it.

The output is an experimental priority score (pulsar log-odds): uncalibrated, not a
probability.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from src.exp015.preprocess import BASE_SPEC, preprocess
from src.hybrid_e2 import CLASS_ORDER, pulsar_log_odds, stacker_logits, stacker_score, survey_indicator
from src.psc_features import FEATURE_VERSION, IMAGE_FEATURES, image_features

REPO_ROOT = Path(__file__).resolve().parents[1]
EXTENSION_MODELS_DIR = REPO_ROOT / "extension" / "models"
STACKER_FEATURES = ("cnn_pulsar_log_odds", *IMAGE_FEATURES, "survey_gbncc")

MODELS: dict[str, dict] = {
    "hybrid_area_rownorm_v1": {
        "frozen_candidate": "hybrid_area_rownorm_v1",
        "frozen_instance": "a0_f0",
        "source_run": "area_rownorm_a0_f0",
        "dir": "hybrid_area_rownorm_v1",
        "onnx": "cnn_area_rownorm.onnx",
        "spec": {"resize": "area", "size": 32, "norm": "rownorm", "mask_channels": False},
        "committed": False,  # fitted on PSC data: built locally (DATA_USE.md), git-ignored
    },
    "hybrid_E2": {
        "frozen_candidate": "hybrid_E2",
        "frozen_instance": "a0_f0",
        "source_run": "E2_a0_f0_s42",
        "dir": "hybrid_e2",
        "onnx": "cnn_e2.onnx",
        "spec": BASE_SPEC,
        "committed": True,  # committed in Milestone 2, before the 2026-12-02 data-use rule
    },
}
DEPLOYED = "hybrid_area_rownorm_v1"
ROLLBACK = "hybrid_E2"

__all__ = ["CLASS_ORDER", "DEPLOYED", "FEATURE_VERSION", "MODELS", "ROLLBACK", "STACKER_FEATURES", "cnn_input", "model_dir", "score_payload"]


def model_dir(name: str) -> Path:
    return EXTENSION_MODELS_DIR / MODELS[name]["dir"]


def cnn_input(fvp, tvp, spec: dict) -> np.ndarray:
    """The CNN input for ``spec`` as a ``(1, 2, size, size)`` float32 array (frozen EXP-015 code)."""
    return preprocess(np.asarray(fvp, dtype=float), np.asarray(tvp, dtype=float), spec)[None].astype(np.float32)


def score_payload(payload: dict, session, stacker: dict, spec: dict) -> dict:
    """Score one plot JSON payload with an ONNX session and an extension stacker file.

    Returns every intermediate value, or ``{"available": False, ...}`` for telescopes
    outside training (anything but Arecibo and GBT).
    """
    survey = survey_indicator((payload.get("meta") or {}).get("telescope"))
    if survey is None:
        return {"available": False, "reason": "telescope not in training"}
    tensor = cnn_input(payload["FvP"], payload["TvP"], spec)
    logits = session.run(["logits"], {"image": tensor})[0][0].astype(np.float64)
    cnn = float(pulsar_log_odds(logits))
    features = image_features(payload["FvP"], payload["TvP"])
    x = np.array([cnn, *[features[f] for f in IMAGE_FEATURES], survey])
    return {
        "available": True,
        "tensor": tensor,
        "cnn_logits": logits,
        "cnn_pulsar_log_odds": cnn,
        "stacker_input": x,
        "stacker_logits": stacker_logits(stacker, x),
        "score": stacker_score(stacker, x),
    }
