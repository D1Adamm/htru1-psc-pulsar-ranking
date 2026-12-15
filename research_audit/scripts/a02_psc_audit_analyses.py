#!/usr/bin/env python3
"""Research audit A02: new analyses on the out-of-fold (OOF) scores built by A01.

Analyses (each writes aggregate numbers only to research_audit/results/a02_*.json):
  1. sample_structure  rows / distinct units per survey x class; concentration of rows in sources
  2. source_level      EXP-009 source-level metrics (T, W, X, FPR@90%, one-detection AUC,
                       source PR-AUC) for every method, 95% cluster-bootstrap intervals,
                       reusing src/benchmark/source_eval.evaluate_population
  3. confounding       single-variable AUCs (period, DM, PRESTO sigma); period/DM overlap
  4. stratified        period-stratified pulsar-vs-RFI AUC: pairs compared only within the
                       same log-period bin (and same DM bin), with the number of usable pairs
  5. workload          ranking utility: FPR (share of negatives a reviewer must also read)
                       to reach 50/80/90/95/100% of pulsar *sources* (first detection), and
                       precision in the top-k rows
  6. agreement         Spearman rank agreement between methods within each survey
  7. errors            deployed-model error profile: lowest-ranked pulsar sources and
                       highest-ranked RFI (aggregate: period/DM/sigma summaries; no IDs)
  8. sigma_dependence  Spearman(score, PRESTO sigma) among pulsars

Input: research_audit/private/oof_rows.csv, research_audit/private/oof_scores.npz
Row-level side outputs (IDs) go only to research_audit/private/.
Run: .venv/bin/python research_audit/scripts/a02_psc_audit_analyses.py [--n-boot 1000]
"""
from __future__ import annotations

import argparse
import json
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
PRIV = REPO / "research_audit" / "private"
RES = REPO / "research_audit" / "results"

WITHIN = ["E1", "E2", "E3", "C1", "duty_cnn_input", "duty_native", "htru1", "sigma",
          "forest_period_dm", "forest_all_metadata", "forest_geometry_acquisition", "forest_sigma_chi2",
          "forest_duty_forest", "forest_duty_dmc",
          "frozen_LR_v2", "frozen_hybrid_E2", "frozen_hybrid_area_rownorm_v1", "frozen_hybrid_robust_pcnn64_v1"]
CROSS = ["L1", "L2", "forest_period_dm_cross", "forest_all_metadata_cross", "duty_cnn_input", "duty_native"]
DEPLOYED = "frozen_hybrid_area_rownorm_v1"


def load_script(name):
    spec = spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    mod = module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def jdump(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n")


def pair_auc_masked(pos, neg, same):
    """AUC over (pos, neg) pairs where same[i, j] is True. Ties count half."""
    d = pos[:, None] - neg[None, :]
    w = same.astype(float)
    if w.sum() == 0:
        return float("nan"), 0
    return float(((d > 0) * w + 0.5 * (d == 0) * w).sum() / w.sum()), int(w.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-boot", type=int, default=1000)
    args = ap.parse_args()
    RES.mkdir(parents=True, exist_ok=True)
    r15 = load_script("run_exp015")
    from src.benchmark.source_eval import evaluate_population, row_level

    ctx = r15.Ctx()
    recs = ctx.records
    S = dict(np.load(PRIV / "oof_scores.npz"))
    survey, cat = ctx.survey, ctx.category
    period = np.array([r["period_ms"] for r in recs])
    dm = np.array([r["dm"] for r in recs])
    sigma = ctx.sigma
    src = np.array([r["source_id"] for r in recs])
    night = np.array([r["night"] for r in recs])
    obs = np.array([r["obs"] for r in recs])
    unc = ctx.uncertain.astype(bool)

    # 1. sample structure --------------------------------------------------------------------
    struct = {}
    for s in ("ao327", "gbncc"):
        d = {}
        for c in ("known_pulsar", "rfi", "noise"):
            m = (survey == s) & (cat == c)
            units = src[m] if c == "known_pulsar" else night[m] if c == "rfi" else obs[m]
            u, cnt = np.unique(units, return_counts=True)
            cs = np.sort(cnt)[::-1]
            d[c] = {"rows": int(m.sum()), "units": int(len(u)), "unit_kind": {"known_pulsar": "source_id", "rfi": "night (MJD)", "noise": "observation"}[c],
                    "rows_per_unit_median": float(np.median(cnt)), "rows_per_unit_max": int(cnt.max()),
                    "share_rows_in_top5_units": float(cs[:5].sum() / cs.sum()),
                    "effective_units_inverse_simpson": float(cs.sum() ** 2 / (cs ** 2).sum()),
                    "label_uncertain_rows": int((m & unc).sum()),
                    "period_ms_median_IQR": [float(np.percentile(period[m], q)) for q in (25, 50, 75)],
                    "dm_median_IQR": [float(np.percentile(dm[m], q)) for q in (25, 50, 75)]}
        struct[s] = d
    shared = sorted(set(src[(survey == "ao327") & (cat == "known_pulsar")]) & set(src[(survey == "gbncc") & (cat == "known_pulsar")]))
    struct["sources_in_both_surveys"] = len(shared)
    jdump(RES / "a02_sample_structure.json", struct)
    print("1 done", flush=True)

    # 3. confounding -------------------------------------------------------------------------
    conf = {}
    for s in ("ao327", "gbncc"):
        for neg in ("rfi", "noise"):
            m = (survey == s) & ((cat == "known_pulsar") | (cat == neg))
            y = (cat[m] == "known_pulsar").astype(int)
            e = {}
            for name, v in (("log_period", np.log10(period)), ("dm", dm), ("sigma", sigma)):
                a = roc_auc_score(y, v[m])
                e[name] = {"auc": float(a), "auc_best_direction": float(max(a, 1 - a))}
            pm, nm = m & (cat == "known_pulsar"), m & (cat == neg)
            lo, hi = np.percentile(period[nm], [5, 95])
            e["share_pulsar_rows_inside_negative_period_5_95"] = float(np.mean((period[pm] >= lo) & (period[pm] <= hi)))
            lo, hi = np.percentile(dm[nm], [5, 95])
            e["share_pulsar_rows_inside_negative_dm_5_95"] = float(np.mean((dm[pm] >= lo) & (dm[pm] <= hi)))
            e["negative_dm_max"] = float(dm[nm].max())
            e["pulsar_dm_min"] = float(dm[pm].min())
            conf[f"{s}_pulsar_vs_{neg}"] = e
    jdump(RES / "a02_confounding.json", conf)
    print("3 done", flush=True)

    # 4. period-stratified AUC ---------------------------------------------------------------
    strat = {}
    for s in ("ao327", "gbncc"):
        pm = (survey == s) & (cat == "known_pulsar")
        nm = (survey == s) & (cat == "rfi")
        lp = np.log10(period)
        for nb in (6, 10):
            edges = np.quantile(lp[pm | nm], np.linspace(0, 1, nb + 1))
            bp = np.clip(np.searchsorted(edges, lp[pm], side="right") - 1, 0, nb - 1)
            bn = np.clip(np.searchsorted(edges, lp[nm], side="right") - 1, 0, nb - 1)
            same = bp[:, None] == bn[None, :]
            ent = {"n_pairs_total": int(pm.sum() * nm.sum()), "n_pairs_same_bin": int(same.sum()),
                   "bins_with_both_classes": int(len(set(bp) & set(bn))),
                   "pulsar_rows_in_shared_bins": int(np.isin(bp, list(set(bn))).sum()),
                   "rfi_rows_in_shared_bins": int(np.isin(bn, list(set(bp))).sum()), "methods": {}}
            # also DM-and-period stratification (DM tertiles of the pooled rows)
            dedges = np.quantile(dm[pm | nm], [0, 1 / 3, 2 / 3, 1])
            dp = np.clip(np.searchsorted(dedges, dm[pm], side="right") - 1, 0, 2)
            dn = np.clip(np.searchsorted(dedges, dm[nm], side="right") - 1, 0, 2)
            same2 = same & (dp[:, None] == dn[None, :])
            ent["n_pairs_same_period_and_dm_bin"] = int(same2.sum())
            for name in WITHIN:
                vals, vals2, unstrat = [], [], []
                for a in range(3):
                    sc = S[name][a]
                    v, _ = pair_auc_masked(sc[pm], sc[nm], same)
                    v2, _ = pair_auc_masked(sc[pm], sc[nm], same2)
                    u, _ = pair_auc_masked(sc[pm], sc[nm], np.ones_like(same))
                    vals.append(v), vals2.append(v2), unstrat.append(u)
                ent["methods"][name] = {"row_auc_unstratified": float(np.mean(unstrat)),
                                        "row_auc_period_stratified": float(np.mean(vals)),
                                        "row_auc_period_dm_stratified": float(np.nanmean(vals2)) if np.isfinite(vals2).any() else None}
            strat[f"{s}_{nb}bins"] = ent
    jdump(RES / "a02_period_stratified.json", strat)
    print("4 done", flush=True)

    # 2. source-level metrics with intervals ---------------------------------------------------
    pops = ctx.pops
    sl = {}
    for pop in ("AO327 RFI", "GBNCC RFI", "AO327 all negatives", "GBNCC all negatives", "AO327 noise (provisional)", "GBNCC noise (provisional)"):
        sl[pop] = evaluate_population(recs, pops[pop], {k: S[k] for k in WITHIN}, [("E1", "C1"), ("E2", "C1"), ("E1", "duty_cnn_input"), (DEPLOYED, "C1"), (DEPLOYED, "frozen_LR_v2"), (DEPLOYED, "duty_native")],
                                      n_boot=args.n_boot if "RFI" in pop and "all" not in pop else 0, seed=486, sigma=sigma)
        print("2", pop, flush=True)
    for pop in ("AO327 target RFI", "GBNCC target RFI"):
        sl[pop + " (cross-survey arms)"] = evaluate_population(recs, pops[pop], {k: S[k] for k in CROSS}, [], n_boot=args.n_boot, seed=486, sigma=sigma)
    sl["row_level"] = {s: row_level(recs, {k: S[k] for k in WITHIN}, s) for s in ("ao327", "gbncc")}
    jdump(RES / "a02_source_level.json", sl)

    # 5. workload ------------------------------------------------------------------------------
    rng = np.random.default_rng(486)
    work = {}
    for pop in ("AO327 RFI", "GBNCC RFI", "AO327 all negatives", "GBNCC all negatives"):
        pos, neg = pops[pop]
        pos_idx, neg_idx = np.where(pos)[0], np.where(neg)[0]
        srcs = {}
        for i in pos_idx:
            srcs.setdefault(src[i], []).append(i)
        groups = [np.array(v) for v in srcs.values()]
        ent = {"n_sources": len(groups), "n_pulsar_rows": int(len(pos_idx)), "n_negative_rows": int(len(neg_idx)), "methods": {}}
        for name in WITHIN:
            out = {}
            for a in range(3):
                sc = S[name][a] + rng.uniform(0, 1e-9, len(S[name][a]))  # random tie-break
                best = np.array([sc[g].max() for g in groups])  # first detection of each source
                negs = np.sort(sc[neg_idx])[::-1]
                for r in (0.5, 0.8, 0.9, 0.95, 1.0):
                    thr = np.sort(best)[::-1][int(np.ceil(r * len(best))) - 1]
                    fpr = float(np.mean(sc[neg_idx] >= thr))
                    out.setdefault(f"fpr_at_{int(r*100)}pct_sources", []).append(fpr)
                    # queue fraction under the sample's own prevalence (rows of this population)
                    allrows = np.r_[sc[pos_idx], sc[neg_idx]]
                    out.setdefault(f"queue_fraction_at_{int(r*100)}pct_sources", []).append(float(np.mean(allrows >= thr)))
                k = len(pos_idx)
                allsc = np.r_[sc[pos_idx], sc[neg_idx]]
                lab = np.r_[np.ones(len(pos_idx)), np.zeros(len(neg_idx))]
                order = np.argsort(-allsc)
                for kk in (50, 100, k):
                    out.setdefault(f"precision_top{'k' if kk == k else kk}", []).append(float(lab[order[:kk]].mean()))
            ent["methods"][name] = {k2: float(np.mean(v)) for k2, v in out.items()}
        work[pop] = ent
    jdump(RES / "a02_workload.json", work)
    print("5 done", flush=True)

    # 6. agreement -----------------------------------------------------------------------------
    agree = {}
    keys = ["E1", "E2", "C1", "duty_cnn_input", "duty_native", "forest_period_dm", "sigma", "frozen_hybrid_E2", DEPLOYED, "frozen_LR_v2"]
    for s in ("ao327", "gbncc"):
        for cname, cm in (("all", survey == s), ("pulsars_only", (survey == s) & (cat == "known_pulsar")), ("rfi_only", (survey == s) & (cat == "rfi"))):
            mat = {}
            for a_ in keys:
                for b_ in keys:
                    mat[f"{a_}|{b_}"] = float(np.mean([spearmanr(S[a_][a][cm], S[b_][a][cm])[0] for a in range(3)]))
            agree[f"{s}_{cname}"] = mat
    jdump(RES / "a02_agreement.json", agree)

    # 7. error profile of the deployed model (aggregate) + 8. sigma dependence -----------------
    err = {}
    import csv
    priv_rows = []
    for s in ("ao327", "gbncc"):
        pm = (survey == s) & (cat == "known_pulsar")
        nm = (survey == s) & (cat == "rfi")
        sc = np.nanmean(S[DEPLOYED], axis=0)  # mean over assignments
        negs = sc[nm]
        # source-level percentile of median score among RFI rows
        per_src = {}
        for i in np.where(pm)[0]:
            per_src.setdefault(src[i], []).append(i)
        srows = []
        for k, ix in per_src.items():
            ix = np.array(ix)
            med = np.median(sc[ix])
            srows.append({"source": k, "n_rows": len(ix), "pct_rfi_above_median": float(np.mean(negs >= med)),
                          "period_ms": float(np.median(period[ix])), "dm": float(np.median(dm[ix])), "sigma": float(np.median(sigma[ix])),
                          "uncertain": bool(unc[ix].any())})
        srows.sort(key=lambda r: -r["pct_rfi_above_median"])
        hard = [r for r in srows if r["pct_rfi_above_median"] > 0.10]
        easy = [r for r in srows if r["pct_rfi_above_median"] <= 0.10]
        def summ(rows, key):
            v = np.array([r[key] for r in rows]) if rows else np.array([np.nan])
            return [float(np.nanpercentile(v, q)) for q in (25, 50, 75)]
        thr = np.sort(sc[pm])[int(0.1 * pm.sum())]  # score of 10th-percentile pulsar row
        hi_rfi = nm & (sc >= thr)
        err[s] = {"n_sources": len(srows), "n_hard_sources_(>10pct_rfi_above_median)": len(hard),
                  "hard_sources_uncertain": int(sum(r["uncertain"] for r in hard)),
                  "hard_period_ms_IQR": summ(hard, "period_ms"), "easy_period_ms_IQR": summ(easy, "period_ms"),
                  "hard_dm_IQR": summ(hard, "dm"), "easy_dm_IQR": summ(easy, "dm"),
                  "hard_sigma_IQR": summ(hard, "sigma"), "easy_sigma_IQR": summ(easy, "sigma"),
                  "rfi_rows_scoring_above_10th_pct_pulsar_row": int(hi_rfi.sum()), "rfi_rows": int(nm.sum()),
                  "high_rfi_nights": int(len(np.unique(night[hi_rfi]))),
                  "high_rfi_period_ms_IQR": [float(np.percentile(period[hi_rfi], q)) for q in (25, 50, 75)] if hi_rfi.any() else None,
                  "spearman_score_sigma_pulsars": {k: float(np.mean([spearmanr(S[k][a][pm], sigma[pm])[0] for a in range(3)])) for k in keys},
                  "spearman_score_sigma_rfi": {k: float(np.mean([spearmanr(S[k][a][nm], sigma[nm])[0] for a in range(3)])) for k in keys}}
        for r in srows:
            priv_rows.append({"survey": s, **r})
    jdump(RES / "a02_error_profile.json", err)
    with open(PRIV / "a02_source_difficulty.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(priv_rows[0]))
        w.writeheader()
        w.writerows(priv_rows)
    print("done")


if __name__ == "__main__":
    main()
