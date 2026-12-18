#!/usr/bin/env python3
"""Judge residue-theorem identity checks (stdlib; transferred from FFSS).

Canonical math owner is Aoi. FFSS may keep still projections only.
"""

from __future__ import annotations

import argparse
import cmath
import math
import sys
from pathlib import Path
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



def pole_integral(poles, residues, *, integrate_simpson, radius=1.0, panels=512):
    """Integrate known simple poles numerically, grading around each pole angle.

    Return the integral and full complex integrand evaluation count. The
    fixed budget is per angular panel; it does not certify an error target.
    """
    poles, residues = tuple(poles), tuple(residues)
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("radius must be finite and positive")
    if not poles or len(poles) != len(residues) or len(poles) > 32:
        raise ValueError("expected 1 through 32 matched poles and residues")
    if type(panels) is not int or panels < 8 or panels > 4096 or panels % 4:
        raise ValueError("panels must be a multiple of four from 8 to 4096")

    terms, gaps = [], {}
    for pole, residue in zip(poles, residues, strict=True):
        modulus = abs(pole)
        if not math.isfinite(modulus) or modulus >= radius or not cmath.isfinite(residue):
            raise ValueError("finite residues and strictly interior finite poles required")
        gap = (radius - modulus) / radius
        angle = cmath.phase(pole)
        if angle == math.pi:
            angle = -math.pi
        terms.append((angle, modulus / radius, gap, residue))
        gaps[angle] = min(gap, gaps.get(angle, gap))

    angles = sorted(gaps)
    evaluations = 0
    result = 0j
    for i, angle in enumerate(angles):
        previous = angles[i - 1] if i else angles[-1] - TWO_PI
        following = angles[i + 1] if i + 1 < len(angles) else angles[0] + TWO_PI
        gap = gaps[angle]
        lo = math.asinh((previous - angle) / (2 * gap))
        hi = math.asinh((following - angle) / (2 * gap))
        if lo == hi:
            continue
        step = (hi - lo) / panels
        values = {}

        def sample(u):
            # Map the provider's dyadic grids onto one common integer index.
            index = round((u - lo) / step)
            if index not in values:
                v = lo + index * step
                offset = gap * math.sinh(v)
                total = 0j
                for pole_angle, q, pole_gap, residue in terms:
                    delta = math.remainder(angle - pole_angle, TWO_PI) + offset
                    denominator = complex(
                        pole_gap + 2 * q * math.sin(delta / 2)**2,
                        q * math.sin(delta),
                    )
                    total += 1j * residue / denominator
                values[index] = total * (gap * math.cosh(v))
            return values[index]

        def simpson(n):
            real = integrate_simpson(lambda u: sample(u).real, lo, hi, steps=n)
            imag = integrate_simpson(lambda u: sample(u).imag, lo, hi, steps=n)
            return complex(real, imag)

        coarse, fine = simpson(panels // 2), simpson(panels)
        result += fine + (fine - coarse) / 15
        evaluations += len(values)
    return result, evaluations


def near_contour_rows(integrate_simpson):
    """Report actual calls and errors; the residue identity is only the oracle."""
    from time import perf_counter

    cases = (
        ("center", (0j,), (1,)),
        ("interior", (0.9,), (1,)),
        ("near", (0.99,), (1,)),
        ("nearer", (0.999,), (1,)),
        ("boundary_rotated", (cmath.rect(0.9999, 1.73),), (1,)),
        ("signed_pair", (cmath.rect(0.9999, 1.73), cmath.rect(0.9999, 1.7302)), (1, -1)),
        ("mixed", (cmath.rect(0.9999, 1.73), cmath.rect(0.999, -2.1), cmath.rect(0.8, .34)), (1, -.75, .25)),
    )
    for label, poles, residues in cases:
        target = TWO_PI * 1j * sum(residues)

        def integrand(z):
            return sum(r / (z - p) for p, r in zip(poles, residues, strict=True))

        start = perf_counter()
        baseline = contour_integral(integrand, samples=4096)
        midpoint_time = perf_counter() - start
        start = perf_counter()
        value, calls = pole_integral(poles, residues, integrate_simpson=integrate_simpson)
        yield (
            label, abs(baseline - target), midpoint_time, abs(value - target),
            calls, perf_counter() - start,
        )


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
    parser.add_argument("--ssis", type=Path, help="SSIS checkout for near-contour comparison")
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
    if args.ssis is not None:
        sys.path.insert(0, str(args.ssis.resolve(strict=True)))
        from ssislib.calculus import integrate_simpson

        for label, midpoint, midpoint_time, error, calls, elapsed in near_contour_rows(integrate_simpson):
            print(
                f"{label}: midpoint error={midpoint:.3e} calls=4096 time={midpoint_time:.6f}s; "
                f"graded error={error:.3e} calls={calls} time={elapsed:.6f}s"
            )
            if not error < 1e-8:
                failed.append(label)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
