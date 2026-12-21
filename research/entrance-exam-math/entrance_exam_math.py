#!/usr/bin/env python3
"""Check known-answer entrance-exam math problems with existing fleet APIs.

Aoi owns the problem list, the known answers, and this --check.
Trigonometry uses Aoi triglib. Counted probability uses SakAnalytics.
Numerical roots, derivatives and definite integrals use SciSeqInfSuites
calculus and math_primitives when --ssis points at a checkout.
Exact integer and Fraction arithmetic stays in this check.

The method is whatever existing API reaches the known answer. A second
existing route is printed when one is available. This does not parse exam
prose, write a proof, or add a computer-algebra system.
"""

from __future__ import annotations

import argparse
import math
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAKA = ROOT / "sakanalytics"
for path in (ROOT, SAKA):
    text = str(path)
    if text not in sys.path:
        sys.path.insert(0, text)

from sakalib.metrics import observed_proportion  # noqa: E402
from triglib import angle_to_trig, nfold, trig_to_angle  # noqa: E402

# Preferred sibling revision checked by the real cross-check: C004 SSIS pin.
SSIS_SHA = "1714a408b9a6a99ac7d506a360f91cb7ba33f525"
SSIS_MODULES = ("calculus", "math_primitives")
REL_LIMIT = 1e-9
DISK_LIMIT = 1e-12


def identity_error(left: float, right: float) -> float:
    first = _finite(left, "left")
    second = _finite(right, "right")
    delta = abs(first - second)
    scale = max(abs(first), abs(second))
    if scale == 0.0:
        return 0.0
    return delta / scale


def _finite(value, name: str) -> float:
    if type(value) is bool or type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite real number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite real number")
    return number


def _max_error(pairs: list[tuple[float, float]]) -> float:
    return max(identity_error(left, right) for left, right in pairs)


def local_row() -> dict[str, float]:
    acute = trig_to_angle(cos=0.8, sin=0.6)
    recovered = angle_to_trig(theta=acute["theta"])
    tangent = recovered["sin"] / recovered["cos"]

    term = 3 + 9 * 2
    total = 10 * (3 + term) // 2

    hits = sum(1 for first in range(1, 7) for second in range(1, 7) if first + second == 7)
    proportion = observed_proportion(hits, 36, 36)
    exact_rate = Fraction(hits, 36)

    modulus = math.hypot(1.0, math.sqrt(3.0))
    argument = trig_to_angle(cos=1.0, sin=math.sqrt(3.0))["theta"]

    length = math.hypot(3.0, 4.0)
    dot = 1.0 * 3.0 + 2.0 * (-1.0)

    geometric = sum((Fraction(1, 2**k) for k in range(10)), Fraction(0))

    doubled = nfold(theta=math.pi / 6, n=2)

    return {
        "trig_error": _max_error([
            (recovered["cos"], 0.8),
            (recovered["sin"], 0.6),
            (tangent, 0.75),
        ]),
        "sequence_error": _max_error([(float(term), 21.0), (float(total), 120.0)]),
        "probability_error": _max_error([
            (float(proportion["rate"]), 1.0 / 6.0),
            (float(exact_rate), 1.0 / 6.0),
        ]),
        "complex_error": _max_error([(modulus, 2.0), (argument, math.pi / 3.0)]),
        "vector_error": _max_error([(length, 5.0), (dot, 1.0)]),
        "series_error": identity_error(float(geometric), float(Fraction(1023, 512))),
        "double_angle_error": _max_error([
            (doubled["sin"], math.sqrt(3.0) / 2.0),
            (doubled["cos"], 0.5),
        ]),
    }


def load_ssis(root: Path):
    package = root / "ssislib"
    missing = [name for name in SSIS_MODULES if not (package / f"{name}.py").is_file()]
    if missing:
        return None, "missing " + ", ".join(missing)
    text = str(root)
    if text not in sys.path:
        sys.path.insert(0, text)
    from ssislib import calculus, math_primitives

    return {"calculus": calculus, "math_primitives": math_primitives}, None


def ssis_row(modules) -> dict[str, float]:
    calculus = modules["calculus"]
    primitives = modules["math_primitives"]

    small, large = primitives.quadratic_positive_roots(5.0, 6.0)
    bisect_small = primitives.bisect_root(lambda x: x * x - 5.0 * x + 6.0, 1.0, 2.5, increasing=False)
    bisect_large = primitives.bisect_root(lambda x: x * x - 5.0 * x + 6.0, 2.5, 4.0)

    sine_integral = calculus.integrate_simpson(math.sin, 0.0, math.pi, steps=400)
    cube_slope = calculus.derivative(lambda x: x**3, 2.0)

    def slope(x: float) -> float:
        return calculus.derivative(lambda t: t**3 - 3.0 * t, x)

    left = primitives.bisect_root(slope, -2.0, 0.0, increasing=False)
    right = primitives.bisect_root(slope, 0.0, 2.0)
    left_value = left**3 - 3.0 * left
    right_value = right**3 - 3.0 * right

    disk = 2.0 * calculus.integrate_simpson(lambda theta: math.sin(theta) ** 2, 0.0, math.pi, steps=400)
    log_root = primitives.bisect_root(lambda x: 2.0**x - 8.0, 0.0, 5.0)
    arctan = calculus.integrate_simpson(lambda x: 1.0 / (1.0 + x * x), 0.0, 1.0, steps=400)

    def cubic(x: float) -> float:
        return (x - 1.0) * (x - 2.0) * (x - 3.0)

    roots = (
        primitives.bisect_root(cubic, 0.5, 1.5),
        primitives.bisect_root(cubic, 1.5, 2.5, increasing=False),
        primitives.bisect_root(cubic, 2.5, 3.5),
    )

    return {
        "quadratic_error": _max_error([
            (small, 2.0),
            (large, 3.0),
            (bisect_small, 2.0),
            (bisect_large, 3.0),
        ]),
        "sine_integral_error": identity_error(sine_integral, 2.0),
        "derivative_error": identity_error(cube_slope, 12.0),
        "extremum_error": _max_error([
            (left, -1.0),
            (left_value, 2.0),
            (right, 1.0),
            (right_value, -2.0),
        ]),
        "disk_error": identity_error(disk, math.pi),
        "exponential_error": identity_error(log_root, 3.0),
        "arctan_error": identity_error(arctan, math.pi / 4.0),
        "cubic_error": _max_error([(roots[0], 1.0), (roots[1], 2.0), (roots[2], 3.0)]),
    }


LOCAL_CHECKS = (
    ("EM1", "trig_error", REL_LIMIT),
    ("EM2", "sequence_error", 0.0),
    ("EM3", "probability_error", REL_LIMIT),
    ("EM4", "complex_error", REL_LIMIT),
    ("EM5", "vector_error", REL_LIMIT),
    ("EM6", "series_error", REL_LIMIT),
    ("EM7", "double_angle_error", REL_LIMIT),
)
SSIS_CHECKS = (
    ("EM8", "quadratic_error", REL_LIMIT),
    ("EM9", "sine_integral_error", REL_LIMIT),
    ("EM10", "derivative_error", REL_LIMIT),
    ("EM11", "extremum_error", REL_LIMIT),
    ("EM12", "disk_error", DISK_LIMIT),
    ("EM13", "exponential_error", REL_LIMIT),
    ("EM14", "arctan_error", REL_LIMIT),
    ("EM15", "cubic_error", REL_LIMIT),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any solved problem misses its known answer")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=f"SciSeqInfSuites root with calculus and math_primitives (optional; preferred SHA {SSIS_SHA[:8]})",
    )
    args = parser.parse_args(argv)

    row = local_row()
    checks = list(LOCAL_CHECKS)
    if args.ssis is None:
        print("skip SSIS problems EM8-EM15: pass --ssis to solve the numerical calculus set")
    else:
        modules, reason = load_ssis(args.ssis)
        if reason:
            print(f"skip/partial SSIS: {reason}")
            if args.check:
                print("failed: SSIS checkout incomplete", file=sys.stderr)
                return 1
        else:
            row.update(ssis_row(modules))
            checks.extend(SSIS_CHECKS)

    failed = []
    for pid, column, limit in checks:
        value = row[column]
        ok = math.isfinite(value) and value <= limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
