#!/usr/bin/env python3
"""Judge hydrogen-orbital identities (stdlib; SSIS holds the closed form).

The moving-plane figure shows twenty real states with m >= 0. Radial nodes
are n-l-1. On the equator, states with l-m odd go blank. Optional --ssis
compares the SciSeqInfSuites closed form. No volume renderer. No animation.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


FIGURE_STATES = (
    (1, 0, 0),
    (2, 0, 0), (2, 1, 0), (2, 1, 1),
    (3, 0, 0), (3, 1, 0), (3, 1, 1), (3, 2, 0), (3, 2, 1), (3, 2, 2),
    (4, 0, 0), (4, 1, 0), (4, 1, 1), (4, 2, 0), (4, 2, 1),
    (4, 2, 2), (4, 3, 0), (4, 3, 1), (4, 3, 2), (4, 3, 3),
)


def radial_nodes(n: int, l: int) -> int:
    return n - l - 1


def equatorial_blank(l: int, m: int) -> bool:
    return (l - abs(m)) % 2 == 1


def unit_row() -> dict[str, float]:
    count_error = abs(len(FIGURE_STATES) - 20) + abs(len(set(FIGURE_STATES)) - 20)
    node_error = 0.0
    blank_error = 0.0
    for n, l, m in FIGURE_STATES:
        node_error = max(node_error, abs(radial_nodes(n, l) - (n - l - 1)))
        expected_blank = (l - m) % 2 == 1
        blank_error = max(blank_error, 0.0 if equatorial_blank(l, m) == expected_blank else 1.0)
    # (4,1,0) has two radial nodes; (4,3,3) has none; (2,1,0) is blank on the equator.
    node_error = max(node_error, abs(radial_nodes(4, 1) - 2), abs(radial_nodes(4, 3) - 0))
    blank_error = max(blank_error, 0.0 if equatorial_blank(1, 0) and not equatorial_blank(1, 1) else 1.0)
    blank_error = max(blank_error, 0.0 if equatorial_blank(2, 1) and not equatorial_blank(2, 2) else 1.0)
    return {
        "count_error": float(count_error),
        "node_error": node_error,
        "blank_error": blank_error,
    }


CHECKS = (
    ("HO1", "count_error", 1e-12),
    ("HO2", "node_error", 1e-12),
    ("HO3", "blank_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    path = ssis_root.resolve() / "ssislib" / "hydrogen_orbital_reference.py"
    if not path.is_file():
        return None, "missing SSIS module: " + str(path)
    parent = str(ssis_root.resolve())
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.hydrogen_orbital_reference as hydrogen  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS hydrogen orbital module: {exc}"
    return hydrogen, None


def ssis_error(hydrogen: Any) -> float:
    error = 0.0
    if tuple(hydrogen.FIGURE_STATES) != FIGURE_STATES:
        return math.inf
    for n, l, m in FIGURE_STATES:
        if hydrogen.radial_node_count(n, l) != radial_nodes(n, l):
            return math.inf
        if bool(hydrogen.equatorial_blank(n, l, m)) != equatorial_blank(l, m):
            return math.inf
        sample = hydrogen.hydrogen_wavefunction(n, l, m, 1.5, math.pi / 2.0, 0.4)
        if type(sample) not in (int, float) or not math.isfinite(sample):
            return math.inf
        if equatorial_blank(l, m):
            error = max(error, abs(sample))
    facts = hydrogen.hydrogen_orbital_facts()
    if (not isinstance(facts, dict)
            or facts.get("aoi_owns_identity_checks") is not True
            or facts.get("ssis_exposes_closed_form") is not True
            or facts.get("figure_state_count") != 20):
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
        hydrogen, reason = try_load_ssis(args.ssis)
        if hydrogen is None:
            print("FAIL HOX " + (reason or "SSIS unavailable"), file=sys.stderr)
            failed.append("HOX")
        else:
            value = ssis_error(hydrogen)
            ok = math.isfinite(value) and value < 1e-12
            print(f"{'OK' if ok else 'FAIL'} HOX ssis_error={value:.3e} (limit 1e-12)")
            if not ok:
                failed.append("HOX")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
