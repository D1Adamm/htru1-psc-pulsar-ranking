#!/usr/bin/env python3
"""EXP-012 planning: minimum, recommended and ideal evaluation designs.

Planning only. Reads the committed sample-size report
(``outputs/exp012/planning/report.json``) and touches no PSC data or model.

For each design tier and survey it gives:

- unit counts for selection set A, confirmation set B, noise, and the natural sample N;
- labelled rows, expert-hours, plots to fetch and local storage;
- power for each confirmatory hypothesis (H1-H4) under two difficulty scenarios;
- the same for the single-stage fallback (all units, Holm over three H1 tests);
- which conclusions the tier can support.

**Precision model.** The SD of an AUC or paired AUC difference is modelled as
``sqrt(a / n_sources + b / n_rfi_nights)``.
- **Scenario "GBNCC-like":** ``a, b`` are fitted to the plasmode SDs of the current
  GBNCC sample (frozen out-of-fold scores, rows capped at 3 per unit). AO327's own
  plasmode sits at the AUC ceiling, which says nothing useful about new data, so
  the GBNCC fit is used for both surveys.
- **Scenario "harder":** Hanley-McNeil variance at T = 0.90, with the between-model
  correlations taken from the GBNCC plasmode.

Writes ``outputs/exp012/planning/designs.{json,md}`` and refuses to overwrite.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binom, norm

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import collection  # noqa: E402

PLANNING = REPO_ROOT / "outputs" / "exp012" / "planning"
REPORT = PLANNING / "report.json"
SURVEYS = ("gbncc", "ao327")

ALPHA = 0.025  # one-sided, every confirmatory test
MARGIN = 0.03  # H1 non-inferiority margin (owner-approved 2026-12-01)
FLOOR = 0.85  # H3 usefulness floor (owner-approved 2026-12-01)
A3_SHIFT_LIMIT, A3_UPPER_LIMIT = 0.10, 0.15  # H2: point estimate <= 10%, upper 97.5% bound <= 15%
SPLIT_A = 1 / 3  # share of units allocated to selection set A

# Alternatives at which power is reported.
H1_TRUE_DIFF = (0.0, -0.01)
H3_TRUE_T = (0.90, 0.92)
H4_TRUE_GAIN = (0.03, 0.05)
H2_TRUE_RATE = (0.05, 0.08)

# Labelling effort model (seconds per row per expert) and overheads.
SEC_PULSAR, PULSAR_SECOND_EXPERT = 15, 0.20  # one expert; a second on match classes B2/B3/C/D (about 20%)
SEC_RFI, SEC_NOISE, SEC_NATURAL = 30, 20, 25  # two blind experts each
ADJUDICATION_SHARE, SEC_ADJUDICATE = 0.10, 60  # third expert on about 10% of double-labelled rows
LOSS_FACTOR = 1.15  # rows labelled but lost (uncertain, harmonics, sidelobes, out of quota)
TRAINING_HOURS = 6.0  # guideline calibration round: 2 hours for each of 3 experts
ROWS_PER_SOURCE, ROWS_PER_RFI_NIGHT, ROWS_PER_NOISE_NIGHT = 2.5, 3, 5  # caps 3 / 3 / 5; sources average about 2.5 detections
FETCH_SPARE_PER_NIGHT = 2  # extra plots per RFI or noise night, fetched to fill shape/mask quotas
MB_PER_PLOT = 0.364  # mean size of the current raw cache (999 MB / 2,746 plots)

# Design tiers and the G5 minimums are defined once, in src/exp012/collection.py.
TIERS = collection.TIERS
G5_STAGE_B_MIN = collection.G5_MIN


def hanley_mcneil_var(a, n1, n2):
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    return (a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n2 - 1) * (q2 - a * a)) / (n1 * n2)


def fit_sd_model(plasmode, survey, key):
    """Least-squares fit of SD^2 = a / n_src + b / n_rfi over the plasmode grid."""
    X, y = [], []
    for cell, c in plasmode.items():
        n_src, n_rfi = map(int, cell.split("x"))
        c = c[survey]
        if key == "diff_e2":  # worst candidate; the dict also holds duty_native, which is not a candidate
            v = max(x for m, x in c["sd_diff_vs_hybrid_E2"].items() if m != "duty_native")
        elif key == "diff_duty":
            v = max(c["sd_diff_vs_duty_native"].values())
        else:
            v = max(x for m, x in c["sd_T"].items() if m != "duty_native")
        X.append([1 / n_src, 1 / n_rfi])
        y.append(v * v)
    X, y = np.array(X), np.array(y)
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    worst = float(np.abs(np.sqrt(X @ coef) / np.sqrt(y) - 1).max())
    return {"a": float(coef[0]), "b": float(coef[1]), "max_relative_error": worst}


def sd_from(model, n_src, n_rfi):
    return math.sqrt(model["a"] / n_src + model["b"] / n_rfi)


def duty_correlation(plasmode):
    """Correlation between a candidate's T and duty_native's T (GBNCC, 100 x 100), averaged over candidates."""
    c = plasmode["100x100"]["gbncc"]
    sd_d = c["sd_T"]["duty_native"]
    rhos = [(c["sd_T"][m] ** 2 + sd_d**2 - d**2) / (2 * c["sd_T"][m] * sd_d) for m, d in c["sd_diff_vs_duty_native"].items()]
    return float(np.mean(rhos))


def power_z(effect_over_bound, sd, alpha):
    """One-sided test: reject when estimate - 1.96*SD (at this alpha) clears the bound."""
    return float(norm.cdf(effect_over_bound / sd - norm.ppf(1 - alpha)))


def wilson_upper(k, n, alpha):
    z = norm.ppf(1 - alpha)
    p = k / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre + half) / (1 + z * z / n)


def power_h2(rate, n_units):
    """H2 passes when the point estimate <= 10% and the Wilson upper bound <= 15%.

    Each unit counts as one Bernoulli trial (within-unit correlation 1), which is conservative.
    """
    ok = [k for k in range(n_units + 1) if k / n_units <= A3_SHIFT_LIMIT and wilson_upper(k, n_units, ALPHA) <= A3_UPPER_LIMIT]
    return float(binom.cdf(max(ok), n_units, rate)) if ok else 0.0


def split(units):
    a = {k: round(v * SPLIT_A) for k, v in units.items()}
    return a, {k: units[k] - a[k] for k in units}


def hypothesis_power(n_src, n_rfi, n_noise, sd_models, rho, rho_duty, alpha_h1=ALPHA):
    out = {}
    for scenario in ("gbncc_like", "harder"):
        if scenario == "gbncc_like":
            sd_diff = sd_from(sd_models["diff_e2"], n_src, n_rfi)
            sd_t = sd_from(sd_models["T"], n_src, n_rfi)
            sd_duty = sd_from(sd_models["diff_duty"], n_src, n_rfi)
        else:
            v = hanley_mcneil_var(0.90, n_src, n_rfi)
            sd_diff = math.sqrt(2 * v * (1 - rho))
            sd_t = math.sqrt(v)
            sd_duty = None  # depends on the duty AUC; computed per alternative below
        h1 = {f"true_diff_{d:+.2f}": power_z(d + MARGIN, sd_diff, alpha_h1) for d in H1_TRUE_DIFF}
        h3 = {}
        for t in H3_TRUE_T:
            s = sd_t if scenario == "gbncc_like" else math.sqrt(hanley_mcneil_var(t, n_src, n_rfi))
            h3[f"true_T_{t:.2f}"] = power_z(t - FLOOR, s, ALPHA)
        h4 = {}
        for g in H4_TRUE_GAIN:
            if scenario == "gbncc_like":
                s = sd_duty
            else:
                va, vd = hanley_mcneil_var(0.90, n_src, n_rfi), hanley_mcneil_var(0.90 - g, n_src, n_rfi)
                s = math.sqrt(va + vd - 2 * rho_duty * math.sqrt(va * vd))
            h4[f"true_gain_{g:.2f}"] = power_z(g, s, ALPHA)
        out[scenario] = {"sd_paired_diff_vs_E2": sd_diff, "sd_T": sd_t, "H1": h1, "H3": h3, "H4": h4}
    n_units = n_src + n_rfi + n_noise
    out["H2"] = {f"true_rate_{r:.2f}": power_h2(r, n_units) for r in H2_TRUE_RATE}
    out["H2_units"] = n_units
    return out


def effort(tier):
    rows = {"pulsar": 0.0, "rfi": 0.0, "noise": 0.0, "natural": 0.0}
    fetch = 0.0
    for s in SURVEYS:
        u = tier[s]
        rows["pulsar"] += u["sources"] * ROWS_PER_SOURCE * LOSS_FACTOR
        rows["rfi"] += u["rfi_nights"] * ROWS_PER_RFI_NIGHT * LOSS_FACTOR
        rows["noise"] += u["noise_nights"] * ROWS_PER_NOISE_NIGHT * LOSS_FACTOR
        fetch += u["sources"] * 3 + u["rfi_nights"] * (ROWS_PER_RFI_NIGHT + FETCH_SPARE_PER_NIGHT) + u["noise_nights"] * (ROWS_PER_NOISE_NIGHT + FETCH_SPARE_PER_NIGHT)
    rows["natural"] = 2 * tier["natural_rows"]
    fetch += rows["natural"]
    double = rows["rfi"] + rows["noise"] + rows["natural"]
    hours = {
        "pulsar_expert": rows["pulsar"] * SEC_PULSAR * (1 + PULSAR_SECOND_EXPERT) / 3600,
        "rfi_two_experts": rows["rfi"] * SEC_RFI * 2 / 3600,
        "noise_two_experts": rows["noise"] * SEC_NOISE * 2 / 3600,
        "natural_two_experts": rows["natural"] * SEC_NATURAL * 2 / 3600,
        "adjudication": double * ADJUDICATION_SHARE * SEC_ADJUDICATE / 3600,
        "training_and_calibration": TRAINING_HOURS,
    }
    hours["total"] = sum(hours.values())
    hours["natural_share"] = hours["natural_two_experts"] + rows["natural"] * ADJUDICATION_SHARE * SEC_ADJUDICATE / 3600
    return {
        "labelled_rows": {k: round(v) for k, v in rows.items()} | {"total": round(sum(rows.values()))},
        "expert_hours": {k: round(v, 1) for k, v in hours.items()},
        "max_plots_fetched": round(fetch),
        "storage_gb": round(fetch * MB_PER_PLOT / 1024, 2),
    }


CONCLUSIONS = {
    "below_minimum": [
        "Descriptive estimates only, with wide intervals. No confirmatory claim and no evidence for switching models.",
        "Can still reveal a gross failure on new data (for example T well below 0.85, or a large artifact shift).",
    ],
    "minimum": [
        "A confirmatory result is valid wherever a hypothesis passes: low power raises the chance of an inconclusive result, not of a false claim.",
        "H2 (artifact robustness) and H3 (useful, T > 0.85) are adequately powered in both surveys if the true T is about 0.92.",
        "H1 (non-inferior to the deployed model within 0.03) has power 0.5-0.8 per survey and 0.35-0.56 for both together, so failing it is weak evidence, not evidence of inferiority.",
        "H4 (beats duty cycle) is powered for GBNCC only if the true gain is about 0.05 or more; AO327 is underpowered.",
        "Noise results span 20 nights per survey, so they are no longer single-night, but remain imprecise.",
        "Supports: 'the selected model met (or did not meet) these pre-specified criteria on independent data.' Does not support a ranking of the four candidates.",
    ],
    "recommended": [
        "Everything the minimum supports. H1 power is 0.81-0.93 for GBNCC and 0.65-0.81 for AO327; both together 0.53-0.76.",
        "An H1 failure in GBNCC is informative; in AO327 on harder data it is only weakly informative.",
        "Noise results across 40 nights per survey are no longer provisional.",
        "A natural-distribution sample (EXP-012N) gives descriptive estimates of what reviewers see in practice.",
        "Supports a switch decision (H1 and H2 pass in both surveys) and a usefulness claim (H3).",
    ],
    "ideal": [
        "Everything the recommended design supports. H1 power is 0.94-0.99 for GBNCC and 0.75-0.91 for AO327; both together 0.71-0.89.",
        "H1 at a true loss of 0.01 is powered only for GBNCC at GBNCC-like difficulty (0.80).",
        "Stratified estimates (S/N band, MSP vs normal, masking stratum) become precise enough to read, though they stay descriptive.",
        "A larger natural sample makes precision-at-budget estimates usable for reviewer guidance.",
        "AO327 at 250 sources exceeds the bright ATNF ceiling (209) and is possible only if PSC holds plots of fainter or unknown-flux pulsars.",
    ],
    "never": [
        "Ranking the four candidates at differences of about 0.01 (no feasible size resolves it).",
        "Calibrated probabilities.",
        "Claims beyond AO327 and GBNCC, or about new-pulsar discovery rates.",
    ],
}


def main():
    out_json, out_md = PLANNING / "designs.json", PLANNING / "designs.md"
    if out_json.exists() or out_md.exists():
        raise SystemExit(f"refusing to overwrite {out_json} / {out_md}")
    status = subprocess.run(["git", "status", "--porcelain", "--", "scripts/plan_exp012_designs.py", "src/exp012/collection.py"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout
    if status.strip():
        raise SystemExit("refusing to run from uncommitted planning code")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    report_bytes = REPORT.read_bytes()
    report = json.loads(report_bytes)
    plasmode = report["plasmode"]
    sd_models = {k: fit_sd_model(plasmode, "gbncc", k) for k in ("diff_e2", "T", "diff_duty")}
    rho = report["harder_data_T090"]["gbncc"]["rho_used"]
    rho_duty = duty_correlation(plasmode)

    tiers = {}
    for name, tier in TIERS.items():
        per = {}
        for s in SURVEYS:
            u = tier[s]
            a, b = split(u)
            per[s] = {
                "total": u,
                "A": a,
                "B": b,
                "stage_A_sd_paired_diff_gbncc_like": sd_from(sd_models["diff_e2"], a["sources"], a["rfi_nights"]),
                "two_stage_B": hypothesis_power(b["sources"], b["rfi_nights"], b["noise_nights"], sd_models, rho, rho_duty),
                "single_stage_holm": hypothesis_power(u["sources"], u["rfi_nights"], u["noise_nights"], sd_models, rho, rho_duty, alpha_h1=ALPHA / 3),
                "meets_G5_stage_B": all(b[k] >= G5_STAGE_B_MIN[s][k] for k in G5_STAGE_B_MIN[s]),
            }
        joint = {}
        for design in ("two_stage_B", "single_stage_holm"):
            joint[design] = {
                scen: {
                    "H1_true_diff_0": per["gbncc"][design][scen]["H1"]["true_diff_+0.00"] * per["ao327"][design][scen]["H1"]["true_diff_+0.00"],
                    "H3_true_T_0.92": per["gbncc"][design][scen]["H3"]["true_T_0.92"] * per["ao327"][design][scen]["H3"]["true_T_0.92"],
                }
                for scen in ("gbncc_like", "harder")
            }
        tiers[name] = {"surveys": per, "joint_both_surveys": joint, "natural_rows_per_survey": tier["natural_rows"], "effort": effort(tier), "conclusions": CONCLUSIONS[name]}

    result = {
        "inputs": {"code_commit": commit, "report_json_sha256": hashlib.sha256(report_bytes).hexdigest(), "alpha_one_sided": ALPHA, "margin": MARGIN, "floor": FLOOR, "split_A": SPLIT_A,
                   "sd_models_gbncc_plasmode": sd_models, "rho_vs_E2": rho, "rho_vs_duty": rho_duty, "g5_stage_B_min": G5_STAGE_B_MIN,
                   "effort_model": {"sec_pulsar": SEC_PULSAR, "pulsar_second_expert_share": PULSAR_SECOND_EXPERT, "sec_rfi": SEC_RFI, "sec_noise": SEC_NOISE,
                                    "sec_natural": SEC_NATURAL, "adjudication_share": ADJUDICATION_SHARE, "sec_adjudicate": SEC_ADJUDICATE, "loss_factor": LOSS_FACTOR,
                                    "training_hours": TRAINING_HOURS, "rows_per_source": ROWS_PER_SOURCE, "fetch_spare_per_night": FETCH_SPARE_PER_NIGHT, "mb_per_plot": MB_PER_PLOT}},
        "tiers": tiers,
        "never_supported": CONCLUSIONS["never"],
        "below_minimum": CONCLUSIONS["below_minimum"],
    }
    PLANNING.mkdir(parents=True, exist_ok=True)
    with open(out_json, "x") as f:
        f.write(json.dumps(result, indent=2, sort_keys=True) + "\n")

    pct = lambda x: f"{x:.2f}"
    L = ["# EXP-012 planning: design tiers", "",
         f"Code commit `{commit[:7]}`; derived from `report.json` (sha256 `{result['inputs']['report_json_sha256'][:12]}…`). Margin {MARGIN}, floor {FLOOR}, one-sided α {ALPHA}; A gets one third of the units.",
         "Scenario **GBNCC-like**: precision fitted to the current GBNCC plasmode (max relative fit error "
         + ", ".join(f"{k} {v['max_relative_error']:.0%}" for k, v in sd_models.items()) + "). "
         f"Scenario **harder**: Hanley–McNeil at T = 0.90, ρ vs hybrid_E2 {rho:.2f}, ρ vs duty {rho_duty:.2f}.", ""]
    for name, t in tiers.items():
        e = t["effort"]
        L += [f"## {name.capitalize()}", "", "| | GBNCC | AO327 |", "|---|---|---|"]
        g, a = t["surveys"]["gbncc"], t["surveys"]["ao327"]
        L.append(f"| pulsar sources (A / B) | {g['total']['sources']} ({g['A']['sources']} / {g['B']['sources']}) | {a['total']['sources']} ({a['A']['sources']} / {a['B']['sources']}) |")
        L.append(f"| RFI nights (A / B) | {g['total']['rfi_nights']} ({g['A']['rfi_nights']} / {g['B']['rfi_nights']}) | {a['total']['rfi_nights']} ({a['A']['rfi_nights']} / {a['B']['rfi_nights']}) |")
        L.append(f"| noise nights | {g['total']['noise_nights']} | {a['total']['noise_nights']} |")
        L.append(f"| natural sample rows (EXP-012N) | {t['natural_rows_per_survey']} | {t['natural_rows_per_survey']} |")
        L.append(f"| meets G5 for two stages | {'yes' if g['meets_G5_stage_B'] else 'no'} | {'yes' if a['meets_G5_stage_B'] else 'no'} |")
        L.append(f"| stage A resolution (SD of paired diff, GBNCC-like) | {g['stage_A_sd_paired_diff_gbncc_like']:.4f} | {a['stage_A_sd_paired_diff_gbncc_like']:.4f} |")
        for design, label in (("two_stage_B", "two-stage, set B"), ("single_stage_holm", "single-stage fallback, Holm")):
            for scen in ("gbncc_like", "harder"):
                L.append(f"| **{label}, {scen}**: H1 (Δ=0 / −0.01) | {pct(g[design][scen]['H1']['true_diff_+0.00'])} / {pct(g[design][scen]['H1']['true_diff_-0.01'])} | {pct(a[design][scen]['H1']['true_diff_+0.00'])} / {pct(a[design][scen]['H1']['true_diff_-0.01'])} |")
                L.append(f"| … H3 (T=0.90 / 0.92) | {pct(g[design][scen]['H3']['true_T_0.90'])} / {pct(g[design][scen]['H3']['true_T_0.92'])} | {pct(a[design][scen]['H3']['true_T_0.90'])} / {pct(a[design][scen]['H3']['true_T_0.92'])} |")
                L.append(f"| … H4 (gain 0.03 / 0.05) | {pct(g[design][scen]['H4']['true_gain_0.03'])} / {pct(g[design][scen]['H4']['true_gain_0.05'])} | {pct(a[design][scen]['H4']['true_gain_0.03'])} / {pct(a[design][scen]['H4']['true_gain_0.05'])} |")
            L.append(f"| … H2 (true rate 0.05 / 0.08; {g[design]['H2_units']} / {a[design]['H2_units']} units) | {pct(g[design]['H2']['true_rate_0.05'])} / {pct(g[design]['H2']['true_rate_0.08'])} | {pct(a[design]['H2']['true_rate_0.05'])} / {pct(a[design]['H2']['true_rate_0.08'])} |")
        j = t["joint_both_surveys"]["two_stage_B"]
        L += ["", f"Both surveys must pass. Joint two-stage power, H1 at Δ = 0: GBNCC-like {pct(j['gbncc_like']['H1_true_diff_0'])}, harder {pct(j['harder']['H1_true_diff_0'])}; H3 at T = 0.92: {pct(j['gbncc_like']['H3_true_T_0.92'])} / {pct(j['harder']['H3_true_T_0.92'])}.", "",
              f"**Effort:** {e['labelled_rows']['total']:,} labelled rows (pulsar {e['labelled_rows']['pulsar']:,}, RFI {e['labelled_rows']['rfi']:,}, noise {e['labelled_rows']['noise']:,}, natural {e['labelled_rows']['natural']:,}); "
              f"about **{e['expert_hours']['total']:.0f} expert-hours** (natural sample {e['expert_hours']['natural_share']:.0f}); at most {e['max_plots_fetched']:,} plots fetched, about {e['storage_gb']} GB local.", "",
              "**Supports:**", ""] + [f"- {c}" for c in t["conclusions"]] + [""]
    L += ["## Below the minimum", ""] + [f"- {c}" for c in CONCLUSIONS["below_minimum"]] + ["", "## Never supported at any size", ""] + [f"- {c}" for c in CONCLUSIONS["never"]]
    with open(out_md, "x") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
