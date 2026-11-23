"""Area resampling of native PSC arrays, the EXP-010 ``area32`` input pipeline.

``arrays_to_tensor`` (frozen for EXP-009) resizes with bilinear interpolation and no
antialiasing. Shrinking 128 rows to 32 that way reads only half the rows, and a pulse
one or two bins wide in 200 phase bins can fall between the samples. Area resampling
makes each output bin the overlap-weighted mean of the input bins it covers, so every
input bin contributes. Upsampling becomes piecewise-constant.

The weights are an explicit matrix, so the same numbers can be reproduced outside
PyTorch, for example in a browser.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
import torch

from src.datasets.psc_controls import candidate_rng, shuffle_within_rows
from src.datasets.psc_preprocessing import TARGET_SIZE, _minmax_normalize, arrays_to_tensor


def area_weights(n_in: int, n_out: int) -> np.ndarray:
    """``(n_out, n_in)`` matrix whose rows average the input bins each output bin covers.

    Output bin ``i`` spans ``[i * n_in / n_out, (i + 1) * n_in / n_out)`` in input-bin
    units. Each weight is the overlap with one input bin, divided by the span, so rows
    sum to 1. Each column's weights add up to ``n_out / n_in``, so every input bin
    counts equally.
    """
    if n_in < 1 or n_out < 1:
        raise ValueError(f"sizes must be positive, got {n_in} -> {n_out}")
    scale = n_in / n_out
    weights = np.zeros((n_out, n_in), dtype=np.float64)
    for i in range(n_out):
        start, stop = i * scale, (i + 1) * scale
        for j in range(int(np.floor(start)), min(int(np.ceil(stop)), n_in)):
            overlap = min(stop, j + 1) - max(start, j)
            if overlap > 0:
                weights[i, j] = overlap / scale
    return weights


def area_resize(array: np.ndarray, shape: tuple[int, int] = TARGET_SIZE) -> np.ndarray:
    """Area-resample a 2-D array to ``shape``, rows and columns separately."""
    array = np.asarray(array, dtype=np.float64)
    if array.ndim != 2:
        raise ValueError(f"expected a 2-D array, got shape {array.shape}")
    rows = area_weights(array.shape[0], shape[0])
    cols = area_weights(array.shape[1], shape[1])
    return rows @ array @ cols.T


def area_tensor(fvp: np.ndarray, tvp: np.ndarray) -> torch.Tensor:
    """``area32``: area resampling to 32 x 32, then the same min-max as ``arrays_to_tensor``.

    Channel order matches ``arrays_to_tensor``: 0 = FvP, 1 = TvP.
    """
    channels = [
        _minmax_normalize(torch.from_numpy(area_resize(a)).to(dtype=torch.float32))
        for a in (fvp, tvp)
    ]
    image = torch.stack(channels, dim=0).to(dtype=torch.float32)
    if image.shape != (2, *TARGET_SIZE) or not torch.isfinite(image).all():
        raise RuntimeError(f"area32 produced an invalid image of shape {tuple(image.shape)}")
    return image


Pipeline = Callable[[np.ndarray, np.ndarray], torch.Tensor]

PIPELINES: dict[str, Pipeline] = {
    "bilinear32": arrays_to_tensor,
    "area32": area_tensor,
}


def control_tensor(fvp: np.ndarray, tvp: np.ndarray, plot_id: str, pipeline: Pipeline) -> torch.Tensor:
    """The C1 row-shuffled input, passed through ``pipeline``.

    Uses the same generator and order as ``psc_controls.row_shuffled_tensor`` (FvP
    first, then TvP), so with ``bilinear32`` it reproduces C1's training input exactly.
    """
    rng = candidate_rng(plot_id)
    return pipeline(shuffle_within_rows(fvp, rng), shuffle_within_rows(tvp, rng))
