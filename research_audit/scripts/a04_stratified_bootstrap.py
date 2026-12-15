#!/usr/bin/env python3
"""Research audit A04: cluster-bootstrap intervals for the period-stratified pulsar-vs-RFI
AUC found in A02 (exploratory; defined after EXP-009..016 results were known).

Question: when a pulsar row is compared only with RFI rows of similar period (same
log-period decile of the pooled pulsar+RFI rows of that survey), how well does each
method rank the pulsar higher? A score that mostly encodes period (directly, or through
array shape, which PRESTO ties to period) should fall toward 0.5.

Resampling: whole pulsar sources and whole RFI nights with replacement (EXP-009 units);
2,000 draws; per draw the stratified AUC is averaged over the 3 fold assignments.
Paired differences use the same draws. Bins are fixed from the full sample.

Inputs: research_audit/private/oof_rows.csv, oof_scores.npz (from A01)
Output: research_audit/results/a04_stratified_bootstrap.json
Run:    .venv/bin/python research_audit/scripts/a04_stratified_bootstrap.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
PRIV = REPO / "research_audit" / "private"
METHODS = ["E1", "E2", "C1", "duty_cnn_input", "duty_native", "forest_duty_dmc", "forest_period_dm",
           "forest_geometry_acquisition", "frozen_LR_v2", "frozen_hybrid_E2", "frozen_hybrid_area_rownorm_v1"]
CONTRASTS = [("E1", "duty_native"), ("E1", "C1"), ("frozen_hybrid_area_rownorm_v1", "duty_native"), ("frozen_hybrid_area_rownorm_v1", "forest_duty_dmc")]


def main(n_boot=2000, nbins=10):
    rows = list(csv.DictReader(open(PRIV / "oof_rows.csv")))
    S = dict(np.load(PRIV / "oof_scores.npz"))
    survey = np.array([r["survey"] for r in rows]); cat = np.array([r["category"] for r in rows])
    lp = np.log10(np.array([float(r["period_ms"]) for r in rows]))
    src = np.array([r["source_id"] for r in rows]); night = np.array([r["night"] for r in rows])
    rng = np.random.default_rng(4860)
    out = {"definition": f"pairs restricted to the same log-period bin ({nbins} quantile bins of pooled pulsar+RFI rows per survey)",
           "resampling": "pulsar sources and RFI nights with replacement", "n_boot": n_boot}
    for s in ("ao327", "gbncc"):
        pm = np.where((survey == s) & (cat == "known_pulsar"))[0]
        nm = np.where((survey == s) & (cat == "rfi"))[0]
        edges = np.quantile(lp[np.r_[pm, nm]], np.linspace(0, 1, nbins + 1))
        b = np.clip(np.searchsorted(edges, lp, side="right") - 1, 0, nbins - 1)
        shared_bins = set(b[pm]) & set(b[nm])
        pm = pm[np.isin(b[pm], list(shared_bins))]
        nm = nm[np.isin(b[nm], list(shared_bins))]
        psrc = {k: pm[src[pm] == k] for k in np.unique(src[pm])}
        nnight = {k: nm[night[nm] == k] for k in np.unique(night[nm])}

        def strat_auc(score, P, N):
            d = score[P][:, None] - score[N][None, :]
            same = b[P][:, None] == b[N][None, :]
            w = same.sum()
            return np.nan if w == 0 else (((d > 0) + 0.5 * (d == 0)) * same).sum() / w

        point = {m: float(np.mean([strat_auc(S[m][a], pm, nm) for a in range(3)])) for m in METHODS}
        draws = {m: [] for m in METHODS}
        pk, nk = list(psrc), list(nnight)
        for _ in range(n_boot):
            P = np.concatenate([psrc[k] for k in rng.choice(pk, len(pk))])
            N = np.concatenate([nnight[k] for k in rng.choice(nk, len(nk))])
            for m in METHODS:
                draws[m].append(np.mean([strat_auc(S[m][a], P, N) for a in range(3)]))
        res = {"pulsar_sources_in_shared_bins": len(pk), "rfi_nights_in_shared_bins": len(nk),
               "pulsar_rows": int(len(pm)), "rfi_rows": int(len(nm)),
               "same_bin_pairs": int((b[pm][:, None] == b[nm][None, :]).sum()), "methods": {}, "contrasts": {}}
        for m in METHODS:
            d = np.array(draws[m]); d = d[np.isfinite(d)]
            res["methods"][m] = {"value": point[m], "low": float(np.percentile(d, 2.5)), "high": float(np.percentile(d, 97.5))}
        for a_, b_ in CONTRASTS:
            d = np.array(draws[a_]) - np.array(draws[b_]); d = d[np.isfinite(d)]
            res["contrasts"][f"{a_} - {b_}"] = {"value": point[a_] - point[b_], "low": float(np.percentile(d, 2.5)), "high": float(np.percentile(d, 97.5))}
        out[s] = res
    (REPO / "research_audit" / "results" / "a04_stratified_bootstrap.json").write_text(json.dumps(out, indent=2) + "\n")
    for s in ("ao327", "gbncc"):
        print(s, {k: v for k, v in out[s].items() if k not in ("methods", "contrasts")})
        for m, v in out[s]["methods"].items():
            print(f"  {m:32s} {v['value']:.3f} [{v['low']:.3f}, {v['high']:.3f}]")
        for m, v in out[s]["contrasts"].items():
            print(f"  {m:45s} {v['value']:+.3f} [{v['low']:+.3f}, {v['high']:+.3f}]")


if __name__ == "__main__":
    main()
