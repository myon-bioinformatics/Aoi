#!/usr/bin/env python3
"""Judge pre-registered concentration-formula math propositions (stdlib only).

No chemistry tables. No SSIS. No FFSS. Pure algebraic identities among
molarity, molality, mole fraction, and mass percent.
"""

from __future__ import annotations

import argparse
import sys


def unit_row() -> dict[str, float]:
    # Fixed pure-math sample (no substance names, no lookup tables).
    n_solute = 0.25  # mol
    v_solution_l = 0.5  # L
    mass_solvent_kg = 0.4  # kg
    n_a = 0.12
    n_b = 0.18
    mass_solute = 18.0  # arbitrary mass unit; ratios only
    mass_solvent = 82.0
    mass_solution = mass_solute + mass_solvent

    molarity = n_solute / v_solution_l
    molality = n_solute / mass_solvent_kg
    mole_fraction_a = n_a / (n_a + n_b)
    mass_percent = 100.0 * mass_solute / mass_solution

    molarity_error = abs(molarity - 0.5)
    molality_error = abs(molality - 0.625)
    mole_fraction_error = abs(mole_fraction_a - 0.4)
    mass_percent_error = abs(mass_percent - 18.0)

    mole_sum = n_a + n_b
    mole_fraction_sum_error = abs(mole_fraction_a + (n_b / mole_sum) - 1.0)
    mass_conservation_error = abs((mass_solute + mass_solvent) - mass_solution)

    # Under constant density ρ: mass% = 100 * (M * M_w) / ρ and inverse.
    rho = 1000.0  # mass / volume (same units as M * M_w)
    m_w = 36.0  # mass / mol
    mass_pct_from_m = 100.0 * (molarity * m_w) / rho
    m_from_mass_pct = (mass_pct_from_m / 100.0) * rho / m_w
    density_bridge_error = abs(m_from_mass_pct - molarity)

    return {
        "molarity_error": molarity_error,
        "molality_error": molality_error,
        "mole_fraction_error": mole_fraction_error,
        "mass_percent_error": mass_percent_error,
        "mole_fraction_sum_error": mole_fraction_sum_error,
        "mass_conservation_error": mass_conservation_error,
        "density_bridge_error": density_bridge_error,
    }


CHECKS = (
    ("C1", "molarity_error", 1e-12),
    ("C2", "molality_error", 1e-12),
    ("C3", "mole_fraction_error", 1e-12),
    ("C4", "mass_percent_error", 1e-12),
    ("C5a", "mole_fraction_sum_error", 1e-12),
    ("C5b", "mass_conservation_error", 1e-12),
    ("C6", "density_bridge_error", 1e-12),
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
