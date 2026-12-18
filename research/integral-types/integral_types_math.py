#!/usr/bin/env python3
"""Judge pre-registered integral-type math propositions (stdlib only).

Six textbook integral identities from the solvingforz infographic:
single-variable, line, Lebesgue-style (elementary measure), double, flux,
and triple. Pure calculus — no Maxwell physics, no SSIS, no FFSS.
"""

from __future__ import annotations

import argparse
import math
import sys


def trapz(ys: list[float], h: float) -> float:
    """Composite trapezoid rule on a uniform grid."""
    if len(ys) < 2:
        raise ValueError("need at least two samples")
    total = 0.5 * (ys[0] + ys[-1])
    for y in ys[1:-1]:
        total += y
    return total * h


def unit_row(*, panels: int = 256) -> dict[str, float]:
    n = panels
    if type(n) is not int or n < 16:
        raise SystemExit("panels must be an integer >= 16")

    # I1: ∫_0^1 x^2 dx = 1/3 (Riemann / trapezoid vs FTC).
    h = 1.0 / n
    xs = [k * h for k in range(n + 1)]
    ys = [x * x for x in xs]
    single = trapz(ys, h)
    single_error = abs(single - 1.0 / 3.0)

    # I2: line ∫_C f ds with f=1 on the unit circle → length 2π.
    # Parametrize γ(t)=(cos t, sin t), t∈[0,2π], |γ'(t)|=1.
    dt = 2.0 * math.pi / n
    line_samples = []
    for k in range(n + 1):
        t = k * dt
        # f(γ(t)) * |γ'(t)| = 1 * 1
        line_samples.append(1.0)
    line = trapz(line_samples, dt)
    line_error = abs(line - 2.0 * math.pi)

    # I3: Lebesgue-style ∫_E f dμ for a simple function on a countable partition.
    # f = Σ c_i 1_{E_i} with μ([a,b))=b-a on ℝ; horizontal stacking:
    # ∫ f = Σ c_i μ(E_i). Same value as the Riemann integral of the step fn.
    # Partition: [0,1)=height 2, [1,2)=height 3, [2,4)=height 1 → 2·1+3·1+1·2=7.
    pieces = ((0.0, 1.0, 2.0), (1.0, 2.0, 3.0), (2.0, 4.0, 1.0))
    lebesgue = sum(c * (b - a) for a, b, c in pieces)
    # Horizontal stacking identity: for positive f, ∫ f = ∫_0^∞ μ({f>t}) dt.
    # For this step function, μ({f>t}) = 4 for t∈[0,1), 2 for t∈[1,2), 1 for t∈[2,3).
    stacked = 1.0 * 4.0 + 1.0 * 2.0 + 1.0 * 1.0  # = 7
    lebesgue_error = abs(lebesgue - 7.0)
    stacking_error = abs(stacked - lebesgue)

    # I4: ∬_[0,1]² x y dx dy = 1/4.
    double = 0.0
    w = 1.0 / n
    for i in range(n):
        x = (i + 0.5) * w
        for j in range(n):
            y = (j + 0.5) * w
            double += x * y * w * w
    double_error = abs(double - 0.25)

    # I5: flux ∬_S F·dS on the unit sphere for F=(x,y,z).
    # Divergence theorem: ∭_B div F dV = ∭_B 3 dV = 4π; so flux = 4π.
    # Numerical: latitude–longitude midpoint on the unit sphere.
    # dS = n̂ dA with n̂ = r̂, F·n̂ = 1 on |r|=1 → flux = surface area 4π.
    flux = 0.0
    n_theta = n // 2
    n_phi = n
    dtheta = math.pi / n_theta
    dphi = 2.0 * math.pi / n_phi
    for i in range(n_theta):
        theta = (i + 0.5) * dtheta
        sin_t = math.sin(theta)
        for j in range(n_phi):
            # F·n̂ = 1; dA = sinθ dθ dφ
            flux += 1.0 * sin_t * dtheta * dphi
    flux_error = abs(flux - 4.0 * math.pi)

    # I6: ∭_[0,1]³ x y z dV = 1/8.
    triple = 0.0
    # Coarser grid to keep stdlib runtime modest.
    m = max(16, n // 4)
    w3 = 1.0 / m
    for i in range(m):
        x = (i + 0.5) * w3
        for j in range(m):
            y = (j + 0.5) * w3
            for k in range(m):
                z = (k + 0.5) * w3
                triple += x * y * z * w3 * w3 * w3
    triple_error = abs(triple - 0.125)

    return {
        "single_error": single_error,
        "line_error": line_error,
        "lebesgue_error": max(lebesgue_error, stacking_error),
        "double_error": double_error,
        "flux_error": flux_error,
        "triple_error": triple_error,
    }


CHECKS = (
    ("I1", "single_error", 1e-4),
    ("I2", "line_error", 1e-10),
    ("I3", "lebesgue_error", 1e-12),
    ("I4", "double_error", 1e-4),
    ("I5", "flux_error", 1e-3),
    ("I6", "triple_error", 1e-3),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--panels", type=int, default=256)
    args = parser.parse_args(argv)
    row = unit_row(panels=args.panels)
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
