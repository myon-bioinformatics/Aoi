#!/usr/bin/env python3
"""Generic central-force mathematics: Binet transform and effective potential.

Stdlib only. This is the Aoi (generic mathematics) layer for
myon-bioinformatics.github.io#1114 (inverse-square vs inverse-cube orbits).
It registers only the reusable mathematics, not a physical closed form
(SSIS) and not time integration (FFS):

- Binet transform ``u = 1/r``: for a radial force ``F(r)`` and specific
  angular momentum ``h = L/m``, ``u'' + u = -F(1/u) / (h^2 u^2)``
  (primes are derivatives in the polar angle ``theta``).
- Power law ``F(r) = -k / r^n`` gives ``u'' + u = (k/h^2) u^(n-2)``:
  constant forcing at ``n=2``, a linear equation at ``n=3``.
- The constant-coefficient equation ``u'' + c u = d`` switches between
  trigonometric (``c > 0``), hyperbolic (``c < 0``) and quadratic
  (``c = 0``) solutions by the sign of ``c`` alone.
- Effective potential ``V_eff(r) = V(r) + L^2/(2 m r^2)`` with
  ``V(r) = -k/((n-1) r^(n-1))`` (``k ln r`` at ``n=1``). A circular orbit
  sits at an extremum; its second derivative there is
  ``k (3-n) r^(-n-1)``, so circular orbits are stable for ``n < 3``,
  marginal at ``n = 3`` and unstable for ``n > 3``. That sign change is
  the generic reason the inverse-cube case spirals instead of orbiting.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from aoi_paths import check_main  # noqa: E402


def _finite(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _positive(value: float, name: str) -> float:
    number = _finite(value, name)
    if number <= 0.0:
        raise ValueError(f"{name} must be positive")
    return number


def binet_rhs(u: float, *, force_at_radius, specific_angular_momentum: float) -> float:
    """Right-hand side of ``u'' + u`` for ``u = 1/r`` and radial force ``F(r)``.

    ``force_at_radius`` maps a radius to the signed radial force (negative
    when attractive). ``specific_angular_momentum`` is ``h = L/m != 0``.
    """
    inverse_radius = _positive(u, "u")
    h = _finite(specific_angular_momentum, "specific_angular_momentum")
    if h == 0.0:
        raise ValueError("specific_angular_momentum must be nonzero")
    force = _finite(force_at_radius(1.0 / inverse_radius), "force")
    return -force / (h * h * inverse_radius * inverse_radius)


def power_law_binet_rhs(
    u: float, *, coupling: float, exponent: float, specific_angular_momentum: float
) -> float:
    """``u'' + u = (k/h^2) u^(n-2)`` for the attractive force ``F = -k/r^n``."""
    inverse_radius = _positive(u, "u")
    k = _positive(coupling, "coupling")
    n = _finite(exponent, "exponent")
    h = _finite(specific_angular_momentum, "specific_angular_momentum")
    if h == 0.0:
        raise ValueError("specific_angular_momentum must be nonzero")
    return (k / (h * h)) * inverse_radius ** (n - 2.0)


def linear_ode_regime(coefficient: float) -> str:
    """Solution family of ``u'' + c u = d`` from the sign of ``c`` alone."""
    c = _finite(coefficient, "coefficient")
    if c > 0.0:
        return "trigonometric"
    if c < 0.0:
        return "hyperbolic"
    return "quadratic"


def linear_ode_solution(
    theta: float,
    *,
    coefficient: float,
    forcing: float,
    u0: float,
    du0: float,
) -> float:
    """Exact ``u(theta)`` for ``u'' + c u = d`` with ``u(0)=u0``, ``u'(0)=du0``."""
    angle = _finite(theta, "theta")
    c = _finite(coefficient, "coefficient")
    d = _finite(forcing, "forcing")
    start = _finite(u0, "u0")
    slope = _finite(du0, "du0")
    if c == 0.0:
        return start + slope * angle + 0.5 * d * angle * angle

    omega = math.sqrt(abs(c))
    phase = omega * angle
    sine, cosine = (math.sin, math.cos) if c > 0.0 else (math.sinh, math.cosh)
    half = 0.5 * phase
    # The forced term is 2*d*(sin(phase/2)/omega)^2 (sinh for c<0).
    # Unlike d/c + (u0-d/c)*cos(phase), it has no cancellation as c tends to zero.
    if abs(phase) <= 1.0:
        # Factor angle out of the ratios near their removable singularity;
        # retain the limit even if the scaled phase underflows to zero.
        slope_scale = angle * (sine(phase) / phase if phase else 1.0)
        half_scale = (0.5 * angle) * (sine(half) / half if half else 1.0)
        forced = 2.0 * ((d * half_scale) * half_scale)
        return start * cosine(phase) + slope * slope_scale + forced

    # Scale by omega before applying forcing/slope: d/abs(c) and
    # slope/omega overflow for tiny c even when the small trigonometric
    # factor keeps the true result finite.
    half_scale = sine(half) / omega
    forced = 2.0 * ((d * half_scale) * half_scale)
    return start * cosine(phase) + slope * (sine(phase) / omega) + forced


def power_law_potential(radius: float, *, coupling: float, exponent: float) -> float:
    """``V(r)`` with ``-dV/dr = -k/r^n``: ``-k/((n-1) r^(n-1))``, ``k ln r`` at n=1."""
    r = _positive(radius, "radius")
    k = _positive(coupling, "coupling")
    n = _finite(exponent, "exponent")
    if n == 1.0:
        return k * math.log(r)
    return -k / ((n - 1.0) * r ** (n - 1.0))


def effective_potential(
    radius: float,
    *,
    coupling: float,
    exponent: float,
    angular_momentum: float,
    mass: float = 1.0,
) -> float:
    """``V_eff(r) = V(r) + L^2/(2 m r^2)`` for ``F = -k/r^n``."""
    r = _positive(radius, "radius")
    m = _positive(mass, "mass")
    angular = _finite(angular_momentum, "angular_momentum")
    centrifugal = angular * angular / (2.0 * m * r * r)
    return power_law_potential(r, coupling=coupling, exponent=exponent) + centrifugal


def effective_potential_derivative(
    radius: float,
    *,
    coupling: float,
    exponent: float,
    angular_momentum: float,
    mass: float = 1.0,
) -> float:
    """``V_eff'(r) = k/r^n - L^2/(m r^3)``; zero at a circular orbit / turning slope."""
    r = _positive(radius, "radius")
    k = _positive(coupling, "coupling")
    n = _finite(exponent, "exponent")
    m = _positive(mass, "mass")
    angular = _finite(angular_momentum, "angular_momentum")
    return k / r**n - angular * angular / (m * r**3)


def circular_radius(
    *, coupling: float, exponent: float, angular_momentum: float, mass: float = 1.0
) -> float:
    """Radius where ``V_eff' = 0``: ``r^(3-n) = L^2/(m k)`` (undefined at n=3)."""
    k = _positive(coupling, "coupling")
    n = _finite(exponent, "exponent")
    m = _positive(mass, "mass")
    angular = _finite(angular_momentum, "angular_momentum")
    if angular == 0.0:
        raise ValueError("angular_momentum must be nonzero for a circular orbit")
    if n == 3.0:
        raise ValueError("at exponent 3 the extremum condition has no isolated radius")
    return (angular * angular / (m * k)) ** (1.0 / (3.0 - n))


def circular_stability(exponent: float) -> str:
    """Stability of a circular orbit: sign of ``V_eff'' = k(3-n) r^(-n-1)`` there."""
    n = _finite(exponent, "exponent")
    if n < 3.0:
        return "stable"
    if n > 3.0:
        return "unstable"
    return "marginal"


def specific_angular_momentum(radius: float, angular_velocity: float) -> float:
    """``h = r^2 theta_dot`` from a polar state."""
    r = _positive(radius, "radius")
    return r * r * _finite(angular_velocity, "angular_velocity")


def radial_kinetic_energy(
    radius: float,
    *,
    energy: float,
    coupling: float,
    exponent: float,
    angular_momentum: float,
    mass: float = 1.0,
) -> float:
    """``E - V_eff(r) = m r_dot^2 / 2``; negative means the radius is forbidden.

    A turning point is exactly where this is zero.
    """
    total = _finite(energy, "energy")
    return total - effective_potential(
        radius,
        coupling=coupling,
        exponent=exponent,
        angular_momentum=angular_momentum,
        mass=mass,
    )


def unit_row(*, samples: int = 64) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    # C1: generic Binet RHS equals the power-law specialization (n=2 and n=3)
    binet_error = 0.0
    for exponent in (2.0, 3.0, 2.5):
        for i in range(1, n):
            u = 0.2 + 1.6 * i / n
            generic = binet_rhs(
                u,
                force_at_radius=lambda r, e=exponent: -2.0 / r**e,
                specific_angular_momentum=1.3,
            )
            special = power_law_binet_rhs(
                u, coupling=2.0, exponent=exponent, specific_angular_momentum=1.3
            )
            binet_error = max(binet_error, abs(generic - special))

    # C2: n=2 forcing is the constant k/h^2; n=3 forcing is linear in u
    const_error = abs(
        power_law_binet_rhs(0.7, coupling=2.0, exponent=2.0, specific_angular_momentum=1.3)
        - 2.0 / 1.69
    )
    linear_error = abs(
        power_law_binet_rhs(0.7, coupling=2.0, exponent=3.0, specific_angular_momentum=1.3)
        - (2.0 / 1.69) * 0.7
    )

    # C3: exact linear-ODE solutions satisfy u'' + c u = d (central difference)
    ode_error = 0.0
    step = 1e-4
    for coefficient, forcing in ((0.64, 1.1), (-0.49, 0.3), (0.0, -0.8)):
        for i in range(n):
            theta = -1.5 + 3.0 * i / (n - 1)
            kw = dict(coefficient=coefficient, forcing=forcing, u0=0.9, du0=-0.4)
            second = (
                linear_ode_solution(theta + step, **kw)
                - 2.0 * linear_ode_solution(theta, **kw)
                + linear_ode_solution(theta - step, **kw)
            ) / (step * step)
            residual = second + coefficient * linear_ode_solution(theta, **kw) - forcing
            ode_error = max(ode_error, abs(residual))

    # C4: regime names follow the coefficient sign (inverse-cube: c = 1 - k/h^2)
    regime_error = 0.0
    if linear_ode_regime(1.0 - 0.5) != "trigonometric":
        regime_error = 1.0
    if linear_ode_regime(1.0 - 2.0) != "hyperbolic":
        regime_error = 1.0
    if linear_ode_regime(0.0) != "quadratic":
        regime_error = 1.0

    # C5: circular radius is an extremum of V_eff, for n below and above 3
    extremum_error = 0.0
    for exponent in (1.0, 2.0, 2.5, 4.0):
        radius = circular_radius(
            coupling=2.0, exponent=exponent, angular_momentum=1.3, mass=0.7
        )
        slope = effective_potential_derivative(
            radius, coupling=2.0, exponent=exponent, angular_momentum=1.3, mass=0.7
        )
        extremum_error = max(extremum_error, abs(slope))

    # C6: V_eff'' at the circular radius has the sign of (3-n) (finite difference)
    stability_error = 0.0
    for exponent, expected in ((2.0, 1.0), (4.0, -1.0)):
        radius = circular_radius(coupling=2.0, exponent=exponent, angular_momentum=1.3)
        h = 1e-4 * radius
        second = (
            effective_potential(radius + h, coupling=2.0, exponent=exponent, angular_momentum=1.3)
            - 2.0
            * effective_potential(radius, coupling=2.0, exponent=exponent, angular_momentum=1.3)
            + effective_potential(radius - h, coupling=2.0, exponent=exponent, angular_momentum=1.3)
        ) / (h * h)
        if second * expected <= 0.0:
            stability_error = 1.0
    if circular_stability(2.0) != "stable" or circular_stability(3.0) != "marginal":
        stability_error = 1.0
    if circular_stability(4.0) != "unstable":
        stability_error = 1.0

    # C7: at n=3, V_eff' keeps one sign unless L^2 = m k exactly (no isolated orbit)
    marginal_error = 0.0
    for i in range(1, n):
        radius = 0.3 + 2.0 * i / n
        slope = effective_potential_derivative(
            radius, coupling=2.0, exponent=3.0, angular_momentum=1.3
        )
        # k - L^2/m = 2 - 1.69 > 0, so the slope is positive at every radius
        if slope <= 0.0:
            marginal_error = 1.0

    # C8: turning point: E = V_eff(r0) makes the radial kinetic energy vanish there
    turning_error = abs(
        radial_kinetic_energy(
            1.4,
            energy=effective_potential(1.4, coupling=2.0, exponent=2.0, angular_momentum=1.3),
            coupling=2.0,
            exponent=2.0,
            angular_momentum=1.3,
        )
    )

    # C9: h = r^2 theta_dot round-trips through L = m h in V_eff's centrifugal term
    h_value = specific_angular_momentum(1.4, 0.5)
    h_error = abs(h_value - 0.98)

    return {
        "binet_error": binet_error,
        "const_forcing_error": const_error,
        "linear_forcing_error": linear_error,
        "ode_residual_error": ode_error,
        "regime_error": regime_error,
        "extremum_error": extremum_error,
        "stability_error": stability_error,
        "marginal_error": marginal_error,
        "turning_error": turning_error,
        "h_error": h_error,
    }


CHECKS = (
    ("C1", "binet_error", 1e-12),
    ("C2a", "const_forcing_error", 1e-12),
    ("C2b", "linear_forcing_error", 1e-12),
    ("C3", "ode_residual_error", 1e-5),
    ("C4", "regime_error", 1e-12),
    ("C5", "extremum_error", 1e-9),
    ("C6", "stability_error", 1e-12),
    ("C7", "marginal_error", 1e-12),
    ("C8", "turning_error", 1e-12),
    ("C9", "h_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    return check_main(__doc__, unit_row, CHECKS, argv, samples=64)


if __name__ == "__main__":
    raise SystemExit(main())
