#!/usr/bin/env python3
"""Research audit A03: uncertainty intervals and ranking-utility numbers for EXP-001 (HTRU1
test batch) and EXP-002 (150 labelled AO327 candidates, HTRU1 binary CNN, no fine-tuning).

Inputs (read-only):
  outputs/predictions/htru1_test_predictions.csv   (true_label 1 = pulsar, pulsar_probability)
  outputs/predictions/psc_ranked_candidates.csv     (label, source_category, source_group, score)
Method:
  * EXP-001: recompute ROC-AUC, PR-AUC, F1@0.5; 2,000-draw stratified row bootstrap (HTRU1
    rows are treated as independent; HTRU1 does not expose source identity, so repeat
    detections of one pulsar cannot be clustered: intervals may be too narrow).
    Workload: share of the test batch a reviewer reads to reach 90/95/99/100% recall.
  * EXP-002: AUC pulsar vs noise and pulsar vs RFI, row bootstrap and a cluster bootstrap
    over source_group (the only grouping available in the v1 manifest; it does not capture
    identity, see experiments/exp005_exp008_corrections.md). Also the best-threshold
    balanced accuracy and the duty-cycle comparison is left to EXP-003's own record.
Output: research_audit/results/a03_htru1_exp002.json (aggregate only)
Run: .venv/bin/python research_audit/scripts/a03_htru1_exp002_intervals.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score

REPO = Path(__file__).resolve().parents[2]
RES = REPO / "research_audit" / "results"
B = 2000


def ci(draws):
    d = np.asarray(draws)
    d = d[np.isfinite(d)]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def main():
    rng = np.random.default_rng(486)
    out = {}
    # EXP-001
    rows = list(csv.DictReader(open(REPO / "outputs/predictions/htru1_test_predictions.csv")))
    y = np.array([int(r["true_label"]) for r in rows])
    p = np.array([float(r["pulsar_probability"]) for r in rows])
    pos, neg = np.where(y == 1)[0], np.where(y == 0)[0]
    auc, ap, f1 = roc_auc_score(y, p), average_precision_score(y, p), f1_score(y, p >= 0.5)
    da, dp, df = [], [], []
    for _ in range(B):
        i = np.r_[rng.choice(pos, len(pos)), rng.choice(neg, len(neg))]
        da.append(roc_auc_score(y[i], p[i])), dp.append(average_precision_score(y[i], p[i])), df.append(f1_score(y[i], p[i] >= 0.5))
    order = np.argsort(-p)
    cum = np.cumsum(y[order]) / y.sum()
    work = {f"share_of_batch_for_{int(r*100)}pct_recall": float((np.argmax(cum >= r) + 1) / len(y)) for r in (0.5, 0.8, 0.9, 0.95, 0.99, 1.0)}
    out["exp001_htru1_test"] = {"n": len(y), "n_pulsars": int(y.sum()), "prevalence": float(y.mean()),
                                "roc_auc": float(auc), "roc_auc_95ci": ci(da), "pr_auc": float(ap), "pr_auc_95ci": ci(dp),
                                "f1_at_0.5": float(f1), "f1_95ci": ci(df), **work,
                                "note": "row bootstrap, stratified by class; repeat detections cannot be clustered"}
    # EXP-002
    rows = [r for r in csv.DictReader(open(REPO / "outputs/predictions/psc_ranked_candidates.csv")) if r["score"]]
    cat = np.array([r["source_category"] for r in rows])
    s = np.array([float(r["logit"]) for r in rows])
    grp = np.array([r["source_group"] for r in rows])
    e2 = {"n_scored": len(rows), "counts": {c: int((cat == c).sum()) for c in np.unique(cat)}}
    for neg_name in ("noise", "rfi"):
        m = (cat == "known_pulsar") | (cat == neg_name)
        yy = (cat[m] == "known_pulsar").astype(int)
        ss, gg = s[m], grp[m]
        a = roc_auc_score(yy, ss)
        pi, ni = np.where(yy == 1)[0], np.where(yy == 0)[0]
        rb = [roc_auc_score(yy[i], ss[i]) for i in (np.r_[rng.choice(pi, len(pi)), rng.choice(ni, len(ni))] for _ in range(B))]
        ug = np.unique(gg)
        cb = []
        for _ in range(B):
            pick = rng.choice(ug, len(ug))
            i = np.concatenate([np.where(gg == u)[0] for u in pick])
            if len(np.unique(yy[i])) == 2:
                cb.append(roc_auc_score(yy[i], ss[i]))
        e2[f"pulsar_vs_{neg_name}"] = {"auc": float(a), "row_bootstrap_95ci": ci(rb), "source_group_cluster_bootstrap_95ci": ci(cb),
                                       "n_groups": int(len(ug)), "n_pos": int(len(pi)), "n_neg": int(len(ni))}
    # threshold check reported in EXP-002: RFI scores vs pulsar scores
    sc = np.array([float(r["score"]) for r in rows])
    e2["min_rfi_score"] = float(sc[cat == "rfi"].min())
    e2["pulsars_below_min_rfi_score"] = int((sc[cat == "known_pulsar"] < sc[cat == "rfi"].min()).sum())
    out["exp002_ao327_htru1_cnn"] = e2
    RES.mkdir(parents=True, exist_ok=True)
    (RES / "a03_htru1_exp002.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
