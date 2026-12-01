#!/usr/bin/env python3
"""EXP-015 coordinated program runner (protocol: experiments/exp015_program_protocol.md).

Subcommands (run in this order; each refuses uncommitted code and never overwrites):

  cache        preprocessed CNN inputs for every spec, and v1/v2 features, into outputs/exp015/cache/
  gate         retrain base on assignment 0 / fold 0 and compare with EXP-009 E2's stored logits
  train        train configs x assignments x folds in parallel (skips completed runs)
  screen       Track A screening: validation-fold dev_T + development benchmark -> selection
  features     Track B: LR and twin models for v1, v2, v1v2 -> dev_T, dev benchmark -> selection
  thorough     train selected configs on assignments 1-2, build hybrids, recommend, report finals
  dataquality  Track C analyses
  report       consolidated markdown from the stage reports

Caches, run directories and per-candidate rows are git-ignored (PSC-derived).
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import csv
import io
import json
import os
import platform
import subprocess
import sys
import time
import zlib
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.benchmark import injection as bench
from src.benchmark.source_eval import evaluate_population, row_level
from src.datasets.psc_folds import attach_identity, fold_vector, load_candidate_records, read_identity, sha256_file, write_exclusive
from src.exp015.preprocess import BASE_SPEC, preprocess, spec_key
from src.exp015.train import CONFIGS, SCREEN_CONFIGS, make_model, pulsar_log_odds, train_run
from src.models.three_class_head import CLASS_TO_INDEX
from src.psc_features import IMAGE_FEATURES, image_features
from src.psc_features_v2 import NEW_FEATURES, new_features

MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
CACHE_JSON = REPO_ROOT / "data" / "psc" / "raw"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
OUT = REPO_ROOT / "outputs" / "exp015"
CACHE = OUT / "cache"
RUNS = OUT / "runs"
EXP009_RUNS = REPO_ROOT / "outputs" / "exp009" / "runs"
EXP011_ROWS = REPO_ROOT / "outputs" / "exp011" / "main" / "rows" / "features_and_scores.csv"
PROTOCOL = REPO_ROOT / "experiments" / "exp015_program_protocol.md"
ASSIGNMENTS = [0, 1, 2]
PRIMARY = ("AO327 RFI", "GBNCC RFI")
SURVEY_OF = {"AO327 RFI": "ao327", "GBNCC RFI": "gbncc"}
FEATURE_SETS = {"v1": list(IMAGE_FEATURES), "v2": list(NEW_FEATURES), "v1v2": [*IMAGE_FEATURES, *NEW_FEATURES]}
DEV_FOLD = 1  # validation fold of assignment 0 / test fold 0: the development benchmark population
N_BOOT_DEV = 500
N_BOOT_FINAL = 2000
SEED = 15015


# --- shared context ---------------------------------------------------------------------------


def load_script(name):
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def code_state(allow_dirty=False):
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    status = subprocess.run(["git", "status", "--porcelain"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    dirty = [s for s in status if s[3:].startswith(("src/", "scripts/", "experiments/exp015"))]
    protected = [s for s in status if s[3:].startswith(("outputs/exp009/", "outputs/exp010/", "outputs/exp011/", "outputs/exp013/", "outputs/exp014/", "extension/"))]
    if protected:
        raise SystemExit(f"protected paths changed: {protected}")
    if dirty and not allow_dirty:
        raise SystemExit(f"refusing to run from uncommitted code: {dirty}")
    return {"commit": commit, "dirty_code": dirty}


class Ctx:
    def __init__(self):
        self.records = load_candidate_records(MANIFEST, CACHE_JSON)
        attach_identity(self.records, read_identity(IDENTITY))
        self.folds = json.loads(FOLDS.read_text())
        self.plot_ids = [r["plot_id"] for r in self.records]
        self.index = {p: i for i, p in enumerate(self.plot_ids)}
        self.labels = np.array([CLASS_TO_INDEX[r["category"]] for r in self.records])
        self.uncertain = np.array([r["label_uncertain"] for r in self.records])
        self.survey = np.array([r["survey"] for r in self.records])
        self.category = np.array([r["category"] for r in self.records])
        self.sigma = np.array([r["sigma"] for r in self.records])
        self.fold = {a: np.array(fold_vector(self.folds, a, self.plot_ids)) for a in ASSIGNMENTS}
        self.evaluation = load_script("evaluate_exp009")
        self.pops = self.evaluation.populations(self.records)

    def arrays(self, idx):
        out = []
        for i in idx:
            p = json.loads((CACHE_JSON / f"{self.plot_ids[i]}.json").read_text())
            out.append((np.asarray(p["FvP"], float), np.asarray(p["TvP"], float), p["meta"]["telescope"]))
        return out

    def unit_half(self, i):
        r = self.records[i]
        unit = ("source", r["source_id"]) if r["category"] == "known_pulsar" else ("rfi", r["survey"], r["night"]) if r["category"] == "rfi" else ("noise", r["obs"])
        return zlib.crc32(repr(unit).encode()) % 2

    def dev_population(self):
        idx = [i for i in range(len(self.records)) if self.fold[0][i] == DEV_FOLD and not self.uncertain[i]]
        return idx, [i for i in idx if self.category[i] in ("noise", "rfi")]

    def final_population(self):
        idx = [i for i in range(len(self.records)) if self.fold[0][i] == 0 and not self.uncertain[i]]
        return idx, [i for i in idx if self.category[i] in ("noise", "rfi")]


def jdump(obj):
    return json.dumps(obj, indent=2, sort_keys=True, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n"


def write_report(stage, report, markdown, rows=None):
    d = OUT / stage
    if (d / "report.json").exists():
        raise SystemExit(f"refusing to overwrite {d}/report.json")
    d.mkdir(parents=True, exist_ok=True)
    gi = OUT / ".gitignore"
    if not gi.exists():
        write_exclusive(gi, "# PSC-derived or large: keep local (DATA_USE.md).\ncache/\nruns/\ngate/\n*/rows/\n")
    if rows:
        for name, text in rows.items():
            write_exclusive(d / "rows" / name, text)
    write_exclusive(d / "report.json", jdump(report))
    write_exclusive(d / "report.md", markdown)


# --- cache ----------------------------------------------------------------------------------------


def all_specs():
    seen = {}
    for cfg in CONFIGS.values():
        seen[spec_key(cfg["spec"])] = cfg["spec"]
    return seen


def cmd_cache(args):
    code_state(args.allow_dirty)
    ctx = Ctx()
    CACHE.mkdir(parents=True, exist_ok=True)
    arrays = ctx.arrays(range(len(ctx.records)))
    for key, spec in all_specs().items():
        path = CACHE / f"img_{key}.npy"
        if path.exists():
            continue
        t0 = time.perf_counter()
        np.save(path, np.stack([preprocess(f, t, spec) for f, t, _ in arrays]))
        print(f"cached {key} in {time.perf_counter() - t0:.0f}s", flush=True)
    path = CACHE / "features.npz"
    if not path.exists():
        v1 = np.array([[image_features(f, t)[k] for k in IMAGE_FEATURES] for f, t, _ in arrays])
        v2 = np.array([[new_features(f, t)[k] for k in NEW_FEATURES] for f, t, _ in arrays])
        np.savez(path, v1=v1, v2=v2, plot_ids=np.array(ctx.plot_ids))
        print("cached features", flush=True)
    (CACHE / "manifest.json").write_text(jdump({"manifest_sha256": sha256_file(MANIFEST), "plot_ids": len(ctx.plot_ids), "specs": list(all_specs())}))


def features_matrix(ctx, set_name):
    data = np.load(CACHE / "features.npz")
    if list(data["plot_ids"]) != ctx.plot_ids:
        raise SystemExit("feature cache row order differs from the manifest")
    v = {"v1": data["v1"], "v2": data["v2"]}
    return np.c_[v["v1"], v["v2"]] if set_name == "v1v2" else v[set_name]


# --- training --------------------------------------------------------------------------------------

_W = {}


def _worker_init():
    import torch

    torch.set_num_threads(4)
    _W["ctx"] = Ctx()
    _W["train_exp009"] = load_script("train_exp009")


def _train_task(task):
    import torch

    config, a, k, out_root, commit = task
    run_dir = Path(out_root) / f"{config}_a{a}_f{k}"
    if (run_dir / "metadata.json").exists():
        return f"{run_dir.name}: done earlier"
    ctx, t9 = _W["ctx"], _W["train_exp009"]
    cfg = CONFIGS[config]
    images = torch.from_numpy(np.load(CACHE / f"img_{spec_key(cfg['spec'])}.npy"))
    labels = torch.tensor(ctx.labels, dtype=torch.long)
    spec = t9.RunSpec("E2", a, fold=k)
    splits = t9.split_rows(spec, ctx.records, list(ctx.fold[a]))
    t9.check_split(splits, ctx.records)
    seed = 42 + 100 * a + k
    res = train_run(cfg, images, labels, splits, seed)
    run_dir.mkdir(parents=True, exist_ok=False)
    torch.save({"model_state_dict": res["state"], "config": config}, run_dir / "best.pt")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["plot_id", "split", "logit_known_pulsar", "logit_rfi", "logit_noise"])
    for name, rows, logits in (("val", splits["val_scored"], res["val_logits"]), ("test", splits["test"], res["test_logits"])):
        for i, lg in zip(rows.tolist(), logits.tolist()):
            w.writerow([ctx.plot_ids[i], name, *[f"{x:.6f}" for x in lg]])
    write_exclusive(run_dir / "scores.csv", buf.getvalue())
    meta = {"config": config, "cfg": cfg, "assignment": a, "fold": k, "seed": seed, "best_epoch": res["best_epoch"], "best_val_accuracy": res["best_val_accuracy"],
            "parameters": res["parameters"], "seconds": res["seconds"], "commit": commit, "torch": torch.__version__, "threads": torch.get_num_threads(), "log": res["log"]}
    write_exclusive(run_dir / "metadata.json", jdump(meta))
    return f"{run_dir.name}: best epoch {res['best_epoch']}, {res['seconds']:.0f}s"


def run_tasks(tasks, workers):
    with cf.ProcessPoolExecutor(max_workers=workers, initializer=_worker_init) as pool:
        for msg in pool.map(_train_task, tasks):
            print(msg, flush=True)


def cmd_train(args):
    state = code_state(args.allow_dirty)
    configs = args.configs.split(",")
    tasks = [(c, a, k, str(RUNS), state["commit"]) for c in configs for a in map(int, args.assignments.split(",")) for k in range(5)]
    t0 = time.perf_counter()
    run_tasks(tasks, args.workers)
    print(f"train: {len(tasks)} tasks in {time.perf_counter() - t0:.0f}s", flush=True)


def cmd_gate(args):
    state = code_state(args.allow_dirty)
    run_tasks([("base", 0, 0, str(OUT / "gate"), state["commit"])], 1)
    ours = read_logits(OUT / "gate" / "base_a0_f0" / "scores.csv")
    theirs = read_logits(EXP009_RUNS / "E2_a0_f0_s42" / "scores.csv")
    diff = max(float(np.abs(ours[k] - theirs[k]).max()) for k in theirs)
    result = {"max_abs_logit_diff": diff, "tolerance": 1e-3, "passed": diff <= 1e-3, "rows": len(theirs)}
    write_report("gate_report", result, f"# EXP-015 base gate\n\nRetrained base (assignment 0, fold 0) vs EXP-009 E2 stored logits: max |diff| {diff:.2e} over {len(theirs)} rows -> {'pass' if result['passed'] else 'FAIL'}\n")
    print(result)


# --- scores ------------------------------------------------------------------------------------------


def read_logits(path):
    with open(path, newline="") as f:
        return {(r["plot_id"], r["split"]): np.array([float(r["logit_known_pulsar"]), float(r["logit_rfi"]), float(r["logit_noise"])]) for r in csv.DictReader(f)}


def run_dir(config, a, k):
    return EXP009_RUNS / f"E2_a{a}_f{k}_s{42 + 100 * a + k}" if config == "base" else RUNS / f"{config}_a{a}_f{k}"


def cnn_scores(ctx, config, assignments):
    """(val, test) arrays of pulsar log-odds, shape (len(assignments), rows), NaN where unscored."""
    n = len(ctx.records)
    val = np.full((len(assignments), n), np.nan)
    test = np.full((len(assignments), n), np.nan)
    for pos, a in enumerate(assignments):
        for k in range(5):
            for (pid, split), lg in read_logits(run_dir(config, a, k) / "scores.csv").items():
                (val if split == "val" else test)[pos, ctx.index[pid]] = pulsar_log_odds(lg)
    return val, test


def load_model(config, a=0, k=0):
    import torch

    cfg = CONFIGS[config]
    model = make_model(cfg)
    model.load_state_dict(torch.load(run_dir(config, a, k) / "best.pt", map_location="cpu", weights_only=True)["model_state_dict"])
    model.eval()
    return cfg, model


def cnn_score_fn(config, a=0, k=0):
    import torch

    cfg, model = load_model(config, a, k)

    def fn(items):
        x = torch.from_numpy(np.stack([preprocess(f, t, cfg["spec"]) for f, t, *_ in items]))
        with torch.no_grad():
            lg = torch.cat([model(b) for b in x.split(256)]).numpy()
        return pulsar_log_odds(lg)

    return fn


def dev_t(ctx, models, n_boot=N_BOOT_DEV):
    out = {}
    for pop in PRIMARY:
        res = evaluate_population(ctx.records, ctx.pops[pop], models, [], n_boot=n_boot, seed=SEED, sigma=ctx.sigma)
        out[pop] = {name: res["models"][name]["T"] for name in models}
    return out


def benchmark(ctx, score_fn, names, population="dev", tags=None):
    pop_idx, bg_idx = ctx.dev_population() if population == "dev" else ctx.final_population()
    def items(idx):
        arr = ctx.arrays(idx)
        return [(*x, tags[i]) if tags is not None else x for x, i in zip(arr, idx)]
    p1, _ = bench.run_injection(score_fn, items(bg_idx), ctx.survey[bg_idx], ctx.category[bg_idx], names)
    p2, _ = bench.run_invariance(score_fn, items(pop_idx), ctx.survey[pop_idx], ctx.category[pop_idx], names)
    acc = bench.acceptance(p1, p2, names)
    for name in names:
        bursty = {s: p1[f"{s}_noise"]["scorers"][name]["physics"]["bursty_s12"] for s in bench.SURVEYS}
        acc[name]["B_bursty"] = {"pass": all(e["low"] > 0 for e in bursty.values()), "median": {s: e["median"] for s, e in bursty.items()}}
        acc[name]["criteria_met"] = int(acc[name]["A1_sensitivity"]["pass"]) + int(acc[name]["A3_invariance"]["pass"]) + int(acc[name]["B_bursty"]["pass"])
    return {"injection": p1, "invariance": p2, "acceptance": acc}


def select(dev, acc, names, baseline_t, top=3):
    rows = []
    for n in names:
        ts = {p: dev[p][n]["value"] for p in PRIMARY}
        eligible = all(ts[p] >= baseline_t[p] - 0.02 for p in PRIMARY)
        rows.append({"name": n, "eligible": eligible, "criteria_met": acc[n]["criteria_met"], "mean_dev_T": float(np.mean(list(ts.values()))), "dev_T": ts})
    ranked = sorted(rows, key=lambda r: (-r["eligible"], -r["criteria_met"], -r["mean_dev_T"]))
    chosen = [r["name"] for r in ranked if r["eligible"]][:top]
    flagged = False
    if not chosen:
        chosen, flagged = [r["name"] for r in ranked][:top], True
    return {"ranking": ranked, "selected": chosen, "flagged_no_eligible": flagged, "baseline_dev_T": baseline_t}


def snr(v):
    return "> 35" if v is None else f"{v:.1f}"


def acc_cells(a):
    f = a["A3_invariance"]["frac_over_10"]
    return (f"{snr(a['A1_sensitivity']['snr90_noise_w0.05']['ao327'])} / {snr(a['A1_sensitivity']['snr90_noise_w0.05']['gbncc'])}",
            "pass" if a["A1_sensitivity"]["pass"] else "fail",
            f"{'pass' if a['A3_invariance']['pass'] else 'fail'} ({' / '.join(f'{100 * f[x]:.0f}%' for x in ('phase_roll_ao327', 'phase_roll_gbncc', 'freq_reverse_ao327', 'freq_reverse_gbncc'))})",
            f"{'pass' if a['B_bursty']['pass'] else 'fail'} ({a['B_bursty']['median']['ao327']:+.2f} / {a['B_bursty']['median']['gbncc']:+.2f})")


def selection_table(sel, acc, title):
    L = [f"## {title}", "", "| Rank | Name | dev T AO327 | dev T GBNCC | eligible | S/N₉₀ (AO327 / GBNCC) | A1 | A3 (roll AO / roll GB / rev AO / rev GB) | B bursty (median AO / GB) | criteria |", "|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(sel["ranking"], 1):
        c = acc_cells(acc[r["name"]])
        L.append(f"| {i} | {r['name']}{' **(selected)**' if r['name'] in sel['selected'] else ''} | {r['dev_T']['AO327 RFI']:.3f} | {r['dev_T']['GBNCC RFI']:.3f} | {'yes' if r['eligible'] else 'no'} | {c[0]} | {c[1]} | {c[2]} | {c[3]} | {r['criteria_met']}/3 |")
    return L


# --- Track A screening ---------------------------------------------------------------------------------


def cmd_screen(args):
    state = code_state(args.allow_dirty)
    ctx = Ctx()
    names = ["base", *SCREEN_CONFIGS]
    models = {c: cnn_scores(ctx, c, [0])[0] for c in names}
    dev = dev_t(ctx, models)
    acc, bench_all = {}, {}
    for c in names:
        fn = cnn_score_fn(c)
        res = benchmark(ctx, lambda items, fn=fn, c=c: {c: fn(items)}, [c])
        acc[c], bench_all[c] = res["acceptance"][c], res
        print(f"screen benchmark {c}: criteria {acc[c]['criteria_met']}", flush=True)
    sel = select(dev, acc, SCREEN_CONFIGS, {p: dev[p]["base"]["value"] for p in PRIMARY})
    times = {c: float(np.mean([json.loads((run_dir(c, 0, k) / "metadata.json").read_text())["seconds"] for k in range(5)])) for c in SCREEN_CONFIGS}
    params = {c: json.loads((run_dir(c, 0, 0) / "metadata.json").read_text())["parameters"] for c in SCREEN_CONFIGS}
    rep = {"stage": "Track A screening", "code": state, "dev_T": dev, "acceptance": acc, "selection": sel, "seconds_per_run": times, "parameters": params,
           "base_acceptance": acc["base"], "benchmark_detail": {c: {"injection": b["injection"], "invariance": b["invariance"]} for c, b in bench_all.items()}}
    L = ["# EXP-015 Track A screening (assignment 0; development data only)", "", f"Base dev T: AO327 {dev['AO327 RFI']['base']['value']:.3f}, GBNCC {dev['GBNCC RFI']['base']['value']:.3f}. Eligible = within 0.02 of base in both surveys.", ""]
    L += selection_table(sel, acc, "Ranking and selection")
    c = acc_cells(acc["base"])
    L += ["", f"Base (EXP-009 E2): S/N₉₀ {c[0]}, A1 {c[1]}, A3 {c[2]}, B {c[3]}", "", "Seconds per run (mean of 5): " + ", ".join(f"{k} {v:.0f}" for k, v in times.items()), ""]
    write_report("screen", rep, "\n".join(L) + "\n")
    print("\n".join(L))


# --- Track B ----------------------------------------------------------------------------------------------


def crossfit(exp011, baselines, ctx, X, rows):
    """Cross-fit predictions for ``rows`` (all fold rows incl. uncertain): each half scored by a model fit on the other."""
    halves = np.array([ctx.unit_half(i) for i in rows])
    out = np.full(len(ctx.records), np.nan)
    fitted = {}
    for h in (0, 1):
        fit = np.array([i for i, hh in zip(rows, halves) if hh != h and not ctx.uncertain[i]])
        if len(set(ctx.labels[fit])) < 3:
            fit = np.array([i for i in rows if not ctx.uncertain[i]])
        sc, m = exp011.fit_logistic(X[fit], ctx.labels[fit], baselines.balanced_weights(fit, ctx.records, ctx.labels), 1.0)
        fitted[h] = (sc, m)
        target = np.array([i for i, hh in zip(rows, halves) if hh == h])
        if len(target):
            out[target] = exp011.logistic_scores(sc, m, X[target])
    return out, fitted


def survey_col(ctx):
    return (ctx.survey == "gbncc").astype(float)[:, None]


_FEATURE_MEMO: dict = {}


def _features_of(f, t):
    """v1 + v2 features of one array pair, memoized by content (benchmark items repeat across candidates)."""
    key = (hash(f.tobytes()), f.shape, hash(t.tobytes()), t.shape)
    if key not in _FEATURE_MEMO:
        _FEATURE_MEMO[key] = {**image_features(f, t), **new_features(f, t)}
    return _FEATURE_MEMO[key]


def feature_items_matrix(items, set_name):
    return np.array([[_features_of(f, t)[k] for k in FEATURE_SETS[set_name]] for f, t, *_ in items])


def score_halves(exp011, halves, X, tags):
    """Score each row with the cross-fit stacker of its own half label (fit on the other half)."""
    tags = np.asarray(tags)
    out = np.empty(len(X))
    for h in (0, 1):
        m = tags == h
        if m.any():
            out[m] = exp011.logistic_scores(*halves[h], X[m])
    return out


def cmd_features(args):
    state = code_state(args.allow_dirty)
    ctx = Ctx()
    exp011, baselines = load_script("run_exp011_feature_baselines"), load_script("run_exp009_baselines")
    n = len(ctx.records)
    preds, chosen_c, fold0_models = {}, collections.defaultdict(list), {}
    for s in FEATURE_SETS:
        X = features_matrix(ctx, s)
        Xs = np.c_[X, survey_col(ctx)]
        lr_val, lr_test, tw_dev, tw_test = (np.full((3, n), np.nan) for _ in range(4))
        for pos, a in enumerate(ASSIGNMENTS):
            fold = ctx.fold[a]
            for k in range(5):
                train, val, test = baselines.within_splits(fold, ctx.uncertain, k)
                sc, m, C = exp011.tune_logistic(X, ctx.labels, ctx.records, train, val, baselines.balanced_weights)
                chosen_c[s].append(C)
                vk = np.where(fold == (k + 1) % 5)[0]
                tk = np.where(fold == k)[0]
                lr_val[pos, vk] = exp011.logistic_scores(sc, m, X[vk])
                lr_test[pos, tk] = exp011.logistic_scores(sc, m, X[tk])
                sct, mt = exp011.fit_logistic(Xs[val], ctx.labels[val], baselines.balanced_weights(val, ctx.records, ctx.labels), 1.0)
                tw_test[pos, tk] = exp011.logistic_scores(sct, mt, Xs[tk])
                cf_pred, halves = crossfit(exp011, baselines, ctx, Xs, vk)
                tw_dev[pos, vk] = cf_pred[vk]
                if a == 0 and k == 0:
                    fold0_models[s] = {"lr": (sc, m), "twin": (sct, mt), "twin_halves": halves}
        preds[f"LR_{s}"] = (lr_val, lr_test)
        preds[f"twin_{s}"] = (tw_dev, tw_test)
        print(f"features {s}: fitted", flush=True)
    dev = dev_t(ctx, {f"LR_{s}": preds[f"LR_{s}"][0] for s in FEATURE_SETS})
    acc = {}
    for s in FEATURE_SETS:
        sc, m = fold0_models[s]["lr"]
        res = benchmark(ctx, lambda items, sc=sc, m=m, s=s: {f"LR_{s}": exp011.logistic_scores(sc, m, feature_items_matrix(items, s))}, [f"LR_{s}"])
        acc[f"LR_{s}"] = res["acceptance"][f"LR_{s}"]
        print(f"features benchmark LR_{s}: criteria {acc[f'LR_{s}']['criteria_met']}", flush=True)
    sel = select(dev, acc, [f"LR_{s}" for s in FEATURE_SETS], {p: dev[p]["LR_v1"]["value"] for p in PRIMARY}, top=1)
    f_star = sel["selected"][0].split("_", 1)[1]
    np.savez(CACHE / "trackB_predictions.npz", **{f"{k}_dev": v[0] for k, v in preds.items()}, **{f"{k}_test": v[1] for k, v in preds.items()})
    rep = {"stage": "Track B features", "code": state, "dev_T": dev, "acceptance": acc, "selection": sel, "F_star": f_star, "chosen_C": {k: dict(collections.Counter(v)) for k, v in chosen_c.items()}}
    L = ["# EXP-015 Track B: features (development data only)", "", f"Selected feature set F* = **{f_star}**.", ""] + selection_table(sel, acc, "LR models by feature set")
    write_report("features", rep, "\n".join(L) + "\n")
    print("\n".join(L))


# --- Thorough stage, recommendation, final evaluation ---------------------------------------------------------------


def split_hybrid(name):
    """'hybrid_<config>_<feature set>' -> (config, feature set); configs may contain underscores."""
    config, feature_set = name[len("hybrid_"):].rsplit("_", 1)
    return config, feature_set


def cached_benchmark(kind, name, compute):
    """Benchmark results per candidate, cached under the git-ignored cache/ so a re-run skips finished work."""
    path = CACHE / "benchmarks" / f"{kind}_{name}.json"
    if path.exists():
        return json.loads(path.read_text())
    result = compute()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(jdump(result))
    return result


def hybrid_scores(ctx, exp011, baselines, config, F, assignments=ASSIGNMENTS):
    """Hybrid of a config's CNN with feature matrix F: (dev cross-fit, test) arrays, plus fold-0 stackers."""
    n = len(ctx.records)
    val, test = cnn_scores(ctx, config, assignments)
    dev_out, test_out = np.full((len(assignments), n), np.nan), np.full((len(assignments), n), np.nan)
    fold0 = {}
    for pos, a in enumerate(assignments):
        fold = ctx.fold[a]
        for k in range(5):
            vk, tk = np.where(fold == (k + 1) % 5)[0], np.where(fold == k)[0]
            cnn = np.zeros(n)
            cnn[vk], cnn[tk] = val[pos, vk], test[pos, tk]
            X = np.c_[cnn, F, survey_col(ctx)]
            fit = vk[~ctx.uncertain[vk]]
            sc, m = exp011.fit_logistic(X[fit], ctx.labels[fit], baselines.balanced_weights(fit, ctx.records, ctx.labels), 1.0)
            test_out[pos, tk] = exp011.logistic_scores(sc, m, X[tk])
            cfp, halves = crossfit(exp011, baselines, ctx, X, vk)
            dev_out[pos, vk] = cfp[vk]
            if a == 0 and k == 0:
                fold0 = {"full": (sc, m), "halves": halves}
    return dev_out, test_out, fold0


def cmd_thorough(args):
    state = code_state(args.allow_dirty)
    ctx = Ctx()
    exp011, baselines = load_script("run_exp011_feature_baselines"), load_script("run_exp009_baselines")
    selA = json.loads((OUT / "screen" / "report.json").read_text())["selection"]["selected"]
    f_star = json.loads((OUT / "features" / "report.json").read_text())["F_star"]
    run_tasks([(c, a, k, str(RUNS), state["commit"]) for c in selA for a in (1, 2) for k in range(5)], args.workers)
    tb = np.load(CACHE / "trackB_predictions.npz")
    sets = ["v1"] + ([f_star] if f_star != "v1" else [])
    cands, fold0 = {}, {}
    # features-only candidates
    cands["twin_v1"] = (tb["twin_v1_dev"], tb["twin_v1_test"])
    if f_star != "v1":
        cands[f"twin_{f_star}"] = (tb[f"twin_{f_star}_dev"], tb[f"twin_{f_star}_test"])
    cands[f"LR_{f_star}"] = (tb[f"LR_{f_star}_dev"], tb[f"LR_{f_star}_test"])
    # CNN-only and hybrids (base = EXP-009 E2, i.e. hybrid_E2 for v1)
    for c in ["base", *selA]:
        cands[f"cnn_{c}"] = cnn_scores(ctx, c, ASSIGNMENTS)
        for s in sets:
            d, t, f0 = hybrid_scores(ctx, exp011, baselines, c, features_matrix(ctx, s))
            cands[f"hybrid_{c}_{s}"] = (d, t)
            fold0[f"hybrid_{c}_{s}"] = f0
        print(f"thorough: {c} assembled", flush=True)
    # gate: our hybrid_base_v1 test scores must equal EXP-011 hybrid_E2
    with open(EXP011_ROWS, newline="") as f:
        stored = {r["plot_id"]: [float(r[f"hybrid_E2_a{a}"]) for a in ASSIGNMENTS] for r in csv.DictReader(f)}
    st = np.array([[stored[p][a] for p in ctx.plot_ids] for a in ASSIGNMENTS])
    gate = float(np.nanmax(np.abs(cands["hybrid_base_v1"][1] - st)))
    print(f"gate hybrid_base_v1 vs EXP-011 hybrid_E2: {gate:.2e}", flush=True)
    if gate > 1e-4:
        raise SystemExit("hybrid reconstruction does not match EXP-011")
    dev = dev_t(ctx, {k: v[0] for k, v in cands.items()})
    # development benchmark for every candidate (fold-0 artifacts; stacked models via cross-fit halves)
    pop_idx, _ = ctx.dev_population()
    tags = {i: ctx.unit_half(i) for i in pop_idx}
    feats0 = {}
    for s in FEATURE_SETS:
        X = features_matrix(ctx, s)
        Xs = np.c_[X, survey_col(ctx)]
        rows1 = np.where(ctx.fold[0] == DEV_FOLD)[0]
        _, halves = crossfit(exp011, baselines, ctx, Xs, rows1)
        sc, m, _ = exp011.tune_logistic(X, ctx.labels, ctx.records, *baselines.within_splits(ctx.fold[0], ctx.uncertain, 0)[:2], baselines.balanced_weights)
        feats0[s] = {"twin_halves": halves, "lr": (sc, m)}
    def make_fn(name):
        if name.startswith("twin_"):
            s = name[5:]
            hv = feats0[s]["twin_halves"]
            def fn(items):
                X = np.c_[feature_items_matrix(items, s), [[float(i[2] == "GBT")] for i in items]]
                return score_halves(exp011, hv, X, [it[3] for it in items])
            return fn
        if name.startswith("LR_"):
            s = name[3:]
            sc, m = feats0[s]["lr"]
            return lambda items: exp011.logistic_scores(sc, m, feature_items_matrix(items, s))
        if name.startswith("cnn_"):
            return cnn_score_fn(name[4:])
        c, s = split_hybrid(name)
        cfn, hv = cnn_score_fn(c), fold0[name]["halves"]
        def fn(items, cfn=cfn, hv=hv, s=s):
            X = np.c_[cfn(items), feature_items_matrix(items, s), [[float(i[2] == "GBT")] for i in items]]
            return score_halves(exp011, hv, X, [it[3] for it in items])
        return fn
    acc = {}
    for name in cands:
        res = cached_benchmark("dev", name, lambda name=name: benchmark(ctx, lambda items, fn=make_fn(name), name=name: {name: fn(items)}, [name], "dev", tags))
        acc[name] = res["acceptance"][name]
        print(f"dev benchmark {name}: criteria {acc[name]['criteria_met']}", flush=True)
    # recommendation rule
    best = {p: max(dev[p][n]["value"] for n in cands) for p in PRIMARY}
    order = lambda n: (0 if n.startswith("twin_") else 1 if n.startswith("LR_") else 2 if n.startswith("hybrid_") else 3, len(n))  # noqa: E731
    qualifying = [n for n in sorted(cands, key=order) if all(dev[p][n]["value"] >= best[p] - 0.02 for p in PRIMARY) and acc[n]["A1_sensitivity"]["pass"] and acc[n]["A3_invariance"]["pass"]]
    recommended = qualifying[0] if qualifying else (f"twin_{f_star}" if f_star != "v1" else "twin_v1")
    rec = {"best_dev_T": best, "qualifying_in_order": qualifying, "recommended": recommended, "flagged": not qualifying}
    print(f"recommended: {recommended}", flush=True)
    # final reporting: test folds and fold-0 benchmark
    test_models = {k: v[1] for k, v in cands.items()}
    contrasts = [(recommended, "twin_v1"), (recommended, "hybrid_base_v1"), (recommended, "cnn_base")] if recommended not in ("twin_v1",) else [("hybrid_base_v1", "twin_v1"), ("cnn_base", "twin_v1")]
    contrasts += [(f"hybrid_{c}_v1", "twin_v1") for c in selA] + [(f"cnn_{c}", "cnn_base") for c in selA]
    final_eval = {pop: evaluate_population(ctx.records, ctx.pops[pop], test_models, list(dict.fromkeys(contrasts)), n_boot=N_BOOT_FINAL, seed=SEED, sigma=ctx.sigma) for pop in PRIMARY}
    row_lv = {s: row_level(ctx.records, test_models, s) for s in bench.SURVEYS}
    final_bench = {}
    for name in cands:
        if name.startswith("twin_"):
            s = name[5:]
            X = np.c_[features_matrix(ctx, s), survey_col(ctx)]
            v1rows = np.where((ctx.fold[0] == DEV_FOLD) & ~ctx.uncertain)[0]
            sc, m = exp011.fit_logistic(X[v1rows], ctx.labels[v1rows], baselines.balanced_weights(v1rows, ctx.records, ctx.labels), 1.0)
            fn = lambda items, sc=sc, m=m, s=s: exp011.logistic_scores(sc, m, np.c_[feature_items_matrix(items, s), [[float(i[2] == "GBT")] for i in items]])
        elif name.startswith("hybrid_"):
            c, s = split_hybrid(name)
            cfn, (sc, m) = cnn_score_fn(c), fold0[name]["full"]
            fn = lambda items, cfn=cfn, sc=sc, m=m, s=s: exp011.logistic_scores(sc, m, np.c_[cfn(items), feature_items_matrix(items, s), [[float(i[2] == "GBT")] for i in items]])
        else:
            fn = make_fn(name)
        final_bench[name] = cached_benchmark("final", name, lambda fn=fn, name=name: benchmark(ctx, lambda items, fn=fn, name=name: {name: fn(items)}, [name], "final"))["acceptance"][name]
        print(f"final benchmark {name}: criteria {final_bench[name]['criteria_met']}", flush=True)
    rep = {"stage": "thorough + recommendation + final", "code": state, "selected_trackA": selA, "F_star": f_star, "gate_hybrid_base_v1_vs_exp011": gate,
           "dev_T": dev, "dev_acceptance": acc, "recommendation": rec, "final_test": final_eval, "final_row_level": row_lv, "final_benchmark": final_bench}
    L = ["# EXP-015 thorough stage, recommendation and final evaluation", "", f"Track A selected: {', '.join(selA)}. Track B F* = {f_star}. Gate (our hybrid_base_v1 vs EXP-011 hybrid_E2 test scores): {gate:.1e}.", "",
         f"**Recommended (development data, pre-specified rule): {recommended}**{' (flagged: no candidate qualified)' if rec['flagged'] else ''}. Qualifying in simplicity order: {', '.join(qualifying) or 'none'}.", ""]
    L += ["## Development data (selection)", "", "| Candidate | dev T AO327 | dev T GBNCC | S/N₉₀ | A1 | A3 | B bursty |", "|---|---|---|---|---|---|---|"]
    for n in sorted(cands, key=order):
        c = acc_cells(acc[n])
        L.append(f"| {n} | {dev['AO327 RFI'][n]['value']:.3f} | {dev['GBNCC RFI'][n]['value']:.3f} | {c[0]} | {c[1]} | {c[2]} | {c[3]} |")
    L += ["", "## Final reporting: test folds (3 assignments) and the fold-0 EXP-013 benchmark", ""]
    for pop in PRIMARY:
        L += [f"### {pop}", "", "| Candidate | T | W | X | FPR@90 | PR-AUC | S/N₉₀ final | A1 | A3 final | B final |", "|---|---|---|---|---|---|---|---|---|---|"]
        for n in sorted(cands, key=order):
            e, c = final_eval[pop]["models"][n], acc_cells(final_bench[n])
            f = lambda x: f"{x['value']:.3f} [{x['low']:.3f}, {x['high']:.3f}]"  # noqa: E731
            L.append(f"| {n} | {f(e['T'])} | {f(e['W'])} | {f(e['X'])} | {e['fpr_at_90']:.3f} | {e['source_pr_auc']:.3f} | {c[0]} | {c[1]} | {c[2]} | {c[3]} |")
        L += ["", "| Contrast | T | W | X |", "|---|---|---|---|"]
        for cn, cc in final_eval[pop]["contrasts"].items():
            L.append(f"| {cn} | " + " | ".join(f"{cc[s]['value']:+.3f} [{cc[s]['low']:+.3f}, {cc[s]['high']:+.3f}]" for s in ("T", "W", "X")) + " |")
        L.append("")
    write_report("thorough", rep, "\n".join(L) + "\n")
    print("\n".join(L))


# --- Track C -------------------------------------------------------------------------------------------------------------


def artifact_descriptors(f, t):
    bf, bt = np.ptp(f, axis=1) == 0, np.ptp(t, axis=1) == 0
    alt = float(bt.any() and (bt[::2].all() or bt[1::2].all()) and not bt.all())
    prof = f.mean(0)
    n = len(prof)
    peak = int(np.argmax(prof))
    ramp = abs(np.corrcoef(np.arange(n), prof)[0, 1]) if np.ptp(prof) > 0 else 0.0
    good = f[~bf] if (~bf).any() else f
    med = np.median(good, axis=1)
    return [bf.mean(), bt.mean(), alt, float(min(peak, n - 1 - peak) / n < 1 / 32), ramp,
            float(np.std(med) / (np.median(med) + 1e-9)), float(good.mean(1).max() / (np.median(good.mean(1)) + 1e-9)), f.shape[0], t.shape[0], n]


ARTIFACT_NAMES = ["blank_fvp_frac", "blank_tvp_frac", "alternating_blank_tvp", "edge_peak", "ramp", "bandpass_unevenness", "hot_row_ratio", "subbands", "subints", "phase_bins"]


def cmd_dataquality(args):
    state = code_state(args.allow_dirty)
    ctx = Ctx()
    baselines = load_script("run_exp009_baselines")
    arrays = ctx.arrays(range(len(ctx.records)))
    D = np.array([artifact_descriptors(f, t) for f, t, _ in arrays])
    table = {}
    for s in bench.SURVEYS:
        for c in ("known_pulsar", "rfi", "noise"):
            m = (ctx.survey == s) & (ctx.category == c)
            table[f"{s}_{c}"] = {name: {"mean": float(D[m, j].mean()), "median": float(np.median(D[m, j]))} for j, name in enumerate(ARTIFACT_NAMES)}
    # artifact-only forest, EXP-009 procedure, test folds over 3 assignments
    n = len(ctx.records)
    forest_test = np.full((3, n), np.nan)
    for pos, a in enumerate(ASSIGNMENTS):
        for k in range(5):
            train, val, test = baselines.within_splits(ctx.fold[a], ctx.uncertain, k)
            forest, _ = baselines.fit_forest(D, ctx.labels, ctx.records, train, val)
            forest_test[pos, test] = forest.predict_proba(D[test])[:, 0]
    art = {pop: evaluate_population(ctx.records, ctx.pops[pop], {"artifact_forest": forest_test}, [], n_boot=N_BOOT_DEV, seed=SEED, sigma=ctx.sigma)["models"]["artifact_forest"] for pop in PRIMARY}
    # RFI diversity
    rows = list(csv.DictReader(open(MANIFEST)))
    div = {}
    for s in bench.SURVEYS:
        per = [float(r["period_ms"]) for r in rows if r["survey"] == s and r["source_category"] == "rfi"]
        fam = collections.Counter(int(np.round(np.log10(p) * 20)) for p in per)  # ~12% period bins
        pr = np.array(list(fam.values())) / len(per)
        nights = {r["night"] for r in ctx.records if r["survey"] == s and r["category"] == "rfi"}
        div[s] = {"rows": len(per), "nights": len(nights), "period_families": len(fam), "effective_families": float(np.exp(-(pr * np.log(pr)).sum())), "top_family_share": float(pr.max())}
    # balance and labels
    bal = {}
    for s in bench.SURVEYS:
        for c in ("known_pulsar", "rfi", "noise"):
            m = [r for r in ctx.records if r["survey"] == s and r["category"] == c]
            units = {r["source_id"] if c == "known_pulsar" else (r["night"] if c == "rfi" else r["obs"]) for r in m}
            bal[f"{s}_{c}"] = {"rows": len(m), "units": len(units)}
    ident = {r["plot_id"]: r for r in csv.DictReader(open(IDENTITY))}
    psc_count = collections.defaultdict(collections.Counter)
    for r in rows:
        psc_count[f"{r['survey']}_{r['source_category']}"][min(int(r["psc_count"] or 0), 5)] += 1
    from src.psc_features import profile_snr
    weak = collections.Counter()
    for (f, t, _), r in zip(arrays, ctx.records):
        if r["category"] == "known_pulsar" and 10 ** profile_snr(f.mean(0)) - 1 < 5:
            weak[r["survey"]] += 1
    labels = {"psc_count_distribution": {k: dict(v) for k, v in psc_count.items()},
              "match_classes": dict(collections.Counter(ident[p]["match_class"].split()[0] for p in ident if ident[p]["match_class"])),
              "fundamental_pulsar_rows": int(sum(ident[p]["fundamental"] == "1" for p in ident)),
              "label_uncertain_rows": int(sum(ident[p]["label_uncertain"] == "1" for p in ident)),
              "weak_known_pulsar_rows_snr_lt_5": dict(weak)}
    # data requirements: interval half-width of typical AUC vs number of sources (duty_native as a fixed scorer)
    duty = -np.array([image_features(f, t)["duty_native"] for f, t, _ in arrays])[None]
    req = {}
    rng = np.random.default_rng(SEED)
    for pop in PRIMARY:
        pos, neg = ctx.pops[pop]
        srcs = sorted({ctx.records[i]["source_id"] for i in np.where(pos)[0]})
        curve = {}
        for nsrc in (10, 20, 40, len(srcs)):
            widths = []
            for _ in range(5):
                keep = set(rng.choice(srcs, size=min(nsrc, len(srcs)), replace=False))
                pm = pos & np.array([r["source_id"] in keep for r in ctx.records])
                res = evaluate_population(ctx.records, (pm, neg), {"duty": duty}, [], n_boot=200, seed=int(rng.integers(1e9)))
                widths.append((res["models"]["duty"]["T"]["high"] - res["models"]["duty"]["T"]["low"]) / 2)
            curve[nsrc] = float(np.mean(widths))
        hw = curve[len(srcs)]
        req[pop] = {"halfwidth_by_sources": curve, "sources_for_halfwidth_0.015": int(np.ceil(len(srcs) * (hw / 0.015) ** 2))}
    rep = {"stage": "Track C data quality", "code": state, "artifact_table": table, "artifact_only_forest_test_T": art, "rfi_diversity": div, "balance": bal, "labels": labels, "data_requirements": req}
    L = ["# EXP-015 Track C: data quality", "", "## Artifact-only forest (no pulse features), test folds", ""]
    for pop in PRIMARY:
        L.append(f"- {pop}: T = {art[pop]['T']['value']:.3f} [{art[pop]['T']['low']:.3f}, {art[pop]['T']['high']:.3f}]")
    L += ["", "## Class-linked artifacts (mean)", "", "| survey/class | " + " | ".join(ARTIFACT_NAMES[:7]) + " |", "|---|" + "---|" * 7]
    for k, v in table.items():
        L.append(f"| {k} | " + " | ".join(f"{v[n]['mean']:.2f}" for n in ARTIFACT_NAMES[:7]) + " |")
    L += ["", "## RFI diversity", ""] + [f"- {s}: {d['rows']} rows, {d['nights']} nights, {d['period_families']} period families, effective {d['effective_families']:.1f}, largest family {100 * d['top_family_share']:.0f}%" for s, d in div.items()]
    L += ["", "## Rows vs independent units", ""] + [f"- {k}: {v['rows']} rows, {v['units']} units" for k, v in bal.items()]
    L += ["", "## Labels", "", f"- Label-uncertain rows: {labels['label_uncertain_rows']}; fundamental pulsar rows: {labels['fundamental_pulsar_rows']}; weak known-pulsar rows (profile S/N < 5): {labels['weak_known_pulsar_rows_snr_lt_5']}",
          f"- ATNF match classes: {labels['match_classes']}", f"- Grader counts (capped at 5): {labels['psc_count_distribution']}"]
    L += ["", "## Data requirements (typical-AUC 95% half-width vs sources; duty_native as fixed scorer)", ""] + [f"- {p}: {r['halfwidth_by_sources']}; about {r['sources_for_halfwidth_0.015']} sources for a half-width of 0.015 (to resolve ~0.03 differences)" for p, r in req.items()]
    write_report("dataquality", rep, "\n".join(L) + "\n")
    print("\n".join(L))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["cache", "gate", "train", "screen", "features", "thorough", "dataquality"])
    ap.add_argument("--configs", default=",".join(SCREEN_CONFIGS))
    ap.add_argument("--assignments", default="0")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--allow-dirty", action="store_true")
    args = ap.parse_args(argv)
    {"cache": cmd_cache, "gate": cmd_gate, "train": cmd_train, "screen": cmd_screen, "features": cmd_features, "thorough": cmd_thorough, "dataquality": cmd_dataquality}[args.command](args)


if __name__ == "__main__":
    main()
