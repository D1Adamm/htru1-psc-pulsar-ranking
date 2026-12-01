#!/usr/bin/env python3
"""Freeze the four EXP-012 candidate models (record: experiments/exp012_frozen_candidates.md).

For each candidate and each of its 15 training instances (assignments 0-2 x folds 0-4):

* copy the CNN checkpoint byte-for-byte (``cnn.pt``),
* refit the stacker / logistic regression exactly as EXP-015 did, from the same stored
  inputs, and write its parameters as JSON (``stacker.json``),
* write the definition and provenance (``config.json``).

Then verify, from the frozen files alone and the raw cached PSC arrays, that every
instance reproduces EXP-015's scores on its own test fold, that hybrid_E2 / a0_f0 equals
the deployed extension stacker and ONNX model, and that the frozen primary instances
reproduce the published EXP-015 point estimates.

Parameter files go to ``outputs/exp012/frozen/artifacts/`` (git-ignored: they are fitted
on PSC data, see DATA_USE.md). ``manifest.json`` (hashes, provenance) and
``verification.{json,md}`` are aggregate and committed. Refuses to overwrite anything and
refuses to run from uncommitted code. Trains nothing new.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import stat
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012.frozen import CANDIDATES, CLASS_ORDER, FROZEN_ROOT, INSTANCES, PRIMARY_INSTANCE, FrozenCandidate, code_hashes, feature_names, sha256_file
from src.exp015.train import CONFIGS

TOLERANCE = 1e-4  # stored CNN logits have 6 decimals; frozen scores recompute them from the checkpoint
EXTENSION = REPO_ROOT / "extension" / "models" / "hybrid_e2"


def load_script(name):
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def stacker_json(name, scaler, model, feature_cols, fit_info):
    assert list(model.classes_) == [0, 1, 2]
    return {
        "candidate": name,
        "features": feature_cols,
        "classes": list(CLASS_ORDER),
        "scaler_mean": scaler.mean_.tolist(),
        "scaler_scale": scaler.scale_.tolist(),
        "coef": model.coef_.tolist(),
        "intercept": model.intercept_.tolist(),
        **fit_info,
        "score": "log P(known_pulsar) - log(P(rfi) + P(noise)) of softmax(coef @ ((x - mean) / scale) + intercept)",
        "note": "Experimental priority score; not calibrated; not a probability.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--allow-dirty", action="store_true", help="development only; the record must come from a clean run")
    args = parser.parse_args(argv)

    r15 = load_script("run_exp015")
    exp011, baselines = load_script("run_exp011_feature_baselines"), load_script("run_exp009_baselines")
    state = r15.code_state(args.allow_dirty)
    if (FROZEN_ROOT / "manifest.json").exists() or (FROZEN_ROOT / "artifacts").exists():
        raise SystemExit(f"refusing to overwrite {FROZEN_ROOT}")
    ctx = r15.Ctx()
    n = len(ctx.records)
    survey_name = list(ctx.survey)
    surv = r15.survey_col(ctx)
    cached = {s: r15.features_matrix(ctx, s) for s in ("v1", "v2")}
    tb = np.load(r15.CACHE / "trackB_predictions.npz")

    print("loading raw arrays and recomputing features from the frozen code", flush=True)
    loaded = ctx.arrays(range(n))
    arrays = [(f, t) for f, t, _ in loaded]
    telescopes = [tel for _, _, tel in loaded]
    from src.exp012.frozen import feature_vector

    raw = {s: np.array([feature_vector(f, t, s) for f, t in arrays]) for s in ("v1", "v2")}
    feature_check = {s: float(np.nanmax(np.abs(raw[s] - cached[s]))) for s in raw}
    print(f"features recomputed vs EXP-015 cache: {feature_check}", flush=True)

    art = FROZEN_ROOT / "artifacts"
    manifest = {
        "experiment": "EXP-012 frozen candidates",
        "frozen_on": "2026-12-01",
        "code": state,
        "code_sha256": code_hashes(),
        "environment": {"python": platform.python_version(), "numpy": np.__version__, **{m: __import__(m).__version__ for m in ("torch", "sklearn", "onnxruntime")}},
        "data": {
            "manifest": str(r15.MANIFEST.relative_to(REPO_ROOT)), "manifest_sha256": sha256_file(r15.MANIFEST),
            "identity_sha256": sha256_file(r15.IDENTITY), "folds_sha256": sha256_file(r15.FOLDS),
        },
        "primary_instance": PRIMARY_INSTANCE,
        "instance_meaning": "a<assignment>_f<fold>: EXP-009 assignment, test fold k, validation fold k+1, training = the other three folds",
        "candidates": {},
    }
    verification = {"tolerance": TOLERANCE, "feature_recompute_max_abs": feature_check, "instances": {}}
    reference_test = {}  # name -> (3, n) runner-equivalent test scores
    frozen_test = {}

    for name, d in CANDIDATES.items():
        manifest["candidates"][name] = {**d, "feature_set": d["features"], "feature_names": feature_names(d["features"]), "instances": {}}
        ref = np.full((3, n), np.nan)
        frz = np.full((3, n), np.nan)
        if d["cnn"] is not None:
            val, test = r15.cnn_scores(ctx, d["cnn"], r15.ASSIGNMENTS)
        for inst in INSTANCES:
            a, k = int(inst[1]), int(inst[4])
            fold = ctx.fold[a]
            vk, tk = np.where(fold == (k + 1) % 5)[0], np.where(fold == k)[0]
            out = art / name / inst
            out.mkdir(parents=True)
            config = {"candidate": name, "instance": inst, "assignment": a, "test_fold": k, "validation_fold": (k + 1) % 5,
                      "feature_set": d["features"], "feature_names": feature_names(d["features"]),
                      "survey_indicator": {"ao327": 0.0, "gbncc": 1.0} if d["survey"] else None}
            if d["cnn"] is not None:
                src_dir = r15.run_dir(d["cnn"], a, k)
                shutil.copyfile(src_dir / "best.pt", out / "cnn.pt")
                meta = json.loads((src_dir / "metadata.json").read_text())
                cfg = CONFIGS[d["cnn"]]
                config["cnn"] = {"config": d["cnn"], "spec": cfg["spec"], "arch": cfg["arch"], "augmentation": cfg["aug"],
                                 "source_checkpoint": str((src_dir / "best.pt").relative_to(REPO_ROOT)), "source_sha256": sha256_file(src_dir / "best.pt"),
                                 "training": {key: meta.get(key) for key in ("run_id", "model_seed", "seed", "best_epoch", "best_val_accuracy", "commit", "trained_at_commit", "torch", "threads", "parameters") if key in meta}}
                cnn = np.zeros(n)
                cnn[vk], cnn[tk] = val[a, vk], test[a, tk]
                X = np.c_[cnn, cached[d["features"]], surv]
                fit = vk[~ctx.uncertain[vk]]
                sc, m = exp011.fit_logistic(X[fit], ctx.labels[fit], baselines.balanced_weights(fit, ctx.records, ctx.labels), 1.0)
                cols = ["cnn_pulsar_log_odds", *feature_names(d["features"]), "survey_gbncc"]
                info = {"C": 1.0, "fit_rows": int(len(fit)), "fit_on": f"validation fold {(k + 1) % 5} of assignment {a}, label-uncertain rows excluded, unit-balanced class weights",
                        "cnn_input_to_stacker": "stored validation-fold logits (scores.csv, 6 decimals), as in EXP-011/015"}
            else:
                train, valr, _ = baselines.within_splits(fold, ctx.uncertain, k)
                X = cached[d["features"]]
                sc, m, C = exp011.tune_logistic(X, ctx.labels, ctx.records, train, valr, baselines.balanced_weights)
                cols = feature_names(d["features"])
                info = {"C": float(C), "C_grid": list(map(float, exp011.C_GRID)), "fit_rows": int(len(train)),
                        "fit_on": f"training folds of assignment {a} / test fold {k}; C chosen by weighted log-loss on validation fold {(k + 1) % 5}; label-uncertain rows excluded"}
            ref[a, tk] = exp011.logistic_scores(sc, m, X[tk])
            (out / "stacker.json").write_text(json.dumps(stacker_json(name, sc, m, cols, info), indent=2) + "\n")
            (out / "config.json").write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")
            files = {p.name: sha256_file(p) for p in sorted(out.iterdir())}
            for p in out.iterdir():
                os.chmod(p, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            manifest["candidates"][name]["instances"][inst] = {"files": files}
            print(f"froze {name}/{inst}", flush=True)
        reference_test[name], frozen_test[name] = ref, frz

    write = lambda path, text: open(path, "x").write(text)  # noqa: E731
    write(FROZEN_ROOT / "manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (FROZEN_ROOT / ".gitignore").exists() or write(FROZEN_ROOT / ".gitignore", "# Fitted on PSC data: keep local (DATA_USE.md).\nartifacts/\n")

    # --- verification from the frozen files alone -------------------------------------------------------
    for name in CANDIDATES:
        for inst in INSTANCES:
            a, k = int(inst[1]), int(inst[4])
            tk = np.where(ctx.fold[a] == k)[0]
            cand = FrozenCandidate(name, inst)
            s = cand.score([arrays[i] for i in tk], [survey_name[i] for i in tk])["pulsar_log_odds"]
            frozen_test[name][a, tk] = s
            diff = float(np.max(np.abs(s - reference_test[name][a, tk])))
            verification["instances"][f"{name}/{inst}"] = {"rows": int(len(tk)), "max_abs_vs_exp015": diff, "pass": diff <= TOLERANCE}
        print(f"verified {name}", flush=True)

    # stored EXP-015/EXP-011 test scores
    stored = {"LR_v2": tb["LR_v2_test"]}
    import csv

    with open(r15.EXP011_ROWS, newline="") as f:
        rows = {r["plot_id"]: [float(r[f"hybrid_E2_a{a}"]) for a in r15.ASSIGNMENTS] for r in csv.DictReader(f)}
    stored["hybrid_E2"] = np.array([[rows[p][a] for p in ctx.plot_ids] for a in r15.ASSIGNMENTS])
    verification["vs_stored_scores"] = {nm: float(np.nanmax(np.abs(frozen_test[nm] - st))) for nm, st in stored.items()}

    # deployed hybrid_E2 artifacts
    ext = json.loads((EXTENSION / "stacker.json").read_text())
    ours = json.loads((art / "hybrid_E2" / PRIMARY_INSTANCE / "stacker.json").read_text())
    verification["hybrid_E2_a0_f0_vs_extension_stacker_max_abs"] = float(max(np.max(np.abs(np.array(ours[key]) - np.array(ext[key]))) for key in ("scaler_mean", "scaler_scale", "coef", "intercept")))
    import onnxruntime as ort

    from src.hybrid_e2 import score_payload

    session = ort.InferenceSession(str(EXTENSION / "cnn_e2.onnx"), providers=["CPUExecutionProvider"])
    deployed = np.array([score_payload({"FvP": f, "TvP": t, "meta": {"telescope": tel}}, session, ext)["score"] for (f, t), tel in zip(arrays, telescopes)])
    frozen_primary = FrozenCandidate("hybrid_E2").score(arrays, survey_name)["pulsar_log_odds"]
    gbt_not_gbncc = sum(1 for tel, s in zip(telescopes, survey_name) if (tel == "GBT") != (s == "gbncc"))
    verification["hybrid_E2_a0_f0_vs_deployed_onnx"] = {"rows": n, "max_abs": float(np.max(np.abs(deployed - frozen_primary))), "telescope_survey_mismatches": gbt_not_gbncc}
    verification["extension_model_sha256"] = {p.name: sha256_file(p) for p in sorted(EXTENSION.iterdir()) if p.is_file()}

    # published EXP-015 point estimates, recomputed from the frozen scores
    thorough = json.loads((r15.OUT / "thorough" / "report.json").read_text())["final_test"]
    exp015_name = {"hybrid_E2": "hybrid_base_v1", "hybrid_robust_pcnn64_v1": "hybrid_robust_pcnn64_v1", "hybrid_area_rownorm_v1": "hybrid_area_rownorm_v1", "LR_v2": "LR_v2"}
    from src.benchmark.source_eval import evaluate_population

    points = {}
    for pop in r15.PRIMARY:
        res = evaluate_population(ctx.records, ctx.pops[pop], frozen_test, [], n_boot=0, seed=r15.SEED, sigma=ctx.sigma)
        for nm in CANDIDATES:
            for stat_name in ("T", "W", "X"):
                published = thorough[pop]["models"][exp015_name[nm]][stat_name]["value"]
                points[f"{pop} | {nm} | {stat_name}"] = {"frozen": res["models"][nm][stat_name]["value"], "published": published,
                                                          "abs_diff": abs(res["models"][nm][stat_name]["value"] - published)}
    verification["exp015_point_estimates"] = points
    ok = (all(v["pass"] for v in verification["instances"].values())
          and all(v <= TOLERANCE for v in verification["vs_stored_scores"].values())
          and verification["hybrid_E2_a0_f0_vs_extension_stacker_max_abs"] <= 1e-12
          and verification["hybrid_E2_a0_f0_vs_deployed_onnx"]["max_abs"] <= TOLERANCE
          and max(feature_check.values()) == 0.0
          and max(v["abs_diff"] for v in points.values()) <= 1e-6)
    verification["all_pass"] = ok
    write(FROZEN_ROOT / "verification.json", json.dumps(verification, indent=2, sort_keys=True) + "\n")

    worst = max(v["max_abs_vs_exp015"] for v in verification["instances"].values())
    L = ["# EXP-012 frozen candidates: verification", "", f"Code commit `{state['commit']}`. All checks pass: **{ok}**.", "",
         "| Check | Result |", "|---|---|",
         f"| Features recomputed from raw arrays vs EXP-015 cache (max abs) | v1 {feature_check['v1']:.1e}, v2 {feature_check['v2']:.1e} |",
         f"| 60 frozen instances vs EXP-015 test-fold scores (worst max abs) | {worst:.1e} (tolerance {TOLERANCE:.0e}) |",
         *[f"| {nm} frozen vs stored test scores (max abs) | {v:.1e} |" for nm, v in verification["vs_stored_scores"].items()],
         f"| hybrid_E2 a0_f0 stacker vs extension `stacker.json` (max abs) | {verification['hybrid_E2_a0_f0_vs_extension_stacker_max_abs']:.1e} |",
         f"| hybrid_E2 a0_f0 (PyTorch) vs deployed ONNX scorer, {n} payloads (max abs) | {verification['hybrid_E2_a0_f0_vs_deployed_onnx']['max_abs']:.1e} |",
         f"| Published EXP-015 test T/W/X recomputed from frozen scores (max abs) | {max(v['abs_diff'] for v in points.values()):.1e} |", "",
         "| Candidate | Survey | T frozen | T published |", "|---|---|---|---|"]
    for key, v in points.items():
        pop, nm, st = key.split(" | ")
        if st == "T":
            L.append(f"| {nm} | {pop} | {v['frozen']:.4f} | {v['published']:.4f} |")
    write(FROZEN_ROOT / "verification.md", "\n".join(L) + "\n")
    print("\n".join(L))
    if not ok:
        raise SystemExit("verification failed")


if __name__ == "__main__":
    main()
