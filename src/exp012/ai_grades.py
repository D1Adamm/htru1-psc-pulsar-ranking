"""EXP-012 Amendment 2: AI-assisted provisional grades with a blind owner audit.

AI grades are kept apart from owner grades. They can stand in for an owner grade only for
``owner_grades``-route rows (RFI/noise rows without recorded crowd agreement), only when
they need no review, and only in a survey x class cell whose blind owner audit passes the
gate: at least ``GATE_MIN`` audited rows and an upper 95% Wilson bound of AI-owner
disagreement of at most ``GATE_MAX_UPPER``. Owner grades always take precedence.

No network code, no model scores. Nothing is submitted to PSC.
"""

from __future__ import annotations

import collections
import math

from src.exp012 import collection as C
from src.exp012 import pilot as P

AI_AUDIT_SALT = "EXP-012P-ai-audit"
AUDIT_SHARE = 0.30
GATE_MIN = 30
GATE_MAX_UPPER = 0.15
CONFIDENCE = ("high", "medium", "low")
FIELDS = ["plot_id", "survey", "kind", "label", "confidence", "flag", "reasoning", "grader", "graded_on", "crowd_visible"]


def validate_ai_grades(rows: list[dict]) -> dict[str, dict]:
    """AI grade rows -> {plot_id: grade}. Every grade needs a label, confidence and written reasoning."""
    out = {}
    for r in rows:
        pid = str(r.get("plot_id", "")).strip()
        if not pid.isdigit():
            raise ValueError(f"plot_id {pid!r} is not a PSC plot ID")
        kind = r.get("kind", "").strip()
        if kind not in ("pool", "confirm"):
            raise ValueError(f"plot {pid}: kind must be pool or confirm")
        lab = r.get("label", "").strip().lower()
        allowed = C.CONFIRM_LABELS if kind == "confirm" else P.POOL_LABELS
        if lab not in allowed:
            raise ValueError(f"plot {pid}: label {lab!r} not in {allowed}")
        conf = r.get("confidence", "").strip().lower()
        if conf not in CONFIDENCE:
            raise ValueError(f"plot {pid}: confidence {conf!r} not in {CONFIDENCE}")
        flag = r.get("flag", "").strip().lower()
        if flag not in ("yes", "no"):
            raise ValueError(f"plot {pid}: flag must be yes or no")
        crowd = r.get("crowd_visible", "").strip().lower()
        if crowd not in ("yes", "no"):
            raise ValueError(f"plot {pid}: crowd_visible must be yes or no")
        reasoning = r.get("reasoning", "").strip()
        if len(reasoning) < 10:
            raise ValueError(f"plot {pid}: reasoning is required")
        if not r.get("grader", "").strip():
            raise ValueError(f"plot {pid}: grader is required")
        if pid in out:
            raise ValueError(f"plot {pid} appears twice")
        out[pid] = {"label": lab, "kind": kind, "confidence": conf, "flag": flag, "reasoning": reasoning,
                    "grader": r["grader"].strip(), "graded_on": r.get("graded_on", "").strip(), "crowd_visible": crowd,
                    "survey": r.get("survey", "").strip()}
    return out


def needs_review(row: dict, ai: dict) -> bool:
    """Amendment 2, section 3: AI grades the owner must decide; never adopted."""
    return (ai["kind"] == "confirm" or ai["flag"] == "yes" or ai["confidence"] == "low"
            or ai["label"] in ("uncertain", "pulsar_like") or ai["label"] != row["tab_class"])


def audit_order(plot_id: str) -> str:
    return C.stable_rank(plot_id, salt=AI_AUDIT_SALT)


def _candidates(screened: list[dict], agreement: dict, ai_grades: dict) -> dict:
    """Per cell, the AI-graded owner_grades-route rows that need no review."""
    cells = collections.defaultdict(list)
    for r in screened:
        ai = ai_grades.get(r["plot_id"])
        if not r["eligible"] or ai is None or r["tab_class"] == "known_pulsar":
            continue
        if P.route(r, agreement.get(r["plot_id"])) != "owner_grades" or needs_review(r, ai):
            continue
        cells[(r["survey"], r["tab_class"])].append(r)
    return cells


def audit_quota(n: int) -> int:
    return max(GATE_MIN, math.ceil(AUDIT_SHARE * n))


def gate(screened: list[dict], owner_grades: dict, agreement: dict, ai_grades: dict, unblinded: frozenset = frozenset()) -> dict:
    """Per cell: audited rows, disagreements, upper bound, quota, and whether AI grades may be adopted.

    ``unblinded``: plots whose AI label the owner has already seen (e.g. the demonstration).
    An owner grade of such a plot is not blind, so it never counts toward the gate."""
    out = {}
    for (survey, cls), rows in sorted(_candidates(screened, agreement, ai_grades).items()):
        audited = [r for r in rows if r["plot_id"] in owner_grades and owner_grades[r["plot_id"]]["seen_before"] == "no"
                   and r["plot_id"] not in unblinded]
        k = sum(owner_grades[r["plot_id"]]["label"] != ai_grades[r["plot_id"]]["label"] for r in audited)
        upper = P.wilson_upper(k, len(audited)) if audited else None
        out[f"{survey}/{cls}"] = {"ai_rows": len(rows), "audit_quota": audit_quota(len(rows)), "audited": len(audited), "disagreements": k,
                                  "upper95": upper, "passes": len(audited) >= GATE_MIN and upper is not None and upper <= GATE_MAX_UPPER}
    return out


def merge(screened: list[dict], owner_grades: dict, agreement: dict, ai_grades: dict,
          unblinded: frozenset = frozenset()) -> tuple[dict, dict]:
    """Grades for selection: owner grades, plus adopted AI grades in passing cells (source ``ai_adopted``)."""
    g = gate(screened, owner_grades, agreement, ai_grades, unblinded)
    merged = {pid: dict(v, source="owner") for pid, v in owner_grades.items()}
    for (survey, cls), rows in _candidates(screened, agreement, ai_grades).items():
        if not g[f"{survey}/{cls}"]["passes"]:
            continue
        for r in rows:
            if r["plot_id"] not in merged:
                ai = ai_grades[r["plot_id"]]
                merged[r["plot_id"]] = {"label": ai["label"], "seen_before": "no", "kind": "pool", "source": "ai_adopted"}
    return merged, g


def audit_sheet(selected: list[dict], screened: list[dict], owner_grades: dict, agreement: dict, ai_grades: dict,
                url_template: str = "", limit: int | None = None, unblinded: frozenset = frozenset()) -> list[dict]:
    """Blind owner sheet: AI grades needing review (with the AI's note), then audit rows up to each cell's quota (no AI label)."""
    pending = {r["plot_id"]: r for r in selected if r["selected"] and r["status"] == "pending"}
    sheet = []

    def add(r, reason, note):
        kind = "confirm" if r["route"] == "owner_confirms" else "pool"
        sheet.append({"task_id": C.stable_rank("ai-sheet", r["plot_id"], salt=P.SALT)[:12], "plot_id": r["plot_id"], "survey": r["survey"], "kind": kind,
                      "url": url_template.format(plot_id=r["plot_id"]) if url_template else "", "atnf_name": r["jname"] if kind == "confirm" else "",
                      "why": reason, "ai_note": note, "label": "", "seen_before": "", "notes": ""})

    for pid, r in sorted(pending.items(), key=lambda kv: audit_order(kv[0])):
        ai = ai_grades.get(pid)
        if ai is not None and needs_review(r, ai):
            # The note helps the owner decide; these rows are outside the gate statistic.
            add(r, "review", f"flag={ai['flag']}, confidence={ai['confidence']}: {ai['reasoning']}")
    cand = _candidates(screened, agreement, ai_grades)
    for cell, rows in sorted(cand.items()):
        done = sum(r["plot_id"] in owner_grades and r["plot_id"] not in unblinded for r in rows)
        need = audit_quota(len(rows)) - done
        # Unblinded plots (owner already saw the AI label) can never be blind audit rows.
        for r in sorted((r for r in rows if r["plot_id"] in pending and r["plot_id"] not in unblinded), key=lambda r: audit_order(r["plot_id"])):
            if need <= 0:
                break
            add(pending[r["plot_id"]], "audit", "")  # blind: no AI label or reasoning
            need -= 1
    return sheet[:limit]
