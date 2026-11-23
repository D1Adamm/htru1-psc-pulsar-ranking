"""Shape-aware ranking metrics and the shape probe for EXP-010.

A pulsar and an RFI candidate "share a shape" when their native arrays have the same
geometry key, ``(subbands, subints, phase_bins)``. Splitting pulsar-vs-RFI pairs by
that key separates ranking that could come from shape (cross-shape pairs) from
ranking that cannot (within-shape pairs): a score that knows only the key gets
exactly 0.5 within shape.

Units follow EXP-009 (``src/psc_source_metrics.py``): a pulsar source contributes
its median score, negatives are rows, and resampling draws whole sources and RFI
nights. For the shape split a source contributes one median per key it was seen in.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.psc_source_metrics import build_population

STATISTICS = ("T", "W", "X")


def geometry_key(record: dict) -> tuple[int, int, int]:
    """``(subbands, subints, phase_bins)`` from a candidate record."""
    return (int(record["subbands"]), int(record["subints"]), int(record["phase_bins"]))


@dataclass
class ShapePopulation:
    """Pulsar sources split by shape, plus negative units (RFI nights or noise obs).

    ``source_units[s]`` lists the unit ids of source ``s``; unit ``u`` covers rows
    ``unit_rows[u]`` and has shape code ``unit_key[u]``. ``row_key`` holds every row's
    shape code, so negative rows can be matched to pulsar units.
    """

    source_rows: list[np.ndarray]
    source_units: list[np.ndarray]
    unit_rows: list[np.ndarray]
    unit_key: np.ndarray
    negatives: list[np.ndarray]
    row_key: np.ndarray

    def matched_keys(self) -> set[int]:
        negative_keys = set(self.row_key[np.concatenate(self.negatives)].tolist())
        return set(self.unit_key.tolist()) & negative_keys


def build_shape_population(
    records: list[dict], positive_mask: np.ndarray, negative_mask: np.ndarray
) -> ShapePopulation:
    keys = [geometry_key(r) for r in records]
    codes = {k: i for i, k in enumerate(sorted(set(keys)))}
    row_key = np.array([codes[k] for k in keys])
    base = build_population(records, positive_mask, negative_mask)
    source_units, unit_rows, unit_key = [], [], []
    for rows in base.sources:
        ids = []
        for code in sorted(set(row_key[rows].tolist())):
            ids.append(len(unit_rows))
            unit_rows.append(rows[row_key[rows] == code])
            unit_key.append(code)
        source_units.append(np.array(ids))
    return ShapePopulation(
        source_rows=base.sources,
        source_units=source_units,
        unit_rows=unit_rows,
        unit_key=np.array(unit_key),
        negatives=base.negatives,
        row_key=row_key,
    )


def concordant(positive: np.ndarray, negative: np.ndarray) -> float:
    """Pairs where the positive scores higher, ties counting half (Mann-Whitney U)."""
    if len(positive) == 0 or len(negative) == 0:
        return 0.0
    ranks = rankdata(np.r_[positive, negative])
    n_pos = len(positive)
    return float(ranks[:n_pos].sum() - n_pos * (n_pos + 1) / 2)


def split_aucs(
    source_medians: np.ndarray,
    unit_medians: np.ndarray,
    unit_key: np.ndarray,
    negative_scores: np.ndarray,
    negative_key: np.ndarray,
) -> tuple[float, float, float]:
    """``(T, W, X)``: overall typical AUC, within-shape AUC, cross-shape AUC.

    ``W`` or ``X`` is NaN when no pair of that kind exists.
    """
    t = concordant(source_medians, negative_scores) / (len(source_medians) * len(negative_scores))
    total_pairs = len(unit_medians) * len(negative_scores)
    total = concordant(unit_medians, negative_scores)
    within, within_pairs = 0.0, 0
    for code in np.intersect1d(unit_key, negative_key):
        pos = unit_medians[unit_key == code]
        neg = negative_scores[negative_key == code]
        within += concordant(pos, neg)
        within_pairs += len(pos) * len(neg)
    w = within / within_pairs if within_pairs else float("nan")
    cross_pairs = total_pairs - within_pairs
    x = (total - within) / cross_pairs if cross_pairs else float("nan")
    return float(t), float(w), float(x)


def unit_medians(score_sets: np.ndarray, population: ShapePopulation) -> tuple[np.ndarray, np.ndarray]:
    """Per-assignment medians: ``(assignments, sources)`` and ``(assignments, units)``."""
    sources = np.array([[np.median(s[rows]) for rows in population.source_rows] for s in score_sets])
    units = np.array([[np.median(s[rows]) for rows in population.unit_rows] for s in score_sets])
    return sources, units


def _check_scored(name: str, score_sets: np.ndarray, population: ShapePopulation) -> None:
    rows = np.concatenate(population.source_rows + population.negatives)
    if np.isnan(score_sets[:, rows]).any():
        raise ValueError(f"{name} has unscored rows in this population")


def point_statistics(score_sets: np.ndarray, population: ShapePopulation) -> np.ndarray:
    """``(assignments, 3)`` array of T, W, X on the full population."""
    _check_scored("scores", score_sets, population)
    sources, units = unit_medians(score_sets, population)
    negatives = np.concatenate(population.negatives)
    return np.array(
        [
            split_aucs(sources[a], units[a], population.unit_key, s[negatives], population.row_key[negatives])
            for a, s in enumerate(score_sets)
        ]
    )


def paired_shape_bootstrap(
    models: dict[str, np.ndarray],
    population: ShapePopulation,
    n_boot: int = 2000,
    seed: int = 10010,
) -> dict[str, np.ndarray]:
    """``{model: (n_boot, 3)}`` of T, W, X averaged over assignments, on shared draws.

    Medians are unit-level, so they are computed once; each draw only picks units.
    """
    for name, score_sets in models.items():
        _check_scored(name, score_sets, population)
    medians = {name: unit_medians(s, population) for name, s in models.items()}
    rng = np.random.default_rng(seed)
    n_sources, n_negatives = len(population.source_rows), len(population.negatives)
    draws = {name: np.zeros((n_boot, 3)) for name in models}
    for b in range(n_boot):
        source_draw = rng.integers(0, n_sources, n_sources)
        negative_draw = rng.integers(0, n_negatives, n_negatives)
        units = np.concatenate([population.source_units[i] for i in source_draw])
        negative_rows = np.concatenate([population.negatives[i] for i in negative_draw])
        negative_key = population.row_key[negative_rows]
        for name, score_sets in models.items():
            sources_med, units_med = medians[name]
            values = [
                split_aucs(
                    sources_med[a][source_draw],
                    units_med[a][units],
                    population.unit_key[units],
                    s[negative_rows],
                    negative_key,
                )
                for a, s in enumerate(score_sets)
            ]
            draws[name][b] = np.mean(values, axis=0)
    return draws


# --- Shape probe ------------------------------------------------------------


def make_probe() -> object:
    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))


def eligible_values(target: np.ndarray, min_rows: int = 20) -> np.ndarray:
    values, counts = np.unique(target, return_counts=True)
    return values[counts >= min_rows]


def out_of_fold_predictions(
    features: np.ndarray, target: np.ndarray, rows: np.ndarray, folds: np.ndarray, binary: bool
) -> np.ndarray:
    """Predict each row in ``rows`` from a probe fit on the other four folds."""
    out = np.full(len(target), np.nan, dtype=object if not binary else float)
    for k in np.unique(folds[rows]):
        train = rows[folds[rows] != k]
        test = rows[folds[rows] == k]
        probe = make_probe().fit(features[train], target[train])
        out[test] = probe.predict_proba(features[test])[:, 1] if binary else probe.predict(features[test])
    return out


def probe_score(
    features: np.ndarray, target: np.ndarray, rows: np.ndarray, folds: np.ndarray, binary: bool
) -> dict[str, float]:
    """Balanced accuracy (multiclass) or AUC (binary), with the chance level and excess."""
    predictions = out_of_fold_predictions(features, target, rows, folds, binary)
    if binary:
        score = float(roc_auc_score(target[rows].astype(int), predictions[rows].astype(float)))
        chance = 0.5
    else:
        score = float(balanced_accuracy_score(target[rows], predictions[rows].astype(target.dtype)))
        chance = 1.0 / len(np.unique(target[rows]))
    return {"score": score, "chance": chance, "excess": score - chance}
