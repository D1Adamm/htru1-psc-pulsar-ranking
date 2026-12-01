"""Reference implementation of the deployed hybrid_E2 scorer (extension Milestone 2).

hybrid_E2 (EXP-011) = the E2 CNN's pulsar log-odds, stacked with the seven EXP-011
image features and a survey indicator by a three-class logistic regression. This
module is the Python definition the browser must reproduce. It runs the CNN through
ONNX Runtime, from the exported file, so it tests the artifact that actually ships.

The output is an experimental priority score (pulsar log-odds). It is not calibrated
and is not a probability.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from src.datasets.psc_preprocessing import arrays_to_tensor
from src.psc_features import IMAGE_FEATURES, image_features

STACKER_FEATURES = ("cnn_pulsar_log_odds", *IMAGE_FEATURES, "survey_gbncc")
# EXP-011 coded survey as 1 for GBNCC (GBT) and 0 for AO327 (Arecibo).
TELESCOPE_TO_SURVEY_INDICATOR = {"Arecibo": 0.0, "GBT": 1.0}
CLASS_ORDER = ("known_pulsar", "rfi", "noise")


def pulsar_log_odds(logits: np.ndarray) -> np.ndarray:
    """``logit_pulsar - logaddexp(logit_rfi, logit_noise)``, as in EXP-009/011."""
    logits = np.asarray(logits, dtype=np.float64)
    return logits[..., 0] - np.logaddexp(logits[..., 1], logits[..., 2])


def cnn_input(fvp, tvp) -> np.ndarray:
    """The EXP-009 CNN input (``arrays_to_tensor``) as a ``(1, 2, 32, 32)`` float32 array."""
    image = arrays_to_tensor(np.asarray(fvp, dtype=float), np.asarray(tvp, dtype=float))
    return image.numpy()[None].astype(np.float32)


def stacker_logits(stacker: dict, x: np.ndarray) -> np.ndarray:
    z = (np.asarray(x, dtype=np.float64) - np.array(stacker["scaler_mean"])) / np.array(stacker["scaler_scale"])
    return np.array(stacker["coef"]) @ z + np.array(stacker["intercept"])


def stacker_score(stacker: dict, x: np.ndarray) -> float:
    """Pulsar log-odds from the stacker's softmax, matching ``predict_log_proba``."""
    logits = stacker_logits(stacker, x)
    log_p = logits - np.logaddexp.reduce(logits)
    return float(log_p[0] - np.logaddexp(log_p[1], log_p[2]))


def survey_indicator(telescope: Any) -> float | None:
    return TELESCOPE_TO_SURVEY_INDICATOR.get(telescope.strip() if isinstance(telescope, str) else None)


def score_payload(payload: dict, session, stacker: dict) -> dict:
    """Score one plot JSON payload. Returns the score and every intermediate value.

    ``session`` is an ``onnxruntime.InferenceSession`` for the exported CNN. Returns
    ``{"available": False, ...}`` for telescopes outside training.
    """
    survey = survey_indicator((payload.get("meta") or {}).get("telescope"))
    if survey is None:
        return {"available": False, "reason": "telescope not in training"}
    tensor = cnn_input(payload["FvP"], payload["TvP"])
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
