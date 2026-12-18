#!/usr/bin/env python3
"""Judge residue-theorem identity checks (stdlib; transferred from FFSS).

Canonical math owner is Aoi. FFSS may keep still projections only.
"""

from __future__ import annotations

import argparse
import cmath
import math
import sys
from typing import Callable

TWO_PI = 2.0 * math.pi
DEFAULT_POLES = (0.25 + 0.0j, -0.3 + 0.2j, 0.1 - 0.35j)
DEFAULT_RESIDUES = (1.0, 1.0, 2.0)


def contour_integral(
    f: Callable[[complex], complex],
    *,
    radius: float = 1.0,
    samples: int = 256,
) -> complex:
    """Angular midpoint rule for ∮ f(z) dz on a positively oriented circle."""
    if samples < 8:
        raise ValueError("samples must be >= 8")
    dtheta = TWO_PI / samples
    total = 0j
    for k in range(samples):
        theta = TWO_PI * (k + 0.5) / samples
        z = radius * cmath.exp(1j * theta)
        dz_dtheta = 1j * z
        total += f(z) * dz_dtheta * dtheta
    return total


def unit_row(*, samples: int = 512) -> dict[str, float]:
    holom = contour_integral(lambda z: z * z, samples=samples)
    one_over_z = contour_integral(lambda z: 1.0 / z, samples=samples)
    poles = DEFAULT_POLES
    residues = DEFAULT_RESIDUES

    def multi(z: complex) -> complex:
        return sum(res / (z - pole) for pole, res in zip(poles, residues, strict=True))

    multi_int = contour_integral(multi, samples=samples)
    expected = 2j * math.pi * sum(residues)
    laurent: dict[str, float] = {}
    for power in (-2, -1, 0, 1):
        integral = contour_integral(lambda z, p=power: z**p, samples=samples)
        target = 2j * math.pi if power == -1 else 0j
        laurent[f"n={power}"] = abs(integral - target)
    return {
        "holomorphic_integral_abs": abs(holom),
        "one_over_z_error": abs(one_over_z - 2j * math.pi),
        "residue_theorem_error": abs(multi_int - expected),
        "max_laurent_non_residue_error": max(
            laurent[k] for k in laurent if k != "n=-1"
        ),
        "laurent_residue_error": laurent["n=-1"],
    }


CHECKS = (
    ("R1", "holomorphic_integral_abs", 1e-9),
    ("R2", "one_over_z_error", 1e-9),
    ("R3", "residue_theorem_error", 1e-8),
    ("R4a", "max_laurent_non_residue_error", 1e-9),
    ("R4b", "laurent_residue_error", 1e-9),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--samples", type=int, default=512)
    args = parser.parse_args(argv)
    row = unit_row(samples=args.samples)
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = value < limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
