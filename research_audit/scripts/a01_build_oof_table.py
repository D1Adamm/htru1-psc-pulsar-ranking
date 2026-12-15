#!/usr/bin/env python3
"""Research audit A01: consolidate out-of-fold test scores for every method on the
2,746-row EXP-009 sample into one local table.

Purpose: later audit analyses (ranking/workload, period-stratified AUC, error analysis,
bootstrap intervals) need every method's test-fold score on identical rows.

Inputs (read-only):
  data/psc/psc_eval_multisurvey.csv, data/psc/identity/source_identity_v1.csv,
  data/psc/folds/folds_v1.json, data/psc/raw/*.json (local cache)
  outputs/exp009/runs/*/scores.csv          (E1, E2, E3, C1 within-survey; L1, L2 cross)
  outputs/exp009/baselines/scores.csv       (metadata / feature forests)
  outputs/predictions/psc_ranked_v3.csv, psc_ranked_gbncc_full.csv (HTRU1 binary score)
  outputs/exp012/frozen/artifacts/*          (four frozen EXP-012 candidates, 15 instances each)
  outputs/exp015/cache/features.npz          (v1/v2 physical features)

Method: reuses scripts/evaluate_exp009.py (read_run_scores, arm_scores, baseline_scores,
static_statistics) and replicates the scoring block of scripts/run_exp016_model_selection.py
(inference only; no fitting). Each frozen instance a{a}_f{k} scores only the rows in test
fold k of assignment a, as in EXP-016.

Outputs (PSC-derived, row level -> git-ignored research_audit/private/):
  research_audit/private/oof_rows.csv     row metadata
  research_audit/private/oof_scores.npz   {method: (3 assignments, n rows)} test-fold scores

Writes nothing outside research_audit/private/. Run:
  .venv/bin/python research_audit/scripts/a01_build_oof_table.py
"""
from __future__ import annotations

import csv
import json
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
OUT = REPO / "research_audit" / "private"


def load_script(name):
    spec = spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    mod = module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    import torch

    torch.set_num_threads(4)
    OUT.mkdir(parents=True, exist_ok=True)
    r15 = load_script("run_exp015")
    ev = load_script("evaluate_exp009")
    from src.exp012.frozen import CANDIDATES, INSTANCES, SURVEY_INDICATOR, FrozenCandidate, pulsar_log_odds, stacker_log_proba
    from src.exp015.preprocess import preprocess

    ctx = r15.Ctx()
    recs = ctx.records
    n = len(recs)
    pids = ctx.plot_ids
    A = [0, 1, 2]
    scores: dict[str, np.ndarray] = {}

    # EXP-009 CNN arms (within-survey test folds)
    run_ids = sorted(p.name for p in ev.RUN_ROOT.iterdir() if (p / "metadata.json").is_file())
    runs, missing = ev.read_run_scores(run_ids, recs, ctx.folds)
    assert not missing, missing
    for arm in ("E1", "E2", "E3", "C1"):
        scores[arm] = ev.arm_scores(arm, runs, pids, A)
    # Cross-survey arms: each run scores the target survey's rows
    for arm in ("L1", "L2"):
        m = np.full((3, n), np.nan)
        idx = {p: i for i, p in enumerate(pids)}
        for rid, run in runs.items():
            md = run["metadata"]
            if md["arm"] != arm:
                continue
            for p, s in run["test"].items():
                m[md["assignment"], idx[p]] = s
        scores[arm] = m
    # Baseline forests: within-survey and cross-survey
    for k, v in ev.baseline_scores(pids, A, "within").items():
        scores[f"forest_{k}"] = v
    # Cross-survey forests: trained on one survey, scored on the other ("ao327->gbncc",
    # "gbncc->ao327"); merged so each row holds the score from the model trained elsewhere.
    for direction in ("ao327->gbncc", "gbncc->ao327"):
        for k, v in ev.baseline_scores(pids, A, direction).items():
            m = scores.setdefault(f"forest_{k}_cross", np.full((3, n), np.nan))
            ok = np.isfinite(v)
            m[ok] = v[ok]
    # Static, no-fit statistics (same for every assignment)
    static = ev.static_statistics(recs, ev.DEFAULT_CACHE)
    for k in ("duty_cnn_input", "duty_native", "htru1", "sigma"):
        scores[k] = np.tile(static[k], (3, 1))

    # Frozen EXP-012 candidates (EXP-016 scoring path)
    surveys = list(ctx.survey)
    surv = np.array([[SURVEY_INDICATOR[s]] for s in surveys])
    F = {s: r15.features_matrix(ctx, s) for s in ("v1", "v2")}
    arrays = [(f, t) for f, t, _ in ctx.arrays(range(n))]
    images = {}
    for c, d in CANDIDATES.items():
        m = np.full((3, n), np.nan)
        for inst in INSTANCES:
            cand = FrozenCandidate(c, inst)
            a, k = int(inst[1]), int(inst[4])
            tk = np.where(ctx.fold[a] == k)[0]
            cols = []
            if cand.model is not None:
                key = json.dumps(cand.spec, sort_keys=True)
                if key not in images:
                    images[key] = torch.from_numpy(np.stack([preprocess(f, t, cand.spec) for f, t in arrays]))
                with torch.no_grad():
                    lg = torch.cat([cand.model(b) for b in images[key][tk].split(256)]).numpy().astype(np.float64)
                cols.append((lg[:, 0] - np.logaddexp(lg[:, 1], lg[:, 2]))[:, None])
            cols.append(F[d["features"]][tk])
            if d["survey"]:
                cols.append(surv[tk])
            m[a, tk] = pulsar_log_odds(stacker_log_proba(cand.stacker, np.hstack(cols)))
        scores[f"frozen_{c}"] = m
        print("scored", c, flush=True)

    np.savez_compressed(OUT / "oof_scores.npz", **scores)
    fields = ["plot_id", "survey", "category", "source_id", "fold_group_id", "label_uncertain", "fundamental",
              "period_ms", "dm", "sigma", "night", "obs", "fold_a0", "fold_a1", "fold_a2"]
    with open(OUT / "oof_rows.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(fields)
        for i, r in enumerate(recs):
            w.writerow([r["plot_id"], r["survey"], r["category"], r["source_id"], r.get("fold_group_id", ""),
                        int(r["label_uncertain"]), int(r["fundamental"]), r["period_ms"], r["dm"], r["sigma"],
                        r["night"], r["obs"], ctx.fold[0][i], ctx.fold[1][i], ctx.fold[2][i]])
    cover = {k: [int(np.isfinite(v[a]).sum()) for a in A] for k, v in scores.items()}
    (OUT / "oof_coverage.json").write_text(json.dumps(cover, indent=1))
    print(json.dumps(cover))


if __name__ == "__main__":
    main()
