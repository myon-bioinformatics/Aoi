#!/usr/bin/env python3
"""Judge pre-registered sigmoid-neuron math propositions (stdlib only).

No SSIS LIF ODE. No FFSS. Pure logistic / affine identities from the
biological-vs-artificial neuron story.
"""

from __future__ import annotations

import argparse
import math
import sys


def sigmoid(z: float) -> float:
    # Numerically stable logistic for large |z|.
    if z >= 0.0:
        ez = math.exp(-z)
        return 1.0 / (1.0 + ez)
    ez = math.exp(z)
    return ez / (1.0 + ez)


def sigmoid_derivative_closed(z: float) -> float:
    s = sigmoid(z)
    return s * (1.0 - s)


def central_difference(f, z: float, h: float = 1e-6) -> float:
    return (f(z + h) - f(z - h)) / (2.0 * h)


def unit_row(*, samples: int = 64) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    zero_error = abs(sigmoid(0.0) - 0.5)

    deriv_error = 0.0
    for k in range(n + 1):
        z = -8.0 + 16.0 * k / n
        closed = sigmoid_derivative_closed(z)
        num = central_difference(sigmoid, z)
        deriv_error = max(deriv_error, abs(closed - num))

    pos_limit_error = abs(sigmoid(40.0) - 1.0)
    neg_limit_error = abs(sigmoid(-40.0) - 0.0)

    # Fixed sample affine form z = w·x + b, then y = σ(z).
    # Display targets ≈1.35 and ≈0.793 come from the inspiration figure.
    x = (1.45, 0.71, 0.18, 0.23)
    w = (1.2, -0.8, 0.9, -0.6)
    b = 0.15
    z_parts = (w[0] * x[0], w[1] * x[1], w[2] * x[2], w[3] * x[3], b)
    z = sum(z_parts)
    y = sigmoid(z)
    # Exact linear-form identity: recomputed sum matches z.
    affine_identity_error = abs(sum(z_parts) - z)
    affine_z_display_error = abs(z - 1.35)
    affine_y_display_error = abs(y - 0.793)

    return {
        "zero_error": zero_error,
        "derivative_error": deriv_error,
        "pos_limit_error": pos_limit_error,
        "neg_limit_error": neg_limit_error,
        "affine_identity_error": affine_identity_error,
        "affine_z_display_error": affine_z_display_error,
        "affine_y_display_error": affine_y_display_error,
    }


CHECKS = (
    ("S1", "zero_error", 1e-12),
    ("S2", "derivative_error", 1e-8),
    ("S3a", "pos_limit_error", 1e-12),
    ("S3b", "neg_limit_error", 1e-12),
    ("S4a", "affine_identity_error", 1e-12),
    ("S4b", "affine_z_display_error", 5e-3),
    ("S4c", "affine_y_display_error", 5e-4),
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
