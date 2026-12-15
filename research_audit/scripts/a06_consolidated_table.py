#!/usr/bin/env python3
"""Research audit A06: one machine-readable table of aggregate results with comparability flags.

Rows come from (a) the audit's own recomputations (A02/A03/A04 JSON) and (b) a curated list of
documented headline numbers from the experiment records, each with its source file and an
`independence` flag:
  leaky            split by source_group; test shares sources with train (EXP-005..008)
  in_domain        evaluated on the same survey/sample family used for training, row split
  source_indep     EXP-009 source-identity folds; rows reused by every later experiment
  reused_selected  source-independent folds, but the model was selected on these test folds
  external_test    HTRU1 untouched test batch (independent of training rows)
  synthetic        injection benchmark on held-out backgrounds
  no_fit           statistic with no fitted parameters
Output: research_audit/tables/consolidated_results.csv (aggregate only; no plot IDs)
Run:    .venv/bin/python research_audit/scripts/a06_consolidated_table.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RES = REPO / "research_audit" / "results"
OUT = REPO / "research_audit" / "tables" / "consolidated_results.csv"
FIELDS = ["experiment", "survey", "task", "method", "metric", "value", "ci_low", "ci_high", "n", "independence", "source", "status"]

LABEL = {"E1": "CNN E1 (HTRU1 init, 3-class)", "E2": "CNN E2 (random init)", "E3": "CNN E3", "C1": "C1 row-shuffled control",
         "duty_cnn_input": "duty cycle on 32-bin CNN input", "duty_native": "duty cycle at native resolution", "htru1": "HTRU1 binary CNN (no adaptation)",
         "sigma": "PRESTO sigma alone", "forest_period_dm": "forest: period+DM", "forest_all_metadata": "forest: all metadata",
         "forest_geometry_acquisition": "forest: array shape+acquisition", "forest_sigma_chi2": "forest: sigma+chi2",
         "forest_duty_forest": "forest: duty features", "forest_duty_dmc": "forest: duty+DM-curve peak",
         "frozen_LR_v2": "LR_v2 (features only)", "frozen_hybrid_E2": "hybrid_E2 (rollback)",
         "frozen_hybrid_area_rownorm_v1": "hybrid_area_rownorm_v1 (deployed)", "frozen_hybrid_robust_pcnn64_v1": "hybrid_robust_pcnn64_v1",
         "L1": "L1 cross-survey CNN", "L2": "L2 cross-survey CNN", "forest_period_dm_cross": "forest: period+DM, cross-survey",
         "forest_all_metadata_cross": "forest: all metadata, cross-survey"}

# Documented headline numbers (verified by the audit's inventory agents unless status says otherwise)
DOCUMENTED = [
    ("EXP-001", "HTRU1", "pulsar vs non-pulsar", "BaselineCNN", "accuracy", 0.988, "", "", 10000, "external_test", "outputs/metrics/htru1_test_metrics.json", "verified"),
    ("EXP-003", "AO327", "pulsar vs RFI", "duty cycle on CNN input (150-row v1 sample)", "row ROC-AUC", 0.936, "", "", 100, "no_fit", "experiments/exp003_domain_shift_diagnosis.md; outputs/metrics/exp003_domain_shift.json", "documented"),
    ("EXP-005", "AO327", "pulsar vs RFI", "ThreeClassCNN fine-tuned (AO327)", "row ROC-AUC", 0.998, "", "", "", "leaky", "experiments/exp005_threeclass_finetune.md", "invalidated as held-out estimate"),
    ("EXP-006", "GBNCC", "RFI (DM<1) correctly rejected", "AO327-only ThreeClassCNN", "count", "2/19", "", "", 19, "external_test", "experiments/exp006_gbncc_generalization.md", "documented; small, mostly 60 Hz mains"),
    ("EXP-006", "GBNCC", "RFI (DM<1) correctly rejected", "duty-cycle threshold set on AO327", "count", "19/19", "", "", 19, "external_test", "experiments/exp006_gbncc_generalization.md", "documented; DM<1 selection confound"),
    ("EXP-007", "GBNCC", "RFI (DM<1) correctly rejected", "LR of CNN + duty + DM features fit on AO327 (any combo with CNN)", "count", "2/19", "", "", 19, "external_test", "outputs/metrics/exp007_hybrid_ranker.json", "documented"),
    ("EXP-008", "AO327", "3-class", "joint multi-survey ThreeClassCNN", "accuracy", 0.9684, "", "", "", "leaky", "outputs/metrics/psc_multisurvey_eval_by_survey.json", "reproducible; not source-independent"),
    ("EXP-008", "GBNCC", "3-class", "joint multi-survey ThreeClassCNN", "accuracy", 0.8458, "", "", "", "leaky", "outputs/metrics/psc_multisurvey_eval_by_survey.json", "reproducible; not source-independent"),
    ("EXP-008", "AO327", "pulsar vs rest", "duty cycle", "row ROC-AUC", 0.9726, "", "", "", "leaky", "outputs/metrics/psc_multisurvey_eval_by_survey.json", "AUC, not comparable to accuracy"),
    ("EXP-008", "GBNCC", "pulsar vs rest", "duty cycle", "row ROC-AUC", 0.8535, "", "", "", "leaky", "outputs/metrics/psc_multisurvey_eval_by_survey.json", "AUC, not comparable to accuracy"),
    ("EXP-013", "AO327", "injection S/N90 (w=0.05, noise bg)", "hybrid_E2", "S/N90", 6.49, "", "", 97, "synthetic", "outputs/exp013/main/report.json", "verified; 1 noise observation"),
    ("EXP-013", "GBNCC", "injection S/N90 (w=0.05, noise bg)", "hybrid_E2", "S/N90", 6.55, "", "", 85, "synthetic", "outputs/exp013/main/report.json", "verified"),
    ("EXP-013", "AO327", "injection S/N90 (w=0.05, noise bg)", "CNN (deployed E2 instance)", "S/N90", 13.13, "", "", 97, "synthetic", "outputs/exp013/main/report.json", "verified"),
    ("EXP-013", "GBNCC", "injection S/N90 (w=0.05, noise bg)", "CNN (deployed E2 instance)", "S/N90", ">35", "", "", 85, "synthetic", "outputs/exp013/main/report.json", "verified"),
    ("EXP-013", "AO327", "injection S/N90 (w=0.05, noise bg)", "duty cycle native", "S/N90", 6.97, "", "", 97, "synthetic", "outputs/exp013/main/report.json", "verified"),
    ("EXP-013", "GBNCC", "injection S/N90 (w=0.05, noise bg)", "duty cycle native", "S/N90", 7.06, "", "", 85, "synthetic", "outputs/exp013/main/report.json", "verified"),
    ("EXP-013", "GBNCC", "frequency-reversal invariance", "CNN (deployed E2 instance)", "share of ranks moving >10 pct pts", 0.862, "", "", 224, "synthetic", "outputs/exp013/main/report.json", "verified"),
    ("EXP-013", "GBNCC", "frequency-reversal invariance", "hybrid_E2", "share of ranks moving >10 pct pts", 0.446, "", "", 224, "synthetic", "outputs/exp013/main/report.json", "verified"),
    ("EXP-016", "GBNCC", "phase-roll invariance", "hybrid_area_rownorm_v1", "share of ranks moving >10 pct pts", 0.0982, "", "", 224, "synthetic", "outputs/exp016/selection/report.json", "verified; limit 0.10, single realization"),
    ("EXP-017", "AO327", "3-class arg-max recall (rows, fold a0f0)", "hybrid_area_rownorm_v1", "pulsar / RFI / noise recall", "0.96 / 0.80 / 0.94", "", "", 297, "reused_selected", "outputs/exp017/audit/report.json", "verified"),
    ("EXP-017", "GBNCC", "3-class arg-max recall (rows, fold a0f0)", "hybrid_area_rownorm_v1", "pulsar / RFI / noise recall", "0.77 / 0.76 / 0.94", "", "", 224, "reused_selected", "outputs/exp017/audit/report.json", "verified"),
]


def flag(m):
    """The four frozen EXP-012 candidates were selected on the P3 test folds (EXP-015 nomination, EXP-016 screen)."""
    return "reused_selected" if m.startswith("frozen_") else "source_indep"


def main():
    sl = json.loads((RES / "a02_source_level.json").read_text())
    st = json.loads((RES / "a04_stratified_bootstrap.json").read_text())
    a3 = json.loads((RES / "a03_htru1_exp002.json").read_text())
    cf = json.loads((RES / "a02_confounding.json").read_text())
    wk = json.loads((RES / "a02_workload.json").read_text())
    rows = []
    e1 = a3["exp001_htru1_test"]
    for m, k in (("row ROC-AUC", "roc_auc"), ("PR-AUC", "pr_auc"), ("F1 at 0.5", "f1_at_0.5")):
        ci = e1.get(k + "_95ci", e1.get("f1_95ci"))
        rows.append(("EXP-001", "HTRU1", "pulsar vs non-pulsar", "BaselineCNN", m, round(e1[k], 4), round(ci[0], 4), round(ci[1], 4), 10000, "external_test", "audit A03 (outputs/predictions/htru1_test_predictions.csv)", "recomputed; row bootstrap"))
    for r in (0.9, 0.95, 0.99):
        rows.append(("EXP-001", "HTRU1", "pulsar vs non-pulsar", "BaselineCNN", f"share of batch read for {int(r*100)}% recall", e1[f"share_of_batch_for_{int(r*100)}pct_recall"], "", "", 10000, "external_test", "audit A03", "new"))
    for neg in ("noise", "rfi"):
        e = a3["exp002_ao327_htru1_cnn"][f"pulsar_vs_{neg}"]
        rows.append(("EXP-002", "AO327", f"pulsar vs {neg}", "HTRU1 binary CNN", "row ROC-AUC", round(e["auc"], 4), round(e["row_bootstrap_95ci"][0], 3), round(e["row_bootstrap_95ci"][1], 3), 100, "external_test", "audit A03 (outputs/predictions/psc_ranked_candidates.csv)", "recomputed; CI new"))
    for pop in ("AO327 RFI", "GBNCC RFI", "AO327 all negatives", "GBNCC all negatives", "AO327 noise (provisional)", "GBNCC noise (provisional)"):
        s, task = pop.split(" ", 1)
        for m, e in sl[pop]["models"].items():
            indep = flag(m)
            T = e["T"]
            rows.append(("EXP-009..016 (audit A02)", s, f"pulsar vs {task}", LABEL.get(m, m), "source-level T", round(T["value"], 4), round(T["low"], 3) if "low" in T else "", round(T["high"], 3) if "high" in T else "",
                         f"{sl[pop]['sources']} sources / {sl[pop]['negative_units']} neg units", indep, "audit A02 (reuses src/benchmark/source_eval.py)", "recomputed" + ("; noise from one night" if "noise" in pop else "")))
            rows.append(("EXP-009..016 (audit A02)", s, f"pulsar vs {task}", LABEL.get(m, m), "FPR at 90% of sources", round(e["fpr_at_90"], 4), "", "", "", indep, "audit A02", "recomputed"))
    for pop in ("AO327 target RFI (cross-survey arms)", "GBNCC target RFI (cross-survey arms)"):
        for m, e in sl[pop]["models"].items():
            T = e["T"]
            rows.append(("EXP-009 cross-survey (audit A02)", pop.split()[0], "pulsar vs RFI (trained on other survey)", LABEL.get(m, m), "source-level T", round(T["value"], 4), round(T["low"], 3), round(T["high"], 3), "", "source_indep", "audit A02", "recomputed"))
    for s in ("ao327", "gbncc"):
        for m, e in st[s]["methods"].items():
            rows.append(("audit A04 (new, exploratory)", s.upper(), "pulsar vs RFI within same log-period decile", LABEL.get(m, m), "period-stratified row AUC", round(e["value"], 4), round(e["low"], 3), round(e["high"], 3),
                         f"{st[s]['pulsar_sources_in_shared_bins']} sources / {st[s]['rfi_nights_in_shared_bins']} RFI nights", flag(m), "audit A04", "new; defined post hoc"))
        for k, v in cf.items():
            if k.startswith(s):
                for feat in ("log_period", "dm", "sigma"):
                    rows.append(("audit A02 (new)", s.upper(), k.split("_", 1)[1].replace("_", " "), f"single variable: {feat}", "row ROC-AUC (best direction)", round(v[feat]["auc_best_direction"], 4), "", "", "", "no_fit", "audit A02", "new; no fitting"))
    for pop, e in wk.items():
        s, task = pop.split(" ", 1)
        for m, v in e["methods"].items():
            for r in (95, 100):
                rows.append(("audit A02 (new)", s, f"pulsar vs {task}", LABEL.get(m, m), f"FPR to find {r}% of sources", round(v[f"fpr_at_{r}pct_sources"], 4), "", "", f"{e['n_sources']} sources", flag(m), "audit A02", "new"))
    rows += DOCUMENTED
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        w.writerows(rows)
    print(len(rows), "rows ->", OUT)


if __name__ == "__main__":
    main()
