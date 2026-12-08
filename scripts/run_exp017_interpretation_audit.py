"""EXP-017: interpretation audit for the extension (exploratory).

Protocol: experiments/exp017_interpretation_audit_protocol.md (written before this ran).

Scores the deployed hybrid_area_rownorm_v1 pair on its untouched test fold (assignment 0,
fold 0, label-uncertain rows excluded) with the extension's own scoring path
(src.extension_models.score_payload) and the local, sha256-checked model files, then
reports aggregate answers to A1-A5. Exploratory: reused EXP-009 rows, not evidence about
new PSC data. Writes only outputs/exp017/audit/ (refuses to overwrite); no plot IDs or
per-candidate values are written. Trains nothing.

    python scripts/run_exp017_interpretation_audit.py [--dry-run]
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime
from sklearn.metrics import roc_auc_score

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_folds import attach_identity, fold_vector, load_candidate_records, read_identity  # noqa: E402
from src.extension_models import CLASS_ORDER, IMAGE_FEATURES, MODELS, STACKER_FEATURES, model_dir, score_payload  # noqa: E402

NAME = "hybrid_area_rownorm_v1"
MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
CACHE = REPO_ROOT / "data" / "psc" / "raw"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
FOLDS = REPO_ROOT / "data" / "psc" / "folds" / "folds_v1.json"
REFERENCE = REPO_ROOT / "extension" / "src" / "core" / "reference_v1.json"
OUT = REPO_ROOT / "outputs" / "exp017" / "audit"
ASSIGNMENT, HELD_OUT_FOLD = 0, 0
SURVEYS = ("ao327", "gbncc")
# A3: the four validated indicators and their ruler domains in stored units (as the panel's rulers).
INDICATORS = {"duty_area32": (0.0, 1.0), "profile_snr": (0.0, 2.5), "fvp_coherence": (-0.2, 1.0), "tvp_coherence": (-0.2, 1.0)}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unit_of(rec: dict) -> tuple:
    """As scripts/export_extension_model.py: one unit per source, RFI night or noise observation."""
    if rec["category"] == "known_pulsar":
        return ("source", rec["source_id"])
    if rec["category"] == "rfi":
        return ("rfi_night", rec["survey"], rec["night"])
    return ("noise_obs", rec["obs"])


def confusion(labels: list[str], preds: list[str]) -> dict:
    m = {t: {p: 0 for p in CLASS_ORDER} for t in CLASS_ORDER}
    for t, p in zip(labels, preds):
        m[t][p] += 1
    recall = {t: (m[t][t] / sum(m[t].values()) if sum(m[t].values()) else None) for t in CLASS_ORDER}
    return {"matrix_true_by_pred": m, "recall": recall, "n": len(labels)}


def auc(pos: list[float], neg: list[float]) -> float | None:
    if not pos or not neg:
        return None
    return float(roc_auc_score([1] * len(pos) + [0] * len(neg), list(pos) + list(neg)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="compute and print; write nothing")
    args = parser.parse_args(argv)
    if not args.dry_run and OUT.exists():
        print(f"Refusing to overwrite {OUT}")
        return 1

    # --- deployed model files, checked against the committed model card -----------------------
    mdir = model_dir(NAME)
    card = json.loads((mdir / "model_card.json").read_text())
    onnx_path, stacker_path = mdir / MODELS[NAME]["onnx"], mdir / "stacker.json"
    if sha256(onnx_path) != card["cnn"]["onnx_sha256"] or sha256(stacker_path) != card["stacker"]["sha256"]:
        print("Deployed model files do not match the model card; stopping.")
        return 1
    stacker = json.loads(stacker_path.read_text())
    if list(stacker["classes"]) != list(CLASS_ORDER) or list(stacker["features"]) != list(STACKER_FEATURES):
        raise RuntimeError("stacker class or feature order differs")
    session = onnxruntime.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    spec = MODELS[NAME]["spec"]
    reference = json.loads(REFERENCE.read_text())["feature_medians"]

    # --- held-out rows -----------------------------------------------------------------------------
    records = load_candidate_records(MANIFEST, CACHE)
    attach_identity(records, read_identity(IDENTITY))
    fold = fold_vector(json.loads(FOLDS.read_text()), ASSIGNMENT, [r["plot_id"] for r in records])
    held = [r for r, f in zip(records, fold) if f == HELD_OUT_FOLD and not r["label_uncertain"]]
    print(f"{len(held)} held-out rows", flush=True)

    mean, scale = np.array(stacker["scaler_mean"]), np.array(stacker["scaler_scale"])
    coef, intercept = np.array(stacker["coef"]), np.array(stacker["intercept"])
    rows = []
    for rec in held:
        payload = json.loads((CACHE / f"{rec['plot_id']}.json").read_text())
        out = score_payload(payload, session, stacker, spec)
        if not out["available"]:
            raise RuntimeError("a held-out row was unscorable")
        x = np.asarray(out["stacker_input"], float)
        z = (x - mean) / scale
        logits = np.asarray(out["stacker_logits"], float)
        rows.append({"survey": rec["survey"], "label": rec["category"], "unit": unit_of(rec), "logits": logits, "score": float(out["score"]), "x": x, "z": z})

    report: dict = {
        "experiment": "EXP-017 interpretation audit (exploratory)",
        "protocol": "experiments/exp017_interpretation_audit_protocol.md",
        "model": NAME,
        "model_files_sha256": {"onnx": card["cnn"]["onnx_sha256"], "stacker": card["stacker"]["sha256"]},
        "held_out": f"assignment {ASSIGNMENT}, fold {HELD_OUT_FOLD}, label-uncertain rows excluded",
        "rows": len(rows),
        "caveat": "Reused EXP-009 rows; noise from one night per survey; RFI partly selected by low DM. Exploratory only.",
        "by_survey": {},
    }

    for survey in (*SURVEYS, "both"):
        sel = [r for r in rows if survey == "both" or r["survey"] == survey]
        # Units: median logits and score over each unit's rows.
        groups: dict[tuple, list[dict]] = collections.defaultdict(list)
        for r in sel:
            groups[(r["label"], r["unit"])].append(r)
        units = [{"label": lab, "logits": np.median([r["logits"] for r in g], axis=0), "score": float(np.median([r["score"] for r in g])), "rows": len(g), "survey": g[0]["survey"]} for (lab, _), g in groups.items()]
        s: dict = {"rows": len(sel), "units": {c: sum(1 for u in units if u["label"] == c) for c in CLASS_ORDER}}

        # A1: arg-max class.
        argmax = lambda lg: CLASS_ORDER[int(np.argmax(lg))]  # noqa: E731
        s["A1_rows"] = confusion([r["label"] for r in sel], [argmax(r["logits"]) for r in sel])
        s["A1_units"] = confusion([u["label"] for u in units], [argmax(u["logits"]) for u in units])

        # A2: RFI versus noise.
        def rn(items):
            rfi = [float(i["logits"][1] - i["logits"][2]) for i in items if i["label"] == "rfi"]
            noise = [float(i["logits"][1] - i["logits"][2]) for i in items if i["label"] == "noise"]
            agree = [("rfi" if i["logits"][1] >= i["logits"][2] else "noise") == i["label"] for i in items if i["label"] in ("rfi", "noise")]
            return {"auc_rfi_minus_noise_logit": auc(rfi, noise), "two_class_agreement": (sum(agree) / len(agree)) if agree else None, "n_rfi": len(rfi), "n_noise": len(noise)}

        s["A2_rows"], s["A2_units"] = rn(sel), rn(units)

        # A3: nearest training median per validated indicator (survey's own medians).
        if survey != "both":
            med = reference[survey]
            per_ind, majority = {}, collections.Counter()
            for feat, (lo, hi) in INDICATORS.items():
                k = IMAGE_FEATURES.index(feat) + 1  # x[0] is the CNN log-odds
                match = mislead = tie = 0
                for r in sel:
                    d = {c: abs(r["x"][k] - med[c][feat]) / (hi - lo) for c in CLASS_ORDER}
                    best = min(d.values())
                    nearest = [c for c, v in d.items() if abs(v - best) < 1e-9]
                    if len(nearest) > 1:
                        tie += 1
                    elif nearest[0] == r["label"]:
                        match += 1
                    else:
                        mislead += 1
                per_ind[feat] = {"matches_label": match / len(sel), "points_elsewhere": mislead / len(sel), "tie": tie / len(sel)}
            for r in sel:
                votes = collections.Counter()
                for feat, (lo, hi) in INDICATORS.items():
                    k = IMAGE_FEATURES.index(feat) + 1
                    d = {c: abs(r["x"][k] - med[c][feat]) / (hi - lo) for c in CLASS_ORDER}
                    best = min(d.values())
                    nearest = [c for c, v in d.items() if abs(v - best) < 1e-9]
                    if len(nearest) == 1:
                        votes[nearest[0]] += 1
                top = votes.most_common(2)
                if not top or (len(top) > 1 and top[0][1] == top[1][1]):
                    majority["mixed"] += 1
                else:
                    majority["match" if top[0][0] == r["label"] else "elsewhere"] += 1
                    # agreement with the model's arg-max, for the "inconclusive" rule
                    majority["agrees_with_argmax" if top[0][0] == argmax(r["logits"]) else "disagrees_with_argmax"] += 1
            s["A3_per_indicator"] = per_ind
            s["A3_majority_of_four"] = {k: v / len(sel) for k, v in majority.items()}

        # A4: exact decomposition of logit_pulsar - logit_strongest_other.
        contrib = []
        for r in sel:
            k = 1 if r["logits"][1] >= r["logits"][2] else 2
            contrib.append((coef[0] - coef[k]) * r["z"])
        contrib = np.array(contrib)
        mean_abs = np.abs(contrib).mean(axis=0)
        largest = collections.Counter(STACKER_FEATURES[int(np.argmax(np.abs(c)))] for c in contrib)
        s["A4_mean_abs_contribution"] = {f: float(v) for f, v in zip(STACKER_FEATURES, mean_abs)}
        s["A4_share"] = {f: float(v / mean_abs.sum()) for f, v in zip(STACKER_FEATURES, mean_abs)}
        s["A4_largest_term_fraction"] = {f: c / len(contrib) for f, c in largest.items()}

        # A5: unit score ranges and overlap.
        if survey != "both":
            sc = {c: sorted(u["score"] for u in units if u["label"] == c) for c in CLASS_ORDER}
            p, rf, no = sc["known_pulsar"], sc["rfi"], sc["noise"]
            s["A5"] = {
                "unit_score_range": {c: ([round(v[0], 2), round(v[-1], 2)] if v else None) for c, v in sc.items()},
                "pulsar_units_above_every_rfi_unit": sum(v > max(rf) for v in p) if rf else None,
                "pulsar_units_above_every_noise_unit": sum(v > max(no) for v in p) if no else None,
                "rfi_units_above_lowest_pulsar_unit": sum(v > min(p) for v in rf) if p else None,
                "noise_units_above_lowest_pulsar_unit": sum(v > min(p) for v in no) if p else None,
            }
        report["by_survey"][survey] = s

    text = json.dumps(report, indent=2, default=float) + "\n"
    print(text)
    if args.dry_run:
        return 0
    OUT.mkdir(parents=True)
    (OUT / "report.json").write_text(text)
    print(f"wrote {OUT / 'report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
