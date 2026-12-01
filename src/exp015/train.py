"""EXP-015 Track A configurations and the training loop.

With no augmentation and the base spec/architecture, ``train_run`` does exactly what
``scripts/train_exp009.py`` ``train_run`` does: same seed handling, model init, loss,
optimizer, loader order and epoch selection. The base gate checks this.
"""

from __future__ import annotations

import time

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from src.datasets.psc_dataset import class_weights
from src.exp015.augment import augment
from src.exp015.models import build_model
from src.exp015.preprocess import BASE_SPEC, mask_level, n_channels
from src.models.three_class_head import NUM_CLASSES

EPOCHS = 40
BATCH_SIZE = 32
LEARNING_RATE = 1e-3
AUG_SEED_OFFSET = 7919

_AREA32_RN = {"resize": "area", "size": 32, "norm": "rownorm", "mask_channels": False}
ALL_AUG = {"phase": True, "freq": True, "mask": True}

CONFIGS: dict[str, dict] = {
    "base": {"spec": BASE_SPEC, "aug": {}, "arch": "baseline"},
    "area": {"spec": {**BASE_SPEC, "resize": "area"}, "aug": {}, "arch": "baseline"},
    "rownorm": {"spec": {**BASE_SPEC, "norm": "rownorm"}, "aug": {}, "arch": "baseline"},
    "area_rownorm": {"spec": _AREA32_RN, "aug": {}, "arch": "baseline"},
    "maskch": {"spec": {**_AREA32_RN, "mask_channels": True}, "aug": {}, "arch": "baseline"},
    "aug_phase": {"spec": BASE_SPEC, "aug": {"phase": True}, "arch": "baseline"},
    "aug_freq": {"spec": BASE_SPEC, "aug": {"freq": True}, "arch": "baseline"},
    "aug_mask": {"spec": BASE_SPEC, "aug": {"mask": True}, "arch": "baseline"},
    "aug_all": {"spec": BASE_SPEC, "aug": ALL_AUG, "arch": "baseline"},
    "res64": {"spec": {"resize": "area", "size": 64, "norm": "minmax", "mask_channels": False}, "aug": {}, "arch": "baseline"},
    "pcnn": {"spec": BASE_SPEC, "aug": {}, "arch": "phasecnn"},
    "robust": {"spec": _AREA32_RN, "aug": ALL_AUG, "arch": "baseline"},
    "robust_pcnn": {"spec": _AREA32_RN, "aug": ALL_AUG, "arch": "phasecnn"},
    "robust_pcnn64": {"spec": {**_AREA32_RN, "size": 64}, "aug": ALL_AUG, "arch": "phasecnn"},
    "robust_pcnn_mask": {"spec": {**_AREA32_RN, "mask_channels": True}, "aug": ALL_AUG, "arch": "phasecnn"},
}
SCREEN_CONFIGS = [c for c in CONFIGS if c != "base"]


def make_model(cfg: dict) -> nn.Module:
    return build_model(cfg["arch"], n_channels(cfg["spec"]), cfg["spec"]["size"])


@torch.no_grad()
def logits_of(model: nn.Module, images: torch.Tensor) -> torch.Tensor:
    model.eval()
    return torch.cat([model(b) for b in images.split(BATCH_SIZE)])


def train_run(cfg: dict, images: torch.Tensor, labels: torch.Tensor, splits: dict, seed: int, epochs: int = EPOCHS) -> dict:
    started = time.perf_counter()
    torch.manual_seed(seed)
    model = make_model(cfg)
    train_images, train_labels = images[splits["train"]], labels[splits["train"]]
    val_images, val_labels = images[splits["val"]], labels[splits["val"]]
    weights = class_weights(train_labels.tolist(), NUM_CLASSES)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=LEARNING_RATE)
    generator = torch.Generator().manual_seed(seed)
    aug_generator = torch.Generator().manual_seed(seed + AUG_SEED_OFFSET)
    loader = DataLoader(TensorDataset(train_images, train_labels), batch_size=BATCH_SIZE, shuffle=True, generator=generator)
    level = mask_level(cfg["spec"])
    log, best = [], (-1.0, 0, None)
    for epoch in range(1, epochs + 1):
        model.train()
        total, batches = 0.0, 0
        for batch, target in loader:
            if cfg["aug"]:
                batch = augment(batch, cfg["aug"], level, aug_generator)
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(batch), target)
            loss.backward()
            optimizer.step()
            total += float(loss.item())
            batches += 1
        train_acc = float((logits_of(model, train_images).argmax(1) == train_labels).float().mean())
        val_acc = float((logits_of(model, val_images).argmax(1) == val_labels).float().mean())
        log.append({"epoch": epoch, "train_loss": total / max(batches, 1), "train_accuracy": train_acc, "val_accuracy": val_acc})
        if val_acc > best[0]:
            best = (val_acc, epoch, {k: v.detach().clone() for k, v in model.state_dict().items()})
    model.load_state_dict(best[2])
    return {
        "state": best[2],
        "log": log,
        "best_epoch": best[1],
        "best_val_accuracy": best[0],
        "val_logits": logits_of(model, images[splits["val_scored"]]).numpy(),
        "test_logits": logits_of(model, images[splits["test"]]).numpy(),
        "seconds": time.perf_counter() - started,
        "parameters": int(sum(p.numel() for p in model.parameters())),
    }


def pulsar_log_odds(logits: np.ndarray) -> np.ndarray:
    logits = np.asarray(logits, dtype=np.float64)
    return logits[..., 0] - np.logaddexp(logits[..., 1], logits[..., 2])
