"""EXP-012P pilot evaluation: the analysis in Amendment 1, sections 8, 9 and 15.

Pure functions on records and score arrays. ``scripts/exp012_pilot_evaluate.py`` loads
the sealed set, scores it once, and calls these. Nothing here trains a frozen model,
reads PSC data, or calls a score a probability.

Confirmatory family (P1, usefulness):
    the hypothesis is T > 0.85 for pulsar vs RFI, one-sided at alpha = 0.025;
    a model passes only if the lower bound (the 2.5th percentile of 10,000 paired
    cluster-bootstrap draws) exceeds 0.85 in BOTH surveys, and both surveys have the
    confirmatory role recorded at the freeze;
    models are tested in a fixed sequence, hybrid_E2 -> LR_v2 -> hybrid_area_rownorm_v1
    -> hybrid_robust_pcnn64_v1, stopping at the first model that does not pass.

Everything else is descriptive and labelled preliminary.
"""

from __future__ import annotations

import collections

import numpy as np

from src.psc_source_metrics import Population, build_population, resample_population, typical_detection_auc

SURVEYS = ("ao327", "gbncc")
SURVEY_NAMES = {"ao327": "AO327", "gbncc": "GBNCC"}
SEQUENCE = ("hybrid_E2", "LR_v2", "hybrid_area_rownorm_v1", "hybrid_robust_pcnn64_v1")
REFERENCE = "hybrid_E2"
FLOOR = 0.85
ALPHA = 0.025
N_BOOT = 10_000
SEED = 12012
LEVEL = 0.95
MARGIN = -0.03  # shown next to differences from hybrid_E2; no non-inferiority claim (section 8)
BASELINES = ("duty_native", "duty_cnn_input", "C1_row_shuffled", "metadata_forest", "artifact_forest")
A3_SHIFT_POINTS = 10  # EXP-013: share of candidates whose percentile moves by more than 10 points

POPULATIONS = (
    "pulsar_vs_rfi",  # primary
    "pulsar_vs_all_negatives",
    "pulsar_vs_noise_limited",  # 5 noise nights per survey: "limited" (v1.0 section 9.3)
    "sensitivity_uncertain_at_crowd_label",
)

WORDING = {
    "both": "Useful on independent AO327 and GBNCC data (pilot scale, crowd and single-reviewer labels; T > 0.85 in both surveys).",
    "one": "Significant in {survey} only; across surveys the result is preliminary.",
    "none": "Preliminary: T = {ao327} in AO327 and {gbncc} in GBNCC; cross-survey usefulness was not established.",
}
REQUIRED_QUALIFIERS = ("crowd plus single-reviewer labels", "not the full EXP-012 protocol")
AI_QUALIFIER = "crowd plus AI-assisted, owner-audited labels"  # Amendment 2, section 6


def qualifiers(summary: dict | None) -> tuple[str, ...]:
    """Required qualifiers; Amendment 2 replaces the label qualifier when any final label was AI-adopted."""
    if (summary or {}).get("label_sources", {}).get("ai_adopted", 0) > 0:
        return (AI_QUALIFIER,) + REQUIRED_QUALIFIERS[1:]
    return REQUIRED_QUALIFIERS


# ----------------------------------------------------------------------------- populations


def population_masks(records: list[dict], survey: str) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Positive and negative row masks for each pre-specified population in one survey.

    Primary populations use rows with ``primary`` true (the full set, or the matched
    subsample if G2/G3 failed) and never ``label_uncertain`` rows. The sensitivity
    population adds uncertain rows at their crowd label, restricted to the primary
    (survey, stratum) cells when the matched subsample is primary.
    """
    sv = np.array([r["survey"] == survey for r in records])
    cat = np.array([r["category"] for r in records])
    unc = np.array([bool(r["label_uncertain"]) for r in records])
    prim = np.array([bool(r.get("primary", False)) for r in records])
    cells = {tuple(r["stratum"]) for r in records if r.get("primary") and r["survey"] == survey}
    matched = any(not r.get("primary") and not r["label_uncertain"] for r in records)
    in_cells = np.array([(not matched) or tuple(r["stratum"]) in cells for r in records])
    base = sv & prim & ~unc
    sens = sv & ((prim & ~unc) | (unc & in_cells))
    psr = cat == "known_pulsar"
    return {
        "pulsar_vs_rfi": (base & psr, base & (cat == "rfi")),
        "pulsar_vs_all_negatives": (base & psr, base & np.isin(cat, ("rfi", "noise"))),
        "pulsar_vs_noise_limited": (base & psr, base & (cat == "noise")),
        "sensitivity_uncertain_at_crowd_label": (sens & psr, sens & (cat == "rfi")),
    }


def unit_counts(records: list[dict], masks: tuple[np.ndarray, np.ndarray]) -> dict:
    pop = build_population(records, *masks)
    return {"sources": len(pop.sources), "negative_units": len(pop.negatives), "rows": int(masks[0].sum() + masks[1].sum())}


def evaluable(pop: Population) -> bool:
    return len(pop.sources) >= 2 and len(pop.negatives) >= 2


# ----------------------------------------------------------------------------- bootstrap


def t_draws(scores: dict[str, np.ndarray], population: Population, n_boot: int = N_BOOT, seed: int = SEED) -> dict[str, np.ndarray]:
    """Typical-detection T for every scorer on the SAME cluster resamples.

    Each draw resamples pulsar sources and negative units (RFI nights, noise nights)
    with replacement, within this survey's population (v1.0, section 11).
    """
    rng = np.random.default_rng(seed)
    out = {name: np.empty(n_boot) for name in scores}
    for b in range(n_boot):
        sample = resample_population(population, rng)
        negatives = sample.negative_rows
        for name, s in scores.items():
            out[name][b] = typical_detection_auc(s, sample.sources, negatives)
    return out


def interval(point: float, draws: np.ndarray, level: float = LEVEL) -> dict:
    a = (1 - level) / 2
    low, high = np.percentile(draws, [100 * a, 100 * (1 - a)])
    return {"value": float(point), "low": float(low), "high": float(high)}


def p1_result(point: float, draws: np.ndarray) -> dict:
    """One-sided test of T > FLOOR at ALPHA: the lower bound is the ALPHA quantile of the draws."""
    lower = float(np.percentile(draws, 100 * ALPHA))
    return {"T": float(point), "lower_97_5": lower, "significant": lower > FLOOR}


def difference(point_a: float, point_b: float, draws_a: np.ndarray, draws_b: np.ndarray, level: float = LEVEL) -> dict:
    return interval(point_a - point_b, draws_a - draws_b, level)


# ----------------------------------------------------------------------------- P1 and reporting


def p1_family(per_survey: dict[str, dict[str, dict]], roles: dict[str, str]) -> list[dict]:
    """Fixed-sequence intersection-union test. ``per_survey[survey][model]`` is a ``p1_result``.

    A survey counts toward a pass only if its freeze role is ``confirmatory``. The
    sequence stops at the first model that does not pass in both surveys; later models
    are reported as not tested.
    """
    out, stopped = [], False
    for model in SEQUENCE:
        if stopped:
            out.append({"model": model, "tested": False, "passes_both": False, "surveys": {s: {"role": roles[s], "significant": None} for s in SURVEYS}})
            continue
        surveys = {}
        for s in SURVEYS:
            r = per_survey.get(s, {}).get(model)
            tested_here = roles[s] == "confirmatory" and r is not None
            surveys[s] = {"role": roles[s], **(r or {}), "significant": bool(tested_here and r["significant"])}
        both = all(surveys[s]["significant"] for s in SURVEYS)
        out.append({"model": model, "tested": True, "passes_both": both, "surveys": surveys})
        stopped = not both
    return out


def _fmt(e: dict | None) -> str:
    if not e or e.get("value") is None or not np.isfinite(e["value"]) or e.get("low") is None:
        return "not estimable"
    return f"{e['value']:.3f} [{e['low']:.3f}, {e['high']:.3f}]"


def wording(entry: dict, t_intervals: dict[str, dict | None]) -> str:
    """The sentence section 9 requires for one model. ``t_intervals[survey]`` is its descriptive T."""
    if entry["passes_both"]:
        return WORDING["both"]
    sig = [s for s in SURVEYS if entry["surveys"][s]["significant"]]
    if len(sig) == 1:
        return WORDING["one"].format(survey=SURVEY_NAMES[sig[0]])
    return WORDING["none"].format(ao327=_fmt(t_intervals.get("ao327")), gbncc=_fmt(t_intervals.get("gbncc")))


def overall_status(family: list[dict]) -> str:
    return "validated (pilot)" if any(e["passes_both"] for e in family) else "preliminary"


# ----------------------------------------------------------------------------- descriptive helpers


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float] | tuple[None, None]:
    if n == 0:
        return None, None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return float(max(0.0, centre - half)), float(min(1.0, centre + half))


def a3_shares(invariance: dict, names: list[str]) -> dict:
    """Phase-roll and frequency-reversal shares (EXP-013 A3) with Wilson 95% intervals; descriptive."""
    from src.benchmark.injection import NEUTRAL_EDITS

    out = {}
    for edit in NEUTRAL_EDITS:
        for s, per in invariance.get(edit, {}).get("surveys", {}).items():
            for name in names:
                e = per[name]
                k = int(round(e["frac_over_10"] * e["n"]))
                low, high = wilson_interval(k, e["n"])
                out.setdefault(name, {})[f"{edit}_{s}"] = {"n": e["n"], "share_over_10": e["frac_over_10"], "low": low, "high": high, "median_abs_shift": e["median_abs_shift"]}
    return out


def row_level_collapsed(scores: dict[str, np.ndarray], records: list[dict], rows: np.ndarray) -> dict:
    """Row-level binary-collapsed pulsar-vs-rest ROC-AUC and PR-AUC (for comparability with EXP-001 to EXP-003)."""
    from sklearn.metrics import average_precision_score, roc_auc_score

    y = np.array([r["category"] == "known_pulsar" for r in records], dtype=int)[rows]
    out = {}
    for name, s in scores.items():
        v = s[rows]
        ok = np.isfinite(v)
        if ok.sum() and len(set(y[ok])) == 2:
            out[name] = {"roc_auc": float(roc_auc_score(y[ok], v[ok])), "pr_auc": float(average_precision_score(y[ok], v[ok])), "n": int(ok.sum()), "n_pulsar": int(y[ok].sum())}
        else:
            out[name] = {"roc_auc": None, "pr_auc": None, "n": int(ok.sum()), "n_pulsar": int(y[ok].sum())}
    return out


def three_class(log_proba: np.ndarray, records: list[dict], rows: np.ndarray) -> dict:
    """Three-class accuracy, per-class P/R/F1/support and confusion (``src.psc_metrics.class_report``)."""
    import torch

    from src.models.three_class_head import CLASS_NAMES
    from src.psc_metrics import class_report

    labels = torch.tensor([CLASS_NAMES.index(r["category"]) for r in np.array(records, dtype=object)[rows]], dtype=torch.long)
    return class_report(torch.from_numpy(np.asarray(log_proba)[rows]), labels)


def metadata_matrix(records: list[dict]) -> tuple[np.ndarray, list[str]]:
    """Metadata forest inputs, EXP-009 ``all_metadata`` where available. Columns missing for any row are dropped."""
    from src.datasets.psc_folds import BACKENDS

    def col(key, fn=float):
        vals = []
        for r in records:
            v = r.get(key)
            try:
                vals.append(fn(float(v)))
            except (TypeError, ValueError):
                vals.append(np.nan)
        return np.array(vals)

    cols = {
        "log10_period_ms": col("period_ms", np.log10),
        "log10_dm": col("dm", lambda x: np.log10(x + 0.1)),
        "phase_bins": col("phase_bins"),
        "subbands": col("subbands"),
        "subints": col("subints"),
        "t_sample": col("t_sample"),
        "t_obs": col("t_obs"),
        "sigma": col("sigma"),
        "log10_chi2": col("chi2", lambda x: np.log10(x) if x > 0 else np.nan),
    }
    if all(r.get("backend") for r in records):
        for b in BACKENDS:
            cols[f"backend_{b}"] = np.array([float(r["backend"] == b) for r in records])
    keep = [k for k, v in cols.items() if np.all(np.isfinite(v))]
    return np.column_stack([cols[k] for k in keep]) if keep else np.empty((len(records), 0)), keep


def report_counts(records: list[dict]) -> dict:
    out = {}
    for s in SURVEYS:
        sv = [r for r in records if r["survey"] == s]
        certain = [r for r in sv if not r["label_uncertain"]]
        out[s] = {
            "rows": len(certain),
            "uncertain_rows": len(sv) - len(certain),
            "sources": len({r["source_id"] for r in certain if r["category"] == "known_pulsar"}),
            "rfi_nights": len({r["night"] for r in certain if r["category"] == "rfi"}),
            "noise_nights": len({r["night"] for r in certain if r["category"] == "noise"}),
            "routes": dict(collections.Counter(r.get("route", "") for r in certain)),
        }
    return out
