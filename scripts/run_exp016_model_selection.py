"""EXP-016: exploratory final model selection among the four frozen EXP-012 candidates.

EXP-012 (independent data) is blocked: PSC holds too few unused known-pulsar sources.
This script therefore uses only existing evidence. It trains nothing, collects nothing
and refits nothing. It:

1. scores every frozen instance (4 candidates x 15) from the frozen files, checks the
   result reproduces the published EXP-015 test-fold T, and adds the paired contrasts
   EXP-015 did not report (each candidate against the deployed hybrid_E2, and the
   candidates against each other);
2. applies the owner-approved EXP-012 stage-A rule (protocol section 12: A1 + A3 gate,
   0.03 tolerance, preference order) to the existing development and test evidence,
   *as an exploratory surrogate*; it is not the EXP-012 selection;
3. measures how much the primary instance's ranking depends on training (rank
   agreement of a0_f0 with the other 14 instances on all rows);
4. measures computational cost (parameters, artifact bytes, Python CPU latency).

Outputs: outputs/exp016/selection/report.{json,md}. Per-row scores are not written.
Refuses to overwrite. Every number here reuses rows already used by EXP-009 to EXP-015:
nothing is independent validation.

    python scripts/run_exp016_model_selection.py
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_folds import write_exclusive  # noqa: E402
from src.exp012.frozen import (  # noqa: E402
    CANDIDATES,
    FROZEN_ROOT,
    INSTANCES,
    PRIMARY_INSTANCE,
    SIMPLICITY_ORDER,
    SURVEY_INDICATOR,
    FrozenCandidate,
    feature_vector,
    pulsar_log_odds,
    stacker_log_proba,
)

OUT = Path(os.environ.get("EXP016_OUT", REPO_ROOT / "outputs" / "exp016" / "selection"))  # override for smoke runs only
EXP015_NAME = {"hybrid_E2": "hybrid_base_v1", "hybrid_robust_pcnn64_v1": "hybrid_robust_pcnn64_v1", "hybrid_area_rownorm_v1": "hybrid_area_rownorm_v1", "LR_v2": "LR_v2"}
PRIMARY = ("AO327 RFI", "GBNCC RFI")
TOLERANCE = 0.03  # EXP-012 protocol section 0: selection tolerance and H1 margin
REPRO_TOL = 1e-4
CONTRASTS = [
    ("LR_v2", "hybrid_E2"),
    ("hybrid_area_rownorm_v1", "hybrid_E2"),
    ("hybrid_robust_pcnn64_v1", "hybrid_E2"),
    ("LR_v2", "hybrid_area_rownorm_v1"),
    ("LR_v2", "hybrid_robust_pcnn64_v1"),
    ("hybrid_area_rownorm_v1", "hybrid_robust_pcnn64_v1"),
]


def load_script(name):
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def stage_a_rule(T: dict, gate: dict) -> dict:
    """EXP-012 protocol section 12 on {survey: {candidate: T}} and {candidate: bool gate}."""
    best = {s: max(T[s][c] for c in CANDIDATES) for s in T}
    rows = []
    winner = None
    for c in SIMPLICITY_ORDER:
        within = all(T[s][c] >= best[s] - TOLERANCE for s in T)
        rows.append({"candidate": c, "gate": bool(gate[c]), "within_tolerance": within, "T": {s: T[s][c] for s in T}})
        if winner is None and gate[c] and within:
            winner = c
    return {"best_T": best, "rows": rows, "winner": winner or "none (hybrid_E2 stays)"}


def acceptance_gate(acc: dict) -> bool:
    return bool(acc["A1_sensitivity"]["pass"] and acc["A3_invariance"]["pass"])


def spearman(a, b) -> float:
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--allow-dirty", action="store_true", help="development only; the record must come from a clean run")
    parser.add_argument("--n-boot", type=int, default=2000)
    parser.add_argument("--latency-rows", type=int, default=120)
    args = parser.parse_args(argv)
    if (OUT / "report.json").exists():
        raise SystemExit(f"refusing to overwrite {OUT}/report.json")

    import torch

    torch.set_num_threads(1)
    r15 = load_script("run_exp015")
    state = r15.code_state(args.allow_dirty)
    from src.benchmark.source_eval import evaluate_population
    from src.exp015.preprocess import preprocess

    ctx = r15.Ctx()
    n = len(ctx.records)
    surveys = list(ctx.survey)
    surv = np.array([[SURVEY_INDICATOR[s]] for s in surveys])
    F = {s: r15.features_matrix(ctx, s) for s in ("v1", "v2")}
    print(f"loading {n} raw arrays", flush=True)
    loaded = ctx.arrays(range(n))
    arrays = [(f, t) for f, t, _ in loaded]

    # --- 1. scores of every frozen instance on every row ---------------------------------------------
    images = {}
    all_scores = {c: {} for c in CANDIDATES}
    for c, d in CANDIDATES.items():
        for inst in INSTANCES:
            cand = FrozenCandidate(c, inst)
            cols = []
            if cand.model is not None:
                key = json.dumps(cand.spec, sort_keys=True)
                if key not in images:
                    t0 = time.perf_counter()
                    images[key] = torch.from_numpy(np.stack([preprocess(f, t, cand.spec) for f, t in arrays]))
                    print(f"preprocessed {cand.spec} in {time.perf_counter() - t0:.0f}s", flush=True)
                with torch.no_grad():
                    logits = torch.cat([cand.model(b) for b in images[key].split(256)]).numpy().astype(np.float64)
                cols.append((logits[:, 0] - np.logaddexp(logits[:, 1], logits[:, 2]))[:, None])
            cols.append(F[d["features"]])
            if d["survey"]:
                cols.append(surv)
            all_scores[c][inst] = pulsar_log_odds(stacker_log_proba(cand.stacker, np.hstack(cols)))
        print(f"scored {c}", flush=True)

    # The batched path must equal FrozenCandidate.score from raw arrays (spot check, primary instance).
    probe = np.linspace(0, n - 1, 60).astype(int)
    path_check = {}
    for c in CANDIDATES:
        direct = FrozenCandidate(c).score([arrays[i] for i in probe], [surveys[i] for i in probe])["pulsar_log_odds"]
        path_check[c] = float(np.max(np.abs(direct - all_scores[c][PRIMARY_INSTANCE][probe])))
    print(f"batched vs FrozenCandidate.score: {path_check}", flush=True)

    test = {}
    for c in CANDIDATES:
        m = np.full((3, n), np.nan)
        for inst in INSTANCES:
            a, k = int(inst[1]), int(inst[4])
            tk = np.where(ctx.fold[a] == k)[0]
            m[a, tk] = all_scores[c][inst][tk]
        test[c] = m

    thorough = json.loads((r15.OUT / "thorough" / "report.json").read_text())
    evaluation = {pop: evaluate_population(ctx.records, ctx.pops[pop], test, CONTRASTS, n_boot=args.n_boot, seed=r15.SEED, sigma=ctx.sigma) for pop in PRIMARY}
    repro = {f"{pop}/{c}/{st}": abs(evaluation[pop]["models"][c][st]["value"] - thorough["final_test"][pop]["models"][EXP015_NAME[c]][st]["value"])
             for pop in PRIMARY for c in CANDIDATES for st in ("T", "W", "X")}
    worst_repro = max(repro.values())
    print(f"published EXP-015 T/W/X reproduced: worst |diff| {worst_repro:.1e}", flush=True)
    if worst_repro > REPRO_TOL or max(path_check.values()) > REPRO_TOL:
        raise SystemExit("frozen scores do not reproduce the published EXP-015 results")

    # --- 2. EXP-012 stage-A rule on existing evidence (exploratory surrogate) -------------------------
    dev_T = {pop: {c: thorough["dev_T"][pop][EXP015_NAME[c]]["value"] for c in CANDIDATES} for pop in PRIMARY}
    dev_gate = {c: acceptance_gate(thorough["dev_acceptance"][EXP015_NAME[c]]) for c in CANDIDATES}
    test_T = {pop: {c: evaluation[pop]["models"][c]["T"]["value"] for c in CANDIDATES} for pop in PRIMARY}
    final_gate = {c: acceptance_gate(thorough["final_benchmark"][EXP015_NAME[c]]) for c in CANDIDATES}
    rule = {"development": stage_a_rule(dev_T, dev_gate), "test_folds": stage_a_rule(test_T, final_gate)}
    h1_like = {}
    for c in CANDIDATES:
        if c == "hybrid_E2":
            continue
        lows = {pop: evaluation[pop]["contrasts"][f"{c} - hybrid_E2"]["T"]["low"] for pop in PRIMARY}
        h1_like[c] = {"lower_bound_T_minus_hybrid_E2": lows, "passes_minus_0.03": all(v > -TOLERANCE for v in lows.values())}

    benchmark = {c: {"development": thorough["dev_acceptance"][EXP015_NAME[c]], "final": thorough["final_benchmark"][EXP015_NAME[c]]} for c in CANDIDATES}
    # Every EXP-013 edit on the final (fold-0) benchmark, from EXP-015's cached results.
    edits = {}
    for c in CANDIDATES:
        inv = json.loads((r15.CACHE / "benchmarks" / f"final_{EXP015_NAME[c]}.json").read_text())["invariance"]
        edits[c] = {e: {"physics_neutral": v.get("physics_neutral"), **{s: {"frac_over_10": d[EXP015_NAME[c]]["frac_over_10"], "median_abs_shift": d[EXP015_NAME[c]]["median_abs_shift"]} for s, d in v["surveys"].items()}} for e, v in inv.items()}
    # Replacement screen (formulated after the contrasts were first computed; see the record):
    # stage-A gate on development and final benchmarks, H1-like non-inferiority, and no
    # significant within-shape (W) loss against hybrid_E2 in either survey.
    screen = {}
    for c in CANDIDATES:
        if c == "hybrid_E2":
            continue
        w_loss = {pop: evaluation[pop]["contrasts"][f"{c} - hybrid_E2"]["W"]["high"] < 0 for pop in PRIMARY}
        checks = {"gate_development": dev_gate[c], "gate_final": final_gate[c], "h1_like": h1_like[c]["passes_minus_0.03"], "no_significant_W_loss": not any(w_loss.values())}
        screen[c] = {**checks, "passes": all(checks.values())}
    eligible = [c for c in SIMPLICITY_ORDER if c in screen and screen[c]["passes"]]
    screen_result = {"candidates": screen, "eligible_in_preference_order": eligible, "selected": eligible[0] if eligible else "none (keep hybrid_E2)"}
    row_level = {s: {c: thorough["final_row_level"][s][EXP015_NAME[c]] for c in CANDIDATES} for s in ("ao327", "gbncc")}

    # --- 3. training dependence of the primary instance ------------------------------------------------
    spread = {}
    for c in CANDIDATES:
        p = all_scores[c][PRIMARY_INSTANCE]
        rhos = {}
        for s in ("ao327", "gbncc"):
            rows = np.array([i for i in range(n) if surveys[i] == s])
            rhos[s] = [spearman(p[rows], all_scores[c][inst][rows]) for inst in INSTANCES if inst != PRIMARY_INSTANCE]
        per_assignment_T = {pop: [float(x) for x in np.array([evaluate_population(ctx.records, ctx.pops[pop], {c: test[c][[a]]}, [], n_boot=0, seed=r15.SEED)["models"][c]["T"]["value"] for a in range(3)])] for pop in PRIMARY}
        entry = {"spearman_a0f0_vs_others": {s: {"median": float(np.median(v)), "min": float(np.min(v))} for s, v in rhos.items()}, "T_by_assignment": per_assignment_T}
        if c == "LR_v2":
            entry["C_by_instance"] = {inst: json.loads((FROZEN_ROOT / "artifacts" / c / inst / "stacker.json").read_text())["C"] for inst in INSTANCES}
        spread[c] = entry

    # --- 4. computational cost ------------------------------------------------------------------------------
    rng = np.random.default_rng(16)
    lat_rows = rng.choice(n, size=min(args.latency_rows, n), replace=False)
    cost = {}
    for c, d in CANDIDATES.items():
        cand = FrozenCandidate(c)
        directory = FROZEN_ROOT / "artifacts" / c / PRIMARY_INSTANCE
        params = int(sum(p.numel() for p in cand.model.parameters())) if cand.model is not None else 0
        stacker_params = int(np.size(cand.stacker["coef"]) + np.size(cand.stacker["intercept"]) + 2 * len(cand.stacker["scaler_mean"]))
        times, feat_times = [], []
        for i in lat_rows:
            f, t = arrays[i]
            t0 = time.perf_counter()
            fv = feature_vector(f, t, d["features"])
            t1 = time.perf_counter()
            cand.score([(f, t)], [surveys[i]], features=[fv])
            t2 = time.perf_counter()
            feat_times.append((t1 - t0) * 1e3)
            times.append((t2 - t0) * 1e3)
        cost[c] = {
            "cnn_parameters": params,
            "stacker_parameters": stacker_params,
            "artifact_bytes": {p.name: p.stat().st_size for p in sorted(directory.iterdir())},
            "python_cpu_ms_per_candidate": {"median": float(np.median(times)), "p95": float(np.percentile(times, 95))},
            "python_feature_ms": {"median": float(np.median(feat_times)), "p95": float(np.percentile(feat_times, 95))},
            "needs_onnx_runtime": cand.model is not None,
        }
        print(f"cost {c}: {cost[c]['python_cpu_ms_per_candidate']}", flush=True)

    report = {
        "experiment": "EXP-016 exploratory model selection (existing evidence only)",
        "status": "exploratory; every row was used by EXP-009 to EXP-015; not independent validation",
        "code": state,
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "torch": torch.__version__, "torch_threads": 1},
        "frozen_manifest_sha256": __import__("hashlib").sha256((FROZEN_ROOT / "manifest.json").read_bytes()).hexdigest(),
        "n_boot": args.n_boot, "seed": r15.SEED,
        "reproduction": {"batched_vs_frozen_score_max_abs": path_check, "published_exp015_TWX_worst_abs_diff": worst_repro},
        "test_folds": evaluation,
        "stage_a_rule_surrogate": rule,
        "h1_like_noninferiority": h1_like,
        "benchmark": benchmark,
        "benchmark_edits_final": edits,
        "replacement_screen": screen_result,
        "row_level_pulsar_vs_rest": row_level,
        "training_dependence": spread,
        "cost": cost,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    write_exclusive(OUT / "report.json", json.dumps(report, indent=2, sort_keys=True, default=float) + "\n")
    write_exclusive(OUT / "report.md", markdown(report))
    print(f"wrote {OUT}/report.{{json,md}}")


def markdown(r) -> str:
    f = lambda x: f"{x['value']:.3f} [{x['low']:.3f}, {x['high']:.3f}]"  # noqa: E731
    L = ["# EXP-016 exploratory model selection: computed evidence", "",
         f"Status: {r['status']}. Code `{r['code']['commit'][:7]}`; bootstrap {r['n_boot']} draws, seed {r['seed']}.", "",
         f"Reproduction: published EXP-015 test-fold T/W/X recomputed from the frozen files, worst |diff| {r['reproduction']['published_exp015_TWX_worst_abs_diff']:.1e}.", ""]
    for pop in PRIMARY:
        e = r["test_folds"][pop]
        L += [f"## {pop} (test folds, 3 assignments)", "", "| Candidate | T | W | X | FPR@90 | PR-AUC |", "|---|---|---|---|---|---|"]
        for c in SIMPLICITY_ORDER:
            m = e["models"][c]
            L.append(f"| {c} | {f(m['T'])} | {f(m['W'])} | {f(m['X'])} | {m['fpr_at_90']:.3f} | {m['source_pr_auc']:.3f} |")
        L += ["", "| Contrast | T | W | X |", "|---|---|---|---|"]
        for name, cc in e["contrasts"].items():
            L.append(f"| {name} | {f(cc['T'])} | {f(cc['W'])} | {f(cc['X'])} |")
        L.append("")
    L += ["## EXP-012 stage-A rule applied to existing evidence (exploratory surrogate)", ""]
    for k, v in r["stage_a_rule_surrogate"].items():
        L += [f"**{k}** — best T: " + ", ".join(f"{s} {t:.3f}" for s, t in v["best_T"].items()) + f"; winner: **{v['winner']}**", "",
              "| Candidate (preference order) | A1+A3 gate | Within 0.03 | T AO327 | T GBNCC |", "|---|---|---|---|---|"]
        for row in v["rows"]:
            L.append(f"| {row['candidate']} | {'pass' if row['gate'] else 'fail'} | {'yes' if row['within_tolerance'] else 'no'} | {row['T']['AO327 RFI']:.3f} | {row['T']['GBNCC RFI']:.3f} |")
        L.append("")
    L += ["## H1-like check (lower 97.5% bound of T − T_hybrid_E2 > −0.03, test folds)", "", "| Candidate | AO327 | GBNCC | Passes |", "|---|---|---|---|"]
    for c, v in r["h1_like_noninferiority"].items():
        lb = v["lower_bound_T_minus_hybrid_E2"]
        L.append(f"| {c} | {lb['AO327 RFI']:+.3f} | {lb['GBNCC RFI']:+.3f} | {'yes' if v['passes_minus_0.03'] else 'no'} |")
    L += ["", "## Replacement screen (post hoc; see the EXP-016 record)", "", "| Candidate | Gate dev | Gate final | H1-like | No significant W loss | Passes |", "|---|---|---|---|---|---|"]
    yn = lambda b: "yes" if b else "no"  # noqa: E731
    for c, v in r["replacement_screen"]["candidates"].items():
        L.append(f"| {c} | {yn(v['gate_development'])} | {yn(v['gate_final'])} | {yn(v['h1_like'])} | {yn(v['no_significant_W_loss'])} | **{yn(v['passes'])}** |")
    L += ["", f"Eligible in preference order: {', '.join(r['replacement_screen']['eligible_in_preference_order']) or 'none'}. Selected: **{r['replacement_screen']['selected']}**."]
    L += ["", "## EXP-013 edits on the final benchmark: share of ranks moving > 10 percentile points", ""]
    names = list(r["benchmark_edits_final"]["hybrid_E2"])
    L += ["| Edit / survey | " + " | ".join(SIMPLICITY_ORDER) + " |", "|---" * (len(SIMPLICITY_ORDER) + 1) + "|"]
    for e in names:
        for s in ("ao327", "gbncc"):
            L.append(f"| {e} / {s}{'' if r['benchmark_edits_final']['hybrid_E2'][e]['physics_neutral'] else ' (not physics-neutral)'} | " + " | ".join(f"{r['benchmark_edits_final'][c][e][s]['frac_over_10'] * 100:.0f}%" for c in SIMPLICITY_ORDER) + " |")
    L += ["", "## Training dependence of the primary instance", "", "| Candidate | Spearman a0_f0 vs 14 others, AO327 median (min) | GBNCC median (min) | T by assignment AO327 | T by assignment GBNCC |", "|---|---|---|---|---|"]
    for c in SIMPLICITY_ORDER:
        s = r["training_dependence"][c]
        sp = s["spearman_a0f0_vs_others"]
        L.append(f"| {c} | {sp['ao327']['median']:.3f} ({sp['ao327']['min']:.3f}) | {sp['gbncc']['median']:.3f} ({sp['gbncc']['min']:.3f}) | "
                 + " / ".join(f"{x:.3f}" for x in s["T_by_assignment"]["AO327 RFI"]) + " | " + " / ".join(f"{x:.3f}" for x in s["T_by_assignment"]["GBNCC RFI"]) + " |")
    if "C_by_instance" in r["training_dependence"]["LR_v2"]:
        L += ["", "LR_v2 tuned C by instance: " + ", ".join(f"{k} {v:g}" for k, v in r["training_dependence"]["LR_v2"]["C_by_instance"].items())]
    L += ["", "## Computational cost (Python, CPU, 1 thread)", "", "| Candidate | CNN params | Stacker params | Artifact bytes | Features ms (median) | Score ms median / p95 | ONNX runtime |", "|---|---|---|---|---|---|---|"]
    for c in SIMPLICITY_ORDER:
        k = r["cost"][c]
        L.append(f"| {c} | {k['cnn_parameters']:,} | {k['stacker_parameters']} | {sum(k['artifact_bytes'].values()):,} | {k['python_feature_ms']['median']:.2f} | {k['python_cpu_ms_per_candidate']['median']:.2f} / {k['python_cpu_ms_per_candidate']['p95']:.2f} | {'yes' if k['needs_onnx_runtime'] else 'no'} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
