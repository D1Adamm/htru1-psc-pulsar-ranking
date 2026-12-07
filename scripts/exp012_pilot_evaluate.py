#!/usr/bin/env python3
"""EXP-012P pilot evaluation (Amendment 1, sections 8, 9 and 15). Run once, after the freeze.

    python scripts/exp012_pilot_evaluate.py

What it does:
1. Refuses to run from uncommitted code, or if the report already exists.
2. Opens the sealed set only through SplitGuard stage P. That needs the committed freeze
   summary (outputs/exp012/pilot_freeze/summary.json) naming this data manifest.
3. Checks every sealed plot against its sha256, and scores each row once with:
   - the four frozen candidates (primary instance a0_f0);
   - duty cycle at native resolution and on the CNN input;
   - the EXP-009 C1 row-shuffled control;
   - metadata and artifact-only forests, cross-validated by unit within the pilot.
4. Runs P1 (the usefulness test, fixed sequence, both surveys) and the descriptive
   analyses, and applies the section 9 wording.
5. Writes outputs/exp012/pilot_eval/report.{json,md}, with aggregate numbers only and
   no plot IDs, and data/exp012/pilot/eval_scores.csv with per-row scores (git-ignored).

Scores are uncalibrated priority scores, never probabilities. The survey roles
(confirmatory or descriptive) come from the committed freeze summary, not from here.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import warnings
from datetime import date
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import collection as C  # noqa: E402
from src.exp012 import pilot_eval as E  # noqa: E402

DEFAULT_ROOT = C.DATA_ROOT / "pilot"
SUMMARY = REPO_ROOT / "outputs" / "exp012" / "pilot_freeze" / "summary.json"
OUT_DIR = REPO_ROOT / "outputs" / "exp012" / "pilot_eval"
C1_CHECKPOINT = REPO_ROOT / "outputs" / "exp009" / "runs" / "C1_a0_f0_s42" / "best.pt"
C1_SHA256 = "4179404d2cb6f5c1cf8bc6b8651cb84cffdcb3eaa9819663e0348711312153fe"
CODE = ("src/exp012/pilot_eval.py", "src/exp012/collection.py", "src/exp012/frozen.py", "src/psc_source_metrics.py", "src/benchmark/source_eval.py",
        "src/benchmark/injection.py", "scripts/exp012_pilot_evaluate.py")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ----------------------------------------------------------------------------- scorers


class Scorers:
    """The frozen candidates plus training-free and control baselines, behind one call.

    ``items`` are ``(FvP, TvP, telescope, survey, plot_id)``. Returns
    ``({name: scores}, {name: log_proba or None})``. Higher score = more pulsar-like.
    """

    def __init__(self, instance: str = "a0_f0"):
        import torch

        from src.exp012.frozen import FrozenCandidate
        from src.models.three_class_head import ThreeClassCNN

        self.models = {name: FrozenCandidate(name, instance) for name in E.SEQUENCE}
        if sha256(C1_CHECKPOINT) != C1_SHA256:
            raise RuntimeError("C1 checkpoint does not match the hash recorded in protocol v1.0")
        self.c1 = ThreeClassCNN()
        self.c1.load_state_dict(torch.load(C1_CHECKPOINT, map_location="cpu", weights_only=True)["model_state_dict"])
        self.c1.eval()
        self.instance = instance

    def __call__(self, items):
        import torch

        from src.datasets.psc_controls import row_shuffled_tensor
        from src.datasets.psc_preprocessing import arrays_to_tensor
        from src.psc_metrics import duty_cycle
        from src.psc_source_metrics import profile_duty_cycle

        arrays = [(np.asarray(f, float), np.asarray(t, float)) for f, t, *_ in items]
        surveys = [it[3] for it in items]
        scores, log_proba = {}, {}
        for name, m in self.models.items():
            out = m.score(arrays, surveys)
            scores[name], log_proba[name] = out["pulsar_log_odds"], out["log_proba"]
        scores["duty_native"] = np.array([-profile_duty_cycle(f.mean(0)) for f, _ in arrays])
        scores["duty_cnn_input"] = np.array([-duty_cycle(arrays_to_tensor(f, t)) for f, t in arrays])
        with torch.no_grad():
            x = torch.stack([row_shuffled_tensor(f, t, str(it[4])) for (f, t), it in zip(arrays, items)])
            logits = torch.cat([self.c1(b) for b in x.split(256)]).double().numpy()
        scores["C1_row_shuffled"] = logits[:, 0] - np.logaddexp(logits[:, 1], logits[:, 2])
        log_proba["C1_row_shuffled"] = logits - np.logaddexp.reduce(logits, axis=1, keepdims=True)
        return scores, log_proba

    def score_fn(self, items):
        """For the EXP-013 invariance benchmark: ``{name: scores}`` only."""
        return self(items)[0]


# ----------------------------------------------------------------------------- loading


def load_sealed(root: Path, summary_path: Path, committed=None) -> tuple[list[dict], list[tuple], dict, dict]:
    guard_kwargs = {"committed": committed} if committed else {}
    manifest_path = root / "sealed" / "manifest.json"
    guard = C.SplitGuard(manifest_path, summary_path, root / "no_selection_record", root / "no_confirmation_record", **guard_kwargs)
    plot_ids = guard.plot_ids("P")  # raises unless the freeze summary is committed and names this manifest
    manifest = guard.manifest
    by_id = {r["plot_id"]: r for r in manifest["records"]}
    records, items = [], []
    for pid in plot_ids:
        rec = dict(by_id[pid])
        path = root / "sealed" / "P" / "raw" / f"{pid}.json"
        if sha256(path) != rec["sha256"]:
            raise SystemExit(f"sealed plot {pid} changed since the freeze")
        payload = json.loads(path.read_text())
        f, t = np.asarray(payload["FvP"], float), np.asarray(payload["TvP"], float)
        meta = payload.get("meta", {})
        rec.update({"subbands": f.shape[0], "subints": t.shape[0], "phase_bins": f.shape[1]})
        for key, src in (("sigma", "sigma"), ("t_sample", "T_sample"), ("t_obs", "observation_length")):
            rec[key] = meta.get(src)
        if meta.get("input_file"):
            from src.datasets.psc_folds import backend_of

            rec["backend"] = backend_of(meta["input_file"])
        records.append(rec)
        items.append((f, t, meta.get("telescope", ""), rec["survey"], pid))
    summary = json.loads(summary_path.read_text())
    return records, items, manifest, summary


# ----------------------------------------------------------------------------- analysis


def forest_scores(records: list[dict], items: list[tuple]) -> tuple[dict, dict]:
    """Metadata and artifact-only forests, out-of-fold by unit (EXP-009 procedure)."""
    r15 = _load_script("run_exp015")
    labels = np.array([C.CLASSES.index(r["category"]) for r in records])
    uncertain = np.array([bool(r["label_uncertain"]) for r in records])
    out, info = {}, {}
    X_meta, cols = E.metadata_matrix(records)
    X_art = np.array([r15.artifact_descriptors(f, t) for f, t, *_ in items], dtype=float)
    for name, X, used in (("metadata_forest", X_meta, cols), ("artifact_forest", X_art, list(r15.ARTIFACT_NAMES))):
        if X.shape[1] == 0:
            info[name] = {"computed": False, "reason": "no metadata column available for every row"}
            continue
        try:
            out[name] = C.forest_oof_scores(X, records, labels, uncertain)
            info[name] = {"computed": True, "features": used}
        except ValueError as exc:
            info[name] = {"computed": False, "reason": str(exc)}
    return out, info


def _load_script(name):
    from importlib.util import module_from_spec, spec_from_file_location

    if name in sys.modules:
        return sys.modules[name]
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def evaluate(records, items, summary, scorer, n_boot=E.N_BOOT, seed=E.SEED) -> tuple[dict, dict]:
    from src.benchmark.injection import run_invariance
    from src.benchmark.source_eval import evaluate_population
    from src.psc_source_metrics import build_population

    scores, log_proba = scorer(items)
    forests, forest_info = forest_scores(records, items)
    scores.update(forests)
    names = [n for n in (*E.SEQUENCE, *E.BASELINES) if n in scores]
    roles = summary["survey_roles"]
    sigma = np.array([float(r["sigma"]) if r.get("sigma") is not None else np.nan for r in records])
    sigma = sigma if np.all(np.isfinite(sigma)) else None
    report = {"populations": {}, "p1": {}, "baselines_computed": forest_info, "names": names}
    p1_inputs, t_primary = {}, {}
    for s in E.SURVEYS:
        masks = E.population_masks(records, s)
        report["populations"][s] = {}
        for pop_name in E.POPULATIONS:
            pop = build_population(records, *masks[pop_name])
            entry = {"units": E.unit_counts(records, masks[pop_name])}
            if not E.evaluable(pop):
                entry["evaluated"] = False
                report["populations"][s][pop_name] = entry
                continue
            draws = E.t_draws({n: scores[n] for n in names}, pop, n_boot=n_boot, seed=seed)
            points = {n: E.typical_detection_auc(scores[n], pop.sources, pop.negative_rows) for n in names}
            entry["evaluated"] = True
            entry["T"] = {n: E.interval(points[n], draws[n]) for n in names}
            entry[f"minus_{E.REFERENCE}"] = {n: E.difference(points[n], points[E.REFERENCE], draws[n], draws[E.REFERENCE]) | {"margin": E.MARGIN}
                                            for n in names if n != E.REFERENCE and E.REFERENCE in names}
            entry["minus_duty_native"] = {n: E.difference(points[n], points["duty_native"], draws[n], draws["duty_native"]) for n in names if n != "duty_native"}
            if pop_name == "pulsar_vs_rfi":
                p1_inputs[s] = {m: E.p1_result(points[m], draws[m]) for m in E.SEQUENCE if m in names}
                t_primary[s] = entry["T"]
                with warnings.catch_warnings():  # X (cross-shape) is undefined when every pair shares a shape
                    warnings.simplefilter("ignore", RuntimeWarning)
                    shape = evaluate_population(records, masks[pop_name], {n: scores[n][None, :] for n in names}, [], n_boot=n_boot, seed=seed, sigma=sigma)
                entry["shape_split"] = {n: {k: shape["models"][n][k] for k in ("W", "X", "fpr_at_90", "one_random", "source_pr_auc", "one_strongest") if k in shape["models"][n]} for n in names}
                entry["shape_matched_units"] = shape["shape_matched_units"]
            report["populations"][s][pop_name] = entry
        rows = np.array([r["survey"] == s and r.get("primary") and not r["label_uncertain"] for r in records])
        report.setdefault("row_level_binary_collapsed", {})[s] = E.row_level_collapsed(scores, records, rows)
        report.setdefault("three_class", {})[s] = {n: E.three_class(log_proba[n], records, rows) for n in log_proba} if rows.any() else {}
    family = E.p1_family(p1_inputs, roles)
    for e in family:
        e["wording"] = E.wording(e, {s: t_primary.get(s, {}).get(e["model"]) for s in E.SURVEYS})
    report["p1"] = {"sequence": family, "overall": E.overall_status(family), "floor": E.FLOOR, "alpha_one_sided": E.ALPHA, "survey_roles": roles}
    prim = [i for i, r in enumerate(records) if r.get("primary") and not r["label_uncertain"]]
    inv_items = [items[i] for i in prim]
    invariance, _ = run_invariance(scorer.score_fn, inv_items, np.array([records[i]["survey"] for i in prim]), np.array([records[i]["category"] for i in prim]),
                                   [n for n in names if n not in ("metadata_forest", "artifact_forest")])
    report["a3_invariance"] = E.a3_shares(invariance, [n for n in names if n not in ("metadata_forest", "artifact_forest")])
    return report, scores


def render(report: dict) -> str:
    L = [f"# EXP-012P pilot evaluation: {report['p1']['overall']}", "",
         "Pilot scale; " + "; ".join(report.get("qualifiers") or E.REQUIRED_QUALIFIERS) + ". Scores are uncalibrated priority scores, not probabilities.",
         "Every result other than P1 is **preliminary**.", "", "## Counts", "", "| Survey | Role | Sources | RFI nights | Noise nights | Rows | Uncertain rows |", "|---|---|---|---|---|---|---|"]
    for s in E.SURVEYS:
        c = report["counts"][s]
        L.append(f"| {E.SURVEY_NAMES[s]} | {report['p1']['survey_roles'][s]} | {c['sources']} | {c['rfi_nights']} | {c['noise_nights']} | {c['rows']} | {c['uncertain_rows']} |")
    la = report.get("label_agreement") or {}
    L += ["", "**Label agreement (from the freeze summary):** owner-graded outcomes " + json.dumps(la.get("owner_graded_outcomes") or {}, sort_keys=True)
          + "; audit " + json.dumps(la.get("audit") or {}, sort_keys=True) + "."]
    if la.get("label_sources"):
        L += ["", "**Label sources (Amendment 2):** " + json.dumps(la["label_sources"], sort_keys=True) + "; AI owner-audit gate " + json.dumps(la.get("ai_gate") or {}, sort_keys=True) + "."]
    L += ["", "## P1: usefulness (T > 0.85, pulsar vs RFI, one-sided α = 0.025, both surveys, fixed sequence)", "", "| Model | Tested | AO327 T (lower 97.5%) | GBNCC T (lower 97.5%) | Passes both |", "|---|---|---|---|---|"]
    for e in report["p1"]["sequence"]:
        cell = lambda s: f"{e['surveys'][s]['T']:.3f} ({e['surveys'][s]['lower_97_5']:.3f})" if e["tested"] and "T" in e["surveys"][s] else "—"  # noqa: E731
        L.append(f"| {e['model']} | {'yes' if e['tested'] else 'no'} | {cell('ao327')} | {cell('gbncc')} | {'yes' if e['passes_both'] else 'no'} |")
    L += ["", "**Required wording (section 9):**", ""] + [f"- `{e['model']}`: {e['wording']}" for e in report["p1"]["sequence"]]
    for s in E.SURVEYS:
        L += ["", f"## {E.SURVEY_NAMES[s]} (preliminary)", ""]
        for pop_name, entry in report["populations"][s].items():
            u = entry["units"]
            L.append(f"**{pop_name}** ({u['sources']} sources, {u['negative_units']} negative units)")
            if not entry["evaluated"]:
                L += ["", "Not evaluated: too few units.", ""]
                continue
            L += ["", "| Scorer | T [95%] | − hybrid_E2 [95%] | − duty native [95%] |", "|---|---|---|---|"]
            for n, t in entry["T"].items():
                d1 = entry[f"minus_{E.REFERENCE}"].get(n)
                d2 = entry["minus_duty_native"].get(n)
                L.append(f"| {n} | {E._fmt(t)} | {E._fmt(d1) if d1 else '—'} | {E._fmt(d2) if d2 else '—'} |")
            L.append("")
    L += ["", "Differences from hybrid_E2 are shown against the −0.03 margin; no non-inferiority claim is made.",
          "W/X, FPR at 90%, one-detection AUCs, row-level binary-collapsed metrics, three-class metrics and A3 shares are in report.json."]
    return "\n".join(L) + "\n"


def strict_json(obj):
    """NaN and infinities become null, so the report is strict JSON (as src/psc_metrics.py requires)."""
    if isinstance(obj, dict):
        return {k: strict_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [strict_json(v) for v in obj]
    if isinstance(obj, (float, np.floating)):
        return float(obj) if math.isfinite(obj) else None
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


def code_state(skip: bool) -> dict:
    import subprocess

    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True).stdout.strip()
    dirty = [p for p in CODE if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", p], cwd=REPO_ROOT).returncode != 0
             or subprocess.run(["git", "ls-files", "--error-unmatch", p], cwd=REPO_ROOT, capture_output=True).returncode != 0]
    if dirty and not skip:
        raise SystemExit(f"commit the evaluation code first: {dirty}")
    return {"commit": commit, "uncommitted": dirty}


def main(argv=None, scorer=None, committed=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    p.add_argument("--summary", type=Path, default=SUMMARY)
    p.add_argument("--out", type=Path, default=OUT_DIR)
    p.add_argument("--n-boot", type=int, default=E.N_BOOT, help=argparse.SUPPRESS)
    p.add_argument("--skip-commit-check", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if (args.out / "report.json").exists():
        raise SystemExit(f"refusing to overwrite {args.out / 'report.json'}: the pilot is scored once")
    state = code_state(args.skip_commit_check)
    records, items, manifest, summary = load_sealed(args.root.resolve(), args.summary, committed)
    scorer = scorer or Scorers()
    report, scores = evaluate(records, items, summary, scorer, n_boot=args.n_boot)
    report.update({
        "experiment": "EXP-012P (Amendment 1)", "evaluated_on": date.today().isoformat(), "code": state,
        "data_manifest_sha256": sha256(args.root.resolve() / "sealed" / "manifest.json"), "freeze_summary_sha256": sha256(args.summary),
        "authorization": summary.get("authorization"), "matched_subsample_primary": summary.get("matched_subsample_primary"),
        "counts": E.report_counts(records), "label_agreement": {k: summary.get(k) for k in ("label_routes", "owner_graded_outcomes", "audit", "label_sources", "ai_gate")}, "n_boot": args.n_boot, "seed": E.SEED, "instance": getattr(scorer, "instance", "injected"),
        "prespecified": args.n_boot == E.N_BOOT and not state["uncommitted"],
        "score_note": "Uncalibrated priority scores; not probabilities.", "qualifiers": list(E.qualifiers(summary)),
    })
    report = strict_json(report)
    text = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if any(re.search(rf"(?<![0-9A-Za-z]){re.escape(r['plot_id'])}(?![0-9A-Za-z])", text) for r in records):
        raise SystemExit("report would contain plot IDs; refusing to write it")
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "report.json", "x") as f:
        f.write(text)
    with open(args.out / "report.md", "x") as f:
        f.write(render(report))
    with open(args.root.resolve() / "eval_scores.csv", "x", newline="") as f:
        w = csv.writer(f)
        names = report["names"]
        w.writerow(["plot_id", "survey", "category", "label_uncertain", "primary", *names])
        for i, r in enumerate(records):
            w.writerow([r["plot_id"], r["survey"], r["category"], r["label_uncertain"], r.get("primary"), *[f"{scores[n][i]:.6f}" for n in names]])
    print(f"{report['p1']['overall']}: report in {args.out}. Commit report.json and report.md; eval_scores.csv stays local.")
    return report


if __name__ == "__main__":
    main()
