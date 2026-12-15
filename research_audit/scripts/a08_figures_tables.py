#!/usr/bin/env python3
"""Research audit A08: remaining preliminary figures and tables (aggregate only).

Figures (research_audit/figures/):
  fig_method_overview.png        pipeline + evaluation-protocol diagram
  fig_confounding_aggregate.png  class distributions of log period and DM per survey (binned densities;
                                 no per-candidate points)
  fig_injection_recovery.png     EXP-013 / EXP-015 recovery AUC vs injected S/N (width 0.05), noise and RFI
                                 backgrounds, same 370 fold-0 backgrounds for every scorer
  fig_model_comparison.png       source-level T with 95% CI for every method, one protocol (EXP-009 folds)
Tables (research_audit/tables/, CSV + Markdown):
  T1_dataset_characteristics     rows, independent units, effective units, period/DM quartiles, array shapes
  T2_model_comparison            T [CI], W, X, FPR@90, one-detection AUC, row ROC-AUC, period-stratified AUC
  T3_ranking_workload            share of negatives read to find 80/90/95/100% of pulsar sources; precision@k
  T4_injection_snr90             S/N90 by scorer, survey, background, width
  T5_experiment_chronology       EXP-001..017: question, protocol, headline, verdict, status
  T6_comparability               which numbers may be compared with which

Inputs: research_audit/results/*.json, research_audit/private/oof_rows.csv (row metadata, local only),
        data/psc/raw/*.json (array shapes only), outputs/exp013/main/report.json,
        outputs/exp015/cache/benchmarks/final_*.json
Run: .venv/bin/python research_audit/scripts/a08_figures_tables.py
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch

REPO = Path(__file__).resolve().parents[2]
RES, FIG, TAB, PRIV = (REPO / "research_audit" / d for d in ("results", "figures", "tables", "private"))
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6})
CLASS_COL = {"known_pulsar": C[0], "rfi": C[1], "noise": C[2]}
CLASS_LAB = {"known_pulsar": "pulsar", "rfi": "RFI", "noise": "noise"}
LABEL = {"E1": "CNN, pretrained on HTRU1", "E2": "CNN, trained from scratch", "E3": "CNN, HTRU1 layers frozen", "C1": "scrambled-image CNN (control)",
         "duty_cnn_input": "duty cycle (32-bin input)", "duty_native": "duty cycle (native resolution)", "htru1": "HTRU1 CNN, no adaptation",
         "sigma": "PRESTO sigma alone", "forest_period_dm": "metadata: period + DM", "forest_all_metadata": "metadata: all",
         "forest_geometry_acquisition": "metadata: array shape + acquisition", "forest_sigma_chi2": "metadata: PRESTO sigma + χ²",
         "forest_duty_forest": "features: duty-cycle forest", "forest_duty_dmc": "features: duty + DM-curve peak (DM proxy)",
         "frozen_LR_v2": "features-only LR", "frozen_hybrid_E2": "earlier hybrid (rollback)",
         "frozen_hybrid_area_rownorm_v1": "deployed hybrid", "frozen_hybrid_robust_pcnn64_v1": "robust-CNN hybrid"}
FAMILY = {"htru1": "transfer", "E1": "CNN", "E2": "CNN", "E3": "CNN", "C1": "control", "duty_cnn_input": "no-fit statistic",
          "duty_native": "no-fit statistic", "sigma": "no-fit statistic", "forest_duty_forest": "features", "forest_duty_dmc": "features",
          "frozen_LR_v2": "features", "frozen_hybrid_E2": "hybrid", "frozen_hybrid_area_rownorm_v1": "hybrid", "frozen_hybrid_robust_pcnn64_v1": "hybrid",
          "forest_period_dm": "metadata (confound probe)", "forest_all_metadata": "metadata (confound probe)",
          "forest_geometry_acquisition": "metadata (confound probe)", "forest_sigma_chi2": "metadata (confound probe)"}
ORDER = ["htru1", "E1", "E2", "E3", "C1", "duty_cnn_input", "duty_native", "forest_duty_forest", "forest_duty_dmc", "frozen_LR_v2",
         "frozen_hybrid_E2", "frozen_hybrid_area_rownorm_v1", "frozen_hybrid_robust_pcnn64_v1", "sigma",
         "forest_sigma_chi2", "forest_period_dm", "forest_all_metadata", "forest_geometry_acquisition"]
PROTO = "P3: EXP-009 source-identity folds, 3 assignments x 5 folds, out-of-fold; 2,746 reused rows"


def j(name):
    return json.loads((RES / name).read_text())


def write_table(name, header, rows, note):
    with open(TAB / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    md = [f"# {name}", "", note, "", "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    (TAB / f"{name}.md").write_text("\n".join(md) + "\n")


def fmt(d):
    if d is None:
        return ""
    if "low" in d and np.isfinite(d.get("low", np.nan)):
        return f"{d['value']:.3f} [{d['low']:.3f}, {min(d['high'], 1.0):.3f}]"
    return f"{d['value']:.3f}"


# --------------------------------------------------------------------------------------------- figures
def method_overview():
    fig, ax = plt.subplots(figsize=(11, 5.4))
    ax.set_xlim(0, 110); ax.set_ylim(0, 54); ax.axis("off")

    def box(x, y, w, h, text, col, fs=8):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=col + "22", ec=col, lw=1.2))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK, wrap=True)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1))

    ax.text(1, 52, "A. Data and models", fontsize=10, color=INK, weight="bold")
    box(1, 40, 20, 9, "HTRU1 (Parkes 1.4 GHz)\n50k train / 10k test\nFvP + TvP, 32x32", C[0])
    box(1, 27, 20, 9, "PSC AO327 + GBNCC\n2,746 crowd-labelled rows\npulsar / RFI / noise", C[1])
    box(26, 40, 19, 9, "BaselineCNN (binary)\nEXP-001", C[0])
    box(26, 27, 19, 9, "Preprocessing\nbilinear / area 32x32\nnative-resolution features", C[1])
    box(50, 40, 20, 9, "Transfer, no adaptation\nEXP-002/003", C[7])
    box(50, 27, 20, 9, "3-class CNN head (E1/E2)\nfeatures (duty, coherence...)\nLR / RF / hybrid stacker", C[6])
    box(75, 33.5, 22, 9, "Ranking score\n(pulsar log-odds; not a\ncalibrated probability)", C[5])
    box(75, 21, 22, 8, "Browser extension\n(ONNX, abstention, wording\nfrom EXP-017)", C[5])
    arrow(21, 44.5, 26, 44.5); arrow(45, 44.5, 50, 44.5); arrow(21, 31.5, 26, 31.5); arrow(45, 31.5, 50, 31.5)
    arrow(35.5, 40, 35.5, 36.5); arrow(70, 31.5, 75, 37); arrow(86, 33.5, 86, 29.5)
    ax.text(1, 17, "B. Evaluation protocols, in the order the project adopted them (each rung adds a control)", fontsize=10, color=INK, weight="bold")
    rungs = [("P1 HTRU1 test batch\n(external test)", C[0]), ("P2 source_group split\n(leaky, EXP-005-008)", C[7]),
             ("P3 ATNF identity folds\n(source-independent)", C[6]), ("+ C1 shuffled control\n+ metadata/geometry", C[1]),
             ("+ W/X shape split\n+ invariance, injection", C[3]), ("+ period stratification\n(audit A04)", C[2]),
             ("P4 independent data\n(EXP-012; not done)", INK2)]
    for i, (t, col) in enumerate(rungs):
        x = 1 + i * 15.5
        box(x, 4, 13.5, 9, t, col, fs=7.2)
        if i:
            arrow(x - 2, 8.5, x, 8.5)
    fig.tight_layout()
    fig.savefig(FIG / "fig_method_overview.png", dpi=180)
    plt.close(fig)


def confounding_aggregate(rows):
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.2))
    for r_i, s in enumerate(("ao327", "gbncc")):
        for c_i, (key, lab, tf) in enumerate((("period_ms", "log10 candidate period (ms)", np.log10),
                                              ("dm", "log10 (DM + 0.1 pc cm$^{-3}$)", lambda v: np.log10(v + 0.1)))):
            ax = axes[r_i, c_i]
            allv = tf(np.array([float(r[key]) for r in rows if r["survey"] == s]))
            bins = np.linspace(allv.min(), allv.max(), 21)
            for c in ("known_pulsar", "rfi", "noise"):
                v = tf(np.array([float(r[key]) for r in rows if r["survey"] == s and r["category"] == c]))
                h, e = np.histogram(v, bins=bins)
                ax.stairs(h / h.sum(), e, color=CLASS_COL[c], lw=2, label=f"{CLASS_LAB[c]} (n={len(v)})")
            ax.set_xlabel(lab); ax.set_ylabel("share of class rows")
            ax.set_title(f"{s.upper()}", loc="left", color=INK)
            ax.legend(frameon=False, fontsize=7.5)
    a = j("a02_confounding.json")
    fig.suptitle(f"Class separation by one catalogue value (row ROC-AUC, no model):\nGBNCC pulsar vs RFI by DM {a['gbncc_pulsar_vs_rfi']['dm']['auc_best_direction']:.3f}; "
                 f"AO327 pulsar vs noise by period {a['ao327_pulsar_vs_noise']['log_period']['auc_best_direction']:.3f}; AO327 pulsar vs RFI by period {a['ao327_pulsar_vs_rfi']['log_period']['auc_best_direction']:.3f}",
                 x=0.01, ha="left", fontsize=8.5, color=INK)
    fig.text(0.01, 0.005, "Binned class shares (20 bins) from the 2,746-row EXP-009 sample; aggregate only, no per-candidate values.", fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(FIG / "fig_confounding_aggregate.png", dpi=180)
    plt.close(fig)


def injection_curves():
    e13 = json.loads((REPO / "outputs/exp013/main/report.json").read_text())["part_one"]
    bench = REPO / "outputs/exp015/cache/benchmarks"
    e15 = {k: json.loads((bench / f"final_{k}.json").read_text())["injection"] for k in ("hybrid_area_rownorm_v1", "cnn_area_rownorm", "LR_v2")}
    # Plain legend names, matching the paper (code names: hybrid_E2, hybrid_area_rownorm_v1, cnn_area_rownorm, LR_v2).
    series = [("EXP-013", "hybrid", "earlier hybrid (rollback)", C[6], "--"), ("EXP-013", "cnn", "CNN of earlier hybrid", C[0], "--"),
              ("EXP-015", "hybrid_area_rownorm_v1", "deployed hybrid", C[6], "-"),
              ("EXP-015", "cnn_area_rownorm", "CNN of deployed hybrid", C[0], "-"), ("EXP-015", "LR_v2", "features-only LR", C[3], "-"),
              ("EXP-013", "duty_native", "duty cycle (native resolution)", C[2], "-"), ("EXP-013", "duty_area32", "duty cycle (32-bin input)", C[2], ":")]
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.6), sharex=True, sharey=True)
    snr_rows = []
    for r_i, s in enumerate(("ao327", "gbncc")):
        for c_i, bg in enumerate(("noise", "rfi")):
            ax = axes[r_i, c_i]
            key = f"{s}_{bg}"
            for src, name, lab, col, ls in series:
                d = (e13[key]["scorers"][name] if src == "EXP-013" else e15[name][key]["scorers"][name])
                rec = d["recovery_auc"]["w0.05"]
                xs = [0] + [float(k) for k in rec]
                ys = [0.5] + list(rec.values())
                ax.plot(xs, ys, color=col, ls=ls, lw=1.8, marker="o", ms=3.5, label=lab)
                for w, v in d["snr90"].items():
                    snr_rows.append([src, lab, s.upper(), bg, w.replace("w", ""), ">35" if v is None else round(v, 2), e13[key]["n"]])
            ax.axhline(0.9, color=INK2, lw=0.8, ls=":")
            ax.set_title(f"{s.upper()} {bg.replace('rfi', 'RFI')} backgrounds (n={e13[key]['n']})", loc="left", color=INK)
            ax.set_ylim(0.3, 1.02)
            if r_i == 1:
                ax.set_xlabel("injected profile S/N (pulse width 0.05 of period)")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=7.5, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.02))
    fig.supylabel("recovery AUC (injected vs same background)", fontsize=9)
    fig.suptitle("Injection recovery on held-out fold 0 backgrounds (EXP-013 procedure; one realisation; AO327 noise = 1 observation)", x=0.01, ha="left", fontsize=9, color=INK)
    fig.tight_layout(rect=(0, 0.09, 1, 0.96))
    fig.savefig(FIG / "fig_injection_recovery.png", dpi=180)
    plt.close(fig)
    return snr_rows


def model_comparison(sl, st):
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 6.2), sharey=True)
    fam_col = {"transfer": C[7], "CNN": C[0], "control": C[1], "no-fit statistic": C[2], "features": C[5], "hybrid": C[6], "metadata (confound probe)": C[3]}
    y = np.arange(len(ORDER))[::-1]
    for ax, pop in zip(axes, ("AO327 RFI", "GBNCC RFI")):
        for yi, k in zip(y, ORDER):
            e = sl[pop]["models"][k]["T"]
            col = fam_col[FAMILY[k]]
            ax.plot([e["low"], min(e["high"], 1.0)], [yi, yi], color=col, lw=2, solid_capstyle="round")
            ax.plot(e["value"], yi, "o", color=col, ms=7, mec="white", mew=1.5)
            sk = st[pop.split()[0].lower()]["methods"].get(k)
            if sk:
                ax.plot(sk["value"], yi, "D", ms=5, mfc="white", mec=col, mew=1.4)
        ax.axvline(0.5, color=INK2, lw=0.8, ls="--")
        ax.set_title(f"{pop.split()[0]}: pulsar vs RFI", loc="left", color=INK)
        ax.set_xlim(0.15, 1.02)
    axes[0].set_yticks(y, [LABEL[k] for k in ORDER])
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=c, marker="o", lw=2, label=f) for f, c in fam_col.items()]
    handles.append(Line2D([], [], color=INK2, marker="D", mfc="white", lw=0, label="same-period-bin AUC"))
    fig.legend(handles=handles, frameon=False, fontsize=7.5, ncol=4, loc="lower center", bbox_to_anchor=(0.55, 0.0))
    fig.supxlabel("source-level typical-detection AUC (T), mean of 3 assignments, 95% cluster-bootstrap CI", fontsize=8.5, y=0.075)
    fig.suptitle("All methods on the same source-independent folds. Metadata rows measure confounding; they are not targets.", x=0.01, ha="left", fontsize=9, color=INK)
    fig.tight_layout(rect=(0, 0.1, 1, 0.96))
    fig.savefig(FIG / "fig_model_comparison.png", dpi=180)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------- tables
def t1(rows):
    s = j("a02_sample_structure.json")
    shapes = {}
    for r in rows:
        p = json.loads((REPO / "data/psc/raw" / f"{r['plot_id']}.json").read_text())
        f, t = np.asarray(p["FvP"]), np.asarray(p["TvP"])
        shapes.setdefault((r["survey"], r["category"]), []).append((f.shape[0], t.shape[0], f.shape[1]))
    out = [["HTRU1", "pulsar / non-pulsar", "60,000 (50,000 train, 10,000 test)", "1,194 pulsars; test 199", "n/a (no source identity)", "", "", "", "", "3 channels 32x32 (channels 1-2 used)"]]
    for sv in ("ao327", "gbncc"):
        for c in ("known_pulsar", "rfi", "noise"):
            d = s[sv][c]
            sh = Counter(shapes[(sv, c)])
            top, n_top = sh.most_common(1)[0]
            out.append([sv.upper(), CLASS_LAB[c], d["rows"], f"{d['units']} {d['unit_kind']}", round(d["effective_units_inverse_simpson"], 1),
                        f"{d['rows_per_unit_median']:g} / {d['rows_per_unit_max']}", d["label_uncertain_rows"],
                        "{:.0f} / {:.0f} / {:.0f}".format(*d["period_ms_median_IQR"]), "{:.1f} / {:.1f} / {:.1f}".format(*d["dm_median_IQR"]),
                        f"{len(sh)} shape(s); most common {n_top / sum(sh.values()):.0%}"])
    write_table("T1_dataset_characteristics",
                ["survey", "class", "rows", "independent units", "effective units (inverse Simpson)", "rows per unit median / max",
                 "label_uncertain rows", "period ms Q1 / median / Q3", "DM Q1 / median / Q3", "array shapes (subbands, subints, bins)"],
                out, "Aggregate characteristics of the HTRU1 set and the 2,746-row PSC sample used by EXP-008..017. PSC noise comes from one night per survey; "
                     "AO327 noise units are observations. 2 pulsar sources appear in both surveys. Source: audit A02 (`results/a02_sample_structure.json`).")


def t2(sl, st):
    out = []
    for k in ORDER:
        row = [LABEL[k], FAMILY[k]]
        for pop in ("AO327 RFI", "GBNCC RFI"):
            e = sl[pop]["models"][k]
            sv = pop.split()[0].lower()
            sk = st[sv]["methods"].get(k)
            row += [fmt(e["T"]), f"{e['W']['value']:.3f}", f"{e['X']['value']:.3f}", f"{e['fpr_at_90']:.3f}", f"{e['one_random']:.3f}",
                    f"{sl['row_level'][sv][k]['roc_auc']:.3f}", fmt(sk) if sk else ""]
        out.append(row)
    hdr = ["method", "family"]
    for s in ("AO327", "GBNCC"):
        hdr += [f"{s} T [95% CI]", f"{s} W", f"{s} X", f"{s} FPR@90% sources", f"{s} one-detection AUC", f"{s} row ROC-AUC pulsar vs rest", f"{s} period-stratified AUC [95% CI]"]
    write_table("T2_model_comparison", hdr, out,
                f"Protocol {PROTO}. Population: pulsar sources vs RFI nights (primary negative class). T = typical-detection AUC (each source's median "
                "row score vs all RFI rows); W/X = T restricted to same-shape / different-shape pairs; FPR@90 = share of RFI at or above the score that finds "
                "90% of sources; one-detection AUC = one random detection per source; row ROC-AUC = pulsar vs RFI+noise, rows (binary-collapsed, for "
                "comparability with EXP-001..003); period-stratified = pairs in the same log-period decile only (audit A04, post hoc, GBNCC on 19 sources). "
                "Intervals: 1,000-draw source/night cluster bootstrap, widened for between-assignment variation, capped at 1.0. Metadata rows measure "
                "confounding, not a bar to beat. The three hybrids and LR_v2 were selected on these folds (EXP-016): their values carry selection bias. "
                "Not comparable with EXP-002 (150-row v1 sample), EXP-005/008 (leaky split) or EXP-001 (HTRU1).")


def t3():
    w = j("a02_workload.json")
    out = []
    for pop in ("AO327 RFI", "GBNCC RFI", "AO327 all negatives", "GBNCC all negatives"):
        for k in ORDER:
            v = w[pop]["methods"][k]
            out.append([pop, LABEL[k]] + [f"{v[f'fpr_at_{r}pct_sources']:.3f}" for r in (80, 90, 95, 100)] + [f"{v['precision_topk']:.3f}",
                                                                                                         w[pop]["n_sources"], w[pop]["n_negative_rows"]])
    write_table("T3_ranking_workload", ["population", "method", "share of negatives read: 80% sources", "90%", "95%", "100%",
                                        "precision in top-k rows (k = pulsar rows)", "pulsar sources", "negative rows"], out,
                f"Protocol {PROTO}. A source counts as found at its best-scored detection; ties broken at random; mean of 3 assignments. "
                "'Share of negatives read' is prevalence-free (an FPR); precision@k depends on this sample's artificial class mix and does not transfer to PSC. "
                "Exploratory (audit A02.5).")


def t5():
    rows = [
        ["EXP-001", "Can a small CNN rank HTRU1?", "P1 HTRU1 test batch", "ROC-AUC 0.975 [0.961, 0.986], PR-AUC 0.790", "Valid", "verified"],
        ["EXP-002", "Does it transfer to AO327?", "150-row v1 sample, no training", "pulsar vs noise 0.952; pulsar vs RFI 0.617 [0.49, 0.74]", "Measurements valid; causal reading superseded", "verified"],
        ["EXP-003", "Input bug or model failure?", "Same 150 rows, no training", "duty cycle 0.936 vs CNN 0.617", "Valid: model-transfer failure", "verified (ad hoc artifacts)"],
        ["EXP-004", "Diverse 1,500-row sample?", "Diversity gate", "Classes in disjoint period bands; rejected", "Valid; then re-admitted by EXP-005", "commit message only"],
        ["EXP-005", "Does AO327 fine-tuning fix it?", "P2 source_group split (leaky)", "pulsar vs RFI 0.998", "Invalidated as held-out; period-only RF 0.9998", "verified"],
        ["EXP-006", "Transfer to GBNCC?", "19 GBNCC RFI (DM<1)", "17/19 RFI called pulsar", "Valid, tiny; origin of DM confound", "verified"],
        ["EXP-007", "Does a hybrid rescue it?", "LR on AO327, test 19 GBNCC RFI", "2/19", "Superseded", "verified (fit set mis-described)"],
        ["EXP-008", "Joint multi-survey training?", "P2 (leaky), GBNCC in-domain", "3-class acc. 0.968 / 0.846", "Reproducible, not independent; leak effect small (A07)", "verified"],
        ["EXP-009", "Image learning / transfer / added value?", "P3 identity folds, 72 runs, pre-registered", "GBNCC E1 0.881, C1 0.918, metadata 0.99", "Valid; A & B inconclusive-negative", "verified"],
        ["EXP-010", "Image-shape shortcut?", "P3 + W/X split, no training", "shortcut not shown (low power); area resampling +0.092 duty", "Valid; shortcut likely per later evidence", "verified"],
        ["EXP-011", "Features vs CNN?", "P3", "features = CNN; hybrid_E2 0.916", "Valid; CNN gain cross-shape only", "verified"],
        ["EXP-012", "Independent data?", "P4 (planned)", "no labelled set; pool exhausted", "Planned, incomplete", "verified status"],
        ["EXP-013", "Pulse sensitivity / invariance?", "Fold-0 backgrounds, injections", "CNN S/N90 >35 GBNCC; freq. reversal 86%", "Valid, exploratory", "verified"],
        ["EXP-014", "CNN value beyond features?", "P3 + benchmark", "not established", "Valid", "verified"],
        ["EXP-015", "Robust CNN / v2 features / data quality", "P3 dev + test, 29 configs", "artifact reliance reducible; no within-shape CNN value", "Valid on reused rows; cross-fit leak", "verified"],
        ["EXP-016", "Which model to deploy?", "P3 test folds (selection)", "hybrid_area_rownorm_v1 0.928 [0.879, 0.965]", "Engineering choice; selection bias", "verified"],
        ["EXP-017", "What may the panel say?", "Fold a0/f0", "most-similar class OK; no single-indicator verdicts", "Valid for wording", "verified"],
    ]
    write_table("T5_experiment_chronology", ["experiment", "question", "protocol", "headline", "status after audit", "audit check"], rows,
                "Chronology of the research process. Protocol codes: see T6_comparability.")


def t6():
    rows = [
        ["P1", "HTRU1 untouched test batch (10,000 rows)", "EXP-001", "row ROC-AUC, PR-AUC, F1", "Only with other P1 numbers; not with any PSC number"],
        ["P0", "150-row AO327 v1 sample, no training", "EXP-002, EXP-003", "row ROC-AUC", "Within P0 only (e.g. CNN 0.617 vs duty 0.936)"],
        ["P2", "source_group split (leaky), v3 or multi-survey", "EXP-005, EXP-007, EXP-008", "row ROC-AUC, 3-class accuracy", "Within the same experiment only; never as held-out performance; accuracy is not comparable with AUC"],
        ["P2b", "19 GBNCC DM<1 RFI", "EXP-006, EXP-007", "counts", "Within these 19 rows only"],
        ["P3", "EXP-009 source-identity folds, 2,746 rows, 3 assignments", "EXP-009, 010, 011, 014, 015 (test), 016, audit A01-A07", "source-level T/W/X, FPR@90, one-detection AUC, row ROC-AUC", "All P3 numbers on the same population are comparable (paired contrasts preferred); the 4 frozen candidates carry selection bias; the 3 assignments are not independent replications"],
        ["P3-dev", "P3 validation folds (development)", "EXP-015 selection", "dev T", "Only within EXP-015; optimistic (epoch selection, cross-fit leak)"],
        ["P3-strat", "P3, pairs within a log-period decile", "audit A04", "stratified row AUC", "Within A04 only; not comparable with unstratified T (different pairs)"],
        ["B", "Injection/invariance on fold-0 backgrounds", "EXP-013, EXP-015 final, EXP-016", "recovery AUC, S/N90, rank shift", "Within B (same 370 backgrounds); not a classification metric"],
        ["F0", "Single fold a0/f0", "EXP-017, extension score reference", "class recall, ROC", "Within F0; fold took part in EXP-016 selection"],
        ["P4", "Independent new sources/nights", "EXP-012 (not run)", "—", "No numbers exist"],
    ]
    write_table("T6_comparability", ["code", "protocol", "used by", "metrics", "comparable with"], rows,
                "Which results may be compared. Never rank numbers across protocol codes. The estimate-ladder figure shows them as a sequence of protocols, each labelled.")


def main():
    for d in (FIG, TAB):
        d.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(PRIV / "oof_rows.csv")))
    sl, st = j("a02_source_level.json"), j("a04_stratified_bootstrap.json")
    method_overview()
    confounding_aggregate(rows)
    snr = injection_curves()
    write_table("T4_injection_snr90", ["source", "scorer", "survey", "background", "pulse width", "S/N90", "backgrounds"], snr,
                "S/N90 = smallest injected profile S/N with recovery AUC >= 0.90 (linear interpolation, '>35' if never). Same 370 fold-0 backgrounds for "
                "EXP-013 and EXP-015 final benchmark; one realisation; AO327 noise backgrounds are one observation. On RFI backgrounds S/N is not comparable "
                "with noise-background S/N.")
    model_comparison(sl, st)
    t1(rows); t2(sl, st); t3(); t5(); t6()
    print("ok")


if __name__ == "__main__":
    main()
