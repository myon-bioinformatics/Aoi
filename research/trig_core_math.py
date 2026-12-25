#!/usr/bin/env python3
"""Judge generic trigonometry identity families (stdlib only).

Mechanical pre-registered coverage for plane half/n-fold angles, addition,
angle↔trig conversion, n-fold derivatives/integrals, ±complex, roots of
unity (±ω), and a minimal spherical triangle pack (sine/cosine/Napier).

Does not re-check euler-formula E1–E5 or hamilton-algebra H1–H4.
No SSIS closed forms. No FFSS discrete sims.
Wave round-trip G9 uses Aoi triglib (math-buff provider).
"""

from __future__ import annotations

import argparse
import cmath
import math
import sys
from pathlib import Path

TAU = 2.0 * math.pi

# research scripts may run with cwd=Aoi root or via -S without site; ensure root import.
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from triglib import wave_roundtrip as _wave_roundtrip  # noqa: E402


def _de_moivre_n(theta: float, n: int) -> complex:
    return cmath.exp(1j * n * theta)


def _chebyshev_t(n: int, x: float) -> float:
    """T_n(x) via recurrence; used for cos(nθ) = T_n(cos θ)."""
    if n == 0:
        return 1.0
    if n == 1:
        return x
    t_prev, t_curr = 1.0, x
    for _ in range(2, n + 1):
        t_prev, t_curr = t_curr, 2.0 * x * t_curr - t_prev
    return t_curr


def _spherical_angles(a: float, b: float, c: float) -> tuple[float, float, float]:
    """Interior angles from spherical cosine law for sides (unit sphere)."""
    cos_A = (math.cos(a) - math.cos(b) * math.cos(c)) / (math.sin(b) * math.sin(c))
    cos_B = (math.cos(b) - math.cos(a) * math.cos(c)) / (math.sin(a) * math.sin(c))
    cos_C = (math.cos(c) - math.cos(a) * math.cos(b)) / (math.sin(a) * math.sin(b))
    # Clamp tiny float noise into [-1, 1] for acos.
    def ang(cval: float) -> float:
        return math.acos(max(-1.0, min(1.0, cval)))

    return ang(cos_A), ang(cos_B), ang(cos_C)


def unit_row(*, samples: int = 32) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    thetas = [TAU * k / n for k in range(n)]

    # G1: half / double / triple angle (plane)
    half_err = 0.0
    double_err = 0.0
    triple_err = 0.0
    for th in thetas:
        # Half-angle (nonnegative branch for cos on [0, π] samples via abs)
        c2 = math.cos(th)
        s2 = math.sin(th)
        # cos(θ/2)^2 = (1+cos θ)/2, sin(θ/2)^2 = (1-cos θ)/2
        half_err = max(
            half_err,
            abs(math.cos(th / 2.0) ** 2 - (1.0 + c2) / 2.0),
            abs(math.sin(th / 2.0) ** 2 - (1.0 - c2) / 2.0),
        )
        # Double
        double_err = max(
            double_err,
            abs(math.cos(2.0 * th) - (c2 * c2 - s2 * s2)),
            abs(math.sin(2.0 * th) - 2.0 * s2 * c2),
        )
        # Triple
        triple_err = max(
            triple_err,
            abs(math.cos(3.0 * th) - (4.0 * c2**3 - 3.0 * c2)),
            abs(math.sin(3.0 * th) - (3.0 * s2 - 4.0 * s2**3)),
        )
    multi_angle_error = max(half_err, double_err, triple_err)

    # G2: n-fold via 1τ roots / de Moivre / Chebyshev (n = 2..8)
    nfold_err = 0.0
    for order in range(2, 9):
        for th in thetas[:: max(1, n // 8)]:
            z_n = _de_moivre_n(th, order)
            nfold_err = max(
                nfold_err,
                abs(z_n.real - math.cos(order * th)),
                abs(z_n.imag - math.sin(order * th)),
                abs(math.cos(order * th) - _chebyshev_t(order, math.cos(th))),
            )
        roots = [cmath.exp(1j * TAU * k / order) for k in range(order)]
        nfold_err = max(nfold_err, abs(sum(roots, 0j)))
        for w in roots:
            nfold_err = max(nfold_err, abs(w**order - 1.0), abs(abs(w) - 1.0))
        min_pair = min(
            abs(roots[i] - roots[j]) for i in range(order) for j in range(i + 1, order)
        )
        nfold_err = max(nfold_err, 0.0 if min_pair > 0.1 else 1.0)

    # G3: addition formulas (plane “arithmetic” on angles)
    add_err = 0.0
    for a in thetas[:: max(1, n // 6)]:
        for b in thetas[:: max(1, n // 6)]:
            add_err = max(
                add_err,
                abs(math.sin(a + b) - (math.sin(a) * math.cos(b) + math.cos(a) * math.sin(b))),
                abs(math.cos(a + b) - (math.cos(a) * math.cos(b) - math.sin(a) * math.sin(b))),
                abs(math.sin(a - b) - (math.sin(a) * math.cos(b) - math.cos(a) * math.sin(b))),
                abs(math.cos(a - b) - (math.cos(a) * math.cos(b) + math.sin(a) * math.sin(b))),
            )

    # G4: angle ↔ trig conversion roundtrips (principal ranges)
    conv_err = 0.0
    for x in [-0.9, -0.5, 0.0, 0.3, 0.7, 1.0]:
        conv_err = max(conv_err, abs(math.cos(math.acos(x)) - x))
    for x in [-1.0, -0.4, 0.0, 0.6, 1.0]:
        conv_err = max(conv_err, abs(math.sin(math.asin(x)) - x))
    for x in [-1e3, -2.0, -0.5, 0.0, 0.5, 2.0, 1e3]:
        conv_err = max(conv_err, abs(math.tan(math.atan(x)) - x))
    # atan2 quadrant recovery on unit circle samples
    for th in thetas:
        x, y = math.cos(th), math.sin(th)
        back = math.atan2(y, x)
        conv_err = max(conv_err, abs(math.remainder(back - th, TAU)))

    # G5: n-fold derivative / antiderivative of sin, cos
    # d^n/dx^n sin x = sin(x + n π/2); same for cos with cos(x + n π/2)
    calc_err = 0.0
    x0 = 0.7
    for order in range(0, 9):
        calc_err = max(
            calc_err,
            abs(math.sin(x0 + order * math.pi / 2.0) - _nth_sin_deriv_closed(order, x0)),
            abs(math.cos(x0 + order * math.pi / 2.0) - _nth_cos_deriv_closed(order, x0)),
        )
    # ∫_0^{π/2} sin = 1; ∫_0^{π/2} cos = 1 via closed FTC
    calc_err = max(
        calc_err,
        abs((-math.cos(math.pi / 2.0) + math.cos(0.0)) - 1.0),
        abs((math.sin(math.pi / 2.0) - math.sin(0.0)) - 1.0),
    )
    # ∫_0^x cos = sin x = cos(x-π/2)-cos(-π/2);
    # two-fold ∫∫_0 cos = 1-cos x = cos(x-π)-cos(-π)
    calc_err = max(
        calc_err,
        abs(math.sin(x0) - (math.cos(x0 - math.pi / 2.0) - math.cos(-math.pi / 2.0))),
        abs((1.0 - math.cos(x0)) - (math.cos(x0 - math.pi) - math.cos(-math.pi))),
    )

    # G6: ± complex — cmath sin/cos vs Euler; imaginary argument ↔ hyperbolic
    cplx_err = 0.0
    for th in thetas[:: max(1, n // 8)]:
        z = cmath.exp(1j * th)
        cplx_err = max(
            cplx_err,
            abs(cmath.sin(th) - z.imag),  # real θ: sin θ = Im e^{iθ}
            abs(cmath.cos(th) - z.real),
        )
    for y in (-2.0, -0.5, 0.0, 0.5, 1.5, 2.5):
        iz = 1j * y
        # sin(iy) = i sinh(y); cos(iy) = cosh(y)
        cplx_err = max(
            cplx_err,
            abs(cmath.sin(iz) - 1j * math.sinh(y)),
            abs(cmath.cos(iz) - math.cosh(y)),
        )
        # negative imaginary: sin(-iy) = -i sinh(y)
        cplx_err = max(
            cplx_err,
            abs(cmath.sin(-iz) - (-1j * math.sinh(y))),
            abs(cmath.cos(-iz) - math.cosh(y)),
        )
    # General complex sample vs Euler definition
    for re, im in ((0.3, 0.4), (-1.0, 0.2), (0.7, -1.1)):
        z = re + 1j * im
        cplx_err = max(
            cplx_err,
            abs(cmath.sin(z) - (cmath.exp(1j * z) - cmath.exp(-1j * z)) / (2j)),
            abs(cmath.cos(z) - (cmath.exp(1j * z) + cmath.exp(-1j * z)) / 2.0),
        )

    # G7: ±ω multi-dimensional taste — roots of unity as cyclic basis;
    # 2D rotation matrix R(θ) vs complex multiply (SO(2) ≅ U(1));
    # leave H1–H4 quaternions to hamilton-algebra.
    omega_err = 0.0
    for order in (2, 3, 4, 5, 6, 8):
        omega = cmath.exp(1j * TAU / order)
        omega_err = max(omega_err, abs(omega**order - 1.0), abs(abs(omega) - 1.0))
        # geometric sum (1-ω^n)/(1-ω) = 0 for ω≠1
        geom = sum(omega**k for k in range(order))
        omega_err = max(omega_err, abs(geom))
    for th in thetas[:: max(1, n // 8)]:
        c, s = math.cos(th), math.sin(th)
        # R(θ)[x,y] vs multiply (x+iy)*e^{iθ}
        x, y = 0.6, -0.3
        xr = c * x - s * y
        yr = s * x + c * y
        z = (x + 1j * y) * cmath.exp(1j * th)
        omega_err = max(omega_err, abs(z.real - xr), abs(z.imag - yr))
    # Conjugate ω̄ = ω^{-1} on the unit circle
    for order in (3, 5, 7):
        omega = cmath.exp(1j * TAU / order)
        omega_err = max(omega_err, abs(omega.conjugate() - omega ** (order - 1)))

    # G8: spherical trigonometry — octant + scalene sample + Napier
    # Octant: a=b=c=A=B=C=π/2
    a = b = c = A = B = C = math.pi / 2.0
    sph_err = 0.0
    # Sine rule
    ratios = [
        math.sin(a) / math.sin(A),
        math.sin(b) / math.sin(B),
        math.sin(c) / math.sin(C),
    ]
    sph_err = max(sph_err, abs(ratios[0] - ratios[1]), abs(ratios[1] - ratios[2]))
    # Cosine law for sides
    sph_err = max(
        sph_err,
        abs(math.cos(a) - (math.cos(b) * math.cos(c) + math.sin(b) * math.sin(c) * math.cos(A))),
        abs(math.cos(b) - (math.cos(a) * math.cos(c) + math.sin(a) * math.sin(c) * math.cos(B))),
        abs(math.cos(c) - (math.cos(a) * math.cos(b) + math.sin(a) * math.sin(b) * math.cos(C))),
    )
    # Cosine law for angles
    sph_err = max(
        sph_err,
        abs(math.cos(A) - (-math.cos(B) * math.cos(C) + math.sin(B) * math.sin(C) * math.cos(a))),
        abs(math.cos(B) - (-math.cos(A) * math.cos(C) + math.sin(A) * math.sin(C) * math.cos(b))),
        abs(math.cos(C) - (-math.cos(A) * math.cos(B) + math.sin(A) * math.sin(B) * math.cos(c))),
    )

    # Scalene sides → angles via cosine law, then re-check sine + both cosines
    a, b, c = 1.1, 0.8, 0.9
    A, B, C = _spherical_angles(a, b, c)
    ratios = [
        math.sin(a) / math.sin(A),
        math.sin(b) / math.sin(B),
        math.sin(c) / math.sin(C),
    ]
    sph_err = max(sph_err, abs(ratios[0] - ratios[1]), abs(ratios[1] - ratios[2]))
    sph_err = max(
        sph_err,
        abs(math.cos(a) - (math.cos(b) * math.cos(c) + math.sin(b) * math.sin(c) * math.cos(A))),
        abs(math.cos(A) - (-math.cos(B) * math.cos(C) + math.sin(B) * math.sin(C) * math.cos(a))),
    )
    # Napier's analogies (four forms; cot(C/2) written as 1/tan)
    napier = [
        abs(
            math.sin((A - B) / 2.0) / math.sin((A + B) / 2.0)
            - math.tan((a - b) / 2.0) / math.tan(c / 2.0)
        ),
        abs(
            math.cos((A - B) / 2.0) / math.cos((A + B) / 2.0)
            - math.tan((a + b) / 2.0) / math.tan(c / 2.0)
        ),
        abs(
            math.sin((a - b) / 2.0) / math.sin((a + b) / 2.0)
            - math.tan((A - B) / 2.0) * math.tan(C / 2.0)
        ),
        abs(
            math.cos((a - b) / 2.0) / math.cos((a + b) / 2.0)
            - math.tan((A + B) / 2.0) * math.tan(C / 2.0)
        ),
    ]
    sph_err = max(sph_err, max(napier))

    # G9: reversible wave transform via triglib (synthesize → least-squares recover)
    wave = _wave_roundtrip(
        components=[
            {"frequency_hz": 3.0, "amplitude": 1.2, "phase_rad": 0.4},
            {"frequency_hz": 7.0, "amplitude": 0.6, "phase_rad": -1.1},
        ],
        sample_rate_hz=64.0,
        samples=128,
        offset=-0.15,
    )
    wave_err = wave["roundtrip_error"]

    return {
        "multi_angle_error": multi_angle_error,
        "nfold_error": nfold_err,
        "addition_error": add_err,
        "conversion_error": conv_err,
        "calculus_error": calc_err,
        "complex_error": cplx_err,
        "omega_error": omega_err,
        "spherical_error": sph_err,
        "wave_roundtrip_error": wave_err,
    }


def _nth_sin_deriv_closed(n: int, x: float) -> float:
    # Explicit cycle: sin, cos, -sin, -cos, ...
    return (math.sin, math.cos, lambda t: -math.sin(t), lambda t: -math.cos(t))[n % 4](x)


def _nth_cos_deriv_closed(n: int, x: float) -> float:
    return (math.cos, lambda t: -math.sin(t), lambda t: -math.cos(t), math.sin)[n % 4](x)


CHECKS = (
    ("G1", "multi_angle_error", 1e-12),
    ("G2", "nfold_error", 1e-12),
    ("G3", "addition_error", 1e-12),
    ("G4", "conversion_error", 1e-10),
    ("G5", "calculus_error", 1e-12),
    ("G6", "complex_error", 1e-12),
    ("G7", "omega_error", 1e-12),
    ("G8", "spherical_error", 1e-10),
    ("G9", "wave_roundtrip_error", 1e-9),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--samples", type=int, default=32)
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
