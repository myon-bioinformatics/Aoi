#!/usr/bin/env python3
"""Check known-answer math problems with existing fleet APIs.

Aoi owns the problem list, the known answers, and this --check.
The approach is not limited to a school range. Use whatever existing
math reaches the known answer: trigonometry, linear algebra, limits,
Gamma, residues, derivatives, integrals, and ODEs.

Trigonometry uses Aoi triglib. Counted probability uses SakAnalytics.
Linear systems use PythDRagoras lstsq. Residues use the Aoi contour
integral. Numerical calculus and ODEs use SciSeqInfSuites when --ssis
points at a checkout. This does not parse exam prose or add a
computer-algebra system.
"""

from __future__ import annotations

import argparse
import cmath
import importlib.util
import math
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT, ROOT / "sakanalytics", ROOT / "pythdragoras"):
    text = str(path)
    if text not in sys.path:
        sys.path.insert(0, text)

from pythdragoras import lstsq  # noqa: E402
from sakalib.metrics import observed_proportion  # noqa: E402
from triglib import angle_to_trig, nfold, trig_to_angle  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import condition_check  # noqa: E402
import imperial_years  # noqa: E402

_RESIDUE = importlib.util.spec_from_file_location(
    "residue_math",
    ROOT / "research/residue-theorem/residue_math.py",
)
residue_math = importlib.util.module_from_spec(_RESIDUE)
_RESIDUE.loader.exec_module(residue_math)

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


def _poly_remainder(dividend: list[int], divisor: list[int]) -> list[int]:
    work = dividend[:]
    while len(work) >= len(divisor) and any(work):
        while work and work[-1] == 0:
            work.pop()
        if len(work) < len(divisor):
            break
        factor = work[-1] // divisor[-1]
        shift = len(work) - len(divisor)
        for index, coeff in enumerate(divisor):
            work[shift + index] -= factor * coeff
    while work and work[-1] == 0:
        work.pop()
    return work or [0]


def _cube_colorings(colors: int) -> int:
    """Count valid cube colorings by opposite pairs.

    Faces that share an edge must differ. Opposite faces share no edge, so
    each opposite pair is one monochrome slot or two ordered colors. Branch
    on how many of the three opposite pairs are dichromatic. The 4^6
    enumeration is only a cross-check for four colors.
    """
    total = 0
    for dichromatic in range(4):
        slots = 3 + dichromatic
        total += math.comb(3, dichromatic) * _falling(colors, slots)
    return total


def _cube_colorings_enumerated(colors: int) -> int:
    opposite = {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4}
    total = 0
    for mask in range(colors**6):
        faces = []
        value = mask
        for _ in range(6):
            faces.append(value % colors)
            value //= colors
        if all(
            opposite[left] == right or faces[left] != faces[right]
            for left in range(6)
            for right in range(left + 1, 6)
        ):
            total += 1
    return total


def _falling(n: int, k: int) -> int:
    value = 1
    for offset in range(k):
        value *= n - offset
    return value


def cube_face_graph(onto_root: Path):
    text = str(onto_root)
    if text not in sys.path:
        sys.path.insert(0, text)
    from onto import Graph

    faces = ("U", "D", "N", "S", "E", "W")
    opposite = {("U", "D"), ("N", "S"), ("E", "W")}
    graph = Graph()
    for face in faces:
        graph.add(face, "Face")
    for index, left in enumerate(faces):
        for right in faces[index + 1:]:
            if (left, right) not in opposite and (right, left) not in opposite:
                graph.link(left, "share", right)
    return graph


def onto_coloring_count(onto_root: Path, colors: int) -> int:
    text = str(onto_root)
    if text not in sys.path:
        sys.path.insert(0, text)
    from ontolib.graph_algorithms import proper_coloring_count

    return proper_coloring_count(cube_face_graph(onto_root), colors)


def imperial_local_row(onto_root: Path | None = None) -> dict[str, float]:
    tan_eighth = math.tan(math.pi / 8.0)
    remainder = _poly_remainder([-1] + [0] * 2022 + [1], [1, 1, 1, 1, 1])
    colorings = _cube_colorings(4)
    if colorings != _cube_colorings_enumerated(4):
        raise ValueError("opposite-pair count disagrees with the four-color enumeration")
    if onto_root is not None:
        generic = onto_coloring_count(onto_root, 4)
        if generic != colorings:
            raise ValueError("ONTO proper coloring count disagrees with the cube count")
        colorings = generic
    probability = Fraction(colorings, 4**6)

    def p_n(n: int) -> float:
        favorable = _falling(n, 3) + 3 * _falling(n, 4) + 3 * _falling(n, 5) + _falling(n, 6)
        return favorable / n**6

    return {
        "tokyo_2024_tan_error": identity_error(tan_eighth, math.sqrt(2.0) - 1.0),
        "kyoto_2023_remainder_error": 0.0 if remainder == [-1, 0, 0, 1] else 1.0,
        "kyoto_2024_probability_error": identity_error(float(probability), 3.0 / 128.0),
        "kyoto_2024_limit_error": abs(p_n(20000) - 1.0),
    }


def imperial_ssis_row(modules) -> dict[str, float]:
    calculus = modules["calculus"]

    def piece(k: int) -> float:
        return calculus.integrate_simpson(
            lambda t: abs(math.sin(t)) / (2.0 * math.sqrt(t)),
            k * math.pi,
            (k + 1) * math.pi,
            steps=400,
        )

    inequality_error = 0.0
    for k in (1, 2, 5, 10):
        value = piece(k)
        lower = 1.0 / math.sqrt((k + 1) * math.pi)
        upper = 1.0 / math.sqrt(k * math.pi)
        if not (lower <= value <= upper):
            inequality_error = 1.0

    n = 80
    partial = sum(piece(k) for k in range(n, 2 * n)) / math.sqrt(n)
    limit = 2.0 * (math.sqrt(2.0) - 1.0) / math.sqrt(math.pi)

    def tokyo_f(x: float) -> float:
        return calculus.integrate_simpson(lambda t: abs(t - x) / (1.0 + t * t), 0.0, 1.0, steps=2000)

    minimum = tokyo_f(math.sqrt(2.0) - 1.0)
    maximum = tokyo_f(1.0)

    def section(x: float) -> float:
        if x <= 1.0 / 3.0:
            return math.pi * (2.0 * x - 4.0 * x * x)
        return 0.5 * math.pi * (1.0 - x) ** 2

    volume = calculus.integrate_simpson(section, 0.0, 1.0, steps=2000)
    kyoto_integral = calculus.integrate_simpson(
        lambda x: math.sqrt(x) * math.log(x * x),
        1.0,
        4.0,
        steps=2000,
    )
    kyoto_known = 64.0 / 3.0 * math.log(2.0) - 56.0 / 9.0

    return {
        "tokyo_2023_bound_error": inequality_error,
        "tokyo_2023_limit_error": identity_error(partial, limit),
        "tokyo_2024_extremum_error": _max_error([
            (minimum, math.log((1.0 + math.sqrt(2.0)) / 2.0)),
            (maximum, math.pi / 4.0 - 0.5 * math.log(2.0)),
        ]),
        "tokyo_2024_volume_error": identity_error(volume, math.pi / 9.0),
        "kyoto_2023_integral_error": identity_error(kyoto_integral, kyoto_known),
    }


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
    limit = math.sin(1e-8) / 1e-8
    system = lstsq([[1.0, 1.0], [1.0, -1.0]], [3.0, 1.0])
    residue = residue_math.contour_integral(lambda z: 1 / z, samples=512) / (2j * math.pi)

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
        "limit_error": identity_error(limit, 1.0),
        "gamma_error": _max_error([
            (math.gamma(0.5), math.sqrt(math.pi)),
            (math.gamma(5.0), 24.0),
        ]),
        "linear_error": _max_error([(system[0], 2.0), (system[1], 1.0)]),
        "residue_error": abs(residue - 1.0),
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
    sine_antiderivative = -math.cos(math.pi) - (-math.cos(0.0))
    cube_slope = calculus.derivative(lambda x: x**3, 2.0)
    cube_second = calculus.second_derivative(lambda x: x**3, 2.0)

    def slope(x: float) -> float:
        return calculus.derivative(lambda t: t**3 - 3.0 * t, x)

    left = primitives.bisect_root(slope, -2.0, 0.0, increasing=False)
    right = primitives.bisect_root(slope, 0.0, 2.0)
    left_value = left**3 - 3.0 * left
    right_value = right**3 - 3.0 * right
    left_second = calculus.second_derivative(lambda t: t**3 - 3.0 * t, left)
    right_second = calculus.second_derivative(lambda t: t**3 - 3.0 * t, right)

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
    ode = calculus.solve_ode_rk4(lambda _t, state: [state[0]], 0.0, [1.0], 1.0, steps=800)

    return {
        "quadratic_error": _max_error([
            (small, 2.0),
            (large, 3.0),
            (bisect_small, 2.0),
            (bisect_large, 3.0),
        ]),
        "sine_integral_error": _max_error([
            (sine_integral, 2.0),
            (sine_antiderivative, 2.0),
        ]),
        "derivative_error": _max_error([
            (cube_slope, 12.0),
            (cube_second, 12.0),
        ]),
        "extremum_error": max(
            _max_error([
                (left, -1.0),
                (left_value, 2.0),
                (right, 1.0),
                (right_value, -2.0),
            ]),
            0.0 if left_second < 0.0 and right_second > 0.0 else 1.0,
        ),
        "disk_error": identity_error(disk, math.pi),
        "exponential_error": identity_error(log_root, 3.0),
        "arctan_error": identity_error(arctan, math.pi / 4.0),
        "cubic_error": _max_error([(roots[0], 1.0), (roots[1], 2.0), (roots[2], 3.0)]),
        "ode_error": identity_error(ode["y"][-1][0], math.e),
    }


LOCAL_CHECKS = (
    ("EM1", "trig_error", REL_LIMIT),
    ("EM2", "sequence_error", 0.0),
    ("EM3", "probability_error", REL_LIMIT),
    ("EM4", "complex_error", REL_LIMIT),
    ("EM5", "vector_error", REL_LIMIT),
    ("EM6", "series_error", REL_LIMIT),
    ("EM7", "double_angle_error", REL_LIMIT),
    ("EM16", "limit_error", REL_LIMIT),
    ("EM17", "gamma_error", REL_LIMIT),
    ("EM18", "linear_error", REL_LIMIT),
    ("EM19", "residue_error", REL_LIMIT),
    ("UT24Q2b", "tokyo_2024_tan_error", REL_LIMIT),
    ("KU23Q1b", "kyoto_2023_remainder_error", 0.0),
    ("KU24Q1a", "kyoto_2024_probability_error", REL_LIMIT),
    ("KU24Q1b", "kyoto_2024_limit_error", 1e-3),
)
SSIS_CHECKS = (
    ("EM8", "quadratic_error", REL_LIMIT),
    ("EM9", "sine_integral_error", REL_LIMIT),
    ("EM10", "derivative_error", 1e-7),
    ("EM11", "extremum_error", REL_LIMIT),
    ("EM12", "disk_error", DISK_LIMIT),
    ("EM13", "exponential_error", REL_LIMIT),
    ("EM14", "arctan_error", REL_LIMIT),
    ("EM15", "cubic_error", REL_LIMIT),
    ("EM20", "ode_error", REL_LIMIT),
    ("UT23Q1a", "tokyo_2023_bound_error", 0.0),
    ("UT23Q1b", "tokyo_2023_limit_error", 1e-4),
    ("UT24Q2c", "tokyo_2024_extremum_error", 1e-6),
    ("UT24Q5", "tokyo_2024_volume_error", 1e-6),
    ("KU23Q1a", "kyoto_2023_integral_error", 1e-6),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any solved problem misses its known answer")
    parser.add_argument("-if", "--if", dest="if_pair", nargs=2, metavar=("PREMISE", "CONCLUSION"),
                        help="hold when PREMISE implies CONCLUSION on every --for assignment")
    parser.add_argument("-iff", "--iff", dest="iff_pair", nargs=2, metavar=("LEFT", "RIGHT"),
                        help="hold when LEFT equals RIGHT on every --for assignment")
    parser.add_argument("--for", dest="ranges", action="append", default=[], metavar="NAME=START..STOP",
                        help="integer range for -if or -iff; repeat for a product")
    parser.add_argument("--contra", metavar="PREMISE",
                        help="hold when PREMISE has no witness on the --for ranges")
    parser.add_argument("--induct", metavar="NAME",
                        help="induction variable; needs --claim, --from, and --to")
    parser.add_argument("--claim", help="boolean claim checked at the base and at each induction step")
    parser.add_argument("--from", dest="induct_from", type=int, help="induction base index")
    parser.add_argument("--to", dest="induct_to", type=int, help="last induction index")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=f"SciSeqInfSuites root with calculus and math_primitives (optional; preferred SHA {SSIS_SHA[:8]})",
    )
    parser.add_argument(
        "--onto",
        type=Path,
        default=None,
        help="ONTO root with proper_coloring_count (optional; used for the cube-face graph)",
    )
    args = parser.parse_args(argv)
    if args.if_pair or args.iff_pair or args.induct or args.contra:
        return _condition_main(args)
    if args.onto is not None and not (args.onto / "ontolib" / "graph_algorithms.py").is_file():
        print("failed: ONTO checkout incomplete", file=sys.stderr)
        return 1

    row = local_row()
    row.update(imperial_local_row(args.onto))
    row.update(imperial_years.local_row(identity_error, observed_proportion))
    checks = list(LOCAL_CHECKS) + list(imperial_years.LOCAL_CHECKS)
    if args.ssis is None:
        print("skip SSIS problems: pass --ssis to use the numerical calculus, ODE, and imperial integral set")
    else:
        modules, reason = load_ssis(args.ssis)
        if reason:
            print(f"skip/partial SSIS: {reason}")
            if args.check:
                print("failed: SSIS checkout incomplete", file=sys.stderr)
                return 1
        else:
            row.update(ssis_row(modules))
            row.update(imperial_ssis_row(modules))
            row.update(imperial_years.ssis_row(modules["calculus"], identity_error))
            checks.extend(SSIS_CHECKS)
            checks.extend(imperial_years.SSIS_CHECKS)

    failed = []
    for pid, column, limit in checks:
        value = row[column]
        ok = math.isfinite(value) and value <= limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    failed.extend(_registered_conditions())
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


def _condition_main(args) -> int:
    chosen = sum(bool(item) for item in (args.if_pair, args.iff_pair, args.induct, args.contra))
    if chosen != 1:
        print("failed: use one of -if, -iff, --induct, or --contra", file=sys.stderr)
        return 1
    try:
        if args.contra:
            result = condition_check.check_contra(args.contra, args.ranges)
            label = "--contra"
        elif args.induct:
            if args.claim is None or args.induct_from is None or args.induct_to is None:
                raise condition_check.ConditionError("--induct needs --claim, --from, and --to")
            result = condition_check.check_induct(args.claim, args.induct, args.induct_from, args.induct_to)
            label = "--induct"
        elif args.if_pair:
            result = condition_check.check_if(args.if_pair[0], args.if_pair[1], args.ranges)
            label = "-if"
        else:
            result = condition_check.check_iff(args.iff_pair[0], args.iff_pair[1], args.ranges)
            label = "-iff"
    except condition_check.ConditionError as exc:
        print(f"failed: {exc}", file=sys.stderr)
        return 1
    mark = "OK" if result["ok"] else "FAIL"
    print(f"{mark} {label} assignments={result['checked']}")
    if not result["ok"]:
        print(f"counterexample {result['counterexample']}", file=sys.stderr)
        return 1
    return 0


def _registered_conditions() -> list[str]:
    trials = (
        ("IF-EVEN", "if", "n >= 1", "(n * (n + 1)) % 2 == 0", ["n=1..40"]),
        ("IFF-PARITY", "iff", "n % 2 == 0", "(n * n) % 2 == 0", ["n=-12..12"]),
        ("IFF-ODD-SUM", "iff", "n * n + (2 * n + 1)", "(n + 1) * (n + 1)", ["n=0..40"]),
        ("IF-INDUCTION-STEP", "if", "s == n * n", "s + (2 * n + 1) == (n + 1) * (n + 1)", ["n=1..30", "s=0..900"]),
        ("IFF-TOKYO-2017-GCD", "iff", "gcd(a, b)", "2", ["a=4..4", "b=18..18"]),
    )
    failed = []
    for pid, kind, left, right, ranges in trials:
        if kind == "if":
            result = condition_check.check_if(left, right, ranges)
        else:
            result = condition_check.check_iff(left, right, ranges)
        mark = "OK" if result["ok"] else "FAIL"
        print(f"{mark} {pid} assignments={result['checked']}")
        if not result["ok"]:
            failed.append(pid)
    odd_sum = condition_check.check_induct(
        "n * n + (2 * n + 1) == (n + 1) * (n + 1)",
        "n",
        0,
        40,
    )
    print(("OK" if odd_sum["ok"] else "FAIL") + f" INDUCT-ODD-SUM assignments={odd_sum['checked']}")
    if not odd_sum["ok"]:
        failed.append("INDUCT-ODD-SUM")
    sampled_ok = True
    for a in (2, 3, 4):
        value = (1 + a ** 30) ** (1 / 30)
        if abs(value - a) > 1e-6:
            sampled_ok = False
    print(("OK" if sampled_ok else "FAIL") + " IFF-KYOTO-2012-LIMIT assignments=3")
    if not sampled_ok:
        failed.append("IFF-KYOTO-2012-LIMIT")
    descent = condition_check.check_if(
        "p * p == 2 * q * q",
        "p % 2 == 0 and q % 2 == 0",
        ["p=-40..40", "q=-40..40"],
    )
    print(("OK" if descent["ok"] else "FAIL") + f" IF-SQRT2-DESCENT assignments={descent['checked']}")
    if not descent["ok"]:
        failed.append("IF-SQRT2-DESCENT")
    irrational = condition_check.check_contra(
        "q >= 1 and gcd(abs(p), q) == 1 and p * p == 2 * q * q",
        ["p=-60..60", "q=1..60"],
    )
    print(("OK" if irrational["ok"] else "FAIL") + f" CONTRA-SQRT2 assignments={irrational['checked']}")
    if not irrational["ok"]:
        failed.append("CONTRA-SQRT2")
    cube = condition_check.check_contra(
        "q >= 1 and gcd(abs(p), q) == 1 and p * p * p == 2 * q * q * q",
        ["p=-40..40", "q=1..40"],
    )
    print(("OK" if cube["ok"] else "FAIL") + f" CONTRA-CBRT2 assignments={cube['checked']}")
    if not cube["ok"]:
        failed.append("CONTRA-CBRT2")
    square_free = True
    for n in range(1, 80):
        value = (n * n + 1) * (5 * n * n + 9)
        root = math.isqrt(value)
        if root * root == value:
            square_free = False
            break
    print(("OK" if square_free else "FAIL") + " CONTRA-TOKYO-2019-SQUARE assignments=79")
    if not square_free:
        failed.append("CONTRA-TOKYO-2019-SQUARE")
    power_hits = condition_check.check_contra(
        "m >= 1 and n >= 2 and m * (m + 1) == k ** n",
        ["m=1..30", "n=2..5", "k=1..40"],
    )
    print(("OK" if power_hits["ok"] else "FAIL") + f" CONTRA-TOKYO-2012-POWER assignments={power_hits['checked']}")
    if not power_hits["ok"]:
        failed.append("CONTRA-TOKYO-2012-POWER")
    # Consecutive Tokyo 2017 terms stay at gcd 2; check the recurrence values directly.
    sequence_ok = True
    previous, current = 4, 18
    for _ in range(2, 20):
        result = condition_check.check_iff("gcd(a, b)", "2", [f"a={previous}..{previous}", f"b={current}..{current}"])
        if not result["ok"]:
            sequence_ok = False
            break
        previous, current = current, 4 * current + previous
    print(("OK" if sequence_ok else "FAIL") + " IFF-TOKYO-2017-GCD-STEP assignments=18")
    if not sequence_ok:
        failed.append("IFF-TOKYO-2017-GCD-STEP")
    return failed


if __name__ == "__main__":
    raise SystemExit(main())
