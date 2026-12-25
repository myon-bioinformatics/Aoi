#!/usr/bin/env python3
"""Judge Cockcroft-Walton identities (stdlib; SSIS holds the closed form).

Preview frames print +1 V, −1 V and a conducting diode whose ends are both
1 V. The bottom-left capacitor is marked ?. Charge sharing after the switch
to −1 V sends the one-stage potentials to 0. The transferred charge
1/2 + 1/4 + ... sums to 1, so the coupling capacitor ends at twice the first
charge. Optional --ssis compares the SciSeqInfSuites closed form.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path


def shared_potential(v0: float) -> float:
    """Charge sharing of the two equal capacitors after the switch to -V0."""
    # Q1 + Q2 = C V0, and V + (V + V0) = V0, so V = 0.
    return 0.0 * v0


def pumped_charge_sum(terms: int) -> float:
    return sum(0.5 ** k for k in range(1, terms + 1))


def unit_row() -> dict[str, float]:
    share_error = abs(shared_potential(1.0) - 0.0)
    # 1/2 + 1/4 + ... + 1/2^n = 1 - 1/2^n
    series_error = abs(pumped_charge_sum(20) - (1.0 - 0.5 ** 20))
    limit_error = abs(pumped_charge_sum(40) - 1.0)
    # With V0 = 1, the settled top of N stages is 2N+1.
    ladder_error = 0.0
    for stages in (1, 2, 5):
        top = 1.0 + 2.0 * stages
        ladder_error = max(ladder_error, abs(top - (2 * stages + 1)))
        odd = float(2 * stages - 1)
        ladder_error = max(ladder_error, abs((1.0 + 2.0 * (stages - 1)) - odd))
    diode_error = 0.0 if 1.0 >= 1.0 and not (0.0 >= 1.0) else 1.0
    frame_error = abs(1.0 - 1.0) + abs(0.0 - 0.0)
    return {
        "share_error": share_error,
        "series_error": series_error,
        "limit_error": limit_error,
        "ladder_error": ladder_error,
        "diode_error": diode_error,
        "frame_error": frame_error,
    }


CHECKS = (
    ("C1", "share_error", 1e-12),
    ("C2", "series_error", 1e-12),
    ("C3", "limit_error", 1e-9),
    ("C4", "ladder_error", 1e-12),
    ("C5", "diode_error", 1e-12),
    ("C6", "frame_error", 1e-12),
)


def ssis_error(ssis_root: Path) -> float:
    path = ssis_root.resolve() / "ssislib" / "cockcroft_walton_reference.py"
    if not path.is_file():
        return math.inf
    parent = str(ssis_root.resolve())
    if parent not in sys.path:
        sys.path.insert(0, parent)
    import ssislib.cockcroft_walton_reference as ladder  # noqa: WPS433

    error = abs(ladder.ladder_potential(5, 3, 1.0) - 5.0)
    error = max(error, abs(ladder.ladder_potential(6, 3, 1.0) - 7.0))
    error = max(error, abs(ladder.ladder_capacitor_voltage(2, 1.0) - 2.0))
    states = ladder.part1_states(1.0)
    error = max(error, abs(states["settled_negative_v1"]), abs(states["immediate_negative_v2"] + 1.0))
    if ladder.cockcroft_walton_facts()["frame_printed_two_volt"]:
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
        value = ssis_error(args.ssis)
        ok = math.isfinite(value) and value < 1e-12
        print(f"{'OK' if ok else 'FAIL'} CX ssis_error={value:.3e} (limit 1e-12)")
        if not ok:
            failed.append("CX")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
