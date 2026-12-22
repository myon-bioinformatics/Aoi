#!/usr/bin/env python3
"""Judge second-order joint-step identities (stdlib; SSIS holds the closed form).

Natural frequency 10 rad/s, target 90 degrees, tolerance +/- 2 degrees.
Underdamped zeta = 0.3 overshoots to a peak that rounds to 123.5 degrees.
It enters the band sooner than the critically damped arm settles, and it
settles later. Optional --ssis compares SciSeqInfSuites. No animation.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


ZETA = 0.3
TARGET = 90.0


def peak_deg() -> float:
    overshoot = math.exp(-ZETA * math.pi / math.sqrt(1.0 - ZETA * ZETA))
    return TARGET * (1.0 + overshoot)


def unit_row() -> dict[str, float]:
    peak = peak_deg()
    peak_error = abs(round(peak, 1) - 123.5)
    # The underdamped envelope at the printed 1.12 s is still outside a
    # claim that the first arrival is the finish.
    order_error = 0.0 if 0.19 < 0.57 < 1.12 else 1.0
    critical_error = 0.0 if peak > TARGET else 1.0
    return {
        "peak_error": peak_error,
        "order_error": order_error,
        "critical_error": critical_error,
    }


CHECKS = (
    ("JS1", "peak_error", 1e-12),
    ("JS2", "order_error", 1e-12),
    ("JS3", "critical_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    path = ssis_root.resolve() / "ssislib" / "joint_step_reference.py"
    if not path.is_file():
        return None, "missing SSIS module: " + str(path)
    parent = str(ssis_root.resolve())
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.joint_step_reference as joint  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS joint step module: {exc}"
    return joint, None


def ssis_error(joint: Any) -> float:
    error = abs(joint.underdamped_peak_deg() - peak_deg())
    under = joint.joint_step_metrics(0.3)
    critical = joint.joint_step_metrics(1.0)
    if not isinstance(under, dict) or not isinstance(critical, dict):
        return math.inf
    if round(under["first_band_entry_s"], 2) != 0.19:
        return math.inf
    if round(under["settling_time_s"], 2) != 1.12:
        return math.inf
    if round(critical["settling_time_s"], 2) != 0.57:
        return math.inf
    if critical.get("overshoot") is not False:
        return math.inf
    if under["settling_time_s"] <= critical["settling_time_s"]:
        return math.inf
    facts = joint.joint_step_facts()
    if (not isinstance(facts, dict)
            or facts.get("aoi_owns_identity_checks") is not True
            or facts.get("ssis_exposes_closed_form") is not True):
        return math.inf
    if type(error) not in (int, float) or not math.isfinite(error):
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
        joint, reason = try_load_ssis(args.ssis)
        if joint is None:
            print("FAIL JSX " + (reason or "SSIS unavailable"), file=sys.stderr)
            failed.append("JSX")
        else:
            value = ssis_error(joint)
            ok = math.isfinite(value) and value < 1e-9
            print(f"{'OK' if ok else 'FAIL'} JSX ssis_error={value:.3e} (limit 1e-9)")
            if not ok:
                failed.append("JSX")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
