#!/usr/bin/env python3
"""Research audit A05: preliminary (not publication-polished) figures.

  research_audit/figures/fig_estimate_ladder.png   pulsar-vs-RFI AUC by evaluation regime (aggregate)
  research_audit/figures/fig_workload_gbncc.png    share of pulsar sources found vs share of negatives read
  research_audit/figures/fig_htru1_recall.png      EXP-001 recall vs share of HTRU1 test batch read
  research_audit/figures/fig_robustness.png        EXP-016 invariance edits (share of ranks moving >10 pct points)
  research_audit/private/fig_confounding_period_dm.png  per-candidate period/DM scatter (PSC-derived:
                                                        keep local; publishing needs PSC permission)
Inputs: research_audit/results/a02_*.json, a03_*.json, a04_*.json, research_audit/private/*,
        outputs/predictions/htru1_test_predictions.csv, outputs/exp016/selection/report.json
Run: .venv/bin/python research_audit/scripts/a05_figures.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(__file__).resolve().parents[2]
RES = REPO / "research_audit" / "results"
FIG = REPO / "research_audit" / "figures"
PRIV = REPO / "research_audit" / "private"
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]  # fixed order
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6})


def j(name):
    return json.loads((RES / name).read_text())


def estimate_ladder():
    sl, st, a3 = j("a02_source_level.json"), j("a04_stratified_bootstrap.json"), j("a03_htru1_exp002.json")
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.2), sharey=False)
    for ax, s, pop in ((axes[0], "ao327", "AO327 RFI"), (axes[1], "gbncc", "GBNCC RFI")):
        rows = []
        if s == "ao327":
            e = a3["exp002_ao327_htru1_cnn"]["pulsar_vs_rfi"]
            rows.append(("EXP-002 HTRU1 CNN, 150 rows (row AUC)", e["auc"], *e["row_bootstrap_95ci"], C[7]))
            rows.append(("EXP-005 fine-tuned, leaky split (no CI)", 0.998, np.nan, np.nan, C[7]))
        else:
            rows.append(("EXP-002 HTRU1 CNN, 150 AO327 rows (row AUC)", np.nan, np.nan, np.nan, C[7]))
            rows.append(("EXP-005 fine-tuned, leaky split (no CI)", np.nan, np.nan, np.nan, C[7]))
        m = sl[pop]["models"]
        for key, lab, col in (("htru1", "HTRU1 binary CNN, no adaptation", C[7]), ("E1", "CNN, pretrained on HTRU1", C[0]), ("E2", "CNN, trained from scratch", C[0]),
                              ("C1", "scrambled-image CNN (control)", C[1]), ("duty_cnn_input", "duty cycle (32-bin input)", C[2]),
                              ("duty_native", "duty cycle (native resolution)", C[2]), ("frozen_hybrid_area_rownorm_v1", "deployed hybrid", C[6]),
                              ("forest_period_dm", "period + DM only", C[3]), ("forest_geometry_acquisition", "array shape + acquisition only", C[3])):
            v = m[key]["T"]
            rows.append((f"{lab}", v["value"], v["low"], v["high"], col))
        rows.append(("— same-period comparison —", np.nan, np.nan, np.nan, INK))
        for key, lab, col in (("E1", "CNN (HTRU1), same period bin", C[0]), ("C1", "scrambled-image CNN, same period bin", C[1]),
                              ("duty_native", "duty cycle (native), same period bin", C[2]), ("frozen_hybrid_area_rownorm_v1", "deployed hybrid, same period bin", C[6])):
            v = st[s]["methods"][key]
            rows.append((lab, v["value"], v["low"], v["high"], col))
        y = np.arange(len(rows))[::-1]
        for yi, (lab, v, lo, hi, col) in zip(y, rows):
            if np.isfinite(lo):
                ax.plot([lo, hi], [yi, yi], color=col, lw=2, solid_capstyle="round")
            if np.isfinite(v):
                ax.plot(v, yi, "o", color=col, ms=7, mec="white", mew=1.5)
        ax.axvline(0.5, color=INK2, lw=0.8, ls="--")
        ax.set_yticks(y, [r[0] for r in rows] if s == "ao327" else [""] * len(rows))
        if s == "gbncc":
            ax.text(0.12, y[0], "EXP-006: AO327-only model, 17/19 RFI called pulsar", va="center", fontsize=7, color=INK2)
            ax.text(0.12, y[1], "not applicable to GBNCC", va="center", fontsize=7, color=INK2)
        ax.set_xlim(0.1, 1.02)
        ax.set_title({"ao327": "AO327 (Arecibo 327 MHz)", "gbncc": "GBNCC (Green Bank 350 MHz)"}[s], color=INK, loc="left")

    fig.supxlabel("pulsar vs RFI AUC (source-level typical-detection T unless noted), 95% CI", fontsize=9, color=INK, y=0.045)
    fig.suptitle("The same question answered under stricter evaluations", x=0.01, ha="left", color=INK)
    fig.text(0.01, 0.005, "Exploratory. Source-independent folds unless noted; the same 2,746 rows are reused throughout. Dashed line: chance.", color=INK2, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.06, 1, 0.96))
    fig.savefig(FIG / "fig_estimate_ladder.png", dpi=180)
    plt.close(fig)


def workload():
    rows = list(csv.DictReader(open(PRIV / "oof_rows.csv")))
    S = dict(np.load(PRIV / "oof_scores.npz"))
    survey = np.array([r["survey"] for r in rows]); cat = np.array([r["category"] for r in rows]); src = np.array([r["source_id"] for r in rows])
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6), sharey=True)
    for ax, s in zip(axes, ("ao327", "gbncc")):
        pm = (survey == s) & (cat == "known_pulsar"); nm = (survey == s) & (cat != "known_pulsar")
        groups = [np.where(pm & (src == k))[0] for k in np.unique(src[pm])]
        for i, (key, lab) in enumerate((("frozen_hybrid_area_rownorm_v1", "deployed hybrid"), ("E1", "CNN, pretrained on HTRU1"), ("C1", "scrambled-image CNN (control)"),
                                         ("duty_native", "duty cycle (native resolution)"), ("forest_period_dm", "period + DM only"), ("htru1", "HTRU1 CNN, no adaptation"))):
            xs = np.linspace(0, 1, 201); ys = []
            for a in range(3):
                sc = S[key][a]
                best = np.array([sc[g].max() for g in groups]); negs = sc[nm]
                thr = np.quantile(negs, 1 - xs)
                ys.append([(best >= t).mean() for t in thr])
            col = [C[6], C[0], C[1], C[2], C[3], C[7]][i]
            ax.plot(xs, np.mean(ys, 0), color=col, lw=2, label=lab, ls="--" if key == "forest_period_dm" else "-")
        ax.set_xscale("symlog", linthresh=0.01); ax.set_xlim(0, 1)
        ax.set_title(f"{s.upper()}: pulsar vs RFI + noise", loc="left", color=INK)
        ax.set_xlabel("share of non-pulsar candidates a reviewer must also read")
    axes[0].set_ylabel("share of pulsar sources found (≥1 detection)")
    fig.legend(*axes[1].get_legend_handles_labels(), frameon=False, fontsize=8, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.03))
    fig.text(0.01, 0.005, "Out-of-fold scores, mean of 3 fold assignments; sample prevalence is not PSC's. Exploratory.", color=INK2, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.14, 1, 1))
    fig.savefig(FIG / "fig_workload.png", dpi=180)
    plt.close(fig)


def htru1_recall():
    rows = list(csv.DictReader(open(REPO / "outputs/predictions/htru1_test_predictions.csv")))
    y = np.array([int(r["true_label"]) for r in rows]); p = np.array([float(r["pulsar_probability"]) for r in rows])
    cum = np.cumsum(y[np.argsort(-p)]) / y.sum(); x = np.arange(1, len(y) + 1) / len(y)
    fig, ax = plt.subplots(figsize=(5, 3.6))
    ax.plot(x, cum, color=C[0], lw=2, label="BaselineCNN")
    ax.plot([0, y.mean(), 1], [0, 1, 1], color=INK2, lw=1, ls=":", label="perfect ranking")
    ax.set_xscale("log"); ax.set_xlim(1e-3, 1)
    for r in (0.9, 0.95, 0.99):
        k = (np.argmax(cum >= r) + 1) / len(y); ax.plot(k, r, "o", color=C[0], ms=6, mec="white"); ax.annotate(f"{int(r*100)}% at {k:.1%}", (k, r), xytext=(4, -10), textcoords="offset points", fontsize=7.5, color=INK)
    ax.set_xlabel("share of HTRU1 test batch read (ranked by score)"); ax.set_ylabel("pulsar recall")
    ax.set_title("EXP-001: HTRU1 test batch (199 pulsars / 10,000)", loc="left", color=INK); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(FIG / "fig_htru1_recall.png", dpi=180); plt.close(fig)


def robustness():
    r = json.loads((REPO / "outputs/exp016/selection/report.json").read_text())["benchmark_edits_final"]
    models = ["LR_v2", "hybrid_E2", "hybrid_area_rownorm_v1", "hybrid_robust_pcnn64_v1"]
    names = {"LR_v2": "features-only LR", "hybrid_E2": "earlier hybrid (rollback)", "hybrid_area_rownorm_v1": "deployed hybrid",
             "hybrid_robust_pcnn64_v1": "robust-CNN hybrid"}
    edit_names = {"blank_half_tvp": "blank half of\nTvP rows", "fill_blank_tvp": "fill blank\nTvP rows", "fill_masked_fvp": "fill masked\nFvP rows",
                  "freq_reverse": "reverse\nfrequency", "phase_roll": "roll\nphase"}
    edits = [(e, s) for e in r["hybrid_E2"] for s in ("ao327", "gbncc")]
    fig, ax = plt.subplots(figsize=(10, 3.8))
    w = 0.2; x = np.arange(len(edits))
    for i, mname in enumerate(models):
        ax.bar(x + (i - 1.5) * w, [100 * r[mname][e][s]["frac_over_10"] for e, s in edits], w * 0.9, color=C[i], label=names[mname])
    ax.set_xticks(x, [f"{edit_names[e]}" + ("" if r["hybrid_E2"][e]["physics_neutral"] else "*") + f"\n{s.upper()}" for e, s in edits], fontsize=7)
    ax.set_ylabel("% of candidates moving >10 percentile points")
    ax.set_title("Invariance edits on held-out fold 0 (* = edit changes content, informative only)", loc="left", color=INK)
    ax.set_ylim(0, 60)
    ax.legend(frameon=False, fontsize=8, ncol=4)
    fig.tight_layout(); fig.savefig(FIG / "fig_robustness.png", dpi=180); plt.close(fig)


def confounding_private():
    rows = list(csv.DictReader(open(PRIV / "oof_rows.csv")))
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, s in zip(axes, ("ao327", "gbncc")):
        for i, (c, lab) in enumerate((("known_pulsar", "pulsar"), ("rfi", "RFI"), ("noise", "noise"))):
            P = np.array([float(r["period_ms"]) for r in rows if r["survey"] == s and r["category"] == c])
            D = np.array([float(r["dm"]) for r in rows if r["survey"] == s and r["category"] == c])
            ax.scatter(P, D + 0.1, s=9, color=C[i], alpha=0.6, lw=0, label=lab)
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_title(s.upper(), loc="left", color=INK)
        ax.set_xlabel("candidate period (ms)"); ax.set_ylabel("DM + 0.1 (pc cm$^{-3}$)")
    axes[1].legend(frameon=False)
    fig.text(0.01, 0.005, "PSC-derived per-candidate values: local only (DATA_USE.md).", color=INK2, fontsize=7.5)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(PRIV / "fig_confounding_period_dm.png", dpi=180); plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    estimate_ladder(); workload(); htru1_recall(); robustness(); confounding_private()
    print("ok")
