#!/usr/bin/env python3
"""Judge pre-registered Klein–Gordon dispersion propositions (stdlib only).

No SSIS physics reference module. No FFSS packet still/sim. Pure dispersion /
relativistic energy–momentum identities from the ω(k) story.
"""

from __future__ import annotations

import argparse
import math
import sys


def omega(k: float, *, c: float, mu: float) -> float:
    """Dispersion: ω(k) = √(c²k² + μ²), μ = mc²/ℏ (or m when ℏ=c=1)."""
    return math.sqrt((c * k) * (c * k) + mu * mu)


def group_velocity_closed(k: float, *, c: float, mu: float) -> float:
    w = omega(k, c=c, mu=mu)
    return (c * c * k) / w


def phase_velocity(k: float, *, c: float, mu: float) -> float:
    return omega(k, c=c, mu=mu) / k


def central_difference(f, x: float, h: float = 1e-7) -> float:
    return (f(x + h) - f(x - h)) / (2.0 * h)


def unit_row(*, samples: int = 64) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    # Natural units ℏ = c = 1, μ = m.
    c = 1.0
    mu = 1.0

    # K1: ω(k) definition residual on a grid (recompute √(c²k²+μ²)).
    omega_def_error = 0.0
    for i in range(n + 1):
        k = 0.05 + 4.0 * i / n
        w = omega(k, c=c, mu=mu)
        closed = math.sqrt(c * c * k * k + mu * mu)
        omega_def_error = max(omega_def_error, abs(w - closed))

    # K2: vg = dω/dk equals c²k/ω (central difference vs closed form).
    vg_deriv_error = 0.0
    for i in range(n + 1):
        k = 0.05 + 4.0 * i / n

        def _w(kk: float, _c: float = c, _mu: float = mu) -> float:
            return omega(kk, c=_c, mu=_mu)

        numeric = central_difference(_w, k)
        analytic = group_velocity_closed(k, c=c, mu=mu)
        vg_deriv_error = max(vg_deriv_error, abs(numeric - analytic))

    # K3: vp·vg = c² for a massive sample with vp≈1.41c, vg≈0.71c.
    # Choose μ = c|k| so vp/c = √2 and vg/c = 1/√2.
    k_mass = 1.0
    mu_mass = c * abs(k_mass)
    vp = phase_velocity(k_mass, c=c, mu=mu_mass)
    vg = group_velocity_closed(k_mass, c=c, mu=mu_mass)
    product_error = abs(vp * vg - c * c)
    vp_display_error = abs(vp / c - math.sqrt(2.0))
    vg_display_error = abs(vg / c - (1.0 / math.sqrt(2.0)))
    # Convenience anchors ≈1.41c / ≈0.71c from the inspiration figure.
    vp_approx_error = abs(vp / c - 1.41)
    vg_approx_error = abs(vg / c - 0.71)

    # K4: m = 0 (μ = 0) → vp = vg = c.
    k_massless = 2.5
    vp0 = phase_velocity(k_massless, c=c, mu=0.0)
    vg0 = group_velocity_closed(k_massless, c=c, mu=0.0)
    massless_vp_error = abs(vp0 - c)
    massless_vg_error = abs(vg0 - c)

    # K5: E² − p²c² − m²c⁴ = 0 under E = ℏω, p = ℏk.
    # SI-like constants with ℏ retained explicitly.
    hbar = 1.054571817e-34
    c_si = 299792458.0
    m = 9.1093837e-31
    mu_si = m * c_si * c_si / hbar
    k_si = 1.0e10
    w_si = omega(k_si, c=c_si, mu=mu_si)
    energy = hbar * w_si
    momentum = hbar * k_si
    rest = m * c_si * c_si
    energy_mom_error = abs(energy * energy - momentum * momentum * c_si * c_si - rest * rest)

    # Also check natural units: E = ω, p = k, E² − p² − m² = 0.
    m_nat = mu
    k_nat = 1.7
    e_nat = omega(k_nat, c=1.0, mu=m_nat)
    energy_mom_nat_error = abs(e_nat * e_nat - k_nat * k_nat - m_nat * m_nat)

    return {
        "omega_def_error": omega_def_error,
        "vg_deriv_error": vg_deriv_error,
        "product_error": product_error,
        "vp_display_error": vp_display_error,
        "vg_display_error": vg_display_error,
        "vp_approx_error": vp_approx_error,
        "vg_approx_error": vg_approx_error,
        "massless_vp_error": massless_vp_error,
        "massless_vg_error": massless_vg_error,
        "energy_mom_error": energy_mom_error,
        "energy_mom_nat_error": energy_mom_nat_error,
    }


CHECKS = (
    ("K1", "omega_def_error", 1e-12),
    ("K2", "vg_deriv_error", 1e-6),
    ("K3a", "product_error", 1e-12),
    ("K3b", "vp_display_error", 1e-12),
    ("K3c", "vg_display_error", 1e-12),
    ("K3d", "vp_approx_error", 5e-3),
    ("K3e", "vg_approx_error", 5e-3),
    ("K4a", "massless_vp_error", 1e-12),
    ("K4b", "massless_vg_error", 1e-12),
    ("K5a", "energy_mom_error", 1e-40),
    ("K5b", "energy_mom_nat_error", 1e-12),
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
