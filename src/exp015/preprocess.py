"""CNN input variants for EXP-015 Track A.

``spec`` keys:
  resize         "bilinear" (PyTorch, as arrays_to_tensor) or "area" (exact area weights)
  size           output height and width (32 or 64)
  norm           "minmax" (per-channel after resizing, as arrays_to_tensor) or
                 "rownorm" (robust per-row normalization before resizing; blank rows neutral)
  mask_channels  add one channel per array giving each output row's blank fraction

The base spec (bilinear, 32, minmax, no mask channels) returns exactly ``arrays_to_tensor``.
"""

from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F

from src.datasets.psc_preprocessing import arrays_to_tensor
from src.datasets.psc_resampling import area_resize, area_weights

BASE_SPEC = {"resize": "bilinear", "size": 32, "norm": "minmax", "mask_channels": False}
Z_CLIP = (-4.0, 12.0)
MAD = 1.4826


def spec_key(spec: dict) -> str:
    return f"{spec['resize']}{spec['size']}_{spec['norm']}{'_mask' if spec['mask_channels'] else ''}"


def mask_level(spec: dict) -> float:
    """Value a blank (missing) row takes in this representation."""
    return (0.0 - Z_CLIP[0]) / (Z_CLIP[1] - Z_CLIP[0]) if spec["norm"] == "rownorm" else 0.0


def rownorm(a: np.ndarray) -> np.ndarray:
    """(x - median) / (1.4826 MAD) per row, clipped and mapped to [0, 1]; blank rows -> neutral (z = 0)."""
    a = np.asarray(a, dtype=float)
    blank = np.ptp(a, axis=1) == 0
    med = np.median(a, axis=1, keepdims=True)
    scale = MAD * np.median(np.abs(a - med), axis=1, keepdims=True)
    std = a.std(axis=1, keepdims=True)
    scale = np.where(scale > 1e-12, scale, np.where(std > 1e-12, std, 1.0))
    z = (a - med) / scale
    z[blank] = 0.0
    z = np.clip(z, *Z_CLIP)
    return (z - Z_CLIP[0]) / (Z_CLIP[1] - Z_CLIP[0])


def _resize(a: np.ndarray, spec: dict) -> np.ndarray:
    size = (spec["size"], spec["size"])
    if spec["resize"] == "area":
        return area_resize(a, size)
    t = torch.from_numpy(np.asarray(a, dtype=np.float32))[None, None]
    return F.interpolate(t, size=size, mode="bilinear", align_corners=False)[0, 0].numpy().astype(np.float64)


def _minmax(a: np.ndarray) -> np.ndarray:
    lo, hi = float(a.min()), float(a.max())
    return (a - lo) / (hi - lo) if hi - lo >= 1e-6 else np.zeros_like(a)


def preprocess(fvp, tvp, spec: dict) -> np.ndarray:
    fvp = np.asarray(fvp, dtype=float)
    tvp = np.asarray(tvp, dtype=float)
    if spec == BASE_SPEC:
        return arrays_to_tensor(fvp, tvp).numpy()
    channels, masks = [], []
    for a in (fvp, tvp):
        blank = (np.ptp(a, axis=1) == 0).astype(float)
        x = rownorm(a) if spec["norm"] == "rownorm" else a
        r = _resize(x, spec)
        channels.append(_minmax(r) if spec["norm"] == "minmax" else r)
        if spec["mask_channels"]:
            frac = area_weights(a.shape[0], spec["size"]) @ blank
            masks.append(np.repeat(frac[:, None], spec["size"], axis=1))
    return np.stack(channels + masks).astype(np.float32)


def n_channels(spec: dict) -> int:
    return 4 if spec["mask_channels"] else 2
