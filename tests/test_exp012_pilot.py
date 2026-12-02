"""Tests for the EXP-012P pilot tracker (src/exp012/pilot.py, scripts/exp012_pilot_tracker.py).

Synthetic listings and tracked repository metadata only. No network, no PSC data.
"""

from __future__ import annotations

import csv
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import collection as C
from src.exp012 import pilot as P

EMPTY_EXCL = {"plot_ids": [], "nights": [], "used_pulsars": [], "unidentified_sources": []}
NO_MATCH = {"match_class": "D no catalogue match", "jname": None, "alts": []}


def row(pid, mjd=61000, ra="13:20:00", dec="-30:00:00", period="100.0", dm="5.0", grade="RFI", count="3"):
    return {"plot_id": str(pid), "ra": ra, "dec": dec, "mjd": str(mjd), "period_ms": period, "dm": dm, "chi2": "2.0", "grade": grade, "psc_count": count}


def imp(index, survey, tab, rows):
    return {"index": index, "survey": survey, "tab": tab, "rows": rows}


def run_select(imports, matches_fn=None, grades=None, excl=EMPTY_EXCL):
    rows, dup = P.replay(imports)
    matches = [matches_fn(r) if matches_fn else NO_MATCH for r in rows]
    screened = P.screen_rows(rows, excl, matches)
    return screened, P.select(screened, grades or {}), dup


class ReplayTest(unittest.TestCase):
    def test_repeats_and_conflicts(self):
        rows, dup = P.replay([imp(1, "gbncc", "rfi", [row(1), row(2)]), imp(2, "gbncc", "rfi", [row(2)]), imp(3, "gbncc", "noise", [row(1, grade="Noise")])])
        self.assertEqual([r["plot_id"] for r in rows], ["1", "2"])
        self.assertEqual(dup, {"repeats_skipped": 2, "conflicting_plots": 1})
        self.assertTrue(rows[0]["conflict"])
        self.assertFalse(rows[1]["conflict"])


class ScreenTest(unittest.TestCase):
    def test_reasons(self):
        imports = [imp(1, "gbncc", "rfi", [row(1), row(2, grade="Noise"), row(3)]), imp(2, "gbncc", "known_pulsars", [row(4, grade="Known"), row(5, grade="Known")])]
        m = {"1": NO_MATCH, "2": NO_MATCH, "3": {"match_class": "A direct", "jname": "J1", "alts": []}, "4": NO_MATCH, "5": {"match_class": "A direct", "jname": "J2", "alts": []}}
        screened, _, _ = run_select(imports, lambda r: m[r["plot_id"]])
        reasons = {r["plot_id"]: r["reason"] for r in screened}
        self.assertEqual(reasons, {"1": None, "2": "grade_does_not_match_tab", "3": "rfi_or_noise_row_matches_catalogued_pulsar", "4": "known_tab_without_accepted_atnf_match", "5": None})

    def test_existing_exclusions_apply(self):
        excl = {"plot_ids": ["1"], "nights": [["gbncc", 61000]], "used_pulsars": [], "unidentified_sources": []}
        screened, _, _ = run_select([imp(1, "gbncc", "rfi", [row(1, mjd=62000), row(2, mjd=61000), row(3, mjd=62000)])], excl=excl)
        self.assertEqual([r["reason"] for r in screened], ["plot_already_used", "night_already_used", None])


class LabelTest(unittest.TestCase):
    def test_routes(self):
        base = {"tab_class": "rfi", "match_class": "D", "plot_id": "1"}
        self.assertEqual(P.route(base | {"psc_count": 1}), "owner_grades")
        self.assertIn(P.route(base | {"psc_count": 3}), ("crowd", "crowd_audited"))
        self.assertEqual(P.route({"tab_class": "known_pulsar", "match_class": "A", "psc_count": 1, "plot_id": "1"}), "atnf_and_crowd")
        self.assertEqual(P.route({"tab_class": "known_pulsar", "match_class": "B2", "psc_count": 1, "plot_id": "1"}), "owner_confirms")
        share = sum(P.route(base | {"plot_id": str(i), "psc_count": 2}) == "crowd_audited" for i in range(4000)) / 4000
        self.assertAlmostEqual(share, P.AUDIT_SHARE, delta=0.02)

    def test_final_label_requires_owner_and_crowd_to_agree(self):
        r = {"route": "owner_grades", "tab_class": "rfi"}
        g = lambda lab, seen="no": {"label": lab, "seen_before": seen}  # noqa: E731
        self.assertEqual(P.final_label(r, None), ("", "pending"))
        self.assertEqual(P.final_label(r, g("rfi")), ("rfi", "final"))
        self.assertEqual(P.final_label(r, g("noise")), ("", "uncertain"))
        self.assertEqual(P.final_label(r, g("pulsar_like")), ("", "excluded_possible_discovery"))
        self.assertEqual(P.final_label(r, g("rfi", "seen_with_extension")), ("", "excluded_seen_with_extension"))
        c = {"route": "owner_confirms", "tab_class": "known_pulsar"}
        self.assertEqual(P.final_label(c, g("confirmed")), ("known_pulsar", "final"))
        self.assertEqual(P.final_label(c, g("harmonic")), ("", "excluded_harmonic"))

    def test_validate_grades(self):
        ok = [{"plot_id": "1", "kind": "pool", "label": "RFI ", "seen_before": "no"}]
        self.assertEqual(P.validate_grades(ok)["1"]["label"], "rfi")
        with self.assertRaises(ValueError):
            P.validate_grades([{"plot_id": "1", "kind": "pool", "label": "", "seen_before": "no"}])
        with self.assertRaises(ValueError):
            P.validate_grades([{"plot_id": "1", "kind": "pool", "label": "rfi", "seen_before": ""}])


class SelectionTest(unittest.TestCase):
    def rfi_rows(self, start, nights, per_night, count="3", first_night=61000):
        return [row(start + n * 10 + i, mjd=first_night + n, count=count) for n in range(nights) for i in range(per_night)]

    def test_caps_targets_and_reserve(self):
        _, sel, _ = run_select([imp(1, "gbncc", "rfi", self.rfi_rows(1000, 60, 3))])
        chosen = [r for r in sel if r["selected"]]
        self.assertEqual(len({r["night"] for r in chosen}), P.TARGETS["gbncc"]["rfi_nights"])
        self.assertEqual(len(chosen), P.TARGETS["gbncc"]["rfi_nights"] * P.CAPS["rfi"])
        self.assertEqual(sum(r["status"] == "over_unit_cap" for r in sel), 50)
        self.assertEqual(sum(r["status"] == "reserve" for r in sel), 30)

    def test_later_imports_never_displace_earlier_selections(self):
        first = [imp(1, "gbncc", "rfi", self.rfi_rows(1000, 30, 2))]
        _, a, _ = run_select(first)
        _, b, _ = run_select(first + [imp(2, "gbncc", "rfi", self.rfi_rows(5000, 40, 2, first_night=62000))])
        chosen_a = {r["plot_id"] for r in a if r["selected"]}
        chosen_b = {r["plot_id"] for r in b if r["selected"]}
        self.assertTrue(chosen_a <= chosen_b)
        self.assertEqual(len({r["night"] for r in b if r["selected"]}), 50)

    def test_uncertain_unit_is_refilled(self):
        rows = [row(i, mjd=61000 + i, count="1") for i in range(51)]
        _, sel, _ = run_select([imp(1, "gbncc", "rfi", rows)])
        first = next(r for r in sel if r["selected"])
        reserve = [r for r in sel if r["status"] == "reserve"]
        self.assertEqual(len(reserve), 1)
        _, sel2, _ = run_select([imp(1, "gbncc", "rfi", rows)], grades={first["plot_id"]: {"label": "noise", "seen_before": "no", "kind": "pool"}})
        self.assertEqual(next(r for r in sel2 if r["plot_id"] == first["plot_id"])["status"], "uncertain")
        self.assertTrue(next(r for r in sel2 if r["plot_id"] == reserve[0]["plot_id"])["selected"])

    def test_audit_escalation(self):
        rows = self.rfi_rows(1000, 50, 2, count="3")
        _, sel, _ = run_select([imp(1, "gbncc", "rfi", rows)])
        audited = [r for r in sel if r["selected"] and r["route"] == "crowd_audited"]
        self.assertGreaterEqual(len(audited), P.AUDIT_MIN)
        bad = {r["plot_id"]: {"label": "noise", "seen_before": "no", "kind": "pool"} for r in audited}
        _, sel2, _ = run_select([imp(1, "gbncc", "rfi", rows)], grades=bad)
        routes = {r["route"] for r in sel2 if r["selected"]}
        self.assertNotIn("crowd", routes)  # the whole cell is now graded by the owner
        self.assertIn("owner_grades", routes)

    def test_grading_sheet_is_blind(self):
        _, sel, _ = run_select([imp(1, "gbncc", "rfi", [row(i, mjd=61000 + i, count="1") for i in range(10)])])
        sheet = P.grading_sheet(sel, [])
        self.assertEqual(len(sheet), 10)
        self.assertEqual(set(sheet[0]), {"task_id", "plot_id", "survey", "kind", "atnf_name", "label", "seen_before", "notes"})


class ExistingListsTest(unittest.TestCase):
    """The finding behind Amendment 1: the repository's tab exports hold no eligible candidate."""

    def test_existing_listings_yield_nothing_new(self):
        rows = C.existing_rows(REPO_ROOT)
        with open(REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv", newline="") as f:
            excl = C.build_exclusions(rows, list(csv.DictReader(f)))
        listed = {r["plot_id"] for r in rows}
        self.assertEqual(len(listed), 3127)
        self.assertEqual(len(listed - set(excl["plot_ids"])), 0)


def tsv(rows):
    return "\n".join("\t".join([r["plot_id"], r["ra"], r["dec"], r["mjd"], r["period_ms"], r["dm"], r["chi2"], r["grade"], r["psc_count"]]) for r in rows) + "\n"


class CliTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location("exp012_pilot_tracker", REPO_ROOT / "scripts" / "exp012_pilot_tracker.py")
        self.cli = module_from_spec(spec)
        spec.loader.exec_module(self.cli)
        (self.root / "cat.db").write_text("PSRJ J9999+0000\nRAJ 05:00:00\nDECJ +10:00:00\nP0 0.5\nDM 40\n@-----\n")

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.cli.main(["--root", str(self.root / "ws"), "--catalogue", str(self.root / "cat.db"), *argv])
        return buf.getvalue()

    def test_workflow(self):
        rfi = self.root / "rfi.tsv"
        rfi.write_text("ID\tRA\tDEC\tMJD\tPeriod\tDM\tX2\tGrade\tCount\n" + tsv([row(800000 + i, mjd=70000 + i, count="1") for i in range(6)]))
        psr = self.root / "psr.tsv"
        psr.write_text(tsv([row(810000, mjd=70100, ra="05:00:00", dec="+10:00:00", period="500.0", dm="40.0", grade="Known", count="2")]))
        self.run_cli("import", str(rfi), "--survey", "gbncc", "--tab", "rfi")
        self.run_cli("import", str(psr), "--survey", "ao327", "--tab", "known_pulsars")
        with self.assertRaises(SystemExit):
            self.run_cli("import", str(rfi), "--survey", "gbncc", "--tab", "rfi")
        out = self.run_cli("status", "--rows")
        self.assertIn("Pending grades: 6", out)
        status = __import__("json").loads((self.root / "ws" / "status.json").read_text())
        self.assertEqual(status["cells"]["ao327/known_pulsar"]["final_units"], 1)  # strong ATNF match + crowd Known: no grading
        self.run_cli("sheet")
        sheet = self.root / "ws" / "sheets" / "sheet_001.csv"
        rows = list(csv.DictReader(io.StringIO(sheet.read_text())))
        for r in rows:
            r["label"], r["seen_before"] = "rfi", "no"
        rows[0]["label"] = "noise"
        filled = self.root / "filled.csv"
        with open(filled, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        self.run_cli("grades", str(filled))
        out = self.run_cli("status")
        self.assertIn("Pending grades: 0", out)
        status = __import__("json").loads((self.root / "ws" / "status.json").read_text())
        self.assertEqual(status["cells"]["gbncc/rfi"]["final_units"], 5)
        with self.assertRaises(SystemExit):
            self.run_cli("fetch-list")  # no authorization recorded
        (self.root / "ws" / "authorization.txt").write_text("synthetic test\n")
        out = self.run_cli("fetch-list")
        self.assertIn("6 plots listed", out)


if __name__ == "__main__":
    unittest.main()
