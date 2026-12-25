#!/usr/bin/env python3
"""Judge simple random-walk recurrence identities on the integer lattice.

A walker starts at the origin of Z^d and each step moves to one of the
2d neighbours with equal probability. Return to the origin is possible
only on even steps. The two-step return probability is 1/(2d). In one
and two dimensions the visit probabilities sum like a divergent series;
in three dimensions the same sum stays finite and the probability of
ever returning is below 1. Exact counts, the renewal relation, Stirling
limits and the Watson integral are checked here. The Brownian
closed forms live in SciSeqInfSuites. Ensemble walks live in
FluidFullSpeedSimulation. No animation.
"""

from __future__ import annotations

import argparse, math, sys
from itertools import product
from math import comb, factorial


DIMENSIONS = (1, 2, 3)
PUBLISHED_RETURN_3D = 0.3405373295509991


def neighbour_steps(dimension: int) -> tuple[tuple[int, ...], ...]:
    if dimension not in DIMENSIONS:
        raise ValueError("dimension must be 1, 2 or 3")
    steps = []
    for axis in range(dimension):
        for sign in (-1, 1):
            delta = [0] * dimension
            delta[axis] = sign
            steps.append(tuple(delta))
    return tuple(steps)


def return_probability(dimension: int, half_steps: int) -> float:
    """Probability of being at the origin after 2 * half_steps steps."""
    if dimension not in DIMENSIONS:
        raise ValueError("dimension must be 1, 2 or 3")
    if half_steps < 0:
        raise ValueError("half_steps must be >= 0")
    if half_steps == 0:
        return 1.0
    n = half_steps
    if dimension == 1:
        return comb(2 * n, n) / 4 ** n
    if dimension == 2:
        return (comb(2 * n, n) / 4 ** n) ** 2
    total = 0
    for i in range(n + 1):
        for j in range(n - i + 1):
            k = n - i - j
            total += factorial(2 * n) // (
                factorial(i) ** 2 * factorial(j) ** 2 * factorial(k) ** 2
            )
    return total / 6 ** (2 * n)


def first_return_probabilities(dimension: int, half_steps: int) -> list[float]:
    """f[m] is the probability that the first return is at step 2m. f[0] = 0."""
    visits = [return_probability(dimension, m) for m in range(half_steps + 1)]
    first = [0.0] * (half_steps + 1)
    for m in range(1, half_steps + 1):
        value = visits[m]
        for k in range(1, m):
            value -= first[k] * visits[m - k]
        first[m] = value
    return first


def return_by(dimension: int, steps: int) -> float:
    if steps < 0 or steps % 2:
        raise ValueError("steps must be a nonnegative even integer")
    first = first_return_probabilities(dimension, steps // 2)
    return sum(first[1:])


def local_asymptotic(dimension: int, half_steps: int) -> float:
    return 2.0 * (dimension / (4.0 * math.pi * half_steps)) ** (dimension / 2.0)


def enumerated_return_probability(dimension: int, steps: int) -> float:
    moves = neighbour_steps(dimension)
    hits = 0
    total = 0
    for walk in product(moves, repeat=steps):
        position = [0] * dimension
        for delta in walk:
            for axis, shift in enumerate(delta):
                position[axis] += shift
        total += 1
        if all(coord == 0 for coord in position):
            hits += 1
    return hits / total


def enumerated_mean_square(dimension: int, steps: int) -> float:
    moves = neighbour_steps(dimension)
    total = 0
    square = 0
    for walk in product(moves, repeat=steps):
        position = [0] * dimension
        for delta in walk:
            for axis, shift in enumerate(delta):
                position[axis] += shift
        total += 1
        square += sum(coord * coord for coord in position)
    return square / total


def watson_return_probability(grid: int) -> float:
    """Midpoint quadrature of the 3D Green function on the Brillouin zone."""
    if grid < 8:
        raise ValueError("grid must be >= 8")
    dx = 2.0 * math.pi / grid
    coordinates = [-math.pi + (index + 0.5) * dx for index in range(grid)]
    cosines = [math.cos(value) for value in coordinates]
    accumulated = 0.0
    for i in range(grid):
        cosine_i = cosines[i]
        for j in range(grid):
            partial = cosine_i + cosines[j]
            for k in range(grid):
                accumulated += 1.0 / (3.0 - partial - cosines[k])
    green = (3.0 / (2.0 * math.pi) ** 3) * accumulated * dx ** 3
    return 1.0 - 1.0 / green


def unit_row() -> dict[str, float]:
    neighbour_error = 0.0
    for dimension in DIMENSIONS:
        steps = neighbour_steps(dimension)
        neighbour_error = max(neighbour_error, abs(len(steps) - 2 * dimension))
        for delta in steps:
            length = math.sqrt(sum(component * component for component in delta))
            neighbour_error = max(neighbour_error, abs(length - 1.0))

    two_step_error = 0.0
    for dimension in DIMENSIONS:
        two_step_error = max(
            two_step_error,
            abs(return_probability(dimension, 1) - 1.0 / (2 * dimension)),
        )
        two_step_error = max(
            two_step_error,
            abs(enumerated_return_probability(dimension, 2) - 1.0 / (2 * dimension)),
        )

    odd_error = 0.0
    for dimension, steps in ((1, 3), (2, 3), (3, 1)):
        odd_error = max(odd_error, enumerated_return_probability(dimension, steps))

    binomial_error = 0.0
    for half in range(1, 7):
        binomial_error = max(
            binomial_error,
            abs(return_probability(1, half) - enumerated_return_probability(1, 2 * half)),
        )
    for half in range(1, 5):
        binomial_error = max(
            binomial_error,
            abs(return_probability(2, half) - enumerated_return_probability(2, 2 * half)),
        )
    binomial_error = max(
        binomial_error,
        abs(return_probability(3, 2) - enumerated_return_probability(3, 4)),
    )

    msd_error = 0.0
    for dimension, steps in ((1, 6), (2, 4), (3, 3)):
        msd_error = max(msd_error, abs(enumerated_mean_square(dimension, steps) - steps))

    stirling_error = 0.0
    limits = {1: 0.004, 2: 0.008, 3: 0.012}
    for dimension, limit in limits.items():
        exact = return_probability(dimension, 40)
        asymptotic = local_asymptotic(dimension, 40)
        relative = abs(exact - asymptotic) / asymptotic
        stirling_error = max(stirling_error, relative - limit, 0.0)

    renewal_error = 0.0
    for dimension in DIMENSIONS:
        first = first_return_probabilities(dimension, 12)
        if min(first[1:]) <= 0.0:
            renewal_error = 1.0
        visits = [return_probability(dimension, m) for m in range(13)]
        for m in range(1, 13):
            rebuilt = 0.0
            for k in range(1, m + 1):
                rebuilt += first[k] * visits[m - k]
            renewal_error = max(renewal_error, abs(rebuilt - visits[m]))
    return_gap = return_by(2, 20) - return_by(3, 20)
    # A positive gap is required; store the shortfall below 0.15.
    gap_error = max(0.15 - return_gap, 0.0)

    harmonic = sum(return_probability(2, n) for n in range(101, 201))
    harmonic_error = abs(harmonic - math.log(2.0) / math.pi)
    tail_2d = sum(return_probability(2, n) for n in range(41, 81))
    tail_3d = sum(return_probability(3, n) for n in range(41, 81))
    tail_error = max(tail_3d - tail_2d, 0.0)

    coarse = watson_return_probability(32)
    fine = watson_return_probability(64)
    watson_error = abs(fine - PUBLISHED_RETURN_3D)
    watson_improve = abs(coarse - PUBLISHED_RETURN_3D) - watson_error

    return {
        "neighbour_error": neighbour_error,
        "two_step_error": two_step_error,
        "odd_error": odd_error,
        "binomial_error": binomial_error,
        "msd_error": msd_error,
        "stirling_error": stirling_error,
        "renewal_error": renewal_error,
        "gap_error": gap_error,
        "harmonic_error": harmonic_error,
        "tail_error": tail_error,
        "watson_error": watson_error,
        "watson_improve": watson_improve,
    }


CHECKS = (
    ("RW1", "neighbour_error", 1e-12),
    ("RW2", "two_step_error", 1e-12),
    ("RW3", "odd_error", 1e-12),
    ("RW4", "binomial_error", 1e-12),
    ("RW5", "msd_error", 1e-12),
    ("RW6", "stirling_error", 1e-12),
    ("RW7", "renewal_error", 1e-12),
    ("RW8", "gap_error", 1e-12),
    ("RW9", "harmonic_error", 0.002),
    ("RW10", "tail_error", 1e-12),
    ("RW11", "watson_error", 0.008),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = value < limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    improve = row["watson_improve"]
    improve_ok = improve > 0.0
    print(f"{'OK' if improve_ok else 'FAIL'} RW11b watson_improve={improve:.3e}")
    if not improve_ok:
        failed.append("RW11b")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
