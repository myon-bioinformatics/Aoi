#!/usr/bin/env python3
"""Judge the Riemannian line element on a flat plane and on a sphere.

``ds² = g_uu du² + 2 g_uv du dv + g_vv dv²`` is mathematics. The undulating
surface in the video prints no equation, so this checker does not reconstruct
it. Printed coefficients and the printed angle α are still readings.
Spherical surface area stays with the existing sphere-surface-element notes;
this package checks only the metric and the shrinking ``dφ`` step.
"""

from __future__ import annotations

import argparse
import math
import sys

# Still readings. The middle printed number is the coefficient of du dv,
# which the symbolic formula writes as 2 g_uv.
PRINTED_FRAMES = (
    # g_uu, du-dv coefficient, g_vv, alpha degrees
    (1.00, 0.00, 1.01, 89.9),
    (1.55, -0.24, 1.03, 95.4),
    (1.15, 0.29, 1.14, 82.7),
)
READ_G_UU = 1.55
CAPTION_STRETCH_PERCENT = 36.0


def line_element(g_uu: float, g_uv: float, g_vv: float, du: float, dv: float) -> float:
    return g_uu * du * du + 2.0 * g_uv * du * dv + g_vv * dv * dv


def metric_angle_degrees(g_uu: float, g_uv: float, g_vv: float) -> float:
    cosine = g_uv / math.sqrt(g_uu * g_vv)
    cosine = max(-1.0, min(1.0, cosine))
    return math.degrees(math.acos(cosine))


def sphere_ds2(radius: float, theta: float, d_theta: float, d_phi: float) -> float:
    return radius * radius * d_theta * d_theta + radius * radius * math.sin(theta) ** 2 * d_phi * d_phi


def unit_row() -> dict[str, float]:
    # R1: flat plane, g_ij = δ_ij, ds² = dx² + dy².
    flat_error = 0.0
    for dx, dy in ((0.3, -0.4), (1.0, 0.0), (0.0, 2.0), (-0.2, 0.5)):
        flat_error = max(flat_error, abs(line_element(1.0, 0.0, 1.0, dx, dy) - (dx * dx + dy * dy)))

    # R2: the two-coordinate formula matches an explicit sum.
    formula_error = 0.0
    g_uu, g_uv, g_vv = 1.2, -0.15, 0.8
    for du, dv in ((0.1, 0.0), (0.0, 0.2), (0.1, -0.05)):
        explicit = g_uu * du * du + 2.0 * g_uv * du * dv + g_vv * dv * dv
        formula_error = max(formula_error, abs(line_element(g_uu, g_uv, g_vv, du, dv) - explicit))

    # R3: sphere metric. A pure dφ step has length R |sin θ| |dφ|.
    radius = 2.0
    sphere_error = 0.0
    for theta, d_phi in ((math.pi / 2.0, 0.1), (math.pi / 6.0, 0.1), (math.pi / 3.0, -0.05)):
        ds2 = sphere_ds2(radius, theta, 0.0, d_phi)
        want = (radius * abs(math.sin(theta)) * abs(d_phi)) ** 2
        sphere_error = max(sphere_error, abs(ds2 - want))
    # Same dφ shrinks by sin θ toward the pole, relative to the equator.
    equator = math.sqrt(sphere_ds2(radius, math.pi / 2.0, 0.0, 0.1))
    polar = math.sqrt(sphere_ds2(radius, math.pi / 6.0, 0.0, 0.1))
    sphere_error = max(sphere_error, abs(polar / equator - math.sin(math.pi / 6.0)))

    # R4: printed α matches the metric angle from the printed coefficients.
    angle_error = 0.0
    for g_uu, du_dv, g_vv, alpha in PRINTED_FRAMES:
        g_uv = du_dv / 2.0
        angle_error = max(angle_error, abs(metric_angle_degrees(g_uu, g_uv, g_vv) - alpha))

    # R5: caption 36% is not printed, and the largest read g_uu = 1.56 is a
    # length factor √1.56, not a 36% length increase.
    stretch_error = 0.0
    length_percent = (math.sqrt(READ_G_UU) - 1.0) * 100.0
    if abs(length_percent - CAPTION_STRETCH_PERCENT) < 1.0:
        stretch_error = 1.0
    if abs((READ_G_UU - 1.0) * 100.0 - CAPTION_STRETCH_PERCENT) < 1.0:
        stretch_error = 1.0

    # R6: a coordinate circle of radius r maps to an ellipse whose squared
    # axes are the eigenvalues of the metric. Check the flat circle stays a circle.
    indicatrix_error = 0.0
    radius_c = 1e-3
    for k in range(36):
        t = 2.0 * math.pi * k / 36.0
        du = radius_c * math.cos(t)
        dv = radius_c * math.sin(t)
        indicatrix_error = max(
            indicatrix_error,
            abs(math.sqrt(line_element(1.0, 0.0, 1.0, du, dv)) - radius_c),
        )

    return {
        "flat_error": flat_error,
        "formula_error": formula_error,
        "sphere_error": sphere_error,
        "angle_error": angle_error,
        "stretch_error": stretch_error,
        "indicatrix_error": indicatrix_error,
    }


CHECKS = (
    ("R1", "flat_error", 1e-12),
    ("R2", "formula_error", 1e-12),
    ("R3", "sphere_error", 1e-12),
    ("R4", "angle_error", 0.11),
    ("R5", "stretch_error", 1e-12),
    ("R6", "indicatrix_error", 1e-12),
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
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
