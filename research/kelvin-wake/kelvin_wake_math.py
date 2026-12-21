#!/usr/bin/env python3
"""Judge Kelvin wake identities (stdlib; SSIS holds the closed form).

Deep-water transverse waves that keep pace with a disturbance at speed U
have wavelength lambda = 2 pi U^2 / g. Doubling U quadruples lambda.
The ideal wake half-angle is arcsin(1/3). The printed table
23.1 m, 41.0 m, 64.0 m matches g = 9.81 m/s^2. Optional --ssis compares
the SciSeqInfSuites closed form. No animation. No free-surface solver.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


PRINTED_G = 9.81
SPEEDS = (6.0, 8.0, 10.0)
PRINTED = (23.1, 41.0, 64.0)
def wavelength(speed: float, gravity: float = PRINTED_G) -> float:
    return 2.0 * math.pi * speed * speed / gravity


def unit_row() -> dict[str, float]:
    printed_error = 0.0
    for speed, shown in zip(SPEEDS, PRINTED, strict=True):
        printed_error = max(printed_error, abs(round(wavelength(speed), 1) - shown))
    double_error = abs(wavelength(12.0) - 4.0 * wavelength(6.0))
    angle = math.asin(1.0 / 3.0)
    angle_error = abs(math.sin(angle) - 1.0 / 3.0)
    angle_error = max(angle_error, abs(math.degrees(angle) - 19.47122063449069))
    return {
        "printed_error": printed_error,
        "double_error": double_error,
        "angle_error": angle_error,
    }


CHECKS = (
    ("KW1", "printed_error", 1e-12),
    ("KW2", "double_error", 1e-12),
    ("KW3", "angle_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    path = ssis_root.resolve() / "ssislib" / "kelvin_wake_reference.py"
    if not path.is_file():
        return None, "missing SSIS module: " + str(path)
    parent = str(ssis_root.resolve())
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.kelvin_wake_reference as kelvin  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS Kelvin wake module: {exc}"
    return kelvin, None


def ssis_error(kelvin: Any) -> float:
    error = 0.0
    pairs = [
        (kelvin.deep_water_transverse_wavelength(speed, gravity_mps2=PRINTED_G),
         wavelength(speed))
        for speed in SPEEDS
    ]
    pairs.append((kelvin.kelvin_wake_half_angle(), math.asin(1.0 / 3.0)))
    for actual, expected in pairs:
        try:
            if type(actual) not in (int, float) or not math.isfinite(actual):
                return math.inf
            error = max(error, abs(actual - expected))
        except OverflowError:
            return math.inf
    facts = kelvin.kelvin_wake_facts()
    if (not isinstance(facts, dict)
            or facts.get("aoi_owns_identity_checks") is not True
            or facts.get("ssis_exposes_closed_form") is not True):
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
        kelvin, reason = try_load_ssis(args.ssis)
        if kelvin is None:
            print("FAIL KWX " + (reason or "SSIS unavailable"), file=sys.stderr)
            failed.append("KWX")
        else:
            value = ssis_error(kelvin)
            ok = math.isfinite(value) and value < 1e-12
            print(f"{'OK' if ok else 'FAIL'} KWX ssis_error={value:.3e} (limit 1e-12)")
            if not ok:
                failed.append("KWX")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
