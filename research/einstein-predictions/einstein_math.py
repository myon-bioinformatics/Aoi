#!/usr/bin/env python3
"""Judge pre-registered Einstein math propositions against SSIS numbers.

Stdlib only. Does not run FFSS. Does not invent GR solvers beyond SSIS.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path


def load_ssis(ssis_root: Path):
    path = ssis_root / "ssislib" / "einstein_gr_reference.py"
    if not path.is_file():
        raise SystemExit(f"missing SSIS reference: {path}")
    spec = importlib.util.spec_from_file_location("aoi_ssis_einstein", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def unit_row(ref) -> dict[str, float]:
    beta = 0.6
    factor = ref.lorentz_time_factor(beta)
    mass = 1.0e30
    rs = ref.schwarzschild_radius_m(mass)
    rsh = ref.schwarzschild_shadow_radius_m(mass)
    ratio = ref.shadow_over_horizon_ratio()
    catalog = ref.prediction_catalog()
    unconfirmed = sum(1 for row in catalog if row["status"] == "unconfirmed")
    return {
        "lorentz_factor_error": abs(factor - math.sqrt(1.0 - beta * beta)),
        "horizon_identity_error": abs(
            rs - 2.0 * ref.G_NEWTON * mass / (ref.C_MPS * ref.C_MPS)
        ),
        "shadow_ratio_error": abs(rsh / rs - ratio) + abs(ratio - math.sqrt(27.0) / 2.0),
        "unconfirmed_count": float(unconfirmed),
    }


CHECKS = (
    ("E1", "lorentz_factor_error", 1e-12, "<"),
    ("E2", "horizon_identity_error", 1e-12, "<"),
    ("E3", "shadow_ratio_error", 1e-12, "<"),
    ("E4", "unconfirmed_count", 2.0, "=="),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssis", type=Path, required=True, help="SciSeqInfSuites checkout")
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    ref = load_ssis(args.ssis.resolve())
    row = unit_row(ref)
    failed = []
    for pid, col, limit, op in CHECKS:
        value = row[col]
        ok = value < limit if op == "<" else value == limit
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
