#!/usr/bin/env python3
"""Research audit A10: build the shareable export bundle (aggregate material only) and scan it.

Allow-list copy into research_audit/export/research_audit_share_<date>/ :
  RESEARCH_AUDIT.md, ERRATA.md, extracted RESEARCH_QUESTIONS_PROVISIONAL.md, MANUSCRIPT_RECOMMENDATIONS.md,
  BIBLIOGRAPHY.md (= working_notes/literature.md), figures/*.png (charts only), tables/*, results/*.json (aggregate),
  scripts/*.py (code, no data), working_notes_redacted/*.md (PSC plot IDs replaced).
Never copied: research_audit/private/, working_notes/*.json|*.txt|*.log (raw recompute dumps with per-candidate
scores), any PSC array, image, plot ID or candidate row.
Then scans every exported text file for all 2,746 plot IDs, PSC candidate file names, Zooniverse identifiers and
.npz/.npy files; fails loudly if any is found. Writes MANIFEST.sha256 and a zip next to the folder.
Run: .venv/bin/python research_audit/scripts/a10_build_export.py
"""
from __future__ import annotations

import csv
import hashlib
import re
import shutil
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
AUD = REPO / "research_audit"
NAME = "research_audit_share_2026-12-13"
OUT = AUD / "export" / NAME

FIGS = ["fig_method_overview.png", "fig_estimate_ladder.png", "fig_confounding_aggregate.png", "fig_model_comparison.png",
        "fig_injection_recovery.png", "fig_workload.png", "fig_robustness.png", "fig_htru1_recall.png"]
NOTES = ["inventory_exp001_008.md", "inventory_exp009_011.md", "inventory_exp013_015.md", "inventory_exp012_016_017.md", "tool_audit.md"]


def section(text, start, stop):
    a = text.index(start)
    b = text.index(stop, a)
    return text[a:b].rstrip() + "\n"


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    for d in ("figures", "tables", "results", "scripts", "working_notes_redacted"):
        (OUT / d).mkdir(parents=True)
    ids = sorted({r["plot_id"] for r in csv.DictReader(open(AUD / "private/oof_rows.csv"))})
    idre = re.compile(r"(?<![\d.])(" + "|".join(ids) + r")(?![\d])")

    audit = (AUD / "RESEARCH_AUDIT.md").read_text()
    shutil.copy(AUD / "RESEARCH_AUDIT.md", OUT)
    shutil.copy(AUD / "ERRATA.md", OUT)
    banner = ("> **Provisional — not finalised.** Extracted from `RESEARCH_AUDIT.md` (2026-12-13) for review. The owner has not "
              "chosen the research questions, framing or title; do not treat these as decisions.\n\n")
    (OUT / "RESEARCH_QUESTIONS_PROVISIONAL.md").write_text(
        "# Proposed research questions, alternative directions and titles (provisional)\n\n" + banner
        + section(audit, "## 8. Potential scientific contributions", "## 11. Recommended manuscript organization"))
    (OUT / "MANUSCRIPT_RECOMMENDATIONS.md").write_text(
        "# Manuscript recommendations (provisional)\n\n" + banner
        + section(audit, "## 11. Recommended manuscript organization", "## 14. Practical tool evaluation")
        + "\n" + section(audit, "## 18. Prioritised recommendations", "## 19. Inventory of newly created files"))
    (OUT / "BIBLIOGRAPHY.md").write_text(
        "# Verified bibliography and literature notes\n\n> Copied from `working_notes/literature.md`. Every entry was checked "
        "against a publisher, ADS or arXiv record during the audit; re-check DOIs before final submission.\n\n"
        + (AUD / "working_notes/literature.md").read_text())
    for f in FIGS:
        shutil.copy(AUD / "figures" / f, OUT / "figures")
    for f in sorted((AUD / "tables").iterdir()):
        shutil.copy(f, OUT / "tables")
    for f in sorted((AUD / "results").glob("*.json")):
        shutil.copy(f, OUT / "results")
    for f in sorted((AUD / "scripts").glob("*.py")):
        shutil.copy(f, OUT / "scripts")
    redactions = 0
    for f in NOTES:
        t = (AUD / "working_notes" / f).read_text()
        t, n = idre.subn("[PSC plot ID redacted]", t)
        redactions += n
        (OUT / "working_notes_redacted" / f).write_text(
            "> Redacted copy for sharing: PSC plot IDs removed. Pulsar names (J-names) are public ATNF catalogue names.\n\n" + t)

    # ---- scan
    bad = []
    pats = {"plot_id": idre, "pfd_name": re.compile(r"\.pfd\b|_Cand_\d|ACCEL_Cand"), "zooniverse_subject": re.compile(r"subject_id", re.I)}
    for p in OUT.rglob("*"):
        if p.is_dir():
            continue
        if p.suffix in (".npz", ".npy", ".pt", ".onnx") or "private" in p.parts:
            bad.append((str(p), "forbidden file type"))
            continue
        if p.suffix == ".png":
            if p.name not in FIGS:
                bad.append((str(p), "unexpected image"))
            continue
        t = p.read_text(errors="ignore")
        if p.name == Path(__file__).name:  # the scanner's own regex definitions, not data
            t = idre.sub("", t) if idre.search(t) else ""
        for k, r in pats.items():
            n = len(r.findall(t))
            if n:
                bad.append((str(p.relative_to(OUT)), f"{k} x{n}"))
    if bad:
        raise SystemExit(f"RESTRICTED CONTENT FOUND, export not finished: {bad}")

    readme = f"""# Research audit — shareable bundle (2026-12-13)

Aggregate audit material for the HTRU1 → PSC pulsar-candidate ranking project, prepared for review by another research
assistant. **Nothing here is a finished manuscript, and the research questions are not final.**

## Start here
1. `RESEARCH_AUDIT.md` — the full audit (sections 1–20). §1 is the executive summary; §6.3 classifies every claim;
   §20 lists what was added on 2026-12-13 and the protocol verification.
2. `ERRATA.md` — inconsistencies found between records and artifacts, and the corrected conclusions.
3. `tables/T6_comparability.md` — **read before comparing any two numbers.** Each result has a protocol code
   (P1, P0, P2, P2b, P3, P3-cross, P3-strat, B, F0); numbers under different codes are not comparable.
4. `RESEARCH_QUESTIONS_PROVISIONAL.md`, `MANUSCRIPT_RECOMMENDATIONS.md`, `BIBLIOGRAPHY.md`.

## Contents
| Path | What |
|---|---|
| `figures/` | 8 preliminary figures (charts and a diagram only; no candidate images) |
| `tables/T1–T6` | Dataset characteristics, model comparison, ranking workload, injection S/N90, chronology, comparability (CSV + Markdown) |
| `tables/consolidated_results.csv` / `_annotated.csv` | 435 aggregate results with source, independence flag, protocol and comparability group |
| `results/*.json` | Aggregate outputs of audit analyses A02–A09 (`a09_verification.json`: all checks pass) |
| `scripts/` | Code that produced everything (needs the original repository, its local PSC cache and the `.venv`; see the docstrings) |
| `working_notes_redacted/` | Per-experiment inventories and the tool audit, with {redactions} PSC plot-ID occurrences removed |

## What is deliberately excluded
PSC data are used under a verbal authorization that does not permit redistribution (`DATA_USE.md` in the repository).
This bundle therefore contains **no** PSC arrays or images, plot IDs, candidate names or rows, per-candidate scores,
or raw recompute dumps. Aggregate statistics (AUCs, intervals, counts, quartiles, binned class shares) are included.
The binned period/DM distributions in `figures/fig_confounding_aggregate.png` are the most detailed item; drop it if
the owner prefers. Model checkpoints and the HTRU1 dataset are not included.

## Status of the evidence
- Every result on PSC data since EXP-009 reuses the same 2,746 rows. All audit analyses are exploratory.
- Values for the four frozen EXP-012 candidates (including the deployed model) are flagged `reused_selected`.
- No human-participant study has been run. The extension has not been evaluated with reviewers.

`MANIFEST.sha256` lists a checksum for every file. Automated scan at build time: no plot IDs, candidate file names,
Zooniverse identifiers, arrays or unexpected images found.
"""
    (OUT / "README.md").write_text(readme)
    lines = []
    for p in sorted(OUT.rglob("*")):
        if p.is_file():
            lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(OUT)}")
    (OUT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    z = AUD / "export" / f"{NAME}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                zf.write(p, Path(NAME) / p.relative_to(OUT))
    print(f"files {len(lines) + 1}, redactions {redactions}, zip {z.stat().st_size / 1e6:.1f} MB -> {z}")


if __name__ == "__main__":
    main()
