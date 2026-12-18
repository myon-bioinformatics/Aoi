#!/usr/bin/env python3
"""Judge pre-registered Cardan / Tusi hypocycloid math propositions (stdlib only).

No linkage kinematics (Oldham / Hoeken / scissors → SSIS). Pure rolling-circle
trigonometry: a circle of radius R/2 inside a circle of radius R traces a diameter.
"""

from __future__ import annotations

import argparse
import math
import sys


def hypocycloid_point(theta: float, *, r_fixed: float) -> tuple[float, float]:
    """Point on the pitch circle of the rolling circle (c = r_roll = R/2)."""
    a = r_fixed
    b = a / 2.0
    # Standard hypocycloid; with b=a/2 and c=b this collapses to a diameter.
    x = (a - b) * math.cos(theta) + b * math.cos(((a - b) / b) * theta)
    y = (a - b) * math.sin(theta) - b * math.sin(((a - b) / b) * theta)
    return x, y


def diameter_closed_form(theta: float, *, r_fixed: float) -> tuple[float, float]:
    """Cardan couple closed form: (R cos θ, 0) for the horizontal diameter."""
    return r_fixed * math.cos(theta), 0.0


def unit_row(*, samples: int = 64, r_fixed: float = 2.0) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    path_y_error = 0.0
    closed_form_error = 0.0
    velocity_y_error = 0.0
    h = 1e-7
    for k in range(n + 1):
        theta = 2.0 * math.pi * k / n
        x, y = hypocycloid_point(theta, r_fixed=r_fixed)
        xc, yc = diameter_closed_form(theta, r_fixed=r_fixed)
        path_y_error = max(path_y_error, abs(y))
        closed_form_error = max(
            closed_form_error,
            abs(x - xc),
            abs(y - yc),
        )
        # Parametric velocity via central difference; dy/dθ ≈ 0 on the diameter.
        _, y_p = hypocycloid_point(theta + h, r_fixed=r_fixed)
        _, y_m = hypocycloid_point(theta - h, r_fixed=r_fixed)
        dy_dtheta = (y_p - y_m) / (2.0 * h)
        velocity_y_error = max(velocity_y_error, abs(dy_dtheta))

    # Rotated diameter (vertical): swap roles — |x|≈0 after a π/2 phase in the
    # rolling frame is equivalent to exchanging sin/cos in the closed form.
    # Check the algebraic identity R sin θ on the orthogonal diameter.
    rotated_x_error = 0.0
    for k in range(n + 1):
        theta = 2.0 * math.pi * k / n
        # Vertical diameter closed form (0, R sin θ) matches hypocycloid with
        # the rolling-point phase flipped (swap the ± on the rolling terms).
        a = r_fixed
        b = a / 2.0
        x_v = (a - b) * math.cos(theta) - b * math.cos(((a - b) / b) * theta)
        y_v = (a - b) * math.sin(theta) + b * math.sin(((a - b) / b) * theta)
        rotated_x_error = max(
            rotated_x_error,
            abs(x_v - 0.0),
            abs(y_v - r_fixed * math.sin(theta)),
        )

    return {
        "path_y_error": path_y_error,
        "closed_form_error": closed_form_error,
        "velocity_y_error": velocity_y_error,
        "rotated_x_error": rotated_x_error,
    }


CHECKS = (
    ("H1", "path_y_error", 1e-12),
    ("H2", "closed_form_error", 1e-12),
    ("H3", "velocity_y_error", 1e-6),
    ("H4", "rotated_x_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--radius", type=float, default=2.0, help="fixed-circle radius R")
    args = parser.parse_args(argv)
    row = unit_row(samples=args.samples, r_fixed=args.radius)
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
