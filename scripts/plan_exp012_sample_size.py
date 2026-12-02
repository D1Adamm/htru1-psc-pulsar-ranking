#!/usr/bin/env python3
"""EXP-012 planning: how many independent units are needed, and how many could exist.

Planning only. Touches no EXP-012 data (none exists) and changes no model.

1. **Precision by design size (plasmode).** The frozen candidates' assignment-0
   out-of-fold scores (each row scored by the frozen a0_f<k> instance that did not
   train on it) stand in for "a fixed model scoring unseen data". New designs of
   ``n_src`` pulsar sources and ``n_rfi`` RFI nights are drawn with replacement from the
   current units, keeping at most 3 detections per source and 3 rows per night (the
   planned caps). For each design: the SD of every candidate's typical-detection AUC
   (T), the SD of paired differences, and how often the EXP-012 selection rule picks
   each candidate. The truth in this simulation is the current sample, where pulsar vs
   RFI is easier than in a shape-matched set, so a harder-data analytic scenario
   (Hanley-McNeil variance at T = 0.90, with the simulated between-model correlation)
   is reported next to it.
2. **Availability ceiling.** ATNF psrcat v2.9.0 pulsars that list ``gbncc`` or ``ar327``
   (the AO327 drift survey) among their detecting surveys, minus those already used.

Writes aggregate numbers only to ``outputs/exp012/planning/``.
"""

from __future__ import annotations

import collections
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import norm, rankdata

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012.frozen import CANDIDATES, SIMPLICITY_ORDER, FrozenCandidate, feature_vector

OUT = REPO_ROOT / "outputs" / "exp012" / "planning"
ATNF = REPO_ROOT / "data" / "raw" / "atnf" / "psrcat_v2.9.0.db"
SEED = 12012
B = 1000
CAP = 3
GRID_SRC = (25, 50, 100, 150, 200, 300, 400)
GRID_RFI = (50, 100, 200, 400)
MARGIN = 0.02  # tighter non-inferiority margin, shown for comparison
SELECTION_MARGIN = 0.03  # EXP-012 selection tolerance (= the confirmation margin in the plan)
ALPHA_ONE_SIDED = 0.025
POWER = 0.80
# EXP-015 development benchmark outcome, used only to apply the A1/A3 gate in the selection simulation.
PASSES_A1_A3 = {"LR_v2": True, "hybrid_E2": False, "hybrid_area_rownorm_v1": True, "hybrid_robust_pcnn64_v1": True}
BASELINES = ("duty_native",)


def load_script(name):
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def auc(pos, neg):
    """Mann-Whitney AUC with ties counted half."""
    r = rankdata(np.r_[pos, neg])
    n1 = len(pos)
    return (r[:n1].sum() - n1 * (n1 + 1) / 2) / (n1 * len(neg))


def hanley_mcneil_var(a, n1, n2):
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    return (a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n2 - 1) * (q2 - a * a)) / (n1 * n2)


def select(T):
    """EXP-012 rule on point estimates: simplest A1/A3-passing candidate within SELECTION_MARGIN of the best in both surveys."""
    best = {s: max(T[s].values()) for s in T}
    for name in SIMPLICITY_ORDER:
        if PASSES_A1_A3[name] and all(T[s][name] >= best[s] - SELECTION_MARGIN for s in T):
            return name
    return "none (keep deployed)"


SKY_DEC = {"gbncc": (-40.0, 90.0), "ao327": (-1.0, 38.0)}  # GBNCC: dec > -40 deg; AO327 drift: about -1 to +38 deg


def _dec(text):
    sign = -1.0 if text.startswith("-") else 1.0
    parts = [float(x) for x in text.lstrip("+-").split(":")]
    return sign * (parts[0] + (parts[1] if len(parts) > 1 else 0) / 60 + (parts[2] if len(parts) > 2 else 0) / 3600)


def _flux(r):
    for key in ("S400", "S350"):
        try:
            return float(r[key])
        except (KeyError, ValueError):
            pass
    return None


def availability(used):
    """Not-yet-used ATNF pulsars in each survey's sky, by catalogued 350/400 MHz flux. An upper bound on new sources."""
    recs, cur = [], {}
    for line in ATNF.read_text().splitlines():
        if line.startswith("@"):
            if cur:
                recs.append(cur)
            cur = {}
        elif line and not line.startswith("#"):
            parts = line.split()
            if len(parts) >= 2:
                cur.setdefault(parts[0], parts[1])
    if cur:
        recs.append(cur)
    recs = [r for r in recs if "DECJ" in r and "PSRJ" in r and not r.get("ASSOC", "").startswith(("GC", "XRT"))]
    for r in recs:
        try:
            r["_dec"] = _dec(r["DECJ"])
        except ValueError:
            r["_dec"] = None
    out = {}
    for survey, (lo, hi) in SKY_DEC.items():
        sky = [r for r in recs if r["_dec"] is not None and lo <= r["_dec"] <= hi]
        new = [r for r in sky if r["PSRJ"] not in used]
        other = SKY_DEC["ao327" if survey == "gbncc" else "gbncc"]
        f = [_flux(r) for r in new]
        out[survey] = {
            "sky_dec_range_deg": [lo, hi],
            "atnf_in_sky": len(sky),
            "already_used_any_survey": len(sky) - len(new),
            "not_yet_used": len(new),
            "not_yet_used_flux_ge_1mJy": sum(x is not None and x >= 1 for x in f),
            "not_yet_used_flux_ge_5mJy": sum(x is not None and x >= 5 for x in f),
            "not_yet_used_flux_unknown": sum(x is None for x in f),
            "not_yet_used_flux_ge_1mJy_also_in_other_sky": sum(1 for r, x in zip(new, f) if x is not None and x >= 1 and other[0] <= r["_dec"] <= other[1]),
            "not_yet_used_flux_ge_1mJy_msp_lt_30ms": sum(1 for r, x in zip(new, f) if x is not None and x >= 1 and (_period_ms(r) or 1e9) < 30),
            "atnf_lists_survey_as_detecting": sum(1 for r in recs if {"gbncc": "gbncc", "ao327": "ar327"}[survey] in r.get("SURVEY", "").split(",")),
        }
    return out


def _period_ms(r):
    try:
        return float(r["P0"]) * 1000
    except (KeyError, ValueError):
        try:
            return 1000 / float(r["F0"])
        except (KeyError, ValueError, ZeroDivisionError):
            return None


def main():
    if (OUT / "report.json").exists():
        raise SystemExit(f"refusing to overwrite {OUT}")
    r15 = load_script("run_exp015")
    ctx = r15.Ctx()
    n = len(ctx.records)
    loaded = ctx.arrays(range(n))
    arrays = [(f, t) for f, t, _ in loaded]
    surveys = list(ctx.survey)
    scores = {name: np.full(n, np.nan) for name in CANDIDATES}
    for name in CANDIDATES:
        for k in range(5):
            tk = np.where(ctx.fold[0] == k)[0]
            scores[name][tk] = FrozenCandidate(name, f"a0_f{k}").score([arrays[i] for i in tk], [surveys[i] for i in tk])["pulsar_log_odds"]
    v1 = np.array([feature_vector(f, t, "v1") for f, t in arrays])
    scores["duty_native"] = -v1[:, 0]  # narrower pulse ranks higher
    models = list(scores)

    rng = np.random.default_rng(SEED)
    pops = {}
    for pop, survey in (("AO327 RFI", "ao327"), ("GBNCC RFI", "gbncc")):
        pos, neg = ctx.pops[pop]
        pos = pos & ~ctx.uncertain
        by_src = collections.defaultdict(list)
        for i in np.where(pos)[0]:
            by_src[ctx.records[i]["source_id"]].append(i)
        by_night = collections.defaultdict(list)
        for i in np.where(neg)[0]:
            by_night[ctx.records[i]["night"]].append(i)
        pops[survey] = (list(by_src.values()), list(by_night.values()))

    # Precompute K capped versions of every unit so each draw is vectorized.
    K = 20
    M = len(models)
    S_all = np.array([scores[m] for m in models]).T  # (rows, models)
    prepared = {}
    for survey, (srcs, nights) in pops.items():
        src_med = np.array([[np.median(S_all[rng.choice(u, size=min(CAP, len(u)), replace=False)], axis=0) for _ in range(K)] for u in srcs])  # (units, K, M)
        night_rows = np.full((len(nights), K, CAP, M), np.nan)
        for i, u in enumerate(nights):
            for k in range(K):
                pick = rng.choice(u, size=min(CAP, len(u)), replace=False)
                night_rows[i, k, : len(pick)] = S_all[pick]
        prepared[survey] = (src_med, night_rows)

    def draw_T(survey, n_src, n_rfi):
        src_med, night_rows = prepared[survey]
        P = src_med[rng.integers(len(src_med), size=n_src), rng.integers(K, size=n_src)]  # (n_src, M)
        Nr = night_rows[rng.integers(len(night_rows), size=n_rfi), rng.integers(K, size=n_rfi)].reshape(-1, M)
        Nr = Nr[~np.isnan(Nr[:, 0])]
        return np.array([auc(P[:, j], Nr[:, j]) for j in range(M)])

    sim = {}
    current_T = {}
    for survey, (srcs, nights) in pops.items():
        current_T[survey] = {m: float(auc(np.array([np.median(scores[m][s]) for s in srcs]), scores[m][np.concatenate(nights)])) for m in models}
    designs = [(a, b) for a in GRID_SRC for b in GRID_RFI]
    selection = {}
    for n_src, n_rfi in designs:
        T = {s: np.array([draw_T(s, n_src, n_rfi) for _ in range(B)]) for s in pops}
        cell = {}
        for survey in pops:
            sd = T[survey].std(axis=0, ddof=1)
            corr = np.corrcoef(T[survey].T)
            e2 = models.index("hybrid_E2")
            cell[survey] = {
                "sd_T": dict(zip(models, sd.tolist())),
                "sd_diff_vs_hybrid_E2": {m: float(np.std(T[survey][:, j] - T[survey][:, e2], ddof=1)) for j, m in enumerate(models) if m != "hybrid_E2"},
                "sd_diff_vs_duty_native": {m: float(np.std(T[survey][:, j] - T[survey][:, models.index("duty_native")], ddof=1)) for j, m in enumerate(models) if m in CANDIDATES},
                "corr_with_hybrid_E2": {m: float(corr[j, e2]) for j, m in enumerate(models) if m in CANDIDATES and m != "hybrid_E2"},
            }
        sim[f"{n_src}x{n_rfi}"] = cell
        picks = collections.Counter(select({s: {m: T[s][b, models.index(m)] for m in CANDIDATES} for s in pops}) for b in range(B))
        selection[f"{n_src}x{n_rfi}"] = {k: v / B for k, v in picks.items()}
        print(f"design {n_src} sources x {n_rfi} RFI nights done", flush=True)

    # required sizes: SD needed for a one-sided test at ALPHA with POWER, true difference 0, margin MARGIN
    z = norm.ppf(1 - ALPHA_ONE_SIDED) + norm.ppf(POWER)
    sd_needed = MARGIN / z
    sd_needed_003 = 0.03 / z
    need = {}
    for survey in pops:
        rows = []
        for (n_src, n_rfi) in designs:
            c = sim[f"{n_src}x{n_rfi}"][survey]
            worst = max(c["sd_diff_vs_hybrid_E2"][m] for m in CANDIDATES if m != "hybrid_E2")
            rows.append({"n_src": n_src, "n_rfi": n_rfi, "worst_sd_diff_vs_E2": worst, "meets": bool(worst <= sd_needed)})
        need[survey] = rows

    # harder-data analytic scenario: Hanley-McNeil at T = 0.90 with the simulated correlation
    hard = {}
    for survey in pops:
        # AO327 sits at the AUC ceiling in the current sample, which makes its correlation uninformative; use GBNCC's.
        rho = np.mean([sim["100x100"]["gbncc"]["corr_with_hybrid_E2"][m] for m in CANDIDATES if m != "hybrid_E2"])
        hard[survey] = {"rho_used": float(rho), "designs": {}}
        for n_src, n_rfi in designs:
            v = hanley_mcneil_var(0.90, n_src, n_rfi)
            hard[survey]["designs"][f"{n_src}x{n_rfi}"] = {"sd_T": float(np.sqrt(v)), "sd_diff": float(np.sqrt(2 * v * (1 - rho))), "meets": bool(np.sqrt(2 * v * (1 - rho)) <= sd_needed)}

    ident = list(csv.DictReader(open(r15.IDENTITY)))
    used = {r["matched_pulsar"] for r in ident if r["matched_pulsar"]}
    avail = availability(used)
    current_units = {s: {"pulsar_sources": len(pops[s][0]), "rfi_nights": len(pops[s][1])} for s in pops}

    report = {"seed": SEED, "draws": B, "cap_rows_per_unit": CAP, "margin": MARGIN, "selection_margin": SELECTION_MARGIN, "alpha_one_sided": ALPHA_ONE_SIDED, "power": POWER,
              "sd_needed_for_margin": sd_needed, "sd_needed_for_margin_0.03": sd_needed_003, "current_units": current_units, "current_sample_T": current_T,
              "plasmode": sim, "selection_probabilities": selection, "meets_noninferiority_precision": need,
              "harder_data_T090": hard, "availability_atnf_v2_9_0": avail}
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "report.json", "x") as f:
        f.write(json.dumps(report, indent=2, sort_keys=True, default=lambda o: o.item()) + "\n")

    L = ["# EXP-012 planning: sample size and availability", "",
         f"Plasmode from the frozen candidates' assignment-0 out-of-fold scores; {B} draws per design; at most {CAP} detections per source and {CAP} rows per RFI night.",
         f"Non-inferiority margin {MARGIN}, one-sided alpha {ALPHA_ONE_SIDED}, power {POWER:.0%}, true difference 0: the SD of a paired difference must be at most **{sd_needed:.4f}** (margin 0.03: {sd_needed_003:.4f}).", "",
         "## Current units (pulsar vs RFI populations, uncertain excluded)", ""]
    L += [f"- {s}: {u['pulsar_sources']} pulsar sources, {u['rfi_nights']} RFI nights" for s, u in current_units.items()]
    L += ["", "## SD of typical AUC T and of paired differences vs hybrid_E2 (plasmode, current-sample difficulty)", ""]
    for survey in pops:
        L += [f"### {survey}", "", "| sources × RFI nights | SD T hybrid_E2 | SD T duty | worst SD diff vs hybrid_E2 | meets? | hard-data SD diff (T=0.90) | meets? |", "|---|---|---|---|---|---|---|"]
        for (n_src, n_rfi) in designs:
            c = sim[f"{n_src}x{n_rfi}"][survey]
            w = max(c["sd_diff_vs_hybrid_E2"][m] for m in CANDIDATES if m != "hybrid_E2")
            h = hard[survey]["designs"][f"{n_src}x{n_rfi}"]
            L.append(f"| {n_src} × {n_rfi} | {c['sd_T']['hybrid_E2']:.4f} | {c['sd_T']['duty_native']:.4f} | {w:.4f} | {'yes' if w <= sd_needed else 'no'} | {h['sd_diff']:.4f} | {'yes' if h['meets'] else 'no'} |")
        L.append("")
    L += [f"## How often the selection rule (margin {SELECTION_MARGIN}) picks each candidate (plasmode)", "", "| sources × RFI nights | " + " | ".join(SIMPLICITY_ORDER) + " | none |", "|---|" + "---|" * (len(SIMPLICITY_ORDER) + 1)]
    for key, p in selection.items():
        L.append(f"| {key.replace('x', ' × ')} | " + " | ".join(f"{p.get(m, 0):.2f}" for m in SIMPLICITY_ORDER) + f" | {p.get('none (keep deployed)', 0):.2f} |")
    L += ["", "## Availability ceiling (ATNF psrcat v2.9.0; not-yet-used = not matched in any EXP-009 survey)", "", "| | GBNCC | AO327 |", "|---|---|---|"]
    for key in avail["gbncc"]:
        L.append(f"| {key.replace('_', ' ')} | {avail['gbncc'][key]} | {avail['ao327'][key]} |")
    L += ["", "Current-sample T (truth in the plasmode): " + "; ".join(f"{s}: " + ", ".join(f"{m} {v:.3f}" for m, v in current_T[s].items()) for s in current_T)]
    (OUT / "report.md").open("x").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
