#!/usr/bin/env python3
"""Research audit A07: how much did source leakage inflate EXP-008?

Compares, on the same 2,746-row manifest and the same ThreeClassCNN architecture:
  * EXP-008: joint AO327+GBNCC model, test split by `source_group` (seed 42; leaky:
    test shares pulsar sources with train) -> outputs/metrics/psc_multisurvey_eval_by_survey.json
  * EXP-009 E1/E2 (and C1): source-identity folds; out-of-fold three-class arg-max accuracy and
    collapsed pulsar-vs-rest row ROC-AUC, mean over 3 assignments (from A01 table + run logits)
Caveat: the training recipes differ (EXP-008: one model, 25 epochs chosen on val; EXP-009: 15
runs per arm, best of 40 epochs), so the gap bounds, but does not isolate, the leakage effect.
Output: research_audit/results/a07_leakage_contrast.json
Run:    .venv/bin/python research_audit/scripts/a07_leakage_contrast.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

REPO = Path(__file__).resolve().parents[2]
CLASSES = ("known_pulsar", "rfi", "noise")


def main():
    rows = list(csv.DictReader(open(REPO / "research_audit/private/oof_rows.csv")))
    idx = {r["plot_id"]: i for i, r in enumerate(rows)}
    survey = np.array([r["survey"] for r in rows]); cat = np.array([r["category"] for r in rows])
    y3 = np.array([CLASSES.index(c) for c in cat])
    out = {"exp008_leaky": {}, "exp009_source_independent": {}}
    e8 = json.loads((REPO / "outputs/metrics/psc_multisurvey_eval_by_survey.json").read_text())
    for s in ("ao327", "gbncc"):
        b = e8["by_survey"][s]
        out["exp008_leaky"][s] = {"three_class_accuracy": b["three_class"]["accuracy"],
                                 "binary_collapsed_roc_auc": b["binary_collapsed"].get("roc_auc"),
                                 "n_test": b["three_class"].get("n", b["three_class"].get("support_total"))}
    runs = REPO / "outputs/exp009/runs"
    for arm in ("E1", "E2", "C1"):
        pred = np.full((3, len(rows)), -1)
        for d in runs.iterdir():
            if not d.name.startswith(arm + "_"):
                continue
            md = json.loads((d / "metadata.json").read_text())
            a = md["assignment"]
            for r in csv.DictReader(open(d / "scores.csv")):
                if r["split"] == "test":
                    lg = [float(r["logit_known_pulsar"]), float(r["logit_rfi"]), float(r["logit_noise"])]
                    pred[a, idx[r["plot_id"]]] = int(np.argmax(lg))
        S = dict(np.load(REPO / "research_audit/private/oof_scores.npz"))[arm]
        res = {}
        for s in ("ao327", "gbncc"):
            m = survey == s
            acc = [float(np.mean(pred[a, m] == y3[m])) for a in range(3)]
            auc = [float(roc_auc_score(y3[m] == 0, S[a, m])) for a in range(3)]
            res[s] = {"three_class_accuracy_mean": float(np.mean(acc)), "by_assignment": acc,
                      "binary_collapsed_roc_auc_mean": float(np.mean(auc)), "n_rows": int(m.sum())}
        out["exp009_source_independent"][arm] = res
    (REPO / "research_audit/results/a07_leakage_contrast.json").write_text(json.dumps(out, indent=2, default=str) + "\n")
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
