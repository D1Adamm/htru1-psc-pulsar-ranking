"""Model architectures for EXP-015 Track A.

``baseline``  The ThreeClassCNN layout (two conv blocks, dense head). Exactly
              ThreeClassCNN for 2 channels at 32x32; otherwise the same layers with the
              input channels and dense size adapted.
``phasecnn``  Three conv blocks with circular padding along phase and zero padding along
              frequency/time, then global average and max pooling. Pooling over phase makes it
              insensitive to where the pulse sits; it has far fewer parameters (~24k).
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

from src.models.three_class_head import NUM_CLASSES, ThreeClassCNN


class GenericBaseline(nn.Module):
    def __init__(self, in_ch: int, size: int) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(in_ch, 16, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(16, 32, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
        )
        side = size // 4
        self.classifier = nn.Sequential(nn.Flatten(), nn.Linear(32 * side * side, 128), nn.ReLU(), nn.Dropout(0.3), nn.Linear(128, NUM_CLASSES))

    def forward(self, x):
        return self.classifier(self.features(x))


class PhaseConv(nn.Module):
    """3x3 conv with circular padding along phase (width) and zeros along rows (height)."""

    def __init__(self, cin: int, cout: int) -> None:
        super().__init__()
        self.conv = nn.Conv2d(cin, cout, 3, padding=0)

    def forward(self, x):
        x = F.pad(x, (1, 1, 0, 0), mode="circular")
        x = F.pad(x, (0, 0, 1, 1))
        return self.conv(x)


class PhaseCNN(nn.Module):
    def __init__(self, in_ch: int) -> None:
        super().__init__()
        self.blocks = nn.Sequential(
            PhaseConv(in_ch, 16), nn.ReLU(), nn.MaxPool2d(2),
            PhaseConv(16, 32), nn.ReLU(), nn.MaxPool2d(2),
            PhaseConv(32, 64), nn.ReLU(),
        )
        self.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(128, NUM_CLASSES))

    def forward(self, x):
        h = self.blocks(x)
        pooled = torch.cat([h.mean(dim=(2, 3)), h.amax(dim=(2, 3))], dim=1)
        return self.head(pooled)


def build_model(arch: str, in_ch: int, size: int) -> nn.Module:
    if arch == "baseline":
        return ThreeClassCNN() if (in_ch == 2 and size == 32) else GenericBaseline(in_ch, size)
    if arch == "phasecnn":
        return PhaseCNN(in_ch)
    raise ValueError(f"unknown arch {arch}")
