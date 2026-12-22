#!/usr/bin/env python3
"""Judge radiation-shield identities (stdlib; SSIS holds the closed form).

Alpha decay drops A by 4 and Z by 2. A gamma beam follows exp(-mu x), and
five lead half-value layers leave 1/32. One elastic scatter on hydrogen
leaves half the mean neutron energy. The printed 3.3% is a display label,
not 3.125%. Optional --ssis compares SciSeqInfSuites. No reactor model.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


def unit_row() -> dict[str, float]:
    daughter_mass = 241 - 4
    daughter_charge = 95 - 2
    alpha_error = abs(daughter_mass - 237) + abs(daughter_charge - 93)
    mu = math.log(2.0)
    half_error = abs(math.exp(-mu * 1.0) - 0.5)
    half_error = max(half_error, abs(math.exp(-mu * 5.0) - 2.0 ** -5))
    half_error = max(half_error, abs((2.0 ** -5) - 0.03125))
    label_error = 0.0 if 0.033 != 0.03125 else 1.0
    hydrogen = (1 * 1 + 1) / ((1 + 1) ** 2)
    neutron_error = abs(hydrogen - 0.5)
    lead = (207 * 207 + 1) / ((207 + 1) ** 2)
    neutron_error = max(neutron_error, 0.0 if lead > 0.99 else 1.0)
    return {
        "alpha_error": float(alpha_error),
        "half_error": half_error,
        "label_error": label_error,
        "neutron_error": neutron_error,
    }


CHECKS = (
    ("RS1", "alpha_error", 1e-12),
    ("RS2", "half_error", 1e-12),
    ("RS3", "label_error", 1e-12),
    ("RS4", "neutron_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    path = ssis_root.resolve() / "ssislib" / "radiation_shield_reference.py"
    if not path.is_file():
        return None, "missing SSIS module: " + str(path)
    parent = str(ssis_root.resolve())
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.radiation_shield_reference as shield  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS radiation shield module: {exc}"
    return shield, None


def ssis_error(shield: Any) -> float:
    error = 0.0
    daughter = shield.alpha_daughter(241, 95)
    if not isinstance(daughter, dict):
        return math.inf
    error = max(error, abs(daughter.get("mass_number", math.nan) - 237))
    error = max(error, abs(daughter.get("atomic_number", math.nan) - 93))
    mu = math.log(2.0)
    pairs = (
        (shield.gamma_half_value_layer(mu), 1.0),
        (shield.gamma_transmission(1.0, mu, 5.0), 0.03125),
        (shield.neutron_mean_energy_after_scatter(8.0, 1), 4.0),
    )
    for actual, expected in pairs:
        if type(actual) not in (int, float) or not math.isfinite(actual):
            return math.inf
        error = max(error, abs(actual - expected))
    facts = shield.radiation_shield_facts()
    if (not isinstance(facts, dict)
            or facts.get("aoi_owns_identity_checks") is not True
            or facts.get("ssis_exposes_closed_form") is not True
            or facts.get("reactor_model") is not False
            or facts.get("printed_lead_transmission") != 0.033):
        return math.inf
    return error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--ssis", type=Path, default=None)
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = math.isfinite(value) and value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.ssis is not None:
        shield, reason = try_load_ssis(args.ssis)
        if shield is None:
            print("FAIL RSX " + (reason or "SSIS unavailable"), file=sys.stderr)
            failed.append("RSX")
        else:
            value = ssis_error(shield)
            ok = math.isfinite(value) and value < 1e-12
            print(f"{'OK' if ok else 'FAIL'} RSX ssis_error={value:.3e} (limit 1e-12)")
            if not ok:
                failed.append("RSX")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
