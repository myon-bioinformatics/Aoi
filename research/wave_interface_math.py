#!/usr/bin/env python3
"""Judge normal-incidence and ideal area-lever identities (stdlib only).

The request came from a hearing explainer, not from a measurement.
The registered formulas stay generic:

Z = rho c
R = (Z2 - Z1) / (Z2 + Z1)
T = 2 Z2 / (Z2 + Z1) = 1 + R
tau = 4 Z1 Z2 / (Z1 + Z2)^2
R^2 + tau = 1
p_out / p_in = (A_in / A_out) * (a_in / a_out)

A flat air-water sample is only a numerical check of those identities.
Closed forms live in SciSeqInfSuites. Optional --ssis compares those
values. Aoi owns the registered propositions and the stdlib --check.
No animation. No FFSS.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


# Air and water sample used only to exercise the generic identities.
AIR_DENSITY = 1.204
AIR_SPEED = 343.0
WATER_DENSITY = 998.0
WATER_SPEED = 1482.0
IMPEDANCE_PAIRS = (
    (400.0, 400.0),
    (413.0, 1.48e6),
    (1.48e6, 413.0),
    (1.0, 2.0),
    (50.0, 75.0),
)
LEVER_CASES = (
    (4.0, 2.0, 1.0, 1.0),
    (3.0, 3.0, 1.3, 1.0),
    (69.0, 3.4, 1.3, 1.0),
    (2.5, 5.0, 4.0, 2.0),
)

# SciSeqInfSuites branch head that adds the closed forms.
SSIS_WAVE_SHA = "8dab807d828e2c1776526c03f3321c9da9b3ed59"


def _finite_positive(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number) or number <= 0.0:
        raise ValueError(f"{name} must be a positive finite number")
    return number


def characteristic_impedance(density: float, sound_speed: float) -> float:
    """Z = rho c."""
    return _finite_positive(density, "density") * _finite_positive(sound_speed, "sound_speed")


def pressure_reflection(z1: float, z2: float) -> float:
    """R = (Z2 - Z1) / (Z2 + Z1)."""
    left = _finite_positive(z1, "z1")
    right = _finite_positive(z2, "z2")
    return (right - left) / (right + left)


def pressure_transmission(z1: float, z2: float) -> float:
    """T = 2 Z2 / (Z2 + Z1)."""
    left = _finite_positive(z1, "z1")
    right = _finite_positive(z2, "z2")
    return 2.0 * right / (right + left)


def intensity_transmission(z1: float, z2: float) -> float:
    """tau = 4 Z1 Z2 / (Z1 + Z2)^2."""
    left = _finite_positive(z1, "z1")
    right = _finite_positive(z2, "z2")
    total = left + right
    return 4.0 * left * right / (total * total)


def area_lever_pressure_ratio(area_in: float, area_out: float, arm_in: float, arm_out: float) -> float:
    """p_out / p_in = (A_in / A_out) * (a_in / a_out)."""
    return (
        _finite_positive(area_in, "area_in")
        / _finite_positive(area_out, "area_out")
        * _finite_positive(arm_in, "arm_in")
        / _finite_positive(arm_out, "arm_out")
    )


def unit_row() -> dict[str, float]:
    # WI1: R = (Z2 - Z1) / (Z2 + Z1), and Z = rho c.
    reflection_error = 0.0
    z_air = characteristic_impedance(AIR_DENSITY, AIR_SPEED)
    z_water = characteristic_impedance(WATER_DENSITY, WATER_SPEED)
    reflection_error = max(reflection_error, abs(z_air - AIR_DENSITY * AIR_SPEED))
    reflection_error = max(reflection_error, abs(z_water - WATER_DENSITY * WATER_SPEED))
    for z1, z2 in IMPEDANCE_PAIRS + ((z_air, z_water),):
        closed = (z2 - z1) / (z2 + z1)
        reflection_error = max(reflection_error, abs(pressure_reflection(z1, z2) - closed))

    # WI2: T = 2 Z2 / (Z2 + Z1) = 1 + R.
    transmission_error = 0.0
    for z1, z2 in IMPEDANCE_PAIRS + ((z_air, z_water),):
        transmitted = pressure_transmission(z1, z2)
        transmission_error = max(transmission_error, abs(transmitted - 2.0 * z2 / (z2 + z1)))
        transmission_error = max(
            transmission_error, abs(transmitted - (1.0 + pressure_reflection(z1, z2)))
        )

    # WI3: tau = 4 Z1 Z2 / (Z1 + Z2)^2 and R^2 + tau = 1.
    # Also tau = (Z1 / Z2) T^2 for the same amplitude convention.
    intensity_error = 0.0
    for z1, z2 in IMPEDANCE_PAIRS + ((z_air, z_water),):
        tau = intensity_transmission(z1, z2)
        reflected = pressure_reflection(z1, z2)
        transmitted = pressure_transmission(z1, z2)
        intensity_error = max(intensity_error, abs(tau - 4.0 * z1 * z2 / (z1 + z2) ** 2))
        intensity_error = max(intensity_error, abs(reflected * reflected + tau - 1.0))
        intensity_error = max(intensity_error, abs(tau - (z1 / z2) * transmitted * transmitted))

    # WI4: swapping the two media leaves tau unchanged.
    swap_error = 0.0
    for z1, z2 in IMPEDANCE_PAIRS + ((z_air, z_water),):
        swap_error = max(
            swap_error, abs(intensity_transmission(z1, z2) - intensity_transmission(z2, z1))
        )

    # WI5: equal impedances transmit all intensity.
    match_error = 0.0
    for impedance in (1.0, 413.0, 1.48e6):
        match_error = max(match_error, abs(pressure_reflection(impedance, impedance)))
        match_error = max(match_error, abs(pressure_transmission(impedance, impedance) - 1.0))
        match_error = max(match_error, abs(intensity_transmission(impedance, impedance) - 1.0))

    # WI6: ideal area-lever pressure ratio and the moment identity.
    lever_error = 0.0
    pressure_in = 2.0
    for area_in, area_out, arm_in, arm_out in LEVER_CASES:
        ratio = area_lever_pressure_ratio(area_in, area_out, arm_in, arm_out)
        closed = (area_in / area_out) * (arm_in / arm_out)
        lever_error = max(lever_error, abs(ratio - closed))
        pressure_out = pressure_in * ratio
        lever_error = max(
            lever_error,
            abs((pressure_out * area_out) * arm_out - (pressure_in * area_in) * arm_in),
        )
    equal_arms = area_lever_pressure_ratio(4.0, 2.0, 1.0, 1.0)
    equal_areas = area_lever_pressure_ratio(3.0, 3.0, 1.3, 1.0)
    lever_error = max(lever_error, abs(equal_arms - 2.0))
    lever_error = max(lever_error, abs(equal_areas - 1.3))

    return {
        "reflection_error": reflection_error,
        "transmission_error": transmission_error,
        "intensity_error": intensity_error,
        "swap_error": swap_error,
        "match_error": match_error,
        "lever_error": lever_error,
    }


CHECKS = (
    ("WI1", "reflection_error", 1e-12),
    ("WI2", "transmission_error", 1e-12),
    ("WI3", "intensity_error", 1e-12),
    ("WI4", "swap_error", 1e-12),
    ("WI5", "match_error", 1e-12),
    ("WI6", "lever_error", 1e-12),
)

SSIS_CHECKS = (
    ("WIX1", "ssis_impedance_error", 1e-12),
    ("WIX2", "ssis_interface_error", 1e-12),
    ("WIX3", "ssis_lever_error", 1e-12),
    ("WIX4", "ssis_facts_error", 1e-15),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, Any | None, str | None]:
    """Load the two SSIS closed-form modules, or explain why not."""
    root = ssis_root.resolve()
    interface_path = root / "ssislib" / "wave_interface_reference.py"
    lever_path = root / "ssislib" / "ideal_area_lever_reference.py"
    missing = [str(path) for path in (interface_path, lever_path) if not path.is_file()]
    if missing:
        return None, None, "missing SSIS module: " + ", ".join(missing)
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.ideal_area_lever_reference as lever  # noqa: WPS433
        import ssislib.wave_interface_reference as interface  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, None, f"failed to load SSIS wave-interface modules: {exc}"
    return interface, lever, None


def ssis_crosscheck_row(interface: Any, lever: Any) -> dict[str, float]:
    """Compare Aoi identities with the SSIS closed forms."""
    errors: dict[str, float] = {}
    try:
        impedance_error = abs(
            float(interface.characteristic_impedance(AIR_DENSITY, AIR_SPEED))
            - characteristic_impedance(AIR_DENSITY, AIR_SPEED)
        )
        errors["ssis_impedance_error"] = impedance_error
    except Exception as exc:  # noqa: BLE001
        errors["ssis_impedance_error"] = float("nan")
        print(f"warn SSIS impedance: {exc}", file=sys.stderr)

    try:
        interface_error = 0.0
        z_air = characteristic_impedance(AIR_DENSITY, AIR_SPEED)
        z_water = characteristic_impedance(WATER_DENSITY, WATER_SPEED)
        for z1, z2 in IMPEDANCE_PAIRS + ((z_air, z_water),):
            row = interface.normal_incidence_interface(z1, z2)
            interface_error = max(
                interface_error, abs(float(row["pressure_reflection"]) - pressure_reflection(z1, z2))
            )
            interface_error = max(
                interface_error,
                abs(float(row["pressure_transmission"]) - pressure_transmission(z1, z2)),
            )
            interface_error = max(
                interface_error,
                abs(float(row["intensity_transmission"]) - intensity_transmission(z1, z2)),
            )
        errors["ssis_interface_error"] = interface_error
    except Exception as exc:  # noqa: BLE001
        errors["ssis_interface_error"] = float("nan")
        print(f"warn SSIS interface: {exc}", file=sys.stderr)

    try:
        lever_error = 0.0
        for area_in, area_out, arm_in, arm_out in LEVER_CASES:
            row = lever.ideal_area_lever_pressure_ratio(
                area_in, area_out, arm_in=arm_in, arm_out=arm_out
            )
            lever_error = max(
                lever_error,
                abs(
                    float(row["pressure_ratio"])
                    - area_lever_pressure_ratio(area_in, area_out, arm_in, arm_out)
                ),
            )
        errors["ssis_lever_error"] = lever_error
    except Exception as exc:  # noqa: BLE001
        errors["ssis_lever_error"] = float("nan")
        print(f"warn SSIS lever: {exc}", file=sys.stderr)

    try:
        facts_error = 0.0
        for facts in (interface.wave_interface_facts(), lever.ideal_area_lever_facts()):
            if not facts.get("aoi_owns_identity_checks") or not facts.get("ssis_exposes_closed_form"):
                facts_error = max(facts_error, 1.0)
        errors["ssis_facts_error"] = facts_error
    except Exception as exc:  # noqa: BLE001
        errors["ssis_facts_error"] = float("nan")
        print(f"warn SSIS facts: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with the wave-interface and area-lever modules "
            f"(optional; branch head {SSIS_WAVE_SHA[:8]})"
        ),
    )
    args = parser.parse_args(argv)
    row = unit_row()
    checks: list[tuple[str, str, float]] = list(CHECKS)

    if args.ssis is not None:
        interface, lever, reason = try_load_ssis(args.ssis)
        if reason:
            print(f"skip/partial SSIS: {reason}")
        elif interface is not None and lever is not None:
            cross = ssis_crosscheck_row(interface, lever)
            row.update(cross)
            matched = 0
            for item in SSIS_CHECKS:
                if item[1] in cross:
                    checks.append(item)
                    matched += 1
            if matched == 0:
                print("skip/partial SSIS: wave-interface modules have no comparable names")

    failed = []
    for pid, col, limit in checks:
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
