"""EXP-013 injection-recovery and invariance benchmark, for any set of scorers.

Generalizes scripts/run_exp013_injection.py (frozen protocol
experiments/exp013_injection_invariance_protocol.md) without changing it: same
backgrounds, seeds, conditions, edits and metrics. ``score_fn(items)`` takes a list of
``(FvP, TvP, telescope)`` and returns ``{scorer_name: np.ndarray}``, higher = more
pulsar-like. EXP-014 checks that this reproduces EXP-013's stored scores exactly.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
from sklearn.metrics import roc_auc_score

from src.injection import blank_every_other, blank_rows, fill_blank, freq_reverse, inject_pulse, phase_roll

SEED = 13013
WIDTHS = (0.02, 0.05, 0.10, 0.20)
SNRS = (3, 5, 8, 12, 20, 35)
PHYSICS_SNRS = (8, 12, 20)
PHYSICS_WIDTH = 0.05
N_BOOT = 1000
SURVEYS = ("ao327", "gbncc")
NEUTRAL_EDITS = ("phase_roll", "freq_reverse")

ScoreFn = Callable[[list], dict]


def conditions() -> list[dict]:
    out = [{"name": f"broadband_w{w}_s{s}", "width": w, "snr": s, "band": 1.0, "time": 1.0} for w in WIDTHS for s in SNRS]
    for s in PHYSICS_SNRS:
        out.append({"name": f"narrowband_w{PHYSICS_WIDTH}_s{s}", "width": PHYSICS_WIDTH, "snr": s, "band": 0.25, "time": 1.0})
        out.append({"name": f"bursty_w{PHYSICS_WIDTH}_s{s}", "width": PHYSICS_WIDTH, "snr": s, "band": 1.0, "time": 0.20})
    return out


def snr90(aucs: dict) -> float | None:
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


def injected_items(arrays: list, cond_index: int, cond: dict) -> list:
    items = []
    for bi, (f, t, *rest) in enumerate(arrays):
        rng = np.random.default_rng([SEED, cond_index, bi])
        f2, t2, _ = inject_pulse(f, t, cond["snr"], cond["width"], rng, cond["band"], cond["time"])
        items.append((f2, t2, *rest))  # extra per-item fields (telescope, tags) pass through
    return items


def run_injection(score_fn: ScoreFn, arrays: list, survey: np.ndarray, category: np.ndarray, names: list[str], progress=None) -> tuple[dict, dict]:
    """Part I. Returns (metrics, raw scores {condition: {name: array}})."""
    conds = conditions()
    scores = {"background": score_fn(arrays)}
    for ci, cond in enumerate(conds):
        scores[cond["name"]] = score_fn(injected_items(arrays, ci, cond))
        if progress:
            progress(cond["name"])
    rng = np.random.default_rng(SEED)
    out = {}
    for s in SURVEYS:
        for c in ("noise", "rfi"):
            m = (survey == s) & (category == c)
            if not m.any():
                continue
            group = {"n": int(m.sum()), "scorers": {}}
            for name in names:
                b = scores["background"][name][m]
                entry = {"recovery_auc": {}, "median_shift": {}, "snr90": {}, "physics": {}}
                for w in WIDTHS:
                    aucs = {}
                    for snr in SNRS:
                        inj = scores[f"broadband_w{w}_s{snr}"][name][m]
                        aucs[snr] = float(roc_auc_score(np.r_[np.ones(len(inj)), np.zeros(len(b))], np.r_[inj, b]))
                        entry["median_shift"][f"w{w}_s{snr}"] = float(np.median(inj - b))
                    entry["recovery_auc"][f"w{w}"] = aucs
                    entry["snr90"][f"w{w}"] = snr90(aucs)
                for snr in PHYSICS_SNRS:
                    bb = scores[f"broadband_w{PHYSICS_WIDTH}_s{snr}"][name][m]
                    for variant in ("narrowband", "bursty"):
                        vv = scores[f"{variant}_w{PHYSICS_WIDTH}_s{snr}"][name][m]
                        entry["physics"][f"{variant}_s{snr}"] = bootstrap_median(bb - vv, rng)
                group["scorers"][name] = entry
            out[f"{s}_{c}"] = group
    return out, scores


EDITS = {
    "phase_roll": (lambda i, f, t: phase_roll(f, t, np.random.default_rng([SEED, 7, i]).random()), lambda f, t: True),
    "freq_reverse": (lambda i, f, t: freq_reverse(f, t), lambda f, t: True),
    "fill_blank_tvp": (lambda i, f, t: (f, fill_blank(t)), lambda f, t: bool(blank_rows(t).any())),
    "blank_half_tvp": (lambda i, f, t: (f, blank_every_other(t)), lambda f, t: True),
    "fill_masked_fvp": (lambda i, f, t: (fill_blank(f), t), lambda f, t: bool(blank_rows(f).any())),
}


def run_invariance(score_fn: ScoreFn, arrays: list, survey: np.ndarray, category: np.ndarray, names: list[str]) -> tuple[dict, dict]:
    """Part II. Returns (metrics, raw {edit: (indices, edited scores)}) plus base scores under key 'base'."""
    base = score_fn(arrays)
    out, raw = {}, {"base": base}
    for edit, (fn, applies) in EDITS.items():
        idx = [i for i, (f, t, *_) in enumerate(arrays) if applies(f, t)]
        if not idx:
            continue
        edited = score_fn([(*fn(i, arrays[i][0], arrays[i][1]), *arrays[i][2:]) for i in idx])
        raw[edit] = (idx, edited)
        entry = {"physics_neutral": edit in NEUTRAL_EDITS, "surveys": {}}
        idx_arr = np.array(idx)
        for s in SURVEYS:
            sel = np.where(survey[idx_arr] == s)[0]
            if not len(sel):
                continue
            cats = category[idx_arr[sel]]
            per = {}
            for name in names:
                ref = base[name][survey == s]
                shift = percentile_rank(ref, edited[name][sel]) - percentile_rank(ref, base[name][idx_arr[sel]])
                per[name] = {
                    "n": int(len(sel)),
                    "median_abs_shift": float(np.median(np.abs(shift))),
                    "frac_over_10": float(np.mean(np.abs(shift) > 10)),
                    "mean_shift": float(np.mean(shift)),
                    "by_class": {c: {"n": int((cats == c).sum()), "mean_shift": float(np.mean(shift[cats == c])), "frac_over_10": float(np.mean(np.abs(shift[cats == c]) > 10))} for c in ("known_pulsar", "rfi", "noise") if (cats == c).any()},
                }
            entry["surveys"][s] = per
        out[edit] = entry
    return out, raw


def acceptance(p1: dict, p2: dict, names: list[str]) -> dict:
    out = {}
    for name in names:
        a1 = {s: p1[f"{s}_noise"]["scorers"][name]["snr90"][f"w{PHYSICS_WIDTH}"] for s in SURVEYS}
        a2 = {f"{s}_{c}_{v}": p1[f"{s}_{c}"]["scorers"][name]["physics"][f"{v}_s12"] for s in SURVEYS for c in ("noise", "rfi") for v in ("narrowband", "bursty")}
        a3 = {f"{e}_{s}": p2[e]["surveys"][s][name] for e in NEUTRAL_EDITS for s in SURVEYS}
        ok3 = lambda e: e["median_abs_shift"] <= 5 and e["frac_over_10"] <= 0.10  # noqa: E731
        out[name] = {
            "A1_sensitivity": {"pass": all(v is not None and v <= 8 for v in a1.values()), "snr90_noise_w0.05": a1},
            "A2_physics_ordering": {"pass": all(e["low"] > 0 for e in a2.values()), "failing": [k for k, e in a2.items() if e["low"] <= 0]},
            "A3_invariance": {"pass": all(ok3(e) for e in a3.values()), "failing": [k for k, e in a3.items() if not ok3(e)], "frac_over_10": {k: e["frac_over_10"] for k, e in a3.items()}},
        }
    return out
