#!/usr/bin/env python3
"""Judge the circle of Apollonius and its orthogonal circles.

Fixed points A = (−d, 0) and B = (d, 0). The locus PA / PB = k is the
perpendicular bisector when k = 1, and otherwise the circle

    centre  (−d (1 + k²) / (1 − k²), 0)
    radius  |2 d k / (1 − k²)|

Circles that pass through both A and B meet those loci at right angles:
the squared centre distance equals the sum of the squared radii.
The electrostatic reading of the same loci lives in SciSeqInfSuites.
Sampled acceptance lives in FluidFullSpeedSimulation. No animation.
"""

from __future__ import annotations

import argparse, math, sys


HALF_SEPARATION = 1.0
RATIOS = (0.5, 2.0, 3.0)


def apollonius_circle(ratio: float, half_separation: float = HALF_SEPARATION) -> tuple[float, float]:
    if not math.isfinite(ratio) or ratio <= 0.0 or ratio == 1.0:
        raise ValueError("ratio must be positive and not 1")
    if not math.isfinite(half_separation) or half_separation <= 0.0:
        raise ValueError("half_separation must be positive")
    centre = -half_separation * (1.0 + ratio * ratio) / (1.0 - ratio * ratio)
    radius = abs(2.0 * half_separation * ratio / (1.0 - ratio * ratio))
    return centre, radius


def distance_ratio(x: float, y: float, half_separation: float = HALF_SEPARATION) -> float:
    left = math.hypot(x + half_separation, y)
    right = math.hypot(x - half_separation, y)
    if right == 0.0:
        raise ValueError("point B is excluded")
    return left / right


def circle_points(centre: float, radius: float, count: int) -> list[tuple[float, float]]:
    return [
        (centre + radius * math.cos(2.0 * math.pi * index / count),
         radius * math.sin(2.0 * math.pi * index / count))
        for index in range(count)
    ]


def unit_row() -> dict[str, float]:
    known_error = 0.0
    centre, radius = apollonius_circle(2.0)
    known_error = max(known_error, abs(centre - 5.0 / 3.0), abs(radius - 4.0 / 3.0))
    centre_half, radius_half = apollonius_circle(0.5)
    known_error = max(known_error, abs(centre_half + 5.0 / 3.0), abs(radius_half - 4.0 / 3.0))

    ratio_error = 0.0
    for ratio in RATIOS:
        centre, radius = apollonius_circle(ratio)
        for x, y in circle_points(centre, radius, 16):
            ratio_error = max(ratio_error, abs(distance_ratio(x, y) - ratio))

    bisector_error = 0.0
    for y in (-2.0, -0.4, 0.0, 0.7, 1.5):
        bisector_error = max(bisector_error, abs(distance_ratio(0.0, y) - 1.0))

    algebra_error = 0.0
    ratio = 2.0
    centre, radius = apollonius_circle(ratio)
    for x, y in circle_points(centre, radius, 12):
        left = (x + HALF_SEPARATION) ** 2 + y * y
        right = (x - HALF_SEPARATION) ** 2 + y * y
        algebra_error = max(algebra_error, abs(left - ratio * ratio * right))

    orthogonal_error = 0.0
    for ratio in RATIOS:
        centre, radius = apollonius_circle(ratio)
        for height in (0.4, 1.0, 2.5):
            field_radius = math.hypot(HALF_SEPARATION, height)
            centre_gap = math.hypot(centre - 0.0, 0.0 - height)
            orthogonal_error = max(
                orthogonal_error,
                abs(centre_gap * centre_gap - radius * radius - field_radius * field_radius),
            )
            # The intersection exists: distance between centres is between |R−r| and R+r.
            if not (abs(field_radius - radius) < centre_gap < field_radius + radius):
                orthogonal_error = max(orthogonal_error, 1.0)

    change_error = 0.0
    centres = [apollonius_circle(ratio)[0] for ratio in (1.5, 2.0, 3.0)]
    radii = [apollonius_circle(ratio)[1] for ratio in (1.5, 2.0, 3.0)]
    if not (centres[0] > centres[1] > centres[2] > HALF_SEPARATION):
        change_error = 1.0
    if not (radii[0] > radii[1] > radii[2] > 0.0):
        change_error = 1.0

    gradient_error = 0.0
    ratio = 2.0
    centre, radius = apollonius_circle(ratio)
    step = 1e-6
    for x, y in circle_points(centre, radius, 8):
        dx = (distance_ratio(x + step, y) - distance_ratio(x - step, y)) / (2.0 * step)
        dy = (distance_ratio(x, y + step) - distance_ratio(x, y - step)) / (2.0 * step)
        tangent_x, tangent_y = -(y - 0.0), x - centre
        gradient_error = max(gradient_error, abs(dx * tangent_x + dy * tangent_y))

    return {
        "known_error": known_error,
        "ratio_error": ratio_error,
        "bisector_error": bisector_error,
        "algebra_error": algebra_error,
        "orthogonal_error": orthogonal_error,
        "change_error": change_error,
        "gradient_error": gradient_error,
    }


CHECKS = (
    ("AC1", "known_error", 1e-12),
    ("AC2", "ratio_error", 1e-12),
    ("AC3", "bisector_error", 1e-12),
    ("AC4", "algebra_error", 1e-12),
    ("AC5", "orthogonal_error", 1e-12),
    ("AC6", "change_error", 1e-12),
    ("AC7", "gradient_error", 1e-8),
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
        print(f"{'OK' if ok else 'FAIL'} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
