#!/usr/bin/env python3
"""Judge Faraday-induction calculus identities (stdlib only).

Registers flux Φ = B A cos θ and the time derivatives used by a generator
flux, a motional bar, and a still magnet. Physics closed forms
ε = −N dΦ/dt, B L v as an emf, solenoid L, and generator emf belong to
SciSeqInfSuites. This package checks the derivative identities only.
No SSIS cross-check: main has no Faraday-induction generator module.
"""

from __future__ import annotations

import argparse
import math
import sys


# Documented model parameters. Not read from a named video overlay.
B_FIELD = 0.40
AREA = 0.050
THETA = math.pi / 3.0
OMEGA = 5.0
N_TURNS = 12.0
T0 = 0.30
BAR_L = 0.25
SPEED = 1.5
X0 = 0.80


def flux_uniform(*, b_field: float, area: float, theta: float) -> float:
    return b_field * area * math.cos(theta)


def generator_flux(t: float, *, b_field: float, area: float, omega: float) -> float:
    return b_field * area * math.cos(omega * t)


def generator_flux_rate(t: float, *, b_field: float, area: float, omega: float) -> float:
    return -b_field * area * omega * math.sin(omega * t)


def signed_n_flux_rate(t: float, *, n_turns: float, b_field: float, area: float, omega: float) -> float:
    """−N dΦ/dt for generator flux B A cos(ω t)."""
    return n_turns * b_field * area * omega * math.sin(omega * t)


def motional_flux(x: float, *, b_field: float, length: float) -> float:
    return b_field * length * x


def fd_rate(fn, t: float, h: float = 1e-6) -> float:
    return (fn(t + h) - fn(t - h)) / (2.0 * h)


def unit_row() -> dict[str, float]:
    # FI1: Φ = B A cos θ; face-on BA, edge-on 0.
    phi = flux_uniform(b_field=B_FIELD, area=AREA, theta=THETA)
    flux_error = abs(phi - B_FIELD * AREA * math.cos(THETA))
    flux_error = max(
        flux_error,
        abs(flux_uniform(b_field=B_FIELD, area=AREA, theta=0.0) - B_FIELD * AREA),
        abs(flux_uniform(b_field=B_FIELD, area=AREA, theta=0.5 * math.pi)),
    )

    # FI2: d/dt [B A cos(ω t)] = − B A ω sin(ω t)
    def gen(t: float) -> float:
        return generator_flux(t, b_field=B_FIELD, area=AREA, omega=OMEGA)

    gen_rate_exact = generator_flux_rate(T0, b_field=B_FIELD, area=AREA, omega=OMEGA)
    generator_error = abs(fd_rate(gen, T0) - gen_rate_exact)
    generator_error = max(
        generator_error,
        abs(gen_rate_exact + B_FIELD * AREA * OMEGA * math.sin(OMEGA * T0)),
    )

    # FI3: after the minus sign, −N dΦ/dt = N B A ω sin(ω t)
    signed = signed_n_flux_rate(
        T0, n_turns=N_TURNS, b_field=B_FIELD, area=AREA, omega=OMEGA
    )
    signed_from_fd = -N_TURNS * fd_rate(gen, T0)
    signed_error = abs(signed - N_TURNS * B_FIELD * AREA * OMEGA * math.sin(OMEGA * T0))
    signed_error = max(signed_error, abs(signed_from_fd - signed))

    # FI4: motional flux B L x, dx/dt = v ⇒ dΦ/dt = B L v
    def moving_x(t: float) -> float:
        return X0 + SPEED * t

    def moving_flux(t: float) -> float:
        return motional_flux(moving_x(t), b_field=B_FIELD, length=BAR_L)

    motional_error = abs(fd_rate(moving_flux, T0) - B_FIELD * BAR_L * SPEED)
    motional_error = max(
        motional_error,
        abs(moving_flux(T0) - B_FIELD * BAR_L * moving_x(T0)),
    )

    # FI5: still magnet / still loop — flux constant, dΦ/dt = 0
    still_phi = flux_uniform(b_field=B_FIELD, area=AREA, theta=THETA)

    def still(_t: float) -> float:
        return still_phi

    still_error = abs(fd_rate(still, T0))
    still_error = max(still_error, abs(still(T0) - still(T0 + 0.25)))

    return {
        "flux_error": flux_error,
        "generator_error": generator_error,
        "signed_error": signed_error,
        "motional_error": motional_error,
        "still_error": still_error,
    }


CHECKS = (
    ("FI1", "flux_error", 1e-12),
    ("FI2", "generator_error", 1e-8),
    ("FI3", "signed_error", 1e-8),
    ("FI4", "motional_error", 1e-8),
    ("FI5", "still_error", 1e-12),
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
