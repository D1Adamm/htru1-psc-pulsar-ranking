"""Pulse-specific physical features (EXP-015 Track B). Version 1 (src/psc_features.py) is unchanged.

Addresses weaknesses found by the 2026-12-01 signal-pipeline audit and EXP-013:

- ``duty_interp``: native-resolution duty cycle on an 8x periodic interpolation of the
  profile, measured above a median (not minimum) baseline. Removes the 32-bin
  quantization of ``duty_area32`` and is less sensitive to the noise floor.
- On-pulse quantities: rows are robustly normalized (median and MAD per row; blank
  rows dropped), and an on-pulse window is found on the smoothed profile. Rows are
  grouped into 8 frequency bands and 8 time blocks with exact area weights. Each
  group's on-pulse S/N then gives:
    * ``band_coverage``: share of bands with on-pulse S/N > 2 (broadband pulse -> high)
    * ``band_max_frac``: largest band's share of positive on-pulse S/N (narrowband -> high)
    * ``time_persistence``: share of time blocks with on-pulse S/N > 2
    * ``time_max_frac``: largest block's share (bursty -> high)
- ``onpulse_snr``: on-pulse S/N of the robust profile, a count-independent strength.
- ``onpulse_width``: on-pulse window width as a fraction of the period.

Shares are scale-free and use a fixed number of groups, so they depend little on how
many subbands or subints a survey uses.
"""

from __future__ import annotations

import numpy as np

from src.datasets.psc_resampling import area_weights

FEATURE_VERSION = "exp015-v2"
NEW_FEATURES = ("duty_interp", "onpulse_snr", "onpulse_width", "band_coverage", "band_max_frac", "time_persistence", "time_max_frac")
GROUPS = 8
SNR_THRESHOLD = 2.0
UPSAMPLE = 8
MAD = 1.4826


def _nonblank(a: np.ndarray) -> np.ndarray:
    return a[np.ptp(a, axis=1) > 0]


def robust_rows(a: np.ndarray) -> np.ndarray:
    """Per-row (x - median) / (1.4826 MAD); rows with zero MAD use the row std; blank rows dropped."""
    rows = _nonblank(np.asarray(a, dtype=float))
    if rows.shape[0] == 0:
        return rows
    med = np.median(rows, axis=1, keepdims=True)
    scale = MAD * np.median(np.abs(rows - med), axis=1, keepdims=True)
    fallback = rows.std(axis=1, keepdims=True)
    scale = np.where(scale > 1e-12, scale, np.where(fallback > 1e-12, fallback, 1.0))
    return (rows - med) / scale


def duty_interp(profile: np.ndarray) -> float:
    """Share of an 8x periodically interpolated profile above half of (max - median)."""
    p = np.asarray(profile, dtype=float)
    n = len(p)
    fine = np.interp(np.arange(n * UPSAMPLE) / UPSAMPLE, np.arange(n + 1), np.r_[p, p[0]])
    base, peak = float(np.median(fine)), float(fine.max())
    if peak - base < 1e-12:
        return 1.0
    return float(np.mean((fine - base) / (peak - base) > 0.5))


def onpulse_window(profile: np.ndarray) -> np.ndarray:
    """Contiguous (circular) window around the peak of the 3-bin-smoothed profile above half max."""
    p = np.asarray(profile, dtype=float)
    n = len(p)
    smooth = (np.roll(p, 1) + p + np.roll(p, -1)) / 3.0
    base = float(np.median(smooth))
    peak_i = int(np.argmax(smooth))
    half = base + 0.5 * (smooth[peak_i] - base)
    on = np.zeros(n, dtype=bool)
    on[peak_i] = True
    for step in (1, -1):
        i = peak_i
        for _ in range(n // 2):
            i = (i + step) % n
            if smooth[i] < half or on[i]:
                break
            on[i] = True
    return on


def group_snr(z: np.ndarray, on: np.ndarray, groups: int = GROUPS) -> np.ndarray:
    """On-pulse S/N of each of ``groups`` row groups (exact area weights over rows)."""
    if z.shape[0] == 0 or on.all() or not on.any():
        return np.zeros(groups)
    w = area_weights(z.shape[0], groups)  # (groups, rows); each output row averages its rows
    counts = w.sum(axis=1) * z.shape[0] / groups  # effective rows per group
    g = w @ z
    off = g[:, ~on]
    sigma = off.std(axis=1) + 1e-12
    signal = g[:, on].mean(axis=1) - off.mean(axis=1)
    del counts
    return signal / (sigma / np.sqrt(on.sum()))


def _share_stats(snr: np.ndarray) -> tuple[float, float]:
    positive = np.clip(snr, 0, None)
    total = positive.sum()
    return float(np.mean(snr > SNR_THRESHOLD)), float(positive.max() / total) if total > 1e-12 else 1.0


def new_features(fvp: np.ndarray, tvp: np.ndarray) -> dict[str, float]:
    fvp = np.asarray(fvp, dtype=float)
    tvp = np.asarray(tvp, dtype=float)
    zf, zt = robust_rows(fvp), robust_rows(tvp)
    profile = zf.mean(axis=0) if zf.shape[0] else fvp.mean(axis=0)
    on = onpulse_window(profile)
    off = profile[~on] if (~on).any() else profile
    snr = (profile[on].mean() - off.mean()) / ((off.std() + 1e-12) / np.sqrt(on.sum()))
    band_cov, band_max = _share_stats(group_snr(zf, on))
    time_per, time_max = _share_stats(group_snr(zt, on))
    out = {
        "duty_interp": duty_interp(fvp.mean(axis=0)),
        "onpulse_snr": float(np.sign(snr) * np.log10(1 + abs(snr))),
        "onpulse_width": float(on.mean()),
        "band_coverage": band_cov,
        "band_max_frac": band_max,
        "time_persistence": time_per,
        "time_max_frac": time_max,
    }
    if not all(np.isfinite(v) for v in out.values()):
        raise ValueError(f"non-finite v2 feature: {out}")
    return out
