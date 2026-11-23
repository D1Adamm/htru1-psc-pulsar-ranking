"""Interpretable physical features of one PSC candidate, for EXP-011 and the extension.

Each feature uses only the candidate's own JSON (``FvP``, ``TvP``, ``DMc``, ``meta``),
with rules simple enough to re-implement in a browser. Definitions are frozen in
``experiments/exp011_feature_baselines_protocol.md``. Change them only by bumping
``FEATURE_VERSION``, because a frozen scorer records the version it was fit on.

Higher values are not always more pulsar-like; the models learn the direction.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from src.datasets.psc_resampling import area_resize, area_tensor
from src.psc_metrics import duty_cycle
from src.psc_source_metrics import profile_duty_cycle

FEATURE_VERSION = "exp011-v1"
IMAGE_FEATURES = (
    "duty_native",
    "duty_area32",
    "profile_snr",
    "fvp_coherence",
    "fvp_coverage",
    "tvp_coherence",
    "tvp_persistence",
)
DM_FEATURES = ("log_bestdm", "dmc_peak_fraction", "dmc_low_contrast")
ALL_FEATURES = IMAGE_FEATURES + DM_FEATURES

COHERENCE_GRID = (8, 32)
COVERAGE_THRESHOLD = 0.3
MAD_SCALE = 1.4826


def nonblank_rows(array: np.ndarray) -> np.ndarray:
    """Rows that are not constant. Masked channels and subints are stored as constants."""
    return array[np.ptp(array, axis=1) > 0]


def profile_snr(profile: np.ndarray) -> float:
    """``log10(1 + S/N)`` of a pulse profile, using bins at or below half max as off-pulse."""
    low, high = float(profile.min()), float(profile.max())
    if high - low < 1e-12:
        return 0.0
    off = profile[(profile - low) / (high - low) <= 0.5]
    if len(off) < 2:
        return 0.0
    median = float(np.median(off))
    spread = MAD_SCALE * float(np.median(np.abs(off - median)))
    if spread < 1e-12:
        spread = float(off.std())
    if spread < 1e-12:
        return 0.0
    return float(np.log10(1.0 + max(0.0, (high - median) / spread)))


def leave_one_out_correlations(rows: np.ndarray) -> np.ndarray:
    """Pearson correlation of each row with the mean of the others; 0 where undefined."""
    n = rows.shape[0]
    total = rows.sum(axis=0)
    out = np.zeros(n)
    for i in range(n):
        a = rows[i] - rows[i].mean()
        rest = (total - rows[i]) / (n - 1)
        b = rest - rest.mean()
        denominator = np.sqrt((a * a).sum() * (b * b).sum())
        out[i] = float((a * b).sum() / denominator) if denominator > 1e-12 else 0.0
    return out


def coherence(array: np.ndarray) -> tuple[float, float]:
    """``(median correlation, share of rows above 0.3)`` on the fixed 8 x 32 grid."""
    rows = nonblank_rows(np.asarray(array, dtype=float))
    if rows.shape[0] < 2:
        return 0.0, 0.0
    grid = area_resize(rows, COHERENCE_GRID)
    r = leave_one_out_correlations(grid)
    return float(np.median(r)), float((r > COVERAGE_THRESHOLD).mean())


def image_features(fvp: np.ndarray, tvp: np.ndarray) -> dict[str, float]:
    fvp = np.asarray(fvp, dtype=float)
    tvp = np.asarray(tvp, dtype=float)
    fvp_coh, fvp_cov = coherence(fvp)
    tvp_coh, tvp_per = coherence(tvp)
    return {
        "duty_native": profile_duty_cycle(fvp.mean(0)),
        "duty_area32": duty_cycle(area_tensor(fvp, tvp)),
        "profile_snr": profile_snr(fvp.mean(0)),
        "fvp_coherence": fvp_coh,
        "fvp_coverage": fvp_cov,
        "tvp_coherence": tvp_coh,
        "tvp_persistence": tvp_per,
    }


def dm_features(payload: dict[str, Any]) -> dict[str, float]:
    curve = np.asarray(payload["DMc"], dtype=float).reshape(-1)
    if curve.size < 2 or not np.isfinite(curve).all():
        raise ValueError("DMc needs at least 2 finite points")
    low, high = float(curve.min()), float(curve.max())
    return {
        "log_bestdm": float(np.log10(1.0 + max(0.0, float(payload["meta"]["bestdm"])))),
        "dmc_peak_fraction": float(curve.argmax() / (curve.size - 1)),
        "dmc_low_contrast": float((high - curve[0]) / (high - low)) if high - low > 1e-12 else 0.0,
    }


def candidate_features(payload: dict[str, Any]) -> dict[str, float]:
    """All EXP-011 features for one candidate JSON payload."""
    features = image_features(payload["FvP"], payload["TvP"])
    features.update(dm_features(payload))
    if not all(np.isfinite(v) for v in features.values()):
        raise ValueError(f"non-finite feature: {features}")
    return features
