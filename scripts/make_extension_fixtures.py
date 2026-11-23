#!/usr/bin/env python3
"""Synthetic fixtures that pin the extension's JavaScript to the Python feature code.

Writes ``extension/tests/fixtures/features_v1.json``: seeded synthetic candidate
payloads (no PSC data) and the features ``src/psc_features.py`` computes for them,
plus area-resampling cases from ``src/datasets/psc_resampling.py``. The JavaScript
tests recompute everything and compare.

Arrays are rounded to 4 decimals before the features are computed, so Python and
JavaScript read exactly the same numbers. ``--check`` compares against the committed
file instead of writing it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.datasets.psc_resampling import area_resize
from src.psc_features import ALL_FEATURES, FEATURE_VERSION, candidate_features

OUTPUT = REPO_ROOT / "extension" / "tests" / "fixtures" / "features_v1.json"
SEED = 20261122


def pulse(rows: int, bins: int, rng, *, width=3, amplitude=5.0, centre=None, row_mask=None, noise=1.0):
    array = rng.normal(scale=noise, size=(rows, bins))
    centre = bins // 3 if centre is None else centre
    signal = np.zeros(bins)
    signal[[(centre + k) % bins for k in range(width)]] = amplitude
    active = np.ones(rows, dtype=bool) if row_mask is None else row_mask
    array[active] += signal
    return array


def dmc(n: int, peak: float, width: float = 0.08):
    x = np.linspace(0, 1, n)
    return 1.0 + 10.0 * np.exp(-0.5 * ((x - peak) / width) ** 2)


def cases(rng) -> list[tuple[str, dict]]:
    out = []

    def add(name, fvp, tvp, curve, bestdm=25.0, telescope="Arecibo"):
        meta = {"bestdm": bestdm, "telescope": telescope, "period": 0.5, "sigma": 12.0, "MJD": 57000.5, "lowfreq": 300.0, "highfreq": 360.0}
        out.append((name, {"meta": meta, "FvP": np.round(fvp, 4).tolist(), "TvP": np.round(tvp, 4).tolist(), "DMc": np.round(curve, 4).tolist()}))

    add("narrow_pulse_200_bins", pulse(64, 200, rng), pulse(16, 200, rng), dmc(401, 0.5))
    phase = np.linspace(0, 2 * np.pi, 50, endpoint=False)
    broad = lambda r: rng.normal(size=(r, 50)) + 3 * np.sin(phase)  # noqa: E731
    add("broad_sinusoid_50_bins", broad(128), broad(40), dmc(101, 0.0), bestdm=0.0, telescope="GBT")
    band = np.zeros(128, dtype=bool)
    band[30:40] = True
    add("narrowband_signal", pulse(128, 100, rng, row_mask=band, amplitude=12), pulse(48, 100, rng), dmc(201, 0.3))
    burst = np.zeros(48, dtype=bool)
    burst[[5, 6, 30]] = True
    add("bursty_in_time", pulse(128, 100, rng), pulse(48, 100, rng, row_mask=burst, amplitude=15), dmc(201, 0.6))
    masked = pulse(128, 50, rng, width=4)
    masked[77:102] = 0.0
    add("masked_channels_gbncc_like", masked, pulse(40, 50, rng, width=4), dmc(101, 0.45), telescope="GBT")
    add("many_subbands_24_bins", rng.normal(size=(512, 24)), rng.normal(size=(50, 24)), dmc(97, 0.5))
    add("six_subints", pulse(128, 200, rng, width=5), pulse(6, 200, rng, width=5), dmc(401, 0.5))
    add("flat_arrays", np.ones((64, 100)), np.full((12, 100), 3.0), np.full(201, 2.0))
    add("single_bin_pulse", pulse(64, 200, rng, width=1, amplitude=8), pulse(16, 200, rng, width=1, amplitude=8), dmc(401, 0.7))
    add("offset_and_scale", 1000 * pulse(64, 100, rng) - 500, 1000 * pulse(24, 100, rng) - 500, -dmc(201, 0.5) + 50)
    two = np.zeros((10, 64))
    two[2] = rng.normal(size=64)
    two[7] = rng.normal(size=64)
    add("two_nonblank_rows", two, pulse(12, 64, rng), dmc(129, 0.2))
    add("pulse_wraps_phase_edge", pulse(64, 100, rng, centre=98, width=4), pulse(30, 100, rng, centre=98, width=4), dmc(201, 0.5))
    return out


def resample_cases(rng) -> list[dict]:
    out = []
    for rows, cols, target in ((7, 13, (4, 5)), (3, 2, (8, 6)), (32, 32, (32, 32)), (128, 200, (32, 32)), (6, 200, (8, 32))):
        array = np.round(rng.normal(size=(rows, cols)), 4)
        out.append({"input": array.tolist(), "shape": list(target), "expected": area_resize(array, target).tolist()})
    return out


def build() -> dict:
    rng = np.random.default_rng(SEED)
    built = []
    for name, payload in cases(rng):
        features = candidate_features(payload)
        built.append({"name": name, "payload": payload, "expected": {k: features[k] for k in ALL_FEATURES}})
    return {
        "feature_version": FEATURE_VERSION,
        "generator": "scripts/make_extension_fixtures.py",
        "seed": SEED,
        "note": "Synthetic data only; no PSC candidate data.",
        "cases": built,
        "resample_cases": resample_cases(rng),
    }


def render(fixtures: dict) -> str:
    return json.dumps(fixtures, separators=(",", ":"), sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render(build())
    if args.check:
        same = OUTPUT.read_text() == text
        print("fixtures are up to date" if same else "fixtures differ; rerun without --check")
        return 0 if same else 1
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text)
    print(f"Wrote {OUTPUT} ({len(text) / 1e3:.0f} kB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
