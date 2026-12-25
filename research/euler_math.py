#!/usr/bin/env python3
"""Judge pre-registered Euler-formula math propositions (stdlib only).

No SSIS. No FFSS. Pure complex-exponential identities from the unit circle /
helix shadow story.
"""

from __future__ import annotations

import argparse
import cmath
import math
import sys


def unit_row(*, samples: int = 64) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    projection_error = 0.0
    modulus_error = 0.0
    helix_shadow_error = 0.0
    for k in range(n + 1):
        theta = 2.0 * math.pi * k / n
        z = cmath.exp(1j * theta)
        re = z.real
        im = z.imag
        projection_error = max(
            projection_error,
            abs(re - math.cos(theta)),
            abs(im - math.sin(theta)),
        )
        modulus_error = max(modulus_error, abs(abs(z) - 1.0))
        # Helix embedding: (θ, Re, Im). Shadows onto (θ, Re) and (θ, Im).
        helix = (theta, re, im)
        helix_shadow_error = max(
            helix_shadow_error,
            abs(helix[1] - math.cos(theta)),
            abs(helix[2] - math.sin(theta)),
        )

    half = cmath.exp(1j * math.pi)
    full = cmath.exp(1j * 2.0 * math.pi)
    return {
        "projection_error": projection_error,
        "modulus_error": modulus_error,
        "half_turn_error": abs(half - (-1.0 + 0.0j)),
        "full_turn_error": abs(full - (1.0 + 0.0j)),
        "helix_shadow_error": helix_shadow_error,
    }


CHECKS = (
    ("E1", "projection_error", 1e-12),
    ("E2", "modulus_error", 1e-12),
    ("E3", "half_turn_error", 1e-12),
    ("E4", "full_turn_error", 1e-12),
    ("E5", "helix_shadow_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--samples", type=int, default=64)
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
