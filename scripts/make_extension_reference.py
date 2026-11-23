#!/usr/bin/env python3
"""Build the extension's training-reference file from aggregate, already-committed results.

Writes ``extension/src/core/reference_v1.json``:

- feature medians by survey and class (EXP-011 ``report.json``)
- array shapes seen in training (EXP-010 ``report.json`` geometry table)
- pulsar period range per survey (manifest)
- telescope and observing band per survey (cached JSON ``meta``: min/max only)

These are summary statistics with no plot IDs and no arrays. The panel uses them to
put a candidate's indicators next to training typical values, and to warn when a
candidate is unlike anything in training.

``--check`` compares against the committed file instead of writing it.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
EXP011_REPORT = REPO_ROOT / "outputs" / "exp011" / "main" / "report.json"
EXP010_REPORT = REPO_ROOT / "outputs" / "exp010" / "parts_ab" / "report.json"
MANIFEST = REPO_ROOT / "data" / "psc" / "psc_eval_multisurvey.csv"
CACHE = REPO_ROOT / "data" / "psc" / "raw"
OUTPUT = REPO_ROOT / "extension" / "src" / "core" / "reference_v1.json"
SURVEYS = ("ao327", "gbncc")


def build(cache_dir: Path = CACHE) -> dict:
    exp011 = json.loads(EXP011_REPORT.read_text())
    exp010 = json.loads(EXP010_REPORT.read_text())
    with open(MANIFEST, newline="") as f:
        rows = list(csv.DictReader(f))

    medians: dict = {s: {} for s in SURVEYS}
    for entry in exp011["feature_summary"]:
        values = {k: round(v, 4) for k, v in entry.items() if k not in ("survey", "category", "rows")}
        medians[entry["survey"]][entry["category"]] = {"rows": entry["rows"], **values}

    surveys = {}
    for survey in SURVEYS:
        selected = [r for r in rows if r["survey"] == survey]
        pulsar_periods = [float(r["period_ms"]) for r in selected if r["source_category"] == "known_pulsar"]
        telescopes, low, high = set(), [], []
        for r in selected:
            meta = json.loads((cache_dir / f"{r['plot_id']}.json").read_text())["meta"]
            telescopes.add(meta["telescope"])
            low.append(float(meta["lowfreq"]))
            high.append(float(meta["highfreq"]))
        surveys[survey] = {
            "telescopes": sorted(telescopes),
            "frequency_mhz": [round(min(low), 1), round(max(high), 1)],
            "pulsar_period_ms": [round(min(pulsar_periods), 1), round(max(pulsar_periods), 1)],
            "rows": len(selected),
        }

    shapes = sorted({tuple(entry["key"]) for entry in exp010["part_a"]["geometry_table"]})
    return {
        "reference_version": "v1",
        "feature_version": exp011["feature_version"],
        "sources": [
            "outputs/exp011/main/report.json (feature_summary)",
            "outputs/exp010/parts_ab/report.json (geometry_table)",
            "data/psc/psc_eval_multisurvey.csv (pulsar periods)",
            "cached PSC JSON meta (telescope, band min/max only)",
        ],
        "surveys": surveys,
        "shapes_seen": [list(s) for s in shapes],
        "feature_medians": medians,
    }


def render(reference: dict) -> str:
    return json.dumps(reference, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render(build())
    if args.check:
        same = OUTPUT.read_text() == text
        print("reference is up to date" if same else "reference differs; rerun without --check")
        return 0 if same else 1
    OUTPUT.write_text(text)
    print(f"Wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
