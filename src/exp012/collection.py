"""EXP-012 data-collection workflow: PSC metadata in, sealed evaluation sets out.

This module contains **no network code**. It never fetches, grades, submits or
uploads anything. Every step works on files the operator places in
``data/exp012/`` (git-ignored) once PSC permission is documented:

1. ``build_exclusions``: everything EXP-012 must not reuse (existing plots, nights,
   pulsars, unidentified sources).
2. ``screen``: eligibility of each candidate in a PSC metadata export, using the
   pinned ATNF cross-match (``scripts/build_source_identity.py``).
3. ``targets_from_feasibility``: collection targets and design tier, from
   eligible-unit counts and committed expert-hours only.
4. Deterministic selection: units are ordered by ``sha256("EXP-012|" + key)``, so
   the choice cannot depend on anyone's judgement or on model scores, and stopping
   early leaves a random subset.
5. ``quota_select``: shape- and masking-balanced choice of RFI and noise rows, from
   array descriptors (no model).
6. ``blind_sheet`` / ``merge_labels``: blind labelling sheets for two graders plus an
   adjudicator, with Cohen's kappa.
7. ``assign_splits`` / gates / ``design_from_counts``: the A/B allocation, the data
   quality gates G2-G5 and the pre-specified fallback rule, all decided from labels,
   metadata and descriptors before any model scores a single EXP-012 row.
8. ``SplitGuard``: refuses to hand out set B before a committed stage-A selection
   record exists, or set N before a committed stage-B record exists.

The protocol is ``experiments/exp012_protocol.md``.
"""

from __future__ import annotations

import collections
import csv
import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Callable, Iterable

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = REPO_ROOT / "data" / "exp012"
SALT = "EXP-012"
NATURAL_SALT = "EXP-012N"
SURVEYS = ("ao327", "gbncc")
CLASSES = ("known_pulsar", "rfi", "noise")

# Row caps per unit, and spare plots fetched per night to fill shape/masking quotas.
CAPS = {"known_pulsar": 3, "rfi": 3, "noise": 5}
SPARES = {"rfi": 2, "noise": 2}
NIGHT_GUARD_DAYS = 1  # also exclude the adjacent UTC days of an existing night: sessions straddle midnight
SPLIT_A = 1 / 3

# Match classes accepted as a known-pulsar detection (as in EXP-009).
ACCEPTED_CLASSES = ("A", "B1", "B2", "B3", "C1")
SECOND_EXPERT_CLASSES = ("B2", "B3", "C1")  # plan: classes B2, B3 and C get a second expert
# Same sky and DM tolerance as EXP-009's strict direct match.
UNIDENTIFIED_SEP_DEG = 1.0

GRADER_LABELS = ("pulsar_like", "rfi", "noise", "uncertain")
CONFIRM_LABELS = ("confirmed", "harmonic", "sidelobe", "wrong_dm", "not_source", "uncertain")
REQUIRED_META = ("plot_id", "survey", "mjd", "ra", "dec", "period_ms", "dm")

# Design tiers (total units per survey); A gets one third, B the rest. Owner-approved 2026-12-01.
TIERS = {
    "minimum": {"gbncc": {"sources": 225, "rfi_nights": 225, "noise_nights": 20}, "ao327": {"sources": 150, "rfi_nights": 225, "noise_nights": 20}, "natural_rows": 0},
    "recommended": {"gbncc": {"sources": 300, "rfi_nights": 400, "noise_nights": 40}, "ao327": {"sources": 200, "rfi_nights": 300, "noise_nights": 40}, "natural_rows": 400},
    "ideal": {"gbncc": {"sources": 450, "rfi_nights": 600, "noise_nights": 80}, "ao327": {"sources": 250, "rfi_nights": 450, "noise_nights": 80}, "natural_rows": 800},
}
TIER_ORDER = ("ideal", "recommended", "minimum")
TIER_EXPERT_HOURS = {"minimum": 43, "recommended": 76, "ideal": 119}  # from outputs/exp012/planning/designs.md
NATURAL_EXPERT_HOURS = {"minimum": 0, "recommended": 12, "ideal": 25}
FEASIBILITY_SHARE = 0.8  # a target may use at most 80% of eligible units (losses to labels, harmonics, gates)
# Gate G5: stage-B minimum per survey for two stages; the same numbers are the single-stage minimum on all units.
G5_MIN = {"gbncc": {"sources": 150, "rfi_nights": 150}, "ao327": {"sources": 100, "rfi_nights": 150}}
SELECTION_SURVEY_MIN = {"sources": 30, "rfi_nights": 30}  # a survey below this in the selection data is ignored by the rule
A1_MIN_NOISE_ROWS = 10  # fewer A-set noise rows in a survey: the A1 gate uses EXP-013's development result instead
NATURAL_MIN_NIGHTS = 20
NATURAL_MAX_NIGHT_SHARE = 0.25  # N may take at most a quarter of a survey's eligible nights
NATURAL_ROWS_PER_NIGHT = 10
# Gate thresholds.
G2_MIN_SHAPE_MATCHED = 0.80
G3_MAX_ABS_SMD = 0.25
G3_MAX_ARTIFACT_T = 0.75
G4_MIN_KAPPA = 0.60


# ----------------------------------------------------------------------------- helpers


def stable_rank(*parts, salt: str = SALT) -> str:
    """Deterministic, judgement-free order: sha256 of the salt and the unit key."""
    return hashlib.sha256("|".join([salt, *map(str, parts)]).encode()).hexdigest()


def normalise_survey(text: str | None) -> str | None:
    t = (text or "").strip().lower()
    return {"ao327": "ao327", "ar327": "ao327", "gbncc": "gbncc"}.get(t)


def ra_degrees(text: str) -> float:
    h, m, s = (float(x) for x in str(text).split(":"))
    return 15 * (h + m / 60 + s / 3600)


def dec_degrees(text: str) -> float:
    text = str(text)
    sign = -1 if text.startswith("-") else 1
    parts = [float(x) for x in text.lstrip("+-").split(":")]
    parts += [0.0] * (3 - len(parts))
    return sign * (parts[0] + parts[1] / 60 + parts[2] / 3600)


def sky_sep_deg(ra1, dec1, ra2, dec2):
    """Small-angle separation in degrees, the same formula as build_source_identity."""
    cos_dec = np.cos(np.radians((np.asarray(dec1) + np.asarray(dec2)) / 2))
    return np.hypot(((np.asarray(ra1) - np.asarray(ra2) + 180) % 360 - 180) * cos_dec, np.asarray(dec1) - np.asarray(dec2))


def dm_strict(dm, ref_dm):
    return abs(dm - ref_dm) <= max(1.0, 0.05 * ref_dm)


def night_of(mjd) -> int:
    """EXP-009's night: the integer MJD (UTC day)."""
    return int(float(mjd))


def unit_key(row: dict) -> tuple:
    """EXP-012 unit: pulsar source, RFI night, or noise night (all per survey)."""
    if row["category"] == "known_pulsar":
        return ("source", row["source_id"])
    return (row["category"], row["survey"], int(row["night"]))


# ----------------------------------------------------------------------------- 1. exclusions


def _read_tsv(path: Path, survey: str | None) -> list[dict]:
    rows = []
    with open(path, newline="") as f:
        for parts in csv.reader(f, delimiter="\t"):
            if not parts or not parts[0].strip().isdigit():
                continue  # header or blank
            rows.append({"plot_id": parts[0].strip(), "survey": survey, "ra": parts[1], "dec": parts[2], "mjd": parts[3], "period_ms": parts[4], "dm": parts[5], "label": parts[7] if len(parts) > 7 else ""})
    return rows


def existing_rows(repo_root: Path = REPO_ROOT) -> list[dict]:
    """Every PSC row the project has already used or listed: manifests (CSV) and source exports (TSV)."""
    psc = repo_root / "data" / "psc"
    rows = []
    for path in sorted(psc.glob("*.csv")):
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                rows.append({"plot_id": r["plot_id"], "survey": normalise_survey(r.get("survey")), "ra": r.get("ra"), "dec": r.get("dec"), "mjd": r.get("mjd"),
                             "period_ms": r.get("period_ms"), "dm": r.get("dm"), "label": r.get("source_category", "")})
    for path in sorted((psc / "source").rglob("*.tsv")):
        rows += _read_tsv(path, "gbncc" if "gbncc" in path.parts else None)
    by_id = {}
    for r in rows:  # a TSV row without a survey takes it from a manifest row with the same plot ID
        if r["plot_id"] in by_id and by_id[r["plot_id"]]["survey"]:
            continue
        by_id[r["plot_id"]] = r
    return list(by_id.values())


def build_exclusions(rows: list[dict], identity_rows: list[dict]) -> dict:
    """What EXP-012 may not reuse. Rows whose survey is unknown exclude their night in every survey."""
    plot_ids = sorted({r["plot_id"] for r in rows})
    nights = set()
    for r in rows:
        if not r.get("mjd"):
            continue
        n = night_of(r["mjd"])
        for survey in ([r["survey"]] if r["survey"] else SURVEYS):
            for d in range(-NIGHT_GUARD_DAYS, NIGHT_GUARD_DAYS + 1):
                nights.add((survey, n + d))
    used = sorted({r["matched_pulsar"] for r in identity_rows if r.get("matched_pulsar")})
    unmatched_ids = {r["plot_id"] for r in identity_rows if not r.get("matched_pulsar")}
    by_id = {r["plot_id"]: r for r in rows}
    unidentified = []
    for pid in sorted(unmatched_ids):
        r = by_id.get(pid)
        if r and r.get("ra") and r.get("dm"):
            unidentified.append({"plot_id": pid, "ra_deg": ra_degrees(r["ra"]), "dec_deg": dec_degrees(r["dec"]), "dm": float(r["dm"])})
    return {
        "plot_ids": plot_ids,
        "nights": sorted([list(x) for x in nights]),
        "used_pulsars": used,
        "unidentified_sources": unidentified,
        "night_guard_days": NIGHT_GUARD_DAYS,
        "counts": {"plot_ids": len(plot_ids), "excluded_survey_nights": len(nights), "used_pulsars": len(used), "unidentified_sources": len(unidentified)},
    }


def exclusions_sha256(excl: dict) -> str:
    return hashlib.sha256(json.dumps(excl, sort_keys=True).encode()).hexdigest()


# ----------------------------------------------------------------------------- 2. screening


def parse_candidate(raw: dict) -> dict:
    """One row of the PSC metadata export (see the protocol's export schema)."""
    missing = [k for k in REQUIRED_META if not str(raw.get(k, "")).strip()]
    if missing:
        raise ValueError(f"plot {raw.get('plot_id')}: missing {missing}")
    ra, dec = str(raw["ra"]), str(raw["dec"])
    return {
        "plot_id": str(raw["plot_id"]).strip(),
        "survey": normalise_survey(raw["survey"]),
        "survey_raw": raw["survey"],
        "night": night_of(raw["mjd"]),
        "mjd": float(raw["mjd"]),
        "ra_deg": ra_degrees(ra) if ":" in ra else float(ra),
        "dec_deg": dec_degrees(dec) if ":" in dec else float(dec),
        "period_ms": float(raw["period_ms"]),
        "dm": float(raw["dm"]),
        "sigma": float(raw["sigma"]) if str(raw.get("sigma", "")).strip() else None,
        "psc_consensus": str(raw.get("psc_consensus", "")).strip().lower(),
        "psc_count": int(raw["psc_count"]) if str(raw.get("psc_count", "")).strip() else 0,
    }


def screen(cands: list[dict], excl: dict, matches: list[dict]) -> list[dict]:
    """Eligibility and role of each parsed candidate.

    ``matches[i]`` is the cross-match of ``cands[i]``: ``{"match_class", "jname", "alts"}`` as
    produced by ``build_source_identity.match_rows``. Roles: ``known_pulsar`` (accepted match to
    a not-yet-used ATNF pulsar) or ``pool`` (RFI/noise/natural frame; experts set the label).
    """
    plot_ids, nights, used = set(excl["plot_ids"]), {tuple(x) for x in excl["nights"]}, set(excl["used_pulsars"])
    un = excl["unidentified_sources"]
    un_ra = np.array([u["ra_deg"] for u in un]) if un else np.zeros(0)
    un_dec = np.array([u["dec_deg"] for u in un]) if un else np.zeros(0)
    un_dm = np.array([u["dm"] for u in un]) if un else np.zeros(0)
    out = []
    for c, m in zip(cands, matches):
        cls = (m.get("match_class") or "D").split()[0]
        names = {m.get("jname")} | set(m.get("alts") or [])
        names.discard(None)
        reason = None
        if c["survey"] not in SURVEYS:
            reason = "survey_out_of_scope"
        elif c["plot_id"] in plot_ids:
            reason = "plot_already_used"
        elif (c["survey"], c["night"]) in nights:
            reason = "night_already_used"
        elif names & used:
            reason = "pulsar_already_used"
        elif len(un) and np.any((sky_sep_deg(c["ra_deg"], c["dec_deg"], un_ra, un_dec) <= UNIDENTIFIED_SEP_DEG) & (np.abs(c["dm"] - un_dm) <= np.maximum(1.0, 0.05 * un_dm))):
            reason = "near_unidentified_existing_source"
        role = "known_pulsar" if cls in ACCEPTED_CLASSES and m.get("jname") else "pool"
        out.append(c | {"eligible": reason is None, "reason": reason, "role": role, "match_class": cls, "jname": m.get("jname") if role == "known_pulsar" else None,
                        "weak_match": role == "pool" and bool(names)})
    return out


def cross_survey_rule(rows: list[dict]) -> list[dict]:
    """A source contributes to one survey only: AO327 when it has AO327 detections, otherwise GBNCC."""
    surveys = collections.defaultdict(set)
    for r in rows:
        if r["eligible"] and r["role"] == "known_pulsar":
            surveys[r["jname"]].add(r["survey"])
    out = []
    for r in rows:
        if r["eligible"] and r["role"] == "known_pulsar" and len(surveys[r["jname"]]) > 1 and r["survey"] != "ao327":
            r = r | {"eligible": False, "reason": "source_assigned_to_ao327"}
        out.append(r)
    return out


# ----------------------------------------------------------------------------- 3. targets


def feasibility_counts(rows: list[dict], rfi_frame: Iterable[str] = ("rfi", ""), noise_frame: Iterable[str] = ("noise",)) -> dict:
    """Eligible units per survey, from screened metadata only. Aggregate numbers, no plot IDs."""
    rfi_frame, noise_frame = set(rfi_frame), set(noise_frame)
    out = {}
    for s in SURVEYS:
        el = [r for r in rows if r["eligible"] and r["survey"] == s]
        src = collections.Counter(r["jname"] for r in el if r["role"] == "known_pulsar")
        pool = [r for r in el if r["role"] == "pool" and not r["weak_match"]]
        per_night = collections.Counter(r["night"] for r in pool)
        rfi_n = collections.Counter(r["night"] for r in pool if r["psc_consensus"] in rfi_frame)
        noise_n = collections.Counter(r["night"] for r in pool if r["psc_consensus"] in noise_frame)
        out[s] = {
            "eligible_sources": len(src),
            "eligible_detections": sum(src.values()),
            "sources_with_3plus_detections": sum(v >= 3 for v in src.values()),
            "eligible_nights_any": len(per_night),
            "eligible_rfi_nights": sum(v >= CAPS["rfi"] for v in rfi_n.values()),
            "eligible_noise_nights": sum(v >= CAPS["noise"] for v in noise_n.values()),
            "pool_candidates": len(pool),
            "ungraded_candidates": sum(r["psc_count"] == 0 for r in pool),
            "median_pool_per_night": float(np.median(list(per_night.values()))) if per_night else 0.0,
        }
    return out


def targets_from_feasibility(counts: dict, expert_hours: float, natural_frame_complete: dict[str, bool]) -> dict:
    """Collection targets, decided from counts and committed expert-hours before any plot is fetched.

    Per survey and unit type: the largest tier value within 80% of the eligible units; if even the
    minimum does not fit, collect every eligible unit (the fallback rule then decides the design).
    Expert-hours cap the tier: the natural sample is dropped first, then the tier steps down.
    """
    hours_tier = next((t for t in TIER_ORDER if TIER_EXPERT_HOURS[t] - NATURAL_EXPERT_HOURS[t] <= expert_hours), None)
    hours_cap = hours_tier or "minimum"  # below the minimum's hours, aim at the minimum; labelling stops when hours run out
    targets = {}
    for s in SURVEYS:
        c = counts[s]
        avail = {"sources": c["eligible_sources"], "rfi_nights": c["eligible_rfi_nights"], "noise_nights": c["eligible_noise_nights"]}
        t, tier_of = {}, {}
        for k, n in avail.items():
            allowed = [tier for tier in TIER_ORDER if TIER_ORDER.index(tier) >= TIER_ORDER.index(hours_cap) and TIERS[tier][s][k] <= FEASIBILITY_SHARE * n]
            if allowed:
                t[k], tier_of[k] = TIERS[allowed[0]][s][k], allowed[0]
            else:
                t[k], tier_of[k] = n, "all_eligible"
        targets[s] = {"targets": t, "tier_by_unit": tier_of, "eligible": avail}
    natural = 0
    if hours_tier is not None:
        natural = TIERS[hours_tier]["natural_rows"] if expert_hours >= TIER_EXPERT_HOURS[hours_tier] else 0
    natural_by_survey = {s: (natural if natural_frame_complete.get(s) else 0) for s in SURVEYS}
    return {"hours_tier": hours_tier or "below_minimum_hours", "expert_hours": expert_hours, "surveys": targets, "natural_rows": natural_by_survey}


# ----------------------------------------------------------------------------- 4. deterministic selection


def pick_units(keys: Iterable, n: int, salt: str = SALT) -> list:
    """The first ``n`` unit keys in stable-hash order."""
    return sorted(set(keys), key=lambda k: stable_rank(*k, salt=salt) if isinstance(k, tuple) else stable_rank(k, salt=salt))[:n]


def cap_by_rank(rows: list[dict], unit_fn: Callable[[dict], tuple], cap: int, salt: str = SALT) -> list[dict]:
    """At most ``cap`` rows per unit, chosen in stable-hash order of plot ID."""
    groups = collections.defaultdict(list)
    for r in rows:
        groups[unit_fn(r)].append(r)
    out = []
    for key in sorted(groups, key=str):
        out += sorted(groups[key], key=lambda r: stable_rank(r["plot_id"], salt=salt))[:cap]
    return out


def natural_night_count(natural_rows: int, eligible_nights: int) -> int:
    """Nights to reserve for N: natural_rows / 10, at most a quarter of the eligible nights, and 0 if below 20."""
    n = min(max(NATURAL_MIN_NIGHTS, math.ceil(natural_rows / NATURAL_ROWS_PER_NIGHT)), math.floor(NATURAL_MAX_NIGHT_SHARE * eligible_nights)) if natural_rows else 0
    return n if n >= NATURAL_MIN_NIGHTS else 0


def reserve_natural_nights(nights: Iterable[tuple], n_per_survey: int) -> set:
    """Nights held out for the natural sample N, chosen before any A/B selection."""
    by_s = collections.defaultdict(list)
    for s, night in set(nights):
        by_s[s].append((s, night))
    return {k for s in by_s for k in pick_units(by_s[s], n_per_survey, salt=NATURAL_SALT)}


def natural_sample(rows_on_n_nights: list[dict], uniform_per_night: int) -> list[dict]:
    """Natural sample with known inclusion probabilities.

    Stratum K (accepted known-pulsar matches): up to 3 detections per source. Stratum R (everything
    else): ``uniform_per_night`` rows per night. Each row carries ``weight = 1 / inclusion probability``.
    """
    out = []
    k_rows = [r for r in rows_on_n_nights if r["role"] == "known_pulsar"]
    by_src = collections.defaultdict(list)
    for r in k_rows:
        by_src[(r["survey"], r["jname"])].append(r)
    for key in sorted(by_src):
        group = by_src[key]
        keep = sorted(group, key=lambda r: stable_rank(r["plot_id"], salt=NATURAL_SALT))[: CAPS["known_pulsar"]]
        out += [r | {"natural_stratum": "K", "weight": len(group) / len(keep)} for r in keep]
    by_night = collections.defaultdict(list)
    for r in rows_on_n_nights:
        if r["role"] != "known_pulsar":
            by_night[(r["survey"], r["night"])].append(r)
    for key in sorted(by_night):
        group = by_night[key]
        keep = sorted(group, key=lambda r: stable_rank(r["plot_id"], salt=NATURAL_SALT))[:uniform_per_night]
        out += [r | {"natural_stratum": "R", "weight": len(group) / len(keep)} for r in keep]
    return out


# ----------------------------------------------------------------------------- 5. shape and masking quotas


def _bin_fraction(x: float) -> str:
    return "0" if x == 0 else ("le25" if x <= 0.25 else "gt25")


def stratum_of(desc: dict) -> tuple:
    """Shape and masking stratum from artifact descriptors (``run_exp015.artifact_descriptors`` names)."""
    return (int(desc["subbands"]), int(desc["subints"]), int(desc["phase_bins"]), _bin_fraction(desc["blank_tvp_frac"]), bool(desc["alternating_blank_tvp"]), _bin_fraction(desc["blank_fvp_frac"]))


def quota_select(rows_by_night: dict, target: dict, cap: int) -> list[dict]:
    """Choose up to ``cap`` rows per night so the strata follow ``target`` (stratum -> share).

    Greedy and deterministic: nights in stable-hash order; within a night, repeatedly take the row
    whose stratum is furthest below its target share, ties broken by stable rank. Rows whose
    stratum has no target share (pulsars never show it) are taken last.
    """
    chosen, counts = [], collections.Counter()
    for night in sorted(rows_by_night, key=lambda k: stable_rank(*k) if isinstance(k, tuple) else stable_rank(k)):
        pool = sorted(rows_by_night[night], key=lambda r: stable_rank(r["plot_id"]))
        for _ in range(min(cap, len(pool))):
            total = sum(counts.values()) + 1
            best = max(pool, key=lambda r: (target.get(r["stratum"], -1.0) * total - counts[r["stratum"]], -pool.index(r)))
            pool.remove(best)
            counts[best["stratum"]] += 1
            chosen.append(best)
    return chosen


# ----------------------------------------------------------------------------- 6. blind labelling


def blind_sheet(rows: list[dict], grader: str, kind: str) -> list[dict]:
    """A grader's sheet in a grader-specific random order.

    ``kind="pool"``: RFI, noise and natural candidates mixed, with no class, set, PSC consensus or
    score. ``kind="confirm"``: known-pulsar detections with the ATNF match the expert confirms.
    """
    if kind not in ("pool", "confirm"):
        raise ValueError(kind)
    sheet = []
    for r in sorted(rows, key=lambda r: stable_rank(grader, r["plot_id"])):
        entry = {"task_id": stable_rank(grader, kind, r["plot_id"])[:12], "plot_id": r["plot_id"], "survey": r["survey"]}
        if kind == "confirm":
            entry |= {"atnf_name": r["jname"], "match_class": r["match_class"], "label": "", "notes": ""}
        else:
            entry |= {"label": "", "notes": ""}
        sheet.append(entry)
    return sheet


def cohen_kappa(a: list[str], b: list[str]) -> float:
    if len(a) != len(b) or not a:
        raise ValueError("kappa needs two equal, non-empty label lists")
    cats = sorted(set(a) | set(b))
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[c] * cb[c] for c in cats) / (n * n)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def merge_labels(g1: list[dict], g2: list[dict], adjudication: list[dict] | None = None) -> dict:
    """Combine two blind pool sheets (and an adjudication sheet, if any).

    Agreement gives the label. Disagreement goes to the adjudicator; an adjudicated ``uncertain``
    or a missing adjudication gives ``label_uncertain``. ``pulsar_like`` rows are possible
    discoveries: they go to PSC's procedure and leave EXP-012.
    """
    l1 = {r["plot_id"]: r["label"].strip().lower() for r in g1}
    l2 = {r["plot_id"]: r["label"].strip().lower() for r in g2}
    if set(l1) != set(l2):
        raise ValueError("the two sheets cover different plots")
    bad = [(p, x) for p, x in list(l1.items()) + list(l2.items()) if x not in GRADER_LABELS]
    if bad:
        raise ValueError(f"unlabelled or unknown labels: {bad[:5]}")
    survey = {r["plot_id"]: r["survey"] for r in g1}
    adj = {r["plot_id"]: r["label"].strip().lower() for r in (adjudication or [])}
    final, disagreements = {}, []
    for p in sorted(l1):
        if l1[p] == l2[p]:
            final[p] = l1[p]
        else:
            disagreements.append(p)
            final[p] = adj.get(p, "uncertain") if adj.get(p, "uncertain") in GRADER_LABELS else "uncertain"
    kappa = {s: cohen_kappa([l1[p] for p in l1 if survey[p] == s], [l2[p] for p in l1 if survey[p] == s]) for s in SURVEYS if any(survey[p] == s for p in l1)}
    return {"final": final, "disagreements": disagreements, "kappa": kappa, "adjudication_complete": all(p in adj for p in disagreements)}


# ----------------------------------------------------------------------------- 7. splits, gates, design


def assign_splits(units: list[tuple[tuple, tuple]]) -> dict:
    """Allocate units to A (first third in stable-hash order within each stratum) or B.

    ``units`` holds ``(unit_key, stratum)`` pairs, stratum = (survey, class, shape stratum).
    """
    by_stratum = collections.defaultdict(list)
    for key, stratum in units:
        by_stratum[stratum].append(key)
    out = {}
    for stratum, keys in by_stratum.items():
        ordered = sorted(set(keys), key=lambda k: stable_rank(*k))
        n_a = round(len(ordered) * SPLIT_A)
        for i, k in enumerate(ordered):
            out[k] = "A" if i < n_a else "B"
    return out


def smd(pos: np.ndarray, neg: np.ndarray) -> float:
    pooled = math.sqrt((np.var(pos, ddof=1) + np.var(neg, ddof=1)) / 2) if len(pos) > 1 and len(neg) > 1 else 0.0
    diff = float(np.mean(pos) - np.mean(neg))
    return 0.0 if pooled == 0 and diff == 0 else (math.inf if pooled == 0 else diff / pooled)


def gate_g2(pulsar_shapes: dict, rfi_shapes: set) -> dict:
    """G2: share of pulsar sources with at least one detection whose array shape appears among RFI rows."""
    matched = sum(bool(set(shapes) & rfi_shapes) for shapes in pulsar_shapes.values())
    share = matched / len(pulsar_shapes) if pulsar_shapes else 0.0
    return {"shape_matched_share": share, "passes": share >= G2_MIN_SHAPE_MATCHED}


def gate_g3_smd(desc_pos: np.ndarray, desc_neg: np.ndarray, names: list[str]) -> dict:
    values = {n: smd(desc_pos[:, j], desc_neg[:, j]) for j, n in enumerate(names)}
    return {"smd": values, "max_abs_smd": max(abs(v) for v in values.values()), "passes": all(abs(v) <= G3_MAX_ABS_SMD for v in values.values())}


def gate_g4(merge: dict) -> dict:
    ok = merge["adjudication_complete"] and all(k >= G4_MIN_KAPPA for k in merge["kappa"].values())
    return {"kappa": merge["kappa"], "adjudication_complete": merge["adjudication_complete"], "passes": ok}


def _meets(counts: dict, minimum: dict) -> bool:
    return all(counts.get(k, 0) >= v for k, v in minimum.items())


def design_from_counts(counts: dict) -> dict:
    """The pre-specified fallback rule (protocol section 9). Counts only, no scores.

    ``counts[survey] = {"A": {"sources", "rfi_nights", "noise_rows"}, "B": {...}, "noise_nights", "natural_rows"}``,
    taken after gates G1-G4 and after the matched subsample, if one was used.

    F1  every survey's B meets G5                -> two-stage, all surveys confirmatory
    F2  not F1; every survey's A+B meets G5      -> single stage (Holm over three H1 tests)
    F3  some, not all, surveys' A+B meet G5      -> confirmatory in those surveys only (F1 if their B
                                                    meets G5, else F2); the rest descriptive
    F4  no survey's A+B meets G5                 -> nothing is scored; collection continues or the
                                                    owner closes EXP-012 as descriptive
    """
    total = {s: {k: counts[s]["A"][k] + counts[s]["B"][k] for k in ("sources", "rfi_nights")} for s in SURVEYS}
    b_ok = {s: _meets(counts[s]["B"], G5_MIN[s]) for s in SURVEYS}
    t_ok = {s: _meets(total[s], G5_MIN[s]) for s in SURVEYS}
    conf = [s for s in SURVEYS if t_ok[s]]
    if all(b_ok.values()):
        rule, design = "F1", "two_stage"
    elif all(t_ok.values()):
        rule, design = "F2", "single_stage"
    elif conf:
        rule, design = "F3", "two_stage" if all(b_ok[s] for s in conf) else "single_stage"
    else:
        rule, design = "F4", "none"
    sel_data = "A" if design == "two_stage" else "A+B"
    sel_counts = {s: (counts[s]["A"] if sel_data == "A" else total[s]) for s in SURVEYS}
    selection_surveys = [s for s in SURVEYS if _meets(sel_counts[s], SELECTION_SURVEY_MIN)] if design != "none" else []
    noise = {}
    for s in SURVEYS:
        n = counts[s].get("noise_nights", 0)
        noise[s] = "none" if n == 0 else ("provisional_single_night" if n == 1 else ("limited" if n < 20 else "reported"))
    a1_source = {s: ("A" if counts[s]["A"].get("noise_rows", 0) >= A1_MIN_NOISE_ROWS else "exp013_development") for s in SURVEYS}
    return {
        "rule": rule,
        "design": design,
        "confirmatory_surveys": conf if design != "none" else [],
        "descriptive_only_surveys": [s for s in SURVEYS if s not in conf] if design != "none" else list(SURVEYS),
        "selection_data": sel_data if design != "none" else None,
        "selection_surveys": selection_surveys,
        "h1_multiplicity": "fixed_sequence_winner_only" if design == "two_stage" else ("holm_three_candidates" if design == "single_stage" else None),
        "winner_level_independently_confirmed": design == "two_stage",
        "a1_gate_backgrounds": a1_source,
        "noise_status": noise,
        "natural_sample": {s: ("run" if counts[s].get("natural_rows", 0) > 0 else "skipped") for s in SURVEYS},
        "score_anything": design != "none",
    }


def forest_oof_scores(X: np.ndarray, records: list[dict], labels: np.ndarray, uncertain: np.ndarray) -> np.ndarray:
    """Out-of-fold pulsar scores of a three-class forest, cross-validated by unit, EXP-009 procedure.

    Folds are ``int(stable_rank(unit), 16) % 5``; uncertain rows are never trained on but are scored.
    """
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location("run_exp009_baselines", REPO_ROOT / "scripts" / "run_exp009_baselines.py")
    baselines = module_from_spec(spec)
    spec.loader.exec_module(baselines)
    fold = np.array([int(stable_rank(*unit_key(r)), 16) % 5 for r in records])
    oof = np.full(len(records), np.nan)
    for k in range(5):
        train, val, test = baselines.within_splits(fold, uncertain, k)
        if not len(train) or not len(val) or not len(test):
            raise ValueError(f"fold {k} has no training, validation or test rows")
        forest, _ = baselines.fit_forest(X, labels, records, train, val)
        proba = forest.predict_proba(X[test])
        oof[test] = proba[:, list(forest.classes_).index(0)] if 0 in forest.classes_ else 0.0
    return oof


def artifact_forest_T(descriptors: np.ndarray, records: list[dict], labels: np.ndarray, uncertain: np.ndarray) -> dict:
    """G3 second half: an artifact-only forest, cross-validated by unit, EXP-009 procedure.

    Returns the typical-detection T (pulsar vs RFI) per survey.
    """
    from src.psc_source_metrics import typical_detection_auc

    oof = forest_oof_scores(descriptors, records, labels, uncertain)
    out = {}
    for s in SURVEYS:
        src = collections.defaultdict(list)
        neg = []
        for i, r in enumerate(records):
            if r["survey"] != s or uncertain[i]:
                continue
            if r["category"] == "known_pulsar":
                src[r["source_id"]].append(i)
            elif r["category"] == "rfi":
                neg.append(i)
        if src and neg:
            T = typical_detection_auc(oof, [np.array(v) for v in src.values()], np.array(neg))
            out[s] = {"T": float(T), "passes": T <= G3_MAX_ARTIFACT_T}
    return out


# ----------------------------------------------------------------------------- 8. sealed sets


def _git_committed(path: Path) -> bool:
    """True if ``path`` is tracked and identical to HEAD."""
    rel = path.resolve().relative_to(REPO_ROOT)
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(rel)], cwd=REPO_ROOT, capture_output=True).returncode == 0
    clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(rel)], cwd=REPO_ROOT).returncode == 0
    return tracked and clean


class SplitGuard:
    """Hands out sealed sets in protocol order.

    - ``A``: once the data-manifest summary is committed.
    - ``B``: only after a committed stage-A selection record that names this data manifest.
    - ``N``: only after a committed stage-B confirmatory record that names this data manifest.
    - ``P`` (EXP-012P pilot, Amendment 1): once the pilot freeze summary is committed.
    """

    REQUIRED = {"A": "summary", "B": "selection", "N": "confirmation", "P": "summary"}

    def __init__(self, manifest_path: Path, summary_path: Path, selection_path: Path, confirmation_path: Path, committed: Callable[[Path], bool] = _git_committed):
        self.manifest_path = Path(manifest_path)
        self.manifest = json.loads(self.manifest_path.read_text())
        self.manifest_sha = hashlib.sha256(self.manifest_path.read_bytes()).hexdigest()
        self.paths = {"summary": Path(summary_path), "selection": Path(selection_path), "confirmation": Path(confirmation_path)}
        self.committed = committed

    def _check(self, kind: str) -> None:
        path = self.paths[kind]
        if not path.exists() or not self.committed(path):
            raise PermissionError(f"{kind} record {path} is missing or not committed")
        record = json.loads(path.read_text())
        if record.get("data_manifest_sha256") != self.manifest_sha:
            raise PermissionError(f"{kind} record names a different data manifest")

    def plot_ids(self, stage: str) -> list[str]:
        if stage not in self.REQUIRED:
            raise ValueError(stage)
        self._check(self.REQUIRED[stage])
        return list(self.manifest["sets"][stage])
