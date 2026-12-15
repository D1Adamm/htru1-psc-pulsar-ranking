"""Read-only recomputation of EXP-012/012P, EXP-016 and EXP-017 headline numbers.

Research audit helper. It trains nothing, fetches nothing and writes only
research_audit/working_notes/recompute_exp012_016_017_output.json (aggregates only:
no plot IDs, no per-candidate values, no PSC listing content).

Run from the repository root:
    .venv/bin/python research_audit/working_notes/recompute_exp012_016_017.py

Inputs (all read-only):
  - data/exp012/pilot/{rows.csv, ai_grades/*.csv, ai_unblinded.csv, imports.json,
    authorization.json, status.json}         (local, git-ignored; counts only)
  - data/exp012/feasibility/audit.json      (local, git-ignored; aggregate keys only)
  - outputs/exp012/frozen/{manifest.json, artifacts/*/*/stacker.json, config.json}
  - outputs/exp015/runs/<cfg>_a<a>_f<k>/scores.csv and outputs/exp009/runs/E2_*/scores.csv
    (stored CNN logits, 6 decimals; frozen scorer differs by <= 5.2e-6)
  - outputs/exp015/cache/features.npz      (v1/v2 features, identical to frozen code)
  - outputs/exp011/main/rows/features_and_scores.csv (baselines per row)
  - outputs/exp016/selection/report.json, outputs/exp017/audit/report.json (documented)
  - data/psc/psc_eval_multisurvey.csv + data/psc/raw (via load_candidate_records)

Method notes:
  - EXP-016 test-fold scores are rebuilt as in the frozen scorer: stacker input =
    [CNN pulsar log-odds from the stored test logits, 7 features, survey flag] (hybrids)
    or [7 v2 features] (LR_v2); score = pulsar log-odds of the 3-class stacker.
  - T/W/X are recomputed with the repository's own evaluate_population (same seed 15015,
    2000 draws) AND, for T point values, with an independent minimal implementation
    (median per source vs RFI rows, Mann-Whitney, mean over the 3 assignments).
"""

from __future__ import annotations

import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
OUT = REPO / "research_audit" / "working_notes" / "recompute_exp012_016_017_output.json"

CANDS = ["LR_v2", "hybrid_E2", "hybrid_area_rownorm_v1", "hybrid_robust_pcnn64_v1"]
INSTANCES = [f"a{a}_f{k}" for a in range(3) for k in range(5)]
FROZEN = REPO / "outputs" / "exp012" / "frozen"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------
# Part A: EXP-012P pilot ledger (counts only)
# ------------------------------------------------------------------------------------------
def pilot_counts() -> dict:
    base = REPO / "data" / "exp012" / "pilot"
    out: dict = {}
    rows = list(csv.DictReader((base / "rows.csv").open()))
    out["rows_csv_rows"] = len(rows)
    out["rows_by_survey_tab"] = dict(collections.Counter(f"{r['survey']}/{r['tab']}" for r in rows))
    out["eligible_by_survey_tab"] = dict(collections.Counter(f"{r['survey']}/{r['tab']}" for r in rows if r["eligible"].lower() in ("true", "1", "yes")))
    out["selected_by_survey_tab"] = dict(collections.Counter(f"{r['survey']}/{r['tab']}" for r in rows if r["selected"].lower() in ("true", "1", "yes")))
    out["status_values_selected"] = dict(collections.Counter(f"{r['survey']}/{r['tab']}:{r['status']}" for r in rows if r["selected"].lower() in ("true", "1", "yes")))
    out["route_values_selected"] = dict(collections.Counter(r["route"] for r in rows if r["selected"].lower() in ("true", "1", "yes")))
    out["ineligible_reasons"] = dict(collections.Counter(r["reason"] for r in rows if r["eligible"].lower() not in ("true", "1", "yes")))
    # distinct units among selected rows (night for rfi/noise, jname for known pulsars)
    sel = [r for r in rows if r["selected"].lower() in ("true", "1", "yes")]
    units = collections.defaultdict(set)
    for r in sel:
        key = r["jname"] if r["tab"] == "known_pulsars" else r["night"]
        units[f"{r['survey']}/{r['tab']}"].add(key)
    out["selected_units_by_survey_tab"] = {k: len(v) for k, v in units.items()}
    out["selected_match_class_known"] = dict(collections.Counter(r["match_class"] for r in sel if r["tab"] not in ("rfi", "noise")))
    # AI grades
    ai = []
    for p in sorted((base / "ai_grades").glob("*.csv")):
        ai += list(csv.DictReader(p.open()))
    out["ai_grade_rows"] = len(ai)
    out["ai_grade_unique_plots"] = len({r["plot_id"] for r in ai})
    out["ai_grades_by_file"] = {p.name: sum(1 for _ in csv.DictReader(p.open())) for p in sorted((base / "ai_grades").glob("*.csv"))}
    out["ai_label_by_survey"] = dict(collections.Counter(f"{r['survey']}:{r['label']}" for r in ai))
    out["ai_confidence"] = dict(collections.Counter(r["confidence"] for r in ai))
    out["ai_flagged"] = dict(collections.Counter(r["flag"] for r in ai))
    out["ai_kind"] = dict(collections.Counter(r["kind"] for r in ai))
    out["ai_crowd_visible"] = dict(collections.Counter(r["crowd_visible"] for r in ai))
    out["ai_graded_on"] = dict(collections.Counter(r["graded_on"] for r in ai))
    out["ai_grader"] = dict(collections.Counter(r["grader"] for r in ai))
    # AI rows needing owner review under Amendment 2 sec 3 (flag, low conf, uncertain/pulsar_like)
    needs = [r for r in ai if r["flag"] == "yes" or r["confidence"] == "low" or r["label"] in ("uncertain", "pulsar_like")]
    out["ai_needing_review_by_rule_excl_crowd_disagreement"] = len(needs)
    # AI label vs the PSC tab the row was listed under (tab = crowd consensus class)
    tab_of = {r["plot_id"]: (r["survey"], r["tab"]) for r in rows}
    out["ai_label_vs_tab"] = dict(collections.Counter(f"{tab_of[r['plot_id']][0]}/{tab_of[r['plot_id']][1]}->{r['label']}" for r in ai if r["plot_id"] in tab_of))
    dis = [r for r in ai if r["plot_id"] in tab_of and r["label"] != tab_of[r["plot_id"]][1]]
    out["ai_disagrees_with_tab"] = len(dis)
    out["ai_needing_review_incl_tab_disagreement"] = len({r["plot_id"] for r in needs} | {r["plot_id"] for r in dis})
    unbl = list(csv.DictReader((base / "ai_unblinded.csv").open()))
    out["ai_unblinded_rows"] = len(unbl)
    ai_by_plot = {r["plot_id"]: r for r in ai}
    out["ai_unblinded_labels"] = dict(collections.Counter(f"{ai_by_plot[u['plot_id']]['survey']}:{ai_by_plot[u['plot_id']]['label']}" for u in unbl if u["plot_id"] in ai_by_plot))
    # owner grades present? (sheets with a filled label column)
    owner_filled = 0
    for p in sorted((base / "sheets").glob("*.csv")):
        for r in csv.DictReader(p.open()):
            if r.get("label", "").strip():
                owner_filled += 1
    out["sheet_rows_with_owner_label_filled"] = owner_filled
    out["sheets_rows"] = {p.name: sum(1 for _ in csv.DictReader(p.open())) for p in sorted((base / "sheets").glob("*.csv"))}
    imports = json.loads((base / "imports.json").read_text())
    out["imports"] = {"n_imports": len(imports), "rows_total": sum(i["rows"] for i in imports), "by_survey_tab": dict(collections.Counter(f"{i['survey']}/{i['tab']}" for i in imports)), "dates": sorted({i["imported_on"] for i in imports})}
    auth = json.loads((base / "authorization.json").read_text())
    out["authorization"] = {k: auth[k] for k in ("kind", "listing_imports", "plot_fetch", "date", "recorded_on")}
    st = json.loads((base / "status.json").read_text())
    out["status_json"] = {k: st[k] for k in ("final_rows", "pending_grades", "ai_grades", "unique_rows_imported", "targets_met", "label_sources", "ineligible_by_reason", "exclusions_sha256")}
    out["status_json_cells"] = {c: {k: v[k] for k in ("selected_units", "selected_rows", "final_units", "target_units", "eligible_units", "imported_rows")} for c, v in st["cells"].items()}
    out["status_json_ai_gate"] = st["ai_gate"]
    out["raw_plots_fetched"] = sorted(str(p.relative_to(REPO)) for p in (REPO / "data" / "exp012").rglob("*.json") if "raw" in p.parts or "sealed" in p.parts)
    out["pilot_freeze_summary_exists"] = (REPO / "outputs" / "exp012" / "pilot_freeze").exists()
    out["pilot_eval_exists"] = (REPO / "outputs" / "exp012" / "pilot_eval").exists()
    return out


def feasibility_counts() -> dict:
    d = json.loads((REPO / "data" / "exp012" / "feasibility" / "audit.json").read_text())
    res = {"listings": {k: {"rows": v.get("rows"), "reuploads_within_tab": v.get("reuploads_within_tab")} for k, v in d["inputs"]["listings"].items()}}
    s = d["scales"].get("1.0") or d["scales"].get("1")
    res["policies_at_1x_fwhm"] = {pol: {sv: {k: v[k] for k in ("sources", "detections", "nights", "observations") if k in v} for sv, v in surveys.items() if isinstance(v, dict)} for pol, surveys in s.items()}
    return res


# ------------------------------------------------------------------------------------------
# Part B: EXP-016 recompute
# ------------------------------------------------------------------------------------------
def load_ctx():
    from importlib.util import module_from_spec, spec_from_file_location

    from src.datasets.psc_folds import attach_identity, fold_vector, load_candidate_records, read_identity

    records = load_candidate_records(REPO / "data/psc/psc_eval_multisurvey.csv", REPO / "data/psc/raw")
    attach_identity(records, read_identity(REPO / "data/psc/identity/source_identity_v1.csv"))
    folds = json.loads((REPO / "data/psc/folds/folds_v1.json").read_text())
    pids = [r["plot_id"] for r in records]
    fold = {a: np.array(fold_vector(folds, a, pids)) for a in range(3)}
    spec = spec_from_file_location("evaluate_exp009", REPO / "scripts/evaluate_exp009.py")
    ev = module_from_spec(spec)
    sys.modules["evaluate_exp009"] = ev
    spec.loader.exec_module(ev)
    pops = ev.populations(records)
    return records, pids, fold, pops


def stacker_logits(st: dict, X: np.ndarray) -> np.ndarray:
    z = (X - np.array(st["scaler_mean"])) / np.array(st["scaler_scale"])
    return z @ np.array(st["coef"]).T + np.array(st["intercept"])


def plo_from_logits(lg: np.ndarray) -> np.ndarray:
    lp = lg - np.logaddexp.reduce(lg, axis=1, keepdims=True)
    return lp[:, 0] - np.logaddexp(lp[:, 1], lp[:, 2])


def cnn_scores_path(cand: str, inst: str) -> Path:
    cfg = json.loads((FROZEN / "artifacts" / cand / inst / "config.json").read_text())
    return REPO / Path(cfg["cnn"]["source_checkpoint"]).parent / "scores.csv"


def test_scores(records, pids, fold) -> tuple[dict, dict]:
    n = len(records)
    index = {p: i for i, p in enumerate(pids)}
    feats = np.load(REPO / "outputs/exp015/cache/features.npz")
    assert list(feats["plot_ids"]) == pids, "feature cache order differs"
    F = {"v1": feats["v1"], "v2": feats["v2"]}
    surv = np.array([[0.0 if r["survey"] == "ao327" else 1.0] for r in records])
    test, logits_a0f0 = {}, {}
    for c in CANDS:
        m = np.full((3, n), np.nan)
        for inst in INSTANCES:
            a, k = int(inst[1]), int(inst[4])
            st = json.loads((FROZEN / "artifacts" / c / inst / "stacker.json").read_text())
            rows = np.where(fold[a] == k)[0]
            if c == "LR_v2":
                X = F["v2"][rows]
            else:
                cnn = np.full(n, np.nan)
                for r in csv.DictReader(cnn_scores_path(c, inst).open()):
                    if r["split"] == "test":
                        lk, lr, ln = float(r["logit_known_pulsar"]), float(r["logit_rfi"]), float(r["logit_noise"])
                        cnn[index[r["plot_id"]]] = lk - np.logaddexp(lr, ln)
                assert not np.isnan(cnn[rows]).any(), f"missing CNN test logits {c}/{inst}"
                X = np.hstack([cnn[rows][:, None], F["v1"][rows], surv[rows]])
            lg = stacker_logits(st, X)
            m[a, rows] = plo_from_logits(lg)
            if inst == "a0_f0":
                full = np.full((n, 3), np.nan)
                full[rows] = lg
                logits_a0f0[c] = (full, X, rows, st)
        test[c] = m
    return test, logits_a0f0


def simple_T(scores_by_a: np.ndarray, records, pos, neg) -> float:
    """Independent minimal T: per assignment, median per source vs RFI rows; mean of 3."""
    from scipy.stats import rankdata

    vals = []
    for s in scores_by_a:
        src = collections.defaultdict(list)
        for i in np.where(pos)[0]:
            src[records[i]["source_id"]].append(s[i])
        med = np.array([np.median(v) for v in src.values()])
        negs = s[np.where(neg)[0]]
        rk = rankdata(np.r_[med, negs])
        vals.append((rk[: len(med)].sum() - len(med) * (len(med) + 1) / 2) / (len(med) * len(negs)))
    return float(np.mean(vals))


def exp016(records, pids, fold, pops, test) -> dict:
    from src.benchmark.source_eval import evaluate_population, row_level

    documented = json.loads((REPO / "outputs/exp016/selection/report.json").read_text())
    sigma = np.array([r["sigma"] for r in records])
    contrasts = [("LR_v2", "hybrid_E2"), ("hybrid_area_rownorm_v1", "hybrid_E2"), ("hybrid_robust_pcnn64_v1", "hybrid_E2"),
                 ("LR_v2", "hybrid_area_rownorm_v1"), ("LR_v2", "hybrid_robust_pcnn64_v1"), ("hybrid_area_rownorm_v1", "hybrid_robust_pcnn64_v1")]
    out: dict = {"populations": {}, "max_abs_diff_vs_documented": 0.0}
    worst = 0.0
    for pop in ("AO327 RFI", "GBNCC RFI"):
        ev = evaluate_population(records, pops[pop], test, contrasts, n_boot=2000, seed=15015, sigma=sigma)
        doc = documented["test_folds"][pop]
        entry = {"sources": ev["sources"], "negative_units": ev["negative_units"], "models": {}, "contrasts": {}}
        for c in CANDS:
            m = ev["models"][c]
            entry["models"][c] = {st: [round(m[st]["value"], 4), round(m[st]["low"], 4), round(m[st]["high"], 4)] for st in ("T", "W", "X")}
            entry["models"][c]["fpr_at_90"] = round(m["fpr_at_90"], 4)
            entry["models"][c]["one_random"] = round(m["one_random"], 4)
            entry["models"][c]["one_strongest"] = round(m["one_strongest"], 4)
            entry["models"][c]["source_pr_auc"] = round(m["source_pr_auc"], 4)
            entry["models"][c]["T_independent_impl"] = round(simple_T(test[c], records, *pops[pop]), 4)
            for st in ("T", "W", "X"):
                for key in ("value", "low", "high"):
                    worst = max(worst, abs(m[st][key] - doc["models"][c][st][key]))
        for name, cc in ev["contrasts"].items():
            entry["contrasts"][name] = {st: [round(cc[st]["value"], 4), round(cc[st]["low"], 4), round(cc[st]["high"], 4)] for st in ("T", "W", "X")}
            for st in ("T", "W", "X"):
                for key in ("value", "low", "high"):
                    worst = max(worst, abs(cc[st][key] - doc["contrasts"][name][st][key]))
        # population composition
        pos, neg = pops[pop]
        entry["rows_pos"] = int(pos.sum())
        entry["rows_neg"] = int(neg.sum())
        entry["label_uncertain_pos_rows_included"] = int(sum(1 for i in np.where(pos)[0] if records[i]["label_uncertain"]))
        out["populations"][pop] = entry
    out["max_abs_diff_vs_documented"] = worst
    out["row_level_pulsar_vs_rest_recomputed"] = {s: {c: round(v["roc_auc"], 4) for c, v in row_level(records, {c: test[c] for c in CANDS}, s).items()} for s in ("ao327", "gbncc")}
    out["row_level_documented"] = {s: {c: round(v["roc_auc"], 4) for c, v in documented["row_level_pulsar_vs_rest"][s].items()} for s in ("ao327", "gbncc")}
    out["h1_like_documented"] = documented["h1_like_noninferiority"]
    out["screen_documented"] = documented["replacement_screen"]
    out["stage_a_surrogate_documented_winners"] = {k: v["winner"] for k, v in documented["stage_a_rule_surrogate"].items()}
    # recomputed H1-like
    out["h1_like_recomputed"] = {c: {pop: out["populations"][pop]["contrasts"][f"{c} - hybrid_E2"]["T"][1] for pop in out["populations"]} for c in CANDS if c != "hybrid_E2"}
    # baselines from EXP-011 per-row file (T only; no bootstrap)
    base_rows = {r["plot_id"]: r for r in csv.DictReader((REPO / "outputs/exp011/main/rows/features_and_scores.csv").open())}
    n = len(records)
    bl = {}
    for name in ("duty_native", "duty_bilinear32", "duty_area32", "C1", "period_dm", "all_metadata", "hybrid_E2"):
        m = np.full((3, n), np.nan)
        for a in range(3):
            col = f"{name}_a{a}"
            for i, p in enumerate(pids):
                v = base_rows[p].get(col, "")
                if v not in ("", "nan", None):
                    m[a, i] = float(v)
        bl[name] = m
    baseline_T = {}
    for pop in ("AO327 RFI", "GBNCC RFI"):
        pos, neg = pops[pop]
        rows = pos | neg
        ok = {k: v for k, v in bl.items() if not np.isnan(v[:, rows]).any()}
        ev = evaluate_population(records, pops[pop], ok, [], n_boot=0, seed=15015)
        baseline_T[pop] = {k: round(v["T"]["value"], 4) for k, v in ev["models"].items()}
        baseline_T[pop]["_missing"] = sorted(set(bl) - set(ok))
    out["baselines_T_from_exp011_rows"] = baseline_T
    # selection-vs-reporting overlap: test folds cover every row once per assignment
    out["rows_scored_per_assignment"] = [int((~np.isnan(test["hybrid_E2"][a])).sum()) for a in range(3)]
    return out


# ------------------------------------------------------------------------------------------
# Part C: EXP-017 recompute (frozen a0_f0 files + stored logits; independent of ONNX path)
# ------------------------------------------------------------------------------------------
def exp017(records, logits_a0f0) -> dict:
    from sklearn.metrics import roc_auc_score

    CLASSES = ["known_pulsar", "rfi", "noise"]
    full, X, rows, st = logits_a0f0["hybrid_area_rownorm_v1"]
    held = [i for i in rows if not records[i]["label_uncertain"]]
    documented = json.loads((REPO / "outputs/exp017/audit/report.json").read_text())

    def unit(rec):
        if rec["category"] == "known_pulsar":
            return ("source", rec["source_id"])
        if rec["category"] == "rfi":
            return ("rfi_night", rec["survey"], rec["night"])
        return ("noise_obs", rec["obs"])

    score = plo_from_logits(full[held]) if len(held) else np.array([])
    sc = dict(zip(held, score))
    res = {"rows": len(held), "deployed_vs_frozen_stacker_note": "frozen a0_f0 stacker with stored CNN logits; EXP-017 used ONNX + extension stacker (P1 7.1e-15, P4 1.0e-5)"}
    for survey in ("ao327", "gbncc", "both"):
        sel = [i for i in held if survey == "both" or records[i]["survey"] == survey]
        lab = [records[i]["category"] for i in sel]
        pred = [CLASSES[int(np.argmax(full[i]))] for i in sel]
        mat = {t: {p: 0 for p in CLASSES} for t in CLASSES}
        for t, p in zip(lab, pred):
            mat[t][p] += 1
        groups = collections.defaultdict(list)
        for i in sel:
            groups[(records[i]["category"], unit(records[i]))].append(i)
        ulab = [k[0] for k in groups]
        ulog = [np.median(full[g], axis=0) for g in groups.values()]
        usc = [float(np.median([sc[i] for i in g])) for g in groups.values()]
        umat = {t: {p: 0 for p in CLASSES} for t in CLASSES}
        for t, lg in zip(ulab, ulog):
            umat[t][CLASSES[int(np.argmax(lg))]] += 1
        rn = [(full[i][1] - full[i][2], records[i]["category"]) for i in sel if records[i]["category"] in ("rfi", "noise")]
        auc_rn = roc_auc_score([1 if c == "rfi" else 0 for _, c in rn], [v for v, _ in rn])
        e = {"rows": len(sel), "units": dict(collections.Counter(ulab)), "A1_rows": mat,
             "A1_row_recall": {t: round(mat[t][t] / max(1, sum(mat[t].values())), 4) for t in CLASSES},
             "A1_units": umat, "A2_rows_auc_rfi_minus_noise": round(float(auc_rn), 4)}
        if survey != "both":
            rng = {c: [round(min(s for s, l in zip(usc, ulab) if l == c), 2), round(max(s for s, l in zip(usc, ulab) if l == c), 2)] for c in CLASSES if c in ulab}
            p = sorted(s for s, l in zip(usc, ulab) if l == "known_pulsar")
            rf = [s for s, l in zip(usc, ulab) if l == "rfi"]
            e["A5_unit_score_range"] = rng
            e["A5_pulsar_units_above_every_rfi_unit"] = sum(v > max(rf) for v in p)
            e["A5_rfi_units_above_lowest_pulsar_unit"] = sum(v > min(p) for v in rf)
            # T on this single held-out fold, pulsar vs RFI (units as in the score reference)
            e["fold0_unit_T_pulsar_vs_rfi"] = round(float(roc_auc_score([1] * len(p) + [0] * len(rf), p + rf)), 4)
        doc = documented["by_survey"][survey]
        e["documented_A1_rows"] = doc["A1_rows"]["matrix_true_by_pred"]
        e["documented_A2_rows_auc"] = round(doc["A2_rows"]["auc_rfi_minus_noise_logit"], 4)
        if survey != "both":
            e["documented_A5_range"] = doc["A5"]["unit_score_range"]
        res[survey] = e
    # A4 shares (both surveys) from frozen stacker
    coef = np.array(st["coef"])
    z_all = (X - np.array(st["scaler_mean"])) / np.array(st["scaler_scale"])
    pos_in_rows = {r: j for j, r in enumerate(rows)}
    contrib = []
    for i in held:
        lg = full[i]
        k = 1 if lg[1] >= lg[2] else 2
        contrib.append((coef[0] - coef[k]) * z_all[pos_in_rows[i]])
    contrib = np.abs(np.array(contrib))
    names = ["cnn_pulsar_log_odds", "duty_native", "duty_area32", "profile_snr", "fvp_coherence", "fvp_coverage", "tvp_coherence", "tvp_persistence", "survey_gbncc"]
    share = contrib.mean(axis=0) / contrib.mean(axis=0).sum()
    res["A4_share_both"] = {n: round(float(s), 4) for n, s in zip(names, share)}
    res["A4_share_both_documented"] = {n: round(v, 4) for n, v in documented["by_survey"]["both"]["A4_share"].items()}
    return res


def hashes() -> dict:
    files = ["outputs/exp012/frozen/manifest.json", "outputs/exp012/planning/report.json", "outputs/exp012/planning/designs.json",
             "experiments/exp012_protocol.md", "outputs/exp016/selection/report.json", "outputs/exp017/audit/report.json",
             "extension/models/hybrid_area_rownorm_v1/stacker.json", "extension/models/hybrid_area_rownorm_v1/cnn_area_rownorm.onnx"]
    out = {}
    for f in files:
        p = REPO / f
        out[f] = sha(p) if p.exists() else None
    man = json.loads((FROZEN / "manifest.json").read_text())
    bad = []
    for c, d in man["candidates"].items():
        for inst, e in d["instances"].items():
            for fname, digest in e["files"].items():
                if sha(FROZEN / "artifacts" / c / inst / fname) != digest:
                    bad.append(f"{c}/{inst}/{fname}")
    out["frozen_artifact_hash_mismatches"] = bad
    out["frozen_artifact_files_checked"] = sum(len(e["files"]) for d in man["candidates"].values() for e in d["instances"].values())
    out["primary_a0_f0_hashes"] = {c: man["candidates"][c]["instances"]["a0_f0"]["files"] for c in CANDS}
    out["data_hashes_in_manifest"] = man["data"]
    out["data_manifest_sha256_now"] = sha(REPO / man["data"]["manifest"])
    return out


def main():
    result = {"pilot": pilot_counts(), "feasibility": feasibility_counts(), "hashes": hashes()}
    records, pids, fold, pops = load_ctx()
    result["n_records"] = len(records)
    test, logits_a0f0 = test_scores(records, pids, fold)
    result["exp016"] = exp016(records, pids, fold, pops, test)
    result["exp017"] = exp017(records, logits_a0f0)
    text = json.dumps(result, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    OUT.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
