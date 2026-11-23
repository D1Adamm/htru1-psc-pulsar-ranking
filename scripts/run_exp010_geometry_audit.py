#!/usr/bin/env python3
"""EXP-010 parts A and B: does the CNN input reveal native array shape, and do the
EXP-009 checkpoints rank by it? Trains no CNN.

Follows ``experiments/exp010_geometry_audit_protocol.md``.

  Part A  Geometry table, and logistic probes predicting native shape from the
          32 x 32 input under ``bilinear32`` (EXP-009) and ``area32``.
  Part B  Within-shape (W) and cross-shape (X) AUC beside EXP-009's typical AUC (T)
          for stored EXP-009 scores, then the same checkpoints rescored on ``area32``.

Reads EXP-009 runs, baselines, manifest, identity and folds; never writes them.
Writes only ``outputs/exp010/<name>/``, refusing to overwrite. Per-candidate rows go
to ``rows/``, which is git-ignored (see DATA_USE.md). ``--dry-run`` checks inputs
and writes nothing.
"""

from __future__ import annotations

import argparse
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
import torch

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
from src.datasets.psc_resampling import PIPELINES, control_tensor
from src.geometry_audit import (
    STATISTICS,
    build_shape_population,
    eligible_values,
    geometry_key,
    paired_shape_bootstrap,
    point_statistics,
    probe_score,
)
from src.models.three_class_head import ThreeClassCNN
from src.psc_metrics import duty_cycle
from src.psc_source_metrics import combined_interval, fpr_at_source_recall, profile_duty_cycle

DEFAULT_MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
DEFAULT_CACHE = REPO_ROOT / "data" / "psc" / "raw"
DEFAULT_IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
DEFAULT_FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
PROTOCOL = REPO_ROOT / "experiments" / "exp010_geometry_audit_protocol.md"
OUTPUT_ROOT = REPO_ROOT / "outputs" / "exp010"

ARMS = ("E1", "E2", "E3", "C1")
ASSIGNMENTS = [0, 1, 2]
SURVEYS = (("AO327", "ao327"), ("GBNCC", "gbncc"))
N_BOOT = 2000
SEED = 10010
LEVEL = 0.95
LOGIT_TOLERANCE = 1e-5
REPRODUCTION_TOLERANCE = 0.0005
EXP009_T = {  # EXP-009 full report, typical AUC, pulsar vs RFI
    ("AO327", "E1"): 0.979,
    ("GBNCC", "E1"): 0.881,
    ("AO327", "duty_bilinear32"): 0.969,
    ("GBNCC", "duty_bilinear32"): 0.791,
    ("AO327", "duty_native"): 0.967,
    ("GBNCC", "duty_native"): 0.858,
}
MULTICLASS_TARGETS = ("phase_bins", "subints", "subbands")
BINARY_TARGETS = {"GBNCC key (128, 40, 50)": ("gbncc", (128, 40, 50)), "AO327 key (64, 16, 200)": ("ao327", (64, 16, 200))}
FORESTS = ("geometry_acquisition", "period_dm")


def load_exp009_evaluation():
    """The EXP-009 evaluation script, imported read-only for its score loaders."""
    spec = spec_from_file_location("evaluate_exp009", REPO_ROOT / "scripts" / "evaluate_exp009.py")
    module = module_from_spec(spec)
    sys.modules["evaluate_exp009"] = module
    spec.loader.exec_module(module)
    return module


def code_state() -> dict:
    """Commit, and uncommitted changes to code that affects results."""
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    status = subprocess.run(["git", "status", "--porcelain"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout
    code = [line for line in status.splitlines() if line[3:].startswith(("src/", "scripts/", "experiments/exp010"))]
    exp009 = [line for line in status.splitlines() if line[3:].startswith("outputs/exp009/")]
    return {"commit": commit, "dirty_code": code, "exp009_changes": exp009}


# --- Inputs -----------------------------------------------------------------


def build_inputs(records: list[dict], cache_dir: Path) -> dict[str, np.ndarray]:
    """Images for both pipelines (real and C1-controlled) and the duty statistics."""
    images = {f"{kind}:{name}": [] for name in PIPELINES for kind in ("real", "control")}
    duty = {"duty_native": [], **{f"duty_{name}": [] for name in PIPELINES}}
    for rec in records:
        with open(cache_dir / f"{rec['plot_id']}.json") as f:
            payload = json.load(f)
        fvp = np.asarray(payload["FvP"], dtype=float)
        tvp = np.asarray(payload["TvP"], dtype=float)
        duty["duty_native"].append(-profile_duty_cycle(fvp.mean(0)))
        for name, pipeline in PIPELINES.items():
            real = pipeline(fvp, tvp)
            images[f"real:{name}"].append(real)
            images[f"control:{name}"].append(control_tensor(fvp, tvp, rec["plot_id"], pipeline))
            duty[f"duty_{name}"].append(-duty_cycle(real))
    out = {key: torch.stack(value) for key, value in images.items()}
    out.update({key: np.array(value) for key, value in duty.items()})
    return out


# --- Part A -----------------------------------------------------------------


def geometry_table(records: list[dict]) -> list[dict]:
    counts: dict[tuple, int] = {}
    for rec in records:
        key = (rec["survey"], rec["category"], geometry_key(rec))
        counts[key] = counts.get(key, 0) + 1
    return [
        {"survey": s, "category": c, "key": list(k), "rows": n}
        for (s, c, k), n in sorted(counts.items(), key=lambda kv: (kv[0][0], kv[0][1], -kv[1]))
    ]


def part_a(records: list[dict], inputs: dict, fold_sets: list[np.ndarray]) -> dict:
    results: dict[str, dict] = {}
    survey = np.array([r["survey"] for r in records])
    keys = [geometry_key(r) for r in records]
    for name in PIPELINES:
        features = inputs[f"real:{name}"].reshape(len(records), -1).numpy().astype(np.float64)
        per_target: dict[str, dict] = {}
        for target_name in MULTICLASS_TARGETS:
            target = np.array([r[target_name] for r in records])
            rows = np.where(np.isin(target, eligible_values(target)))[0]
            scores = [probe_score(features, target, rows, folds, binary=False) for folds in fold_sets]
            per_target[target_name] = summarize_probe(scores, values=sorted(np.unique(target[rows]).tolist()), rows=len(rows))
        for label, (survey_name, key) in BINARY_TARGETS.items():
            target = np.array([k == key for k in keys])
            rows = np.where(survey == survey_name)[0]
            scores = [probe_score(features, target, rows, folds, binary=True) for folds in fold_sets]
            per_target[label] = summarize_probe(scores, values=[False, True], rows=len(rows))
        results[name] = per_target
        print(f"part A, {name}: " + ", ".join(f"{t} {v['score']:.3f} (chance {v['chance']:.3f})" for t, v in per_target.items()), flush=True)
    return results


def summarize_probe(scores: list[dict], values: list, rows: int) -> dict:
    return {
        "score": float(np.mean([s["score"] for s in scores])),
        "chance": float(np.mean([s["chance"] for s in scores])),
        "excess": float(np.mean([s["excess"] for s in scores])),
        "by_assignment": [s["score"] for s in scores],
        "values": [v if isinstance(v, bool) else int(v) for v in values],
        "rows": rows,
    }


def rule_r1(probe: dict) -> dict:
    ratios = {t: probe["area32"][t]["excess"] / probe["bilinear32"][t]["excess"] for t in probe["bilinear32"]}
    multiclass_met = sum(ratios[t] <= 0.5 for t in MULTICLASS_TARGETS)
    binary_met = all(ratios[t] <= 0.5 for t in BINARY_TARGETS)
    return {
        "excess_ratio_area32_over_bilinear32": ratios,
        "multiclass_targets_halved": multiclass_met,
        "binary_targets_halved": binary_met,
        "met": bool(multiclass_met >= 2 and binary_met),
    }


# --- Part B -----------------------------------------------------------------


def read_logits(run_dir: Path) -> dict[str, np.ndarray]:
    with open(run_dir / "scores.csv", newline="") as f:
        return {
            row["plot_id"]: np.array([float(row["logit_known_pulsar"]), float(row["logit_rfi"]), float(row["logit_noise"])])
            for row in csv.DictReader(f)
            if row["split"] == "test"
        }


@torch.no_grad()
def rescore_runs(run_ids: list[str], run_root: Path, records: list[dict], inputs: dict, log_odds) -> tuple[dict, list[list], dict]:
    """Rescore each run's own test rows under both pipelines; check bilinear reproduces."""
    index = {r["plot_id"]: i for i, r in enumerate(records)}
    scores = {(arm, name): np.full((len(ASSIGNMENTS), len(records)), np.nan) for arm in ARMS for name in PIPELINES}
    rows_out: list[list] = []
    worst = 0.0
    for run_id in run_ids:
        run_dir = run_root / run_id
        metadata = json.loads((run_dir / "metadata.json").read_text())
        if sha256_file(run_dir / "best.pt") != metadata["checkpoint_sha256"]:
            raise RuntimeError(f"{run_id}: checkpoint hash differs from its metadata")
        model = ThreeClassCNN()
        model.load_state_dict(torch.load(run_dir / "best.pt", map_location="cpu", weights_only=True)["model_state_dict"])
        model.eval()
        stored = read_logits(run_dir)
        test = np.array([index[p] for p in stored])
        kind = "control" if metadata["arm"] == "C1" else "real"
        position = ASSIGNMENTS.index(metadata["assignment"])
        for name in PIPELINES:
            logits = model(inputs[f"{kind}:{name}"][test]).numpy().astype(np.float64)
            if name == "bilinear32":
                expected = np.array([stored[records[i]["plot_id"]] for i in test])
                worst = max(worst, float(np.abs(logits - expected).max()))
            values = log_odds(logits)
            if not np.isnan(scores[(metadata["arm"], name)][position, test]).all():
                raise RuntimeError(f"{run_id}: rows scored twice")
            scores[(metadata["arm"], name)][position, test] = values
            for i, row_logits, value in zip(test.tolist(), logits.tolist(), values.tolist()):
                rows_out.append([records[i]["plot_id"], run_id, name, *[f"{x:.6f}" for x in row_logits], f"{value:.6f}"])
    check = {"max_abs_logit_difference": worst, "tolerance": LOGIT_TOLERANCE, "passed": worst <= LOGIT_TOLERANCE}
    return scores, rows_out, check


def interval(point: float, draws: np.ndarray, by_assignment: np.ndarray) -> dict:
    keep = ~np.isnan(draws)
    low, high = combined_interval(point, draws[keep], by_assignment.tolist(), LEVEL)
    return {"value": point, "low": low, "high": high, "nan_draws": int((~keep).sum())}


def part_b(records: list[dict], models: dict[str, np.ndarray], n_boot: int) -> dict:
    """Statistics, contrasts and intervals for each survey's pulsar-vs-RFI population."""
    survey = np.array([r["survey"] for r in records])
    category = np.array([r["category"] for r in records])
    fpr_rng = np.random.default_rng(SEED)
    out: dict[str, dict] = {}
    for label, value in SURVEYS:
        population = build_shape_population(
            records, (survey == value) & (category == "known_pulsar"), (survey == value) & (category == "rfi")
        )
        started = time.perf_counter()
        draws = paired_shape_bootstrap(models, population, n_boot=n_boot, seed=SEED)
        points = {name: point_statistics(s, population) for name, s in models.items()}
        negatives = np.concatenate(population.negatives)

        def stat(name: str, which: int) -> tuple[float, np.ndarray, np.ndarray]:
            by_assignment = points[name][:, which]
            return float(np.mean(by_assignment)), draws[name][:, which], by_assignment

        def derived(fn) -> dict:
            by_assignment = fn(lambda name, i: points[name][:, i])
            boot = fn(lambda name, i: draws[name][:, i])
            return interval(float(np.mean(by_assignment)), boot, by_assignment)

        table = {}
        for name, score_sets in models.items():
            entry = {s: interval(*stat(name, i)) for i, s in enumerate(STATISTICS)}
            entry["G"] = derived(lambda get, n=name: get(n, 2) - get(n, 1))
            entry["fpr_at_90"] = float(
                np.mean([fpr_at_source_recall(s, population.source_rows, negatives, fpr_rng) for s in score_sets])
            )
            table[name] = entry

        contrasts = {}
        for arm in ARMS:
            for name in (f"{arm}:bilinear32", f"{arm}:area32"):
                contrasts[f"G({name}) - G(duty_native)"] = derived(
                    lambda get, n=name: (get(n, 2) - get(n, 1)) - (get("duty_native", 2) - get("duty_native", 1))
                )
                contrasts[f"W({name}) - W(duty_native)"] = derived(lambda get, n=name: get(n, 1) - get("duty_native", 1))
        for pipeline in PIPELINES:
            contrasts[f"W(E1:{pipeline}) - W(C1:{pipeline})"] = derived(
                lambda get, p=pipeline: get(f"E1:{p}", 1) - get(f"C1:{p}", 1)
            )
        changes = {}
        for arm in (*ARMS, "duty"):
            before, after = (f"{arm}:bilinear32", f"{arm}:area32") if arm != "duty" else ("duty_bilinear32", "duty_area32")
            for i, s in enumerate(STATISTICS):
                changes[f"d{s}({arm})"] = derived(lambda get, a=after, b=before, j=i: get(a, j) - get(b, j))
            changes[f"dX - dW ({arm})"] = derived(
                lambda get, a=after, b=before: (get(a, 2) - get(b, 2)) - (get(a, 1) - get(b, 1))
            )
        out[label] = {
            "pulsar_sources": len(population.source_rows),
            "rfi_units": len(population.negatives),
            "rfi_rows": int(len(negatives)),
            "matched_keys": len(population.matched_keys()),
            "matched_pulsar_units": int(np.isin(population.unit_key, list(population.matched_keys())).sum()),
            "statistics": table,
            "contrasts": contrasts,
            "area32_changes": changes,
            "seconds": time.perf_counter() - started,
        }
        print(f"part B, {label}: {n_boot} draws in {out[label]['seconds']:.0f}s", flush=True)
    return out


def reproduction_checks(results: dict) -> dict:
    checks = {}
    for (survey, model), expected in EXP009_T.items():
        name = f"{model}:bilinear32" if model in ARMS else model
        got = results[survey]["statistics"][name]["T"]["value"]
        checks[f"{survey} {name}"] = {"expected": expected, "got": got, "passed": abs(got - expected) <= REPRODUCTION_TOLERANCE}
    return checks


def rule_r2(results: dict) -> dict:
    stats = {s: results[s]["statistics"] for s, _ in SURVEYS}
    t = lambda s, n: stats[s][n]["T"]["value"]  # noqa: E731
    gap = t("GBNCC", "duty_native") - t("GBNCC", "duty_bilinear32")
    closed = (t("GBNCC", "duty_area32") - t("GBNCC", "duty_bilinear32")) / gap
    ao327_change = t("AO327", "duty_area32") - t("AO327", "duty_bilinear32")
    return {
        "gbncc_gap_closed": closed,
        "ao327_change": ao327_change,
        "met": bool(closed >= 0.5 and ao327_change >= -0.01),
    }


def shortcut_evidence(results: dict) -> dict:
    supported_in = [
        s
        for s, _ in SURVEYS
        if all(results[s]["contrasts"][f"G({arm}:bilinear32) - G(duty_native)"]["low"] > 0 for arm in ("E1", "E2"))
    ]
    return {"supported_in": supported_in, "verdict": "supported" if supported_in else "not shown"}


def verdict(r1: dict, r2: dict) -> str:
    if r1["met"] and r2["met"]:
        return "Adopt area32 as the default for part C and new-data tests"
    if r2["met"]:
        return "Adopt area32 for information preservation; it does not remove the shape fingerprint, so later models must report W and new data must be shape-matched across classes"
    if r1["met"]:
        return "Adopt area32 provisionally; report the information loss next to every result"
    return "Keep bilinear32; preprocessing does not change"


# --- Report -----------------------------------------------------------------


def fmt(entry: dict) -> str:
    return f"{entry['value']:.3f} [{entry['low']:.3f}, {entry['high']:.3f}]"


def render_report(report: dict) -> str:
    lines = ["# EXP-010 parts A and B: report", "", f"Protocol: `{report['protocol']['path']}` (sha256 `{report['protocol']['sha256'][:12]}…`).", "Everything here is exploratory: the rows were already used by EXP-009.", ""]
    lines += ["## Checks", ""]
    lines.append(f"- Rescored bilinear logits: max |difference| {report['logit_check']['max_abs_logit_difference']:.2e} (tolerance {LOGIT_TOLERANCE}) -> {'pass' if report['logit_check']['passed'] else 'FAIL'}")
    for name, check in report["reproduction"].items():
        lines.append(f"- {name}: T {check['got']:.4f} vs EXP-009 {check['expected']:.3f} -> {'pass' if check['passed'] else 'FAIL'}")
    lines += ["", "## Part A: shape probe (out-of-fold, mean of 3 assignments)", "", "| Target | Chance | bilinear32 | area32 | Excess ratio |", "|---|---|---|---|---|"]
    for target, entry in report["part_a"]["probe"]["bilinear32"].items():
        area = report["part_a"]["probe"]["area32"][target]
        ratio = report["decision"]["R1"]["excess_ratio_area32_over_bilinear32"][target]
        lines.append(f"| {target} | {entry['chance']:.3f} | {entry['score']:.3f} | {area['score']:.3f} | {ratio:.2f} |")
    for label, _ in SURVEYS:
        res = report["part_b"][label]
        lines += ["", f"## Part B: {label} pulsar vs RFI ({res['pulsar_sources']} sources, {res['rfi_units']} RFI nights; {res['matched_pulsar_units']} pulsar units share a shape with RFI)", "", "| Score | T | W (within shape) | X (cross shape) | G = X - W | FPR@90 (T) |", "|---|---|---|---|---|---|"]
        for name, entry in res["statistics"].items():
            lines.append(f"| {name} | {fmt(entry['T'])} | {fmt(entry['W'])} | {fmt(entry['X'])} | {fmt(entry['G'])} | {entry['fpr_at_90']:.3f} |")
        lines += ["", "| Contrast | Value [95%] |", "|---|---|"]
        for name, entry in {**res["contrasts"], **res["area32_changes"]}.items():
            lines.append(f"| {name} | {fmt(entry)} |")
    d = report["decision"]
    lines += [
        "",
        "## Decision",
        "",
        f"- R1 (fingerprint reduced): {'met' if d['R1']['met'] else 'not met'} (multiclass targets halved: {d['R1']['multiclass_targets_halved']}/3; binary targets halved: {d['R1']['binary_targets_halved']})",
        f"- R2 (information preserved): {'met' if d['R2']['met'] else 'not met'} (GBNCC gap closed {d['R2']['gbncc_gap_closed']:.2f}; AO327 change {d['R2']['ao327_change']:+.4f})",
        f"- Shortcut evidence (B1): {d['shortcut']['verdict']}" + (f" in {', '.join(d['shortcut']['supported_in'])}" if d["shortcut"]["supported_in"] else ""),
        f"- Verdict: {d['verdict']}",
        f"- Part C proposed: {'yes' if d['propose_part_c'] else 'no'}",
        "",
    ]
    return "\n".join(lines)


def render_rows(header: list[str], rows: list[list]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()


# --- Main -------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", help="Output directory under outputs/exp010/")
    parser.add_argument("--dry-run", action="store_true", help="Check inputs; compute and write nothing")
    parser.add_argument("--allow-dirty", action="store_true", help="Run despite uncommitted code; recorded")
    parser.add_argument("--n-boot", type=int, default=N_BOOT)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--identity", type=Path, default=DEFAULT_IDENTITY)
    parser.add_argument("--folds", type=Path, default=DEFAULT_FOLDS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    torch.set_num_threads(args.threads)
    state = code_state()
    print(f"commit {state['commit'][:10]}, uncommitted code: {state['dirty_code'] or 'none'}")
    if state["exp009_changes"]:
        print(f"EXP-009 outputs differ from git: {state['exp009_changes']}. Stopping.")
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

    evaluation = load_exp009_evaluation()
    run_ids = [r for r in evaluation.expected_runs("full") if r.split("_")[0] in ARMS]
    missing = [r for r in run_ids if not (evaluation.RUN_ROOT / r / "metadata.json").is_file()]
    print(f"{len(records)} rows; {len(run_ids)} within-survey EXP-009 runs, missing: {missing or 'none'}")
    if missing:
        return 1
    if args.dry_run:
        print("Dry run passed. Nothing was computed or written.")
        return 0

    started = time.perf_counter()
    fold_sets = [np.array(fold_vector(folds, a, plot_ids)) for a in ASSIGNMENTS]
    inputs = build_inputs(records, args.cache_dir)
    print(f"inputs built in {time.perf_counter() - started:.0f}s", flush=True)

    probe = part_a(records, inputs, fold_sets)

    stored, _ = evaluation.read_run_scores(run_ids, records, folds)
    rescored, rescored_rows, logit_check = rescore_runs(run_ids, evaluation.RUN_ROOT, records, inputs, evaluation.pulsar_log_odds)
    print(f"rescoring: max |logit difference| {logit_check['max_abs_logit_difference']:.2e}", flush=True)
    if not logit_check["passed"]:
        print("Technical check failed: rescored bilinear logits do not reproduce EXP-009. Nothing is interpreted.")
        return 1

    models: dict[str, np.ndarray] = {}
    for arm in ARMS:
        models[f"{arm}:bilinear32"] = evaluation.arm_scores(arm, stored, plot_ids, ASSIGNMENTS)
        models[f"{arm}:area32"] = rescored[(arm, "area32")]
    for name in ("duty_native", "duty_bilinear32", "duty_area32"):
        models[name] = np.tile(inputs[name], (len(ASSIGNMENTS), 1))
    forests = evaluation.baseline_scores(plot_ids, ASSIGNMENTS)
    for name in FORESTS:
        models[name] = forests[name]

    results = part_b(records, models, args.n_boot)
    reproduction = reproduction_checks(results)
    if not all(c["passed"] for c in reproduction.values()):
        print(f"Technical check failed: {reproduction}. Nothing is interpreted.")
        return 1

    r1, r2, shortcut = rule_r1(probe), rule_r2(results), shortcut_evidence(results)
    report = {
        "experiment": "EXP-010 parts A and B",
        "protocol": {"path": str(PROTOCOL.relative_to(REPO_ROOT)), "sha256": sha256_file(PROTOCOL)},
        "status": "exploratory; rows reused from EXP-009",
        "logit_check": logit_check,
        "reproduction": reproduction,
        "part_a": {"geometry_table": geometry_table(records), "probe": probe},
        "part_b": results,
        "decision": {
            "R1": r1,
            "R2": r2,
            "shortcut": shortcut,
            "verdict": verdict(r1, r2),
            "propose_part_c": bool(shortcut["verdict"] == "supported" or r1["met"]),
        },
    }
    metadata = {
        "code": state,
        "allow_dirty": bool(args.allow_dirty),
        "inputs_sha256": hashes,
        "runs": run_ids,
        "n_boot": args.n_boot,
        "seed": SEED,
        "level": LEVEL,
        "python": platform.python_version(),
        "torch": torch.__version__,
        "numpy": np.__version__,
        "sklearn": sklearn.__version__,
        "threads": args.threads,
        "seconds": time.perf_counter() - started,
    }
    out_dir = OUTPUT_ROOT / args.name
    gitignore = OUTPUT_ROOT / ".gitignore"
    if not gitignore.exists():
        write_exclusive(gitignore, "# Per-candidate rows are PSC-derived; keep them local (DATA_USE.md).\n*/rows/\n")
    write_exclusive(out_dir / "rows" / "rescored_logits.csv", render_rows(["plot_id", "run_id", "pipeline", "logit_known_pulsar", "logit_rfi", "logit_noise", "pulsar_log_odds"], rescored_rows))
    write_exclusive(out_dir / "report.json", json.dumps(report, indent=2, sort_keys=True) + "\n")
    write_exclusive(out_dir / "report.md", render_report(report))
    write_exclusive(out_dir / "metadata.json", json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    print(render_report(report))
    print(f"Wrote {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
