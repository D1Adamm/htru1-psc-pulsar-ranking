"""Training-time augmentation on preprocessed batches (B, C, H, W) for EXP-015 Track A.

Channel 0 = FvP, 1 = TvP, and (if present) 2 = FvP mask, 3 = TvP mask.

``phase``  roll every channel by the same random number of phase bins (pulse phase is arbitrary)
``freq``   reverse FvP's row order with probability 0.5 (an aligned pulse is unchanged)
``mask``   with probability 0.5 each, blank a random contiguous block of FvP rows and a random
           set of TvP rows, in every class, so masking stops carrying class information
"""

from __future__ import annotations

import torch


def augment(x: torch.Tensor, flags: dict, level: float, generator: torch.Generator) -> torch.Tensor:
    x = x.clone()
    b, c, h, w = x.shape
    if flags.get("phase"):
        shifts = torch.randint(0, w, (b,), generator=generator)
        for i in range(b):
            x[i] = torch.roll(x[i], int(shifts[i]), dims=-1)
    if flags.get("freq"):
        flip = torch.rand(b, generator=generator) < 0.5
        for i in torch.where(flip)[0].tolist():
            x[i, 0] = torch.flip(x[i, 0], dims=[0])
            if c == 4:
                x[i, 2] = torch.flip(x[i, 2], dims=[0])
    if flags.get("mask"):
        for i in range(b):
            if torch.rand(1, generator=generator) < 0.5:
                height = int(torch.randint(max(1, h // 16), max(2, h // 4) + 1, (1,), generator=generator))
                start = int(torch.randint(0, h - height + 1, (1,), generator=generator))
                x[i, 0, start:start + height] = level
                if c == 4:
                    x[i, 2, start:start + height] = 1.0
            if torch.rand(1, generator=generator) < 0.5:
                rows = torch.rand(h, generator=generator) < float(torch.empty(1).uniform_(0.25, 0.5, generator=generator))
                x[i, 1, rows] = level
                if c == 4:
                    x[i, 3, rows] = 1.0
    return x
