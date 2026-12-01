"""EXP-009 source-level evaluation with EXP-010's within/cross-shape split, for any scores.

``models`` maps a name to a ``(assignments, rows)`` array (NaN where a row is not
scored); every row of an evaluated population must be scored. Intervals follow
EXP-009: paired bootstrap over sources and negative units, plus between-assignment
widening.
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from src.geometry_audit import build_shape_population, paired_shape_bootstrap, point_statistics
from src.psc_source_metrics import build_population, combined_interval, fpr_at_source_recall, one_detection_random_auc, one_detection_strongest_auc

STATS = ("T", "W", "X")


def _interval(point, draws, by_assignment, level):
    keep = ~np.isnan(draws)
    if not keep.any() or not np.isfinite(point):  # e.g. no shape-matched pairs in a subsample
        return {"value": float(point), "low": float("nan"), "high": float("nan")}
    low, high = combined_interval(point, draws[keep], list(by_assignment), level)
    return {"value": float(point), "low": low, "high": high}


def evaluate_population(records, masks, models: dict, contrasts: list[tuple[str, str]] = (), n_boot: int = 2000, seed: int = 0, level: float = 0.95, sigma=None) -> dict:
    positive, negative = masks
    population = build_population(records, positive, negative)
    shape_population = build_shape_population(records, positive, negative)
    rng = np.random.default_rng(seed)
    negatives = population.negative_rows
    points = {name: point_statistics(s, shape_population) for name, s in models.items()}
    draws = paired_shape_bootstrap(models, shape_population, n_boot=n_boot, seed=seed) if n_boot else None
    table = {}
    for name, score_sets in models.items():
        e = {}
        for i, stat in enumerate(STATS):
            by_a = points[name][:, i]
            point = float(np.nanmean(by_a))
            e[stat] = _interval(point, draws[name][:, i], by_a, level) if draws is not None else {"value": point}
        e["fpr_at_90"] = float(np.mean([fpr_at_source_recall(s, population.sources, negatives, rng) for s in score_sets]))
        e["one_random"] = float(np.mean([one_detection_random_auc(s, population.sources, negatives, rng) for s in score_sets]))
        if sigma is not None:
            e["one_strongest"] = float(np.mean([one_detection_strongest_auc(s, population.sources, negatives, sigma) for s in score_sets]))
        meds = [np.array([np.median(s[r]) for r in population.sources]) for s in score_sets]
        e["source_pr_auc"] = float(np.mean([average_precision_score(np.r_[np.ones(len(m)), np.zeros(len(negatives))], np.r_[m, s[negatives]]) for m, s in zip(meds, score_sets)]))
        table[name] = e
    out = {"sources": len(population.sources), "negative_units": len(population.negatives), "shape_matched_units": int(np.isin(shape_population.unit_key, list(shape_population.matched_keys())).sum()), "models": table, "contrasts": {}}
    if draws is not None:
        for a, b in contrasts:
            c = {}
            for i, stat in enumerate(STATS):
                by_a = points[a][:, i] - points[b][:, i]
                d = _interval(float(np.nanmean(by_a)), draws[a][:, i] - draws[b][:, i], by_a, level)
                d["reading"] = "better" if d["low"] > 0 else "worse" if d["high"] < 0 else "no difference shown"
                c[stat] = d
            out["contrasts"][f"{a} - {b}"] = c
    return out


def row_level(records, models: dict, survey_value: str) -> dict:
    rows = np.array([r["survey"] == survey_value for r in records])
    y = np.array([r["category"] == "known_pulsar" for r in records], dtype=int)
    out = {}
    for name, sets in models.items():
        aucs, aps = [], []
        for s in sets:
            m = rows & ~np.isnan(s)
            aucs.append(roc_auc_score(y[m], s[m]))
            aps.append(average_precision_score(y[m], s[m]))
        out[name] = {"roc_auc": float(np.mean(aucs)), "pr_auc": float(np.mean(aps))}
    return out
