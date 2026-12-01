"""Frozen EXP-012 candidate models: definitions and the one scorer EXP-012 will use.

Four candidates were frozen on 2026-12-01 after EXP-015 (see
``experiments/exp012_frozen_candidates.md``). Each is a fixed set of parameter files
plus fixed code. Nothing here trains or refits anything.

    hybrid_E2                 deployed reference: EXP-009 E2 CNN + v1 features + survey -> stacker
    hybrid_robust_pcnn64_v1   EXP-015 robust_pcnn64 CNN + v1 features + survey -> stacker
    hybrid_area_rownorm_v1    EXP-015 area_rownorm CNN + v1 features + survey -> stacker
    LR_v2                     multinomial logistic regression on the 7 v2 features (no CNN)

Every candidate outputs three-class log-probabilities over (known_pulsar, rfi, noise)
and the pulsar log-odds ``log P(pulsar) - log(P(rfi) + P(noise))``. These are
uncalibrated priority scores, not probabilities.

Loading checks the sha256 of every parameter file against the manifest, and of every
code file that defines preprocessing, features or architectures against the hashes
recorded at freeze time. A mismatch raises: a changed definition is a different model.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
FROZEN_ROOT = REPO_ROOT / "outputs" / "exp012" / "frozen"
MANIFEST = FROZEN_ROOT / "manifest.json"
PRIMARY_INSTANCE = "a0_f0"
INSTANCES = [f"a{a}_f{k}" for a in range(3) for k in range(5)]
CLASS_ORDER = ("known_pulsar", "rfi", "noise")
SURVEYS = ("ao327", "gbncc")
SURVEY_INDICATOR = {"ao327": 0.0, "gbncc": 1.0}  # EXP-011/015 coding: 1 = GBNCC

# Files whose content defines what the candidates compute.
DEFINING_CODE = (
    "src/exp012/frozen.py",
    "src/exp015/preprocess.py",
    "src/exp015/models.py",
    "src/models/three_class_head.py",
    "src/models/baseline_cnn.py",
    "src/psc_features.py",
    "src/psc_features_v2.py",
    "src/psc_metrics.py",
    "src/psc_source_metrics.py",
    "src/datasets/psc_resampling.py",
    "src/datasets/psc_preprocessing.py",
    "src/datasets/psc_controls.py",
    "src/hybrid_e2.py",
)

# cnn: EXP-015 config name ("base" = EXP-009 E2's recipe) or None; features: feature set.
CANDIDATES: dict[str, dict] = {
    "hybrid_E2": {"cnn": "base", "features": "v1", "survey": True, "role": "reference (deployed in the Milestone 3 extension)"},
    "hybrid_robust_pcnn64_v1": {"cnn": "robust_pcnn64", "features": "v1", "survey": True, "role": "candidate"},
    "hybrid_area_rownorm_v1": {"cnn": "area_rownorm", "features": "v1", "survey": True, "role": "candidate"},
    "LR_v2": {"cnn": None, "features": "v2", "survey": False, "role": "candidate"},
}
# Simplicity order used by the EXP-012 selection rule (simplest first).
SIMPLICITY_ORDER = ("LR_v2", "hybrid_E2", "hybrid_area_rownorm_v1", "hybrid_robust_pcnn64_v1")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def code_hashes() -> dict[str, str]:
    return {p: sha256_file(REPO_ROOT / p) for p in DEFINING_CODE}


def feature_names(feature_set: str) -> list[str]:
    from src.psc_features import IMAGE_FEATURES
    from src.psc_features_v2 import NEW_FEATURES

    return {"v1": list(IMAGE_FEATURES), "v2": list(NEW_FEATURES)}[feature_set]


def feature_vector(fvp: np.ndarray, tvp: np.ndarray, feature_set: str) -> np.ndarray:
    if feature_set == "v1":
        from src.psc_features import image_features

        values = image_features(fvp, tvp)
    else:
        from src.psc_features_v2 import new_features

        values = new_features(fvp, tvp)
    return np.array([values[k] for k in feature_names(feature_set)], dtype=np.float64)


def stacker_log_proba(stacker: dict, X: np.ndarray) -> np.ndarray:
    """Rows of log softmax(coef @ ((x - mean) / scale) + intercept), as sklearn ``predict_log_proba``."""
    z = (np.atleast_2d(np.asarray(X, dtype=np.float64)) - np.array(stacker["scaler_mean"])) / np.array(stacker["scaler_scale"])
    logits = z @ np.array(stacker["coef"]).T + np.array(stacker["intercept"])
    return logits - np.logaddexp.reduce(logits, axis=1, keepdims=True)


def pulsar_log_odds(log_proba: np.ndarray) -> np.ndarray:
    log_proba = np.asarray(log_proba, dtype=np.float64)
    return log_proba[..., 0] - np.logaddexp(log_proba[..., 1], log_proba[..., 2])


class FrozenCandidate:
    """One frozen instance of one candidate. ``score`` takes raw PSC arrays."""

    def __init__(self, name: str, instance: str = PRIMARY_INSTANCE, root: Path = FROZEN_ROOT, check_code: bool = True):
        manifest = json.loads((root / "manifest.json").read_text())
        if check_code:
            now = code_hashes()
            changed = [p for p, h in manifest["code_sha256"].items() if now.get(p) != h]
            if changed:
                raise RuntimeError(f"defining code changed since the freeze: {changed}")
        entry = manifest["candidates"][name]["instances"][instance]
        directory = root / "artifacts" / name / instance
        for fname, digest in entry["files"].items():
            if sha256_file(directory / fname) != digest:
                raise RuntimeError(f"{name}/{instance}/{fname} does not match the manifest hash")
        self.name, self.instance = name, instance
        self.definition = CANDIDATES[name]
        self.config = json.loads((directory / "config.json").read_text())
        self.stacker = json.loads((directory / "stacker.json").read_text())
        self.model = None
        self.spec = None
        if self.definition["cnn"] is not None:
            import torch

            from src.exp015.models import build_model
            from src.exp015.preprocess import n_channels

            self.spec = self.config["cnn"]["spec"]
            self.model = build_model(self.config["cnn"]["arch"], n_channels(self.spec), self.spec["size"])
            # cnn.pt is a byte-identical copy of the training run's best.pt.
            state = torch.load(directory / "cnn.pt", map_location="cpu", weights_only=True)
            self.model.load_state_dict(state["model_state_dict"])
            self.model.eval()

    def cnn_log_odds(self, arrays: list[tuple[np.ndarray, np.ndarray]]) -> np.ndarray:
        import torch

        from src.exp015.preprocess import preprocess

        x = torch.from_numpy(np.stack([preprocess(np.asarray(f, float), np.asarray(t, float), self.spec) for f, t in arrays]))
        with torch.no_grad():
            logits = torch.cat([self.model(b) for b in x.split(256)]).numpy().astype(np.float64)
        return logits[:, 0] - np.logaddexp(logits[:, 1], logits[:, 2])

    def design_matrix(self, arrays, surveys, features=None) -> np.ndarray:
        """Stacker input rows. ``features`` may pass precomputed feature vectors (same order)."""
        fs = self.definition["features"]
        F = np.array(features) if features is not None else np.array([feature_vector(np.asarray(f, float), np.asarray(t, float), fs) for f, t in arrays])
        cols = []
        if self.model is not None:
            cols.append(self.cnn_log_odds(arrays)[:, None])
        cols.append(F)
        if self.definition["survey"]:
            unknown = [s for s in surveys if s not in SURVEY_INDICATOR]
            if unknown:
                raise ValueError(f"surveys outside the frozen scope: {sorted(set(unknown))}")
            cols.append(np.array([[SURVEY_INDICATOR[s]] for s in surveys]))
        return np.hstack(cols)

    def score(self, arrays, surveys, features=None) -> dict[str, np.ndarray]:
        """``arrays``: list of (FvP, TvP); ``surveys``: 'ao327' or 'gbncc' per item."""
        log_proba = stacker_log_proba(self.stacker, self.design_matrix(arrays, surveys, features))
        return {"log_proba": log_proba, "pulsar_log_odds": pulsar_log_odds(log_proba)}
