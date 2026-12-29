"""DM-curve shape features for one PSC candidate (EXP-018).

The candidate's DM and period are never inputs on their own: in the labelled sample either
one separates the classes almost perfectly (research_audit/ERRATA.md, C-09), which is a
property of how the sample was picked. These features describe only the *shape* of the DM
curve, plus one physical test of zero DM that works even when the plotted curve does not
reach zero. Widths are in turns of pulse phase, so they do not scale with the period.

  dm_depth       1 - (5th percentile / maximum) of the curve: how far it falls off the peak
  dm_offcentre   distance of the peak from the middle of the trial range (0 centre, 1 edge)
  dm_low_drop    fall from the peak to the lowest trial DM, as a share of the curve's range
  dm_high_drop   the same towards the highest trial DM
  dm_roughness   point-to-point jaggedness relative to the curve's range (noise is jagged)
  dm_width       log10 of the half-maximum width, in turns of smearing across the band
  dm_width_duty  dm_width minus log10(duty cycle): a dispersed pulse gives about 0
  dm_zero_ratio  profile S/N after re-aligning the subbands to DM 0, over S/N at the best DM
"""

from __future__ import annotations

from typing import Any

import numpy as np

from src.psc_features_v2 import duty_interp, onpulse_window, robust_rows

DM_SHAPE_FEATURES = ("dm_depth", "dm_offcentre", "dm_low_drop", "dm_high_drop", "dm_roughness", "dm_width", "dm_width_duty", "dm_zero_ratio")
K_DM_S = 4.148808e3  # dispersion delay constant, seconds MHz^2 / (pc cm^-3)
EDGE_POINTS = 3
RATIO_CLIP = (0.0, 1.5)


def _snr(profile: np.ndarray) -> float:
    on = onpulse_window(profile)
    off = profile[~on]
    if off.size < 2:
        return 0.0
    return float((profile[on].mean() - off.mean()) / ((off.std() + 1e-12) / np.sqrt(on.sum())))


def zero_dm_ratio(fvp: np.ndarray, dm: float, period_s: float, low_mhz: float, high_mhz: float) -> float:
    """S/N of the profile with the subbands shifted back to DM 0, over the S/N as folded."""
    fvp = np.asarray(fvp, dtype=float)
    keep = np.ptp(fvp, axis=1) > 0
    if keep.sum() < 2:
        return 1.0
    n_sub, n_bin = fvp.shape
    centre = low_mhz + (np.arange(n_sub) + 0.5) * (high_mhz - low_mhz) / n_sub
    z = robust_rows(fvp)
    delay = K_DM_S * dm * (centre**-2 - high_mhz**-2) / period_s  # turns; low frequencies arrive late
    shift = delay[keep] * n_bin
    grid = np.arange(n_bin)
    moved = np.array([np.interp((grid - s) % n_bin, np.arange(n_bin + 1), np.r_[row, row[0]]) for row, s in zip(z, shift)])
    best = _snr(z.mean(axis=0))
    if best <= 1e-9:
        return 1.0
    return float(np.clip(_snr(moved.mean(axis=0)) / best, *RATIO_CLIP))


def dm_shape_features(payload: dict[str, Any]) -> dict[str, float]:
    c = np.asarray(payload["DMc"], dtype=float).reshape(-1)
    if c.size < 2 * EDGE_POINTS or not np.isfinite(c).all():
        raise ValueError("DMc needs at least 6 finite points")
    m = payload["meta"]
    fvp = np.asarray(payload["FvP"], dtype=float)
    low, high, period = float(m["lowdm"]), float(m["highdm"]), float(m["period"])
    f_low, f_high = float(m["lowfreq"]), float(m["highfreq"])
    span = float(np.ptp(c))
    peak = int(c.argmax())
    duty = max(duty_interp(fvp.mean(axis=0)), 1e-3)
    band_turns_per_dm = K_DM_S * (f_low**-2 - f_high**-2) / period
    if span < 1e-12:
        width, low_drop, high_drop, rough, depth = 1.0, 0.0, 0.0, 1.0, 0.0
    else:
        half = c.max() - 0.5 * span
        left = right = peak
        while left > 0 and c[left - 1] >= half:
            left -= 1
        while right < c.size - 1 and c[right + 1] >= half:
            right += 1
        width = (right - left + 1) / c.size
        low_drop = float((c.max() - c[:EDGE_POINTS].mean()) / span)
        high_drop = float((c.max() - c[-EDGE_POINTS:].mean()) / span)
        rough = float(np.median(np.abs(np.diff(c, 2))) / span)
        depth = float(1.0 - np.clip(np.percentile(c, 5) / c.max(), 0.0, 1.0)) if c.max() > 0 else 0.0
    width_turns = max(width * abs(high - low) * band_turns_per_dm, 1e-4)
    out = {
        "dm_depth": depth,
        "dm_offcentre": abs(2.0 * peak / (c.size - 1) - 1.0),
        "dm_low_drop": low_drop,
        "dm_high_drop": high_drop,
        "dm_roughness": rough,
        "dm_width": float(np.clip(np.log10(width_turns), -2.0, 1.5)),
        "dm_width_duty": float(np.clip(np.log10(width_turns / duty), -2.0, 2.5)),
        "dm_zero_ratio": zero_dm_ratio(fvp, float(m["bestdm"]), period, f_low, f_high),
    }
    if not all(np.isfinite(v) for v in out.values()):
        raise ValueError(f"non-finite DM feature: {out}")
    return out
