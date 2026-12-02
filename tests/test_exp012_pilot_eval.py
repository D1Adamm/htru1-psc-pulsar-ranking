"""Tests for the EXP-012P pilot evaluation (src/exp012/pilot_eval.py, scripts/exp012_pilot_evaluate.py).

Synthetic fixtures only: synthetic records, synthetic plot arrays, synthetic scorers. No PSC
data and no network. One smoke test runs the real frozen scorers on synthetic arrays, if the
git-ignored frozen artifacts are present locally.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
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

from src.exp012 import pilot_eval as E
from src.psc_source_metrics import build_population

ROLES_BOTH = {"ao327": "confirmatory", "gbncc": "confirmatory"}


def p1(T, lower):
    return {"T": T, "lower_97_5": lower, "significant": lower > E.FLOOR}


def all_models(ao_lower, gb_lower):
    return {"ao327": {m: p1(0.95, ao_lower[i]) for i, m in enumerate(E.SEQUENCE)}, "gbncc": {m: p1(0.95, gb_lower[i]) for i, m in enumerate(E.SEQUENCE)}}


class P1FamilyTest(unittest.TestCase):
    def test_fixed_sequence_continues_while_models_pass_in_both_surveys(self):
        fam = E.p1_family(all_models([0.9, 0.9, 0.9, 0.9], [0.9, 0.8, 0.9, 0.9]), ROLES_BOTH)
        self.assertEqual([e["model"] for e in fam], list(E.SEQUENCE))
        self.assertEqual(E.SEQUENCE[0], "hybrid_E2")  # the deployed model is tested first (Amendment 1, section 8)
        self.assertEqual([e["passes_both"] for e in fam], [True, False, False, False])
        self.assertEqual([e["tested"] for e in fam], [True, True, False, False])  # stops at LR_v2
        self.assertEqual(E.overall_status(fam), "validated (pilot)")

    def test_first_failure_stops_everything(self):
        fam = E.p1_family(all_models([0.84, 0.99, 0.99, 0.99], [0.99, 0.99, 0.99, 0.99]), ROLES_BOTH)
        self.assertEqual([e["tested"] for e in fam], [True, False, False, False])
        self.assertEqual(E.overall_status(fam), "preliminary")

    def test_descriptive_survey_means_nothing_passes_both(self):
        fam = E.p1_family(all_models([0.99] * 4, [0.99] * 4), {"ao327": "descriptive_only", "gbncc": "confirmatory"})
        self.assertFalse(fam[0]["passes_both"])
        self.assertFalse(fam[0]["surveys"]["ao327"]["significant"])
        self.assertTrue(fam[0]["surveys"]["gbncc"]["significant"])
        self.assertEqual(E.wording(fam[0], {}), "Significant in GBNCC only; across surveys the result is preliminary.")
        self.assertEqual(E.overall_status(fam), "preliminary")

    def test_wording_follows_section_9(self):
        fam = E.p1_family(all_models([0.9] * 4, [0.9] * 4), ROLES_BOTH)
        self.assertIn("T > 0.85 in both surveys", E.wording(fam[0], {}))
        self.assertNotIn("validated", E.wording(fam[0], {}).lower())  # never bare "validated"
        fam = E.p1_family(all_models([0.8] * 4, [0.8] * 4), ROLES_BOTH)
        t = {"ao327": {"value": 0.9, "low": 0.83, "high": 0.95}, "gbncc": {"value": 0.88, "low": 0.8, "high": 0.94}}
        text = E.wording(fam[0], t)
        self.assertTrue(text.startswith("Preliminary: T = 0.900 [0.830, 0.950] in AO327 and 0.880 [0.800, 0.940] in GBNCC"))
        self.assertIn("Preliminary", E.wording(fam[1], t))  # untested models get the preliminary wording too


def synthetic_records(n_src=8, n_rfi=8, n_noise=2, survey="gbncc"):
    recs = []
    for j in range(n_src):
        for d in range(2):
            recs.append({"plot_id": f"s{j}{d}", "survey": survey, "category": "known_pulsar", "source_id": f"J{j}", "night": 100 + j, "obs": f"{survey}:{100 + j}",
                         "label_uncertain": False, "primary": True, "stratum": [32, 16, 64, 0, 0, 0]})
    for j in range(n_rfi):
        for d in range(2):
            recs.append({"plot_id": f"r{j}{d}", "survey": survey, "category": "rfi", "source_id": None, "night": 200 + j, "obs": f"{survey}:{200 + j}",
                         "label_uncertain": False, "primary": True, "stratum": [32, 16, 64, 0, 0, 0]})
    for j in range(n_noise):
        recs.append({"plot_id": f"n{j}", "survey": survey, "category": "noise", "source_id": None, "night": 300 + j, "obs": f"{survey}:{300 + j}",
                     "label_uncertain": False, "primary": True, "stratum": [32, 16, 64, 0, 0, 0]})
    return recs


class BootstrapTest(unittest.TestCase):
    def test_paired_draws_and_one_sided_bound(self):
        recs = synthetic_records()
        masks = E.population_masks(recs, "gbncc")["pulsar_vs_rfi"]
        pop = build_population(recs, *masks)
        y = np.array([r["category"] == "known_pulsar" for r in recs], float)
        rng = np.random.default_rng(0)
        perfect, noise = y + 0.01 * rng.random(len(y)), rng.random(len(y))
        draws = E.t_draws({"perfect": perfect, "copy": perfect.copy(), "noise": noise}, pop, n_boot=300, seed=1)
        np.testing.assert_array_equal(draws["perfect"], draws["copy"])  # same resamples for every scorer
        self.assertTrue(E.p1_result(1.0, draws["perfect"])["significant"])
        self.assertFalse(E.p1_result(0.5, draws["noise"])["significant"])
        again = E.t_draws({"perfect": perfect, "copy": perfect, "noise": noise}, pop, n_boot=300, seed=1)
        np.testing.assert_array_equal(draws["noise"], again["noise"])  # fixed seed: reproducible
        d = E.difference(1.0, 1.0, draws["perfect"], draws["copy"])
        self.assertEqual((d["low"], d["high"]), (0.0, 0.0))


class PopulationTest(unittest.TestCase):
    def test_uncertain_rows_only_in_sensitivity_and_matched_cells(self):
        recs = synthetic_records()
        recs.append({"plot_id": "u1", "survey": "gbncc", "category": "rfi", "source_id": None, "night": 900, "obs": "gbncc:900", "label_uncertain": True, "primary": False, "stratum": [32, 16, 64, 0, 0, 0]})
        recs.append({"plot_id": "u2", "survey": "gbncc", "category": "rfi", "source_id": None, "night": 901, "obs": "gbncc:901", "label_uncertain": True, "primary": False, "stratum": [9, 9, 9, 0, 0, 0]})
        m = E.population_masks(recs, "gbncc")
        idx = {r["plot_id"]: i for i, r in enumerate(recs)}
        self.assertFalse(m["pulsar_vs_rfi"][1][idx["u1"]])
        self.assertTrue(m["sensitivity_uncertain_at_crowd_label"][1][idx["u1"]])
        self.assertTrue(m["sensitivity_uncertain_at_crowd_label"][1][idx["u2"]])  # full set primary: no cell restriction
        recs.append({"plot_id": "x", "survey": "gbncc", "category": "rfi", "source_id": None, "night": 902, "obs": "gbncc:902", "label_uncertain": False, "primary": False, "stratum": [9, 9, 9, 0, 0, 0]})
        m = E.population_masks(recs, "gbncc")  # a certain non-primary row: the matched subsample is primary
        self.assertFalse(m["sensitivity_uncertain_at_crowd_label"][1][idx["u2"]])  # outside the matched cells
        self.assertTrue(m["sensitivity_uncertain_at_crowd_label"][1][idx["u1"]])
        self.assertFalse(m["pulsar_vs_rfi"][1][len(recs) - 1])
        self.assertEqual(int(m["pulsar_vs_noise_limited"][1].sum()), 2)

    def test_metadata_matrix_drops_incomplete_columns(self):
        recs = [{"period_ms": "100", "dm": "5", "phase_bins": 64, "subbands": 32, "subints": 16, "chi2": "2", "sigma": None}, {"period_ms": "3", "dm": "50", "phase_bins": 64, "subbands": 32, "subints": 16, "chi2": "4", "sigma": 7.0}]
        X, cols = E.metadata_matrix(recs)
        self.assertNotIn("sigma", cols)
        self.assertIn("log10_period_ms", cols)
        self.assertEqual(X.shape, (2, len(cols)))


# ----------------------------------------------------------------------------- end to end


class SyntheticScorer:
    """Stands in for the frozen models and baselines: deterministic functions of the arrays."""

    instance = "synthetic"

    def __call__(self, items):
        peak = np.array([f.mean(0).max() - np.median(f.mean(0)) for f, *_ in items])
        noise = np.array([int(hashlib.sha256(str(it[4]).encode()).hexdigest()[:8], 16) / 16**8 for it in items])
        scores = {"hybrid_E2": peak + 0.2 * noise, "LR_v2": peak + 0.4 * noise, "hybrid_area_rownorm_v1": peak, "hybrid_robust_pcnn64_v1": noise,
                  "duty_native": peak + 0.6 * noise, "duty_cnn_input": peak + 0.8 * noise, "C1_row_shuffled": noise}
        lp = {}
        for name in ("hybrid_E2", "LR_v2", "hybrid_area_rownorm_v1", "hybrid_robust_pcnn64_v1", "C1_row_shuffled"):
            z = np.c_[scores[name], np.zeros(len(items)), np.full(len(items), -0.5)]
            lp[name] = z - np.logaddexp.reduce(z, axis=1, keepdims=True)
        return scores, lp

    def score_fn(self, items):
        return self(items)[0]


def build_sealed(root: Path, n_src=(32, 32), n_rfi=(32, 32), uncertain=3) -> Path:
    """A synthetic sealed set P and freeze summary in the tracker's format."""
    rng = np.random.default_rng(5)
    raw = root / "sealed" / "P" / "raw"
    raw.mkdir(parents=True)
    recs, pid = [], 9_100_000
    for si, s in enumerate(("ao327", "gbncc")):
        units = [("known_pulsar", f"J{s}{j}", 1000 + j) for j in range(n_src[si])] + [("rfi", None, 2000 + j) for j in range(n_rfi[si])] + [("noise", None, 3000 + j) for j in range(5)]
        units += [("rfi", None, 4000 + j) for j in range(uncertain)]
        for k, (cat, src, night) in enumerate(units):
            for d in range(2 if cat != "noise" else 3):
                pid += 1
                f, t = rng.random((32, 64)), rng.random((16, 64))
                if cat == "known_pulsar":
                    f[:, 20:23] += 1.5 + rng.random()
                    t[:, 20:23] += 1.5
                elif cat == "rfi":
                    f[rng.integers(0, 32), :] += 4
                payload = {"FvP": f.tolist(), "TvP": t.tolist(), "DMc": rng.random(50).tolist(), "meta": {"telescope": "synthetic", "sigma": float(5 + rng.random())}}
                path = raw / f"{pid}.json"
                path.write_text(json.dumps(payload))
                unc = night >= 4000
                recs.append({"plot_id": str(pid), "survey": s, "category": cat, "source_id": src, "night": night, "obs": f"{s}:{night}", "label_uncertain": unc, "primary": not unc,
                             "route": "owner_grades", "stratum": [32, 16, 64, "0", "no", "0"], "period_ms": str(50 + k), "dm": str(10 + k), "chi2": "3.0", "psc_count": 2, "match_class": "A",
                             "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest = {"sets": {"P": sorted(r["plot_id"] for r in recs)}, "records": recs, "matched_subsample": False}
    mpath = root / "sealed" / "manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    roles = {s: "confirmatory" if (n_src[i] >= 30 and n_rfi[i] >= 30) else "descriptive_only" for i, s in enumerate(("ao327", "gbncc"))}
    summary = {"data_manifest_sha256": hashlib.sha256(mpath.read_bytes()).hexdigest(), "survey_roles": roles, "matched_subsample_primary": False,
               "owner_graded_outcomes": {"owner_grades/final": 90, "owner_grades/uncertain": 6}, "audit": {"gbncc/rfi": {"graded": 0}},
               "authorization": {"kind": "verbal", "date": "not stated", "recorded_on": "2026-12-02", "listing_imports": True, "plot_fetch": True}}
    (root / "summary.json").write_text(json.dumps(summary))
    return root / "summary.json"


class EndToEndTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location("exp012_pilot_evaluate", REPO_ROOT / "scripts" / "exp012_pilot_evaluate.py")
        self.cli = module_from_spec(spec)
        spec.loader.exec_module(self.cli)

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_eval(self, summary, out="out", committed=lambda p: True):
        with redirect_stdout(io.StringIO()):
            return self.cli.main(["--root", str(self.root), "--summary", str(summary), "--out", str(self.root / out), "--n-boot", "200", "--skip-commit-check"],
                                 scorer=SyntheticScorer(), committed=committed)

    def test_full_evaluation_on_a_synthetic_sealed_set(self):
        summary = build_sealed(self.root)
        with self.assertRaises(PermissionError):  # the sealed set opens only after the freeze summary is committed
            self.run_eval(summary, committed=lambda p: False)
        report = self.run_eval(summary)
        fam = {e["model"]: e for e in report["p1"]["sequence"]}
        self.assertTrue(fam["hybrid_E2"]["passes_both"])  # clear synthetic separation
        self.assertTrue(fam["hybrid_area_rownorm_v1"]["tested"])
        self.assertFalse(fam["hybrid_robust_pcnn64_v1"]["passes_both"])  # scores are pure noise
        self.assertEqual(report["p1"]["overall"], "validated (pilot)")
        self.assertFalse(report["prespecified"])  # 200 draws, not the pre-specified 10,000
        self.assertEqual(report["authorization"]["kind"], "verbal")
        self.assertEqual(report["counts"]["gbncc"]["sources"], 32)
        self.assertEqual(report["counts"]["gbncc"]["uncertain_rows"], 6)
        g = report["populations"]["gbncc"]
        self.assertEqual(g["pulsar_vs_rfi"]["units"]["negative_units"], 32)  # uncertain RFI nights left out
        self.assertEqual(g["sensitivity_uncertain_at_crowd_label"]["units"]["negative_units"], 35)
        self.assertTrue(g["pulsar_vs_noise_limited"]["evaluated"])
        for n in E.BASELINES:
            self.assertIn(n, g["pulsar_vs_rfi"]["T"], n)  # every baseline reported next to the models
        self.assertIn("W", g["pulsar_vs_rfi"]["shape_split"]["hybrid_E2"])
        self.assertIn("roc_auc", report["row_level_binary_collapsed"]["gbncc"]["hybrid_E2"])
        self.assertIn("confusion_matrix", report["three_class"]["gbncc"]["hybrid_E2"])
        self.assertIn("phase_roll_gbncc", report["a3_invariance"]["hybrid_E2"])
        self.assertEqual(g["pulsar_vs_rfi"]["minus_hybrid_E2"]["LR_v2"]["margin"], -0.03)
        text = (self.root / "out" / "report.json").read_text() + (self.root / "out" / "report.md").read_text()
        ids = json.loads((self.root / "sealed" / "manifest.json").read_text())["sets"]["P"]
        self.assertFalse([p for p in ids if re.search(rf"(?<![0-9a-f]){p}(?![0-9a-f])", text)])  # aggregate only
        self.assertIn("crowd plus single-reviewer labels", text)
        self.assertIn("owner_grades/uncertain", text)  # label-agreement figures are required in every summary
        self.assertNotIn("probability of", text.lower())
        self.assertTrue((self.root / "eval_scores.csv").exists())  # per-row scores stay in the git-ignored workspace
        with self.assertRaises(SystemExit):  # scored once
            self.run_eval(summary)

    def test_descriptive_survey_and_changed_plot(self):
        summary = build_sealed(self.root, n_src=(12, 32), n_rfi=(12, 32), uncertain=0)
        report = self.run_eval(summary)
        self.assertEqual(report["p1"]["survey_roles"]["ao327"], "descriptive_only")
        self.assertEqual(report["p1"]["overall"], "preliminary")
        self.assertIn("Significant in GBNCC only", report["p1"]["sequence"][0]["wording"])
        victim = next((self.root / "sealed" / "P" / "raw").glob("*.json"))
        victim.chmod(0o644)
        victim.write_text(victim.read_text().replace("synthetic", "edited"))
        with self.assertRaises(SystemExit):
            self.run_eval(summary, out="out2")

    def test_summary_must_name_this_manifest(self):
        summary = build_sealed(self.root)
        data = json.loads(summary.read_text())
        data["data_manifest_sha256"] = "0" * 64
        summary.write_text(json.dumps(data))
        with self.assertRaises(PermissionError):
            self.run_eval(summary)


FROZEN = REPO_ROOT / "outputs" / "exp012" / "frozen" / "artifacts" / "hybrid_E2" / "a0_f0"


@unittest.skipUnless(FROZEN.exists() and (REPO_ROOT / "outputs" / "exp009" / "runs" / "C1_a0_f0_s42" / "best.pt").exists(), "frozen artifacts are git-ignored and not present")
class RealScorerSmokeTest(unittest.TestCase):
    def test_real_scorers_on_synthetic_arrays(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location("exp012_pilot_evaluate", REPO_ROOT / "scripts" / "exp012_pilot_evaluate.py")
        cli = module_from_spec(spec)
        spec.loader.exec_module(cli)
        rng = np.random.default_rng(2)
        items = [(rng.random((32, 64)), rng.random((24, 64)), "synthetic", s, f"syn{i}") for i, s in enumerate(("ao327", "gbncc", "gbncc"))]
        scores, lp = cli.Scorers()(items)
        self.assertEqual(set(scores), {*E.SEQUENCE, "duty_native", "duty_cnn_input", "C1_row_shuffled"})
        for name, v in scores.items():
            self.assertEqual(v.shape, (3,), name)
            self.assertTrue(np.all(np.isfinite(v)), name)
        for name, v in lp.items():
            np.testing.assert_allclose(np.exp(v).sum(1), 1.0, atol=1e-9)


if __name__ == "__main__":
    unittest.main()
