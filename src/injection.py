"""Synthetic pulse injection and input edits for EXP-013.

A pulse is injected into a candidate's native FvP and TvP arrays at a target
**profile S/N**: the peak amplitude in the row-averaged profile divided by that
profile's noise. Each array uses its own noise estimate, so both carry the same
profile S/N, as the two views of one observation would. Blank (masked) rows are
never touched. Arrays are re-scaled to [0, 1] afterwards, matching what PSC serves.

Definitions are frozen in experiments/exp013_injection_invariance_protocol.md.
"""

from __future__ import annotations

import numpy as np

MAD_SCALE = 1.4826


def blank_rows(array: np.ndarray) -> np.ndarray:
    """Boolean mask of constant rows (masked channels or subints)."""
    return np.ptp(array, axis=1) == 0


def row_sigma(array: np.ndarray) -> np.ndarray:
    """Robust per-row noise (1.4826 * MAD) for every row; 0 for blank rows."""
    med = np.median(array, axis=1, keepdims=True)
    return MAD_SCALE * np.median(np.abs(array - med), axis=1)


def profile_sigma(array: np.ndarray, rows: np.ndarray) -> float:
    """Noise of the mean profile over ``rows``: sqrt(sum sigma_i^2) / N."""
    s = row_sigma(array)[rows]
    return float(np.sqrt(np.sum(s**2)) / len(s))


def pulse_shape(n_bins: int, width: float, phase: float) -> np.ndarray:
    """Wrapped Gaussian with FWHM ``width`` (fraction of the period), peak 1 at ``phase``."""
    x = (np.arange(n_bins) + 0.5) / n_bins
    sigma = width / (2 * np.sqrt(2 * np.log(2)))
    d = x - phase
    shape = sum(np.exp(-0.5 * ((d + k) / sigma) ** 2) for k in (-2, -1, 0, 1, 2))
    return shape / shape.max()


def _rescale01(array: np.ndarray) -> np.ndarray:
    lo, hi = float(array.min()), float(array.max())
    return (array - lo) / (hi - lo) if hi > lo else np.zeros_like(array)


def _inject(array: np.ndarray, snr: float, shape: np.ndarray, active: np.ndarray) -> np.ndarray:
    """Add ``shape`` to the ``active`` rows so the mean profile over all non-blank rows has S/N ``snr``."""
    out = array.astype(float).copy()
    good = ~blank_rows(array)
    if snr <= 0 or not good.any():
        return out
    sigma_p = profile_sigma(array, good)
    rows = np.where(good & active)[0]
    if len(rows) == 0:
        return out
    # Mean over the good rows of (amplitude on `rows`, 0 elsewhere) must equal snr * sigma_p.
    amplitude = snr * sigma_p * good.sum() / len(rows)
    out[rows] += amplitude * shape
    return out


def contiguous_block(n_good: int, fraction: float, rng: np.random.Generator) -> np.ndarray:
    """Positions (within the good rows) of a contiguous block covering ``fraction`` of them."""
    size = max(1, int(round(fraction * n_good)))
    start = int(rng.integers(0, n_good - size + 1))
    return np.arange(start, start + size)


def inject_pulse(
    fvp: np.ndarray,
    tvp: np.ndarray,
    snr: float,
    width: float,
    rng: np.random.Generator,
    band_fraction: float = 1.0,
    time_fraction: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Inject one pulse into both arrays; returns ``(fvp, tvp, info)``.

    ``band_fraction`` < 1 confines the pulse to a contiguous block of non-blank
    subbands (narrowband); ``time_fraction`` < 1 to a contiguous block of non-blank
    subints (bursty). Either way, the profile S/N of each array stays ``snr``.
    """
    fvp = np.asarray(fvp, dtype=float)
    tvp = np.asarray(tvp, dtype=float)
    phase = float(rng.random())
    info = {"phase": phase, "snr": snr, "width": width, "band_fraction": band_fraction, "time_fraction": time_fraction}
    shape = pulse_shape(fvp.shape[1], width, phase)

    active_f = np.ones(fvp.shape[0], dtype=bool)
    good_f = np.where(~blank_rows(fvp))[0]
    if band_fraction < 1 and len(good_f):
        active_f[:] = False
        active_f[good_f[contiguous_block(len(good_f), band_fraction, rng)]] = True
    active_t = np.ones(tvp.shape[0], dtype=bool)
    good_t = np.where(~blank_rows(tvp))[0]
    if time_fraction < 1 and len(good_t):
        active_t[:] = False
        active_t[good_t[contiguous_block(len(good_t), time_fraction, rng)]] = True

    f2 = _inject(fvp, snr, shape, active_f)
    t2 = _inject(tvp, snr, shape, active_t)
    return _rescale01(f2), _rescale01(t2), info


def measured_profile_snr(array: np.ndarray, shape: np.ndarray, before: np.ndarray) -> float:
    """S/N of the injected component in the mean profile (for tests): peak gain over profile noise."""
    good = ~blank_rows(before)
    gain = array[good].mean(0) - before[good].mean(0)
    return float(gain[np.argmax(shape)] / profile_sigma(before, good))


# --- Invariance edits (Part II) -------------------------------------------------------------


def phase_roll(fvp: np.ndarray, tvp: np.ndarray, fraction: float) -> tuple[np.ndarray, np.ndarray]:
    """Circularly shift both arrays by the same fraction of a period."""
    return np.roll(fvp, int(round(fraction * fvp.shape[1])), axis=1), np.roll(tvp, int(round(fraction * tvp.shape[1])), axis=1)


def freq_reverse(fvp: np.ndarray, tvp: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return fvp[::-1].copy(), tvp


def fill_blank(array: np.ndarray) -> np.ndarray:
    """Replace blank rows with the nearest non-blank row; unchanged if none or all are blank."""
    blank = blank_rows(array)
    if blank.all() or not blank.any():
        return array.copy()
    good = np.where(~blank)[0]
    out = array.copy()
    for i in np.where(blank)[0]:
        out[i] = array[good[np.argmin(np.abs(good - i))]]
    return out


def blank_every_other(array: np.ndarray) -> np.ndarray:
    out = array.copy()
    out[1::2] = 0.0
    return out
