#!/usr/bin/env python3
"""EXP-012P collection assistant (Amendment 1, adopted 2026-12-01).

Instructions: experiments/exp012_pilot_instructions.md.

Local and score-blind. It never submits a grade and never computes a model score. Only
``fetch`` contacts PSC, one plot at a time, and only for the final list once an
authorization (written or verbal, recorded as such) is recorded. Workspace: ``data/exp012/pilot/`` (git-ignored).

    guide                                    what is already used (nights, pulsars): avoid copying it
    authorize --kind written|verbal --granted-by WHO --listing yes|no --fetch yes|no --evidence TEXT [--date YYYY-MM-DD]
                                             record PSC's permission and its kind (required before import/fetch)
    check FILE --survey S --tab T            preview a pasted listing's eligible yield, without storing it
    import FILE --survey S --tab T           store rows pasted from a PSC psrsearch tab
    agreement FILE                           store recorded PSC grade breakdowns (plot_id, agreeing, total)
    config --plot-url-template URL           e.g. a PSC candidate page address containing {plot_id}
    status [--rows]                          eligibility, selection, class counts, duplicates, progress
    sheet [--limit N] [--ai-audit]           blind grading sheet; --ai-audit: AI grades to review, then the blind audit sample
    grades FILE                              store a (possibly partly) filled grading sheet (owner grades only)
    ai-grades FILE                           store provisional AI grades with reasoning (Amendment 2)
    ai-report                                AI grades, the owner-audit gate per cell, and rows awaiting review
    ai-unblinded --plots ID... --reason TEXT plots whose AI label the owner has seen: never blind-audited
    fetch-list                               the final, labelled plot IDs
    fetch [--max N] [--delay S]              fetch listed plots one at a time (rate-limited)
    freeze                                   seal set P, compute gates, write the summary to commit

Tabs: known_pulsars, new_pulsars, rfi, noise. Surveys: ao327, gbncc.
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
import time
from datetime import date
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import ai_grades as A  # noqa: E402
from src.exp012 import collection as C  # noqa: E402
from src.exp012 import pilot as P  # noqa: E402

DEFAULT_ROOT = C.DATA_ROOT / "pilot"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
CATALOGUE = REPO_ROOT / "data" / "raw" / "atnf" / "psrcat_v2.9.0.db"
CATALOGUE_SHA256 = "bac32471fef3e60cfd734f1db85503a9bd0a565018cb98edff54475f87eb642f"
AMENDMENT = REPO_ROOT / "experiments" / "exp012_amendment_01_pilot.md"
AMENDMENT_2 = REPO_ROOT / "experiments" / "exp012_amendment_02_ai_assisted.md"
SUMMARY_DIR = REPO_ROOT / "outputs" / "exp012" / "pilot_freeze"
CONFIRMATORY_MIN = {"sources": 30, "rfi_nights": 30}  # Amendment 1, section 5
FETCH_DELAY_S, FETCH_MAX = 3.0, 50


def load_script(name):
    from importlib.util import module_from_spec, spec_from_file_location

    if name in sys.modules:
        return sys.modules[name]
    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], fields: list[str], mode: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode, newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def store_immutable(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    dest.chmod(0o444)


def parse_tab_text(path: Path) -> list[dict]:
    """Rows of a pasted PSC tab, via build_psc_manifest's parser (variable width, headers skipped)."""
    return load_script("build_psc_manifest").read_tab(path)


# ----------------------------------------------------------------------------- state


def authorization(root: Path) -> dict | None:
    path = root / "authorization.json"
    return json.loads(path.read_text()) if path.exists() else None


def require(root: Path, scope: str) -> None:
    if not P.authorization_allows(authorization(root), scope):
        what = {"listing_imports": "copying PSC tab listings", "plot_fetch": "fetching and storing plot arrays"}[scope]
        raise SystemExit(
            f"Not authorized for {what}: no recorded authorization grants it (see DATA_USE.md).\n"
            f"Record PSC's permission, saying whether it was written or verbal, with:\n"
            f"  authorize --kind written|verbal --granted-by '<who>' --listing yes|no --fetch yes|no --evidence '<how, and what they said>' [--date YYYY-MM-DD]"
        )


def load_imports(root: Path) -> list[dict]:
    meta = json.loads((root / "imports.json").read_text()) if (root / "imports.json").exists() else []
    out = []
    for m in meta:
        path = root / "imports" / m["file"]
        if sha256(path) != m["sha256"]:
            raise SystemExit(f"import {m['file']} changed after it was stored")
        out.append(m | {"rows": parse_tab_text(path)})
    return out


def load_stored(root: Path, folder: str, validate) -> dict[str, dict]:
    out = {}
    for path in sorted((root / folder).glob("*.csv")) if (root / folder).exists() else []:
        for pid, g in validate(read_csv(path)).items():
            if pid in out and out[pid] != g:
                raise SystemExit(f"plot {pid} recorded twice with different answers ({path.name})")
            out[pid] = g
    return out


def exclusions() -> dict:
    return C.build_exclusions(C.existing_rows(REPO_ROOT), read_csv(IDENTITY))


def matches(cands: list[dict], catalogue: Path) -> list[dict]:
    if catalogue.resolve() == CATALOGUE.resolve() and sha256(catalogue) != CATALOGUE_SHA256:
        raise SystemExit("ATNF catalogue differs from the pinned psrcat v2.9.0")
    bsi = load_script("build_source_identity")
    cat = bsi.parse_catalogue(catalogue.read_text())
    m = bsi.match_rows([{"ra_deg": c["ra_deg"], "dec_deg": c["dec_deg"], "dm": c["dm"], "period_ms": c["period_ms"]} for c in cands], cat)
    return [{"match_class": x["cls"], "jname": x["jname"], "alts": x["alts"]} for x in m]


def compute(root: Path, catalogue: Path, extra_import: dict | None = None):
    imports = load_imports(root) + ([extra_import] if extra_import else [])
    rows, dup = P.replay(imports)
    excl = exclusions()
    screened = P.screen_rows(rows, excl, matches([P.to_candidate(r) for r in rows], catalogue)) if rows else []
    owner = load_stored(root, "grades", P.validate_grades)
    agreement = load_stored(root, "agreement", P.validate_agreement)
    ai = load_stored(root, "ai_grades", A.validate_ai_grades)
    grades, _ = A.merge(screened, owner, agreement, ai, load_unblinded(root))  # owner grades, plus AI grades adopted under Amendment 2
    selected = P.select(screened, grades, agreement)
    return screened, selected, dup, grades, excl


def ai_state(root: Path, catalogue: Path) -> dict:
    """Owner grades, AI grades and the Amendment 2 gate, for status, sheets and reports."""
    screened, selected, _, _, _ = compute(root, catalogue)
    owner = load_stored(root, "grades", P.validate_grades)
    agreement = load_stored(root, "agreement", P.validate_agreement)
    ai = load_stored(root, "ai_grades", A.validate_ai_grades)
    unblinded = load_unblinded(root)
    return {"screened": screened, "selected": selected, "owner": owner, "agreement": agreement, "ai": ai, "unblinded": unblinded,
            "gate": A.gate(screened, owner, agreement, ai, unblinded)}


def load_unblinded(root: Path) -> frozenset:
    """Plots whose AI label the owner has seen (``ai-unblinded``); excluded from the blind audit."""
    path = root / "ai_unblinded.csv"
    return frozenset(r["plot_id"] for r in read_csv(path)) if path.exists() else frozenset()


# ----------------------------------------------------------------------------- commands


def cmd_guide(args):
    g = P.avoid_guide(exclusions())
    L = ["Already used. Skip listing pages made of these; the tracker would reject them anyway.", "",
         f"Pulsars ({len(g['used_pulsars'])}): " + ", ".join(g["used_pulsars"]), ""]
    for s, runs in g["excluded_nights"].items():
        L.append(f"{s} excluded MJDs ({sum(b - a + 1 for a, b in runs)} days, in {len(runs)} runs): " + ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in runs))
    L += ["", "Targets per survey: " + ", ".join(f"{k} {v}" for k, v in P.TARGETS["gbncc"].items()) + f"; caps per unit {P.CAPS}."]
    print("\n".join(L))


def cmd_authorize(args):
    path = args.root / "authorization.json"
    rec = {"kind": args.kind, "granted_by": args.granted_by.strip(), "listing_imports": args.listing == "yes", "plot_fetch": args.fetch == "yes",
           "evidence": args.evidence.strip(), "date": args.date.strip(), "recorded_on": date.today().isoformat()}
    if not rec["evidence"] or not rec["granted_by"]:
        raise SystemExit("--granted-by and --evidence must say who granted it, how, and what they permitted")
    if rec["date"] != "not stated":
        date.fromisoformat(rec["date"])
    if path.exists():
        hist = args.root / "authorization_history"
        hist.mkdir(exist_ok=True)
        shutil.move(path, hist / f"authorization_{len(list(hist.iterdir())) + 1:03d}.json")
    path.write_text(json.dumps(rec, indent=2) + "\n")
    print(f"recorded ({rec['kind']}): listing imports {'allowed' if rec['listing_imports'] else 'NOT allowed'}, plot fetching {'allowed' if rec['plot_fetch'] else 'NOT allowed'}. "
          "Keep DATA_USE.md consistent with this record.")


def cmd_check(args):
    require(args.root, "listing_imports")
    rows = parse_tab_text(args.file)
    preview = {"index": 10**6, "survey": args.survey, "tab": args.tab, "rows": rows}
    before, sel_before, *_ = compute(args.root, args.catalogue)
    after, sel_after, *_ = compute(args.root, args.catalogue, preview)
    new = [r for r in after if r["import_index"] == 10**6]
    added = [r for r in sel_after if r["selected"] and r["import_index"] == 10**6]
    reasons = collections.Counter(r["reason"] or "eligible" for r in new)
    print(f"{len(rows)} rows read; {len(rows) - len(new)} already imported; {len(new)} new.")
    print("New rows: " + ", ".join(f"{k} {v}" for k, v in reasons.most_common()))
    print(f"Would add {len({P.unit_of(r) for r in added})} units ({len(added)} rows) toward the targets. Nothing was stored.")


def cmd_import(args):
    require(args.root, "listing_imports")
    rows = parse_tab_text(args.file)
    if not rows:
        raise SystemExit("no rows recognised in the pasted file")
    meta = json.loads((args.root / "imports.json").read_text()) if (args.root / "imports.json").exists() else []
    digest = sha256(args.file)
    if any(m["sha256"] == digest for m in meta):
        raise SystemExit("this exact file was already imported")
    index = len(meta) + 1
    name = f"{index:03d}_{args.survey}_{args.tab}.tsv"
    store_immutable(args.file, args.root / "imports" / name)
    meta.append({"index": index, "file": name, "survey": args.survey, "tab": args.tab, "sha256": digest, "rows": len(rows), "imported_on": date.today().isoformat()})
    (args.root / "imports.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"stored import {index}: {len(rows)} rows from {args.survey} {args.tab}. Run 'status' to see what counts.")


def cmd_agreement(args):
    require(args.root, "listing_imports")
    rec = P.validate_agreement(read_csv(args.file))
    n = len(list((args.root / "agreement").glob("*.csv"))) + 1 if (args.root / "agreement").exists() else 1
    store_immutable(args.file, args.root / "agreement" / f"agreement_{n:03d}.csv")
    load_stored(args.root, "agreement", P.validate_agreement)
    print(f"stored {len(rec)} grade breakdowns; {sum(P.crowd_agrees(r) for r in rec.values())} meet the agreement rule")


def cmd_config(args):
    path = args.root / "config.json"
    cfg = json.loads(path.read_text()) if path.exists() else {}
    if args.plot_url_template:
        if "{plot_id}" not in args.plot_url_template:
            raise SystemExit("the template must contain {plot_id}")
        cfg["plot_url_template"] = args.plot_url_template
    path.write_text(json.dumps(cfg, indent=2) + "\n")
    print(json.dumps(cfg, indent=2))


def cmd_status(args):
    screened, selected, dup, grades, excl = compute(args.root, args.catalogue)
    s = P.status_summary(screened, selected, dup)
    s["exclusions_sha256"] = C.exclusions_sha256(excl)
    s["authorization"] = {k: P.authorization_allows(authorization(args.root), k) for k in P.AUTH_SCOPES}
    s["authorization_kind"] = (authorization(args.root) or {}).get("kind", "none")
    st = ai_state(args.root, args.catalogue)
    s["ai_gate"] = st["gate"]
    s["ai_grades"] = len(st["ai"])
    s["label_sources"] = dict(collections.Counter(r["label_source"] for r in selected if r["selected"] and r["status"] == "final"))
    (args.root / "status.json").write_text(json.dumps(s, indent=2, sort_keys=True) + "\n")
    if args.rows:
        fields = ["plot_id", "survey", "tab", "import_index", "night", "period_ms", "dm", "psc_count", "match_class", "jname", "eligible", "reason", "selected", "route", "status"]
        by_id = {r["plot_id"]: r for r in selected}
        write_csv(args.root / "rows.csv", [by_id.get(r["plot_id"], r) for r in screened], fields, mode="w")
    print(render(s))


def render(s: dict) -> str:
    L = [f"Unique rows imported: {s['unique_rows_imported']}  (repeats skipped {s['duplicates']['repeats_skipped']}, conflicting plots {s['duplicates']['conflicting_plots']})"]
    if s["ineligible_by_reason"]:
        L.append("Ineligible: " + ", ".join(f"{k} {v}" for k, v in sorted(s["ineligible_by_reason"].items())))
    L += ["", f"{'cell':22} {'imported':>8} {'eligible':>8} {'el.units':>8} {'selected':>8} {'final':>6} {'target':>6} {'to grade':>8}"]
    for k, v in s["cells"].items():
        L.append(f"{k:22} {v['imported_rows']:>8} {v['eligible_rows']:>8} {v['eligible_units']:>8} {v['selected_units']:>8} {v['final_units']:>6} {v['target_units']:>6} {v['pending_grades']:>8}")
    L += ["", "Audit of accepted crowd labels: " + "; ".join(f"{k} {v['disagreements_or_uncertain']}/{v['graded']}" for k, v in s["audit"].items())]
    L.append(f"To grade: {s['pending_grades']} rows (about {s['pending_minutes']} min). Final rows: {s['final_rows']} of at most {s['max_rows']}. Targets met: {'yes' if s['targets_met'] else 'no'}.")
    if s.get("ai_grades"):
        L.append(f"AI grades: {s['ai_grades']}. Owner-audit gate: " + ("; ".join(f"{k} {v['audited']}/{v['audit_quota']} audited, {v['disagreements']} disagree, {'passes' if v['passes'] else 'not yet'}" for k, v in s["ai_gate"].items()) or "no cell has gradeable AI rows yet"))
    if s.get("label_sources"):
        L.append("Final label sources: " + ", ".join(f"{k} {v}" for k, v in sorted(s["label_sources"].items())))
    if "authorization" in s:
        L.append(f"Authorization recorded ({s.get('authorization_kind', 'none')}): " + ", ".join(f"{k} {'yes' if v else 'no'}" for k, v in s["authorization"].items()))
    return "\n".join(L)


def cmd_sheet(args):
    cfg = json.loads((args.root / "config.json").read_text()) if (args.root / "config.json").exists() else {}
    if args.ai_audit:
        st = ai_state(args.root, args.catalogue)
        sheet = A.audit_sheet(st["selected"], st["screened"], st["owner"], st["agreement"], st["ai"], cfg.get("plot_url_template", ""), args.limit,
                              st["unblinded"])
    else:
        _, selected, _, grades, _ = compute(args.root, args.catalogue)
        sheet = P.grading_sheet(selected, grades, cfg.get("plot_url_template", ""), args.limit)
    if not sheet:
        print("nothing to grade")
        return
    n = len(list((args.root / "sheets").glob("sheet_*.csv"))) + 1 if (args.root / "sheets").exists() else 1
    path = args.root / "sheets" / f"sheet_{n:03d}.csv"
    write_csv(path, sheet, list(sheet[0]))
    print(f"{len(sheet)} rows to grade in {path}")
    print("Grade with the extension disabled. Record labels in the sheet only; do not submit grades in PSC. Blank rows can be left for a later session.")


def cmd_grades(args):
    graded = P.validate_grades(read_csv(args.file))
    if not graded:
        raise SystemExit("no graded rows in the file")
    n = len(list((args.root / "grades").glob("*.csv"))) + 1 if (args.root / "grades").exists() else 1
    dest = args.root / "grades" / f"grades_{n:03d}.csv"
    store_immutable(args.file, dest)
    try:
        load_stored(args.root, "grades", P.validate_grades)
    except SystemExit:
        dest.chmod(0o644)
        dest.unlink()
        raise
    print(f"stored {len(graded)} grades as {dest.name}")


def cmd_ai_grades(args):
    graded = A.validate_ai_grades(read_csv(args.file))
    if not graded:
        raise SystemExit("no AI grades in the file")
    n = len(list((args.root / "ai_grades").glob("*.csv"))) + 1 if (args.root / "ai_grades").exists() else 1
    dest = args.root / "ai_grades" / f"ai_grades_{n:03d}.csv"
    store_immutable(args.file, dest)
    try:
        load_stored(args.root, "ai_grades", A.validate_ai_grades)
    except (SystemExit, ValueError):
        dest.chmod(0o644)
        dest.unlink()
        raise
    print(f"stored {len(graded)} provisional AI grades as {dest.name} (not labels until the owner-audit gate passes; Amendment 2)")


def cmd_ai_unblinded(args):
    """Record plots whose AI label the owner has seen, so they never enter the blind audit."""
    ai = load_stored(args.root, "ai_grades", A.validate_ai_grades)
    missing = [p for p in args.plots if p not in ai]
    if missing:
        raise SystemExit(f"no AI grade for {missing}")
    if len(args.reason.strip()) < 10:
        raise SystemExit("--reason must say how the owner saw the AI labels")
    path = args.root / "ai_unblinded.csv"
    have = load_unblinded(args.root)
    rows = (read_csv(path) if path.exists() else []) + [{"plot_id": p, "reason": args.reason.strip(), "recorded_on": date.today().isoformat()}
                                                         for p in args.plots if p not in have]
    write_csv(path, rows, ["plot_id", "reason", "recorded_on"], mode="w")
    print(f"{len(rows)} unblinded plots recorded; they are excluded from the blind audit and never count toward the gate")


def cmd_ai_report(args):
    st = ai_state(args.root, args.catalogue)
    by_id = {r["plot_id"]: r for r in st["selected"]}
    print(f"AI grades: {len(st['ai'])}  " + ", ".join(f"{k} {v}" for k, v in sorted(collections.Counter(g['label'] for g in st['ai'].values()).items())))
    for cell, g in st["gate"].items():
        print(f"  gate {cell}: {g['audited']}/{g['audit_quota']} audited of {g['ai_rows']}, {g['disagreements']} disagree, upper95 {g['upper95'] if g['upper95'] is None else round(g['upper95'], 3)}, {'PASSES' if g['passes'] else 'not adopted yet'}")
    review = [(pid, g) for pid, g in st["ai"].items() if pid in by_id and A.needs_review(by_id[pid], g) and pid not in st["owner"]]
    print(f"Awaiting owner review: {len(review)}")
    for pid, g in sorted(review):
        r = by_id[pid]
        print(f"  {pid} {r['survey']} tab={r['tab_class']} ai={g['label']} ({g['confidence']}, flag {g['flag']}): {g['reasoning']}")
    disagree = [(pid, g) for pid, g in st["ai"].items() if pid in st["owner"] and st["owner"][pid]["label"] != g["label"]]
    if disagree:
        print(f"Owner disagreed with the AI on {len(disagree)}:")
        for pid, g in sorted(disagree):
            print(f"  {pid}: ai={g['label']} owner={st['owner'][pid]['label']} | {g['reasoning']}")


def final_rows(root: Path, catalogue: Path) -> tuple[list[dict], dict]:
    """Selected rows to fetch and seal: final labels, plus ``uncertain`` rows for the
    pre-specified sensitivity analysis (Amendment 1, sections 6 and 15), which keep their crowd label."""
    screened, selected, dup, _, _ = compute(root, catalogue)
    rows = []
    for r in selected:
        if r["selected"] and r["status"] == "final":
            rows.append(r | {"label_uncertain": False})
        elif r["selected"] and r["status"] == "uncertain":
            rows.append(r | {"label": r["tab_class"], "label_uncertain": True})
    return rows, P.status_summary(screened, selected, dup)


def cmd_fetch_list(args):
    require(args.root, "plot_fetch")
    rows, s = final_rows(args.root, args.catalogue)
    if s["pending_grades"]:
        raise SystemExit(f"{s['pending_grades']} rows still need grades; finish grading first so only final rows are fetched")
    path = args.root / "fetch_list.csv"
    if path.exists():
        raise SystemExit(f"{path} exists; the list is fixed once written")
    write_csv(path, rows, ["plot_id", "survey"])
    n_unc = sum(r["label_uncertain"] for r in rows)
    print(f"{len(rows)} plots listed in {path} ({len(rows) - n_unc} with final labels, {n_unc} uncertain for the sensitivity analysis); "
          f"targets met: {s['targets_met']}. Next: fetch.")


def validate_payload(pid: str, payload: dict) -> None:
    for key in ("FvP", "TvP", "meta"):
        if key not in payload:
            raise RuntimeError(f"plot {pid}: response has no {key}")
    f, t = np.asarray(payload["FvP"], float), np.asarray(payload["TvP"], float)
    if f.ndim != 2 or t.ndim != 2 or f.shape[1] != t.shape[1]:
        raise RuntimeError(f"plot {pid}: unexpected array shapes {f.shape} {t.shape}")


def cmd_fetch(args, session=None, sleep=time.sleep):
    require(args.root, "plot_fetch")
    listed = read_csv(args.root / "fetch_list.csv")
    raw = args.root / "raw"
    raw.mkdir(exist_ok=True)
    log_path = args.root / "fetch_log.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    todo = [r["plot_id"] for r in listed if not (raw / f"{r['plot_id']}.json").exists()]
    if not todo:
        print("all listed plots are fetched")
        return
    inspect = load_script("inspect_psc_candidate")
    if session is None:
        import requests

        session = requests.Session()
        session.headers["User-Agent"] = "psc-ranking-evaluation/1.0 (research; one plot at a time)"
    done = 0
    for i, pid in enumerate(todo[: args.max]):
        if i:
            sleep(args.delay)
        try:
            payload = inspect.fetch_plot_json(pid, session=session)
            validate_payload(pid, payload)
        except RuntimeError as exc:
            print(f"stopped at plot {pid}: {exc}")
            break
        dest = raw / f"{pid}.json"
        dest.write_text(json.dumps(payload))
        dest.chmod(0o444)
        log[pid] = {"sha256": sha256(dest), "fetched_on": date.today().isoformat()}
        log_path.write_text(json.dumps(log, indent=2, sort_keys=True) + "\n")
        done += 1
    print(f"fetched {done}; {len(todo) - done} of {len(listed)} still to fetch")


def _git_clean(paths: list[Path]) -> bool:
    rel = [str(p.resolve().relative_to(REPO_ROOT)) for p in paths]
    tracked = all(subprocess.run(["git", "ls-files", "--error-unmatch", r], cwd=REPO_ROOT, capture_output=True).returncode == 0 for r in rel)
    return tracked and subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *rel], cwd=REPO_ROOT).returncode == 0


def pilot_gates(recs: list[dict], desc: dict) -> dict:
    names = [n for n in next(iter(desc.values())) if n not in ("subbands", "subints", "phase_bins")]
    out = {}
    for s in C.SURVEYS:
        psr = [r for r in recs if r["survey"] == s and r["category"] == "known_pulsar"]
        rfi = [r for r in recs if r["survey"] == s and r["category"] == "rfi"]
        if not psr or not rfi:
            out[s] = {"computable": False, "G2": {"passes": False}, "G3": False}
            continue
        shapes = collections.defaultdict(set)
        for r in psr:
            shapes[r["source_id"]].add(tuple(r["stratum"][:3]))
        smd = C.gate_g3_smd(np.array([[desc[r["plot_id"]][n] for n in names] for r in psr]), np.array([[desc[r["plot_id"]][n] for n in names] for r in rfi]), names)
        out[s] = {"computable": True, "G2": C.gate_g2(shapes, {tuple(r["stratum"][:3]) for r in rfi}), "G3_smd": smd}
    labels = np.array([C.CLASSES.index(r["category"]) for r in recs])
    try:
        forest = C.artifact_forest_T(np.array([[desc[r["plot_id"]][n] for n in names] for r in recs]), recs, labels, np.zeros(len(recs), bool))
    except ValueError as exc:  # too few rows of a class for the 5-fold forest
        forest = {"error": str(exc)}
    for s in C.SURVEYS:
        if out[s]["computable"]:
            out[s]["G3_forest"] = forest.get(s, {"passes": False})
            out[s]["G3"] = bool(out[s]["G3_smd"]["passes"] and out[s]["G3_forest"].get("passes", False))
    return out


def cmd_freeze(args):
    require(args.root, "plot_fetch")
    if not args.skip_commit_check and not _git_clean([args.amendment, AMENDMENT_2, Path(P.__file__), Path(A.__file__), Path(C.__file__), Path(__file__)]):
        raise SystemExit("Amendment 1, Amendment 2 or the pilot code is not committed")
    sealed = args.root / "sealed"
    if sealed.exists():
        raise SystemExit(f"refusing to overwrite {sealed}")
    rows, status = final_rows(args.root, args.catalogue)
    listed = [r["plot_id"] for r in read_csv(args.root / "fetch_list.csv")]
    if sorted(listed) != sorted(r["plot_id"] for r in rows):
        raise SystemExit("the final labelled set differs from fetch_list.csv (grades changed after listing?)")
    if not status["targets_met"] and not args.accept_shortfall:
        raise SystemExit("targets not met; collect more, or rerun with --accept-shortfall to freeze what exists (recorded)")
    log = json.loads((args.root / "fetch_log.json").read_text())
    auth = authorization(args.root) or {}
    r15 = load_script("run_exp015")
    desc, recs = {}, []
    for r in rows:
        path = args.root / "raw" / f"{r['plot_id']}.json"
        if not path.exists() or sha256(path) != log[r["plot_id"]]["sha256"]:
            raise SystemExit(f"plot {r['plot_id']} is missing or changed since it was fetched")
        p = json.loads(path.read_text())
        desc[r["plot_id"]] = dict(zip(r15.ARTIFACT_NAMES, (float(x) for x in r15.artifact_descriptors(np.asarray(p["FvP"], float), np.asarray(p["TvP"], float)))))
        recs.append({"plot_id": r["plot_id"], "survey": r["survey"], "category": r["label"], "source_id": r["jname"] if r["label"] == "known_pulsar" else None,
                     "night": int(r["night"]), "obs": f"{r['survey']}:{int(r['night'])}", "label_uncertain": bool(r["label_uncertain"]), "route": r["route"],
                     "stratum": list(C.stratum_of(desc[r["plot_id"]])), "period_ms": r["period_ms"], "dm": r["dm"], "chi2": r.get("chi2", ""),
                     "psc_count": r["psc_count"], "match_class": r["match_class"], "label_source": r.get("label_source", "")})
    certain = [r for r in recs if not r["label_uncertain"]]
    gates = pilot_gates(certain, desc)
    matched = not all(g["computable"] and g["G2"]["passes"] and g["G3"] for g in gates.values())
    primary = load_script("exp012_collection")._matched_subsample([dict(r, stratum=tuple(r["stratum"])) for r in certain]) if matched else certain
    primary_ids = {r["plot_id"] for r in primary}
    counts, roles = {}, {}
    for s in C.SURVEYS:
        counts.setdefault(s, {})["uncertain_rows"] = sum(r["label_uncertain"] and r["survey"] == s for r in recs)
        for name, pop in (("all", certain), ("primary", [r for r in certain if r["plot_id"] in primary_ids])):
            sv = [r for r in pop if r["survey"] == s]
            counts.setdefault(s, {})[name] = {"sources": len({r["source_id"] for r in sv if r["category"] == "known_pulsar"}), "rfi_nights": len({r["night"] for r in sv if r["category"] == "rfi"}),
                                              "noise_nights": len({r["night"] for r in sv if r["category"] == "noise"}), "rows": len(sv)}
        p = counts[s]["primary"]
        roles[s] = "confirmatory" if all(p[k] >= v for k, v in CONFIRMATORY_MIN.items()) else "descriptive_only"
    selected_status = collections.Counter()
    _, sel, _, _, _ = compute(args.root, args.catalogue)
    for r in sel:
        if r["selected"]:
            selected_status[(r["route"], r["status"])] += 1
    owner = {k: v for k, v in selected_status.items() if k[0] in ("owner_grades", "crowd_audited", "owner_confirms")}
    for r in recs:
        dest = sealed / "P" / "raw" / f"{r['plot_id']}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = args.root / "raw" / f"{r['plot_id']}.json"
        digest = sha256(src)
        shutil.copyfile(src, dest)
        dest.chmod(0o444)
        if sha256(dest) != digest:
            raise SystemExit(f"copy check failed for {r['plot_id']}")
        r["sha256"] = digest
        r["primary"] = r["plot_id"] in primary_ids
    manifest = {"amendment_sha256": sha256(args.amendment), "exclusions_sha256": status.get("exclusions_sha256") or C.exclusions_sha256(exclusions()),
                "matched_subsample": matched, "sets": {"P": sorted(r["plot_id"] for r in recs)}, "records": recs}
    sealed.mkdir(parents=True, exist_ok=True)
    (sealed / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (sealed / "manifest.json").chmod(0o444)
    summary = {"data_manifest_sha256": sha256(sealed / "manifest.json"), "amendment_sha256": manifest["amendment_sha256"], "frozen_on": date.today().isoformat(),
               "targets_met": status["targets_met"], "accepted_shortfall": bool(args.accept_shortfall and not status["targets_met"]),
               "counts": counts, "survey_roles": roles, "gates": gates, "matched_subsample_primary": matched,
               "label_routes": {f"{a}/{b}": v for (a, b), v in sorted(selected_status.items())},
               "owner_graded_outcomes": {f"{a}/{b}": v for (a, b), v in sorted(owner.items())}, "audit": status["audit"],
               "label_sources": dict(collections.Counter(r["label_source"] for r in recs if not r["label_uncertain"])),
               "ai_gate": ai_state(args.root, args.catalogue)["gate"], "amendment_2_sha256": sha256(AMENDMENT_2),
               "reporting_rule": "validated (pilot) only if P1 passes in both surveys; otherwise preliminary (Amendment 1, section 9)",
               "authorization": {k: auth.get(k) for k in ("kind", "date", "recorded_on", "listing_imports", "plot_fetch")}}
    args.summary_dir.mkdir(parents=True, exist_ok=True)
    with open(args.summary_dir / "summary.json", "x") as f:
        f.write(json.dumps(summary, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps({"counts": counts, "survey_roles": roles, "matched_subsample_primary": matched}, indent=2))
    print(f"commit {args.summary_dir / 'summary.json'} before any scoring; the sealed set P is released only after that commit")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    p.add_argument("--catalogue", type=Path, default=CATALOGUE)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("guide")
    a = sub.add_parser("authorize")
    a.add_argument("--kind", choices=P.AUTH_KINDS, required=True, help="written or verbal; never record a verbal grant as written")
    a.add_argument("--granted-by", required=True, help="who granted it (a role is enough)")
    a.add_argument("--listing", choices=("yes", "no"), required=True)
    a.add_argument("--fetch", choices=("yes", "no"), required=True)
    a.add_argument("--evidence", required=True, help="how it was given and what was said")
    a.add_argument("--date", default="not stated", help="date it was granted, YYYY-MM-DD (default: not stated)")
    for name in ("check", "import"):
        i = sub.add_parser(name)
        i.add_argument("file", type=Path)
        i.add_argument("--survey", choices=C.SURVEYS, required=True)
        i.add_argument("--tab", choices=sorted(P.TABS), required=True)
    ag = sub.add_parser("agreement")
    ag.add_argument("file", type=Path)
    cf = sub.add_parser("config")
    cf.add_argument("--plot-url-template", default="")
    st = sub.add_parser("status")
    st.add_argument("--rows", action="store_true", help="also write rows.csv with every row's status")
    sh = sub.add_parser("sheet")
    sh.add_argument("--limit", type=int, default=None)
    sh.add_argument("--ai-audit", action="store_true", help="AI grades needing review, then the blind audit sample (Amendment 2)")
    ag2 = sub.add_parser("ai-grades")
    ag2.add_argument("file", type=Path)
    sub.add_parser("ai-report")
    au = sub.add_parser("ai-unblinded")
    au.add_argument("--plots", nargs="+", required=True)
    au.add_argument("--reason", required=True)
    g = sub.add_parser("grades")
    g.add_argument("file", type=Path)
    sub.add_parser("fetch-list")
    fe = sub.add_parser("fetch")
    fe.add_argument("--max", type=int, default=FETCH_MAX)
    fe.add_argument("--delay", type=float, default=FETCH_DELAY_S)
    fz = sub.add_parser("freeze")
    fz.add_argument("--accept-shortfall", action="store_true")
    fz.add_argument("--summary-dir", type=Path, default=SUMMARY_DIR)
    fz.add_argument("--amendment", type=Path, default=AMENDMENT)
    fz.add_argument("--skip-commit-check", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if getattr(args, "delay", FETCH_DELAY_S) < 1.0:
        raise SystemExit("--delay below 1 second is not allowed")
    args.root = args.root.resolve()
    args.root.mkdir(parents=True, exist_ok=True)
    {"guide": cmd_guide, "authorize": cmd_authorize, "check": cmd_check, "import": cmd_import, "agreement": cmd_agreement, "config": cmd_config, "status": cmd_status,
     "sheet": cmd_sheet, "grades": cmd_grades, "ai-grades": cmd_ai_grades, "ai-report": cmd_ai_report, "ai-unblinded": cmd_ai_unblinded, "fetch-list": cmd_fetch_list, "fetch": cmd_fetch, "freeze": cmd_freeze}[args.cmd](args)


if __name__ == "__main__":
    main()
