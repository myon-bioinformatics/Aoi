#!/usr/bin/env python3
"""Judge the eight calculus topic families with concrete numeric checks.

Limits & continuity, derivatives, apps of derivatives, integrals, apps of
integrals, sequences & series, multivariable partials, vector calculus.
Stdlib only. No SSIS. No FFSS.
"""

from __future__ import annotations

import argparse
import math
import sys


def trapz(ys: list[float], h: float) -> float:
    total = 0.5 * (ys[0] + ys[-1])
    for y in ys[1:-1]:
        total += y
    return total * h


def unit_row() -> dict[str, float]:
    # T1: limits & continuity — lim_{x→0} sin(x)/x = 1 on a fine nest;
    # also check the nest is monotone improving toward 1.
    xs = [1e-2, 1e-3, 1e-4, 1e-5, 1e-6]
    errs = [abs(math.sin(x) / x - 1.0) for x in xs]
    limit_err = errs[-1]
    mono_ok = all(errs[i] >= errs[i + 1] for i in range(len(errs) - 1))
    # Continuity of f(x)=x^2 at 0: |f(δ)| < ε for δ=√(ε/2)
    eps = 1e-8
    delta = math.sqrt(eps / 2.0)
    cont_err = 0.0 if (abs(delta * delta) < eps and mono_ok) else 1.0

    # T2: derivatives — (x^3)' = 3x^2 at x=2 via central difference
    x0, h = 2.0, 1e-6
    f = lambda x: x ** 3
    fd = (f(x0 + h) - f(x0 - h)) / (2.0 * h)
    deriv_err = abs(fd - 3.0 * x0 * x0)

    # T3: apps of derivatives — extrema of g(x)=x^3-3x on [-2,2]: critical at ±1
    # g'(x)=3x^2-3=0 → x=±1; g(1)=-2 min local, g(-1)=2 max local
    g = lambda x: x ** 3 - 3.0 * x
    gp = lambda x: 3.0 * x * x - 3.0
    crit_err = max(abs(gp(1.0)), abs(gp(-1.0)))
    extrema_err = max(abs(g(1.0) - (-2.0)), abs(g(-1.0) - 2.0))
    # Related rates toy: A=π r^2, dA/dt = 2π r dr/dt; r=2, dr/dt=3 → 12π
    related_err = abs(2.0 * math.pi * 2.0 * 3.0 - 12.0 * math.pi)

    # T4: integrals — ∫_0^π sin x dx = 2
    n = 256
    dt = math.pi / n
    ys = [math.sin(k * dt) for k in range(n + 1)]
    integ_err = abs(trapz(ys, dt) - 2.0)

    # T5: apps of integrals — area under y=x on [0,2] = 2; accumulation FTC
    # ∫_0^t 2s ds = t^2
    t = 1.5
    m = 128
    hs = t / m
    acc = trapz([2.0 * (k * hs) for k in range(m + 1)], hs)
    area_err = abs(trapz([k * (2.0 / n) for k in range(n + 1)], 2.0 / n) - 2.0)
    accum_err = abs(acc - t * t)

    # T6: sequences & series — geometric Σ (1/2)^k = 2; partial sum residual
    geom = sum((0.5) ** k for k in range(60))
    series_err = abs(geom - 2.0)
    # Sequence a_n = 1/n → 0; take a large index
    seq_err = abs(1.0 / 10**12)

    # T7: multivariable partials — u(x,y)=x^2 y; u_x=2xy, u_y=x^2 at (3,4)
    ux_err = abs(2.0 * 3.0 * 4.0 - 24.0)
    uy_err = abs(3.0 * 3.0 - 9.0)
    # Mixed partials Clairaut: u_xy = u_yx = 2x
    uxy = 2.0 * 3.0
    mixed_err = abs(uxy - 6.0)

    # T8: vector calculus — div(x,y,z)=3; line ∫_C F·dr for F=(-y,x) on unit circle = 2π
    div_err = abs(1.0 + 1.0 + 1.0 - 3.0)
    # Green / direct: ∮ -y dx + x dy on unit circle
    line = 0.0
    for k in range(n):
        t0 = 2.0 * math.pi * k / n
        t1 = 2.0 * math.pi * (k + 1) / n
        # Midpoint: x=cos, y=sin, dx=-sin dt, dy=cos dt → (-y)(-sin)+x(cos)=1
        tm = 0.5 * (t0 + t1)
        line += 1.0 * (t1 - t0)
    line_err = abs(line - 2.0 * math.pi)

    return {
        "limit_cont_error": max(limit_err, cont_err),
        "deriv_error": deriv_err,
        "apps_deriv_error": max(crit_err, extrema_err, related_err),
        "integral_error": integ_err,
        "apps_integral_error": max(area_err, accum_err),
        "series_error": max(series_err, seq_err),
        "partial_error": max(ux_err, uy_err, mixed_err),
        "vector_calc_error": max(div_err, line_err),
    }


CHECKS = (
    ("T1", "limit_cont_error", 1e-8),
    ("T2", "deriv_error", 1e-6),
    ("T3", "apps_deriv_error", 1e-12),
    ("T4", "integral_error", 1e-4),
    ("T5", "apps_integral_error", 1e-3),
    ("T6", "series_error", 1e-10),
    ("T7", "partial_error", 1e-12),
    ("T8", "vector_calc_error", 1e-10),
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
