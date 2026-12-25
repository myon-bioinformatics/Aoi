#!/usr/bin/env python3
"""Judge the court-gravity identities from the sports post (stdlib only).

A player's well is the Gaussian bump K = exp(-d^2 / (2 sigma^2)). Its pull
peaks one width away. Three spring anchors put a defender at the weighted
mean of man, ball, and hoop. The gravity of one well is the negative
integral of its potential. These are identities, not a tracking fit and
not a match simulation. No animation.
"""

from __future__ import annotations

import argparse, math, sys


def bump(distance, sigma):
    return math.exp(-(distance * distance) / (2.0 * sigma * sigma))


def pull_strength(distance, charge, sigma):
    """|dU/dd| for U = charge * K, along the line to the center."""
    return abs(charge) * distance / (sigma * sigma) * bump(distance, sigma)


def unit_row() -> dict[str, float]:
    sigma = 1.5
    charge = -2.0
    # Peak pull is at d = sigma, with size |charge| / (sigma * sqrt(e)).
    peak = pull_strength(sigma, charge, sigma)
    peak_error = abs(peak - abs(charge) / (sigma * math.sqrt(math.e)))
    peak_error = max(peak_error, abs(pull_strength(0.0, charge, sigma)))
    peak_error = max(
        peak_error,
        max(0.0, pull_strength(0.5 * sigma, charge, sigma) - peak),
        max(0.0, pull_strength(1.5 * sigma, charge, sigma) - peak),
    )

    # Spring equilibrium of man, ball, and hoop.
    weights = (0.62, 0.11, 0.27)
    man, ball, hoop = (4.0, 1.0), (2.0, 3.0), (0.0, 0.0)
    mean = (
        weights[0] * man[0] + weights[1] * ball[0] + weights[2] * hoop[0],
        weights[0] * man[1] + weights[1] * ball[1] + weights[2] * hoop[1],
    )
    # Gradient of the spring energy vanishes at the weighted mean.
    gradient = [0.0, 0.0]
    for weight, point in zip(weights, (man, ball, hoop), strict=True):
        gradient[0] += weight * (mean[0] - point[0])
        gradient[1] += weight * (mean[1] - point[1])
    spring_error = math.hypot(*gradient)
    spring_error = max(spring_error, abs(sum(weights) - 1.0))

    # Integral of exp(-r^2 / (2 sigma^2)) over the plane is 2 pi sigma^2.
    # Gravity of U = charge * K is -charge * 2 pi sigma^2.
    panels = 200
    extent = 8.0 * sigma
    step = 2.0 * extent / panels
    total = 0.0
    for i in range(panels):
        x = -extent + (i + 0.5) * step
        for j in range(panels):
            y = -extent + (j + 0.5) * step
            total += bump(math.hypot(x, y), sigma)
    integral = total * step * step
    gravity = -charge * integral
    gravity_error = abs(integral - 2.0 * math.pi * sigma * sigma)
    gravity_error = max(gravity_error, abs(gravity - (-charge) * 2.0 * math.pi * sigma * sigma))

    # A well pulls: negative charge gives positive gravity.
    sign_error = 0.0 if gravity > 0.0 and charge < 0.0 else 1.0
    return {
        "peak_error": peak_error,
        "spring_error": spring_error,
        "gravity_error": gravity_error,
        "sign_error": sign_error,
    }


CHECKS = (
    ("SG1", "peak_error", 1e-12),
    ("SG2", "spring_error", 1e-12),
    ("SG3", "gravity_error", 2e-3),
    ("SG4", "sign_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = math.isfinite(value) and value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
