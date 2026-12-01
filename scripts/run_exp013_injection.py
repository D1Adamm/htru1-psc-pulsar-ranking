#!/usr/bin/env python3
"""EXP-013: injection-recovery and invariance benchmark for the deployed hybrid_E2.

Follows ``experiments/exp013_injection_invariance_protocol.md``. Trains nothing and
changes no model.

  Part I   Inject synthetic pulses (width x profile S/N grid, plus narrowband and bursty
           variants) into the deployed pair's held-out noise and RFI arrays, and measure
           how each scorer recovers them.
  Part II  Apply physics-neutral and artifact edits to held-out candidates and measure
           each scorer's percentile-rank shift.

Writes only ``outputs/exp013/<name>/``, refusing to overwrite; per-candidate rows go to
the git-ignored ``rows/``.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import io
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime
from sklearn.metrics import roc_auc_score

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_folds import assert_under, attach_identity, fold_vector, load_candidate_records, read_identity, sha256_file, write_exclusive
from src.hybrid_e2 import cnn_input, pulsar_log_odds, stacker_score, survey_indicator
from src.injection import blank_every_other, blank_rows, fill_blank, freq_reverse, inject_pulse, phase_roll
from src.psc_features import IMAGE_FEATURES, image_features

MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
CACHE = REPO_ROOT / "data" / "psc" / "raw"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
MODEL_DIR = REPO_ROOT / "extension" / "models" / "hybrid_e2"
PROTOCOL = REPO_ROOT / "experiments" / "exp013_injection_invariance_protocol.md"
OUTPUT_ROOT = REPO_ROOT / "outputs" / "exp013"

SEED = 13013
WIDTHS = (0.02, 0.05, 0.10, 0.20)
SNRS = (3, 5, 8, 12, 20, 35)
PHYSICS_SNRS = (8, 12, 20)
PHYSICS_WIDTH = 0.05
N_BOOT = 1000
SCORERS = ("hybrid", "cnn", "duty_area32", "duty_native")
DIAGNOSTICS = ("profile_snr", "fvp_coherence", "fvp_coverage", "tvp_coherence", "tvp_persistence")
SURVEYS = ("ao327", "gbncc")


def code_state() -> dict:
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    status = subprocess.run(["git", "status", "--porcelain"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    return {
        "commit": commit,
        "dirty_code": [s for s in status if s[3:].startswith(("src/", "scripts/", "experiments/exp013", "extension/models/"))],
        "protected_changes": [s for s in status if s[3:].startswith(("outputs/exp009/", "outputs/exp010/", "outputs/exp011/"))],
    }


class Scorer:
    """Scores (FvP, TvP, telescope) items with every EXP-013 scorer, CNN in batches."""

    def __init__(self) -> None:
        self.session = onnxruntime.InferenceSession(str(MODEL_DIR / "cnn_e2.onnx"), providers=["CPUExecutionProvider"])
        self.stacker = json.loads((MODEL_DIR / "stacker.json").read_text())

    def score(self, items: list[tuple[np.ndarray, np.ndarray, str]]) -> dict[str, np.ndarray]:
        tensors = np.concatenate([cnn_input(f, t) for f, t, _ in items])
        logits = np.concatenate([self.session.run(["logits"], {"image": tensors[i : i + 256]})[0] for i in range(0, len(tensors), 256)])
        cnn = pulsar_log_odds(logits.astype(np.float64))
        out = {k: np.zeros(len(items)) for k in (*SCORERS, *DIAGNOSTICS)}
        for i, (f, t, telescope) in enumerate(items):
            feats = image_features(f, t)
            x = np.array([cnn[i], *[feats[k] for k in IMAGE_FEATURES], survey_indicator(telescope)])
            out["hybrid"][i] = stacker_score(self.stacker, x)
            out["cnn"][i] = cnn[i]
            out["duty_area32"][i] = -feats["duty_area32"]
            out["duty_native"][i] = -feats["duty_native"]
            for k in DIAGNOSTICS:
                out[k][i] = feats[k]
        return out


def held_out(records: list[dict]) -> list[dict]:
    folds = json.loads(FOLDS.read_text())
    fold = fold_vector(folds, 0, [r["plot_id"] for r in records])
    return [r for r, f in zip(records, fold) if f == 0 and not r["label_uncertain"]]


def load_arrays(rec: dict) -> tuple[np.ndarray, np.ndarray, str]:
    payload = json.loads((CACHE / f"{rec['plot_id']}.json").read_text())
    return np.asarray(payload["FvP"], float), np.asarray(payload["TvP"], float), payload["meta"]["telescope"]


def conditions() -> list[dict]:
    out = [{"name": f"broadband_w{w}_s{s}", "width": w, "snr": s, "band": 1.0, "time": 1.0} for w in WIDTHS for s in SNRS]
    for s in PHYSICS_SNRS:
        out.append({"name": f"narrowband_w{PHYSICS_WIDTH}_s{s}", "width": PHYSICS_WIDTH, "snr": s, "band": 0.25, "time": 1.0})
        out.append({"name": f"bursty_w{PHYSICS_WIDTH}_s{s}", "width": PHYSICS_WIDTH, "snr": s, "band": 1.0, "time": 0.20})
    return out


def snr90(aucs: dict[float, float]) -> float | None:
    """Smallest S/N at which recovery AUC reaches 0.90, linearly interpolated; None if never."""
    points = [(0.0, 0.5)] + sorted(aucs.items())
    for (s0, a0), (s1, a1) in zip(points, points[1:]):
        if a1 >= 0.90:
            return float(s1 if a1 == a0 else s0 + (0.90 - a0) * (s1 - s0) / (a1 - a0)) if a0 < 0.90 else float(s0)
    return None


def bootstrap_median(diffs: np.ndarray, rng: np.random.Generator) -> dict:
    draws = np.array([np.median(diffs[rng.integers(0, len(diffs), len(diffs))]) for _ in range(N_BOOT)])
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"median": float(np.median(diffs)), "low": float(lo), "high": float(hi), "frac_positive": float(np.mean(diffs > 0)), "n": int(len(diffs))}


def percentile_rank(reference: np.ndarray, values: np.ndarray) -> np.ndarray:
    ref = np.sort(reference)
    below = np.searchsorted(ref, values, side="left")
    upto = np.searchsorted(ref, values, side="right")
    return 100.0 * (below + 0.5 * (upto - below)) / len(ref)


def part_one(scorer: Scorer, backgrounds: list[dict]) -> tuple[dict, list[list]]:
    conds = conditions()
    arrays = [load_arrays(r) for r in backgrounds]
    base = scorer.score(arrays)
    scores = {"background": base}
    for ci, cond in enumerate(conds):
        items = []
        for bi, (f, t, tel) in enumerate(arrays):
            rng = np.random.default_rng([SEED, ci, bi])
            f2, t2, _ = inject_pulse(f, t, cond["snr"], cond["width"], rng, cond["band"], cond["time"])
            items.append((f2, t2, tel))
        scores[cond["name"]] = scorer.score(items)
        print(f"  part I: {cond['name']} done", flush=True)

    survey = np.array([r["survey"] for r in backgrounds])
    category = np.array([r["category"] for r in backgrounds])
    rng = np.random.default_rng(SEED)
    results: dict = {}
    for s in SURVEYS:
        for c in ("noise", "rfi"):
            m = (survey == s) & (category == c)
            group = {"n": int(m.sum()), "scorers": {}}
            for name in (*SCORERS, *DIAGNOSTICS):
                b = base[name][m]
                entry = {"recovery_auc": {}, "median_shift": {}, "snr90": {}}
                for w in WIDTHS:
                    aucs = {}
                    for snr in SNRS:
                        inj = scores[f"broadband_w{w}_s{snr}"][name][m]
                        aucs[snr] = float(roc_auc_score(np.r_[np.ones(len(inj)), np.zeros(len(b))], np.r_[inj, b]))
                        entry["median_shift"][f"w{w}_s{snr}"] = float(np.median(inj - b))
                    entry["recovery_auc"][f"w{w}"] = aucs
                    entry["snr90"][f"w{w}"] = snr90(aucs)
                if name in SCORERS:
                    entry["physics"] = {}
                    for snr in PHYSICS_SNRS:
                        bb = scores[f"broadband_w{PHYSICS_WIDTH}_s{snr}"][name][m]
                        for variant in ("narrowband", "bursty"):
                            vv = scores[f"{variant}_w{PHYSICS_WIDTH}_s{snr}"][name][m]
                            entry["physics"][f"{variant}_s{snr}"] = bootstrap_median(bb - vv, rng)
                group["scorers"][name] = entry
            results[f"{s}_{c}"] = group
    rows = []
    for ci, key in enumerate(["background", *[c["name"] for c in conds]]):
        for bi, rec in enumerate(backgrounds):
            rows.append([rec["plot_id"], key, *[f"{scores[key][k][bi]:.6f}" for k in (*SCORERS, *DIAGNOSTICS)]])
    return results, rows


def part_two(scorer: Scorer, population: list[dict]) -> tuple[dict, list[list]]:
    arrays = [load_arrays(r) for r in population]
    base = scorer.score(arrays)
    survey = np.array([r["survey"] for r in population])
    category = np.array([r["category"] for r in population])
    edits = {
        "phase_roll": (lambda i, f, t: phase_roll(f, t, np.random.default_rng([SEED, 7, i]).random()), lambda f, t: True, True),
        "freq_reverse": (lambda i, f, t: freq_reverse(f, t), lambda f, t: True, True),
        "fill_blank_tvp": (lambda i, f, t: (f, fill_blank(t)), lambda f, t: bool(blank_rows(t).any()), False),
        "blank_half_tvp": (lambda i, f, t: (f, blank_every_other(t)), lambda f, t: True, False),
        "fill_masked_fvp": (lambda i, f, t: (fill_blank(f), t), lambda f, t: bool(blank_rows(f).any()), False),
    }
    results: dict = {}
    rows = []
    for edit, (fn, applies, neutral) in edits.items():
        idx = [i for i, (f, t, _) in enumerate(arrays) if applies(f, t)]
        if not idx:
            continue
        edited = scorer.score([(*fn(i, arrays[i][0], arrays[i][1]), arrays[i][2]) for i in idx])
        entry = {"physics_neutral": neutral, "surveys": {}}
        for s in SURVEYS:
            sel = [k for k, i in enumerate(idx) if survey[i] == s]
            if not sel:
                continue
            per = {}
            for name in SCORERS:
                ref = base[name][survey == s]
                orig = base[name][np.array(idx)[sel]]
                new = edited[name][sel]
                shift = percentile_rank(ref, new) - percentile_rank(ref, orig)
                cats = category[np.array(idx)[sel]]
                per[name] = {
                    "n": len(sel),
                    "median_abs_shift": float(np.median(np.abs(shift))),
                    "frac_over_10": float(np.mean(np.abs(shift) > 10)),
                    "mean_shift": float(np.mean(shift)),
                    "by_class": {c: {"n": int((cats == c).sum()), "mean_shift": float(np.mean(shift[cats == c])), "frac_over_10": float(np.mean(np.abs(shift[cats == c]) > 10))} for c in ("known_pulsar", "rfi", "noise") if (cats == c).any()},
                }
            entry["surveys"][s] = per
        results[edit] = entry
        for k, i in enumerate(idx):
            rows.append([population[i]["plot_id"], edit, *[f"{base[n][i]:.6f}" for n in SCORERS], *[f"{edited[n][k]:.6f}" for n in SCORERS]])
        print(f"  part II: {edit} ({len(idx)} candidates) done", flush=True)
    return results, rows


def acceptance(p1: dict, p2: dict) -> dict:
    out = {}
    for name in SCORERS:
        a1 = {s: p1[f"{s}_noise"]["scorers"][name]["snr90"][f"w{PHYSICS_WIDTH}"] for s in SURVEYS}
        a1_pass = all(v is not None and v <= 8 for v in a1.values())
        a2 = {f"{s}_{c}_{v}": p1[f"{s}_{c}"]["scorers"][name]["physics"][f"{v}_s12"] for s in SURVEYS for c in ("noise", "rfi") for v in ("narrowband", "bursty")}
        a2_pass = all(e["low"] > 0 for e in a2.values())
        a3 = {f"{e}_{s}": p2[e]["surveys"][s][name] for e in ("phase_roll", "freq_reverse") for s in SURVEYS}
        a3_pass = all(e["median_abs_shift"] <= 5 and e["frac_over_10"] <= 0.10 for e in a3.values())
        out[name] = {
            "A1_sensitivity": {"pass": a1_pass, "snr90_noise_w0.05": a1},
            "A2_physics_ordering": {"pass": a2_pass, "failing": [k for k, e in a2.items() if e["low"] <= 0]},
            "A3_invariance": {"pass": a3_pass, "failing": [k for k, e in a3.items() if not (e["median_abs_shift"] <= 5 and e["frac_over_10"] <= 0.10)]},
        }
    return out


def fmt_snr(v) -> str:
    return "> 35" if v is None else f"{v:.1f}"


def render(report: dict) -> str:
    L = ["# EXP-013: injection-recovery and invariance benchmark", "", f"Protocol `{report['protocol']['path']}` (sha256 `{report['protocol']['sha256'][:12]}…`). Exploratory; synthetic signals in real held-out arrays.", ""]
    L += ["## Acceptance (A1 sensitivity, A2 physics ordering, A3 invariance)", "", "| Scorer | A1 | A2 | A3 |", "|---|---|---|---|"]
    for name, a in report["acceptance"].items():
        L.append(f"| {name} | {'pass' if a['A1_sensitivity']['pass'] else 'FAIL'} (S/N₉₀ AO327 {fmt_snr(a['A1_sensitivity']['snr90_noise_w0.05']['ao327'])}, GBNCC {fmt_snr(a['A1_sensitivity']['snr90_noise_w0.05']['gbncc'])}) | {'pass' if a['A2_physics_ordering']['pass'] else 'FAIL: ' + ', '.join(a['A2_physics_ordering']['failing'])} | {'pass' if a['A3_invariance']['pass'] else 'FAIL: ' + ', '.join(a['A3_invariance']['failing'])} |")
    L += ["", "## Part I: S/N₉₀ by width (broadband, persistent)", ""]
    for group, g in report["part_one"].items():
        L += [f"### {group} (n = {g['n']})", "", "| Scorer | " + " | ".join(f"w={w}" for w in WIDTHS) + " |", "|---|" + "---|" * len(WIDTHS)]
        for name, e in g["scorers"].items():
            L.append(f"| {name} | " + " | ".join(fmt_snr(e["snr90"][f"w{w}"]) for w in WIDTHS) + " |")
        L += ["", "| Scorer | " + " | ".join(f"AUC w=0.05 S/N {s}" for s in SNRS) + " |", "|---|" + "---|" * len(SNRS)]
        for name in SCORERS:
            L.append(f"| {name} | " + " | ".join(f"{g['scorers'][name]['recovery_auc']['w0.05'][s]:.2f}" for s in SNRS) + " |")
        L += ["", "| Scorer | broadband − narrowband, S/N 12 | broadband − bursty, S/N 12 |", "|---|---|---|"]
        for name in SCORERS:
            p = g["scorers"][name]["physics"]
            cell = lambda e: f"{e['median']:+.3f} [{e['low']:+.3f}, {e['high']:+.3f}], {100 * e['frac_positive']:.0f}% positive"  # noqa: E731
            L.append(f"| {name} | {cell(p['narrowband_s12'])} | {cell(p['bursty_s12'])} |")
        L.append("")
    L += ["## Part II: percentile-rank shift under edits", "", "| Edit | Survey | Scorer | n | median abs shift | > 10 points | mean shift (pulsar / RFI / noise) |", "|---|---|---|---|---|---|---|"]
    for edit, e in report["part_two"].items():
        for s, per in e["surveys"].items():
            for name, v in per.items():
                bc = v["by_class"]
                L.append(f"| {edit}{'' if e['physics_neutral'] else ' (artifact)'} | {s} | {name} | {v['n']} | {v['median_abs_shift']:.1f} | {100 * v['frac_over_10']:.0f}% | " + " / ".join(f"{bc[c]['mean_shift']:+.1f}" if c in bc else "—" for c in ("known_pulsar", "rfi", "noise")) + " |")
    return "\n".join(L) + "\n"


def csv_text(header: list[str], rows: list[list]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-dirty", action="store_true")
    args = parser.parse_args(argv)
    state = code_state()
    print(f"commit {state['commit'][:10]}, uncommitted code: {state['dirty_code'] or 'none'}")
    if state["protected_changes"]:
        print(f"protected outputs changed: {state['protected_changes']}")
        return 1
    if state["dirty_code"] and not (args.dry_run or args.allow_dirty):
        print("Refusing to run from uncommitted code.")
        return 1
    records = load_candidate_records(MANIFEST, CACHE)
    attach_identity(records, read_identity(IDENTITY))
    population = held_out(records)
    backgrounds = [r for r in population if r["category"] in ("noise", "rfi")]
    counts = collections.Counter((r["survey"], r["category"]) for r in population)
    print(f"held-out rows {len(population)}: {dict(counts)}; backgrounds {len(backgrounds)}; conditions {len(conditions())}")
    if args.dry_run:
        print("Dry run passed. Nothing computed or written.")
        return 0
    if not args.name:
        print("--name is required")
        return 1
    out_dir = OUTPUT_ROOT / args.name
    assert_under(out_dir, OUTPUT_ROOT)
    if out_dir.exists():
        print(f"Refusing to overwrite {out_dir}")
        return 1
    started = time.perf_counter()
    scorer = Scorer()
    p1, rows1 = part_one(scorer, backgrounds)
    p2, rows2 = part_two(scorer, population)
    report = {
        "experiment": "EXP-013",
        "protocol": {"path": str(PROTOCOL.relative_to(REPO_ROOT)), "sha256": sha256_file(PROTOCOL)},
        "status": "exploratory; synthetic injections into the deployed pair's held-out arrays; not independent validation",
        "model": {"onnx_sha256": hashlib.sha256((MODEL_DIR / "cnn_e2.onnx").read_bytes()).hexdigest(), "stacker_sha256": sha256_file(MODEL_DIR / "stacker.json")},
        "held_out_counts": {f"{s}_{c}": n for (s, c), n in sorted(counts.items())},
        "part_one": p1,
        "part_two": p2,
        "acceptance": acceptance(p1, p2),
    }
    metadata = {"code": state, "seed": SEED, "n_boot": N_BOOT, "python": platform.python_version(), "numpy": np.__version__, "onnxruntime": onnxruntime.__version__, "seconds": time.perf_counter() - started,
                "inputs_sha256": {"manifest": sha256_file(MANIFEST), "identity": sha256_file(IDENTITY), "folds": sha256_file(FOLDS)}}
    gitignore = OUTPUT_ROOT / ".gitignore"
    if not gitignore.exists():
        write_exclusive(gitignore, "# Per-candidate rows are PSC-derived; keep them local (DATA_USE.md).\n*/rows/\n")
    write_exclusive(out_dir / "rows" / "part_one.csv", csv_text(["plot_id", "condition", *SCORERS, *DIAGNOSTICS], rows1))
    write_exclusive(out_dir / "rows" / "part_two.csv", csv_text(["plot_id", "edit", *[f"{n}_before" for n in SCORERS], *[f"{n}_after" for n in SCORERS]], rows2))
    write_exclusive(out_dir / "report.json", json.dumps(report, indent=2, sort_keys=True) + "\n")
    write_exclusive(out_dir / "report.md", render(report))
    write_exclusive(out_dir / "metadata.json", json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    print(render(report))
    print(f"Wrote {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
