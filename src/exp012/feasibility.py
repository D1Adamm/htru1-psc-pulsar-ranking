"""EXP-012 known-pulsar feasibility audit: how many unused sources each eligibility policy allows.

Read-only and score-blind. It never imports rows into the pilot tracker, never fetches a plot,
never computes a model score and changes no protocol. Input is complete PSC Known/New Pulsars
listings (git-ignored), the project's earlier rows (``collection.existing_rows``), the EXP-009
source identities and the EXP-012P pilot's selected rows. Output is aggregate counts.

Policies compared (all require an accepted ATNF match to a pulsar no earlier experiment used,
listed or left unidentified nearby, and a plot no earlier experiment used):

- ``P1_strict``: the current rule. The night, with its adjacent days, was used by no earlier
  experiment.
- ``P2_obs``: shared nights allowed. No earlier row comes from the same observation: the same
  survey, a night within one day, and a position within one beam FWHM.
- ``P3_obs_pointing``: as P2, and no earlier row on any night lies within one beam FWHM.
- ``P0_source_only``: a ceiling for reference, not a candidate policy: source and plot rules only,
  with no night or observation condition.

PSC listings give the MJD as an integer, so an observation is identified by survey, night and
beam, not by its start time. Two beams count as one pointing when their centres lie within one
FWHM; this deliberately over-merges.
"""

from __future__ import annotations

import collections

import numpy as np

from src.exp012 import collection as C

# Half-power beam widths at the survey frequencies (AO327: 327 MHz on Arecibo; GBNCC: 350 MHz
# on the GBT). Approximate published values; the audit also reports half and double these.
BEAM_FWHM_DEG = {"ao327": 0.25, "gbncc": 0.6}
STRONG = ("A", "B1")
POLICIES = ("P1_strict", "P2_obs", "P3_obs_pointing", "P0_source_only")


def reupload_key(r: dict) -> tuple:
    return (r["survey"], r["ra"].strip(), r["dec"].strip(), r["mjd"].strip(), r["period_ms"].strip(), r["dm"].strip())


def dedupe(rows: list[dict]) -> tuple[list[dict], int]:
    """First copy of each re-uploaded candidate (identical survey, RA, Dec, MJD, period, DM)."""
    seen, out = set(), []
    for r in rows:
        k = reupload_key(r)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out, len(rows) - len(out)


def names_of(m: dict) -> set[str]:
    """The match and, for strong (anchored or direct) matches, its alternatives."""
    names = {m["jname"]} if m.get("jname") else set()
    if (m.get("cls") or "D")[0] in "AB":
        names |= set(m.get("alts") or [])
    return names


def accepted(m: dict) -> bool:
    return (m.get("cls") or "D").split()[0] in C.ACCEPTED_CLASSES and bool(m.get("jname"))


def _positions(rows: list[dict]) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
    out = {}
    for s in C.SURVEYS:
        sel = [r for r in rows if r["survey"] == s]
        out[s] = (np.array([r["ra_deg"] for r in sel]), np.array([r["dec_deg"] for r in sel]), np.array([r["night"] for r in sel]))
    return out


def flag_rows(cands: list[dict], matches: list[dict], prior: list[dict], excl: dict, prior_pulsars: set[str],
              pilot_sources: set[str], pilot_plots: set[str], fwhm_scale: float = 1.0) -> list[dict]:
    """Per-detection flags. ``cands`` are parsed (``collection.parse_candidate``); ``prior`` rows
    carry survey, night, ra_deg, dec_deg; ``matches`` come from ``build_source_identity.match_rows``."""
    plot_ids, nights, used = set(excl["plot_ids"]), {tuple(x) for x in excl["nights"]}, set(excl["used_pulsars"])
    un = excl["unidentified_sources"]
    un_ra, un_dec, un_dm = (np.array([u[k] for u in un]) for k in ("ra_deg", "dec_deg", "dm")) if un else (np.zeros(0),) * 3
    pos = _positions(prior)
    out = []
    for c, m in zip(cands, matches):
        names = names_of(m)
        ra, dec, nt = pos.get(c["survey"], (np.zeros(0),) * 3)
        radius = BEAM_FWHM_DEG.get(c["survey"], 1.0) * fwhm_scale
        near = C.sky_sep_deg(c["ra_deg"], c["dec_deg"], ra, dec) <= radius if len(ra) else np.zeros(0, bool)
        cls = (m.get("cls") or "D").split()[0]
        out.append(c | {
            "match_class": cls,
            "jname": m.get("jname") if accepted(m) else None,
            "harmonic": bool(m.get("ratio")) and list(m["ratio"]) != [1, 1],
            "match_sep_deg": m.get("sep"),
            "accepted": accepted(m),
            "plot_used": c["plot_id"] in plot_ids,
            "night_excluded": (c["survey"], c["night"]) in nights,
            "source_used_model": bool(names & used),
            "source_in_prior_rows": bool(names & prior_pulsars),
            "source_in_pilot": bool(names & pilot_sources),
            "plot_in_pilot": c["plot_id"] in pilot_plots,
            "near_unidentified": bool(len(un) and np.any((C.sky_sep_deg(c["ra_deg"], c["dec_deg"], un_ra, un_dec) <= C.UNIDENTIFIED_SEP_DEG)
                                                      & (np.abs(c["dm"] - un_dm) <= np.maximum(1.0, 0.05 * un_dm)))),
            "obs_shared": bool(np.any(near & (np.abs(nt - c["night"]) <= C.NIGHT_GUARD_DAYS))) if len(ra) else False,
            "pointing_shared": bool(np.any(near)) if len(ra) else False,
            "prior_rows_same_night": int(np.sum(np.abs(nt - c["night"]) <= C.NIGHT_GUARD_DAYS)) if len(nt) else 0,
        })
    return out


def eligible(r: dict, policy: str) -> bool:
    base = r["accepted"] and not (r["plot_used"] or r["source_used_model"] or r["source_in_prior_rows"] or r["near_unidentified"])
    if policy == "P0_source_only":
        return base
    if policy == "P1_strict":
        return base and not r["night_excluded"]
    if policy == "P2_obs":
        return base and not r["obs_shared"]
    if policy == "P3_obs_pointing":
        return base and not (r["obs_shared"] or r["pointing_shared"])
    raise ValueError(policy)


def assign_survey(rows: list[dict]) -> dict[str, str]:
    """Cross-survey rule (as in the tracker): a source counts for AO327 if it has an AO327 detection."""
    surveys = collections.defaultdict(set)
    for r in rows:
        surveys[r["jname"]].add(r["survey"])
    return {j: ("ao327" if "ao327" in s else "gbncc") for j, s in surveys.items()}


def observations(rows: list[dict]) -> list[list[dict]]:
    """Group detections into observations: same survey, night within a day, within one FWHM (single linkage)."""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = rows[i], rows[j]
            if a["survey"] == b["survey"] and abs(a["night"] - b["night"]) <= C.NIGHT_GUARD_DAYS and \
                    float(C.sky_sep_deg(a["ra_deg"], a["dec_deg"], b["ra_deg"], b["dec_deg"])) <= BEAM_FWHM_DEG[a["survey"]]:
                parent[find(i)] = find(j)
    groups = collections.defaultdict(list)
    for i, r in enumerate(rows):
        groups[find(i)].append(r)
    return list(groups.values())


def summarise(flagged: list[dict], policy: str, exclude_pilot_sources: bool) -> dict:
    """Aggregate counts for one policy. No plot IDs."""
    el = [r for r in flagged if eligible(r, policy) and not (exclude_pilot_sources and r["source_in_pilot"])]
    home = assign_survey(el)
    el = [r for r in el if r["survey"] == home[r["jname"]]]
    out = {}
    for s in C.SURVEYS:
        rs = [r for r in el if r["survey"] == s]
        by_src = collections.defaultdict(list)
        for r in rs:
            by_src[r["jname"]].append(r)
        obs = observations(rs)
        strong_src = {j for j, d in by_src.items() if any(x["match_class"] in STRONG for x in d)}
        out[s] = {
            "sources": len(by_src),
            "sources_strong_match": len(strong_src),
            "sources_needing_owner_confirmation": len(by_src) - len(strong_src),
            "sources_only_harmonic_detections": sum(all(x["harmonic"] for x in d) for d in by_src.values()),
            "sources_on_2plus_nights": sum(len({x["night"] for x in d}) >= 2 for d in by_src.values()),
            "sources_on_shared_nights_only": sum(all(x["night_excluded"] for x in d) for d in by_src.values()),
            "detections": len(rs),
            "detections_harmonic": sum(r["harmonic"] for r in rs),
            "detections_on_shared_nights": sum(r["night_excluded"] for r in rs),
            "detections_far_from_catalogue_position": sum(r["match_sep_deg"] is not None and r["match_sep_deg"] > BEAM_FWHM_DEG[s] for r in rs),
            "observations": len(obs),
            "observations_with_2plus_sources": sum(len({x["jname"] for x in o}) > 1 for o in obs),
            "nights": len({r["night"] for r in rs}),
            "nights_shared_with_prior": len({r["night"] for r in rs if r["night_excluded"]}),
            "median_prior_rows_on_same_night": float(np.median([r["prior_rows_same_night"] for r in rs])) if rs else 0.0,
            "tabs": dict(collections.Counter(r.get("tab", "") for r in rs)),
        }
    return out


def rejection_funnel(flagged: list[dict]) -> dict:
    """Why detections fail, per survey, first failing reason in a fixed order (P2 view)."""
    order = ("not_accepted_match", "plot_used", "source_used_by_model", "source_in_prior_rows", "near_unidentified", "obs_shared", "eligible_P2")
    out = {s: collections.Counter() for s in C.SURVEYS}
    for r in flagged:
        reason = ("not_accepted_match" if not r["accepted"] else "plot_used" if r["plot_used"] else "source_used_by_model" if r["source_used_model"]
                  else "source_in_prior_rows" if r["source_in_prior_rows"] else "near_unidentified" if r["near_unidentified"]
                  else "obs_shared" if r["obs_shared"] else "eligible_P2")
        out[r["survey"]][reason] += 1
    return {s: {k: c.get(k, 0) for k in order} for s, c in out.items()}
