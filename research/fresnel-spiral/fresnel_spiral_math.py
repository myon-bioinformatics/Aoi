#!/usr/bin/env python3
"""Judge Fresnel / Euler-spiral identities from the matheorems post.

Source: https://x.com/matheorems/status/2134241447981527490

Registers C(t)+iS(t)=∫_0^t exp(i π u²/2) du, the limit (1+i)/2,
curvature κ=πt=πs, straight-edge intensity I=½|chord|² from the
lower eye −(1+i)/2, edge intensity 1/4, open-light intensity 1,
the first peak near the printed 1.37, and ∫_0^∞ sin(x²) dx=√(π/8).
Bounded stdlib complex Simpson. Does not rewrite research/euler-formula
(e^{iθ}), research/integral-types, or research/gamma-function.
"""

from __future__ import annotations

import argparse
import cmath
import math
import sys


EYE = 0.5 + 0.5j
LOWER_EYE = -EYE
PRINTED_PEAK = 1.37
PRINTED_SINE = 0.6267
LIMIT_T = 40.0
FD_STEP = 2.0e-5


def _finite_real(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def simpson_complex(fn, a: float, b: float, steps: int) -> complex:
    if type(steps) is not int or steps < 2 or steps % 2 != 0:
        raise ValueError("steps must be an even integer >= 2")
    if b == a:
        return 0j
    h = (b - a) / steps
    total = fn(a) + fn(b)
    for i in range(1, steps):
        weight = 4.0 if i % 2 else 2.0
        total += weight * fn(a + i * h)
    return total * h / 3.0


def _quad_steps(length: float) -> int:
    # Oscillation count on [0, T] is about T²/4; keep many panels per turn.
    steps = max(400, int(40.0 * length * length) + 200)
    if steps % 2:
        steps += 1
    return steps


def fresnel_integrand(u: float) -> complex:
    return cmath.exp(1j * math.pi * u * u / 2.0)


def fresnel(t: float, *, steps: int | None = None) -> complex:
    """Normalized Fresnel integral C(t)+iS(t)."""
    value = _finite_real(t, "t")
    if value == 0.0:
        return 0j
    sign = 1.0 if value > 0.0 else -1.0
    length = abs(value)
    n = _quad_steps(length) if steps is None else steps
    return sign * simpson_complex(fresnel_integrand, 0.0, length, n)


def curvature(t: float) -> float:
    """Plane curvature of the Euler spiral: |r'| = 1 and κ = π |t|."""
    value = _finite_real(t, "t")
    speed = fresnel_integrand(value)
    # r' = (cos θ, sin θ), r'' = π t (−sin θ, cos θ), θ = π t²/2.
    theta = math.pi * value * value / 2.0
    dx = math.cos(theta)
    dy = math.sin(theta)
    ddx = -math.pi * value * math.sin(theta)
    ddy = math.pi * value * math.cos(theta)
    speed_sq = dx * dx + dy * dy
    cross = abs(dx * ddy - dy * ddx)
    return cross / (speed_sq ** 1.5)


def chord_intensity(t: float) -> float:
    """I(t) = ½ |z(t) − (−(1+i)/2)|²."""
    z = fresnel(t)
    return 0.5 * abs(z - LOWER_EYE) ** 2


def first_peak(*, lo: float = 0.8, hi: float = 1.6) -> tuple[float, float]:
    """First lit-side maximum of I(t) by a bounded scan plus ternary refine."""
    best_t = lo
    best_i = chord_intensity(lo)
    t = lo
    step = 0.005
    while t <= hi:
        intensity = chord_intensity(t)
        if intensity > best_i:
            best_i = intensity
            best_t = t
        t += step
    left = max(lo, best_t - step)
    right = min(hi, best_t + step)
    for _ in range(40):
        m1 = left + (right - left) / 3.0
        m2 = right - (right - left) / 3.0
        if chord_intensity(m1) < chord_intensity(m2):
            left = m1
        else:
            right = m2
    peak_t = 0.5 * (left + right)
    return peak_t, chord_intensity(peak_t)


def fresnel_remainder(t: float) -> complex:
    """Leading correction: z(t) + remainder(t) → (1+i)/2 for t>0."""
    value = _finite_real(t, "t")
    if value == 0.0:
        raise ValueError("remainder needs nonzero t")
    return 1j * cmath.exp(1j * math.pi * value * value / 2.0) / (math.pi * value)


def fresnel_sine_limit(*, t: float = LIMIT_T) -> float:
    """√(π/8) = √(π/2) · S(∞) after x = u √(π/2), with the leading S remainder."""
    theta = math.pi * t * t / 2.0
    s_inf = fresnel(t).imag + math.cos(theta) / (math.pi * t)
    return math.sqrt(math.pi / 2.0) * s_inf


def sine_quadrature(*, x_max: float = 40.0, steps: int = 40000) -> float:
    """Bounded ∫_0^{x_max} sin(x²) dx plus two integration-by-parts remainders."""
    if x_max <= 1.0:
        raise ValueError("x_max must be > 1")
    if type(steps) is not int or steps < 2 or steps % 2 != 0:
        raise ValueError("steps must be an even integer >= 2")
    raw = simpson_complex(lambda x: math.sin(x * x) + 0.0j, 0.0, x_max, steps).real
    remainder = math.cos(x_max * x_max) / (2.0 * x_max) + math.sin(x_max * x_max) / (
        4.0 * x_max ** 3
    )
    return raw + remainder


def unit_row() -> dict[str, float]:
    # FS1: integral definition, origin, oddness, derivative recovers the integrand.
    integral_error = abs(fresnel(0.0))
    samples = (0.4, 1.0, 2.0, -1.5)
    for t in samples:
        plus = fresnel(t + FD_STEP)
        minus = fresnel(t - FD_STEP)
        derivative = (plus - minus) / (2.0 * FD_STEP)
        integral_error = max(integral_error, abs(derivative - fresnel_integrand(t)))
        integral_error = max(integral_error, abs(fresnel(-t) + fresnel(t)))
        z = fresnel(t)
        integral_error = max(integral_error, abs(z.real - fresnel(t).real))
        # Real and imaginary parts are the printed C and S.
        c_part = simpson_complex(
            lambda u: math.cos(math.pi * u * u / 2.0) + 0.0j,
            0.0,
            abs(t),
            _quad_steps(abs(t)),
        ).real
        s_part = simpson_complex(
            lambda u: math.sin(math.pi * u * u / 2.0) + 0.0j,
            0.0,
            abs(t),
            _quad_steps(abs(t)),
        ).real
        sign = 1.0 if t > 0.0 else -1.0
        integral_error = max(integral_error, abs(z.real - sign * c_part), abs(z.imag - sign * s_part))

    # FS2: limit to the eyes, with the leading asymptotic remainder.
    # z(t) + i exp(i π t²/2)/(π t) → (1+i)/2 for t>0.
    limit_error = 0.0
    for t in (20.0, LIMIT_T, -LIMIT_T):
        z = fresnel(t)
        target = EYE if t > 0.0 else LOWER_EYE
        gap = abs(z - target)
        bound = 1.2 / (math.pi * abs(t))
        limit_error = max(limit_error, max(0.0, gap - bound))
        if t > 0.0:
            corrected = z + fresnel_remainder(t)
        else:
            corrected = -(fresnel(-t) + fresnel_remainder(-t))
        # First-order correction leaves O(t^{−3}); at |t|≥20 that is < 2e−5.
        limit_error = max(limit_error, abs(corrected - target))

    # FS3: unit speed, arc length s=|t|, κ=π|t|=πs.
    curvature_error = 0.0
    for t in (0.0, 0.5, 1.0, 2.5, -1.2):
        speed = abs(fresnel_integrand(t))
        curvature_error = max(curvature_error, abs(speed - 1.0))
        kappa = curvature(t)
        curvature_error = max(curvature_error, abs(kappa - math.pi * abs(t)))
        # Finite-difference speed of the integral curve.
        if abs(t) > 0.2:
            fd = (fresnel(t + FD_STEP) - fresnel(t - FD_STEP)) / (2.0 * FD_STEP)
            curvature_error = max(curvature_error, abs(abs(fd) - 1.0))
        # Arc length by integrating |dz/dt| on [0, |t|] equals |t|.
        length = abs(t)
        if length > 0.0:
            arc = simpson_complex(lambda u: abs(fresnel_integrand(u)) + 0.0j, 0.0, length, 400).real
            curvature_error = max(curvature_error, abs(arc - length))
            # Video later writes κ = π s with s the arc length.
            curvature_error = max(curvature_error, abs(kappa - math.pi * arc))

    # FS4: I = ½ |chord|²; edge 1/4; open light 1.
    intensity_error = abs(chord_intensity(0.0) - 0.25)
    # Exact chord at t=0: |0 − LOWER_EYE| = 1/√2, half-square = 1/4.
    intensity_error = max(intensity_error, abs(0.5 * abs(LOWER_EYE) ** 2 - 0.25))
    open_chord = abs(EYE - LOWER_EYE)
    intensity_error = max(intensity_error, abs(0.5 * open_chord ** 2 - 1.0))
    far = chord_intensity(LIMIT_T)
    intensity_error = max(intensity_error, abs(far - 1.0) - 0.02)
    intensity_error = max(0.0, intensity_error)
    # Direct half-square identity at a sample.
    z = fresnel(1.0)
    intensity_error = max(intensity_error, abs(chord_intensity(1.0) - 0.5 * abs(z - LOWER_EYE) ** 2))

    # FS5: first peak near printed 1.37. Caption 37% is the same overlay.
    peak_t, peak_i = first_peak()
    peak_error = abs(peak_i - PRINTED_PEAK)
    if not (1.1 < peak_t < 1.4):
        peak_error = max(peak_error, 1.0)
    if not (peak_i > chord_intensity(peak_t - 0.05) and peak_i > chord_intensity(peak_t + 0.05)):
        peak_error = max(peak_error, 1.0)
    # Caption percent: 1.37 is 37% above open light 1.
    caption_ratio = PRINTED_PEAK / 1.0
    if abs((caption_ratio - 1.0) * 100.0 - 37.0) > 1e-12:
        peak_error = max(peak_error, 1.0)

    # FS6: ∫ sin(x²) dx = √(π/8) ≈ 0.6267.
    closed = math.sqrt(math.pi / 8.0)
    sine_error = abs(closed - math.sqrt(math.pi / 2.0) * 0.5)
    sine_error = max(sine_error, abs(round(closed, 4) - PRINTED_SINE))
    sine_error = max(sine_error, abs(fresnel_sine_limit() - closed))
    sine_error = max(sine_error, abs(sine_quadrature() - closed))

    return {
        "integral_error": integral_error,
        "limit_error": limit_error,
        "curvature_error": curvature_error,
        "intensity_error": intensity_error,
        "peak_error": peak_error,
        "sine_error": sine_error,
    }


CHECKS = (
    ("FS1", "integral_error", 5e-8),
    ("FS2", "limit_error", 2e-5),
    ("FS3", "curvature_error", 5e-8),
    ("FS4", "intensity_error", 1e-9),
    ("FS5", "peak_error", 5e-3),
    ("FS6", "sine_error", 1e-6),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = math.isfinite(value) and value < limit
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
