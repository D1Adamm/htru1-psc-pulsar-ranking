"""EXP-018 models: cross-fitted CNN ensemble, logistic stacker and boosted trees."""

from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from src.exp015.augment import augment
from src.exp015.models import build_model
from src.exp015.preprocess import preprocess
from src.exp018.dm_features import DM_SHAPE_FEATURES, dm_shape_features
from src.psc_features import IMAGE_FEATURES, image_features
from src.psc_features_v2 import NEW_FEATURES, new_features

CLASSES = ("known_pulsar", "rfi", "noise")
SPEC = {"resize": "area", "size": 32, "norm": "rownorm", "mask_channels": False}
AUG = {"phase": True, "freq": True}
EPOCHS, BATCH, LR = 25, 64, 1e-3
CNN_CLIP = 10.0
FEATURES = (*IMAGE_FEATURES, *NEW_FEATURES, *DM_SHAPE_FEATURES)
N_IMAGE = len(IMAGE_FEATURES) + len(NEW_FEATURES)
MODELS = ("A_image", "B_dm", "C_trees", "D_blend", "dm_only")


def candidate_inputs(payload: dict) -> tuple[np.ndarray, np.ndarray]:
    """``(features in FEATURES order, CNN input)`` of one PSC plot JSON payload."""
    fvp, tvp = np.asarray(payload["FvP"], float), np.asarray(payload["TvP"], float)
    values = {**image_features(fvp, tvp), **new_features(fvp, tvp), **dm_shape_features(payload)}
    return np.array([values[f] for f in FEATURES]), preprocess(fvp, tvp, SPEC)


def unit_of(rec: dict) -> tuple:
    if rec["category"] == "known_pulsar":
        return ("source", rec["survey"], rec["source_id"])
    if rec["category"] == "rfi":
        return ("night", rec["survey"], rec["night"])
    return ("obs", rec["obs"])


def row_weights(records: list[dict]) -> np.ndarray:
    """1/sqrt(rows in the unit), scaled so every survey-class pair has the same total. Mean 1."""
    units = [unit_of(r) for r in records]
    counts: dict = {}
    for u in units:
        counts[u] = counts.get(u, 0) + 1
    w = np.array([counts[u] ** -0.5 for u in units])
    cells = np.array([f"{r['survey']}/{r['category']}" for r in records])
    for c in np.unique(cells):
        w[cells == c] /= w[cells == c].sum()
    return w * len(w) / w.sum()


def train_cnn(x: np.ndarray, y: np.ndarray, w: np.ndarray, seed: int) -> torch.nn.Module:
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    net = build_model("baseline", 2, SPEC["size"])
    opt = torch.optim.Adam(net.parameters(), lr=LR, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EPOCHS)
    gen = torch.Generator().manual_seed(seed)
    xt, yt, wt = torch.from_numpy(x), torch.from_numpy(y), torch.from_numpy(w.astype(np.float32))
    net.train()
    for _ in range(EPOCHS):
        for idx in torch.randperm(len(xt), generator=gen).split(BATCH):
            batch = augment(xt[idx], AUG, 0.25, gen)
            opt.zero_grad(set_to_none=True)
            (F.cross_entropy(net(batch), yt[idx], reduction="none") * wt[idx]).mean().backward()
            opt.step()
        sched.step()
    return net.eval()


def log_odds(logits: np.ndarray) -> np.ndarray:
    logits = np.asarray(logits, dtype=np.float64)
    return logits[:, 0] - np.logaddexp(logits[:, 1], logits[:, 2])


@torch.no_grad()
def cnn_score(net: torch.nn.Module, x: np.ndarray) -> np.ndarray:
    logits = torch.cat([net(b) for b in torch.from_numpy(x).split(256)]).numpy()
    return np.clip(log_odds(logits), -CNN_CLIP, CNN_CLIP)


def _columns(features: np.ndarray, cnn: np.ndarray) -> dict[str, np.ndarray]:
    return {
        "A_image": np.c_[cnn, features[:, :N_IMAGE]],
        "B_dm": np.c_[cnn, features],
        "dm_only": features[:, N_IMAGE:],
    }


def fit(features: np.ndarray, images: np.ndarray, records: list[dict], folds: np.ndarray, seed: int) -> dict:
    y = np.array([CLASSES.index(r["category"]) for r in records])
    w = row_weights(records)
    cnn, nets = np.zeros(len(y)), []
    for j, f in enumerate(np.unique(folds)):
        held = folds == f
        net = train_cnn(images[~held], y[~held], w[~held], seed + j)
        cnn[held] = cnn_score(net, images[held])
        nets.append(net)
    out = {"nets": nets, "linear": {}}
    for name, X in _columns(features, cnn).items():
        scaler = StandardScaler().fit(X)
        out["linear"][name] = (scaler, LogisticRegression(C=1.0, max_iter=5000).fit(scaler.transform(X), y, sample_weight=w))
    out["trees"] = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_depth=3, min_samples_leaf=20, l2_regularization=1.0, random_state=seed).fit(features, y, sample_weight=w)
    return out


def predict(fitted: dict, features: np.ndarray, images: np.ndarray) -> dict[str, np.ndarray]:
    cnn = np.mean([cnn_score(n, images) for n in fitted["nets"]], axis=0)
    X = _columns(features, cnn)
    out = {n: log_odds(m.predict_log_proba(s.transform(X[n]))) for n, (s, m) in fitted["linear"].items()}
    out["C_trees"] = log_odds(np.log(np.clip(fitted["trees"].predict_proba(features), 1e-9, None)))
    out["D_blend"] = (out["B_dm"] + out["C_trees"]) / 2
    return out
