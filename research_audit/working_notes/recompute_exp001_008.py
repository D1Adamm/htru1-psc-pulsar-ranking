#!/usr/bin/env python3
"""Read-only recomputation of the headline numbers of EXP-001 .. EXP-008.

Research-audit helper. It never trains, never writes a checkpoint, metric, or
prediction under outputs/, and never fetches from the network. It reads:

  * saved prediction CSVs (outputs/predictions/*.csv)
  * saved metric JSONs (outputs/metrics/*.json)
  * the frozen manifests (data/psc/*.csv) and identity table (data/psc/identity/)
  * the local PSC JSON cache (data/psc/raw/) and HTRU1 batches (data/raw/)
  * the saved checkpoints (outputs/models/*.pt), for CPU inference only

and writes ONE file: research_audit/working_notes/recompute_exp001_008_results.json

Run from the repository root:
    .venv/bin/python research_audit/working_notes/recompute_exp001_008.py

Notes
-----
* Inference is done on CPU. The original runs used Apple MPS, so scores may
  differ from saved CSVs in the ~1e-6 range; any metric that moves because of
  that is flagged in the notes, not hidden.
* Where a record does not say how a number was computed (e.g. "clutter",
  "period alone as a classifier", the EXP-005 bootstrap), several plausible
  definitions are tried and all are reported.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from src.datasets.htru1_dataset import HTRU1Dataset  # noqa: E402
from src.datasets.psc_dataset import (  # noqa: E402
    PSCCachedDataset,
    read_manifest_rows,
    split_indices_by_source_group,
)
from src.datasets.psc_preprocessing import arrays_to_tensor, dmc_to_vector  # noqa: E402
from src.models.baseline_cnn import BaselineCNN  # noqa: E402
from src.models.three_class_head import ThreeClassCNN, collapse_to_pulsar_score  # noqa: E402
from src.psc_metrics import duty_cycle  # noqa: E402

OUT = REPO / "research_audit" / "working_notes" / "recompute_exp001_008_results.json"
RAW = REPO / "data" / "psc" / "raw"
HTRU = REPO / "data" / "raw" / "htru1-batches-py"
torch.set_grad_enabled(False)
R: dict = {}


def rd(path: Path | str) -> list[dict[str, str]]:
    with open(REPO / path, newline="") as f:
        return list(csv.DictReader(f))


def auc(y, s):
    y = np.asarray(y)
    if y.min() == y.max():
        return None
    return float(roc_auc_score(y, s))


def payload(pid: str) -> dict:
    with open(RAW / f"{pid}.json") as f:
        return json.load(f)


def image(pid: str) -> torch.Tensor:
    p = payload(pid)
    return arrays_to_tensor(np.asarray(p["FvP"], float), np.asarray(p["TvP"], float))


def load_binary() -> BaselineCNN:
    m = BaselineCNN()
    ck = torch.load(REPO / "outputs/models/baseline_cnn_best.pt", map_location="cpu", weights_only=False)
    m.load_state_dict(ck["model_state_dict"])
    return m.eval()


def load_three(name: str) -> tuple[ThreeClassCNN, dict]:
    m = ThreeClassCNN()
    ck = torch.load(REPO / f"outputs/models/{name}.pt", map_location="cpu", weights_only=False)
    m.load_state_dict(ck["model_state_dict"])
    return m.eval(), ck


def three_scores(model, images: list[torch.Tensor]):
    logits = torch.cat([model(torch.stack(images[i:i + 256])) for i in range(0, len(images), 256)])
    return logits, collapse_to_pulsar_score(logits).numpy()


def confusion(labels, preds, k=3):
    cm = [[0] * k for _ in range(k)]
    for t, p in zip(labels, preds):
        cm[t][p] += 1
    return cm


def class_summary(labels, preds):
    labels, preds = np.asarray(labels), np.asarray(preds)
    out = {"n": int(len(labels)), "accuracy": float((labels == preds).mean()),
           "confusion": confusion(labels.tolist(), preds.tolist())}
    for i, name in enumerate(("known_pulsar", "rfi", "noise")):
        sup = int((labels == i).sum()); npred = int((preds == i).sum())
        corr = int(((labels == i) & (preds == i)).sum())
        rec = corr / sup if sup else None; prec = corr / npred if npred else None
        out[name] = {"support": sup, "recall": rec, "precision": prec,
                     "f1": (2 * rec * prec / (rec + prec)) if rec and prec else None}
    return out


# =========================================================================== EXP-001
def exp001():
    r: dict = {}
    rows = rd("outputs/predictions/htru1_test_predictions.csv")
    y = np.array([int(x["true_label"]) for x in rows])
    p = np.array([float(x["pulsar_probability"]) for x in rows])
    pred = (p >= 0.5).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum()); fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    prec = tp / (tp + fp); rec = tp / (tp + fn)
    order = np.argsort(-p, kind="mergesort"); ranked = y[order]
    r["from_csv"] = {
        "n": int(len(y)), "n_pulsar": int(y.sum()),
        "roc_auc": float(roc_auc_score(y, p)), "pr_auc_average_precision": float(average_precision_score(y, p)),
        "precision": prec, "recall": rec, "f1": 2 * prec * rec / (prec + rec),
        "accuracy": float((pred == y).mean()), "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "predicted_label_column_matches_threshold": bool(all(int(x["predicted_label"]) == q for x, q in zip(rows, pred))),
        **{f"pulsars_in_top_{k}": int(ranked[:k].sum()) for k in (10, 50, 100, 200)},
        **{f"recall_at_top_{k}": float(ranked[:k].sum() / y.sum()) for k in (100, 500, 1000)},
        "n_pulsar_scores_tied_at_top": int((p == p.max()).sum()),
    }
    # bootstrap CIs (not in the record; added for the paper)
    rng = np.random.default_rng(0)
    aucs, aps, f1s = [], [], []
    for _ in range(2000):
        idx = rng.integers(0, len(y), len(y))
        yy, pp = y[idx], p[idx]
        aucs.append(roc_auc_score(yy, pp)); aps.append(average_precision_score(yy, pp))
        pr = (pp >= 0.5); t = (pr & (yy == 1)).sum(); f1s.append(2 * t / (pr.sum() + (yy == 1).sum()))
    r["bootstrap_95ci_seed0_2000"] = {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
                                      for k, v in (("roc_auc", aucs), ("pr_auc", aps), ("f1", f1s))}

    # Dataset composition and the 80/20 split
    train = HTRU1Dataset([HTRU / f"data_batch_{i}" for i in range(1, 6)])
    test = HTRU1Dataset([HTRU / "test_batch"])
    per_batch = {}
    for i in range(1, 6):
        d = HTRU1Dataset([HTRU / f"data_batch_{i}"])
        per_batch[f"data_batch_{i}"] = int(d.labels.sum())
    per_batch["test_batch"] = int(test.labels.sum())
    gen = torch.Generator().manual_seed(42)
    perm = torch.randperm(50000, generator=gen)
    tr_idx, va_idx = perm[:40000], perm[40000:]
    ntr = int(train.labels[tr_idx].sum()); nva = int(train.labels[va_idx].sum())
    r["htru1_composition"] = {
        "pulsars_per_batch": per_batch, "train_pool_pulsars": int(train.labels.sum()),
        "train_split_pulsars": ntr, "val_split_pulsars": nva,
        "pos_weight_recomputed": (40000 - ntr) / ntr,
        "filename_overlap_train_test": len(set(train.filenames) & set(test.filenames)),
        "csv_filenames_equal_test_batch_order": [x["filename"] for x in rows] == test.filenames,
    }
    # exact-duplicate images between train pool and test (2-channel and 3-channel)
    tr_hash = {train.images[i].numpy().tobytes(): i for i in range(len(train))}
    dups = [(test.filenames[j], train.filenames[tr_hash[test.images[j].numpy().tobytes()]],
             "val" if tr_hash[test.images[j].numpy().tobytes()] in set(va_idx.tolist()) else "train")
            for j in range(len(test)) if test.images[j].numpy().tobytes() in tr_hash]
    r["htru1_composition"]["test_images_with_exact_2ch_duplicate_in_train"] = dups
    keep = np.array([x["filename"] not in {d[0] for d in dups} for x in rows])
    r["htru1_composition"]["test_metrics_excluding_duplicates"] = {
        "n": int(keep.sum()), "n_pulsar": int(y[keep].sum()), "roc_auc": float(roc_auc_score(y[keep], p[keep])),
        "pr_auc": float(average_precision_score(y[keep], p[keep])),
        "duplicate_scores": [float(p[i]) for i in np.where(~keep)[0]]}

    # CPU re-inference: validation F1 at the stored checkpoint, and test-set agreement
    model = load_binary()
    def probs(ds, idx=None):
        X = ds.images if idx is None else ds.images[idx]
        return torch.sigmoid(torch.cat([model(X[i:i + 1024]) for i in range(0, len(X), 1024)])).view(-1).numpy()
    pv = probs(train, va_idx); yv = train.labels[va_idx].numpy()
    t = int(((pv >= 0.5) & (yv == 1)).sum()); P = int((pv >= 0.5).sum())
    r["cpu_reinference"] = {"val_f1": 2 * t / (P + int(yv.sum())), "val_tp": t, "val_pred_pos": P,
                            "val_roc_auc": float(roc_auc_score(yv, pv))}
    pt = probs(test)
    r["cpu_reinference"]["test_max_abs_diff_vs_csv"] = float(np.abs(pt - p).max())
    r["cpu_reinference"]["test_roc_auc"] = float(roc_auc_score(y, pt))
    ck = torch.load(REPO / "outputs/models/baseline_cnn_best.pt", map_location="cpu", weights_only=False)
    r["checkpoint"] = {"epoch": ck["epoch"], "val_f1": ck["val_f1"], "pos_weight": float(ck["pos_weight"]),
                       "seed": ck["random_seed"], "optimizer_lr": ck["optimizer_state_dict"]["param_groups"][0]["lr"],
                       "adam_step_count": float(next(iter(ck["optimizer_state_dict"]["state"].values()))["step"]),
                       "n_params": sum(v.numel() for v in ck["model_state_dict"].values()),
                       "steps_per_epoch_if_bs64": math.ceil(40000 / 64), "steps_per_epoch_if_bs32": math.ceil(40000 / 32)}
    R["EXP-001"] = r


# =========================================================================== EXP-002
def exp002():
    r: dict = {}
    rows = rd("outputs/predictions/psc_ranked_candidates.csv")
    man = {x["plot_id"]: x for x in rd("data/psc/psc_eval_candidates.csv")}
    r["n_rows"] = len(rows); r["ids_match_manifest"] = {x["plot_id"] for x in rows} == set(man)
    r["fetch_ok"] = sum(x["fetch_status"] == "fetched" and x["preprocessing_status"] == "ok" for x in rows)
    cat = {c: [x for x in rows if x["source_category"] == c] for c in ("known_pulsar", "rfi", "noise")}
    s = {c: np.array([float(x["score"]) for x in v]) for c, v in cat.items()}
    r["per_category"] = {c: {"n": len(v), "median": float(np.median(v)), "mean": float(v.mean()),
                             "n_ge_0.5": int((v >= 0.5).sum()), "min": float(v.min()), "max": float(v.max())}
                         for c, v in s.items()}
    r["pulsar_vs_noise_auc"] = auc([1] * 50 + [0] * 50, np.r_[s["known_pulsar"], s["noise"]])
    r["pulsar_vs_rfi_auc"] = auc([1] * 50 + [0] * 50, np.r_[s["known_pulsar"], s["rfi"]])
    r["min_rfi_score"] = float(s["rfi"].min())
    r["pulsars_below_min_rfi"] = int((s["known_pulsar"] < s["rfi"].min()).sum())
    y = np.array([int(x["label"]) for x in rows]); sc = np.array([float(x["score"]) for x in rows])
    r["per_detection"] = {"roc_auc": auc(y, sc), "pr_auc": float(average_precision_score(y, sc)),
                          "recall_at_10": float(y[np.argsort(-sc)][:10].sum() / y.sum()),
                          "recall_at_50": float(y[np.argsort(-sc)][:50].sum() / y.sum()),
                          "precision_at_10": float(y[np.argsort(-sc)][:10].mean())}
    # per-source collapse rules
    groups = defaultdict(list)
    for x in rows:
        groups[x["source_group"]].append((float(x["score"]), int(x["label"]), x["source_category"]))
    def collapse(rule):
        ys, ss, cs = [], [], []
        for g, v in groups.items():
            lab = v[0][1]; c = v[0][2]
            if rule == "best_all":
                ys.append(lab); ss.append(max(a for a, _, _ in v)); cs.append(c)
            elif rule == "median_all":
                ys.append(lab); ss.append(float(np.median([a for a, _, _ in v]))); cs.append(c)
            elif rule == "pos_only":
                if lab == 1:
                    ys.append(1); ss.append(max(a for a, _, _ in v)); cs.append(c)
                else:
                    for a, _, _ in v:
                        ys.append(0); ss.append(a); cs.append(c)
        return np.array(ys), np.array(ss), np.array(cs)
    r["per_source"] = {}
    for rule in ("best_all", "median_all", "pos_only"):
        yy, ss, cc = collapse(rule)
        m = cc != "noise"
        o = np.argsort(-ss, kind="mergesort")
        r["per_source"][rule] = {"n_units": int(len(yy)), "roc_auc": auc(yy, ss),
                                 "pr_auc": float(average_precision_score(yy, ss)),
                                 "pulsar_vs_rfi_auc": auc(yy[m], ss[m]),
                                 "recall_at_10": float(yy[o][:10].sum() / yy.sum()),
                                 "recall_at_50": float(yy[o][:50].sum() / yy.sum())}
    r["noise_group_count"] = len({x["source_group"] for x in cat["noise"]})
    r["noise_max_score"] = float(s["noise"].max()); r["noise_median"] = float(np.median(s["noise"]))
    # median rank of a distinct pulsar source (best rank per pulsar group)
    best_rank = defaultdict(lambda: 10**9)
    for x in cat["known_pulsar"]:
        best_rank[x["source_group"]] = min(best_rank[x["source_group"]], int(x["rank"]))
    r["pulsar_groups"] = len(best_rank); r["median_best_rank_pulsar_source"] = float(np.median(list(best_rank.values())))
    r["largest_pulsar_group"] = Counter(x["source_group"] for x in cat["known_pulsar"]).most_common(1)[0]
    # DM subsets of RFI
    dm = np.array([float(x["dm"]) for x in cat["rfi"]])
    r["rfi_dm0"] = {"n": int((dm == 0).sum()), "median": float(np.median(s["rfi"][dm == 0]))}
    r["rfi_dm_gt0"] = {"n": int((dm > 0).sum()), "median": float(np.median(s["rfi"][dm > 0]))}
    per = np.array([float(x["period_ms"]) for x in cat["rfi"]])
    r["rfi_period_665_675"] = int(((per >= 665) & (per <= 675)).sum())
    r["rfi_mjds"] = len({man[x["plot_id"]]["mjd"] for x in cat["rfi"]})
    r["noise_mjds"] = sorted({man[x["plot_id"]]["mjd"] for x in cat["noise"]})
    r["noise_pointings"] = sorted({(man[x["plot_id"]]["ra"], man[x["plot_id"]]["dec"]) for x in cat["noise"]})
    r["missed_pulsars"] = sorted([(x["plot_id"], round(float(x["score"]), 4), int(x["rank"]), x["dm"], x["period_ms"], x["chi2"])
                                  for x in cat["known_pulsar"] if float(x["score"]) < 0.5], key=lambda t: t[1])
    r["harmonic_ratio_4162.940/1387.534"] = 4162.940 / 1387.534
    # distinct (position, period) pulsar sources by the record's rule: same as source_group?
    r["distinct_pulsar_source_groups"] = len({x["source_group"] for x in cat["known_pulsar"]})
    # Overlap with the later v3 manifest
    v3 = {x["plot_id"] for x in rd("data/psc/psc_eval_candidates_v3.csv")}
    r["v1_ids_in_v3"] = sum(pid in v3 for pid in man)
    R["EXP-002"] = r
    return {x["plot_id"]: float(x["score"]) for x in rows}, man


# =========================================================================== EXP-003
def exp003(scores, man):
    r: dict = {}
    ids = list(man)
    cat = {c: [p for p in ids if man[p]["source_category"] == c] for c in ("known_pulsar", "rfi", "noise")}
    imgs = {p: image(p) for p in ids}
    duty = {p: duty_cycle(imgs[p]) for p in ids}
    def a(pos, neg, f):  # higher f = more pulsar-like
        return auc([1] * len(pos) + [0] * len(neg), [f(p) for p in pos + neg])
    r["duty_pulsar_vs_rfi"] = a(cat["known_pulsar"], cat["rfi"], lambda p: -duty[p])
    r["duty_pulsar_vs_noise"] = a(cat["known_pulsar"], cat["noise"], lambda p: -duty[p])
    r["duty_mean"] = {c: float(np.mean([duty[p] for p in v])) for c, v in cat.items()}
    r["duty_median"] = {c: float(np.median([duty[p] for p in v])) for c, v in cat.items()}
    # 'clutter (fraction of bright pixels)' - definition not recorded; try candidates
    clutter_defs = {
        "both_channels_gt0.5": lambda t: float((t > 0.5).float().mean()),
        "fvp_gt0.5": lambda t: float((t[0] > 0.5).float().mean()),
        "tvp_gt0.5": lambda t: float((t[1] > 0.5).float().mean()),
        "both_channels_gt0.75": lambda t: float((t > 0.75).float().mean()),
        "fvp_gt0.75": lambda t: float((t[0] > 0.75).float().mean()),
        "both_gt_mean+std": lambda t: float((t > t.mean() + t.std()).float().mean()),
    }
    r["clutter_candidates_pulsar_vs_rfi"] = {
        k: a(cat["known_pulsar"], cat["rfi"], lambda p, f=f: -f(imgs[p])) for k, f in clutter_defs.items()}
    # phase-bin confound
    bins = {p: len(payload(p)["profile"]) for p in ids}
    fvp_cols = {p: np.asarray(payload(p)["FvP"]).shape[1] for p in ids}
    r["profile_len_equals_fvp_cols"] = all(bins[p] == fvp_cols[p] for p in ids)
    tab = defaultdict(lambda: Counter())
    sc_by_bin = defaultdict(list)
    for p in ids:
        tab[fvp_cols[p]][man[p]["source_category"]] += 1; sc_by_bin[fvp_cols[p]].append(scores[p])
    r["bins_table"] = {int(b): {"n": sum(c.values()), **dict(c), "mean_score": float(np.mean(sc_by_bin[b]))}
                       for b, c in sorted(tab.items())}
    r["score_auc_for_has_200_bins"] = auc([int(fvp_cols[p] == 200) for p in ids], [scores[p] for p in ids])
    r["score_auc_pulsar_vs_rest"] = auc([int(man[p]["label"]) for p in ids], [scores[p] for p in ids])
    for b in (200, 50):
        v = [scores[p] for p in cat["rfi"] if fvp_cols[p] == b]
        r[f"rfi_mean_score_{b}bins"] = (float(np.mean(v)) if v else None, len(v))
    for b in (24, 50, 100):
        v = [scores[p] for p in cat["noise"] if fvp_cols[p] == b]
        r[f"noise_mean_score_{b}bins"] = (float(np.mean(v)) if v else None, len(v))
    # D3 normalizations: CPU re-inference with the shipped and alternative normalizations
    sys.path.insert(0, str(REPO / "scripts"))
    import diagnose_psc_domain_shift as dg  # read-only import; main() is not called
    model = load_binary()
    d3 = {}
    for name, fn in dg.NORMALIZATIONS.items():
        s = {}
        for p in ids:
            pl = payload(p)
            s[p] = float(torch.sigmoid(model(fn(np.asarray(pl["FvP"], float), np.asarray(pl["TvP"], float))[None].float())))
        d3[name] = {"pulsar_vs_rfi": a(cat["known_pulsar"], cat["rfi"], lambda q: s[q]),
                    "pulsar_vs_noise": a(cat["known_pulsar"], cat["noise"], lambda q: s[q])}
        if name == "per_channel_minmax_current":
            d3[name]["max_abs_diff_vs_saved_csv"] = float(max(abs(s[q] - scores[q]) for q in ids))
    r["d3_cpu_reinference"] = d3
    # D1 orientation
    test = HTRU1Dataset([HTRU / "test_batch"])
    hp = test.images.numpy()[test.labels.numpy() == 1.0]
    r["d1"] = {"htru1": dg.infer_phase_axis([x[0] for x in hp]),
               "psc": dg.infer_phase_axis([np.asarray(payload(p)["FvP"], float) for p in cat["known_pulsar"]])}
    R["EXP-003"] = r


# =========================================================================== EXP-005
def exp005():
    r: dict = {}
    rows = read_manifest_rows(REPO / "data/psc/psc_eval_candidates_v3.csv")
    ds = PSCCachedDataset(rows, RAW)
    r["n_usable"] = len(ds); r["n_skipped"] = len(ds.skipped)
    r["class_counts"] = dict(Counter(ds.labels))
    tr, va, te = split_indices_by_source_group(ds.source_groups, seed=42)
    model, ck = load_three("psc_threeclass_best")
    r["split_sizes"] = [len(tr), len(va), len(te)]
    r["test_indices_match_checkpoint"] = list(te) == list(ck["test_indices"])
    r["n_groups"] = len(set(ds.source_groups))
    r["split_class_counts"] = {n: dict(Counter(ds.labels[i] for i in idx)) for n, idx in (("train", tr), ("val", va), ("test", te))}
    logits, ps = three_scores(model, ds.images)
    preds = logits.argmax(1).numpy(); labs = np.array(ds.labels)
    te = np.array(te)
    r["test_three_class"] = class_summary(labs[te], preds[te])
    yb = (labs[te] == 0).astype(int)
    r["test_binary_collapsed"] = {"roc_auc": auc(yb, ps[te]), "pr_auc": float(average_precision_score(yb, ps[te]))}
    duty = np.array([duty_cycle(im) for im in ds.images])
    r["test_duty_auc_pulsar_vs_rest"] = auc(yb, -duty[te])
    # train / val accuracy at best checkpoint
    for n, idx in (("train", tr), ("val", va)):
        r[f"{n}_accuracy_best_ckpt"] = float((preds[idx] == labs[idx]).mean())
    # pulsar-vs-RFI, before (HTRU1 binary, saved CSV) and after (three-class CPU inference)
    before = {x["plot_id"]: float(x["score"]) for x in rd("outputs/predictions/psc_ranked_v3.csv")}
    period = np.array([float(rw["period_ms"]) for rw in rows])  # usable == all rows (no skips)
    pr = te[(labs[te] == 0) | (labs[te] == 1)]
    ypr = (labs[pr] == 0).astype(int)
    b_scores = np.array([before[ds.plot_ids[i]] for i in pr])
    r["pulsar_vs_rfi_all_test"] = {"n": int(len(pr)), "n_rfi": int((ypr == 0).sum()),
                                   "before_htru1": auc(ypr, b_scores), "after_threeclass": auc(ypr, ps[pr]),
                                   "duty": auc(ypr, -duty[pr])}
    band = pr[(period[pr] >= 250) & (period[pr] <= 5810)]
    yb2 = (labs[band] == 0).astype(int)
    bb = np.array([before[ds.plot_ids[i]] for i in band])
    r["pulsar_vs_rfi_band_250_5810"] = {"n": int(len(band)), "n_rfi": int((yb2 == 0).sum()), "n_pulsar": int(yb2.sum()),
                                        "before_htru1": auc(yb2, bb), "after_threeclass": auc(yb2, ps[band])}
    allband = te[(period[te] >= 250) & (period[te] <= 5810)]
    yab = (labs[allband] == 0).astype(int)
    r["pulsar_vs_rest_band_250_5810"] = {"n": int(len(allband)), "class_counts": dict(Counter(labs[allband].tolist())),
                                         "after_threeclass": auc(yab, ps[allband])}
    # bootstrap CI on the band pulsar-vs-RFI number (seed and scheme not recorded)
    rng = np.random.default_rng(0)
    pos = band[yb2 == 1]; neg = band[yb2 == 0]
    strat, unstrat = [], []
    for _ in range(10000):
        sp = rng.choice(pos, len(pos)); sn = rng.choice(neg, len(neg))
        strat.append(auc([1] * len(sp) + [0] * len(sn), np.r_[ps[sp], ps[sn]]))
        u = rng.choice(band, len(band)); yu = (labs[u] == 0).astype(int)
        if yu.min() != yu.max():
            unstrat.append(auc(yu, ps[u]))
    r["band_bootstrap_95ci_seed0_10000"] = {"stratified": [float(np.percentile(strat, 2.5)), float(np.percentile(strat, 97.5))],
                                            "unstratified": [float(np.percentile(unstrat, 2.5)), float(np.percentile(unstrat, 97.5))]}
    # "period alone as a classifier" - definition not recorded; try candidates
    lp = np.log10(period)
    r["period_alone_candidates"] = {
        "pulsar_vs_rest_raw_period": auc(yb, period[te]),
        "pulsar_vs_rest_neg_period": auc(yb, -period[te]),
        "pulsar_vs_rest_in_band_indicator": auc(yb, ((period[te] >= 250) & (period[te] <= 5810)).astype(float)),
        "pulsar_vs_rest_neg_abs_logdist_to_train_pulsar_median": auc(
            yb, -np.abs(lp[te] - np.median(lp[np.array(tr)][labs[np.array(tr)] == 0]))),
        "pulsar_vs_rfi_raw_period": auc(ypr, period[pr]), "pulsar_vs_rfi_neg_period": auc(ypr, -period[pr]),
    }
    # Logistic/1-NN style: train a 1-D classifier on train log-period, multinomial, collapse
    clf = LogisticRegression(max_iter=2000).fit(np.c_[lp[tr], lp[tr] ** 2], (labs[tr] == 0).astype(int))
    r["period_alone_candidates"]["pulsar_vs_rest_LR_quadratic_logP_fit_on_train"] = auc(
        yb, clf.predict_proba(np.c_[lp[te], lp[te] ** 2])[:, 1])
    from sklearn.ensemble import RandomForestClassifier
    rf = RandomForestClassifier(n_estimators=500, random_state=0).fit(lp[np.r_[tr, va]].reshape(-1, 1), (labs[np.r_[tr, va]] == 0).astype(int))
    r["period_alone_candidates"]["pulsar_vs_rest_RF_logP_fit_on_trainval"] = auc(yb, rf.predict_proba(lp[te].reshape(-1, 1))[:, 1])
    # period bands per class (whole v3)
    r["period_range_by_class"] = {int(c): [float(period[labs == c].min()), float(period[labs == c].max())] for c in (0, 1, 2)}
    r["rfi_lt_60ms"] = int(((labs == 1) & (period < 60)).sum())
    r["rfi_in_pulsar_range"] = int(((labs == 1) & (period >= 253.109) & (period <= 5807.635)).sum())
    # backbone movement relative to HTRU1
    base = torch.load(REPO / "outputs/models/baseline_cnn_best.pt", map_location="cpu", weights_only=False)["model_state_dict"]
    r["backbone_max_abs_change"] = {k: float((ck["model_state_dict"][k] - base[k]).abs().max())
                                    for k in base if k.startswith("features.")}
    r["hidden_fc_max_abs_change"] = float((ck["model_state_dict"]["classifier.1.weight"] - base["classifier.1.weight"]).abs().max())
    # v1 (EXP-002) rows in each split - v1 is a subset of v3
    v1 = {x["plot_id"] for x in rd("data/psc/psc_eval_candidates.csv")}
    r["v1_rows_by_split"] = {n: sum(ds.plot_ids[i] in v1 for i in idx) for n, idx in (("train", tr), ("val", va), ("test", te))}
    r["ao327_noise_pointings"] = len({(rw["ra"], rw["dec"]) for rw in rows if rw["source_category"] == "noise"})
    r["ao327_noise_mjds"] = sorted({rw["mjd"] for rw in rows if rw["source_category"] == "noise"})
    R["EXP-005"] = r
    return ds, model, duty, (tr, va, te)


# =========================================================================== EXP-006
def exp006(ds5, model5, duty5):
    r: dict = {}
    gb = rd("outputs/predictions/gbncc_rfi_binary.csv")
    r["htru1_binary_saved_csv"] = {"n": len(gb), "pred_pulsar": sum(x["threshold_label"] == "1" for x in gb),
                                   "correct_rfi": sum(x["threshold_label"] == "0" for x in gb),
                                   "scores": sorted(round(float(x["score"]), 4) for x in gb)}
    rows = read_manifest_rows(REPO / "data/psc/psc_eval_gbncc_rfi.csv")
    d = PSCCachedDataset(rows, RAW)
    lg, ps = three_scores(model5, d.images)
    pr = lg.argmax(1).numpy()
    r["threeclass_exp005"] = {"pred_counts": dict(Counter(pr.tolist())), "correct_rfi": int((pr == 1).sum()),
                              "n_pulsar_prob_gt_0.99": int((ps > 0.99).sum()),
                              "rfi_recall": float((pr == 1).mean())}
    dgb = np.array([duty_cycle(im) for im in d.images])
    labs = np.array(ds5.labels)
    dp, dr = duty5[labs == 0], duty5[labs == 1]
    # threshold search on Arecibo pulsar+RFI (whole v3 and train split)
    def best_thr(dpos, dneg):
        best = None
        for t in np.unique(np.r_[dpos, dneg]):
            for thr in (t,):
                acc = (np.sum(dpos <= thr) + np.sum(dneg > thr)) / (len(dpos) + len(dneg))
                if best is None or acc > best[1]:
                    best = (float(thr), float(acc))
        return best
    r["duty_best_threshold_v3_pulsar_vs_rfi_all"] = best_thr(dp, dr)
    acc285 = (np.sum(dp <= 0.285) + np.sum(dr > 0.285)) / (len(dp) + len(dr))
    r["duty_acc_at_0.285_v3_pulsar_vs_rfi_all"] = float(acc285)
    dn = duty5[labs == 2]
    r["duty_acc_at_0.285_v3_pulsar_vs_rest_all"] = float((np.sum(dp <= 0.285) + np.sum(dr > 0.285) + np.sum(dn > 0.285)) / len(duty5))
    r["duty_gbncc_correct_at_0.285"] = int((dgb > 0.285).sum())
    r["duty_medians"] = {"ao327_pulsar": float(np.median(dp)), "ao327_rfi": float(np.median(dr)), "gbncc_rfi19": float(np.median(dgb))}
    r["gbncc_narrower_than_ao_pulsar_median"] = int((dgb < np.median(dp)).sum())
    per = np.array([float(x["period_ms"]) for x in rows])
    freq = 1000.0 / per
    r["gbncc19_freq_hz_rounded"] = dict(Counter(np.round(freq, 1).tolist()))
    r["gbncc19_period_range"] = [float(per.min()), float(per.max())]
    r["gbncc19_mjds"] = sorted({x["mjd"] for x in rows})
    # source file history: first 400 rows of rfi.tsv vs today
    lines = [ln for ln in (REPO / "data/psc/source/gbncc/rfi.tsv").read_text().splitlines() if ln.strip()]
    r["gbncc_rfi_tsv_lines_now"] = len(lines)
    import subprocess
    old = subprocess.run(["git", "show", "d1391af:data/psc/source/gbncc/rfi.tsv"], cwd=REPO, capture_output=True, text=True).stdout
    old_lines = [ln for ln in old.splitlines() if ln.strip()]
    r["gbncc_rfi_tsv_lines_at_exp006"] = len(old_lines)
    r["gbncc_rfi_tsv_first400_unchanged"] = lines[:len(old_lines)] == old_lines
    def dm_of(ln):
        f = ln.split("\t")
        try:
            return float(f[5])
        except (ValueError, IndexError):
            return None
    r["gbncc_rfi_dm_lt1_in_original_rows"] = sum((dm_of(l) is not None and dm_of(l) < 1.0) for l in old_lines)
    r["gbncc_rfi_dm_lt1_in_appended_rows"] = sum((dm_of(l) is not None and dm_of(l) < 1.0) for l in lines[len(old_lines):])
    full = {x["plot_id"] for x in rd("data/psc/psc_eval_gbncc_full.csv") if x["source_category"] == "rfi"}
    r["gbncc19_subset_of_exp008_gbncc_rfi"] = all(x["plot_id"] in full for x in rows)
    R["EXP-006"] = r
    return dgb


# =========================================================================== EXP-007
def exp007(ds5, model5, duty5, split5):
    r: dict = {}
    tr, va, te = split5
    _, ps = three_scores(model5, ds5.images)
    peak = np.array([dmc_to_vector(payload(p))[1]["peak_fraction"] for p in ds5.plot_ids])
    X = np.column_stack([ps, -duty5, -peak])
    labs = np.array(ds5.labels); y = (labs == 0).astype(int)
    fit = list(tr) + list(va)
    pr_test = np.array([i for i in te if labs[i] in (0, 1)])
    gbrows = read_manifest_rows(REPO / "data/psc/psc_eval_gbncc_rfi.csv")
    gb = PSCCachedDataset(gbrows, RAW)
    _, gps = three_scores(model5, gb.images)
    gduty = np.array([duty_cycle(im) for im in gb.images])
    gpeak = np.array([dmc_to_vector(payload(p))[1]["peak_fraction"] for p in gb.plot_ids])
    Xg = np.column_stack([gps, -gduty, -gpeak])
    combos = {"cnn": [0], "duty": [1], "dm": [2], "cnn+duty": [0, 1], "duty+dm": [1, 2], "cnn+duty+dm": [0, 1, 2]}
    out = {}
    for name, cols in combos.items():
        sc = StandardScaler().fit(X[np.ix_(fit, cols)])
        clf = LogisticRegression(max_iter=2000, class_weight="balanced").fit(sc.transform(X[np.ix_(fit, cols)]), y[fit])
        p = clf.predict_proba(sc.transform(X[np.ix_(pr_test, cols)]))[:, 1]
        gp = clf.predict(sc.transform(Xg[:, cols]))
        out[name] = {"arecibo_pulsar_vs_rfi_auc": auc(y[pr_test], p), "gbncc_correct": int((gp == 0).sum()),
                     "coef": clf.coef_[0].tolist()}
    r["combos"] = out
    r["arecibo_test_n"] = int(len(pr_test)); r["gbncc_n"] = len(gb)
    r["fit_set_class_counts"] = dict(Counter(labs[fit].tolist()))
    r["cnn_score_on_fit_rows_accuracy_proxy"] = {
        "train_rows_pulsar_vs_rest_auc": auc(y[tr], ps[tr]), "val_rows_pulsar_vs_rest_auc": auc(y[va], ps[va])}
    r["gbncc_peak_fraction_values"] = sorted(set(np.round(gpeak, 3).tolist()))
    R["EXP-007"] = r


# =========================================================================== EXP-008
def exp008(model5, ds5, split5):
    r: dict = {}
    rows = read_manifest_rows(REPO / "data/psc/psc_eval_multisurvey.csv")
    ds = PSCCachedDataset(rows, RAW)
    tr, va, te = split_indices_by_source_group(ds.source_groups, seed=42)
    model, ck = load_three("psc_multisurvey_best")
    r["split_sizes"] = [len(tr), len(va), len(te)]
    r["n_groups"] = len(set(ds.source_groups))
    r["test_indices_match_checkpoint"] = list(te) == list(ck["test_indices"])
    lg, ps = three_scores(model, ds.images)
    pr = lg.argmax(1).numpy(); labs = np.array(ds.labels); surv = np.array(ds.surveys)
    duty = np.array([duty_cycle(im) for im in ds.images])
    te = np.array(te)
    for sv in ("ao327", "gbncc", "all"):
        idx = te if sv == "all" else te[surv[te] == sv]
        yb = (labs[idx] == 0).astype(int)
        r[f"test_{sv}"] = {**class_summary(labs[idx], pr[idx]), "binary_roc_auc": auc(yb, ps[idx]),
                           "binary_pr_auc": float(average_precision_score(yb, ps[idx])), "duty_roc_auc": auc(yb, -duty[idx])}
    for n, idx in (("train", tr), ("val", va)):
        r[f"{n}_accuracy_best_ckpt"] = float((pr[idx] == labs[idx]).mean())
    # Composition by survey and split
    r["test_by_survey_class"] = {sv: dict(Counter(labs[te][surv[te] == sv].tolist())) for sv in ("ao327", "gbncc")}
    # EXP-005 (Arecibo-only) model on the full GBNCC set
    g = PSCCachedDataset(read_manifest_rows(REPO / "data/psc/psc_eval_gbncc_full.csv"), RAW)
    lg5, ps5 = three_scores(model5, g.images); pr5 = lg5.argmax(1).numpy(); gl = np.array(g.labels)
    gd = np.array([duty_cycle(im) for im in g.images])
    yb = (gl == 0).astype(int)
    r["exp005_model_on_gbncc_full"] = {**class_summary(gl, pr5), "binary_roc_auc": auc(yb, ps5),
                                       "duty_pulsar_vs_rfi": auc(yb[gl != 2], -gd[gl != 2]),
                                       "duty_pulsar_vs_noise": auc(yb[gl != 1], -gd[gl != 1]),
                                       "duty_pulsar_vs_rest": auc(yb, -gd)}
    # HTRU1 binary on the full GBNCC set (saved CSV)
    hb = rd("outputs/predictions/psc_ranked_gbncc_full.csv")
    yh = np.array([int(x["label"]) for x in hb]); sh = np.array([float(x["score"]) for x in hb])
    ch = np.array([x["source_category"] for x in hb])
    r["htru1_binary_on_gbncc_full_saved_csv"] = {"n": len(hb), "pulsar_vs_rest": auc(yh, sh),
                                                "pulsar_vs_rfi": auc(yh[ch != "noise"], sh[ch != "noise"]),
                                                "pulsar_vs_noise": auc(yh[ch != "rfi"], sh[ch != "rfi"]),
                                                "rfi_pred_pulsar_at_0.5": int(((ch == "rfi") & (sh >= 0.5)).sum())}
    # The 72 AO327 rows in both test sets
    _, _, te5 = split5
    ids5 = {ds5.plot_ids[i]: i for i in te5}
    lg5a, _ = three_scores(model5, ds5.images); pr5a = lg5a.argmax(1).numpy()
    both = [i for i in te if surv[i] == "ao327" and ds.plot_ids[i] in ids5]
    r["shared_ao327_test_rows"] = len(both)
    r["shared_correct_exp005"] = int(sum(pr5a[ids5[ds.plot_ids[i]]] == ds5.labels[ids5[ds.plot_ids[i]]] for i in both))
    r["shared_correct_exp008"] = int(sum(pr[i] == labs[i] for i in both))
    # source_group collisions between AO327 and GBNCC (unprefixed)
    ao = {x["source_group"] for x in rd("data/psc/psc_eval_candidates_v3.csv")}
    gbg = {x["source_group"] for x in rd("data/psc/psc_eval_gbncc_full.csv")}
    r["unprefixed_group_collisions"] = [len(ao & gbg), len(gbg)]
    # GBNCC noise nights from JSON MJD
    noise_ids = [x["plot_id"] for x in rows if x["survey"] == "gbncc" and x["source_category"] == "noise"]
    mjds = [payload(p)["meta"]["MJD"] for p in noise_ids]
    r["gbncc_noise_json_mjd"] = {"min": min(mjds), "max": max(mjds), "distinct_floor": sorted({math.floor(m) for m in mjds}),
                                 "manifest_mjd": sorted({x["mjd"] for x in rows if x["survey"] == "gbncc" and x["source_category"] == "noise"})}
    ao_noise = [x["plot_id"] for x in rows if x["survey"] == "ao327" and x["source_category"] == "noise"]
    am = [payload(p)["meta"]["MJD"] for p in ao_noise]
    r["ao327_noise_json_mjd"] = {"min": min(am), "max": max(am), "distinct_floor": sorted({math.floor(m) for m in am})}
    # independence vs verified identity (EXP-009 identity table)
    ident = {(x["plot_id"]): x for x in rd("data/psc/identity/source_identity_v1.csv")}
    def indep(dsx, trv, tst, survey=None):
        sid = lambda i: ident[dsx.plot_ids[i]]["source_id"] if dsx.plot_ids[i] in ident else None
        seen = {sid(i) for i in trv}
        tst = [i for i in tst if survey is None or dsx.surveys[i] == survey]
        tp = [i for i in tst if dsx.labels[i] == 0]
        return {"test_rows": len(tst), "test_pulsar_rows": len(tp),
                "test_pulsar_rows_source_in_trainval": sum(sid(i) in seen for i in tp),
                "test_rows_source_absent_from_trainval": sum(sid(i) not in seen for i in tst),
                "missing_identity": sum(sid(i) is None for i in tst)}
    tr5, va5, te5 = split5
    r["independence"] = {"exp005": indep(ds5, list(tr5) + list(va5), te5),
                         "exp008_ao327": indep(ds, list(tr) + list(va), te, "ao327"),
                         "exp008_gbncc": indep(ds, list(tr) + list(va), te, "gbncc"),
                         "exp008_all": indep(ds, list(tr) + list(va), te)}
    # shared pulsar sources between EXP-005 training pool and GBNCC rows
    s5 = {ident[ds5.plot_ids[i]]["source_id"] for i in list(tr5) + list(va5) if ds5.labels[i] == 0 and ds5.plot_ids[i] in ident}
    sg = {ident[x["plot_id"]]["source_id"] for x in rows if x["survey"] == "gbncc" and x["source_category"] == "known_pulsar" and x["plot_id"] in ident}
    r["pulsar_sources_shared_exp005_trainval_and_gbncc"] = sorted(s5 & sg)
    # Metadata confound on the identical EXP-008 split (audit addition, not in any record)
    from sklearn.ensemble import RandomForestClassifier
    lp = np.log10([float(x["period_ms"]) for x in rows]); ldm = np.log10(1 + np.array([float(x["dm"]) for x in rows]))
    isg = (surv == "gbncc").astype(float); yb_all = (labs == 0).astype(int)
    trv = np.array(list(tr) + list(va))
    conf = {}
    for name, X in (("logP", lp[:, None]), ("logP+survey", np.c_[lp, isg]), ("logP+logDM", np.c_[lp, ldm])):
        rf = RandomForestClassifier(n_estimators=500, random_state=0).fit(X[trv], yb_all[trv])
        p = rf.predict_proba(X[te])[:, 1]
        conf[name] = {sv: auc(yb_all[te][surv[te] == sv], p[surv[te] == sv]) for sv in ("ao327", "gbncc")}
        conf[name]["all"] = auc(yb_all[te], p)
    r["metadata_rf_pulsar_vs_rest_test"] = conf
    gmask = (surv == "gbncc") & (labs != 2)
    r["gbncc_pulsar_vs_rfi_auc_by_logP_whole_pool"] = auc((labs[gmask] == 0).astype(int), lp[gmask])
    R["EXP-008"] = r


def exp004():
    """Parked EXP-004: diversity of the rejected v2 sample, via the builder's own parser (no file written)."""
    sys.path.insert(0, str(REPO / "scripts"))
    import build_psc_manifest as bm  # read-only import; main() is not called
    r: dict = {}
    import contextlib, io
    for tag, d in (("v1_source", "data/psc/source"), ("v2", "data/psc/source/v2"), ("v3", "data/psc/source/v3")):
        with contextlib.redirect_stdout(io.StringIO()):
            rows = bm.build_rows(REPO / d)
        by = defaultdict(list)
        for x in rows:
            by[x["source_category"]].append(x)
        out = {}
        for c, v in by.items():
            P = [float(x["period_ms"]) for x in v]
            cnt = Counter(x["source_group"] for x in v)
            out[c] = {"n": len(v), "groups": len(cnt), "largest_group": max(cnt.values()),
                      "largest_share": max(cnt.values()) / len(v), "mjds": len({x["mjd"] for x in v}),
                      "period_min": min(P), "period_max": max(P)}
        if "known_pulsar" in out and "rfi" in out:
            lo, hi = out["known_pulsar"]["period_min"], out["known_pulsar"]["period_max"]
            out["rfi_in_pulsar_period_range"] = sum(lo <= float(x["period_ms"]) <= hi for x in by["rfi"])
        r[tag] = out
    # Is v3 exactly v1 + v2 (by plot_id)?
    ids = lambda d: {x["plot_id"] for x in bm.build_rows(REPO / d)} if False else None
    with contextlib.redirect_stdout(io.StringIO()):
        v1 = {x["plot_id"] for x in bm.build_rows(REPO / "data/psc/source")}
        v2 = {x["plot_id"] for x in bm.build_rows(REPO / "data/psc/source/v2")}
        v3 = {x["plot_id"] for x in bm.build_rows(REPO / "data/psc/source/v3")}
    r["v3_equals_v1_union_v2"] = v3 == (v1 | v2)
    r["sizes"] = {"v1": len(v1), "v2": len(v2), "v3": len(v3), "v1_and_v2_overlap": len(v1 & v2)}
    R["EXP-004"] = r


def main():
    exp004()
    exp001()
    scores, man = exp002()
    exp003(scores, man)
    ds5, model5, duty5, split5 = exp005()
    exp006(ds5, model5, duty5)
    exp007(ds5, model5, duty5, split5)
    exp008(model5, ds5, split5)
    OUT.write_text(json.dumps(R, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n")
    print(json.dumps(R, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))


if __name__ == "__main__":
    main()
