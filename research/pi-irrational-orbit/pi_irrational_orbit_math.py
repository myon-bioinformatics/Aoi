#!/usr/bin/env python3
"""Judge π-irrational orbit identities for z(θ)=e^{iθ}+e^{i π θ}.

Path does not close after integer periods that would close for rational
approximations; residual distance-to-closure for p/q≈π stays above a bound
while a nearby rational frequency closes within tol. Extends euler-formula
ideas without duplicating E1–E5. Pure complex / dynamical identity.
"""

from __future__ import annotations

import argparse
import cmath
import math
import sys


def z_of(theta: float, *, omega: float) -> complex:
    """z(θ) = e^{iθ} + e^{i ω θ}."""
    return cmath.exp(1j * theta) + cmath.exp(1j * omega * theta)


def closure_gap(omega: float, *, periods: int) -> float:
    """|z(T) - z(0)| after T = 2π · periods (first oscillator returns).

    For rational ω = p/q in lowest terms, both oscillators return after a
    common multiple of 2π; for irrational ω (e.g. π) the orbit is dense on
    an annulus and does not periodically close.
    """
    t = 2.0 * math.pi * periods
    return abs(z_of(t, omega=omega) - z_of(0.0, omega=omega))


def unit_row() -> dict[str, float]:
    # P1: with ω=π, after N full turns of the first factor the path does not
    # return to z(0)=2. Residual stays above a positive bound.
    # z(0)=2; z(2π N)= e^{i 2π N} + e^{i π · 2π N} = 1 + e^{i 2 π² N}
    # |1 + e^{i 2 π² N} - 2| = |e^{i 2 π² N} - 1| which is small only if
    # π² N is near-integer — for small N it stays O(1).
    gaps = [closure_gap(math.pi, periods=n) for n in (1, 2, 3, 5, 7)]
    irrational_min_gap = min(gaps)
    # Bound: must stay clearly open vs machine-closed rationals (≫ 1e-10)
    irrational_open_slack = irrational_min_gap - 1e-3  # >0 means all gaps > 1e-3

    # P2: rational approximation 22/7 ≈ π closes at periods multiple of 7
    # ω=22/7: e^{i (22/7) · 2π · 7} = e^{i 22 · 2π} = 1, so gap ≈ 0
    rational_gap = closure_gap(22.0 / 7.0, periods=7)
    # Nearby: true π at same period stays open
    pi_at_7 = closure_gap(math.pi, periods=7)
    # Rational closes within tol; π residual above bound
    rational_close_error = rational_gap  # expect ~0
    approx_separation = pi_at_7 - 0.05  # expect π gap >> rational gap

    # P3: denser winding vs rational Lissajous — sample many θ and compare
    # min pairwise return distance for ω=π vs ω=22/7 over a long window.
    # For rational, exact return occurs; for π, min gap over non-trivial
    # samples stays larger than machine noise but we check a structural
    # identity: fractional part of π·N never integer for N=1..M.
    frac_errs = []
    for n in range(1, 64):
        # π n mod 1 distance to nearest integer
        x = math.pi * n
        dist = abs(x - round(x))
        frac_errs.append(dist)
    # π is irrational ⇒ never hits integer; min distance over 1..63 stays > 0
    # Known: how well π is approximated — for n≤63, |π - p/n| > 1e-4 typically
    # Use a conservative floor.
    irrationality_floor = min(frac_errs) - 1e-4  # >0 ⇒ all frac distances > 1e-4

    # Optional Lissajous: rational ω=3/2 closes after 2 periods of first oscillator
    lissajous_gap = closure_gap(1.5, periods=2)

    return {
        "irrational_open_slack": irrational_open_slack,
        "rational_close_error": rational_close_error,
        "approx_separation": approx_separation,
        "irrationality_floor": irrationality_floor,
        "lissajous_close_error": lissajous_gap,
    }


CHECKS = (
    ("P1", "irrational_open_slack", 0.0, ">"),
    ("P2a", "rational_close_error", 1e-10, "<"),
    ("P2b", "approx_separation", 0.0, ">"),
    ("P3", "irrationality_floor", 0.0, ">"),
    ("P4", "lissajous_close_error", 1e-10, "<"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit, op in CHECKS:
        value = row[col]
        if op == "<":
            ok = value < limit
        else:
            ok = value > limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g}, op {op})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
