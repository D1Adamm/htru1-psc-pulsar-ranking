"""EXP-018 Stage 2 metrics on fresh plots, per survey and per definition of truth."""

from __future__ import annotations

import math

import numpy as np

MATCHED = ("psr_new_source", "psr_used_source")
GRADE = {"p": "pulsar", "r": "rfi", "n": "noise"}


def truth(row: dict, grade: str, kind: str) -> str | None:
    """``pulsar``, ``rfi``, ``noise`` or None under ``tab``, ``blind`` or ``agree``."""
    tab = "pulsar" if row["kind"] in MATCHED else row["tab"] if row["tab"] in ("rfi", "noise") else None
    eye = GRADE.get(grade)
    if kind == "tab":
        return tab
    if kind == "blind":
        return eye
    same = tab is not None and eye is not None and (tab == "pulsar") == (eye == "pulsar")
    return tab if same else None


def recall_threshold(pos: np.ndarray, recall: float = 0.9) -> float:
    """Highest score that at least ``recall`` of ``pos`` reach."""
    return float(np.sort(pos)[::-1][math.ceil(recall * len(pos)) - 1])


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    d = pos[:, None] - neg[None, :]
    return float((d > 0).mean() + 0.5 * (d == 0).mean())


def one(s: np.ndarray, pos: np.ndarray, neg: np.ndarray, new: np.ndarray) -> dict:
    cut90, cut95 = recall_threshold(s[pos]), np.quantile(s[neg], 0.95)
    return {
        "auc": auc(s[pos], s[neg]),
        "false_positives_at_90_recall": int((s[neg] >= cut90).sum()),
        "pulsars_above_95th_pct_of_negatives": int((s[pos] > cut95).sum()),
        "new_source_pulsars_above_95th_pct": int((s[pos & new] > cut95).sum()),
    }


def summarise(s: np.ndarray, pos, neg, new) -> dict:
    """Mean over instances for a 2-D ``s`` (instances x plots)."""
    rows = [one(x, pos, neg, new) for x in np.atleast_2d(s)]
    return {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}


def auc_difference_interval(a, b, pos, neg, units: np.ndarray, n: int = 2000, seed: int = 18) -> list[float]:
    """95% interval of AUC(a) - AUC(b), resampling whole sources, nights or observations."""
    rng = np.random.default_rng(seed)
    pu, nu = [[np.where(m & (units == u))[0] for u in np.unique(units[m])] for m in (pos, neg)]
    draws = []
    for _ in range(n):
        i, j = [np.concatenate([g[k] for k in rng.integers(len(g), size=len(g))]) for g in (pu, nu)]
        draws.append(auc(a[i], a[j]) - auc(b[i], b[j]))
    return [float(x) for x in np.quantile(draws, [0.025, 0.975])]
