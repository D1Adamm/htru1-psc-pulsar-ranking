"""Tests for the EXP-012P pilot tracker (src/exp012/pilot.py, scripts/exp012_pilot_tracker.py).

Synthetic listings and tracked repository metadata only. No network, no PSC data.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np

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


def run_select(imports, matches_fn=None, grades=None, excl=EMPTY_EXCL, agreement=None):
    rows, dup = P.replay(imports)
    matches = [matches_fn(r) if matches_fn else NO_MATCH for r in rows]
    screened = P.screen_rows(rows, excl, matches)
    return screened, P.select(screened, grades or {}, agreement), dup


def agree_all(imports, agreeing=3, total=3):
    return {r["plot_id"]: {"agreeing": agreeing, "total": total, "source": "test"} for i in imports for r in i["rows"]}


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
    def test_routes_need_recorded_agreement_not_a_grade_count(self):
        base = {"tab_class": "rfi", "match_class": "D", "plot_id": "1", "psc_count": 25}
        self.assertEqual(P.route(base), "owner_grades")  # a large Count alone is not agreement
        self.assertIn(P.route(base, {"agreeing": 3, "total": 3}), ("crowd", "crowd_audited"))
        self.assertEqual(P.route(base, {"agreeing": 1, "total": 1}), "owner_grades")  # one grader cannot agree with anyone
        self.assertEqual(P.route(base, {"agreeing": 2, "total": 3}), "owner_grades")  # 67% < 75%
        self.assertIn(P.route(base, {"agreeing": 3, "total": 4}), ("crowd", "crowd_audited"))
        self.assertEqual(P.route({"tab_class": "known_pulsar", "match_class": "A", "psc_count": 1, "plot_id": "1"}), "atnf_and_crowd")
        self.assertEqual(P.route({"tab_class": "known_pulsar", "match_class": "B2", "psc_count": 1, "plot_id": "1"}), "owner_confirms")
        share = sum(P.route(base | {"plot_id": str(i)}, {"agreeing": 2, "total": 2}) == "crowd_audited" for i in range(4000)) / 4000
        self.assertAlmostEqual(share, P.AUDIT_SHARE, delta=0.02)

    def test_validate_agreement(self):
        self.assertEqual(P.validate_agreement([{"plot_id": "7", "agreeing": "3", "total": "4"}])["7"]["agreeing"], 3)
        for bad in ({"plot_id": "7", "agreeing": "5", "total": "4"}, {"plot_id": "7", "agreeing": "x", "total": "4"}, {"plot_id": "7", "agreeing": "0", "total": "0"}):
            with self.assertRaises(ValueError):
                P.validate_agreement([bad])

    def test_authorization_needs_kind_scope_grantor_evidence_and_date(self):
        self.assertFalse(P.authorization_allows(None, "listing_imports"))
        rec = {"kind": "written", "granted_by": "PSC support", "listing_imports": True, "plot_fetch": False, "evidence": "PSC email", "date": "2026-12-05"}
        self.assertTrue(P.authorization_allows(rec, "listing_imports"))
        self.assertFalse(P.authorization_allows(rec, "plot_fetch"))
        self.assertFalse(P.authorization_allows(rec | {"evidence": " "}, "listing_imports"))
        self.assertFalse(P.authorization_allows(rec | {"granted_by": ""}, "listing_imports"))
        # a verbal grant counts, recorded as verbal; a record without a stated kind does not
        self.assertTrue(P.authorization_allows(rec | {"kind": "verbal", "date": "not stated"}, "listing_imports"))
        self.assertFalse(P.authorization_allows({k: v for k, v in rec.items() if k != "kind"}, "listing_imports"))
        self.assertFalse(P.authorization_allows(rec | {"kind": "implied"}, "listing_imports"))

    def test_avoid_guide_compresses_nights(self):
        g = P.avoid_guide({"used_pulsars": ["J1"], "nights": [["gbncc", 5], ["gbncc", 6], ["gbncc", 9], ["ao327", 1]]})
        self.assertEqual(g["excluded_nights"], {"ao327": [[1, 1]], "gbncc": [[5, 6], [9, 9]]})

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
        partial = ok + [{"plot_id": "2", "kind": "pool", "label": "", "seen_before": ""}]
        self.assertEqual(list(P.validate_grades(partial)), ["1"])  # blank rows wait for a later session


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
        imports = [imp(1, "gbncc", "rfi", self.rfi_rows(1000, 50, 2, count="3"))]
        agreement = agree_all(imports)
        _, sel, _ = run_select(imports, agreement=agreement)
        audited = [r for r in sel if r["selected"] and r["route"] == "crowd_audited"]
        self.assertGreaterEqual(len(audited), P.AUDIT_MIN)
        bad = {r["plot_id"]: {"label": "noise", "seen_before": "no", "kind": "pool"} for r in audited}
        _, sel2, _ = run_select(imports, grades=bad, agreement=agreement)
        routes = {r["route"] for r in sel2 if r["selected"]}
        self.assertNotIn("crowd", routes)  # the whole cell is now graded by the owner
        self.assertIn("owner_grades", routes)

    def test_grading_sheet_is_blind(self):
        _, sel, _ = run_select([imp(1, "gbncc", "rfi", [row(i, mjd=61000 + i, count="1") for i in range(10)])])
        sheet = P.grading_sheet(sel, [])
        self.assertEqual(len(sheet), 10)
        self.assertEqual(set(sheet[0]), {"task_id", "plot_id", "survey", "kind", "url", "atnf_name", "label", "seen_before", "notes"})
        linked = P.grading_sheet(sel, [], "https://example.test/plot/{plot_id}", limit=4)
        self.assertEqual(len(linked), 4)
        self.assertEqual(linked[0]["url"], f"https://example.test/plot/{linked[0]['plot_id']}")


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


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload, self.status_code, self.ok, self.reason = payload, status, status == 200, "OK" if status == 200 else "Forbidden"

    def json(self):
        return self.payload


class FakeSession:
    """Stands in for requests.Session: synthetic plot JSON, no network."""

    def __init__(self, fail_on=None):
        self.calls, self.fail_on = [], fail_on
        self.rng = np.random.default_rng(3)

    def get(self, url, headers=None, timeout=None):
        pid = url.rstrip("/").split("/")[-2]
        self.calls.append(pid)
        if pid == self.fail_on:
            return FakeResponse({}, 403)
        nbins = 64
        f, t = self.rng.random((32, nbins)), self.rng.random((16, nbins))
        if int(pid) < 820000:  # synthetic pulsars
            f[:, 10:13] += 3
            t[:, 10:13] += 3
        return FakeResponse({"FvP": f.tolist(), "TvP": t.tolist(), "meta": {"plot_id": pid}})


class CliTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location("exp012_pilot_tracker", REPO_ROOT / "scripts" / "exp012_pilot_tracker.py")
        self.cli = module_from_spec(spec)
        spec.loader.exec_module(self.cli)
        cat, self.psr = [], {}
        for s, dec0 in (("gbncc", 50), ("ao327", 20)):
            rows = []
            for j in range(12):
                ra, dec, p0, dm = 2 + 25 * j, dec0 + (j % 3) * 2, 0.11 + 0.037 * j, 15.0 + 9 * j
                cat.append(f"PSRJ J{s}{j:02d}\nRAJ {ra // 15:02d}:{(ra % 15) * 4:02d}:00\nDECJ +{dec:02d}:00:00\nP0 {p0}\nDM {dm}\n@-----")
                rows.append(row((810000 if s == "gbncc" else 815000) + j, mjd=70000 + j + (0 if s == "gbncc" else 300), ra=f"{ra // 15:02d}:{(ra % 15) * 4:02d}:00", dec=f"+{dec:02d}:00:00",
                                period=str(p0 * 1000), dm=str(dm), grade="Known", count="2"))
            self.psr[s] = rows
        (self.root / "cat.db").write_text("\n".join(cat) + "\n")

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.cli.main(["--root", str(self.root / "ws"), "--catalogue", str(self.root / "cat.db"), *argv])
        return buf.getvalue()

    def write(self, name, text):
        (self.root / name).write_text(text)
        return str(self.root / name)

    def fill(self, sheet, label_fn, only=None):
        rows = list(csv.DictReader(io.StringIO(sheet.read_text())))
        for i, r in enumerate(rows):
            if only is None or i < only:
                r["label"], r["seen_before"] = label_fn(r), "no"
        out = self.root / f"filled_{sheet.stem}_{only}.csv"
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        return str(out)

    def test_full_pilot_workflow(self):
        ws = self.root / "ws"
        files = {}
        for s, base in (("gbncc", 820000), ("ao327", 830000)):
            off = 0 if s == "gbncc" else 300
            files[(s, "rfi")] = self.write(f"{s}_rfi.tsv", "ID\tRA\tDEC\tMJD\tPeriod\tDM\tX2\tGrade\tCount\n" + tsv([row(base + i, mjd=71000 + off + i // 2, period=str(50 + 37 * i), count="1") for i in range(40)]))
            files[(s, "noise")] = self.write(f"{s}_noise.tsv", tsv([row(base + 500 + i, mjd=72000 + off + i // 4, period=str(3 + i), grade="Noise", count="3") for i in range(12)]))
            files[(s, "known_pulsars")] = self.write(f"{s}_psr.tsv", tsv(self.psr[s]))
        # nothing PSC-derived is accepted before authorization is recorded
        for cmd in ("check", "import"):
            with self.assertRaises(SystemExit):
                self.run_cli(cmd, files[("gbncc", "rfi")], "--survey", "gbncc", "--tab", "rfi")
        self.assertFalse((ws / "imports").exists())
        self.assertIn("Pulsars (88)", self.run_cli("guide"))  # the guide needs no PSC data
        self.run_cli("authorize", "--kind", "written", "--granted-by", "synthetic PSC", "--listing", "yes", "--fetch", "no", "--evidence", "synthetic test", "--date", "2026-12-05")
        out = self.run_cli("check", files[("gbncc", "rfi")], "--survey", "gbncc", "--tab", "rfi")
        self.assertIn("Nothing was stored", out)
        self.assertFalse((ws / "imports").exists())
        for (s, tab), path in files.items():
            self.run_cli("import", path, "--survey", s, "--tab", tab)
        with self.assertRaises(SystemExit):
            self.run_cli("import", files[("gbncc", "rfi")], "--survey", "gbncc", "--tab", "rfi")
        noise_ids = [r.split("\t")[0] for s in ("gbncc", "ao327") for r in (self.root / f"{s}_noise.tsv").read_text().splitlines()]
        self.run_cli("agreement", self.write("agree.csv", "plot_id,agreeing,total\n" + "".join(f"{p},3,3\n" for p in noise_ids)))
        self.run_cli("config", "--plot-url-template", "https://example.test/plot/{plot_id}")
        self.run_cli("status")
        status = json.loads((ws / "status.json").read_text())
        self.assertEqual(status["cells"]["gbncc/known_pulsar"]["final_units"], 12)  # strong ATNF match: no grading
        noise = status["cells"]["gbncc/noise"]
        self.assertEqual(noise["pending_grades"], noise["routes"].get("crowd_audited", 0))  # agreed crowd labels need only the audit
        self.run_cli("sheet", "--limit", "10")
        first = ws / "sheets" / "sheet_001.csv"
        self.assertTrue(list(csv.DictReader(io.StringIO(first.read_text())))[0]["url"].startswith("https://example.test/plot/"))
        # owner disagrees on a few RFI rows: they become uncertain and are refilled
        truth = lambda r: "noise" if int(r["plot_id"]) % 1000 >= 500 else ("uncertain" if int(r["plot_id"]) % 7 == 0 else "rfi")  # noqa: E731
        self.run_cli("grades", self.fill(first, truth, only=6))  # a partial session
        self.run_cli("sheet")
        second = sorted((ws / "sheets").glob("sheet_*.csv"))[-1]
        self.run_cli("grades", self.fill(second, truth))
        self.assertEqual(len(list(csv.DictReader(io.StringIO(second.read_text())))) >= 4, True)  # rows left blank come back on the next sheet
        self.run_cli("status")
        self.assertEqual(json.loads((ws / "status.json").read_text())["pending_grades"], 0)
        with self.assertRaises(SystemExit):
            self.run_cli("fetch-list")  # fetching not authorized
        with self.assertRaises(SystemExit):  # an authorization must state its kind
            self.run_cli("authorize", "--granted-by", "synthetic PSC", "--listing", "yes", "--fetch", "yes", "--evidence", "x")
        self.run_cli("authorize", "--kind", "verbal", "--granted-by", "synthetic PSC lead", "--listing", "yes", "--fetch", "yes", "--evidence", "synthetic conversation")
        self.assertEqual(json.loads((ws / "authorization.json").read_text())["kind"], "verbal")
        self.assertEqual(json.loads((ws / "authorization.json").read_text())["date"], "not stated")
        self.assertTrue((ws / "authorization_history").exists())
        self.assertIn("Authorization recorded (verbal)", self.run_cli("status"))
        out = self.run_cli("fetch-list")
        listed = list(csv.DictReader(io.StringIO((ws / "fetch_list.csv").read_text())))
        n_uncertain = int(out.split(" uncertain for the sensitivity analysis")[0].rsplit(", ", 1)[1])
        self.assertGreater(n_uncertain, 0)  # uncertain rows are fetched for the pre-specified sensitivity analysis
        args = self.cli.main.__globals__["argparse"].Namespace(root=ws, catalogue=self.root / "cat.db", max=10, delay=3.0)
        sleeps = []
        with redirect_stdout(io.StringIO()):
            self.cli.cmd_fetch(args, session=FakeSession(), sleep=sleeps.append)
        self.assertEqual((len(list((ws / "raw").glob("*.json"))), sleeps), (10, [3.0] * 9))  # rate-limited, capped per run
        args.max = 1000
        failing = FakeSession(fail_on=listed[20]["plot_id"])
        with redirect_stdout(io.StringIO()) as out:
            self.cli.cmd_fetch(args, session=failing, sleep=lambda s: None)
        self.assertIn("stopped at plot", out.getvalue())  # stops at the first refusal; never retries blindly
        with redirect_stdout(io.StringIO()):
            self.cli.cmd_fetch(args, session=FakeSession(), sleep=lambda s: None)
        self.assertEqual(len(list((ws / "raw").glob("*.json"))), len(listed))
        with self.assertRaises(SystemExit):
            self.cli.main(["--root", str(ws), "fetch", "--delay", "0.1"])  # faster than one request per second is refused
        summary_dir = self.root / "summary"
        with self.assertRaises(SystemExit):  # targets are far from met in this synthetic set
            self.run_cli("freeze", "--summary-dir", str(summary_dir), "--skip-commit-check", "--amendment", self.write("amend.md", "synthetic\n"))
        self.run_cli("freeze", "--accept-shortfall", "--summary-dir", str(summary_dir), "--skip-commit-check", "--amendment", str(self.root / "amend.md"))
        summary = json.loads((summary_dir / "summary.json").read_text())
        self.assertTrue(summary["accepted_shortfall"])
        self.assertEqual(summary["survey_roles"], {"ao327": "descriptive_only", "gbncc": "descriptive_only"})  # 12 sources < 30
        self.assertNotIn("plot_id", json.dumps(summary))
        self.assertEqual(summary["authorization"]["kind"], "verbal")
        self.assertEqual(sum(summary["counts"][s]["uncertain_rows"] for s in ("ao327", "gbncc")), n_uncertain)
        sealed = json.loads((ws / "sealed" / "manifest.json").read_text())["records"]
        self.assertEqual(sum(r["label_uncertain"] for r in sealed), n_uncertain)
        self.assertFalse(any(r["primary"] for r in sealed if r["label_uncertain"]))  # never in the primary population
        manifest = ws / "sealed" / "manifest.json"
        self.assertEqual(summary["data_manifest_sha256"], hashlib.sha256(manifest.read_bytes()).hexdigest())
        (self.root / "rec.json").write_text(json.dumps({"data_manifest_sha256": summary["data_manifest_sha256"]}))
        guard = C.SplitGuard(manifest, self.root / "rec.json", self.root / "none", self.root / "none", committed=lambda p: True)
        self.assertEqual(len(guard.plot_ids("P")), len(listed))
        with self.assertRaises(SystemExit):
            self.run_cli("freeze", "--accept-shortfall", "--summary-dir", str(self.root / "s2"), "--skip-commit-check", "--amendment", str(self.root / "amend.md"))


if __name__ == "__main__":
    unittest.main()
