"""EXP-012P: a small, single-reviewer pilot built from PSC tab listings (proposed Amendment 1).

The owner copies rows from PSC psrsearch tabs (Known Pulsars, New Pulsars, RFI, Noise) through
their own account, the way ``data/psc/source/`` was built. This module turns those pasted
listings into a reproducible, score-blind collection ledger:

- **Eligibility before any grading or fetching.** Every pasted row is screened against the
  EXP-012 exclusions (plot ID, ATNF source, night with adjacent days) and the pinned ATNF
  cross-match, using ``src.exp012.collection``.
- **Deterministic, stable selection.** Imports are immutable and replayed in order. Within an
  import, eligible units are taken in ``sha256`` order until the survey's targets are met, so a
  later import fills only what is left and never displaces a unit chosen earlier.
- **Fewest manual grades.** Known pulsars need no grade when the crowd grade and a strong ATNF
  match agree. A crowd RFI/noise label is accepted only with a recorded **agreement between
  graders** (at least 2 graders gave the consensus grade, and at least 75% of all grades), with a
  blind audit of 20%. The tab's "Count" column alone is never enough: PSC does not document
  whether it counts graders or agreeing graders. Everything else gets one blind grade from the
  owner, which must agree with the crowd grade.
- **Blind to model scores.** Nothing here computes or reads a score. Grading sheets show no tab,
  crowd grade or count.

No network code. Nothing is submitted to PSC.
"""

from __future__ import annotations

import collections
import math
from typing import Iterable

from src.exp012 import collection as C

SALT = "EXP-012P"
AUDIT_SALT = "EXP-012P-audit"
TABS = {"known_pulsars": "known_pulsar", "new_pulsars": "known_pulsar", "rfi": "rfi", "noise": "noise"}
TAB_GRADES = {"known_pulsar": {"Known", "New"}, "rfi": {"RFI"}, "noise": {"Noise"}}

# Pilot design (proposed Amendment 1): about 400 candidates in all, at most 200 per survey.
TARGETS = {s: {"sources": 50, "rfi_nights": 50, "noise_nights": 5} for s in C.SURVEYS}
CAPS = {"known_pulsar": 2, "rfi": 2, "noise": 4}
MAX_ROWS = sum(TARGETS[s]["sources"] * CAPS["known_pulsar"] + TARGETS[s]["rfi_nights"] * CAPS["rfi"] + TARGETS[s]["noise_nights"] * CAPS["noise"] for s in C.SURVEYS)

STRONG_MATCH = ("A", "B1")  # crowd "Known" + one of these: no manual confirmation
CROWD_MIN_AGREEING = 2  # adopted 2026-12-01: graders must agree, not merely be counted
CROWD_MIN_AGREEMENT = 0.75  # agreeing grades / all grades
AUDIT_SHARE = 0.20
AUDIT_MIN = 10  # escalation is judged only once this many audit grades exist in a cell
AUDIT_MAX_UPPER = 0.20  # upper 95% Wilson bound of audit disagreement above this: grade the whole cell
POOL_LABELS = ("rfi", "noise", "pulsar_like", "uncertain")
SEEN_VALUES = ("no", "graded_in_psc", "seen_with_extension")
SECONDS = {"pool": 30, "confirm": 15}
PERIOD_BANDS = ((0, 10, "<10 ms"), (10, 100, "10-100 ms"), (100, 1000, "0.1-1 s"), (1000, math.inf, ">1 s"))


def period_band(period_ms: float) -> str:
    return next(label for lo, hi, label in PERIOD_BANDS if lo <= period_ms < hi)


def unit_of(row: dict) -> tuple:
    if row["tab_class"] == "known_pulsar":
        return ("source", row["jname"])
    return (row["tab_class"], row["survey"], row["night"])


# ----------------------------------------------------------------------------- imports


def replay(imports: list[dict]) -> tuple[list[dict], dict]:
    """Unique candidates in first-seen order, and duplicate statistics.

    ``imports`` is the ordered list of ``{"index", "survey", "tab", "rows"}``. A plot pasted twice
    with the same survey and tab is a benign duplicate. One seen under two surveys or tabs is a
    conflict and is never eligible.
    """
    first, dup, conflicts = {}, collections.Counter(), set()
    for imp in imports:
        if imp["tab"] not in TABS or imp["survey"] not in C.SURVEYS:
            raise ValueError(f"import {imp['index']}: unknown tab or survey")
        for r in imp["rows"]:
            key = (imp["survey"], imp["tab"])
            pid = r["plot_id"]
            if pid in first:
                dup["repeat"] += 1
                if (first[pid]["survey"], first[pid]["tab"]) != key:
                    conflicts.add(pid)
                continue
            first[pid] = r | {"survey": imp["survey"], "tab": imp["tab"], "tab_class": TABS[imp["tab"]], "import_index": imp["index"]}
    rows = list(first.values())
    for r in rows:
        r["conflict"] = r["plot_id"] in conflicts
    return rows, {"repeats_skipped": dup["repeat"], "conflicting_plots": len(conflicts)}


def to_candidate(r: dict) -> dict:
    return C.parse_candidate({"plot_id": r["plot_id"], "survey": r["survey"], "mjd": r["mjd"], "ra": r["ra"], "dec": r["dec"], "period_ms": r["period_ms"], "dm": r["dm"],
                              "psc_consensus": r["tab_class"], "psc_count": r.get("psc_count") or "0"})


def screen_rows(rows: list[dict], excl: dict, matches: list[dict]) -> list[dict]:
    """Eligibility of each unique pasted row, before any grading or fetching."""
    cands = [to_candidate(r) for r in rows]
    screened = C.cross_survey_rule(C.screen(cands, excl, matches))
    out = []
    for r, s in zip(rows, screened):
        reason = s["reason"]
        if reason is None and r["conflict"]:
            reason = "listed_under_two_tabs_or_surveys"
        if reason is None and r["grade"] not in TAB_GRADES[r["tab_class"]]:
            reason = "grade_does_not_match_tab"
        if reason is None and r["tab_class"] == "known_pulsar" and s["role"] != "known_pulsar":
            reason = "known_tab_without_accepted_atnf_match"
        if reason is None and r["tab_class"] != "known_pulsar" and (s["role"] == "known_pulsar" or s["weak_match"]):
            reason = "rfi_or_noise_row_matches_catalogued_pulsar"
        out.append(r | {"night": s["night"], "period_ms": s["period_ms"], "dm": s["dm"], "psc_count": s["psc_count"], "match_class": s["match_class"],
                        "jname": s["jname"], "eligible": reason is None, "reason": reason})
    return out


# ----------------------------------------------------------------------------- labels


def crowd_agrees(record: dict | None) -> bool:
    """A recorded grade breakdown shows real agreement among PSC graders."""
    if not record:
        return False
    return record["agreeing"] >= CROWD_MIN_AGREEING and record["agreeing"] / record["total"] >= CROWD_MIN_AGREEMENT


def route(row: dict, agreement: dict | None = None) -> str:
    """How a selected row gets its label (before audit escalation)."""
    if row["tab_class"] == "known_pulsar":
        return "atnf_and_crowd" if row["match_class"] in STRONG_MATCH else "owner_confirms"
    if crowd_agrees(agreement):
        audit = int(C.stable_rank(row["plot_id"], salt=AUDIT_SALT), 16) / 16**64 < AUDIT_SHARE
        return "crowd_audited" if audit else "crowd"
    return "owner_grades"


def wilson_upper(k: int, n: int, z: float = 1.96) -> float:
    if n == 0:
        return 1.0
    p = k / n
    return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def final_label(row: dict, grade: dict | None) -> tuple[str, str]:
    """(label, status) for a selected row. status: final, pending, or an exclusion reason."""
    r = row["route"]
    if r in ("atnf_and_crowd", "crowd"):
        return row["tab_class"], "final"
    if grade is None:
        return "", "pending"
    if grade["seen_before"] != "no":
        return "", f"excluded_{grade['seen_before']}"
    lab = grade["label"]
    if r == "owner_confirms":
        return ("known_pulsar", "final") if lab == "confirmed" else ("", "uncertain" if lab == "uncertain" else f"excluded_{lab}")
    if lab == "pulsar_like":
        return "", "excluded_possible_discovery"
    if lab == "uncertain" or lab != row["tab_class"]:
        return "", "uncertain"  # the owner and the crowd must agree
    return lab, "final"


# ----------------------------------------------------------------------------- selection and status


def select(screened: list[dict], grades: dict[str, dict], agreement: dict[str, dict] | None = None) -> list[dict]:
    """Stable, score-blind selection with audit escalation.

    Imports in order; within an import, eligible rows in stable-hash order of their unit, then
    plot. A unit counts toward its survey's target unless all its rows ended uncertain or
    excluded, in which case later rows refill the slot.
    """
    rows = sorted((r for r in screened if r["eligible"]), key=lambda r: (r["import_index"], C.stable_rank(*unit_of(r), salt=SALT), C.stable_rank(r["plot_id"], salt=SALT)))
    agreement = agreement or {}
    for r in rows:
        r["route"] = route(r, agreement.get(r["plot_id"]))
    # audit escalation per survey x class, judged on audited rows that have a grade
    escalate = set()
    for cell in {(r["survey"], r["tab_class"]) for r in rows}:
        audited = [r for r in rows if (r["survey"], r["tab_class"]) == cell and r["route"] == "crowd_audited" and r["plot_id"] in grades and grades[r["plot_id"]]["seen_before"] == "no"]
        disagree = sum(grades[r["plot_id"]]["label"] != r["tab_class"] for r in audited)
        if len(audited) >= AUDIT_MIN and wilson_upper(disagree, len(audited)) > AUDIT_MAX_UPPER:
            escalate.add(cell)
    for r in rows:
        if r["route"] == "crowd" and (r["survey"], r["tab_class"]) in escalate:
            r["route"] = "owner_grades_escalated"
    unit_rows, counted_units = collections.defaultdict(list), collections.defaultdict(set)
    target_key = {"known_pulsar": "sources", "rfi": "rfi_nights", "noise": "noise_nights"}
    out = []
    for r in rows:
        if r["route"] == "owner_grades_escalated":
            r["route"] = "owner_grades"
        label, status = final_label(r, grades.get(r["plot_id"]))
        u = unit_of(r)
        key = (r["survey"], target_key[r["tab_class"]])
        full = len(counted_units[key]) >= TARGETS[r["survey"]][key[1]]
        if u not in counted_units[key] and full:
            out.append(r | {"selected": False, "label": "", "status": "reserve"})
            continue
        if len(unit_rows[u]) >= CAPS[r["tab_class"]]:
            out.append(r | {"selected": False, "label": "", "status": "over_unit_cap"})
            continue
        unit_rows[u].append(status)
        if status in ("final", "pending"):
            counted_units[key].add(u)
        # Where the final label came from (Amendment 2): the route for crowd/ATNF labels,
        # otherwise the grade's source (owner, or ai_adopted in a cell that passed the AI gate).
        source = "" if status != "final" else r["route"] if r["route"] in ("atnf_and_crowd", "crowd") else grades.get(r["plot_id"], {}).get("source", "owner")
        out.append(r | {"selected": True, "label": label, "status": status, "label_source": source})
    return out


def status_summary(screened: list[dict], selected: list[dict], dup: dict) -> dict:
    sel = [r for r in selected if r["selected"]]
    by = {}
    for s in C.SURVEYS:
        for cls, key in (("known_pulsar", "sources"), ("rfi", "rfi_nights"), ("noise", "noise_nights")):
            imp = [r for r in screened if r["survey"] == s and r["tab_class"] == cls]
            el = [r for r in imp if r["eligible"]]
            ss = [r for r in sel if r["survey"] == s and r["tab_class"] == cls]
            units = {unit_of(r) for r in ss if r["status"] in ("final", "pending")}
            final_units = {unit_of(r) for r in ss if r["status"] == "final"}
            by[f"{s}/{cls}"] = {
                "imported_rows": len(imp),
                "eligible_rows": len(el),
                "eligible_units": len({unit_of(r) for r in el}),
                "target_units": TARGETS[s][key],
                "selected_units": len(units),
                "final_units": len(final_units),
                "selected_rows": len(ss),
                "pending_grades": sum(r["status"] == "pending" for r in ss),
                "routes": dict(collections.Counter(r["route"] for r in ss)),
                "outcomes": dict(collections.Counter(r["status"] for r in ss)),
                "period_bands": dict(collections.Counter(period_band(r["period_ms"]) for r in ss)),
                "rows_per_unit_max": max(collections.Counter(unit_of(r) for r in ss).values(), default=0),
            }
    audit = {}
    for s in C.SURVEYS:
        for cls in ("rfi", "noise"):
            a = [r for r in sel if r["survey"] == s and r["tab_class"] == cls and r["route"] == "crowd_audited" and r["status"] != "pending" and not r["status"].startswith("excluded_")]
            k = sum(r["status"] != "final" for r in a)
            audit[f"{s}/{cls}"] = {"graded": len(a), "disagreements_or_uncertain": k, "upper95": wilson_upper(k, len(a)) if a else None}
    pending = [r for r in sel if r["status"] == "pending"]
    seconds = sum(SECONDS["confirm" if r["route"] == "owner_confirms" else "pool"] for r in pending)
    final_rows = sum(r["status"] == "final" for r in sel)
    return {
        "unique_rows_imported": len(screened),
        "duplicates": dup,
        "ineligible_by_reason": dict(collections.Counter(r["reason"] for r in screened if not r["eligible"])),
        "cells": by,
        "audit": audit,
        "pending_grades": len(pending),
        "pending_minutes": round(seconds / 60, 1),
        "final_rows": final_rows,
        "max_rows": MAX_ROWS,
        "targets_met": all(v["final_units"] >= v["target_units"] for v in by.values()),
    }


def grading_sheet(selected: list[dict], already: Iterable[str], url_template: str = "", limit: int | None = None) -> list[dict]:
    """Blind sheet for pending rows: no tab, crowd grade, count or score; hash order mixes classes.

    ``url_template`` (for example the address of a PSC candidate page with ``{plot_id}`` in it) adds
    a clickable link per row. ``limit`` caps the sheet for one grading session.
    """
    done = set(already)
    rows = [r for r in selected if r["selected"] and r["status"] == "pending" and r["plot_id"] not in done]
    sheet = []
    for r in sorted(rows, key=lambda r: C.stable_rank("sheet", r["plot_id"], salt=SALT))[:limit]:
        kind = "confirm" if r["route"] == "owner_confirms" else "pool"
        sheet.append({"task_id": C.stable_rank(kind, r["plot_id"], salt=SALT)[:12], "plot_id": r["plot_id"], "survey": r["survey"], "kind": kind,
                      "url": url_template.format(plot_id=r["plot_id"]) if url_template else "",
                      "atnf_name": r["jname"] if kind == "confirm" else "", "label": "", "seen_before": "", "notes": ""})
    return sheet


def validate_grades(rows: list[dict]) -> dict[str, dict]:
    """Graded rows of a sheet. Rows left completely blank are skipped, so a sheet can be done in sessions."""
    out = {}
    for r in rows:
        kind, lab, seen = r["kind"], r["label"].strip().lower(), r["seen_before"].strip().lower()
        if not lab and not seen:
            continue
        allowed = C.CONFIRM_LABELS if kind == "confirm" else POOL_LABELS
        if lab not in allowed:
            raise ValueError(f"plot {r['plot_id']}: label {lab!r} not in {allowed}")
        if seen not in SEEN_VALUES:
            raise ValueError(f"plot {r['plot_id']}: seen_before {seen!r} not in {SEEN_VALUES}")
        out[r["plot_id"]] = {"label": lab, "seen_before": seen, "kind": kind}
    return out


def validate_agreement(rows: list[dict]) -> dict[str, dict]:
    """Recorded PSC grade breakdowns: plot_id, agreeing (graders giving the consensus grade), total."""
    out = {}
    for r in rows:
        try:
            agreeing, total = int(r["agreeing"]), int(r["total"])
        except (KeyError, ValueError) as exc:
            raise ValueError(f"plot {r.get('plot_id')}: agreeing and total must be whole numbers") from exc
        if not 0 <= agreeing <= total or total == 0:
            raise ValueError(f"plot {r['plot_id']}: need 0 <= agreeing <= total and total > 0")
        out[str(r["plot_id"]).strip()] = {"agreeing": agreeing, "total": total, "source": r.get("source", "")}
    return out


AUTH_SCOPES = ("listing_imports", "plot_fetch")
AUTH_KINDS = ("written", "verbal")  # Amendment 1, section 15: a recorded authorization of stated kind


def authorization_allows(record: dict | None, scope: str) -> bool:
    """True only if a recorded authorization of stated kind (written or verbal) grants ``scope``.

    The record must say who granted it and what they said. A verbal grant is recorded as
    verbal and never as written.
    """
    if scope not in AUTH_SCOPES:
        raise ValueError(scope)
    if not record or record.get("kind") not in AUTH_KINDS:
        return False
    return bool(record.get(scope) is True and str(record.get("evidence", "")).strip() and str(record.get("granted_by", "")).strip() and str(record.get("date", "")).strip())


def avoid_guide(excl: dict) -> dict:
    """Human-readable guide to what is already used, so listings dominated by it are not copied."""
    out = {"used_pulsars": excl["used_pulsars"], "excluded_nights": {}}
    for s in C.SURVEYS:
        nights = sorted(n for sv, n in excl["nights"] if sv == s)
        runs, start = [], None
        for i, n in enumerate(nights):
            if start is None:
                start = n
            if i == len(nights) - 1 or nights[i + 1] != n + 1:
                runs.append([start, n])
                start = None
        out["excluded_nights"][s] = runs
    return out
