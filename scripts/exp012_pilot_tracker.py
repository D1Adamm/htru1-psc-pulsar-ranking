#!/usr/bin/env python3
"""EXP-012P collection assistant (proposed Amendment 1, experiments/exp012_amendment_01_pilot.md).

Local and score-blind. It never contacts PSC, never fetches a plot, never submits a grade.
Workspace: ``data/exp012/pilot/`` (git-ignored). Pasted listings and filled grade sheets are
stored unchanged; every report is recomputed from them.

    import FILE --survey gbncc --tab rfi     store rows pasted from a PSC psrsearch tab
    status [--rows]                          eligibility, selection, class counts, duplicates, progress
    sheet                                    blind grading sheet for selected rows that need a grade
    grades FILE                              store a filled grading sheet (validated)
    fetch-list                               selected, finally labelled plot IDs, only once
                                             authorization.txt records PSC's written permission

Tabs: known_pulsars, new_pulsars, rfi, noise. Paste the rows as copied from the PSC table
(tab-separated, any width; headers and blank lines are skipped).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import collection as C  # noqa: E402
from src.exp012 import pilot as P  # noqa: E402

DEFAULT_ROOT = C.DATA_ROOT / "pilot"
IDENTITY = REPO_ROOT / "data" / "psc" / "identity" / "source_identity_v1.csv"
CATALOGUE = REPO_ROOT / "data" / "raw" / "atnf" / "psrcat_v2.9.0.db"
CATALOGUE_SHA256 = "bac32471fef3e60cfd734f1db85503a9bd0a565018cb98edff54475f87eb642f"


def load_script(name):
    from importlib.util import module_from_spec, spec_from_file_location

    spec = spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    module = module_from_spec(spec)
    sys.modules.setdefault(name, module)
    spec.loader.exec_module(module)
    return module


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse_tab_text(path: Path) -> list[dict]:
    """Rows of a pasted PSC tab, via build_psc_manifest's parser. Within-file repeats are dropped."""
    bpm = load_script("build_psc_manifest")
    return bpm.read_tab(path)


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def load_imports(root: Path) -> list[dict]:
    meta = json.loads((root / "imports.json").read_text()) if (root / "imports.json").exists() else []
    out = []
    for m in meta:
        path = root / "imports" / m["file"]
        if sha256(path) != m["sha256"]:
            raise SystemExit(f"import {m['file']} changed after it was stored")
        out.append(m | {"rows": parse_tab_text(path)})
    return out


def load_grades(root: Path) -> dict[str, dict]:
    grades = {}
    for path in sorted((root / "grades").glob("*.csv")) if (root / "grades").exists() else []:
        for pid, g in P.validate_grades(read_csv(path)).items():
            if pid in grades and grades[pid] != g:
                raise SystemExit(f"plot {pid} graded twice with different answers ({path.name})")
            grades[pid] = g
    return grades


def exclusions() -> dict:
    return C.build_exclusions(C.existing_rows(REPO_ROOT), read_csv(IDENTITY))


def matches(cands: list[dict], catalogue: Path) -> list[dict]:
    if catalogue == CATALOGUE and sha256(catalogue) != CATALOGUE_SHA256:
        raise SystemExit("ATNF catalogue differs from the pinned psrcat v2.9.0")
    bsi = load_script("build_source_identity")
    cat = bsi.parse_catalogue(catalogue.read_text())
    m = bsi.match_rows([{"ra_deg": c["ra_deg"], "dec_deg": c["dec_deg"], "dm": c["dm"], "period_ms": c["period_ms"]} for c in cands], cat)
    return [{"match_class": x["cls"], "jname": x["jname"], "alts": x["alts"]} for x in m]


def compute(root: Path, catalogue: Path, excl: dict | None = None):
    rows, dup = P.replay(load_imports(root))
    excl = excl if excl is not None else exclusions()
    screened = P.screen_rows(rows, excl, matches([P.to_candidate(r) for r in rows], catalogue)) if rows else []
    grades = load_grades(root)
    selected = P.select(screened, grades)
    return screened, selected, dup, grades, excl


def cmd_import(args):
    root = args.root
    rows = parse_tab_text(args.file)
    if not rows:
        raise SystemExit("no rows recognised in the pasted file")
    meta = json.loads((root / "imports.json").read_text()) if (root / "imports.json").exists() else []
    digest = sha256(args.file)
    if any(m["sha256"] == digest for m in meta):
        raise SystemExit("this exact file was already imported")
    index = len(meta) + 1
    name = f"{index:03d}_{args.survey}_{args.tab}.tsv"
    (root / "imports").mkdir(parents=True, exist_ok=True)
    dest = root / "imports" / name
    shutil.copyfile(args.file, dest)
    dest.chmod(0o444)
    meta.append({"index": index, "file": name, "survey": args.survey, "tab": args.tab, "sha256": digest, "rows": len(rows)})
    (root / "imports.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"stored import {index}: {len(rows)} rows from {args.survey} {args.tab}")


def cmd_status(args):
    screened, selected, dup, grades, excl = compute(args.root, args.catalogue)
    s = P.status_summary(screened, selected, dup)
    s["exclusions_sha256"] = C.exclusions_sha256(excl)
    (args.root / "status.json").write_text(json.dumps(s, indent=2, sort_keys=True) + "\n")
    if args.rows:
        fields = ["plot_id", "survey", "tab", "import_index", "night", "period_ms", "dm", "psc_count", "match_class", "jname", "eligible", "reason", "selected", "route", "status"]
        by_id = {r["plot_id"]: r for r in selected}
        with open(args.root / "rows.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for r in screened:
                w.writerow(by_id.get(r["plot_id"], r))
    print(render(s))


def render(s: dict) -> str:
    L = [f"Unique rows imported: {s['unique_rows_imported']}  (repeats skipped {s['duplicates']['repeats_skipped']}, conflicting plots {s['duplicates']['conflicting_plots']})"]
    if s["ineligible_by_reason"]:
        L.append("Ineligible: " + ", ".join(f"{k} {v}" for k, v in sorted(s["ineligible_by_reason"].items())))
    L += ["", f"{'cell':22} {'imported':>8} {'eligible':>8} {'el.units':>8} {'selected':>8} {'final':>6} {'target':>6} {'pending':>7}"]
    for k, v in s["cells"].items():
        L.append(f"{k:22} {v['imported_rows']:>8} {v['eligible_rows']:>8} {v['eligible_units']:>8} {v['selected_units']:>8} {v['final_units']:>6} {v['target_units']:>6} {v['pending_grades']:>7}")
    L += ["", "Audit of accepted crowd labels: " + "; ".join(f"{k} {v['disagreements_or_uncertain']}/{v['graded']}" for k, v in s["audit"].items())]
    L.append(f"Pending grades: {s['pending_grades']} (about {s['pending_minutes']} min). Final rows: {s['final_rows']} of at most {s['max_rows']}. Targets met: {'yes' if s['targets_met'] else 'no'}.")
    return "\n".join(L)


def cmd_sheet(args):
    _, selected, _, grades, _ = compute(args.root, args.catalogue)
    sheet = P.grading_sheet(selected, grades)
    if not sheet:
        print("nothing to grade")
        return
    (args.root / "sheets").mkdir(parents=True, exist_ok=True)
    n = len(list((args.root / "sheets").glob("sheet_*.csv"))) + 1
    path = args.root / "sheets" / f"sheet_{n:03d}.csv"
    with open(path, "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sheet[0]))
        w.writeheader()
        w.writerows(sheet)
    print(f"{len(sheet)} rows to grade in {path}")
    print("Grade with the extension disabled (or a browser profile without it). Record labels here only; do not submit grades in PSC.")


def cmd_grades(args):
    graded = P.validate_grades(read_csv(args.file))
    (args.root / "grades").mkdir(parents=True, exist_ok=True)
    n = len(list((args.root / "grades").glob("*.csv"))) + 1
    dest = args.root / "grades" / f"grades_{n:03d}.csv"
    shutil.copyfile(args.file, dest)
    dest.chmod(0o444)
    load_grades(args.root)  # refuses contradictory re-grades
    print(f"stored {len(graded)} grades as {dest.name}")


def cmd_fetch_list(args):
    auth = args.root / "authorization.txt"
    if not auth.exists() or not auth.read_text().strip():
        raise SystemExit(f"no PSC authorization recorded: write PSC's answer (who, when, terms) to {auth} and update DATA_USE.md first")
    screened, selected, dup, _, _ = compute(args.root, args.catalogue)
    s = P.status_summary(screened, selected, dup)
    rows = [r for r in selected if r["selected"] and r["status"] == "final"]
    path = args.root / "fetch_list.csv"
    with open(path, "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["plot_id", "survey"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} plots listed in {path}; targets met: {s['targets_met']}. Fetch them one at a time through the approved route.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    p.add_argument("--catalogue", type=Path, default=CATALOGUE)
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("import")
    i.add_argument("file", type=Path)
    i.add_argument("--survey", choices=C.SURVEYS, required=True)
    i.add_argument("--tab", choices=sorted(P.TABS), required=True)
    st = sub.add_parser("status")
    st.add_argument("--rows", action="store_true", help="also write rows.csv with every row's status")
    sub.add_parser("sheet")
    g = sub.add_parser("grades")
    g.add_argument("file", type=Path)
    sub.add_parser("fetch-list")
    args = p.parse_args(argv)
    args.root = args.root.resolve()
    args.root.mkdir(parents=True, exist_ok=True)
    {"import": cmd_import, "status": cmd_status, "sheet": cmd_sheet, "grades": cmd_grades, "fetch-list": cmd_fetch_list}[args.cmd](args)


if __name__ == "__main__":
    main()
