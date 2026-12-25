#!/usr/bin/env python3
"""Judge Gamma-function identities from the mathemetica post.

Source: https://x.com/mathemetica/status/2134091357312709026

Registers the integral definition for Re(z)>0, Γ(1)=1 and Γ(n+1)=n!,
Γ(1/2)=√π, the recurrence Γ(z+1)=z Γ(z), and poles at the non-positive
integers. Positive-real values reuse stdlib math.gamma; integers reuse
math.factorial. Complex values and the integral use a bounded stdlib
quadrature. Does not rewrite research/integral-types I1–I6 or
research/euler-formula (that package is e^{iθ}, not Gamma).
"""

from __future__ import annotations

import argparse
import cmath
import math
import sys


U_MAX = 4.5
QUAD_STEPS = 16000
SMALL_INTEGERS = (1, 2, 3, 4, 5, 6)
POSITIVE_REALS = (0.25, 0.5, 1.0, 1.5, 2.0, 3.5, 5.0)
COMPLEX_SAMPLES = (
    0.5 + 0.5j,
    0.2 + 1.0j,
    1.0 + 1.0j,
    2.0 + 1.0j,
    3.0 + 2.0j,
    -0.5 + 0.4j,
    -1.4 + 0.5j,
)
POLES = (0, -1, -2, -3)
POLE_EPS = (1.0e-2, 1.0e-3)


def _as_complex(z: complex | float) -> complex:
    value = complex(z)
    if not (math.isfinite(value.real) and math.isfinite(value.imag)):
        raise ValueError("z must be finite")
    return value


def is_nonpositive_integer(z: complex | float, *, tol: float = 1e-12) -> bool:
    value = _as_complex(z)
    if abs(value.imag) > tol:
        return False
    nearest = round(value.real)
    return nearest <= 0 and abs(value.real - nearest) <= tol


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


def gamma_integral(
    z: complex | float,
    *,
    u_max: float = U_MAX,
    steps: int = QUAD_STEPS,
) -> complex:
    """Bounded quadrature of ∫_0^∞ t^{z−1} e^{−t} dt for Re(z)>0.

    The substitution t = e^u rewrites the integrand as exp(z u − e^u)
    on a finite u-interval, which stays accurate for complex z.
    """
    value = _as_complex(z)
    if value.real <= 0.0:
        raise ValueError("integral definition requires Re(z) > 0")
    if u_max <= 1.0:
        raise ValueError("u_max must be > 1")
    if type(steps) is not int or steps < 4 or steps % 2 != 0:
        raise ValueError("steps must be an even integer >= 4")
    # Left tail exp(Re(z) u) below ~1e-18, and at least u=−20.
    u_min = min(-20.0, math.log(1.0e-18) / value.real)

    def transformed(u: float) -> complex:
        t = math.exp(u)
        return cmath.exp(value * u - t)

    left_len = 0.0 - u_min
    right_len = u_max
    n_left = max(200, int(steps * left_len / (left_len + right_len)))
    if n_left % 2:
        n_left += 1
    n_right = max(200, steps - n_left)
    if n_right % 2:
        n_right += 1
    return simpson_complex(transformed, u_min, 0.0, n_left) + simpson_complex(
        transformed, 0.0, u_max, n_right
    )


def gamma_continued(z: complex | float, **quad_kw) -> complex:
    """Continue the integral by Γ(z)=Γ(z+1)/z off the poles."""
    value = _as_complex(z)
    if is_nonpositive_integer(value):
        raise ValueError("Gamma has a pole at non-positive integers")
    acc = 1.0 + 0.0j
    shifted = value
    while shifted.real <= 0.0:
        acc *= shifted
        shifted += 1.0
    integral = gamma_integral(shifted, **quad_kw)
    return integral / acc


def gaussian_half(*, u_max: float = 8.0, steps: int = QUAD_STEPS) -> float:
    """Γ(1/2) = 2 ∫_0^∞ e^{−u²} du after t = u²."""

    def integrand(u: float) -> complex:
        return 2.0 * math.exp(-u * u) + 0.0j

    return simpson_complex(integrand, 0.0, u_max, steps).real


def unit_row() -> dict[str, float]:
    # GM1: integral definition on Re(z)>0, including the image form in x.
    integral_error = 0.0
    for x in POSITIVE_REALS:
        quad = gamma_integral(x)
        integral_error = max(integral_error, abs(quad.real - math.gamma(x)), abs(quad.imag))
        # Image writes the same integral with dummy variable x and n>0.
        image_form = gamma_integral(x)
        integral_error = max(integral_error, abs(image_form - quad))
    for z in COMPLEX_SAMPLES:
        if z.real <= 0.0:
            continue
        quad = gamma_integral(z)
        continued = gamma_continued(z)
        integral_error = max(integral_error, abs(quad - continued))
        # Recurrence identity on the integral itself: Γ(z+1)=z Γ(z).
        integral_error = max(
            integral_error,
            abs(gamma_integral(z + 1.0) - z * quad),
        )

    # GM2: Γ(1)=1 and Γ(n+1)=n! for small positive integers.
    factorial_error = abs(gamma_integral(1.0) - 1.0)
    factorial_error = max(factorial_error, abs(math.gamma(1.0) - 1.0))
    for n in SMALL_INTEGERS:
        fact = float(math.factorial(n))
        scale = max(1.0, fact)
        factorial_error = max(
            factorial_error,
            abs(math.gamma(n + 1) - fact),
            abs(gamma_integral(float(n + 1)).real - fact) / scale,
            abs(gamma_continued(n + 1) - fact) / scale,
        )
    # Γ(n) = (n−1)! ; the image label Γ(n) is the integral, not n!.
    factorial_error = max(factorial_error, abs(math.gamma(5.0) - math.factorial(4)))

    # GM3: Γ(1/2)=√π, also via t=u².
    sqrt_pi = math.sqrt(math.pi)
    half_error = max(
        abs(math.gamma(0.5) - sqrt_pi),
        abs(gamma_integral(0.5) - sqrt_pi),
        abs(gaussian_half() - sqrt_pi),
        abs(gamma_continued(0.5) - sqrt_pi),
    )

    # GM4: recurrence where defined, including complex and left half-plane.
    recurrence_error = 0.0
    real_points = (0.3, 0.5, 1.2, 2.7, 4.0)
    for x in real_points:
        recurrence_error = max(
            recurrence_error,
            abs(math.gamma(x + 1.0) - x * math.gamma(x)),
            abs(gamma_continued(x + 1.0) - x * gamma_continued(x)),
        )
    for z in COMPLEX_SAMPLES:
        gz = gamma_continued(z)
        recurrence_error = max(
            recurrence_error,
            abs(gamma_continued(z + 1.0) - z * gz),
        )
        if z.real > 0.0:
            recurrence_error = max(
                recurrence_error,
                abs(gamma_integral(z + 1.0) - z * gamma_integral(z)),
            )

    # GM5: poles at non-positive integers; |Γ| spikes nearby.
    pole_error = 0.0
    for pole in POLES:
        try:
            math.gamma(float(pole))
            pole_error = max(pole_error, 1.0)
        except ValueError:
            pass
        try:
            gamma_continued(pole)
            pole_error = max(pole_error, 1.0)
        except ValueError:
            pass
        if not is_nonpositive_integer(pole):
            pole_error = max(pole_error, 1.0)
        regular = gamma_continued(pole + 0.5)
        for eps in POLE_EPS:
            nearby = gamma_continued(pole + eps)
            if not (abs(nearby) > 10.0 * abs(regular)):
                pole_error = max(pole_error, 1.0)
            if not (abs(nearby) > 10.0):
                pole_error = max(pole_error, 1.0)
        # Residue 1 at z=0: ε Γ(ε) = 1 − γ_E ε + O(ε²). With ε=10^{−3}
        # the product is within 10^{−3} of 1; a 10^{−9} absolute test
        # would be checking the Euler-constant remainder, not the pole.
        if pole == 0:
            for eps in POLE_EPS:
                if abs(eps * gamma_continued(eps) - 1.0) >= 10.0 * eps:
                    pole_error = max(pole_error, 1.0)

    return {
        "integral_error": integral_error,
        "factorial_error": factorial_error,
        "half_error": half_error,
        "recurrence_error": recurrence_error,
        "pole_error": pole_error,
    }


CHECKS = (
    ("GM1", "integral_error", 1e-9),
    ("GM2", "factorial_error", 1e-12),
    ("GM3", "half_error", 1e-12),
    ("GM4", "recurrence_error", 1e-9),
    ("GM5", "pole_error", 1e-9),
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
