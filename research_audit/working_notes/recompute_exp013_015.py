#!/usr/bin/env python3
"""Read-only recomputation of EXP-013 / EXP-014 / EXP-015 headline numbers from saved artifacts.

Research-audit helper. Writes NOTHING to the repository (prints to stdout only).
Run from the repository root:

    .venv/bin/python research_audit/working_notes/recompute_exp013_015.py

Independent implementations are used for every metric (AUC, S/N90 interpolation,
percentile-rank shift, typical-detection AUC T, within-/cross-shape W/X, logistic
scoring). Only data-loading helpers are imported from the repository
(`src.datasets.psc_folds.load_candidate_records`, `attach_identity`, `read_identity`,
`fold_vector`) so that unit keys (night, observation) match the experiments exactly.
"""

from __future__ import annotations

import collections
import csv
import json
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.stats import rankdata
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.datasets.psc_folds import attach_identity, fold_vector, load_candidate_records, read_identity  # noqa: E402

MANIFEST = ROOT / "data/psc/psc_eval_multisurvey.csv"
CACHE = ROOT / "data/psc/raw"
IDENTITY = ROOT / "data/psc/identity/source_identity_v1.csv"
FOLDS = ROOT / "data/psc/folds/folds_v1.json"
E13 = ROOT / "outputs/exp013/main"
E14 = ROOT / "outputs/exp014/main"
E15 = ROOT / "outputs/exp015"
E11ROWS = ROOT / "outputs/exp011/main/rows/features_and_scores.csv"
E09RUNS = ROOT / "outputs/exp009/runs"

ROWS_OUT: list[tuple] = []


def report(section, quantity, documented, recomputed, tol=5e-4):
    if isinstance(documented, str) or isinstance(recomputed, str):
        ok = "MATCH" if str(documented) == str(recomputed) else "DIFF"
    elif documented is None or recomputed is None or (isinstance(documented, float) and np.isnan(documented)):
        ok = "n/a"
    else:
        ok = "MATCH" if abs(float(documented) - float(recomputed)) <= tol else "DIFF"
    ROWS_OUT.append((section, quantity, documented, recomputed, ok))
    fmt = lambda v: "None" if v is None else (f"{v:.4f}" if isinstance(v, (float, np.floating)) else str(v))
    print(f"[{ok:5}] {section:10} {quantity:70} documented={fmt(documented):>10} recomputed={fmt(recomputed):>10}")


# ---------------------------------------------------------------- records
records = load_candidate_records(MANIFEST, CACHE)
attach_identity(records, read_identity(IDENTITY))
folds = json.loads(FOLDS.read_text())
pids = [r["plot_id"] for r in records]
index = {p: i for i, p in enumerate(pids)}
N = len(records)
survey = np.array([r["survey"] for r in records])
category = np.array([r["category"] for r in records])
uncertain = np.array([r["label_uncertain"] for r in records])
source_id = np.array([r["source_id"] or "" for r in records])
geom = np.array([f'{r["subbands"]}x{r["subints"]}x{r["phase_bins"]}' for r in records])
fold = {a: np.array(fold_vector(folds, a, pids)) for a in range(3)}
meta_of = {r["plot_id"]: r for r in records}


def neg_unit(i):
    r = records[i]
    return ("rfi", r["survey"], r["night"]) if r["category"] == "rfi" else ("noise", r["obs"])


# ---------------------------------------------------------------- metrics (independent)
def mw_auc(pos, neg):
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    r = rankdata(np.r_[pos, neg])
    return float((r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def concordant(pos, neg):
    if len(pos) == 0 or len(neg) == 0:
        return 0.0
    r = rankdata(np.r_[pos, neg])
    return float(r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2)


def txw(scores, surv, neg_cat="rfi", rows_mask=None):
    """EXP-009 T plus EXP-010 W/X for one score vector (NaN = unscored)."""
    m = np.ones(N, bool) if rows_mask is None else rows_mask
    pos_rows = np.where(m & (survey == surv) & (category == "known_pulsar"))[0]
    neg_rows = np.where(m & (survey == surv) & (category == neg_cat))[0]
    by_src = collections.defaultdict(list)
    for i in pos_rows:
        by_src[source_id[i]].append(i)
    src_med = np.array([np.median(scores[v]) for v in by_src.values()])
    negs = scores[neg_rows]
    if np.isnan(src_med).any() or np.isnan(negs).any():
        raise ValueError("unscored rows")
    T = concordant(src_med, negs) / (len(src_med) * len(negs))
    # units = source x geometry
    unit_med, unit_key = [], []
    for v in by_src.values():
        v = np.array(v)
        for g in sorted(set(geom[v])):
            unit_med.append(np.median(scores[v[geom[v] == g]]))
            unit_key.append(g)
    unit_med, unit_key = np.array(unit_med), np.array(unit_key)
    nkey = geom[neg_rows]
    total = concordant(unit_med, negs)
    within, wp = 0.0, 0
    for g in set(unit_key) & set(nkey):
        p, n = unit_med[unit_key == g], negs[nkey == g]
        within += concordant(p, n)
        wp += len(p) * len(n)
    W = within / wp if wp else float("nan")
    cp = len(unit_med) * len(negs) - wp
    X = (total - within) / cp if cp else float("nan")
    return T, W, X, len(src_med)


def mean_txw(score_sets, surv, neg_cat="rfi"):
    vals = np.array([txw(s, surv, neg_cat)[:3] for s in score_sets])
    return np.nanmean(vals, axis=0)


def snr90(aucs):
    pts = [(0.0, 0.5)] + sorted(aucs.items())
    for (s0, a0), (s1, a1) in zip(pts, pts[1:]):
        if a1 >= 0.90:
            return float(s0) if a0 >= 0.90 else float(s1 if a1 == a0 else s0 + (0.90 - a0) * (s1 - s0) / (a1 - a0))
    return None


def pct_rank(ref, vals):
    ref = np.sort(ref)
    lo = np.searchsorted(ref, vals, "left")
    hi = np.searchsorted(ref, vals, "right")
    return 100.0 * (lo + 0.5 * (hi - lo)) / len(ref)


def log_odds(lg):
    lg = np.asarray(lg, float)
    return lg[..., 0] - np.logaddexp(lg[..., 1], lg[..., 2])


# =================================================================== EXP-013
print("\n==================== EXP-013 ====================")
r13 = json.loads((E13 / "report.json").read_text())
held = [i for i in range(N) if fold[0][i] == 0 and not uncertain[i]]
cnt = collections.Counter(f"{survey[i]}_{category[i]}" for i in held)
for k, v in r13["held_out_counts"].items():
    report("EXP-013", f"held-out count {k}", v, cnt[k], tol=0)
report("EXP-013", "held-out total (non-uncertain, a0 fold0)", 521, len(held), tol=0)

p1 = collections.defaultdict(dict)
with open(E13 / "rows/part_one.csv") as f:
    for row in csv.DictReader(f):
        p1[row["condition"]][row["plot_id"]] = row
bg_ids = list(p1["background"].keys())
bg_survey = np.array([meta_of[p]["survey"] for p in bg_ids])
bg_cat = np.array([meta_of[p]["category"] for p in bg_ids])
report("EXP-013", "part I backgrounds (noise+RFI rows)", 370, len(bg_ids), tol=0)
report("EXP-013", "part I conditions incl. background", 31, len(p1), tol=0)


def p1_scores(cond, col, ids=bg_ids):
    return np.array([float(p1[cond][p][col]) for p in ids])


SCORERS13 = ("hybrid", "cnn", "duty_area32", "duty_native")
for s in ("ao327", "gbncc"):
    for c in ("noise", "rfi"):
        m = (bg_survey == s) & (bg_cat == c)
        for name in SCORERS13:
            for w in ("0.02", "0.05", "0.1", "0.2"):
                b = p1_scores("background", name)[m]
                aucs = {}
                for snr in (3, 5, 8, 12, 20, 35):
                    inj = p1_scores(f"broadband_w{w}_s{snr}", name)[m]
                    aucs[snr] = roc_auc_score(np.r_[np.ones(len(inj)), np.zeros(len(b))], np.r_[inj, b])
                doc = r13["part_one"][f"{s}_{c}"]["scorers"][name]["snr90"][f"w{w}"]
                rec = snr90(aucs)
                if w == "0.05" or c == "noise":
                    if doc is None or rec is None:
                        report("EXP-013", f"S/N90 {name} {s} {c} w{w} ('>35' = never)", ">35" if doc is None else f"{doc:.3f}", ">35" if rec is None else f"{rec:.3f}")
                    else:
                        report("EXP-013", f"S/N90 {name} {s} {c} w{w}", doc, rec, tol=1e-3)
        # physics ordering medians at S/N 12 (noise and RFI)
        for name in ("hybrid", "cnn"):
            bb = p1_scores("broadband_w0.05_s12", name)[m]
            for v in ("narrowband", "bursty"):
                vv = p1_scores(f"{v}_w0.05_s12", name)[m]
                report("EXP-013", f"median(broadband-{v}) S/N12 {name} {s} {c}", r13["part_one"][f"{s}_{c}"]["scorers"][name]["physics"][f"{v}_s12"]["median"], float(np.median(bb - vv)), tol=1e-4)

# CNN GBNCC-noise recovery AUC at S/N 12 and 35 (w 0.05)
m = (bg_survey == "gbncc") & (bg_cat == "noise")
b = p1_scores("background", "cnn")[m]
for snr, doc in ((12, 0.68), (35, 0.86)):
    inj = p1_scores(f"broadband_w0.05_s{snr}", "cnn")[m]
    report("EXP-013", f"CNN recovery AUC GBNCC noise w0.05 S/N{snr} (results.md, 2 d.p.)", doc, roc_auc_score(np.r_[np.ones(len(inj)), np.zeros(len(b))], np.r_[inj, b]), tol=0.006)

# Part II
p2 = collections.defaultdict(dict)
with open(E13 / "rows/part_two.csv") as f:
    for row in csv.DictReader(f):
        p2[row["edit"]][row["plot_id"]] = row
pop_ids = list(p2["phase_roll"].keys())
pop_survey = {p: meta_of[p]["survey"] for p in pop_ids}
ref = {s: {n: np.array([float(p2["phase_roll"][p][f"{n}_before"]) for p in pop_ids if pop_survey[p] == s]) for n in SCORERS13} for s in ("ao327", "gbncc")}
for edit in ("phase_roll", "freq_reverse", "fill_blank_tvp", "blank_half_tvp", "fill_masked_fvp"):
    for s in ("ao327", "gbncc"):
        ids = [p for p in p2[edit] if pop_survey[p] == s]
        if not ids:
            continue
        for n in SCORERS13:
            before = np.array([float(p2[edit][p][f"{n}_before"]) for p in ids])
            after = np.array([float(p2[edit][p][f"{n}_after"]) for p in ids])
            sh = pct_rank(ref[s][n], after) - pct_rank(ref[s][n], before)
            doc = r13["part_two"][edit]["surveys"][s][n]
            report("EXP-013", f"{edit} {s} {n}: median|shift| (n={len(ids)})", doc["median_abs_shift"], float(np.median(np.abs(sh))), tol=0.05)
            report("EXP-013", f"{edit} {s} {n}: frac>10", doc["frac_over_10"], float(np.mean(np.abs(sh) > 10)), tol=0.003)
            if edit == "freq_reverse" and s == "gbncc" and n == "cnn":
                cats = np.array([meta_of[p]["category"] for p in ids])
                for c in ("known_pulsar", "rfi", "noise"):
                    report("EXP-013", f"freq_reverse gbncc cnn mean shift {c}", doc["by_class"][c]["mean_shift"], float(np.mean(sh[cats == c])), tol=0.1)
            if (edit, s, n) in (("fill_blank_tvp", "ao327", "cnn"), ("fill_masked_fvp", "gbncc", "cnn")):
                cats = np.array([meta_of[p]["category"] for p in ids])
                report("EXP-013", f"{edit} {s} cnn mean shift RFI", doc["by_class"]["rfi"]["mean_shift"], float(np.mean(sh[cats == "rfi"])), tol=0.1)

# =================================================================== EXP-014
print("\n==================== EXP-014 ====================")
r14 = json.loads((E14 / "report.json").read_text())
f0 = {}
with open(E14 / "rows/fold0_scores.csv") as f:
    for row in csv.DictReader(f):
        f0[row["plot_id"]] = row
report("EXP-014", "fold0_scores rows (521 non-uncertain + uncertain pulsars)", None, len(f0), tol=0)
# consistency with EXP-013 stored before-scores
mx = 0.0
for p in pop_ids:
    for n13, n14 in (("hybrid", "assignment0_hybrid"), ("cnn", "cnn"), ("duty_area32", "duty_area32"), ("duty_native", "duty_native")):
        mx = max(mx, abs(float(p2["phase_roll"][p][f"{n13}_before"]) - float(f0[p][n14])))
report("EXP-014", "max|fold0_scores - EXP-013 part_two before| (hybrid/cnn/duty)", 0.0, mx, tol=1e-6)

# features_val recomputed from frozen coefficients on EXP-013 part I features
fv = r14["frozen_models"]["features_val"]
coef, icpt = np.array(fv["coef"]), np.array(fv["intercept"])
mu, sd = np.array(fv["scaler_mean"]), np.array(fv["scaler_scale"])


def features_val_score(row, surv):
    x = np.array([-float(row["duty_native"]), -float(row["duty_area32"]), float(row["profile_snr"]), float(row["fvp_coherence"]),
                  float(row["fvp_coverage"]), float(row["tvp_coherence"]), float(row["tvp_persistence"]), 1.0 if surv == "gbncc" else 0.0])
    z = ((x - mu) / sd) @ coef.T + icpt
    return z[0] - np.logaddexp(z[1], z[2])


fv_bg = np.array([features_val_score(p1["background"][p], meta_of[p]["survey"]) for p in bg_ids])
fv_stored = np.array([float(f0[p]["features_val"]) for p in bg_ids])
report("EXP-014", "max|features_val (frozen coef on EXP-013 features) - stored| backgrounds", 0.0, float(np.max(np.abs(fv_bg - fv_stored))), tol=1e-4)
for s in ("ao327", "gbncc"):
    m = (bg_survey == s) & (bg_cat == "noise")
    b = fv_bg[m]
    aucs = {}
    for snr in (3, 5, 8, 12, 20, 35):
        inj = np.array([features_val_score(p1[f"broadband_w0.05_s{snr}"][p], meta_of[p]["survey"]) for p in np.array(bg_ids)[m]])
        aucs[snr] = roc_auc_score(np.r_[np.ones(len(inj)), np.zeros(len(b))], np.r_[inj, b])
    report("EXP-014", f"features_val S/N90 noise w0.05 {s}", r14["B"]["acceptance"]["features_val"]["A1_sensitivity"]["snr90_noise_w0.05"][s], snr90(aucs), tol=1e-3)
    bb = np.array([features_val_score(p1["broadband_w0.05_s12"][p], s) for p in np.array(bg_ids)[m]])
    for v, doc in (("bursty", {"ao327": -1.14, "gbncc": -0.82}[s]), ("narrowband", {"ao327": 0.72, "gbncc": 0.52}[s])):
        vv = np.array([features_val_score(p1[f"{v}_w0.05_s12"][p], s) for p in np.array(bg_ids)[m]])
        report("EXP-014", f"features_val median(broadband-{v}) S/N12 noise {s} (results.md 2 d.p.)", doc, float(np.median(bb - vv)), tol=0.006)

# A1: deployed pair's own fold, typical AUC T (fold-0 rows incl. uncertain pulsars)
mask_f0 = np.zeros(N, bool)
for p in f0:
    mask_f0[index[p]] = True
for s, S in (("ao327", "AO327 RFI"), ("gbncc", "GBNCC RFI")):
    for mdl, col in (("hybrid", "assignment0_hybrid"), ("features_val", "features_val"), ("cnn", "cnn"), ("features_train", "features_train")):
        sc = np.full(N, np.nan)
        for p in f0:
            sc[index[p]] = float(f0[p][col])
        T, W, X, ns = txw(sc, s, rows_mask=mask_f0)
        report("EXP-014", f"A1 fold0 T {S} {mdl} (sources={ns})", r14["A1"][S]["models"][mdl]["T"]["value"], T, tol=1e-3)

# A2: all folds from EXP-011 OOF rows
e11 = {}
with open(E11ROWS) as f:
    for row in csv.DictReader(f):
        e11[row["plot_id"]] = row


def e11_sets(name):
    return np.array([[float(e11[p][f"{name}_a{a}"]) for p in pids] for a in range(3)])


sets = {n: e11_sets(n) for n in ("hybrid_E2", "features_val", "E2", "LR_img", "C1", "duty_native")}
pts = {(n, s): mean_txw(v, s) for n, v in sets.items() for s in ("ao327", "gbncc")}
for s, S in (("ao327", "AO327 RFI"), ("gbncc", "GBNCC RFI")):
    for n in ("hybrid_E2", "features_val", "E2", "LR_img"):
        report("EXP-014", f"A2 T {S} {n}", r14["A2"][S]["models"][n]["T"]["value"], pts[(n, s)][0], tol=1e-4)
    for a, b in (("hybrid_E2", "features_val"), ("E2", "features_val"), ("hybrid_E2", "LR_img")):
        key = f"{a} - {b}"
        if key in r14["A2"][S]["contrasts"]:
            for i, st in enumerate("TWX"):
                report("EXP-014", f"A2 {S} {key} {st}", r14["A2"][S]["contrasts"][key][st]["value"], pts[(a, s)][i] - pts[(b, s)][i], tol=1e-4)
    for n in ("C1", "duty_native"):
        report("EXP-014", f"context (EXP-011) T {S} {n}", None, pts[(n, s)][0])
# row-level pulsar-vs-rest
for s in ("ao327", "gbncc"):
    m = survey == s
    y = (category == "known_pulsar").astype(int)
    for n in ("hybrid_E2", "features_val", "E2"):
        v = np.mean([roc_auc_score(y[m], sets[n][a][m]) for a in range(3)])
        report("EXP-014", f"A2 row-level pulsar-vs-rest ROC {s} {n}", r14["A2_row_level"][s][n]["roc_auc"], v, tol=1e-6)

# =================================================================== EXP-015
print("\n==================== EXP-015 ====================")


def read_logits(path):
    out = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            out[(r["plot_id"], r["split"])] = np.array([float(r["logit_known_pulsar"]), float(r["logit_rfi"]), float(r["logit_noise"])])
    return out


gate_ours = read_logits(E15 / "gate/base_a0_f0/scores.csv")
gate_theirs = read_logits(E09RUNS / "E2_a0_f0_s42/scores.csv")
report("EXP-015", "gate: max|retrained base - EXP-009 E2 logits| (rows=%d)" % len(gate_theirs), 0.0, max(float(np.abs(gate_ours[k] - gate_theirs[k]).max()) for k in gate_theirs), tol=1e-9)


def run_dir(cfg, a, k):
    return E09RUNS / f"E2_a{a}_f{k}_s{42 + 100 * a + k}" if cfg == "base" else E15 / "runs" / f"{cfg}_a{a}_f{k}"


def cnn_sets(cfg, assignments):
    val = np.full((len(assignments), N), np.nan)
    test = np.full((len(assignments), N), np.nan)
    for pos, a in enumerate(assignments):
        for k in range(5):
            for (p, split), lg in read_logits(run_dir(cfg, a, k) / "scores.csv").items():
                (val if split == "val" else test)[pos, index[p]] = log_odds(lg)
    return val, test


scr = json.loads((E15 / "screen/report.json").read_text())
CONFIGS = ["base", "area", "rownorm", "area_rownorm", "maskch", "aug_phase", "aug_freq", "aug_mask", "aug_all", "res64", "pcnn", "robust", "robust_pcnn", "robust_pcnn64", "robust_pcnn_mask"]
devT = {}
for c in CONFIGS:
    v, _ = cnn_sets(c, [0])
    for s, S in (("ao327", "AO327 RFI"), ("gbncc", "GBNCC RFI")):
        devT[(c, S)] = txw(v[0], s)[0]
        report("EXP-015", f"TrackA dev T {S} {c}", scr["dev_T"][S][c]["value"], devT[(c, S)], tol=1e-6)
# re-derive selection
base = {S: devT[("base", S)] for S in ("AO327 RFI", "GBNCC RFI")}
rows = []
for c in CONFIGS[1:]:
    elig = all(devT[(c, S)] >= base[S] - 0.02 for S in base)
    rows.append((not elig, -scr["acceptance"][c]["criteria_met"], -np.mean([devT[(c, S)] for S in base]), c, elig))
rows.sort()
sel = [r[3] for r in rows if r[4]][:3]
print("  re-derived Track A ranking:", [(r[3], "elig" if r[4] else "inelig", -r[1], round(-r[2], 4)) for r in rows])
report("EXP-015", "Track A selection (top 3)", ",".join(scr["selection"]["selected"]), ",".join(sel))

# epochs at ceiling
ceil = collections.Counter()
for d in sorted((E15 / "runs").iterdir()):
    md = json.loads((d / "metadata.json").read_text())
    ceil[md["best_epoch"] == 40] += 1
print(f"  EXP-015 runs whose best epoch == 40 (last epoch): {ceil[True]} of {sum(ceil.values())}")

# thorough: CNN-only dev T (3 assignments pooled val) and test T
th = json.loads((E15 / "thorough/report.json").read_text())
for c in ("base", "area_rownorm", "res64", "robust_pcnn64"):
    v, t = cnn_sets(c, [0, 1, 2])
    for s, S in (("ao327", "AO327 RFI"), ("gbncc", "GBNCC RFI")):
        dT = float(np.mean([txw(v[a], s)[0] for a in range(3)]))
        report("EXP-015", f"thorough dev T {S} cnn_{c}", th["dev_T"][S][f"cnn_{c}"]["value"], dT, tol=1e-6)
        T, W, X = mean_txw(t, s)
        for st, val in zip("TWX", (T, W, X)):
            report("EXP-015", f"final test {st} {S} cnn_{c}", th["final_test"][S]["models"][f"cnn_{c}"][st]["value"], val, tol=1e-6)
    m_ao, m_gb = survey == "ao327", survey == "gbncc"
    y = (category == "known_pulsar").astype(int)
    for s, m in (("ao327", m_ao), ("gbncc", m_gb)):
        rl = np.mean([roc_auc_score(y[m], t[a][m]) for a in range(3)])
        report("EXP-015", f"final row-level pulsar-vs-rest ROC {s} cnn_{c}", th["final_row_level"][s][f"cnn_{c}"]["roc_auc"], rl, tol=1e-6)

# Track B
tb = np.load(E15 / "cache/trackB_predictions.npz")
fe = json.loads((E15 / "features/report.json").read_text())
for n in ("LR_v1", "LR_v2", "LR_v1v2"):
    for s, S in (("ao327", "AO327 RFI"), ("gbncc", "GBNCC RFI")):
        dT = float(np.mean([txw(tb[f"{n}_dev"][a], s)[0] for a in range(3)]))
        report("EXP-015", f"TrackB dev T {S} {n}", fe["dev_T"][S][n]["value"], dT, tol=1e-6)
for n in ("twin_v1", "twin_v2", "LR_v2"):
    for s, S in (("ao327", "AO327 RFI"), ("gbncc", "GBNCC RFI")):
        T, W, X = mean_txw(tb[f"{n}_test"], s)
        for st, val in zip("TWX", (T, W, X)):
            report("EXP-015", f"final test {st} {S} {n}", th["final_test"][S]["models"][n][st]["value"], val, tol=1e-6)
        if n in ("twin_v1", "twin_v2"):
            dT = float(np.mean([txw(tb[f"{n}_dev"][a], s)[0] for a in range(3)]))
            report("EXP-015", f"thorough dev T {S} {n} (cross-fit)", th["dev_T"][S][n]["value"], dT, tol=1e-6)
report("EXP-015", "max|twin_v1_test - EXP-011 features_val| (identity check)", 0.0, float(np.nanmax(np.abs(tb["twin_v1_test"] - sets["features_val"]))), tol=1e-5)
report("EXP-015", "max|LR_v1_test - EXP-011 LR_img| (identity check)", 0.0, float(np.nanmax(np.abs(tb["LR_v1_test"] - sets["LR_img"]))), tol=1e-5)
# GBNCC contrast twin_v2 - twin_v1
for st_i, st in enumerate("TWX"):
    a = mean_txw(tb["twin_v2_test"], "gbncc")[st_i] - mean_txw(tb["twin_v1_test"], "gbncc")[st_i]
    report("EXP-015", f"GBNCC contrast twin_v2 - twin_v1 {st}", th["final_test"]["GBNCC RFI"]["contrasts"]["twin_v2 - twin_v1"][st]["value"], a, tol=1e-6)

# recommendation rule re-derivation
dev = th["dev_T"]
best = {S: max(v["value"] for v in dev[S].values()) for S in dev}
print(f"  best dev T: {best}; argmax: {[max(dev[S], key=lambda n: dev[S][n]['value']) for S in dev]}")
for n in sorted(dev["GBNCC RFI"]):
    gaps = {S: best[S] - dev[S][n]["value"] for S in dev}
    a1 = th["dev_acceptance"][n]["A1_sensitivity"]["pass"]
    a3 = th["dev_acceptance"][n]["A3_invariance"]["pass"]
    within = all(g <= 0.02 for g in gaps.values())
    print(f"  {n:26} gapAO={gaps['AO327 RFI']:.4f} gapGB={gaps['GBNCC RFI']:.4f} within0.02={within} A1={a1} A3={a3} qualifies={within and a1 and a3}")
report("EXP-015", "LR_v2 GBNCC dev-T gap to best (doc 0.0206)", 0.0206, best["GBNCC RFI"] - dev["GBNCC RFI"]["LR_v2"]["value"], tol=1e-4)

# cross-fit fallback check (twin dev predictions): does any half lack a class -> fit on all val rows (leak)?
labels = {"known_pulsar": 0, "rfi": 1, "noise": 2}
fallback = []
for a in range(3):
    for k in range(5):
        vk = np.where(fold[a] == (k + 1) % 5)[0]
        for h in (0, 1):
            fit = [i for i in vk if (zlib.crc32(repr(("source", records[i]["source_id"]) if category[i] == "known_pulsar" else neg_unit(i)).encode()) % 2) != h and not uncertain[i]]
            if len({labels[category[i]] for i in fit}) < 3:
                fallback.append((a, k, h))
print(f"  cross-fit fallback (half lacking a class => stacker fit on ALL val rows incl. target half): {len(fallback)} of 30 halves: {fallback}")

# Track C counts
dq = json.loads((E15 / "dataquality/report.json").read_text())
for key, v in dq["balance"].items():
    s, c = key.split("_", 1)
    m = (survey == s) & (category == c)
    units = {source_id[i] if c == "known_pulsar" else (records[i]["night"] if c == "rfi" else records[i]["obs"]) for i in np.where(m)[0]}
    report("EXP-015", f"TrackC rows {key}", v["rows"], int(m.sum()), tol=0)
    report("EXP-015", f"TrackC units {key}", v["units"], len(units), tol=0)
report("EXP-015", "TrackC label_uncertain rows", dq["labels"]["label_uncertain_rows"], int(uncertain.sum()), tol=0)
with open(MANIFEST) as f:
    man = {r["plot_id"]: r for r in csv.DictReader(f)}
for key, dist in dq["labels"]["psc_count_distribution"].items():
    s, c = key.split("_", 1)
    ones = sum(1 for p in pids if man[p]["survey"] == s and man[p]["source_category"] == c and int(man[p]["psc_count"]) == 1)
    tot = sum(1 for p in pids if man[p]["survey"] == s and man[p]["source_category"] == c)
    report("EXP-015", f"TrackC share single-grader {key}", dist.get("1", 0) / tot, ones / tot, tol=1e-9)
ident = list(csv.DictReader(open(IDENTITY)))
mc = collections.Counter(r["match_class"].split()[0] for r in ident if r["match_class"])
report("EXP-015", "TrackC ATNF match class D (no match) rows", dq["labels"]["match_classes"]["D"], mc.get("D", 0), tol=0)

# blank-row fractions (Track C table) from raw arrays
blank = collections.defaultdict(lambda: [[], []])
for p in pids:
    pay = json.loads((CACHE / f"{p}.json").read_text())
    Fv, Tv = np.asarray(pay["FvP"], float), np.asarray(pay["TvP"], float)
    key = f"{meta_of[p]['survey']}_{meta_of[p]['category']}"
    blank[key][0].append(float(np.mean(np.ptp(Fv, axis=1) == 0)))
    blank[key][1].append(float(np.mean(np.ptp(Tv, axis=1) == 0)))
for key, (bf, bt) in blank.items():
    report("EXP-015", f"TrackC mean blank_fvp_frac {key}", dq["artifact_table"][key]["blank_fvp_frac"]["mean"], float(np.mean(bf)), tol=1e-6)
    report("EXP-015", f"TrackC mean blank_tvp_frac {key}", dq["artifact_table"][key]["blank_tvp_frac"]["mean"], float(np.mean(bt)), tol=1e-6)
    print(f"         share of {key} candidates with >=1 blank TvP row: {np.mean(np.array(bt) > 0):.3f}; with >=1 blank FvP row: {np.mean(np.array(bf) > 0):.3f}")

print("\nSUMMARY:", collections.Counter(r[4] for r in ROWS_OUT))
