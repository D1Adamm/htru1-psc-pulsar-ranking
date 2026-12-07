"""Tests for the EXP-012 known-pulsar feasibility audit (synthetic data only)."""

import unittest

from src.exp012 import collection as C
from src.exp012 import feasibility as F


def cand(pid, survey="ao327", night=57000, ra=50.0, dec=10.0, period=5.0, dm=20.0):
    return {"plot_id": pid, "survey": survey, "night": night, "mjd": float(night), "ra_deg": ra, "dec_deg": dec, "period_ms": period, "dm": dm, "tab": "known_pulsars"}


def match(jname, cls="A direct", ratio=(1, 1), sep=0.05, alts=()):
    return {"cls": cls, "jname": jname, "ratio": list(ratio), "sep": sep, "alts": list(alts)}


EMPTY = {"plot_ids": [], "nights": [], "used_pulsars": [], "unidentified_sources": []}


def flag(cands, matches, prior=(), excl=EMPTY, prior_pulsars=(), pilot_sources=(), scale=1.0):
    return F.flag_rows(cands, matches, list(prior), excl, set(prior_pulsars), set(pilot_sources), set(), fwhm_scale=scale)


class DedupeTest(unittest.TestCase):
    def test_reupload_kept_once(self):
        a = {"survey": "ao327", "ra": "03:37:48", "dec": "+17:12:03", "mjd": "57762", "period_ms": "2.733", "dm": "21.3", "plot_id": "1"}
        rows, n = F.dedupe([a, a | {"plot_id": "2"}, a | {"plot_id": "3", "dm": "21.4"}])
        self.assertEqual([r["plot_id"] for r in rows], ["1", "3"])
        self.assertEqual(n, 1)


class PolicyTest(unittest.TestCase):
    def test_shared_night_only_fails_strict(self):
        excl = EMPTY | {"nights": [["ao327", 57000]]}
        prior = [{"survey": "ao327", "night": 57000, "ra_deg": 80.0, "dec_deg": 10.0}]  # same night, far away
        (r,) = flag([cand("1")], [match("J0001+0001")], prior, excl)
        self.assertFalse(F.eligible(r, "P1_strict"))
        self.assertTrue(F.eligible(r, "P2_obs"))
        self.assertTrue(F.eligible(r, "P3_obs_pointing"))
        self.assertTrue(F.eligible(r, "P0_source_only"))

    def test_same_observation_fails_p2(self):
        prior = [{"survey": "ao327", "night": 57001, "ra_deg": 50.1, "dec_deg": 10.0}]  # adjacent day, inside the beam
        (r,) = flag([cand("1")], [match("J0001+0001")], prior)
        self.assertTrue(r["obs_shared"])
        self.assertFalse(F.eligible(r, "P2_obs"))
        self.assertTrue(F.eligible(r, "P1_strict"))  # P1 looks only at excluded nights

    def test_same_pointing_other_night_fails_p3_only(self):
        prior = [{"survey": "ao327", "night": 56000, "ra_deg": 50.1, "dec_deg": 10.0}]
        (r,) = flag([cand("1")], [match("J0001+0001")], prior)
        self.assertTrue(F.eligible(r, "P2_obs"))
        self.assertFalse(F.eligible(r, "P3_obs_pointing"))

    def test_beam_scale(self):
        prior = [{"survey": "ao327", "night": 56000, "ra_deg": 50.4, "dec_deg": 10.0}]  # ~0.39 deg: outside 1 FWHM, inside 2
        (r1,) = flag([cand("1")], [match("J0001+0001")], prior)
        (r2,) = flag([cand("1")], [match("J0001+0001")], prior, scale=2.0)
        self.assertFalse(r1["pointing_shared"])
        self.assertTrue(r2["pointing_shared"])

    def test_other_survey_prior_rows_ignored(self):
        prior = [{"survey": "gbncc", "night": 57000, "ra_deg": 50.0, "dec_deg": 10.0}]
        (r,) = flag([cand("1")], [match("J0001+0001")], prior)
        self.assertFalse(r["obs_shared"] or r["pointing_shared"])

    def test_source_rules_apply_to_every_policy(self):
        excl = EMPTY | {"used_pulsars": ["J0002+0002"], "plot_ids": ["3"]}
        rows = flag([cand("1"), cand("2"), cand("3"), cand("4")],
                    [match("J0002+0002"), match("J0009+0009", alts=["J0002+0002"]), match("J0003+0003"), match(None, cls="D no catalogue match")], excl=excl)
        for pol in F.POLICIES:
            self.assertEqual([F.eligible(r, pol) for r in rows], [False, False, False, False], pol)

    def test_alternatives_ignored_for_weak_classes(self):
        self.assertEqual(F.names_of(match("J1", cls="C1 unanchored simple harmonic", alts=["J2"])), {"J1"})
        self.assertEqual(F.names_of(match("J1", cls="B1 anchored harmonic", alts=["J2"])), {"J1", "J2"})

    def test_prior_listed_pulsar_excluded(self):
        (r,) = flag([cand("1")], [match("J0004+0004")], prior_pulsars=["J0004+0004"])
        self.assertFalse(F.eligible(r, "P0_source_only"))

    def test_unknown_policy(self):
        (r,) = flag([cand("1")], [match("J0001+0001")])
        with self.assertRaises(ValueError):
            F.eligible(r, "P9")


class SummaryTest(unittest.TestCase):
    def test_counts_and_cross_survey_rule(self):
        cands = [cand("1"), cand("2", ra=50.05), cand("3", survey="gbncc"), cand("4", survey="gbncc", ra=120.0, period=10.0)]
        ms = [match("J0001+0001"), match("J0001+0001", ratio=(2, 1)), match("J0001+0001"), match("J0005+0005", cls="C1 unanchored simple harmonic", ratio=(3, 1), sep=1.5)]
        rows = flag(cands, ms, pilot_sources=["J0005+0005"])
        s = F.summarise(rows, "P2_obs", exclude_pilot_sources=False)
        self.assertEqual(s["ao327"]["sources"], 1)  # the GBNCC detection of J0001 goes to AO327
        self.assertEqual(s["ao327"]["detections"], 2)
        self.assertEqual(s["ao327"]["observations"], 1)
        self.assertEqual(s["ao327"]["detections_harmonic"], 1)
        self.assertEqual(s["gbncc"]["sources"], 1)
        self.assertEqual(s["gbncc"]["sources_needing_owner_confirmation"], 1)
        self.assertEqual(s["gbncc"]["sources_only_harmonic_detections"], 1)
        self.assertEqual(s["gbncc"]["detections_far_from_catalogue_position"], 1)
        self.assertEqual(F.summarise(rows, "P2_obs", exclude_pilot_sources=True)["gbncc"]["sources"], 0)

    def test_observations_link_within_beam_and_a_day(self):
        rows = [cand("1"), cand("2", ra=50.2, night=57001), cand("3", ra=50.4, night=57001), cand("4", night=57003)]
        groups = sorted(len(g) for g in F.observations(rows))
        self.assertEqual(groups, [1, 3])  # single linkage chains 1-2-3

    def test_funnel_first_reason(self):
        excl = EMPTY | {"plot_ids": ["1"]}
        rows = flag([cand("1"), cand("2")], [match("J0001+0001"), match("J0007+0007")], excl=excl)
        f = F.rejection_funnel(rows)
        self.assertEqual(f["ao327"]["plot_used"], 1)
        self.assertEqual(f["ao327"]["eligible_P2"], 1)

    def test_beam_widths_cover_surveys(self):
        self.assertEqual(set(F.BEAM_FWHM_DEG), set(C.SURVEYS))


if __name__ == "__main__":
    unittest.main()
