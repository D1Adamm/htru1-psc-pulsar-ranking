"""EXP-018 Stage 1 metrics, per survey."""

from __future__ import annotations

import numpy as np

from src.psc_source_metrics import build_population, combined_interval, paired_bootstrap, typical_detection_auc

SELECTABLE = ("A_image", "B_dm", "C_trees", "D_blend")  # simplest first
TIE = 0.005


def recall_at_fpr(scores: np.ndarray, pos: np.ndarray, neg: np.ndarray, sources, fpr: float = 0.05) -> tuple[float, float]:
    """``(share of pulsar rows, share of sources by median score)`` above the negatives' 1 - fpr quantile."""
    cut = np.quantile(scores[neg], 1 - fpr)
    return float((scores[pos] > cut).mean()), float(np.mean([np.median(scores[s]) > cut for s in sources]))


def stage1(records: list[dict], scores: dict[str, np.ndarray], n_boot: int = 1000, seed: int = 18) -> dict:
    ok = np.array([not r["label_uncertain"] for r in records])
    cat = np.array([r["category"] for r in records])
    survey = np.array([r["survey"] for r in records])
    out: dict = {"surveys": {}}
    for s in ("ao327", "gbncc"):
        here = ok & (survey == s)
        pos = here & (cat == "known_pulsar")
        block = {}
        for label, negs in (("vs_rfi", ("rfi",)), ("vs_noise", ("noise",)), ("vs_rfi_noise", ("rfi", "noise"))):
            neg = here & np.isin(cat, negs)
            pop = build_population(records, pos, neg)
            draws = paired_bootstrap(scores, pop, n_boot=n_boot, seed=seed, tie_draws=1)
            by = {n: [typical_detection_auc(x, pop.sources, pop.negative_rows) for x in v] for n, v in scores.items()}
            t = {}
            for n in scores:
                point = float(np.mean(by[n]))
                rec = np.mean([recall_at_fpr(x, pos, neg, pop.sources) for x in scores[n]], axis=0)
                t[n] = {"T": point, "T_95": combined_interval(point, draws[n][:, 0], by[n]), "recall_rows_at_5pct_fp": float(rec[0]), "recall_sources_at_5pct_fp": float(rec[1])}
                if n != "current":
                    diff = [x - y for x, y in zip(by[n], by["current"])]
                    t[n]["T_minus_current"] = float(np.mean(diff))
                    t[n]["T_minus_current_95"] = combined_interval(float(np.mean(diff)), draws[n][:, 0] - draws["current"][:, 0], diff)
            block[label] = {"pulsar_rows": int(pos.sum()), "sources": len(pop.sources), "negative_rows": int(neg.sum()), "negative_units": len(pop.negatives), "models": t}
        out["surveys"][s] = block
    mean_t = {n: float(np.mean([out["surveys"][s]["vs_rfi_noise"]["models"][n]["T"] for s in out["surveys"]])) for n in SELECTABLE}
    best = max(mean_t.values())
    out["selection"] = {"mean_T": mean_t, "chosen": next(n for n in SELECTABLE if mean_t[n] >= best - TIE)}
    return out
