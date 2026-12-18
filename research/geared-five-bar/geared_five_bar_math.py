#!/usr/bin/env python3
"""Judge geared five-bar coupler algebra (stdlib only).

Phase offset Δφ = 2π · slipped_teeth / N_teeth.
Equal-bar coupler pen (x,y) under 1:1 opposite gears.
Math only — no animation, no linkage dynamics engine.
"""

from __future__ import annotations

import argparse
import math
import sys


def phase_offset(*, slipped_teeth: float, n_teeth: float) -> float:
    """Δφ = 2π · slipped_teeth / N_teeth."""
    return 2.0 * math.pi * slipped_teeth / n_teeth


def circle_intersect_upper(
    c: tuple[float, float],
    d: tuple[float, float],
    radius: float,
) -> tuple[float, float]:
    """Intersection of two equal-radius circles; return the 'upper' point."""
    cx, cy = c
    dx, dy = d
    mx, my = 0.5 * (cx + dx), 0.5 * (cy + dy)
    vx, vy = dx - cx, dy - cy
    dist = math.hypot(vx, vy)
    if dist < 1e-15 or dist > 2.0 * radius + 1e-12:
        raise ValueError("coupler circles do not intersect")
    # Clamp tiny overshoot from floating point
    half = min(dist * 0.5, radius)
    h = math.sqrt(max(0.0, radius * radius - half * half))
    ux, uy = -vy / dist, vx / dist
    p1 = (mx + h * ux, my + h * uy)
    p2 = (mx - h * ux, my - h * uy)
    return p1 if p1[1] >= p2[1] else p2


def coupler_point(
    theta: float,
    *,
    delta_phi: float,
    a: float = 1.0,
    r: float = 0.5,
    length: float = 2.0,
) -> tuple[float, float]:
    """Equal-bar five-bar pen under 1:1 opposite gears.

    Fixed pivots A=(-a,0), B=(a,0). Cranks share a vertical home (π/2):
    θ₁ = θ + π/2, θ₂ = -θ + Δφ + π/2. Link lengths |AC|=|BD|=r, |CP|=|PD|=L.
    With Δφ=0 the coupler base CD stays horizontal, so the pen has x=0.
    """
    ax, ay = -a, 0.0
    bx, by = a, 0.0
    t1 = theta + 0.5 * math.pi
    t2 = -theta + delta_phi + 0.5 * math.pi
    c = (ax + r * math.cos(t1), ay + r * math.sin(t1))
    d = (bx + r * math.cos(t2), by + r * math.sin(t2))
    return circle_intersect_upper(c, d, length)


def unit_row(*, samples: int = 64, n_teeth: float = 48.0) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    # G1: phase-offset formula identity
    slipped = 6.0
    dphi = phase_offset(slipped_teeth=slipped, n_teeth=n_teeth)
    phase_formula_error = abs(dphi - (2.0 * math.pi * slipped / n_teeth))

    # G2: zero slip → midline (x≈0) for equal bars / opposite 1:1
    d0 = phase_offset(slipped_teeth=0.0, n_teeth=n_teeth)
    line_x_error = 0.0
    for k in range(n + 1):
        theta = 2.0 * math.pi * k / n
        x, _y = coupler_point(theta, delta_phi=d0)
        line_x_error = max(line_x_error, abs(x))

    # G3: half-turn slip (N/2 teeth) → figure-eight odd symmetry in x:
    # x(t) + x(t+π) ≈ 0
    d_half = phase_offset(slipped_teeth=n_teeth / 2.0, n_teeth=n_teeth)
    half_phase_error = abs(d_half - math.pi)
    eight_sym_error = 0.0
    for k in range(n + 1):
        theta = 2.0 * math.pi * k / n
        x1, _ = coupler_point(theta, delta_phi=d_half)
        x2, _ = coupler_point(theta + math.pi, delta_phi=d_half)
        eight_sym_error = max(eight_sym_error, abs(x1 + x2))

    # G4: figure-eight mirror: P(t+π) ≈ (−x(t), y(t)) under half-turn phase
    mirror_sym_error = 0.0
    for k in range(n + 1):
        theta = math.pi * k / n
        x1, y1 = coupler_point(theta, delta_phi=d_half)
        x2, y2 = coupler_point(theta + math.pi, delta_phi=d_half)
        mirror_sym_error = max(mirror_sym_error, abs(x1 + x2), abs(y1 - y2))

    return {
        "phase_formula_error": phase_formula_error,
        "line_x_error": line_x_error,
        "half_phase_error": half_phase_error,
        "eight_sym_error": eight_sym_error,
        "mirror_sym_error": mirror_sym_error,
    }


CHECKS = (
    ("G1", "phase_formula_error", 1e-12),
    ("G2", "line_x_error", 1e-9),
    ("G3a", "half_phase_error", 1e-12),
    ("G3b", "eight_sym_error", 1e-9),
    ("G4", "mirror_sym_error", 1e-9),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--teeth", type=float, default=48.0, help="gear tooth count N")
    args = parser.parse_args(argv)
    row = unit_row(samples=args.samples, n_teeth=args.teeth)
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
