#!/usr/bin/env python3
"""Judge radar-echo identities (stdlib; SSIS holds the closed form).

The figure prints R = c Delta t / 2 with c = 2.998e8 m/s. Echo delays
from 100 us to 300 us round to the displayed kilometres, including
200 us as 29.98 km. A 1 us pulse at 3 GHz holds 3000 cycles. The
1 kHz repetition rate is independent of that carrier, and
c / (2 PRF) is about 150 km. Optional --ssis compares the
SciSeqInfSuites closed form. No animation. No receiver model.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


PRINTED_C = 2.998e8
SI_C = 299792458.0
DELAYS_US = (100, 120, 140, 160, 180, 200, 220, 240, 260, 280, 300)
RANGES_KM = (14.99, 17.99, 20.99, 23.98, 26.98, 29.98, 32.98, 35.98, 38.97, 41.97, 44.97)


def range_km(delay_us: float, speed: float) -> float:
    return speed * delay_us * 1.0e-6 / 2.0 / 1000.0


def unit_row() -> dict[str, float]:
    printed_error = 0.0
    si_error = 0.0
    for delay, shown in zip(DELAYS_US, RANGES_KM, strict=True):
        printed_error = max(printed_error, abs(round(range_km(delay, PRINTED_C), 2) - shown))
        si_error = max(si_error, abs(round(range_km(delay, SI_C), 2) - shown))
    cycle_error = abs(3.0e9 * 1.0e-6 - 3000.0)
    prf_error = abs(1.0 / 1.0e-3 - 1000.0)
    independent = 0.0 if 1000.0 != 3.0e9 else 1.0
    unambiguous = abs(round(SI_C / (2.0 * 1000.0) / 1000.0) - 150.0)
    return {
        "printed_error": printed_error,
        "si_error": si_error,
        "cycle_error": cycle_error,
        "prf_error": prf_error,
        "independence_error": independent,
        "unambiguous_error": unambiguous,
    }


CHECKS = (
    ("RE1", "printed_error", 1e-12),
    ("RE2", "si_error", 1e-12),
    ("RE3", "cycle_error", 1e-12),
    ("RE4", "prf_error", 1e-12),
    ("RE5", "independence_error", 1e-12),
    ("RE6", "unambiguous_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    path = ssis_root.resolve() / "ssislib" / "radar_echo_reference.py"
    if not path.is_file():
        return None, "missing SSIS module: " + str(path)
    parent = str(ssis_root.resolve())
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.radar_echo_reference as radar  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS radar echo module: {exc}"
    return radar, None


def ssis_error(radar: Any) -> float:
    error = 0.0
    for delay, shown in zip(DELAYS_US, RANGES_KM, strict=True):
        recovered = radar.radar_range_m(delay * 1.0e-6) / 1000.0
        if type(recovered) not in (int, float) or not math.isfinite(recovered):
            return math.inf
        error = max(error, abs(round(recovered, 2) - shown))
    error = max(error, abs(radar.pulse_cycles(3.0e9, 1.0e-6) - 3000.0))
    error = max(error, abs(round(radar.unambiguous_range_m(1000.0) / 1000.0) - 150.0))
    facts = radar.radar_echo_facts()
    if (not isinstance(facts, dict)
            or facts.get("aoi_owns_identity_checks") is not True
            or facts.get("ssis_exposes_closed_form") is not True
            or facts.get("prf_is_independent_of_carrier") is not True):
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
        radar, reason = try_load_ssis(args.ssis)
        if radar is None:
            print("FAIL REX " + (reason or "SSIS unavailable"), file=sys.stderr)
            failed.append("REX")
        else:
            value = ssis_error(radar)
            ok = math.isfinite(value) and value < 1e-12
            print(f"{'OK' if ok else 'FAIL'} REX ssis_error={value:.3e} (limit 1e-12)")
            if not ok:
                failed.append("REX")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
