"""Tests for the EXP-012 collection workflow (src/exp012/collection.py, scripts/exp012_collection.py).

Everything here is synthetic or reads tracked repository metadata. No network, no PSC data.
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
from sklearn.metrics import cohen_kappa_score

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import collection as C


def cand(pid, survey="gbncc", night=60000, ra=10.0, dec=20.0, dm=30.0, period=100.0, consensus="rfi"):
    return {"plot_id": str(pid), "survey": survey, "night": night, "mjd": night + 0.3, "ra_deg": ra, "dec_deg": dec, "period_ms": period, "dm": dm, "sigma": 8.0, "psc_consensus": consensus, "psc_count": 3}


NO_MATCH = {"match_class": "D no catalogue match", "jname": None, "alts": []}


def match(name, cls="A direct"):
    return {"match_class": cls, "jname": name, "alts": []}


class WorkspaceIgnoredTest(unittest.TestCase):
    def test_workspace_contents_are_git_ignored(self):
        import subprocess

        for rel in ("data/exp012/export.csv", "data/exp012/raw/1.json", "data/exp012/sealed/B/raw/2.json", "data/exp012/sheets/G1_pool.csv"):
            self.assertEqual(subprocess.run(["git", "check-ignore", "-q", rel], cwd=REPO_ROOT).returncode, 0, rel)
        self.assertNotEqual(subprocess.run(["git", "check-ignore", "-q", "data/exp012/.gitignore"], cwd=REPO_ROOT).returncode, 0)


class StableRankTest(unittest.TestCase):
    def test_deterministic_and_salted(self):
        self.assertEqual(C.stable_rank("x", 1), C.stable_rank("x", 1))
        self.assertNotEqual(C.stable_rank("x", 1), C.stable_rank("x", 1, salt=C.NATURAL_SALT))
        self.assertEqual(C.stable_rank("a"), hashlib.sha256(b"EXP-012|a").hexdigest())


class ExclusionTest(unittest.TestCase):
    def test_repository_exclusions_cover_all_existing_data(self):
        with open(REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv", newline="") as f:
            excl = C.build_exclusions(C.existing_rows(REPO_ROOT), list(csv.DictReader(f)))
        self.assertEqual(excl["counts"]["plot_ids"], 3127)
        self.assertEqual(excl["counts"]["used_pulsars"], 88)
        nights = {tuple(x) for x in excl["nights"]}
        for r in C.existing_rows(REPO_ROOT)[:200]:
            if r["survey"] and r["mjd"]:
                n = C.night_of(r["mjd"])
                self.assertTrue({(r["survey"], n - 1), (r["survey"], n), (r["survey"], n + 1)} <= nights)

    def test_unknown_survey_excludes_night_in_both_surveys_with_guard(self):
        rows = [{"plot_id": "1", "survey": None, "mjd": "60000.4", "ra": "01:00:00", "dec": "+10:00:00", "dm": "10"}]
        nights = {tuple(x) for x in C.build_exclusions(rows, [])["nights"]}
        self.assertEqual(nights, {(s, n) for s in C.SURVEYS for n in (59999, 60000, 60001)})


class ScreenTest(unittest.TestCase):
    def setUp(self):
        self.excl = {"plot_ids": ["9"], "nights": [["gbncc", 59000]], "used_pulsars": ["J0001+0001"], "unidentified_sources": [{"plot_id": "u", "ra_deg": 50.0, "dec_deg": 5.0, "dm": 40.0}]}

    def test_reasons_and_roles(self):
        cands = [cand(1), cand(9), cand(2, night=59000), cand(3), cand(4, ra=50.2, dec=5.0, dm=41.0), cand(5, survey="gbt820"), cand(6), cand(7)]
        cands[5]["survey"] = C.normalise_survey("GBT820")
        matches = [NO_MATCH, NO_MATCH, NO_MATCH, match("J0001+0001", "B1 anchored harmonic"), NO_MATCH, NO_MATCH, match("J0002+0002"), match("J0003+0003", "C2 weak (high-order or sky+DM only)")]
        out = C.screen(cands, self.excl, matches)
        self.assertEqual([r["reason"] for r in out], [None, "plot_already_used", "night_already_used", "pulsar_already_used", "near_unidentified_existing_source", "survey_out_of_scope", None, None])
        self.assertEqual(out[6]["role"], "known_pulsar")
        self.assertEqual((out[7]["role"], out[7]["weak_match"]), ("pool", True))  # weak matches stay out of the RFI/noise frame

    def test_cross_survey_source_goes_to_ao327(self):
        rows = C.screen([cand(1, survey="gbncc"), cand(2, survey="ao327"), cand(3, survey="gbncc")], {"plot_ids": [], "nights": [], "used_pulsars": [], "unidentified_sources": []},
                        [match("J1"), match("J1"), match("J2")])
        out = C.cross_survey_rule(rows)
        self.assertEqual([r["eligible"] for r in out], [False, True, True])
        self.assertEqual(out[0]["reason"], "source_assigned_to_ao327")

    def test_parse_candidate_requires_fields(self):
        with self.assertRaises(ValueError):
            C.parse_candidate({"plot_id": "1", "survey": "gbncc"})
        r = C.parse_candidate({"plot_id": "1", "survey": "AO327", "mjd": "60000.7", "ra": "01:00:00", "dec": "-01:30:00", "period_ms": "5", "dm": "10"})
        self.assertEqual((r["survey"], r["night"], round(r["ra_deg"], 6), round(r["dec_deg"], 6)), ("ao327", 60000, 15.0, -1.5))


class TargetsTest(unittest.TestCase):
    def counts(self, src, rfi, noise):
        return {s: {"eligible_sources": src[s], "eligible_rfi_nights": rfi[s], "eligible_noise_nights": noise[s]} for s in C.SURVEYS}

    def test_plentiful_data_and_hours_give_ideal(self):
        t = C.targets_from_feasibility(self.counts({"gbncc": 1000, "ao327": 1000}, {"gbncc": 2000, "ao327": 2000}, {"gbncc": 500, "ao327": 500}), 200, {"gbncc": True, "ao327": True})
        self.assertEqual(t["hours_tier"], "ideal")
        self.assertEqual(t["surveys"]["ao327"]["targets"], C.TIERS["ideal"]["ao327"] | {})
        self.assertEqual(t["natural_rows"], {"ao327": 800, "gbncc": 800})

    def test_scarce_ao327_collects_everything_and_hours_cap_the_tier(self):
        t = C.targets_from_feasibility(self.counts({"gbncc": 1000, "ao327": 150}, {"gbncc": 2000, "ao327": 2000}, {"gbncc": 500, "ao327": 500}), 70, {"gbncc": True, "ao327": False})
        self.assertEqual(t["hours_tier"], "recommended")  # 76 h with the natural sample, 64 without: natural dropped first
        self.assertEqual(t["natural_rows"], {"ao327": 0, "gbncc": 0})
        self.assertEqual(t["surveys"]["gbncc"]["targets"]["sources"], 300)
        self.assertEqual(t["surveys"]["ao327"]["targets"]["sources"], 150)  # 0.8 * 150 < minimum 150: all eligible
        self.assertEqual(t["surveys"]["ao327"]["tier_by_unit"]["sources"], "all_eligible")

    def test_tier_hours_match_the_planning_model(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location("plan_designs", REPO_ROOT / "scripts" / "plan_exp012_designs.py")
        plan = module_from_spec(spec)
        spec.loader.exec_module(plan)
        for tier in C.TIERS:
            e = plan.effort(C.TIERS[tier])["expert_hours"]
            self.assertEqual(round(e["total"]), C.TIER_EXPERT_HOURS[tier])
            self.assertEqual(round(e["natural_share"]), C.NATURAL_EXPERT_HOURS[tier])


class SelectionTest(unittest.TestCase):
    def test_cap_by_rank_is_deterministic(self):
        rows = [{"plot_id": str(i), "u": i % 2} for i in range(10)]
        a = C.cap_by_rank(rows, lambda r: r["u"], 3)
        self.assertEqual(len(a), 6)
        self.assertEqual(a, C.cap_by_rank(list(reversed(rows)), lambda r: r["u"], 3))

    def test_natural_night_count(self):
        self.assertEqual(C.natural_night_count(400, 1000), 40)
        self.assertEqual(C.natural_night_count(400, 100), 25)  # at most a quarter of the nights
        self.assertEqual(C.natural_night_count(400, 60), 0)  # fewer than 20 nights available: skipped
        self.assertEqual(C.natural_night_count(0, 1000), 0)

    def test_natural_nights_are_reserved_per_survey(self):
        nights = [(s, n) for s in C.SURVEYS for n in range(100)]
        r = C.reserve_natural_nights(nights, 20)
        self.assertEqual(len(r), 40)
        self.assertEqual(r, C.reserve_natural_nights(reversed(nights), 20))

    def test_natural_sample_weights_are_inverse_inclusion_probabilities(self):
        rows = [cand(i, night=1) | {"role": "pool"} for i in range(30)] + [cand(100 + i, night=1) | {"role": "known_pulsar", "jname": "J1"} for i in range(6)]
        out = C.natural_sample(rows, 10)
        r = [x for x in out if x["natural_stratum"] == "R"]
        k = [x for x in out if x["natural_stratum"] == "K"]
        self.assertEqual((len(r), len(k)), (10, 3))
        self.assertAlmostEqual(sum(x["weight"] for x in r), 30)
        self.assertAlmostEqual(sum(x["weight"] for x in k), 6)

    def test_quota_select_follows_target(self):
        rows_by_night = {("gbncc", n): [{"plot_id": f"{n}-{i}", "stratum": "a" if i < 3 else "b"} for i in range(6)] for n in range(50)}
        chosen = C.quota_select(rows_by_night, {"a": 0.25, "b": 0.75}, 3)
        share = sum(r["stratum"] == "a" for r in chosen) / len(chosen)
        self.assertEqual(len(chosen), 150)
        self.assertAlmostEqual(share, 0.25, delta=0.02)

    def test_stratum_bins(self):
        d = {"subbands": 64, "subints": 32, "phase_bins": 128, "blank_tvp_frac": 0.1, "alternating_blank_tvp": 1.0, "blank_fvp_frac": 0.0}
        self.assertEqual(C.stratum_of(d), (64, 32, 128, "le25", True, "0"))


class LabellingTest(unittest.TestCase):
    def test_blind_sheet_hides_class_and_shuffles_per_grader(self):
        rows = [cand(i) | {"purpose": "rfi_pool", "psc_consensus": "rfi", "set": "A"} for i in range(40)]
        g1, g2 = C.blind_sheet(rows, "G1", "pool"), C.blind_sheet(rows, "G2", "pool")
        self.assertEqual(set(g1[0]), {"task_id", "plot_id", "survey", "label", "notes"})
        self.assertNotEqual([r["plot_id"] for r in g1], [r["plot_id"] for r in g2])
        self.assertEqual({r["plot_id"] for r in g1}, {r["plot_id"] for r in g2})

    def test_kappa_matches_sklearn(self):
        rng = np.random.default_rng(0)
        a = list(rng.choice(["rfi", "noise", "uncertain"], 200))
        b = [x if rng.random() < 0.8 else "noise" for x in a]
        self.assertAlmostEqual(C.cohen_kappa(a, b), cohen_kappa_score(a, b))

    def test_merge_with_adjudication(self):
        g1 = [{"plot_id": "1", "survey": "gbncc", "label": "rfi"}, {"plot_id": "2", "survey": "gbncc", "label": "rfi"}, {"plot_id": "3", "survey": "gbncc", "label": "noise"}]
        g2 = [{"plot_id": "1", "survey": "gbncc", "label": "rfi"}, {"plot_id": "2", "survey": "gbncc", "label": "noise"}, {"plot_id": "3", "survey": "gbncc", "label": "rfi"}]
        m = C.merge_labels(g1, g2)
        self.assertEqual(m["disagreements"], ["2", "3"])
        self.assertFalse(m["adjudication_complete"])
        self.assertEqual(m["final"]["2"], "uncertain")
        m = C.merge_labels(g1, g2, [{"plot_id": "2", "label": "rfi"}, {"plot_id": "3", "label": "uncertain"}])
        self.assertTrue(m["adjudication_complete"])
        self.assertEqual((m["final"]["1"], m["final"]["2"], m["final"]["3"]), ("rfi", "rfi", "uncertain"))

    def test_merge_rejects_blank_labels(self):
        g = [{"plot_id": "1", "survey": "gbncc", "label": ""}]
        with self.assertRaises(ValueError):
            C.merge_labels(g, g)


class SplitAndGateTest(unittest.TestCase):
    def test_assign_splits_one_third_per_stratum(self):
        units = [(("source", f"J{i}"), ("gbncc", "known_pulsar", "s1")) for i in range(90)] + [(("rfi", "gbncc", n), ("gbncc", "rfi", "s2")) for n in range(30)]
        split = C.assign_splits(units)
        self.assertEqual(sum(v == "A" for k, v in split.items() if k[0] == "source"), 30)
        self.assertEqual(sum(v == "A" for k, v in split.items() if k[0] == "rfi"), 10)
        self.assertEqual(split, C.assign_splits(list(reversed(units))))

    def test_gates(self):
        g2 = C.gate_g2({"J1": {(1, 1, 1)}, "J2": {(2, 2, 2)}}, {(1, 1, 1)})
        self.assertEqual((g2["shape_matched_share"], g2["passes"]), (0.5, False))
        rng = np.random.default_rng(1)
        same = C.gate_g3_smd(rng.normal(size=(500, 2)), rng.normal(size=(500, 2)), ["a", "b"])
        shifted = C.gate_g3_smd(rng.normal(size=(500, 2)) + [1, 0], rng.normal(size=(500, 2)), ["a", "b"])
        self.assertTrue(same["passes"])
        self.assertFalse(shifted["passes"])
        self.assertTrue(C.gate_g4({"kappa": {"gbncc": 0.7}, "adjudication_complete": True})["passes"])
        self.assertFalse(C.gate_g4({"kappa": {"gbncc": 0.5}, "adjudication_complete": True})["passes"])


def counts(gb_a, gb_b, ao_a, ao_b, noise_rows=30, noise_nights=40):
    mk = lambda s, r: {"sources": s, "rfi_nights": r, "noise_rows": noise_rows}  # noqa: E731
    return {"gbncc": {"A": mk(*gb_a), "B": mk(*gb_b), "noise_nights": noise_nights, "natural_rows": 0},
            "ao327": {"A": mk(*ao_a), "B": mk(*ao_b), "noise_nights": noise_nights, "natural_rows": 400}}


class FallbackRuleTest(unittest.TestCase):
    def test_f1_two_stage(self):
        d = C.design_from_counts(counts((100, 133), (200, 267), (67, 100), (133, 200)))
        self.assertEqual((d["rule"], d["design"], d["selection_data"]), ("F1", "two_stage", "A"))
        self.assertEqual(d["confirmatory_surveys"], ["ao327", "gbncc"])
        self.assertTrue(d["winner_level_independently_confirmed"])
        self.assertEqual(d["natural_sample"], {"ao327": "run", "gbncc": "skipped"})

    def test_f2_single_stage(self):
        d = C.design_from_counts(counts((60, 80), (120, 160), (40, 60), (80, 120)))
        self.assertEqual((d["rule"], d["design"], d["selection_data"], d["h1_multiplicity"]), ("F2", "single_stage", "A+B", "holm_three_candidates"))
        self.assertFalse(d["winner_level_independently_confirmed"])

    def test_f3_one_survey_short(self):
        d = C.design_from_counts(counts((100, 133), (200, 267), (20, 60), (40, 120)))
        self.assertEqual((d["rule"], d["design"]), ("F3", "two_stage"))
        self.assertEqual((d["confirmatory_surveys"], d["descriptive_only_surveys"]), (["gbncc"], ["ao327"]))
        self.assertEqual(d["selection_surveys"], ["gbncc"])  # AO327 A has 20 sources < 30: ignored by the selection rule

    def test_f4_nothing_scored(self):
        d = C.design_from_counts(counts((20, 30), (40, 60), (10, 20), (20, 40)))
        self.assertEqual((d["rule"], d["design"], d["score_anything"]), ("F4", "none", False))

    def test_noise_and_a1_status(self):
        d = C.design_from_counts(counts((100, 133), (200, 267), (67, 100), (133, 200), noise_rows=5, noise_nights=1))
        self.assertEqual(d["noise_status"]["gbncc"], "provisional_single_night")
        self.assertEqual(d["a1_gate_backgrounds"]["gbncc"], "exp013_development")


class SplitGuardTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.manifest = self.dir / "manifest.json"
        self.manifest.write_text(json.dumps({"sets": {"A": ["1"], "B": ["2"], "N": ["3"]}}))
        self.sha = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        self.paths = {k: self.dir / f"{k}.json" for k in ("summary", "selection", "confirmation")}
        self.committed = set()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def guard(self):
        return C.SplitGuard(self.manifest, self.paths["summary"], self.paths["selection"], self.paths["confirmation"], committed=lambda p: p in self.committed)

    def record(self, kind, sha=None, commit=True):
        self.paths[kind].write_text(json.dumps({"data_manifest_sha256": sha or self.sha}))
        if commit:
            self.committed.add(self.paths[kind])

    def test_protocol_order(self):
        with self.assertRaises(PermissionError):
            self.guard().plot_ids("A")
        self.record("summary")
        self.assertEqual(self.guard().plot_ids("A"), ["1"])
        with self.assertRaises(PermissionError):
            self.guard().plot_ids("B")
        self.record("selection", commit=False)
        with self.assertRaises(PermissionError):
            self.guard().plot_ids("B")  # written but not committed
        self.record("selection")
        self.assertEqual(self.guard().plot_ids("B"), ["2"])
        with self.assertRaises(PermissionError):
            self.guard().plot_ids("N")
        self.record("confirmation")
        self.assertEqual(self.guard().plot_ids("N"), ["3"])

    def test_record_for_another_manifest_refused(self):
        self.record("summary")
        self.record("selection", sha="0" * 64)
        with self.assertRaises(PermissionError):
            self.guard().plot_ids("B")


# ----------------------------------------------------------------------------- synthetic end-to-end run of the CLI


def ra_text(deg):
    h = deg / 15
    return f"{int(h):02d}:{int(h % 1 * 60):02d}:{(h * 3600) % 60:05.2f}"


def dec_text(deg):
    sign = "-" if deg < 0 else "+"
    d = abs(deg)
    return f"{sign}{int(d):02d}:{int(d % 1 * 60):02d}:{(d * 3600) % 60:05.2f}"


class EndToEndTest(unittest.TestCase):
    """Synthetic export -> exclusions -> screen -> targets -> select -> sheets -> merge -> freeze."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location("exp012_collection", REPO_ROOT / "scripts" / "exp012_collection.py")
        self.cli = module_from_spec(spec)
        spec.loader.exec_module(self.cli)
        rng = np.random.default_rng(7)
        cat, export, self.truth = [], [], {}
        pid = 900000000
        for s, dec0 in (("gbncc", 50.0), ("ao327", 20.0)):
            for j in range(16):  # pulsars, two detections each on separate nights
                ra, dec, dm, p0 = 3.0 + 20 * j, dec0 + (j % 4) * 3, 20.0 + 7 * j, 0.1 + 0.031 * j
                name = f"J{s}{j:02d}"
                cat.append(f"PSRJ {name}\nRAJ {ra_text(ra)}\nDECJ {dec_text(dec)}\nP0 {p0}\nDM {dm}\n@-----")
                for d in range(2):
                    pid += 1
                    export.append({"plot_id": pid, "survey": s.upper() if s == "ao327" else s, "mjd": 61000 + 3 * j + d + (0 if s == "gbncc" else 500) + 0.2, "ra": ra_text(ra), "dec": dec_text(dec),
                                   "period_ms": p0 * 1000, "dm": dm, "sigma": 9, "psc_consensus": "known", "psc_count": 2})
                    self.truth[str(pid)] = "pulsar"
            for n in range(40 if s == "gbncc" else 90):  # nights with pool candidates
                night = 62000 + n + (0 if s == "gbncc" else 500)
                for i in range(6):
                    pid += 1
                    kind = "noise" if n % 4 == 0 else "rfi"
                    export.append({"plot_id": pid, "survey": s, "mjd": night + 0.5, "ra": ra_text(200 + rng.random()), "dec": dec_text(-30.0 - rng.random()),
                                   "period_ms": float(rng.uniform(1, 2000)), "dm": float(rng.uniform(0, 300)), "sigma": 6, "psc_consensus": kind, "psc_count": 3})
                    self.truth[str(pid)] = kind
        (self.root / "cat.db").write_text("\n".join(cat) + "\n")
        with open(self.root / "export.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(export[0]))
            w.writeheader()
            w.writerows(export)
        self.rng = rng

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.cli.main(["--root", str(self.root / "ws"), *argv])
        return buf.getvalue()

    def fake_fetch(self):
        """Stand-in for the approved access route: synthetic arrays for every listed plot."""
        raw = self.root / "ws" / "raw"
        raw.mkdir(parents=True)
        for r in csv.DictReader(io.StringIO((self.root / "ws" / "fetch_list.csv").read_text())):
            nbins = 64 if int(r["plot_id"]) % 2 else 128
            f, t = self.rng.random((32, nbins)), self.rng.random((16, nbins))
            if self.truth[r["plot_id"]] == "pulsar":
                f[:, 10:13] += 3
                t[:, 10:13] += 3
            (raw / f"{r['plot_id']}.json").write_text(json.dumps({"FvP": f.tolist(), "TvP": t.tolist()}))

    def fill(self, name, label_fn):
        path = self.root / "ws" / "sheets" / name
        rows = list(csv.DictReader(io.StringIO(path.read_text())))
        if not rows:
            return
        for r in rows:
            r["label"] = label_fn(r)
        path.unlink()
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    def test_full_workflow(self):
        ws = self.root / "ws"
        ws.mkdir()
        (ws / "exclusions.json").write_text(json.dumps({"plot_ids": [], "nights": [["gbncc", 62039]], "used_pulsars": ["Jgbncc15"], "unidentified_sources": []}))
        out = json.loads(self.run_cli("screen", "--export", str(self.root / "export.csv"), "--catalogue", str(self.root / "cat.db")))
        self.assertEqual(out["counts"]["gbncc"]["eligible_sources"], 15)  # one pulsar already used
        self.assertEqual(out["reasons"]["night_already_used"], 6)
        with self.assertRaises(FileExistsError):
            self.run_cli("screen", "--export", str(self.root / "export.csv"), "--catalogue", str(self.root / "cat.db"))
        t = json.loads(self.run_cli("targets", "--expert-hours", "200", "--natural-frame", "ao327"))
        self.assertEqual(t["surveys"]["ao327"]["tier_by_unit"]["sources"], "all_eligible")
        sel = json.loads(self.run_cli("select"))
        self.assertGreater(sel["by_purpose"]["natural"], 0)
        self.fake_fetch()
        self.run_cli("sheets")
        pool_label = lambda r: {"rfi": "rfi", "noise": "noise", "pulsar": "pulsar_like"}[self.truth[r["plot_id"]]]  # noqa: E731
        self.fill("G1_pool.csv", pool_label)
        self.fill("G2_pool.csv", lambda r: "uncertain" if int(r["plot_id"]) % 17 == 0 else pool_label(r))
        self.fill("E1_confirm.csv", lambda r: "confirmed")
        self.fill("E2_confirm.csv", lambda r: "confirmed")
        msg = self.run_cli("merge")
        self.assertIn("disagreements written", msg)
        self.fill("ADJ_pool.csv", pool_label)
        m = json.loads(self.run_cli("merge", "--adjudication", str(ws / "sheets" / "ADJ_pool.csv")))
        self.assertTrue(m["adjudication_complete"])
        summary_dir = self.root / "summary"
        (self.root / "protocol.md").write_text("synthetic protocol\n")
        self.run_cli("freeze", "--summary-dir", str(summary_dir), "--skip-commit-check", "--protocol", str(self.root / "protocol.md"))
        summary = json.loads((summary_dir / "summary.json").read_text())
        manifest_path = ws / "sealed" / "manifest.json"
        manifest = json.loads(manifest_path.read_text())
        self.assertEqual(summary["data_manifest_sha256"], hashlib.sha256(manifest_path.read_bytes()).hexdigest())
        # sets are disjoint, units are never split, raw files moved into their set
        sets = manifest["sets"]
        self.assertFalse(set(sets["A"]) & set(sets["B"]) or set(sets["A"]) & set(sets["N"]) or set(sets["B"]) & set(sets["N"]))
        unit_sets = {}
        for r in manifest["records"]:
            if r["set"] in ("A", "B"):
                unit = C.unit_key(r)
                unit_sets.setdefault(unit, set()).add(r["set"])
            self.assertTrue((ws / "sealed" / r["set"] / "raw" / f"{r['plot_id']}.json").exists())
        self.assertTrue(all(len(v) == 1 for v in unit_sets.values()))
        self.assertFalse(any((ws / "raw").glob("*.json")))
        # synthetic sample is far below G5: the fallback rule says score nothing
        self.assertEqual((summary["design"]["rule"], summary["design"]["score_anything"]), ("F4", False))
        self.assertNotIn("plot_id", json.dumps(summary))  # the committed summary carries no plot IDs
        with self.assertRaises(SystemExit):
            self.run_cli("freeze", "--summary-dir", str(self.root / "summary2"), "--skip-commit-check", "--protocol", str(self.root / "protocol.md"))


if __name__ == "__main__":
    unittest.main()
