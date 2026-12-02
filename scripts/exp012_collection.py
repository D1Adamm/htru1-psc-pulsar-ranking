#!/usr/bin/env python3
"""EXP-012 collection workflow (protocol: experiments/exp012_protocol.md, section 12).

Every step reads and writes only under the workspace (default ``data/exp012/``, git-ignored)
and refuses to overwrite. **Nothing here touches the network**: fetching the selected plots
is done through the access route PSC approves, by the operator, into ``<root>/raw/``.

Steps, in order (each needs the previous step's output):

    exclusions            what EXP-012 may not reuse            -> exclusions.json
    screen --export CSV   eligibility of PSC metadata export     -> screened.csv, feasibility.json
    targets --expert-hours H [--natural-frame ao327,gbncc]       -> targets.json
    select                deterministic choice of units          -> selection.json, fetch_list.csv
      (operator fetches fetch_list.csv plots into <root>/raw/<plot_id>.json via the approved route)
    sheets                descriptors, shape/mask quotas, blind sheets -> descriptors.csv, sheets/*.csv
      (graders fill sheets/G1_pool.csv, sheets/G2_pool.csv, sheets/E1_confirm.csv[, E2_confirm.csv])
    merge [--adjudication CSV]   labels, kappa, disagreements     -> labels.json, sheets/ADJ_pool.csv
    freeze                splits, gates, fallback rule, sealed sets -> sealed/, summary for commit

No step computes a model score.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import collection as C  # noqa: E402

CATALOGUE = REPO_ROOT / "data" / "raw" / "atnf" / "psrcat_v2.9.0.db"
CATALOGUE_SHA256 = "bac32471fef3e60cfd734f1db85503a9bd0a565018cb98edff54475f87eb642f"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
PROTOCOL = REPO_ROOT / "experiments" / "exp012_protocol.md"
SUMMARY_DIR = REPO_ROOT / "outputs" / "exp012" / "data_freeze"


def load_script(name):
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_new(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x") as f:
        f.write(text)


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    fields = fields or (list(rows[0]) if rows else ["plot_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def jdump(obj) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, default=lambda o: o.item() if hasattr(o, "item") else sorted(o) if isinstance(o, set) else str(o)) + "\n"


# ----------------------------------------------------------------------------- steps


def cmd_exclusions(args):
    excl = C.build_exclusions(C.existing_rows(REPO_ROOT), read_csv(IDENTITY))
    print(jdump(excl["counts"]), end="")
    print("sha256", C.exclusions_sha256(excl))
    if args.write:
        write_new(args.root / "exclusions.json", jdump(excl))


def _match(parsed: list[dict], catalogue_path: Path, check_hash: bool) -> list[dict]:
    if check_hash and sha256(catalogue_path) != CATALOGUE_SHA256:
        raise SystemExit("ATNF catalogue differs from the pinned psrcat v2.9.0")
    bsi = load_script("build_source_identity")
    catalogue = bsi.parse_catalogue(catalogue_path.read_text())
    matched = bsi.match_rows([{"ra_deg": c["ra_deg"], "dec_deg": c["dec_deg"], "dm": c["dm"], "period_ms": c["period_ms"]} for c in parsed], catalogue)
    return [{"match_class": m["cls"], "jname": m["jname"], "alts": m["alts"]} for m in matched]


SCREEN_FIELDS = ["plot_id", "survey", "night", "mjd", "ra_deg", "dec_deg", "period_ms", "dm", "sigma", "psc_consensus", "psc_count", "eligible", "reason", "role", "match_class", "jname", "weak_match"]


def _load_screened(root: Path) -> list[dict]:
    rows = []
    for r in read_csv(root / "screened.csv"):
        r["eligible"] = r["eligible"] == "True"
        r["weak_match"] = r["weak_match"] == "True"
        r["night"] = int(r["night"])
        r["psc_count"] = int(r["psc_count"])
        r["jname"] = r["jname"] or None
        rows.append(r)
    return rows


def cmd_screen(args):
    excl = json.loads((args.root / "exclusions.json").read_text())
    parsed = [C.parse_candidate(r) for r in read_csv(args.export)]
    rows = C.cross_survey_rule(C.screen(parsed, excl, _match(parsed, args.catalogue, args.catalogue == CATALOGUE)))
    write_csv(args.root / "screened.csv", rows, SCREEN_FIELDS)
    feas = {"export_sha256": sha256(args.export), "exclusions_sha256": C.exclusions_sha256(excl), "rows": len(rows),
            "reasons": dict(collections.Counter(r["reason"] or "eligible" for r in rows)), "counts": C.feasibility_counts(rows)}
    write_new(args.root / "feasibility.json", jdump(feas))
    print(jdump(feas), end="")


def cmd_targets(args):
    feas = json.loads((args.root / "feasibility.json").read_text())
    frame = {s: s in (args.natural_frame or "").split(",") for s in C.SURVEYS}
    t = C.targets_from_feasibility(feas["counts"], args.expert_hours, frame)
    write_new(args.root / "targets.json", jdump(t))
    print(jdump(t), end="")


def cmd_select(args):
    rows = [r for r in _load_screened(args.root) if r["eligible"]]
    t = json.loads((args.root / "targets.json").read_text())
    pool = [r for r in rows if r["role"] == "pool" and not r["weak_match"]]
    # 1. natural nights first, so A/B never draw from them
    natural_nights, natural = set(), []
    for s in C.SURVEYS:
        nights = {(r["survey"], r["night"]) for r in rows if r["survey"] == s}
        n_nights = C.natural_night_count(t["natural_rows"][s], len(nights))
        if n_nights:
            reserved = C.reserve_natural_nights(nights, n_nights)
            natural_nights |= reserved
            on = [r for r in rows if (r["survey"], r["night"]) in reserved]
            natural += C.natural_sample(on, max(1, t["natural_rows"][s] // n_nights))
    rest = [r for r in rows if (r["survey"], r["night"]) not in natural_nights]
    rest_ids = {r["plot_id"] for r in rest}
    chosen = []
    for s in C.SURVEYS:
        tg = t["surveys"][s]["targets"]
        psr = [r for r in rest if r["survey"] == s and r["role"] == "known_pulsar"]
        sources = C.pick_units({r["jname"] for r in psr}, tg["sources"])
        chosen += [r | {"purpose": "known_pulsar"} for r in C.cap_by_rank([r for r in psr if r["jname"] in set(sources)], lambda r: r["jname"], C.CAPS["known_pulsar"])]
        rp = [r for r in pool if r["plot_id"] in rest_ids and r["survey"] == s]
        rfi_rows = [r for r in rp if r["psc_consensus"] in ("rfi", "")]
        rfi_nights = C.pick_units({(s, r["night"]) for r in rfi_rows}, tg["rfi_nights"])
        noise_rows = [r for r in rp if r["psc_consensus"] == "noise" and (s, r["night"]) not in set(rfi_nights)]
        noise_nights = C.pick_units({(s, r["night"]) for r in noise_rows}, tg["noise_nights"])
        chosen += [r | {"purpose": "rfi_pool"} for r in C.cap_by_rank([r for r in rfi_rows if (s, r["night"]) in set(rfi_nights)], lambda r: r["night"], C.CAPS["rfi"] + C.SPARES["rfi"])]
        chosen += [r | {"purpose": "noise_pool"} for r in C.cap_by_rank([r for r in noise_rows if (s, r["night"]) in set(noise_nights)], lambda r: r["night"], C.CAPS["noise"] + C.SPARES["noise"])]
    ab_sources = {r["jname"] for r in chosen if r["purpose"] == "known_pulsar"}
    chosen += [r | {"purpose": "natural", "shared_with_ab": r["jname"] in ab_sources} for r in natural]
    seen = collections.Counter(r["plot_id"] for r in chosen)
    if max(seen.values(), default=0) > 1:
        raise SystemExit("a plot was selected twice")
    write_new(args.root / "selection.json", jdump({"targets_sha256": sha256(args.root / "targets.json"), "natural_nights": sorted(natural_nights), "rows": chosen}))
    write_csv(args.root / "fetch_list.csv", chosen, ["plot_id", "survey"])
    print(jdump({"plots_to_fetch": len(chosen), "by_purpose": dict(collections.Counter(r["purpose"] for r in chosen))}), end="")


def _descriptors(root: Path, plot_ids: list[str]) -> dict:
    r15 = load_script("run_exp015")
    out = {}
    for pid in plot_ids:
        path = root / "raw" / f"{pid}.json"
        if not path.exists():
            raise SystemExit(f"plot {pid} has not been fetched into {root / 'raw'}")
        p = json.loads(path.read_text())
        d = r15.artifact_descriptors(np.asarray(p["FvP"], float), np.asarray(p["TvP"], float))
        out[pid] = dict(zip(r15.ARTIFACT_NAMES, (float(x) for x in d)))
    return out


def cmd_sheets(args):
    sel = json.loads((args.root / "selection.json").read_text())
    rows = sel["rows"]
    desc = _descriptors(args.root, [r["plot_id"] for r in rows])
    write_csv(args.root / "descriptors.csv", [{"plot_id": p, **d} for p, d in desc.items()])
    for r in rows:
        r["stratum"] = C.stratum_of(desc[r["plot_id"]])
    final = []
    for s in C.SURVEYS:
        psr = [r for r in rows if r["survey"] == s and r["purpose"] == "known_pulsar"]
        target = collections.Counter(r["stratum"] for r in psr)
        target = {k: v / sum(target.values()) for k, v in target.items()}
        final += psr
        for purpose, cls in (("rfi_pool", "rfi"), ("noise_pool", "noise")):
            by_night = collections.defaultdict(list)
            for r in rows:
                if r["survey"] == s and r["purpose"] == purpose:
                    by_night[(s, r["night"])].append(r)
            final += C.quota_select(by_night, target, C.CAPS[cls])
    final += [r for r in rows if r["purpose"] == "natural"]
    pool = [r for r in final if r["purpose"] != "known_pulsar"]
    confirm = [r for r in final if r["purpose"] == "known_pulsar"]
    for g in ("G1", "G2"):
        write_csv(args.root / "sheets" / f"{g}_pool.csv", C.blind_sheet(pool, g, "pool"))
    write_csv(args.root / "sheets" / "E1_confirm.csv", C.blind_sheet(confirm, "E1", "confirm"))
    second = [r for r in confirm if r["match_class"] in C.SECOND_EXPERT_CLASSES]
    write_csv(args.root / "sheets" / "E2_confirm.csv", C.blind_sheet(second, "E2", "confirm"))
    write_new(args.root / "labelling_set.json", jdump({"selection_sha256": sha256(args.root / "selection.json"), "rows": final}))
    print(jdump({"pool_rows": len(pool), "confirm_rows": len(confirm), "second_expert_rows": len(second)}), end="")


def cmd_merge(args):
    sheets = args.root / "sheets"
    adj = read_csv(args.adjudication) if args.adjudication else None
    m = C.merge_labels(read_csv(sheets / "G1_pool.csv"), read_csv(sheets / "G2_pool.csv"), adj)
    confirm = {r["plot_id"]: r["label"].strip().lower() for r in read_csv(sheets / "E1_confirm.csv")}
    second_path = sheets / "E2_confirm.csv"
    for r in read_csv(second_path) if second_path.exists() else []:
        if r["label"].strip().lower() != confirm.get(r["plot_id"]):
            confirm[r["plot_id"]] = "uncertain"  # the two experts disagree on a weak match
    bad = [p for p, x in confirm.items() if x not in C.CONFIRM_LABELS]
    if bad:
        raise SystemExit(f"unlabelled or unknown confirmation labels: {bad[:5]}")
    if adj is None and m["disagreements"]:
        g1 = {r["plot_id"]: r for r in read_csv(sheets / "G1_pool.csv")}
        write_csv(sheets / "ADJ_pool.csv", C.blind_sheet([{"plot_id": p, "survey": g1[p]["survey"]} for p in m["disagreements"]], "ADJ", "pool"))
        print(f"{len(m['disagreements'])} disagreements written to {sheets / 'ADJ_pool.csv'}; rerun merge with --adjudication once filled")
        return
    write_new(args.root / "labels.json", jdump({"pool": m, "confirm": confirm}))
    print(jdump({"kappa": m["kappa"], "disagreements": len(m["disagreements"]), "adjudication_complete": m["adjudication_complete"],
                 "pool_labels": dict(collections.Counter(m["final"].values())), "confirm_labels": dict(collections.Counter(confirm.values()))}), end="")


def _records(rows: list[dict], labels: dict) -> tuple[list[dict], list[dict]]:
    """Evaluation records and excluded rows. Noise and RFI units are (survey, night)."""
    recs, excluded = [], []
    for r in rows:
        pid = r["plot_id"]
        base = {"plot_id": pid, "survey": r["survey"], "night": int(r["night"]), "obs": f"{r['survey']}:{int(r['night'])}", "stratum": tuple(r["stratum"]), "purpose": r["purpose"]}
        if r["purpose"] == "known_pulsar":
            lab = labels["confirm"].get(pid, "uncertain")
            if lab in ("confirmed", "uncertain"):
                recs.append(base | {"category": "known_pulsar", "source_id": r["jname"], "label_uncertain": lab == "uncertain"})
            else:
                excluded.append(base | {"reason": lab})
        else:
            lab = labels["pool"]["final"].get(pid, "uncertain")
            if lab == "pulsar_like":
                excluded.append(base | {"reason": "possible_discovery_referred_to_psc"})
            elif lab == "uncertain":
                excluded.append(base | {"reason": "label_uncertain"})
            else:
                rec = base | {"category": lab, "source_id": None, "label_uncertain": False}
                if r["purpose"] == "natural":
                    rec |= {"natural_stratum": r["natural_stratum"], "weight": r["weight"], "shared_with_ab": r["shared_with_ab"]}
                recs.append(rec)
    return recs, excluded


def _modal_stratum(recs: list[dict]) -> dict:
    by_unit = collections.defaultdict(list)
    for r in recs:
        by_unit[C.unit_key(r)].append(r["stratum"])
    return {u: collections.Counter(v).most_common(1)[0][0] for u, v in by_unit.items()}


def _gates(recs: list[dict], desc: dict, merge: dict, names: list[str]) -> dict:
    out = {}
    uncertain = np.array([r["label_uncertain"] for r in recs])
    for s in C.SURVEYS:
        psr = [r for r in recs if r["survey"] == s and r["category"] == "known_pulsar" and not r["label_uncertain"]]
        rfi = [r for r in recs if r["survey"] == s and r["category"] == "rfi"]
        if not psr or not rfi:
            out[s] = {"G2": {"passes": False, "shape_matched_share": 0.0}, "G3_smd": {"passes": False}}
            continue
        shapes = collections.defaultdict(set)
        for r in psr:
            shapes[r["source_id"]].add(r["stratum"][:3])
        out[s] = {"G2": C.gate_g2(shapes, {r["stratum"][:3] for r in rfi}),
                  "G3_smd": C.gate_g3_smd(np.array([[desc[r["plot_id"]][n] for n in names] for r in psr]), np.array([[desc[r["plot_id"]][n] for n in names] for r in rfi]), names)}
    labels = np.array([C.CLASSES.index(r["category"]) for r in recs])
    D = np.array([[desc[r["plot_id"]][n] for n in names] for r in recs])
    forest = C.artifact_forest_T(D, recs, labels, uncertain)
    for s in C.SURVEYS:
        out[s]["G3_forest"] = forest.get(s, {"passes": False})
        out[s]["G3"] = bool(out[s]["G3_smd"]["passes"] and out[s]["G3_forest"]["passes"])
    out["G4"] = C.gate_g4(merge)
    return out


def _matched_subsample(recs: list[dict]) -> list[dict]:
    """Coarsened exact matching: keep (survey, shape, masking) strata with both pulsar sources and RFI nights."""
    have = collections.defaultdict(set)
    for r in recs:
        if r["category"] in ("known_pulsar", "rfi"):
            have[(r["survey"], r["stratum"])].add(r["category"])
    keep = {k for k, v in have.items() if v == {"known_pulsar", "rfi"}}
    return [r for r in recs if r["category"] == "noise" or (r["survey"], r["stratum"]) in keep]


def _git_clean(paths: list[Path]) -> bool:
    rel = [str(p.relative_to(REPO_ROOT)) for p in paths]
    tracked = all(subprocess.run(["git", "ls-files", "--error-unmatch", r], cwd=REPO_ROOT, capture_output=True).returncode == 0 for r in rel)
    return tracked and subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *rel], cwd=REPO_ROOT).returncode == 0


def cmd_freeze(args):
    if not args.skip_commit_check and not _git_clean([args.protocol, Path(C.__file__), Path(__file__)]):
        raise SystemExit("protocol or collection code is not committed")
    lab_set = json.loads((args.root / "labelling_set.json").read_text())
    labels = json.loads((args.root / "labels.json").read_text())
    excl = json.loads((args.root / "exclusions.json").read_text())
    desc = {r["plot_id"]: {k: float(v) for k, v in r.items() if k != "plot_id"} for r in read_csv(args.root / "descriptors.csv")}
    names = [n for n in next(iter(desc.values())) if n not in ("subbands", "subints", "phase_bins")]
    recs, excluded = _records(lab_set["rows"], labels)
    # G1: nothing overlaps the exclusions
    used_ids, used_nights = set(excl["plot_ids"]), {tuple(x) for x in excl["nights"]}
    overlap = [r["plot_id"] for r in recs if r["plot_id"] in used_ids or (r["survey"], r["night"]) in used_nights or (r["source_id"] and r["source_id"] in set(excl["used_pulsars"]))]
    if overlap:
        raise SystemExit(f"G1 failed: {len(overlap)} rows overlap existing data")
    natural = [r for r in recs if r["purpose"] == "natural"]
    main = [r for r in recs if r["purpose"] != "natural"]
    gates = _gates(main, desc, labels["pool"], names)
    matched = False
    if not all(gates[s]["G2"]["passes"] and gates[s]["G3"] for s in C.SURVEYS):
        main, matched = _matched_subsample(main), True
        gates_after = _gates(main, desc, labels["pool"], names)
    unit_strata = _modal_stratum(main)
    unit_survey = {C.unit_key(r): r["survey"] for r in main}
    unit_class = {"source": "known_pulsar", "rfi": "rfi", "noise": "noise"}
    split = C.assign_splits([(u, (unit_survey[u], unit_class[u[0]], st)) for u, st in unit_strata.items()])
    for r in main:
        r["set"] = split[C.unit_key(r)]
    for r in natural:
        r["set"] = "N"
    counts = {}
    for s in C.SURVEYS:
        c = {}
        for part in ("A", "B"):
            rows = [r for r in main if r["survey"] == s and r["set"] == part and not r["label_uncertain"]]
            c[part] = {"sources": len({r["source_id"] for r in rows if r["category"] == "known_pulsar"}),
                       "rfi_nights": len({r["night"] for r in rows if r["category"] == "rfi"}),
                       "noise_rows": sum(r["category"] == "noise" for r in rows)}
        c["noise_nights"] = len({r["night"] for r in main if r["survey"] == s and r["category"] == "noise"})
        c["natural_rows"] = sum(r["survey"] == s for r in natural)
        counts[s] = c
    design = C.design_from_counts(counts)
    if not gates["G4"]["passes"]:
        raise SystemExit("G4 failed (kappa or adjudication): clarify guidelines and relabel before freezing")
    sealed = args.root / "sealed"
    if sealed.exists():
        raise SystemExit(f"refusing to overwrite {sealed}")
    all_recs = main + natural
    sets = {k: sorted(r["plot_id"] for r in all_recs if r["set"] == k) for k in ("A", "B", "N")}
    for r in all_recs:
        dest = sealed / r["set"] / "raw" / f"{r['plot_id']}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = args.root / "raw" / f"{r['plot_id']}.json"
        digest = sha256(src)
        shutil.move(src, dest)
        if sha256(dest) != digest:
            raise SystemExit(f"copy check failed for {r['plot_id']}")
        dest.chmod(0o444)
        r["sha256"] = digest
    unused = []
    for src in sorted((args.root / "raw").glob("*.json")):  # spares not chosen by the quotas, and excluded rows
        dest = sealed / "unused" / "raw" / src.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(src, dest)
        dest.chmod(0o444)
        unused.append(src.stem)
    manifest = {"unused_fetched": unused, "protocol_sha256": sha256(args.protocol), "exclusions_sha256": C.exclusions_sha256(excl), "labels_sha256": sha256(args.root / "labels.json"),
                "matched_subsample": matched, "sets": sets, "records": all_recs, "excluded": excluded}
    write_new(sealed / "manifest.json", jdump(manifest))
    summary = {"data_manifest_sha256": sha256(sealed / "manifest.json"), "protocol_sha256": manifest["protocol_sha256"], "exclusions_sha256": manifest["exclusions_sha256"],
               "counts": counts, "rows_by_set": {k: len(v) for k, v in sets.items()} | {"unused_fetched": len(unused)}, "excluded_by_reason": dict(collections.Counter(e["reason"] for e in excluded)),
               "gates": gates, "matched_subsample": matched, "gates_after_matching": gates_after if matched else None, "design": design}
    summary_dir = args.summary_dir
    write_new(summary_dir / "summary.json", jdump(summary))
    print(jdump({"design": design, "counts": counts, "matched_subsample": matched}), end="")
    print(f"commit {summary_dir / 'summary.json'} before scoring anything (SplitGuard requires it)")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", type=Path, default=C.DATA_ROOT, help="workspace (default data/exp012, git-ignored)")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("exclusions")
    e.add_argument("--write", action="store_true", help="write exclusions.json (otherwise print counts only)")
    s = sub.add_parser("screen")
    s.add_argument("--export", type=Path, required=True)
    s.add_argument("--catalogue", type=Path, default=CATALOGUE)
    t = sub.add_parser("targets")
    t.add_argument("--expert-hours", type=float, required=True)
    t.add_argument("--natural-frame", default="", help="surveys whose export lists every candidate per night, e.g. ao327,gbncc")
    sub.add_parser("select")
    sub.add_parser("sheets")
    m = sub.add_parser("merge")
    m.add_argument("--adjudication", type=Path)
    f = sub.add_parser("freeze")
    f.add_argument("--summary-dir", type=Path, default=SUMMARY_DIR)
    f.add_argument("--protocol", type=Path, default=PROTOCOL)
    f.add_argument("--skip-commit-check", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    args.root = args.root.resolve()
    {"exclusions": cmd_exclusions, "screen": cmd_screen, "targets": cmd_targets, "select": cmd_select, "sheets": cmd_sheets, "merge": cmd_merge, "freeze": cmd_freeze}[args.cmd](args)


if __name__ == "__main__":
    main()
