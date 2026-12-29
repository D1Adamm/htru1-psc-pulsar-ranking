#!/usr/bin/env python3
"""EXP-018 runner (experiments/exp018_retrain_protocol.md).

    python scripts/run_exp018.py cache    # features and CNN inputs of the labelled plots
    python scripts/run_exp018.py train    # 15 outer folds x 4 cross-fitted CNNs, in parallel
    python scripts/run_exp018.py report   # Stage 1 comparison

PSC_ROOT names the checkout holding the git-ignored data and frozen artifacts (default: this one).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_folds import attach_identity, fold_vector, load_candidate_records, load_folds, read_identity  # noqa: E402
from src.exp018 import model as M  # noqa: E402

ROOT = Path(os.environ.get("PSC_ROOT", REPO_ROOT))
OUT = ROOT / "data" / "processed" / "exp018"
RAW = ROOT / "data" / "psc" / "raw"
WORKERS = 8
LABELS = os.environ.get("EXP018_LABELS", "original")  # or "corrected" (Amendment 1)
STAGE1 = "stage1" if LABELS == "original" else "stage1_corrected"


def load_records() -> list[dict]:
    records = load_candidate_records(ROOT / "data/psc/psc_eval_multisurvey.csv", RAW)
    attach_identity(records, read_identity(ROOT / "data/psc/identity/source_identity_v1.csv"))
    return apply_corrections(records) if LABELS == "corrected" else records


def apply_corrections(records: list[dict]) -> list[dict]:
    """Relabel in memory from the local corrections file. The original manifest is never edited."""
    with open(OUT / "label_corrections.csv", newline="") as f:
        fixes = {r["plot_id"]: r["new_label"] for r in csv.DictReader(f)}
    for r in records:
        new = fixes.get(r["plot_id"])
        if new == "uncertain":
            r["label_uncertain"] = True
        elif new:
            r["category"], r["label_uncertain"] = new, False
    return records


def _inputs(path: str):
    return M.candidate_inputs(json.loads(Path(path).read_text()))


def build_cache(paths: list[Path], dest: Path) -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = list(pool.map(_inputs, map(str, paths), chunksize=16))
    np.savez_compressed(dest, ids=np.array([p.stem for p in paths]), features=np.array([r[0] for r in rows]), images=np.stack([r[1] for r in rows]))
    print("wrote", dest, len(rows))


def _outer(job):
    a, k = job
    dest = OUT / STAGE1 / f"a{a}_f{k}.npz"
    if dest.exists():
        return str(dest)
    records = load_records()
    cache = np.load(OUT / "labelled.npz")
    folds = np.array(fold_vector(load_folds(ROOT / "data/psc/folds/folds_v1.json"), a, [r["plot_id"] for r in records]))
    usable = np.array([not r["label_uncertain"] for r in records])
    train = np.where((folds != k) & usable)[0]
    test = np.where(folds == k)[0]
    fitted = M.fit(cache["features"][train], cache["images"][train], [records[i] for i in train], folds[train], seed=18000 + 100 * a + 10 * k)
    scores = M.predict(fitted, cache["features"][test], cache["images"][test])
    dest.parent.mkdir(exist_ok=True)
    np.savez(dest, test=test, **scores)
    return str(dest)


def cmd_train() -> None:
    with ProcessPoolExecutor(WORKERS) as pool:
        for done in pool.map(_outer, [(a, k) for a in range(3) for k in range(5)]):
            print("done", done, flush=True)


def _current(job):
    """The deployed recipe's instance a, k on its own test fold (frozen files, nothing refitted)."""
    a, k = job
    os.chdir(ROOT)
    from src.exp012.frozen import FrozenCandidate

    records = load_records()
    folds = np.array(fold_vector(load_folds(ROOT / "data/psc/folds/folds_v1.json"), a, [r["plot_id"] for r in records]))
    test = np.where(folds == k)[0]
    cand = FrozenCandidate("hybrid_area_rownorm_v1", f"a{a}_f{k}", root=ROOT / "outputs/exp012/frozen")
    arrays = []
    for i in test:
        p = json.loads((RAW / f"{records[i]['plot_id']}.json").read_text())
        arrays.append((np.asarray(p["FvP"], float), np.asarray(p["TvP"], float)))
    return a, test, cand.score(arrays, [records[i]["survey"] for i in test])["pulsar_log_odds"]


def cmd_report() -> None:
    from src.exp018.report import stage1

    records = load_records()
    scores = {n: np.full((3, len(records)), np.nan) for n in ("current", *M.MODELS)}
    with ProcessPoolExecutor(WORKERS) as pool:
        for a, test, s in pool.map(_current, [(a, k) for a in range(3) for k in range(5)]):
            scores["current"][a, test] = s
    for a in range(3):
        for k in range(5):
            z = np.load(OUT / STAGE1 / f"a{a}_f{k}.npz")
            for n in M.MODELS:
                scores[n][a, z["test"]] = z[n]
    if any(np.isnan(s).any() for s in scores.values()):
        raise SystemExit("some rows have no out-of-fold score")
    np.savez(OUT / f"{STAGE1}_scores.npz", ids=np.array([r["plot_id"] for r in records]), **scores)
    report = stage1(records, scores)
    dest = REPO_ROOT / "outputs" / "exp018" / f"{STAGE1}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "x") as f:
        json.dump(report, f, indent=1)
    print(json.dumps(report, indent=1))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=("cache", "train", "report"))
    stage = parser.parse_args().stage
    if stage == "cache":
        build_cache([RAW / f"{r['plot_id']}.json" for r in load_records()], OUT / "labelled.npz")
    else:
        {"train": cmd_train, "report": cmd_report}[stage]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
