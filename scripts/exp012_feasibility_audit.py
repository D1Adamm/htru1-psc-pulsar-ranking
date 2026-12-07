#!/usr/bin/env python3
"""EXP-012 known-pulsar feasibility audit (read-only; see src/exp012/feasibility.py).

Compares three eligibility policies on complete PSC Known/New Pulsars listings saved by the
owner's browser session in ``data/exp012/feasibility/listings/`` (git-ignored), one file per
survey and tab: ``{ao327,gbncc}_{known_pulsars,new_pulsars}.tsv``, and with ``--with-maybe`` also
``{ao327,gbncc}_maybe.tsv`` (crowd "Maybe" tab; outside Amendment 1's known-pulsar tabs).

It imports nothing into the pilot tracker, fetches nothing, computes no model score and writes
only aggregate counts (no plot IDs) to ``data/exp012/feasibility/audit.json``, refusing to
overwrite unless ``--out`` names a new file.

    python scripts/exp012_feasibility_audit.py [--listings DIR] [--out FILE] [--with-maybe]
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.exp012 import collection as C  # noqa: E402
from src.exp012 import feasibility as F  # noqa: E402
from src.exp012 import pilot as P  # noqa: E402

import exp012_pilot_tracker as T  # noqa: E402  (same directory)

ROOT = C.DATA_ROOT / "feasibility"
TABS = ("known_pulsars", "new_pulsars")


def load_listings(folder: Path, tabs: tuple = TABS) -> tuple[list[dict], dict]:
    """All rows, re-uploads dropped within each survey (also across the Known and New tabs)."""
    raw, stats = [], {}
    for s in C.SURVEYS:
        for tab in tabs:
            path = folder / f"{s}_{tab}.tsv"
            if not path.exists():
                stats[f"{s}/{tab}"] = {"file": "missing"}
                continue
            rows = [r | {"survey": s, "tab": tab} for r in T.parse_tab_text(path)]
            _, within = F.dedupe(rows)
            stats[f"{s}/{tab}"] = {"rows": len(rows), "reuploads_within_tab": within, "sha256": T.sha256(path)}
            raw += rows
    uniq, total = F.dedupe(raw)
    within = sum(v.get("reuploads_within_tab", 0) for v in stats.values())
    stats["reuploads_dropped"] = {"total": total, "across_tabs": total - within}
    return uniq, stats


def parsed(r: dict) -> dict:
    return C.parse_candidate({"plot_id": r["plot_id"], "survey": r["survey"], "mjd": r["mjd"], "ra": r["ra"], "dec": r["dec"],
                              "period_ms": r["period_ms"], "dm": r["dm"], "psc_count": r.get("psc_count") or "0"})


def match_all(cands: list[dict]) -> list[dict]:
    if T.sha256(T.CATALOGUE) != T.CATALOGUE_SHA256:
        raise SystemExit("ATNF catalogue differs from the pinned psrcat v2.9.0")
    bsi = T.load_script("build_source_identity")
    cat = bsi.parse_catalogue(T.CATALOGUE.read_text())
    return bsi.match_rows([{k: c[k] for k in ("ra_deg", "dec_deg", "dm", "period_ms")} for c in cands], cat)


def pilot_state() -> tuple[set[str], set[str], list[dict]]:
    """Sources and plots in the EXP-012P pilot, and its selected RFI/noise rows (as prior rows)."""
    root = T.DEFAULT_ROOT
    rows_csv = root / "rows.csv"
    if not rows_csv.exists():
        return set(), set(), []
    rows = T.read_csv(rows_csv)
    sel = [r for r in rows if r["selected"] == "True"]
    sources = {r["jname"] for r in sel if r["tab"] in TABS and r["jname"]}
    imported = {r["plot_id"]: r for imp in T.load_imports(root) for r in imp["rows"]}
    prior = []
    for r in sel:
        if r["tab"] in TABS:
            continue
        src = imported[r["plot_id"]]
        c = parsed(src | {"survey": r["survey"]})
        prior.append({"survey": c["survey"], "night": c["night"], "ra_deg": c["ra_deg"], "dec_deg": c["dec_deg"]})
    return sources, {r["plot_id"] for r in rows}, prior


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--listings", type=Path, default=ROOT / "listings")
    p.add_argument("--out", type=Path, default=ROOT / "audit.json")
    p.add_argument("--with-maybe", action="store_true", help="also read {survey}_maybe.tsv (Maybe tab); report separately")
    args = p.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} exists; refusing to overwrite (pass a new --out)")

    listing, listing_stats = load_listings(args.listings, TABS + (("maybe",) if args.with_maybe else ()))
    cands = [parsed(r) | {"tab": r["tab"]} for r in listing]

    existing = C.existing_rows(REPO_ROOT)
    excl = T.exclusions()
    ex_c = [C.parse_candidate({**r, "psc_count": "0"}) for r in existing if r.get("ra") and r.get("mjd") and r.get("period_ms") and r.get("dm")]
    prior_pulsars = set()
    for m in match_all(ex_c):
        if F.accepted(m):
            prior_pulsars |= F.names_of(m)
    pilot_sources, pilot_plots, pilot_prior = pilot_state()
    prior = [{"survey": c["survey"], "night": c["night"], "ra_deg": c["ra_deg"], "dec_deg": c["dec_deg"]} for c in ex_c if c["survey"]] + pilot_prior

    matches = match_all(cands) if cands else []
    result = {
        "inputs": {"listings": listing_stats, "prior_rows": len(prior), "prior_rows_from_pilot": len(pilot_prior), "prior_pulsars_listed": len(prior_pulsars),
                   "used_pulsars_identity": len(excl["used_pulsars"]), "pilot_sources": len(pilot_sources), "exclusions_sha256": C.exclusions_sha256(excl),
                   "beam_fwhm_deg": F.BEAM_FWHM_DEG, "catalogue": "psrcat v2.9.0 (pinned)"},
        "scales": {},
    }
    for scale in (1.0, 0.5, 2.0):
        flagged = F.flag_rows(cands, matches, prior, excl, prior_pulsars, pilot_sources, pilot_plots, fwhm_scale=scale)
        block = {"funnel": F.rejection_funnel(flagged)}
        for pol in F.POLICIES:
            block[pol] = F.summarise(flagged, pol, exclude_pilot_sources=False)
            block[pol + "_excluding_pilot_sources"] = F.summarise(flagged, pol, exclude_pilot_sources=True)
        if scale == 1.0:
            acc = [r for r in flagged if r["accepted"]]
            block["accepted_detections"] = dict(collections.Counter(r["survey"] for r in acc))
            block["accepted_sources_any_status"] = {s: len({r["jname"] for r in acc if r["survey"] == s}) for s in C.SURVEYS}
        result["scales"][str(scale)] = block

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "x") as f:
        json.dump(result, f, indent=2, sort_keys=True)
    one = result["scales"]["1.0"]
    for pol in F.POLICIES:
        print(pol, {s: (one[pol][s]["sources"], one[pol + "_excluding_pilot_sources"][s]["sources"]) for s in C.SURVEYS}, "(sources, excluding pilot)")
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
