#!/usr/bin/env python3
"""EXP-014: frozen features-only models vs the deployed CNN and hybrid_E2.

Follows ``experiments/exp014_features_vs_cnn_protocol.md``. Trains no CNN and changes
no deployed artifact.

  Gate     Refit features_val and features_train for assignment 0 / fold 0 exactly as
           EXP-011 did and require them to reproduce EXP-011's stored scores.
  Part A1  Deployed pair's own test fold: EXP-009 source-level metrics with W/X.
  Part A2  All folds from EXP-011's out-of-fold scores: contrasts on T, W and X.
  Part B   The EXP-013 benchmark (src/benchmark/injection.py) with the features-only
           models added; hybrid/CNN/duty must reproduce EXP-013's stored scores.

Writes only ``outputs/exp014/<name>/``; per-candidate rows go to git-ignored ``rows/``.
"""

from __future__ import annotations

import argparse
import csv
import json
import platform
import subprocess
import sys
import time
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import onnxruntime

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.benchmark.injection import SURVEYS, acceptance, run_injection, run_invariance
from src.benchmark.source_eval import evaluate_population, row_level
from src.datasets.psc_folds import assert_under, attach_identity, fold_vector, load_candidate_records, read_identity, sha256_file, write_exclusive
from src.hybrid_e2 import cnn_input, pulsar_log_odds, stacker_score, survey_indicator
from src.models.three_class_head import CLASS_TO_INDEX
from src.psc_features import ALL_FEATURES, IMAGE_FEATURES, image_features

MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
CACHE = REPO_ROOT / "data" / "psc" / "raw"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
MODEL_DIR = REPO_ROOT / "extension" / "models" / "hybrid_e2"
EXP011_ROWS = REPO_ROOT / "outputs" / "exp011" / "main" / "rows" / "features_and_scores.csv"
EXP013_ROWS = REPO_ROOT / "outputs" / "exp013" / "main" / "rows"
PROTOCOL = REPO_ROOT / "experiments" / "exp014_features_vs_cnn_protocol.md"
OUTPUT_ROOT = REPO_ROOT / "outputs" / "exp014"
SEED = 14014
N_BOOT = 2000
ASSIGNMENTS = [0, 1, 2]
BENCH_SCORERS = ["hybrid", "cnn", "duty_area32", "duty_native", "features_val", "features_train"]
EXP013_SCORERS = ["hybrid", "cnn", "duty_area32", "duty_native"]
PRIMARY = ("AO327 RFI", "GBNCC RFI")
SECONDARY = ("AO327 all negatives", "GBNCC all negatives", "AO327 noise (provisional)", "GBNCC noise (provisional)")


def load_script(name):
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def code_state():
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    status = subprocess.run(["git", "status", "--porcelain"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    return {"commit": commit, "dirty_code": [s for s in status if s[3:].startswith(("src/", "scripts/", "experiments/exp014", "extension/models/"))],
            "protected_changes": [s for s in status if s[3:].startswith(("outputs/exp009/", "outputs/exp010/", "outputs/exp011/", "outputs/exp013/"))]}


def _json_default(o):
    """numpy scalars (e.g. np.bool_) to plain Python for the report."""
    if hasattr(o, "item"):
        return o.item()
    raise TypeError(f"not JSON serializable: {type(o).__name__}")


def frozen_linear(scaler, model, features: list[str], C: float, fit: str) -> dict:
    return {"features": features, "classes": ["known_pulsar", "rfi", "noise"], "scaler_mean": scaler.mean_.tolist(), "scaler_scale": scaler.scale_.tolist(),
            "coef": model.coef_.tolist(), "intercept": model.intercept_.tolist(), "C": C, "fit": fit,
            "score": "log P(known_pulsar) - log(P(rfi) + P(noise))"}


def stored_column(path: Path, column: str) -> dict:
    with open(path, newline="") as f:
        return {row["plot_id"]: float(row[column]) for row in csv.DictReader(f)}


class Scorer:
    def __init__(self, fval: dict, ftrain: dict):
        self.session = onnxruntime.InferenceSession(str(MODEL_DIR / "cnn_e2.onnx"), providers=["CPUExecutionProvider"])
        self.stacker = json.loads((MODEL_DIR / "stacker.json").read_text())
        self.fval, self.ftrain = fval, ftrain

    def __call__(self, items):
        tensors = np.concatenate([cnn_input(f, t) for f, t, _ in items])
        logits = np.concatenate([self.session.run(["logits"], {"image": tensors[i:i + 256]})[0] for i in range(0, len(tensors), 256)])
        cnn = pulsar_log_odds(logits.astype(np.float64))
        out = {k: np.zeros(len(items)) for k in BENCH_SCORERS}
        for i, (f, t, tel) in enumerate(items):
            feats = image_features(f, t)
            img = [feats[k] for k in IMAGE_FEATURES]
            sv = survey_indicator(tel)
            out["hybrid"][i] = stacker_score(self.stacker, np.array([cnn[i], *img, sv]))
            out["cnn"][i] = cnn[i]
            out["duty_area32"][i] = -feats["duty_area32"]
            out["duty_native"][i] = -feats["duty_native"]
            out["features_val"][i] = stacker_score(self.fval, np.array([*img, sv]))
            out["features_train"][i] = stacker_score(self.ftrain, np.array(img))
        return out


def decision(a2: dict, p1: dict, p2: dict) -> dict:
    w_ok = {s: a2[s]["contrasts"]["hybrid_E2 - features_val"]["W"]["low"] > 0 for s in PRIMARY}
    sens = {s: (p1[f"{s}_noise"]["scorers"]["hybrid"]["snr90"]["w0.05"], p1[f"{s}_noise"]["scorers"]["features_val"]["snr90"]["w0.05"]) for s in SURVEYS}
    sens_ok = {s: (h is not None and (f is None or h <= f + 0.5)) for s, (h, f) in sens.items()}
    art = {f"{e}_{s}": (p2[e]["surveys"][s]["hybrid"]["frac_over_10"], p2[e]["surveys"][s]["features_val"]["frac_over_10"]) for e in ("phase_roll", "freq_reverse") for s in SURVEYS}
    art_ok = {k: h <= f + 0.05 for k, (h, f) in art.items()}
    established = any(w_ok.values()) and all(sens_ok.values()) and all(art_ok.values())
    return {"criterion_1_within_shape_gain": {"pass": any(w_ok.values()), "by_survey": w_ok},
            "criterion_2_no_sensitivity_cost": {"pass": all(sens_ok.values()), "snr90_hybrid_vs_features_val": sens},
            "criterion_3_no_added_artifact_reliance": {"pass": all(art_ok.values()), "frac_over_10_hybrid_vs_features_val": art},
            "verdict": "established" if established else "not established"}


def fmt(e):
    return f"{e['value']:.3f} [{e['low']:.3f}, {e['high']:.3f}]" if "low" in e else f"{e['value']:.3f}"


def snr(v):
    return "> 35" if v is None else f"{v:.1f}"


def render(rep: dict) -> str:
    L = ["# EXP-014: features-only vs CNN vs hybrid_E2", "", f"Protocol `{rep['protocol']['path']}` (sha256 `{rep['protocol']['sha256'][:12]}…`). Exploratory.", "", "## Gates", ""]
    for k, v in rep["gates"].items():
        L.append(f"- {k}: max |diff| {v['max_abs_diff']:.2e} (tolerance {v['tolerance']}) -> {'pass' if v['passed'] else 'FAIL'}")
    d = rep["decision"]
    L += ["", f"## Decision: CNN value **{d['verdict']}**", "",
          f"- 1. Within-shape gain (A2, hybrid_E2 − features_val, W lower bound > 0): {d['criterion_1_within_shape_gain']['by_survey']}",
          f"- 2. No sensitivity cost (S/N₉₀ hybrid vs features_val): {d['criterion_2_no_sensitivity_cost']['snr90_hybrid_vs_features_val']} -> {'pass' if d['criterion_2_no_sensitivity_cost']['pass'] else 'fail'}",
          f"- 3. No added artifact reliance (fraction > 10 points, hybrid vs features_val): {d['criterion_3_no_added_artifact_reliance']['frac_over_10_hybrid_vs_features_val']} -> {'pass' if d['criterion_3_no_added_artifact_reliance']['pass'] else 'fail'}", ""]
    for part, title in (("A1", "Part A1: deployed pair's test fold (assignment 0, fold 0)"), ("A2", "Part A2: all folds (EXP-011 out-of-fold scores)")):
        L += [f"## {title}", ""]
        for pop in PRIMARY:
            res = rep[part][pop]
            L += [f"### {pop} ({res['sources']} sources, {res['negative_units']} negative units, {res['shape_matched_units']} shape-matched pulsar units)", "", "| Model | T | W | X | FPR@90 | one random | source PR-AUC |", "|---|---|---|---|---|---|---|"]
            for name, e in res["models"].items():
                L.append(f"| {name} | {fmt(e['T'])} | {fmt(e['W'])} | {fmt(e['X'])} | {e['fpr_at_90']:.3f} | {e['one_random']:.3f} | {e['source_pr_auc']:.3f} |")
            L += ["", "| Contrast | T | W | X |", "|---|---|---|---|"]
            for name, c in res["contrasts"].items():
                L.append(f"| {name} | " + " | ".join(f"{c[s]['value']:+.3f} [{c[s]['low']:+.3f}, {c[s]['high']:+.3f}]" for s in ("T", "W", "X")) + " |")
            L.append("")
    L += ["## Part B: EXP-013 benchmark", "", "| Scorer | S/N₉₀ AO327 noise | S/N₉₀ GBNCC noise | A1 | A2 | A3 (fraction > 10: roll AO327 / roll GBNCC / reverse AO327 / reverse GBNCC) |", "|---|---|---|---|---|---|"]
    for name, a in rep["B"]["acceptance"].items():
        f10 = a["A3_invariance"]["frac_over_10"]
        L.append(f"| {name} | {snr(a['A1_sensitivity']['snr90_noise_w0.05']['ao327'])} | {snr(a['A1_sensitivity']['snr90_noise_w0.05']['gbncc'])} | {'pass' if a['A1_sensitivity']['pass'] else 'fail'} | {'pass' if a['A2_physics_ordering']['pass'] else 'fail'} | {'pass' if a['A3_invariance']['pass'] else 'fail'} ({' / '.join(f'{100 * f10[k]:.0f}%' for k in ('phase_roll_ao327', 'phase_roll_gbncc', 'freq_reverse_ao327', 'freq_reverse_gbncc'))}) |")
    L += ["", "| Scorer | broadband − bursty, S/N 12 (AO327 noise / GBNCC noise) | broadband − narrowband, S/N 12 (AO327 noise / GBNCC noise) |", "|---|---|---|"]
    for name in BENCH_SCORERS:
        p = lambda s, v: rep["B"]["injection"][f"{s}_noise"]["scorers"][name]["physics"][f"{v}_s12"]  # noqa: E731
        c = lambda e: f"{e['median']:+.2f} [{e['low']:+.2f}, {e['high']:+.2f}]"  # noqa: E731
        L.append(f"| {name} | {c(p('ao327', 'bursty'))} / {c(p('gbncc', 'bursty'))} | {c(p('ao327', 'narrowband'))} / {c(p('gbncc', 'narrowband'))} |")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name")
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--n-boot", type=int, default=N_BOOT)
    args = ap.parse_args(argv)
    state = code_state()
    print(f"commit {state['commit'][:10]}, uncommitted code: {state['dirty_code'] or 'none'}")
    if state["protected_changes"] or (state["dirty_code"] and not args.allow_dirty) or not args.name:
        print("Refusing: protected outputs changed, uncommitted code, or no --name.")
        return 1
    out_dir = OUTPUT_ROOT / args.name
    assert_under(out_dir, OUTPUT_ROOT)
    if out_dir.exists():
        print(f"Refusing to overwrite {out_dir}")
        return 1
    started = time.perf_counter()
    exp011 = load_script("run_exp011_feature_baselines")
    evaluation = load_script("evaluate_exp009")
    baselines = load_script("run_exp009_baselines")
    records = load_candidate_records(MANIFEST, CACHE)
    attach_identity(records, read_identity(IDENTITY))
    folds = json.loads(FOLDS.read_text())
    plot_ids = [r["plot_id"] for r in records]
    labels = np.array([CLASS_TO_INDEX[r["category"]] for r in records])
    uncertain = np.array([r["label_uncertain"] for r in records])
    sigma = np.array([r["sigma"] for r in records])
    fold0 = np.array(fold_vector(folds, 0, plot_ids))
    print("computing features", flush=True)
    features = exp011.compute_features(records, CACHE)
    image = features[:, [ALL_FEATURES.index(f) for f in IMAGE_FEATURES]]
    survey = np.array([[r["survey"] == "gbncc"] for r in records], dtype=float)

    # --- Gate: frozen features-only models reproduce EXP-011 ------------------------------
    train, val, test = baselines.within_splits(fold0, uncertain, 0)
    X_val = np.c_[image, survey]
    sc_v, m_v = exp011.fit_logistic(X_val[val], labels[val], baselines.balanced_weights(val, records, labels), 1.0)
    sc_t, m_t, C_t = exp011.tune_logistic(image, labels, records, train, val, baselines.balanced_weights)
    fval = frozen_linear(sc_v, m_v, [*IMAGE_FEATURES, "survey_gbncc"], 1.0, "assignment 0: validation fold 1, non-uncertain rows (EXP-011 features_val)")
    ftrain = frozen_linear(sc_t, m_t, list(IMAGE_FEATURES), C_t, "assignment 0: training folds 2-4, C chosen on fold 1 (EXP-011 LR_img)")
    stored_v, stored_t = stored_column(EXP011_ROWS, "features_val_a0"), stored_column(EXP011_ROWS, "LR_img_a0")
    got_v = np.array([stacker_score(fval, X_val[i]) for i in test])
    got_t = np.array([stacker_score(ftrain, image[i]) for i in test])
    gates = {
        "features_val vs EXP-011": {"max_abs_diff": float(np.max(np.abs(got_v - [stored_v[plot_ids[i]] for i in test]))), "tolerance": 1e-5},
        "features_train vs EXP-011": {"max_abs_diff": float(np.max(np.abs(got_t - [stored_t[plot_ids[i]] for i in test]))), "tolerance": 1e-5},
    }
    for g in gates.values():
        g["passed"] = g["max_abs_diff"] <= g["tolerance"]
    print(f"gates: {gates}", flush=True)
    if not all(g["passed"] for g in gates.values()):
        return 1

    # --- Part A1: deployed fold ----------------------------------------------------------------
    scorer = Scorer(fval, ftrain)
    f0 = np.where(fold0 == 0)[0]
    arrays = []
    for i in f0:
        payload = json.loads((CACHE / f"{plot_ids[i]}.json").read_text())
        arrays.append((np.asarray(payload["FvP"], float), np.asarray(payload["TvP"], float), payload["meta"]["telescope"]))
    s0 = scorer(arrays)
    a1_models = {}
    for name in BENCH_SCORERS:
        arr = np.full((1, len(records)), np.nan)
        arr[0, f0] = s0[name]
        a1_models[name] = arr
    pops = evaluation.populations(records)
    in_fold = fold0 == 0
    a1_contrasts = [("hybrid", "features_val"), ("cnn", "features_val"), ("hybrid", "features_train"), ("features_train", "features_val")]
    A1 = {}
    for pop in (*PRIMARY, *SECONDARY):
        pos, neg = pops[pop]
        A1[pop] = evaluate_population(records, (pos & in_fold, neg & in_fold), a1_models, a1_contrasts if pop in PRIMARY else [], n_boot=args.n_boot if pop in PRIMARY else 0, seed=SEED, sigma=sigma)
        print(f"A1 {pop} done", flush=True)

    # --- Part A2: all folds ------------------------------------------------------------------------
    with open(EXP011_ROWS, newline="") as f:
        rows = {r["plot_id"]: r for r in csv.DictReader(f)}
    a2_models = {}
    for name in ("features_val", "LR_img", "E2", "hybrid_E2", "duty_area32", "duty_native"):
        a2_models[name] = np.array([[float(rows[p][f"{name}_a{a}"]) for p in plot_ids] for a in ASSIGNMENTS])
    a2_contrasts = [("hybrid_E2", "features_val"), ("E2", "features_val"), ("hybrid_E2", "LR_img")]
    A2 = {}
    for pop in (*PRIMARY, *SECONDARY):
        A2[pop] = evaluate_population(records, pops[pop], a2_models, a2_contrasts if pop in PRIMARY else [], n_boot=args.n_boot if pop in PRIMARY else 0, seed=SEED, sigma=sigma)
        print(f"A2 {pop} done", flush=True)
    row_a2 = {s: row_level(records, a2_models, s) for s in SURVEYS}

    # --- Part B: EXP-013 benchmark -------------------------------------------------------------------
    population = [r for r, f in zip(records, fold0) if f == 0 and not r["label_uncertain"]]
    backgrounds = [r for r in population if r["category"] in ("noise", "rfi")]
    load = lambda r: (lambda p: (np.asarray(p["FvP"], float), np.asarray(p["TvP"], float), p["meta"]["telescope"]))(json.loads((CACHE / f"{r['plot_id']}.json").read_text()))  # noqa: E731
    bg_arrays = [load(r) for r in backgrounds]
    pop_arrays = [load(r) for r in population]
    p1, raw1 = run_injection(scorer, bg_arrays, np.array([r["survey"] for r in backgrounds]), np.array([r["category"] for r in backgrounds]), BENCH_SCORERS)
    p2, raw2 = run_invariance(scorer, pop_arrays, np.array([r["survey"] for r in population]), np.array([r["category"] for r in population]), BENCH_SCORERS)
    # Gate: hybrid/cnn/duty reproduce EXP-013 exactly.
    worst = 0.0
    index_bg = {r["plot_id"]: i for i, r in enumerate(backgrounds)}
    with open(EXP013_ROWS / "part_one.csv", newline="") as f:
        for row in csv.DictReader(f):
            i = index_bg[row["plot_id"]]
            for name in EXP013_SCORERS:
                worst = max(worst, abs(float(row[name]) - raw1[row["condition"]][name][i]))
    index_pop = {r["plot_id"]: i for i, r in enumerate(population)}
    with open(EXP013_ROWS / "part_two.csv", newline="") as f:
        for row in csv.DictReader(f):
            idx, edited = raw2[row["edit"]]
            k = idx.index(index_pop[row["plot_id"]])
            for name in EXP013_SCORERS:
                worst = max(worst, abs(float(row[f"{name}_after"]) - edited[name][k]))
    gates["benchmark vs EXP-013 stored scores"] = {"max_abs_diff": worst, "tolerance": 1e-5, "passed": worst <= 1e-5}
    print(f"benchmark reproduction max |diff| {worst:.2e}", flush=True)
    if worst > 1e-5:
        return 1
    acc = acceptance(p1, p2, BENCH_SCORERS)
    rep = {"experiment": "EXP-014", "protocol": {"path": str(PROTOCOL.relative_to(REPO_ROOT)), "sha256": sha256_file(PROTOCOL)},
           "status": "exploratory; rows reused from EXP-009..013", "gates": gates, "frozen_models": {"features_val": fval, "features_train": ftrain},
           "A1": A1, "A2": A2, "A2_row_level": row_a2, "B": {"injection": p1, "invariance": p2, "acceptance": acc}, "decision": decision(A2, p1, p2)}
    meta = {"code": state, "seed": SEED, "n_boot": args.n_boot, "python": platform.python_version(), "onnxruntime": onnxruntime.__version__, "seconds": time.perf_counter() - started}
    gi = OUTPUT_ROOT / ".gitignore"
    if not gi.exists():
        write_exclusive(gi, "# Per-candidate rows are PSC-derived; keep them local (DATA_USE.md).\n*/rows/\n")
    rows_out = ["plot_id,fold,assignment0_" + ",".join(BENCH_SCORERS)] + [",".join([plot_ids[i], "0", *[f"{s0[n][k]:.6f}" for n in BENCH_SCORERS]]) for k, i in enumerate(f0)]
    write_exclusive(out_dir / "rows" / "fold0_scores.csv", "\n".join(rows_out) + "\n")
    write_exclusive(out_dir / "report.json", json.dumps(rep, indent=2, sort_keys=True, default=_json_default) + "\n")
    write_exclusive(out_dir / "report.md", render(rep))
    write_exclusive(out_dir / "metadata.json", json.dumps(meta, indent=2, sort_keys=True, default=_json_default) + "\n")
    print(render(rep))
    print(f"Wrote {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
