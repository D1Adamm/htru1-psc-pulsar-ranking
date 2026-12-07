"""Tests for EXP-012 Amendment 2: AI-assisted provisional grades with an owner audit gate.

Synthetic listings only. No network, no PSC data, no model scores.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import ai_grades as A
from src.exp012 import pilot as P
from src.exp012 import pilot_eval as E
import json

from tests.test_exp012_pilot import NO_MATCH, EMPTY_EXCL, imp, row


def screened_rfi(n, first_pid=10_000, survey="gbncc"):
    """n RFI rows on n distinct nights, without recorded crowd agreement (route owner_grades)."""
    rows, _ = P.replay([imp(1, survey, "rfi", [row(first_pid + i, mjd=61000 + 3 * i) for i in range(n)])])
    return P.screen_rows(rows, EMPTY_EXCL, [NO_MATCH] * len(rows))


def ai(pid, label="rfi", confidence="high", flag="no", kind="pool"):
    return {"plot_id": str(pid), "survey": "gbncc", "kind": kind, "label": label, "confidence": confidence, "flag": flag,
            "reasoning": "narrowband streaks at fixed phase, no dispersion sweep", "grader": "claude (AI)", "graded_on": "2026-12-07", "crowd_visible": "yes"}


def owner(label):
    return {"label": label, "seen_before": "no", "kind": "pool"}


class ValidateTest(unittest.TestCase):
    def test_requires_label_confidence_reasoning_and_grader(self):
        self.assertIn("1", A.validate_ai_grades([ai(1)]))
        for bad in ({"label": "maybe"}, {"confidence": "sure"}, {"flag": "y"}, {"reasoning": ""}, {"grader": ""}, {"crowd_visible": ""}, {"plot_id": "x1"}, {"kind": "other"}):
            with self.assertRaises(ValueError, msg=bad):
                A.validate_ai_grades([ai(1) | bad])
        with self.assertRaises(ValueError):
            A.validate_ai_grades([ai(1), ai(1)])
        self.assertEqual(A.validate_ai_grades([ai(2, kind="confirm", label="confirmed")])["2"]["kind"], "confirm")

    def test_review_rules(self):
        r = {"tab_class": "rfi"}
        self.assertFalse(A.needs_review(r, A.validate_ai_grades([ai(1)])["1"]))
        for change in ({"flag": "yes"}, {"confidence": "low"}, {"label": "uncertain"}, {"label": "pulsar_like"}, {"label": "noise"}):
            self.assertTrue(A.needs_review(r, A.validate_ai_grades([ai(1) | change])["1"]), change)
        self.assertTrue(A.needs_review(r, A.validate_ai_grades([ai(1, kind="confirm", label="confirmed")])["1"]))


class GateTest(unittest.TestCase):
    def setUp(self):
        # 50 rows: the GBNCC RFI target, so every row is selected (AI grades come from the sheet's selected rows).
        self.screened = screened_rfi(50)
        self.ai = A.validate_ai_grades([ai(r["plot_id"]) for r in self.screened])
        self.order = sorted((r["plot_id"] for r in self.screened), key=A.audit_order)

    def test_no_adoption_before_the_audit(self):
        merged, g = A.merge(self.screened, {}, {}, self.ai)
        self.assertFalse(g["gbncc/rfi"]["passes"])
        self.assertEqual(g["gbncc/rfi"]["audit_quota"], 30)
        self.assertEqual(merged, {}, "AI grades are provisional until the gate passes")
        sel = P.select(self.screened, merged)
        self.assertTrue(all(r["status"] == "pending" for r in sel if r["selected"]))

    def test_gate_thresholds(self):
        owner_grades = {pid: owner("rfi") for pid in self.order[:30]}
        merged, g = A.merge(self.screened, owner_grades, {}, self.ai)
        self.assertTrue(g["gbncc/rfi"]["passes"], g)  # 0/30 -> upper 0.114
        self.assertEqual(sum(v["source"] == "ai_adopted" for v in merged.values()), 20)
        self.assertEqual(sum(v["source"] == "owner" for v in merged.values()), 30)
        owner_grades[self.order[0]] = owner("noise")
        _, g = A.merge(self.screened, owner_grades, {}, self.ai)
        self.assertFalse(g["gbncc/rfi"]["passes"])  # 1/30 -> upper 0.167
        owner_grades.update({pid: owner("rfi") for pid in self.order[30:40]})
        _, g = A.merge(self.screened, owner_grades, {}, self.ai)
        self.assertTrue(g["gbncc/rfi"]["passes"])  # 1/40 -> upper 0.129
        owner_grades[self.order[1]] = owner("uncertain")
        _, g = A.merge(self.screened, owner_grades, {}, self.ai)
        self.assertEqual(g["gbncc/rfi"]["disagreements"], 2, "owner 'uncertain' counts as disagreement")

    def test_selection_records_label_sources_and_owner_precedence(self):
        owner_grades = {pid: owner("rfi") for pid in self.order[:30]}
        ai_grades = dict(self.ai)
        ai_grades[self.order[45]] = A.validate_ai_grades([ai(self.order[45], label="noise")])[self.order[45]]  # disagrees with the crowd: review
        merged, _ = A.merge(self.screened, owner_grades, {}, ai_grades)
        sel = {r["plot_id"]: r for r in P.select(self.screened, merged) if r["selected"]}
        sources = {r["label_source"] for r in sel.values() if r["status"] == "final"}
        self.assertEqual(sources, {"owner", "ai_adopted"})
        self.assertEqual(sel[self.order[45]]["status"], "pending", "a review-needed AI grade is never adopted")
        self.assertEqual(sel[self.order[0]]["label_source"], "owner")

    def test_ai_never_replaces_crowd_audit_or_confirmations(self):
        agreement = {r["plot_id"]: {"agreeing": 3, "total": 3, "source": "t"} for r in self.screened}
        merged, g = A.merge(self.screened, {}, agreement, self.ai)
        self.assertEqual(g, {}, "crowd-agreement rows (crowd / crowd_audited) are outside Amendment 2")
        self.assertEqual(merged, {})

    def test_cells_are_independent(self):
        other = screened_rfi(40, first_pid=50_000, survey="ao327")
        both = self.screened + other
        ai_grades = dict(self.ai) | A.validate_ai_grades([ai(r["plot_id"]) for r in other])
        _, g = A.merge(both, {pid: owner("rfi") for pid in self.order[:30]}, {}, ai_grades)
        self.assertTrue(g["gbncc/rfi"]["passes"])
        self.assertFalse(g["ao327/rfi"]["passes"])


class AuditSheetTest(unittest.TestCase):
    def test_review_rows_carry_the_note_and_audit_rows_are_blind(self):
        screened = screened_rfi(50)
        pids = [r["plot_id"] for r in screened]
        grades = A.validate_ai_grades([ai(p, flag="yes" if i == 0 else "no") for i, p in enumerate(pids)])
        sel = P.select(screened, {})
        sheet = A.audit_sheet(sel, screened, {}, {}, grades)
        review = [r for r in sheet if r["why"] == "review"]
        audit = [r for r in sheet if r["why"] == "audit"]
        self.assertEqual([r["plot_id"] for r in review], [pids[0]])
        self.assertIn("narrowband", review[0]["ai_note"])
        self.assertEqual(len(audit), 30, "max(30, 30% of 49)")
        for r in audit:
            self.assertEqual(r["ai_note"], "")
            self.assertNotIn("rfi", " ".join(str(v) for k, v in r.items() if k not in ("why",)).lower())
        self.assertEqual(len(A.audit_sheet(sel, screened, {}, {}, grades, limit=5)), 5)


class UnblindedTest(unittest.TestCase):
    """Plots whose AI label the owner already saw (the demonstration) are never blind audit rows."""

    def test_unblinded_plots_skip_the_audit_and_never_count(self):
        screened = screened_rfi(50)
        pids = [r["plot_id"] for r in screened]
        grades = A.validate_ai_grades([ai(p) for p in pids])
        sel = P.select(screened, {})
        order = sorted(pids, key=A.audit_order)
        seen = frozenset(order[:10])  # the first ten audit candidates
        audit = [r["plot_id"] for r in A.audit_sheet(sel, screened, {}, {}, grades, unblinded=seen) if r["why"] == "audit"]
        self.assertEqual(len(audit), 30)
        self.assertFalse(seen & set(audit))
        # owner grades of unblinded plots do not count toward the gate
        g = A.gate(screened, {p: owner("rfi") for p in order[:30]}, {}, grades, unblinded=seen)
        self.assertEqual(g["gbncc/rfi"]["audited"], 20)
        self.assertFalse(g["gbncc/rfi"]["passes"])


class WordingTest(unittest.TestCase):
    def test_qualifier_changes_only_with_ai_adopted_labels(self):
        self.assertEqual(E.qualifiers({}), E.REQUIRED_QUALIFIERS)
        self.assertEqual(E.qualifiers({"label_sources": {"owner": 5, "ai_adopted": 0}}), E.REQUIRED_QUALIFIERS)
        q = E.qualifiers({"label_sources": {"ai_adopted": 3}})
        self.assertEqual(q[0], "crowd plus AI-assisted, owner-audited labels")
        self.assertIn("not the full EXP-012 protocol", q)



from tests import test_exp012_pilot as TP  # noqa: E402

tsv = TP.tsv


class AiCliTest(TP.CliTest):
    """ai-grades, ai-report, sheet --ai-audit and status on a synthetic workspace (reuses the pilot CLI fixture)."""

    def test_ai_workflow(self):
        import csv as _csv
        ws = self.root / "ws"
        self.run_cli("authorize", "--kind", "verbal", "--granted-by", "synthetic PSC", "--listing", "yes", "--fetch", "no", "--evidence", "synthetic test")
        rfi = self.write("rfi.tsv", tsv([row(900000 + i, mjd=71000 + 3 * i, period=str(50 + 37 * i), count="1") for i in range(40)]))
        self.run_cli("import", rfi, "--survey", "gbncc", "--tab", "rfi")
        self.run_cli("sheet")
        sheet = sorted((ws / "sheets").glob("sheet_*.csv"))[-1]
        rows = list(_csv.DictReader(sheet.read_text().splitlines()))
        path = self.root / "ai.csv"
        with open(path, "w", newline="") as f:
            w = _csv.DictWriter(f, fieldnames=A.FIELDS)
            w.writeheader()
            for i, r in enumerate(rows):
                w.writerow(ai(r["plot_id"], flag="yes" if i == 0 else "no"))
        out = self.run_cli("ai-grades", str(path))
        self.assertIn(f"stored {len(rows)} provisional AI grades", out)
        with self.assertRaises(SystemExit):  # changing an AI grade means a new, conflicting record
            bad = self.root / "ai2.csv"
            with open(bad, "w", newline="") as f:
                w = _csv.DictWriter(f, fieldnames=A.FIELDS)
                w.writeheader()
                w.writerow(ai(rows[1]["plot_id"], label="noise"))
            self.run_cli("ai-grades", str(bad))
        self.assertEqual(len(list((ws / "ai_grades").glob("*.csv"))), 1)
        report = self.run_cli("ai-report")
        self.assertIn("Awaiting owner review: 1", report)
        self.assertIn("not adopted yet", report)
        status = self.run_cli("status")
        self.assertIn("Owner-audit gate", status)
        self.assertEqual(json.loads((ws / "status.json").read_text())["cells"]["gbncc/rfi"]["final_units"], 0, "nothing adopted before the audit")
        self.run_cli("sheet", "--ai-audit")
        audit = sorted((ws / "sheets").glob("sheet_*.csv"))[-1]
        arows = list(_csv.DictReader(audit.read_text().splitlines()))
        self.assertEqual([r["why"] for r in arows].count("review"), 1)
        self.assertEqual([r["why"] for r in arows].count("audit"), 30)
        # the owner agrees on every audited row: the gate passes and the rest are adopted
        filled = self.fill(audit, lambda r: "rfi")
        self.run_cli("grades", filled)
        self.run_cli("status")
        s = json.loads((ws / "status.json").read_text())
        self.assertTrue(s["ai_gate"]["gbncc/rfi"]["passes"])
        self.assertEqual(s["label_sources"], {"owner": 31, "ai_adopted": len(rows) - 31})
        self.assertEqual(s["pending_grades"], 0)


# Only this module's own CLI test: the inherited pilot tests run in test_exp012_pilot.
for _name in [n for n in dir(TP.CliTest) if n.startswith("test_")]:
    setattr(AiCliTest, _name, None)


if __name__ == "__main__":
    unittest.main()
