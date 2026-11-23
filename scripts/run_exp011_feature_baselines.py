#!/usr/bin/env python3
"""EXP-011: physical-feature baselines against the EXP-009 CNNs, on the same folds.

Follows ``experiments/exp011_feature_baselines_protocol.md``. Trains no CNN.

  1. Computes the seven image features and three (confounded) DM features per row.
  2. Fits standalone logistic regression and random forests per EXP-009 fold, and
     validation-fit hybrids (CNN log-odds + features) against a features-only twin.
  3. Scores everything per source next to the stored CNN scores, duty statistics and
     metadata forests, with paired bootstrap contrasts.
  4. Picks the extension v0 scorer by the pre-specified rule and freezes it.

Reads EXP-009 runs and baselines; never writes them. Writes only
``outputs/exp011/<name>/``, refusing to overwrite. Per-candidate rows go to
``rows/``, which is git-ignored (see DATA_USE.md).
"""

from __future__ import annotations

import argparse
import collections
import csv
import io
import json
import platform
import subprocess
import sys
import time
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, log_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_folds import (
    assert_under,
    attach_identity,
    fold_vector,
    load_candidate_records,
    load_folds,
    read_identity,
    sha256_file,
    write_exclusive,
)
from src.datasets.psc_preprocessing import arrays_to_tensor
from src.geometry_audit import build_shape_population, paired_shape_bootstrap, point_statistics
from src.models.three_class_head import CLASS_TO_INDEX
from src.psc_metrics import duty_cycle
from src.psc_features import ALL_FEATURES, DM_FEATURES, FEATURE_VERSION, IMAGE_FEATURES, candidate_features
from src.psc_source_metrics import (
    build_population,
    combined_interval,
    endpoints,
    one_detection_random_auc,
    one_detection_strongest_auc,
    paired_bootstrap,
    paired_difference,
)

DEFAULT_MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
DEFAULT_CACHE = REPO_ROOT / "data" / "psc" / "raw"
DEFAULT_IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
DEFAULT_FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
PROTOCOL = REPO_ROOT / "experiments" / "exp011_feature_baselines_protocol.md"
OUTPUT_ROOT = REPO_ROOT / "outputs" / "exp011"

ASSIGNMENTS = [0, 1, 2]
C_GRID = (0.01, 0.1, 1.0, 10.0, 100.0)
N_BOOT = 2000
SEED = 11011
LEVEL = 0.95
CNN_ARMS = ("E1", "E2", "E3", "C1")
HYBRID_ARMS = ("E1", "E2")
FORESTS = ("period_dm", "all_metadata", "geometry_acquisition")
PRIMARY = ("AO327 RFI", "GBNCC RFI")
SECONDARY = (
    "AO327 all negatives",
    "GBNCC all negatives",
    "AO327 noise (provisional)",
    "GBNCC noise (provisional)",
    "GBNCC RFI, fundamental",
)
CONTRASTS = (
    ("E1", "LR_img"),
    ("E2", "LR_img"),
    ("E1", "RF_img"),
    ("E2", "RF_img"),
    ("LR_img", "duty_area32"),
    ("RF_img", "duty_area32"),
    ("hybrid_E1", "features_val"),
    ("hybrid_E2", "features_val"),
    ("LR_img_dm", "LR_img"),
    ("RF_img_dm", "RF_img"),
)
SIMPLICITY = ("duty_area32", "LR_img", "RF_img", "E2", "E1", "hybrid_E2", "hybrid_E1")
V0_MARGIN = 0.02
EXP009_T = {  # EXP-009 full report, typical AUC
    ("AO327 RFI", "E1"): 0.979,
    ("GBNCC RFI", "E1"): 0.881,
    ("AO327 RFI", "duty_bilinear32"): 0.969,
    ("GBNCC RFI", "duty_bilinear32"): 0.791,
    ("AO327 RFI", "period_dm"): 0.991,
    ("GBNCC RFI", "period_dm"): 0.994,
}
EXP010_T = {("GBNCC RFI", "duty_area32"): 0.884, ("AO327 RFI", "duty_area32"): 0.978}
TOLERANCE = 0.0005


def load_script(name: str):
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def code_state() -> dict:
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    status = subprocess.run(["git", "status", "--porcelain"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    return {
        "commit": commit,
        "dirty_code": [s for s in status if s[3:].startswith(("src/", "scripts/", "experiments/exp011"))],
        "protected_changes": [s for s in status if s[3:].startswith(("outputs/exp009/", "outputs/exp010/"))],
    }


# --- Features and fitting ------------------------------------------------------


def compute_features(records: list[dict], cache_dir: Path) -> np.ndarray:
    rows = []
    for rec in records:
        with open(cache_dir / f"{rec['plot_id']}.json") as f:
            features = candidate_features(json.load(f))
        rows.append([features[name] for name in ALL_FEATURES])
    return np.array(rows)


def pulsar_log_odds_from_log_proba(log_proba: np.ndarray) -> np.ndarray:
    pulsar = CLASS_TO_INDEX["known_pulsar"]
    others = [i for i in range(log_proba.shape[1]) if i != pulsar]
    return log_proba[:, pulsar] - np.logaddexp(log_proba[:, others[0]], log_proba[:, others[1]])


def fit_logistic(X, labels, weights, C):
    scaler = StandardScaler().fit(X)
    model = LogisticRegression(C=C, max_iter=5000).fit(scaler.transform(X), labels, sample_weight=weights)
    return scaler, model


def logistic_scores(scaler, model, X) -> np.ndarray:
    return pulsar_log_odds_from_log_proba(model.predict_log_proba(scaler.transform(X)))


def tune_logistic(X, labels, records, train, val, balanced_weights):
    """Choose C by weighted validation log-loss, then return the training-row fit."""
    train_w = balanced_weights(train, records, labels)
    val_w = balanced_weights(val, records, labels)
    best = None
    for C in C_GRID:
        scaler, model = fit_logistic(X[train], labels[train], train_w, C)
        loss = log_loss(labels[val], model.predict_proba(scaler.transform(X[val])), labels=[0, 1, 2], sample_weight=val_w)
        if best is None or loss < best[0] - 1e-12:
            best = (loss, C, scaler, model)
    return best[2], best[3], best[1]


def fold_models(features, labels, records, fold_sets, uncertain, baselines) -> tuple[dict, dict]:
    """Per-fold LR and RF on the image and image + DM feature sets."""
    n = len(records)
    blocks = {"img": [ALL_FEATURES.index(f) for f in IMAGE_FEATURES], "img_dm": list(range(len(ALL_FEATURES)))}
    scores = {f"{m}_{b}": np.full((len(ASSIGNMENTS), n), np.nan) for m in ("LR", "RF") for b in blocks}
    chosen: dict[str, list] = collections.defaultdict(list)
    for position, fold in enumerate(fold_sets):
        for k in range(5):
            train, val, test = baselines.within_splits(fold, uncertain, k)
            for block, columns in blocks.items():
                X = features[:, columns]
                scaler, model, C = tune_logistic(X, labels, records, train, val, baselines.balanced_weights)
                scores[f"LR_{block}"][position, test] = logistic_scores(scaler, model, X[test])
                chosen[f"LR_{block}"].append(C)
                forest, leaf = baselines.fit_forest(X, labels, records, train, val)
                scores[f"RF_{block}"][position, test] = forest.predict_proba(X[test])[:, CLASS_TO_INDEX["known_pulsar"]]
                chosen[f"RF_{block}"].append(leaf)
        print(f"fold models: assignment {ASSIGNMENTS[position]} done", flush=True)
    return scores, dict(chosen)


def hybrid_models(features, labels, records, runs, uncertain, baselines) -> dict:
    """Validation-fit LR on [CNN log-odds, image features, survey] and its features-only twin."""
    n = len(records)
    index = {r["plot_id"]: i for i, r in enumerate(records)}
    image = features[:, [ALL_FEATURES.index(f) for f in IMAGE_FEATURES]]
    survey = np.array([[r["survey"] == "gbncc"] for r in records], dtype=float)
    scores = {name: np.full((len(ASSIGNMENTS), n), np.nan) for name in (*[f"hybrid_{a}" for a in HYBRID_ARMS], "features_val")}
    twin_val: dict[tuple, tuple] = {}
    for run_id, run in sorted(runs.items()):
        meta = run["metadata"]
        if meta["arm"] not in HYBRID_ARMS:
            continue
        position = ASSIGNMENTS.index(meta["assignment"])
        val = np.array(sorted(index[p] for p in run["val"]))
        test = np.array(sorted(index[p] for p in run["test"]))
        fit = val[~uncertain[val]]
        weights = baselines.balanced_weights(fit, records, labels)
        cnn = np.zeros((n, 1))
        cnn[val, 0] = [run["val"][records[i]["plot_id"]] for i in val]
        cnn[test, 0] = [run["test"][records[i]["plot_id"]] for i in test]
        X = np.c_[cnn, image, survey]
        scaler, model = fit_logistic(X[fit], labels[fit], weights, 1.0)
        scores[f"hybrid_{meta['arm']}"][position, test] = logistic_scores(scaler, model, X[test])
        key = (meta["assignment"], meta["fold"])
        if key in twin_val:
            if not np.array_equal(twin_val[key][0], val):
                raise RuntimeError(f"{run_id}: validation rows differ between arms")
            continue
        twin_val[key] = (val, test)
        X_twin = np.c_[image, survey]
        scaler, model = fit_logistic(X_twin[fit], labels[fit], weights, 1.0)
        scores["features_val"][position, test] = logistic_scores(scaler, model, X_twin[test])
    return scores


# --- Evaluation -----------------------------------------------------------------


def interval_entry(point: float, draws: np.ndarray, by_assignment) -> dict:
    keep = ~np.isnan(draws)
    low, high = combined_interval(point, draws[keep], list(by_assignment), LEVEL)
    return {"value": float(point), "low": low, "high": high}


def source_pr_auc(score_sets: np.ndarray, population) -> float:
    negatives = population.negative_rows
    values = []
    for s in score_sets:
        medians = np.array([np.median(s[rows]) for rows in population.sources])
        y = np.r_[np.ones(len(medians)), np.zeros(len(negatives))]
        values.append(average_precision_score(y, np.r_[medians, s[negatives]]))
    return float(np.mean(values))


def evaluate_population(records, masks, models, sigma, n_boot, primary: bool) -> dict:
    positive, negative = masks
    population = build_population(records, positive, negative)
    rng = np.random.default_rng(SEED)
    table = {}
    for name, score_sets in models.items():
        e = endpoints(score_sets, population, rng)
        table[name] = {
            "T": {"value": e["typical_auc"], "by_assignment": e["typical_auc_by_assignment"]},
            "fpr_at_90": e["fpr_at_90"],
            "source_pr_auc": source_pr_auc(score_sets, population),
        }
        if primary:
            negatives = population.negative_rows
            table[name]["one_random"] = float(np.mean([one_detection_random_auc(s, population.sources, negatives, rng) for s in score_sets]))
            table[name]["one_strongest"] = float(np.mean([one_detection_strongest_auc(s, population.sources, negatives, sigma) for s in score_sets]))
    out = {"sources": len(population.sources), "negative_units": len(population.negatives), "models": table}
    if not primary:
        return out
    started = time.perf_counter()
    draws = paired_bootstrap(models, population, n_boot=n_boot, seed=SEED)
    shape_population = build_shape_population(records, positive, negative)
    shape_draws = paired_shape_bootstrap(models, shape_population, n_boot=n_boot, seed=SEED)
    for name, score_sets in models.items():
        entry = table[name]
        entry["T"].update(interval_entry(entry["T"]["value"], draws[name][:, 0], entry["T"]["by_assignment"]))
        w_by_assignment = point_statistics(score_sets, shape_population)[:, 1]
        entry["W"] = interval_entry(float(np.mean(w_by_assignment)), shape_draws[name][:, 1], w_by_assignment)
    contrasts = {}
    for a, b in CONTRASTS:
        contrasts[f"{a} - {b}"] = paired_difference(
            draws[a][:, 0], draws[b][:, 0], table[a]["T"]["by_assignment"], table[b]["T"]["by_assignment"], LEVEL
        )
        d = contrasts[f"{a} - {b}"]
        d["reading"] = "better" if d["low"] > 0 else "worse" if d["high"] < 0 else "no difference shown"
    out["contrasts"] = contrasts
    out["bootstrap_seconds"] = time.perf_counter() - started
    return out


def row_level_collapsed(records, models) -> dict:
    """Binary pulsar-vs-rest ROC-AUC and PR-AUC per survey, for EXP-001..003 comparability."""
    out = {}
    survey = np.array([r["survey"] for r in records])
    y = np.array([r["category"] == "known_pulsar" for r in records], dtype=int)
    for label, value in (("AO327", "ao327"), ("GBNCC", "gbncc")):
        rows = survey == value
        out[label] = {
            name: {
                "roc_auc": float(np.mean([roc_auc_score(y[rows], s[rows]) for s in score_sets])),
                "pr_auc": float(np.mean([average_precision_score(y[rows], s[rows]) for s in score_sets])),
            }
            for name, score_sets in models.items()
        }
    return out


def feature_summary(records, features) -> list[dict]:
    """Median of each feature by survey and class (aggregate only)."""
    out = []
    for survey in ("ao327", "gbncc"):
        for category in ("known_pulsar", "rfi", "noise"):
            rows = np.array([r["survey"] == survey and r["category"] == category for r in records])
            out.append({"survey": survey, "category": category, "rows": int(rows.sum()), **{f: float(np.median(features[rows, i])) for i, f in enumerate(ALL_FEATURES)}})
    return out


def choose_v0(results: dict) -> dict:
    t = {p: {m: results[p]["models"][m]["T"]["value"] for m in SIMPLICITY} for p in PRIMARY}
    best = {p: max(t[p].values()) for p in PRIMARY}
    eligible = [m for m in SIMPLICITY if all(t[p][m] >= best[p] - V0_MARGIN for p in PRIMARY)]
    return {"typical_auc": t, "best": best, "margin": V0_MARGIN, "within_margin": eligible, "chosen": eligible[0] if eligible else None}


def most_common_smallest(values: list) -> float:
    counts = collections.Counter(values)
    top = max(counts.values())
    return min(v for v, c in counts.items() if c == top)


def export_v0(choice: str, features, labels, records, uncertain, chosen, baselines) -> dict:
    """The frozen v0 scorer, refit on all non-uncertain rows. Contains no candidate data."""
    base = {"feature_version": FEATURE_VERSION, "scorer": choice, "protocol": str(PROTOCOL.relative_to(REPO_ROOT))}
    rows = np.where(~uncertain)[0]
    image_columns = [ALL_FEATURES.index(f) for f in IMAGE_FEATURES]
    if choice == "duty_area32":
        return {**base, "definition": "Negated share of the 32 area-resampled FvP phase bins above half maximum of the phase profile; higher is more pulsar-like.", "fit": None}
    if choice == "LR_img":
        C = most_common_smallest(chosen["LR_img"])
        scaler, model = fit_logistic(features[np.ix_(rows, image_columns)], labels[rows], baselines.balanced_weights(rows, records, labels), C)
        return {
            **base,
            "features": list(IMAGE_FEATURES),
            "C": C,
            "classes": ["known_pulsar", "rfi", "noise"],
            "scaler_mean": scaler.mean_.tolist(),
            "scaler_scale": scaler.scale_.tolist(),
            "coef": model.coef_.tolist(),
            "intercept": model.intercept_.tolist(),
            "score": "log P(known_pulsar) - log(P(rfi) + P(noise)), from softmax(coef @ ((x - mean) / scale) + intercept)",
            "training_rows": int(len(rows)),
        }
    if choice == "RF_img":
        from sklearn.ensemble import RandomForestClassifier

        leaf = most_common_smallest(chosen["RF_img"])
        forest = RandomForestClassifier(300, min_samples_leaf=leaf, random_state=0, n_jobs=-1)
        forest.fit(features[np.ix_(rows, image_columns)], labels[rows], sample_weight=baselines.balanced_weights(rows, records, labels))
        trees = [
            {k: getattr(e.tree_, k).tolist() for k in ("children_left", "children_right", "feature", "threshold")}
            | {"value": e.tree_.value[:, 0, :].tolist()}
            for e in forest.estimators_
        ]
        return {**base, "features": list(IMAGE_FEATURES), "min_samples_leaf": leaf, "classes": ["known_pulsar", "rfi", "noise"], "trees": trees, "score": "mean over trees of normalized leaf value for known_pulsar"}
    return {**base, "note": "CNN-based scorer chosen; export (e.g. ONNX) is left to the extension work."}


# --- Report ---------------------------------------------------------------------


def fmt(entry: dict) -> str:
    return f"{entry['value']:.3f} [{entry['low']:.3f}, {entry['high']:.3f}]"


def render_report(report: dict) -> str:
    lines = ["# EXP-011: physical-feature baselines vs the CNN", "", f"Protocol `{report['protocol']['path']}` (sha256 `{report['protocol']['sha256'][:12]}…`). Exploratory: rows reused from EXP-009/010.", "", "## Checks", ""]
    for name, check in report["checks"].items():
        lines.append(f"- {name}: {check['got']:.4f} vs {check['expected']:.3f} -> {'pass' if check['passed'] else 'FAIL'}")
    for label in PRIMARY:
        res = report["populations"][label]
        lines += ["", f"## {label} ({res['sources']} sources, {res['negative_units']} negative units)", "", "| Scorer | T (typical AUC) | W (within shape) | FPR@90 | One random | One strongest | Source PR-AUC |", "|---|---|---|---|---|---|---|"]
        for name, e in res["models"].items():
            lines.append(f"| {name} | {fmt(e['T'])} | {fmt(e['W'])} | {e['fpr_at_90']:.3f} | {e['one_random']:.3f} | {e['one_strongest']:.3f} | {e['source_pr_auc']:.3f} |")
        lines += ["", "| Contrast (T) | Difference [95%] | Reading |", "|---|---|---|"]
        for name, d in res["contrasts"].items():
            lines.append(f"| {name} | {d['difference']:+.3f} [{d['low']:+.3f}, {d['high']:+.3f}] | {d['reading']} |")
    lines += ["", "## Other populations (T, FPR@90)", "", "| Scorer | " + " | ".join(SECONDARY) + " |", "|---|" + "---|" * len(SECONDARY)]
    for name in report["populations"][SECONDARY[0]]["models"]:
        cells = [f"{report['populations'][p]['models'][name]['T']['value']:.3f} / {report['populations'][p]['models'][name]['fpr_at_90']:.3f}" for p in SECONDARY]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += ["", "## Row-level pulsar vs rest (ROC-AUC / PR-AUC)", "", "| Scorer | AO327 | GBNCC |", "|---|---|---|"]
    for name, e in report["row_level_collapsed"]["AO327"].items():
        g = report["row_level_collapsed"]["GBNCC"][name]
        lines.append(f"| {name} | {e['roc_auc']:.3f} / {e['pr_auc']:.3f} | {g['roc_auc']:.3f} / {g['pr_auc']:.3f} |")
    v = report["v0"]
    lines += ["", "## Extension v0 scorer", "", f"- Best eligible T: AO327 {v['best']['AO327 RFI']:.3f}, GBNCC {v['best']['GBNCC RFI']:.3f}; margin {v['margin']}", f"- Within margin on both, in simplicity order: {', '.join(v['within_margin']) or 'none'}", f"- **Chosen: {v['chosen']}**", ""]
    if report.get("v0_coefficients"):
        lines += ["Standardized coefficients of the frozen LR (pulsar row minus mean of the other two classes):", "", "| Feature | Pulsar-vs-rest weight |", "|---|---|"]
        lines += [f"| {f} | {w:+.3f} |" for f, w in report["v0_coefficients"].items()]
        lines.append("")
    return "\n".join(lines)


def render_rows(records, features, models) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    names = sorted(models)
    writer.writerow(["plot_id", *ALL_FEATURES, *[f"{n}_a{a}" for n in names for a in ASSIGNMENTS]])
    for i, rec in enumerate(records):
        writer.writerow([rec["plot_id"], *[f"{x:.6f}" for x in features[i]], *[f"{models[n][a, i]:.6f}" for n in names for a in range(len(ASSIGNMENTS))]])
    return buffer.getvalue()


# --- Main -------------------------------------------------------------------------


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--n-boot", type=int, default=N_BOOT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--identity", type=Path, default=DEFAULT_IDENTITY)
    parser.add_argument("--folds", type=Path, default=DEFAULT_FOLDS)
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    state = code_state()
    print(f"commit {state['commit'][:10]}, uncommitted code: {state['dirty_code'] or 'none'}")
    if state["protected_changes"]:
        print(f"EXP-009/010 outputs differ from git: {state['protected_changes']}. Stopping.")
        return 1
    if state["dirty_code"] and not args.dry_run and not args.allow_dirty:
        print("Refusing to run from uncommitted code. Commit first, or pass --allow-dirty.")
        return 1
    if not args.dry_run:
        if not args.name:
            print("--name is required")
            return 1
        out_dir = OUTPUT_ROOT / args.name
        assert_under(out_dir, OUTPUT_ROOT)
        if out_dir.exists():
            print(f"Refusing to overwrite {out_dir}.")
            return 1

    folds = load_folds(args.folds)
    hashes = {"manifest": sha256_file(args.manifest), "identity": sha256_file(args.identity), "folds": sha256_file(args.folds)}
    if folds["identity_sha256"] != hashes["identity"] or folds["manifest_sha256"] != hashes["manifest"]:
        raise ValueError("folds were built from a different identity table or manifest")
    records = load_candidate_records(args.manifest, args.cache_dir)
    attach_identity(records, read_identity(args.identity))
    plot_ids = [r["plot_id"] for r in records]
    if plot_ids != folds["plot_ids"]:
        raise ValueError("fold file row order does not match the manifest")

    evaluation = load_script("evaluate_exp009")
    baselines = load_script("run_exp009_baselines")
    run_ids = [r for r in evaluation.expected_runs("full") if r.split("_")[0] in CNN_ARMS]
    runs, missing = evaluation.read_run_scores(run_ids, records, folds)
    print(f"{len(records)} rows; {len(runs)} within-survey EXP-009 runs, missing: {missing or 'none'}")
    if missing:
        return 1
    if args.dry_run:
        print("Dry run passed. Nothing was computed or written.")
        return 0

    started = time.perf_counter()
    labels = np.array([CLASS_TO_INDEX[r["category"]] for r in records])
    uncertain = np.array([r["label_uncertain"] for r in records])
    sigma = np.array([r["sigma"] for r in records])
    fold_sets = [np.array(fold_vector(folds, a, plot_ids)) for a in ASSIGNMENTS]
    features = compute_features(records, args.cache_dir)
    print(f"features computed in {time.perf_counter() - started:.0f}s", flush=True)

    fold_scores, chosen = fold_models(features, labels, records, fold_sets, uncertain, baselines)
    hybrids = hybrid_models(features, labels, records, runs, uncertain, baselines)

    # Duty statistics are negated so higher means more pulsar-like, as in EXP-009.
    tile = lambda column: np.tile(-features[:, ALL_FEATURES.index(column)], (len(ASSIGNMENTS), 1))  # noqa: E731
    duty_bilinear = []
    for rec in records:
        with open(args.cache_dir / f"{rec['plot_id']}.json") as f:
            payload = json.load(f)
        duty_bilinear.append(-duty_cycle(arrays_to_tensor(np.asarray(payload["FvP"], dtype=float), np.asarray(payload["TvP"], dtype=float))))

    models: dict[str, np.ndarray] = {
        "duty_area32": tile("duty_area32"),
        "duty_native": tile("duty_native"),
        "duty_bilinear32": np.tile(np.array(duty_bilinear), (len(ASSIGNMENTS), 1)),
        "LR_img": fold_scores["LR_img"],
        "RF_img": fold_scores["RF_img"],
        "LR_img_dm": fold_scores["LR_img_dm"],
        "RF_img_dm": fold_scores["RF_img_dm"],
        "features_val": hybrids["features_val"],
        "hybrid_E1": hybrids["hybrid_E1"],
        "hybrid_E2": hybrids["hybrid_E2"],
    }
    for arm in CNN_ARMS:
        models[arm] = evaluation.arm_scores(arm, runs, plot_ids, ASSIGNMENTS)
    forests = evaluation.baseline_scores(plot_ids, ASSIGNMENTS)
    for name in FORESTS:
        models[name] = forests[name]
    for name, score_sets in models.items():
        if np.isnan(score_sets).any():
            raise RuntimeError(f"{name} left rows unscored")

    pops = evaluation.populations(records)
    results = {}
    for label in (*PRIMARY, *SECONDARY):
        results[label] = evaluate_population(records, pops[label], models, sigma, args.n_boot, primary=label in PRIMARY)
        print(f"evaluated {label}", flush=True)

    checks = {}
    for (pop, name), expected in {**EXP009_T, **EXP010_T}.items():
        got = results[pop]["models"][name]["T"]["value"]
        checks[f"{pop} {name} T"] = {"expected": expected, "got": got, "passed": abs(got - expected) <= TOLERANCE}
    if not all(c["passed"] for c in checks.values()):
        print(f"Technical check failed: {checks}. Nothing is interpreted.")
        return 1

    v0 = choose_v0(results)
    v0_scorer = export_v0(v0["chosen"], features, labels, records, uncertain, chosen, baselines) if v0["chosen"] else None
    coefficients = None
    if v0_scorer and v0["chosen"] == "LR_img":
        coef = np.array(v0_scorer["coef"])
        coefficients = dict(zip(IMAGE_FEATURES, (coef[0] - coef[1:].mean(0)).tolist()))

    report = {
        "experiment": "EXP-011",
        "protocol": {"path": str(PROTOCOL.relative_to(REPO_ROOT)), "sha256": sha256_file(PROTOCOL)},
        "status": "exploratory; rows reused from EXP-009/010",
        "feature_version": FEATURE_VERSION,
        "checks": checks,
        "chosen_hyperparameters": {k: dict(collections.Counter(v)) for k, v in chosen.items()},
        "feature_summary": feature_summary(records, features),
        "populations": results,
        "row_level_collapsed": row_level_collapsed(records, models),
        "v0": v0,
        "v0_coefficients": coefficients,
    }
    metadata = {
        "code": state,
        "allow_dirty": bool(args.allow_dirty),
        "inputs_sha256": hashes,
        "runs": run_ids,
        "n_boot": args.n_boot,
        "seed": SEED,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "sklearn": sklearn.__version__,
        "seconds": time.perf_counter() - started,
    }
    out_dir = OUTPUT_ROOT / args.name
    gitignore = OUTPUT_ROOT / ".gitignore"
    if not gitignore.exists():
        write_exclusive(gitignore, "# Per-candidate rows are PSC-derived; keep them local (DATA_USE.md).\n*/rows/\n")
    write_exclusive(out_dir / "rows" / "features_and_scores.csv", render_rows(records, features, models))
    write_exclusive(out_dir / "report.json", json.dumps(report, indent=2, sort_keys=True) + "\n")
    write_exclusive(out_dir / "report.md", render_report(report))
    write_exclusive(out_dir / "metadata.json", json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    if v0_scorer:
        write_exclusive(out_dir / "v0_scorer.json", json.dumps(v0_scorer, indent=2, sort_keys=True) + "\n")
    print(render_report(report))
    print(f"Wrote {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
