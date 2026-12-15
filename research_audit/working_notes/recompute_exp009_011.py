#!/usr/bin/env python3
"""Read-only recomputation of EXP-009 / EXP-010 / EXP-011 headline numbers.

Research-audit helper. It reads committed / local artifacts only:

  data/psc/psc_eval_multisurvey.csv, data/psc/identity/*, data/psc/folds/folds_v1.json
  data/psc/raw/<plot_id>.json          (local PSC cache; read for duty cycle + metadata)
  outputs/exp009/runs/*/scores.csv, metadata.json, best.pt (hash only)
  outputs/exp009/baselines/scores.csv
  outputs/exp009/evaluation/{pilot,pilot_logodds,full}/report.json
  outputs/exp010/parts_ab/rows/rescored_logits.csv, report.json
  outputs/exp011/main/rows/features_and_scores.csv, report.json
  outputs/predictions/psc_ranked_v3.csv, psc_ranked_gbncc_full.csv (HTRU1 scores)

It writes ONLY to research_audit/working_notes/recompute_exp009_011_results.json
(and stdout). It never trains, never writes under outputs/, never modifies data.

Usage:
  .venv/bin/python research_audit/working_notes/recompute_exp009_011.py [--boot N]

``--boot`` (default 0) runs an independent paired bootstrap for a few key EXP-009
contrasts (it will not reproduce the report's draws bit-for-bit, because the
report's RNG stream depends on the full model dictionary).
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from src.datasets.psc_folds import (  # noqa: E402  (read-only helpers)
    attach_identity,
    leak_report,
    linked_components,
    load_candidate_records,
    read_identity,
    shared_sources,
)
from src.datasets.psc_preprocessing import arrays_to_tensor  # noqa: E402
from src.datasets.psc_resampling import area_tensor  # noqa: E402
from src.psc_metrics import duty_cycle  # noqa: E402
from src.psc_source_metrics import (  # noqa: E402
    build_population,
    fpr_at_source_recall,
    one_detection_random_auc,
    one_detection_strongest_auc,
    pair_auc,
    paired_bootstrap,
    paired_difference,
    profile_duty_cycle,
    typical_detection_auc,
)
from src.geometry_audit import build_shape_population, point_statistics  # noqa: E402

MANIFEST = REPO / "data/psc/psc_eval_multisurvey.csv"
CACHE = REPO / "data/psc/raw"
IDENTITY = REPO / "data/psc/identity/source_identity_v1.csv"
FOLDS = REPO / "data/psc/folds/folds_v1.json"
RUNS = REPO / "outputs/exp009/runs"
BASELINES = REPO / "outputs/exp009/baselines/scores.csv"
EVAL = REPO / "outputs/exp009/evaluation"
EXP010_ROWS = REPO / "outputs/exp010/parts_ab/rows/rescored_logits.csv"
EXP010_REPORT = REPO / "outputs/exp010/parts_ab/report.json"
EXP011_ROWS = REPO / "outputs/exp011/main/rows/features_and_scores.csv"
EXP011_REPORT = REPO / "outputs/exp011/main/report.json"
HTRU1_FILES = (REPO / "outputs/predictions/psc_ranked_v3.csv", REPO / "outputs/predictions/psc_ranked_gbncc_full.csv")
OUT = Path(__file__).resolve().parent / "recompute_exp009_011_results.json"

ASSIGNMENTS = (0, 1, 2)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def log_odds(l0, l1, l2):
    return l0 - np.logaddexp(l1, l2)


# ---------------------------------------------------------------- data ----------
def load_records():
    records = load_candidate_records(MANIFEST, CACHE)
    attach_identity(records, read_identity(IDENTITY))
    for r in records:
        r["geometry"] = (r["subbands"], r["subints"], r["phase_bins"])
    return records


def masks(records):
    survey = np.array([r["survey"] for r in records])
    cat = np.array([r["category"] for r in records])
    unc = np.array([r["label_uncertain"] for r in records])
    fund = np.array([r["fundamental"] for r in records])
    shared = shared_sources(records)
    keep = np.array([r["source_id"] not in shared for r in records])
    out = {}
    for name, s in (("AO327", "ao327"), ("GBNCC", "gbncc")):
        p = (survey == s) & (cat == "known_pulsar")
        rfi = (survey == s) & (cat == "rfi")
        noise = (survey == s) & (cat == "noise")
        out[f"{name} RFI"] = (p, rfi)
        out[f"{name} all negatives"] = (p, rfi | noise)
        out[f"{name} noise (provisional)"] = (p, noise)
        out[f"{name} RFI, uncertain excluded"] = (p & ~unc, rfi)
        out[f"{name} RFI, fundamental"] = (p & fund, rfi)
        out[f"{name} target RFI"] = (p & keep, rfi)
    return out


def data_summary(records, folds):
    res = {}
    by = collections.defaultdict(lambda: collections.Counter())
    for r in records:
        by[r["survey"]][r["category"]] += 1
    res["rows_by_survey_class"] = {s: dict(c) for s, c in by.items()}
    for s in ("ao327", "gbncc"):
        rs = [r for r in records if r["survey"] == s]
        pul = [r for r in rs if r["category"] == "known_pulsar"]
        rfi = [r for r in rs if r["category"] == "rfi"]
        noi = [r for r in rs if r["category"] == "noise"]
        res[s] = {
            "pulsar_rows": len(pul),
            "pulsar_sources(source_id)": len({r["source_id"] for r in pul}),
            "pulsar_fold_groups": len({r["fold_group_id"] for r in pul}),
            "pulsar_observations": len({r["obs"] for r in pul}),
            "pulsar_nights": len({r["night"] for r in pul}),
            "label_uncertain_rows": sum(r["label_uncertain"] for r in pul),
            "fundamental_rows": sum(r["fundamental"] for r in pul),
            "fundamental_sources": len({r["source_id"] for r in pul if r["fundamental"]}),
            "rfi_rows": len(rfi),
            "rfi_nights": len({r["night"] for r in rfi}),
            "rfi_observations": len({r["obs"] for r in rfi}),
            "noise_rows": len(noi),
            "noise_nights": len({r["night"] for r in noi}),
            "noise_observations": len({r["obs"] for r in noi}),
            "rows_per_source_median": float(np.median(list(collections.Counter(r["source_id"] for r in pul).values()))),
            "rows_per_source_max": max(collections.Counter(r["source_id"] for r in pul).values()),
            "geometry_keys": {str(k): v for k, v in collections.Counter((r["category"], r["geometry"]) for r in rs).most_common()},
            "backend": {f"{c}/{b}": v for (c, b), v in collections.Counter((r["category"], r["backend"]) for r in rs).items()},
            "rfi_dm_lt_1": sum(r["dm"] < 1 for r in rfi),
            "pulsar_dm_lt_1": sum(r["dm"] < 1 for r in pul),
            "period_ms_quartiles": {
                c: [float(x) for x in np.percentile([r["period_ms"] for r in rs if r["category"] == c], [0, 25, 50, 75, 100])]
                for c in ("known_pulsar", "rfi", "noise")
            },
            "rfi_rows_per_night_top5": collections.Counter(r["night"] for r in rfi).most_common(5),
        }
    shared = shared_sources(records)
    res["shared_sources"] = sorted(shared)
    res["all_sources"] = len({r["source_id"] for r in records if r["category"] == "known_pulsar"})
    ident = list(csv.DictReader(open(IDENTITY)))
    res["identity_rows"] = len(ident)
    res["named_pulsars"] = len({r["catalog_name"] for r in ident if r["catalog_name"]})
    res["match_class"] = dict(collections.Counter(r["match_class"].split()[0] for r in ident))
    res["label_uncertain_plot_ids"] = [r["plot_id"] for r in ident if r["label_uncertain"] == "1"]
    # folds
    plot_ids = [r["plot_id"] for r in records]
    fold_info = []
    for a, spec in enumerate(folds["assignments"]):
        lookup = dict(zip(folds["plot_ids"], spec["folds"]))
        assign = [lookup[p] for p in plot_ids]
        per = collections.defaultdict(collections.Counter)
        src = collections.defaultdict(lambda: collections.defaultdict(set))
        for r, k in zip(records, assign):
            per[k][(r["survey"], r["category"])] += 1
            if r["category"] == "known_pulsar":
                src[k][r["survey"]].add(r["source_id"])
        fold_info.append(
            {
                "seed": spec["seed"],
                "leak_report": leak_report(records, assign),
                "rows_per_fold": {k: sum(per[k].values()) for k in sorted(per)},
                "per_fold_survey_class": {k: {f"{s}/{c}": n for (s, c), n in sorted(per[k].items())} for k in sorted(per)},
                "sources_per_fold": {k: {s: len(v) for s, v in src[k].items()} for k in sorted(src)},
            }
        )
    res["folds"] = fold_info
    from sklearn.metrics import adjusted_rand_score
    vecs = []
    for spec in folds["assignments"]:
        lookup = dict(zip(folds["plot_ids"], spec["folds"]))
        vecs.append([lookup[p] for p in plot_ids])
    comps_ = linked_components(records)
    first = {}
    for i, c in enumerate(comps_):
        first.setdefault(c, i)
    comp_vecs = [[v[first[c]] for c in sorted(first)] for v in vecs]
    res["assignment_similarity"] = {
        f"a{i}-a{j}": {
            "ARI_rows": float(adjusted_rand_score(vecs[i], vecs[j])),
            "ARI_components": float(adjusted_rand_score(comp_vecs[i], comp_vecs[j])),
            "label_agreement_rows": float(np.mean(np.array(vecs[i]) == np.array(vecs[j]))),
        }
        for i in range(3) for j in range(i + 1, 3)
    }
    comps = linked_components(records)
    res["linked_components"] = len(set(comps))
    return res


def masking_summary(records):
    """Share of candidates with at least one constant (blank/masked) row, by survey/class."""
    out = collections.defaultdict(lambda: [0, 0, 0, 0])
    band = collections.Counter()
    for r in records:
        with open(CACHE / f"{r['plot_id']}.json") as f:
            p = json.load(f)
        fv = np.asarray(p["FvP"], float)
        tv = np.asarray(p["TvP"], float)
        bf = bool(np.all(fv == fv[:, :1], axis=1).any())
        bt = bool(np.all(tv == tv[:, :1], axis=1).any())
        k = f"{r['survey']}/{r['category']}"
        out[k][0] += 1
        out[k][1] += bf
        out[k][2] += bt
        out[k][3] += bf or bt
        if r["survey"] == "ao327" and r["category"] == "rfi" and 250 <= r["period_ms"] <= 6000:
            band["in_250_6000ms"] += 1
            band["in_660_680ms"] += 660 < r["period_ms"] < 680
    res = {k: {"n": v[0], "any_blank_fvp_row": v[1] / v[0], "any_blank_tvp_row": v[2] / v[0], "either": v[3] / v[0]} for k, v in out.items()}
    res["ao327_rfi_period_band"] = dict(band)
    return res


# ---------------------------------------------------------------- scores --------
def static_scores(records):
    duty_in, duty_nat, duty_area = [], [], []
    for r in records:
        with open(CACHE / f"{r['plot_id']}.json") as f:
            p = json.load(f)
        fvp = np.asarray(p["FvP"], dtype=float)
        tvp = np.asarray(p["TvP"], dtype=float)
        duty_in.append(-duty_cycle(arrays_to_tensor(fvp, tvp)))
        duty_nat.append(-profile_duty_cycle(fvp.mean(0)))
        duty_area.append(-duty_cycle(area_tensor(fvp, tvp)))
    htru = {}
    for path in HTRU1_FILES:
        for row in csv.DictReader(open(path)):
            if row["score"]:
                htru[row["plot_id"]] = float(row["score"])
    return {
        "duty_cnn_input": np.array(duty_in),
        "duty_native": np.array(duty_nat),
        "duty_area32": np.array(duty_area),
        "htru1": np.array([htru[r["plot_id"]] for r in records]),
    }


def run_scores(records):
    """{arm: (3, n) test log-odds}, {(arm, target): (3, n)} for L1/L2, run metadata list."""
    idx = {r["plot_id"]: i for i, r in enumerate(records)}
    n = len(records)
    within = {a: np.full((3, n), np.nan) for a in ("E1", "E2", "E3", "C1")}
    cross = {}
    val = {}
    meta_list = []
    for d in sorted(RUNS.iterdir()):
        meta = json.loads((d / "metadata.json").read_text())
        rows = list(csv.DictReader(open(d / "scores.csv")))
        lo = {}
        for row in rows:
            s = float(log_odds(float(row["logit_known_pulsar"]), float(row["logit_rfi"]), float(row["logit_noise"])))
            lo.setdefault(row["split"], {})[row["plot_id"]] = s
        a = meta["assignment"]
        if meta["fold"] is not None:
            tab = within[meta["arm"]]
        else:
            tab = cross.setdefault((meta["arm"], meta["target_survey"]), np.full((3, n), np.nan))
        for pid, s in lo["test"].items():
            assert np.isnan(tab[a, idx[pid]]), (d.name, pid)
            tab[a, idx[pid]] = s
        val[d.name] = lo.get("val", {})
        ck = d / "best.pt"
        meta_list.append(
            {
                "run_id": d.name,
                "arm": meta["arm"],
                "assignment": a,
                "fold": meta["fold"],
                "seed": meta["model_seed"],
                "expected_seed": 42 + 100 * a + (meta["fold"] if meta["fold"] is not None else (10 if meta["source_survey"] == "ao327" else 11)),
                "commit": meta["git"]["commit"][:7],
                "dirty": meta["git"]["dirty"],
                "best_epoch": meta["best_epoch"],
                "best_val_accuracy": meta["best_val_accuracy"],
                "split_sizes": meta["split_sizes"],
                "seconds": meta["seconds"],
                "checkpoint_present": ck.is_file(),
                "checkpoint_hash_ok": (sha256(ck) == meta["checkpoint_sha256"]) if ck.is_file() else None,
                "test_rows": len(lo["test"]),
            }
        )
    return within, cross, val, meta_list


def baseline_tables(records, evaluation="within"):
    idx = {r["plot_id"]: i for i, r in enumerate(records)}
    out = {}
    for row in csv.DictReader(open(BASELINES)):
        if row["evaluation"] != evaluation:
            continue
        t = out.setdefault(row["model"], np.full((3, len(records)), np.nan))
        t[int(row["assignment"]), idx[row["plot_id"]]] = float(row["p_pulsar"])
    return out


def endpoint_set(table, pop, sigma, rng):
    neg = pop.negative_rows
    auc = [typical_detection_auc(s, pop.sources, neg) for s in table]
    fpr = [fpr_at_source_recall(s, pop.sources, neg, rng) for s in table]
    rnd = [one_detection_random_auc(s, pop.sources, neg, rng) for s in table]
    strong = [one_detection_strongest_auc(s, pop.sources, neg, sigma) for s in table]
    return {
        "typical_auc": float(np.mean(auc)),
        "typical_auc_by_assignment": [round(x, 4) for x in auc],
        "typical_auc_sd_across_assignments": float(np.std(auc, ddof=1)) if len(auc) > 1 else None,
        "typical_auc_range": float(max(auc) - min(auc)),
        "fpr_at_90": float(np.mean(fpr)),
        "fpr_at_90_by_assignment": [round(x, 4) for x in fpr],
        "one_detection_random_auc": float(np.mean(rnd)),
        "one_detection_strongest_auc": float(np.mean(strong)),
    }


def row_level_auc(table, pmask, nmask):
    vals = [pair_auc(s[pmask], s[nmask]) for s in table]
    return float(np.mean(vals)), [round(v, 4) for v in vals]


# ---------------------------------------------------------------- EXP-009 -------
def exp009(records, static, boot):
    within, cross, val, metas = run_scores(records)
    base = baseline_tables(records)
    sigma = np.array([r["sigma"] for r in records])
    M = masks(records)
    tables = dict(within)
    for k in ("duty_cnn_input", "duty_native", "htru1"):
        tables[k] = np.tile(static[k], (3, 1))
    tables.update(base)
    report = json.loads((EVAL / "full" / "report.json").read_text())
    out = {"run_metadata": metas, "populations": {}, "cross_survey": {}}
    for name in ("AO327 RFI", "GBNCC RFI", "AO327 noise (provisional)", "GBNCC noise (provisional)",
                 "AO327 all negatives", "GBNCC all negatives", "GBNCC RFI, fundamental", "GBNCC RFI, uncertain excluded",
                 "AO327 RFI, fundamental", "AO327 RFI, uncertain excluded"):
        pos, neg = M[name]
        pop = build_population(records, pos, neg)
        rng = np.random.default_rng(0)
        sec = {"sources": len(pop.sources), "negative_units": len(pop.negatives), "negative_rows": int(neg.sum()), "pulsar_rows": int(pos.sum()), "models": {}}
        for m, t in tables.items():
            rows = np.concatenate([*pop.sources, pop.negative_rows])
            if np.isnan(t[:, rows]).any():
                continue
            e = endpoint_set(t, pop, sigma, rng)
            e["row_level_auc"], e["row_level_auc_by_assignment"] = row_level_auc(t, pos, neg)
            doc = report["populations"].get(name, {}).get("models", {}).get(m)
            if doc:
                e["documented_typical_auc"] = doc["typical_auc"]
                e["documented_fpr_at_90"] = doc["fpr_at_90"]
                e["documented_ci"] = doc.get("typical_auc_ci")
                e["abs_diff_typical_auc"] = abs(doc["typical_auc"] - e["typical_auc"])
            sec["models"][m] = e
        # point contrasts per assignment
        con = {}
        for arm in ("E1", "E2", "E3"):
            for ref in ("C1", "duty_cnn_input", "duty_native", "duty_dmc", "period_dm", "all_metadata"):
                if arm in sec["models"] and ref in sec["models"]:
                    d = np.array(sec["models"][arm]["typical_auc_by_assignment"]) - np.array(sec["models"][ref]["typical_auc_by_assignment"])
                    key = f"{arm} - {ref}, typical AUC"
                    doc = report["populations"].get(name, {}).get("contrasts", {}).get(key)
                    con[key] = {"point": float(d.mean()), "by_assignment": [round(x, 4) for x in d],
                                "documented": doc}
        sec["contrasts"] = con
        out["populations"][name] = sec

    # Cross-survey (L1/L2): target survey, shared sources removed
    for target, label in (("gbncc", "GBNCC"), ("ao327", "AO327")):
        pos, neg = M[f"{label} target RFI"]
        pop = build_population(records, pos, neg)
        rng = np.random.default_rng(1)
        src = "ao327" if target == "gbncc" else "gbncc"
        tabs = {arm: cross[(arm, target)] for arm in ("L1", "L2")}
        tabs["duty_cnn_input"] = np.tile(static["duty_cnn_input"], (3, 1))
        tabs["duty_native"] = np.tile(static["duty_native"], (3, 1))
        for mname, t in baseline_tables(records, f"{src}->{target}").items():
            tabs[mname] = t
        sec = {"sources": len(pop.sources), "negative_units": len(pop.negatives), "models": {}}
        for m, t in tabs.items():
            rows = np.concatenate([*pop.sources, pop.negative_rows])
            if np.isnan(t[:, rows]).any():
                continue
            e = endpoint_set(t, pop, sigma, rng)
            doc = report["cross_survey"][target]["models"].get(m)
            if doc:
                e["documented_typical_auc"] = doc["typical_auc"]
            sec["models"][m] = e
        # how many target rows the cross model calls RFI (argmax) per assignment
        sec["contrasts_documented"] = report["cross_survey"][target]["contrasts"]
        out["cross_survey"][target] = sec

    # predicted class shares for GBNCC->AO327 (collapse check)
    collapse = {}
    for d in sorted(RUNS.iterdir()):
        if "gbncc_to_ao327" not in d.name:
            continue
        rows = [r for r in csv.DictReader(open(d / "scores.csv")) if r["split"] == "test"]
        L = np.array([[float(r["logit_known_pulsar"]), float(r["logit_rfi"]), float(r["logit_noise"])] for r in rows])
        cls = collections.Counter(L.argmax(1).tolist())
        collapse[d.name] = {"n": len(rows), "share_pred_rfi": cls[1] / len(rows), "share_pred_pulsar": cls[0] / len(rows)}
    out["gbncc_to_ao327_predicted_shares"] = collapse

    # Claim C: re-fit the stacking exactly as evaluate_exp009.stacked_scores
    from sklearn.linear_model import LogisticRegression

    idx = {r["plot_id"]: i for i, r in enumerate(records)}
    is_p = np.array([r["category"] == "known_pulsar" for r in records])
    gb = np.array([r["survey"] == "gbncc" for r in records], dtype=float)
    unc = np.array([r["label_uncertain"] for r in records])
    run_meta = {m["run_id"]: m for m in metas}
    test_lo = {}
    for d in sorted(RUNS.iterdir()):
        rows = [r for r in csv.DictReader(open(d / "scores.csv")) if r["split"] == "test"]
        test_lo[d.name] = {r["plot_id"]: float(log_odds(float(r["logit_known_pulsar"]), float(r["logit_rfi"]), float(r["logit_noise"]))) for r in rows}
    claim_c = {}
    claim_c_boot = {}
    refs = {"duty_cnn_input": np.tile(static["duty_cnn_input"], (3, 1)), "duty_dmc": base["duty_dmc"]}
    for arm in ("E1", "E2", "E3"):
        for refname, reftab in refs.items():
            comb = np.full((3, len(records)), np.nan)
            alone = np.full((3, len(records)), np.nan)
            for rid, m in run_meta.items():
                if m["arm"] != arm or m["fold"] is None:
                    continue
                a = m["assignment"]
                vr = np.array([idx[p] for p in val[rid]])
                vc = np.array(list(val[rid].values()))
                keep = ~unc[vr]
                tr = np.array([idx[p] for p in test_lo[rid]])
                tc = np.array(list(test_lo[rid].values()))
                b = reftab[a]
                Xb = np.c_[b[vr], gb[vr]][keep]
                Xbc = np.c_[Xb, vc[keep]]
                y = is_p[vr][keep]
                only = LogisticRegression(max_iter=2000, class_weight="balanced").fit(Xb, y)
                both = LogisticRegression(max_iter=2000, class_weight="balanced").fit(Xbc, y)
                Tb = np.c_[b[tr], gb[tr]]
                alone[a, tr] = only.predict_proba(Tb)[:, 1]
                comb[a, tr] = both.predict_proba(np.c_[Tb, tc])[:, 1]
            if boot and arm in ("E1", "E2"):
                pop_g = build_population(records, *M["GBNCC RFI"])
                dr = paired_bootstrap({"combined": comb, "baseline": alone}, pop_g, n_boot=boot, seed=54321)
                cv = [typical_detection_auc(s, pop_g.sources, pop_g.negative_rows) for s in comb]
                bv = [typical_detection_auc(s, pop_g.sources, pop_g.negative_rows) for s in alone]
                claim_c_boot[f"{arm} + {refname}, GBNCC RFI"] = paired_difference(dr["combined"][:, 0], dr["baseline"][:, 0], cv, bv, level=1 - 0.05 / 3)
            for label in ("AO327 RFI", "GBNCC RFI"):
                pop = build_population(records, *M[label])
                neg = pop.negative_rows
                ca = [typical_detection_auc(s, pop.sources, neg) for s in comb]
                ba = [typical_detection_auc(s, pop.sources, neg) for s in alone]
                key = f"{arm} + {refname}, {label}"
                doc = report["claim_c"].get(key, {})
                claim_c[key] = {
                    "combined": float(np.mean(ca)), "baseline": float(np.mean(ba)),
                    "diff": float(np.mean(ca) - np.mean(ba)),
                    "diff_by_assignment": [round(x - y, 4) for x, y in zip(ca, ba)],
                    "documented_combined": doc.get("combined_auc"), "documented_baseline": doc.get("baseline_auc"),
                    "documented_diff": doc.get("auc_difference"), "documented_verdict": doc.get("verdict"),
                }
    out["claim_c"] = claim_c
    out["claim_c_independent_bootstrap_98.3"] = claim_c_boot
    out["documented_claims"] = {k: report[k] for k in ("claim_a", "claim_b", "claim_d")}
    out["documented_coherence_drop_gbncc"] = report.get("coherence_drop_gbncc")

    # interventions: average AUC drops per arm from the full report
    inter = collections.defaultdict(lambda: collections.defaultdict(list))
    for rid, eff in report["interventions"].items():
        arm = rid.split("_")[0]
        for name, e in eff.items():
            for k in ("auc_drop_gbncc", "auc_drop_ao327"):
                if k in e:
                    inter[(arm, k)][name].append(e[k])
    out["interventions_mean"] = {f"{a}|{k}": {n: [float(np.mean(v)), len(v)] for n, v in d.items()} for (a, k), d in inter.items()}

    # pilot decision (log-odds and original)
    for nm in ("pilot", "pilot_logodds"):
        r = json.loads((EVAL / nm / "report.json").read_text())
        out[f"{nm}_decision"] = r.get("pilot_decision")
        g = r["populations"]["GBNCC RFI"]["contrasts"]
        out[f"{nm}_E_minus_C1"] = {k: g[k] for k in ("E1 - C1, typical AUC", "E2 - C1, typical AUC")}
        out[f"{nm}_models_GBNCC"] = {m: v["typical_auc"] for m, v in r["populations"]["GBNCC RFI"]["models"].items()}

    if boot:
        pop = build_population(records, *M["GBNCC RFI"])
        models = {m: tables[m] for m in ("E1", "E2", "C1", "duty_cnn_input")}
        draws = paired_bootstrap(models, pop, n_boot=boot, seed=12345)
        rng = np.random.default_rng(0)
        vals = {m: [typical_detection_auc(s, pop.sources, pop.negative_rows) for s in models[m]] for m in models}
        b = {}
        for arm in ("E1", "E2"):
            for ref in ("C1", "duty_cnn_input"):
                b[f"{arm}-{ref}"] = paired_difference(draws[arm][:, 0], draws[ref][:, 0], vals[arm], vals[ref], level=1 - 0.05 / 3)
        out["independent_bootstrap_GBNCC_98.3"] = b
    return out, tables


# ---------------------------------------------------------------- EXP-010 -------
def exp010(records, static):
    idx = {r["plot_id"]: i for i, r in enumerate(records)}
    n = len(records)
    tabs = {}
    for row in csv.DictReader(open(EXP010_ROWS)):
        arm, a = row["run_id"].split("_")[0], int(row["run_id"].split("_")[1][1])
        t = tabs.setdefault(f"{arm}:{row['pipeline']}", np.full((3, n), np.nan))
        t[a, idx[row["plot_id"]]] = float(row["pulsar_log_odds"])
    for k in ("duty_native", "duty_area32", "duty_cnn_input"):
        tabs[k] = np.tile(static[k], (3, 1))
    report = json.loads(EXP010_REPORT.read_text())
    M = masks(records)
    out = {}
    for label in ("AO327", "GBNCC"):
        pop = build_shape_population(records, *M[f"{label} RFI"])
        sec = {"matched_keys": len(pop.matched_keys()), "stats": {}}
        for m, t in tabs.items():
            st = point_statistics(t, pop)  # (3, 3): T W X per assignment
            mean = st.mean(0)
            dockey = {"duty_cnn_input": "duty_bilinear32"}.get(m, m)
            doc = report["part_b"][label]["statistics"].get(dockey)
            sec["stats"][m] = {"T": float(mean[0]), "W": float(mean[1]), "X": float(mean[2]), "G": float(mean[2] - mean[1]),
                               "T_by_assignment": [round(x, 4) for x in st[:, 0]],
                               "documented": doc}
        out[label] = sec
    # stored EXP-009 logits vs rescored bilinear32 (consistency)
    out["decision_documented"] = report["decision"]
    out["probe_documented"] = report["part_a"]["probe"]
    return out, tabs


# ---------------------------------------------------------------- EXP-011 -------
def exp011(records, exp009_tables):
    rows = list(csv.DictReader(open(EXP011_ROWS)))
    idx = {r["plot_id"]: i for i, r in enumerate(records)}
    assert len(rows) == len(records)
    n = len(records)
    cols = [c for c in rows[0] if c.endswith(("_a0", "_a1", "_a2"))]
    names = sorted({c[:-3] for c in cols})
    tabs = {m: np.full((3, n), np.nan) for m in names}
    feats = {}
    for row in rows:
        i = idx[row["plot_id"]]
        for m in names:
            for a in ASSIGNMENTS:
                v = row[f"{m}_a{a}"]
                tabs[m][a, i] = float(v) if v != "" else np.nan
    report = json.loads(EXP011_REPORT.read_text())
    M = masks(records)
    sigma = np.array([r["sigma"] for r in records])
    out = {"columns": list(rows[0].keys()), "populations": {}}
    # consistency with EXP-009 run scores and baselines
    cons = {}
    for m in ("E1", "E2", "E3", "C1", "period_dm", "all_metadata", "geometry_acquisition"):
        if m in exp009_tables:
            d = np.nanmax(np.abs(tabs[m] - exp009_tables[m]))
            cons[m] = float(d)
    out["max_abs_diff_vs_exp009_artifacts"] = cons
    for label in ("AO327 RFI", "GBNCC RFI", "GBNCC noise (provisional)", "AO327 noise (provisional)"):
        pos, neg = M[label]
        pop = build_population(records, pos, neg)
        spop = build_shape_population(records, pos, neg)
        rng = np.random.default_rng(0)
        sec = {}
        for m, t in tabs.items():
            rws = np.concatenate([*pop.sources, pop.negative_rows])
            if np.isnan(t[:, rws]).any():
                continue
            e = endpoint_set(t, pop, sigma, rng)
            try:
                st = point_statistics(t, spop).mean(0)
                e["W"], e["X"] = float(st[1]), float(st[2])
            except Exception as exc:  # noqa: BLE001
                e["W"] = str(exc)
            doc = report["populations"].get(label, {}).get("models", {}).get(m)
            if doc:
                e["documented_typical_auc"] = doc.get("T", {}).get("value")
                e["documented_T_ci"] = [doc.get("T", {}).get("low"), doc.get("T", {}).get("high")]
                e["documented_fpr_at_90"] = doc.get("fpr_at_90")
                e["documented_W"] = doc.get("W", {}).get("value") if isinstance(doc.get("W"), dict) else doc.get("W")
            sec[m] = e
        con = {}
        for a, b in (("E1", "LR_img"), ("E2", "LR_img"), ("E1", "RF_img"), ("E2", "RF_img"), ("LR_img", "duty_area32"),
                     ("RF_img", "duty_area32"), ("hybrid_E1", "features_val"), ("hybrid_E2", "features_val"),
                     ("LR_img_dm", "LR_img"), ("RF_img_dm", "RF_img"), ("hybrid_E2", "LR_img"), ("C1", "E1")):
            if a in sec and b in sec:
                d = np.array(sec[a]["typical_auc_by_assignment"]) - np.array(sec[b]["typical_auc_by_assignment"])
                doc = report["populations"].get(label, {}).get("contrasts", {}).get(f"{a} - {b}")
                con[f"{a} - {b}"] = {"point": float(d.mean()), "by_assignment": [round(x, 4) for x in d], "documented": doc}
        out["populations"][label] = {"models": sec, "contrasts": con}
    # v0 rule
    elig = ("duty_area32", "LR_img", "RF_img", "E2", "E1", "hybrid_E2", "hybrid_E1")
    T = {lab: {m: out["populations"][lab]["models"][m]["typical_auc"] for m in elig} for lab in ("AO327 RFI", "GBNCC RFI")}
    best = {lab: max(v.values()) for lab, v in T.items()}
    within = [m for m in elig if all(T[l][m] >= best[l] - 0.02 for l in T)]
    out["v0_rule"] = {"T": T, "best": best, "within_0.02_both": within, "chosen_by_simplicity": within[0] if within else None,
                      "documented": report["v0"]["chosen"]}
    # row-level pulsar-vs-rest ROC per survey (EXP-001..003 comparability)
    survey = np.array([r["survey"] for r in records])
    cat = np.array([r["category"] for r in records])
    rl = {}
    for s in ("ao327", "gbncc"):
        p = (survey == s) & (cat == "known_pulsar")
        rest = (survey == s) & (cat != "known_pulsar")
        rfi = (survey == s) & (cat == "rfi")
        rl[s] = {}
        for m in ("E1", "E2", "C1", "LR_img", "hybrid_E2", "duty_area32", "duty_bilinear32", "features_val"):
            rl[s][m] = {"pulsar_vs_rest": row_level_auc(tabs[m], p, rest)[0], "pulsar_vs_rfi_rows": row_level_auc(tabs[m], p, rfi)[0],
                        "documented_pulsar_vs_rest": report["row_level_collapsed"][s.upper() if s == "gbncc" else "AO327"].get(m, {}).get("roc_auc")}
    out["row_level"] = rl
    out["chosen_hyperparameters_documented"] = report["chosen_hyperparameters"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=0)
    args = ap.parse_args()
    folds = json.loads(FOLDS.read_text())
    records = load_records()
    assert [r["plot_id"] for r in records] == folds["plot_ids"]
    result = {
        "input_hashes": {str(p.relative_to(REPO)): sha256(p) for p in (MANIFEST, IDENTITY, FOLDS, BASELINES, EVAL / "full/report.json",
                                                      EVAL / "pilot/report.json", EVAL / "pilot_logodds/report.json",
                                                      EXP010_REPORT, EXP011_REPORT)},
    }
    result["data"] = data_summary(records, folds)
    result["data"]["masking"] = masking_summary(records)
    static = static_scores(records)
    result["exp009"], tables = exp009(records, static, args.boot)
    result["exp010"], _ = exp010(records, static)
    result["exp011"] = exp011(records, tables)
    OUT.write_text(json.dumps(result, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
