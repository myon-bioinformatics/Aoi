#!/usr/bin/env python3
"""Judge pre-registered Bernoulli math propositions against SSIS numbers.

Stdlib only. Does not run FFSS. Does not invent physics beyond SSIS.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path


def load_ssis(ssis_root: Path):
    path = ssis_root / "ssislib" / "bernoulli_potential_flow_reference.py"
    if not path.is_file():
        raise SystemExit(f"missing SSIS reference: {path}")
    spec = importlib.util.spec_from_file_location("aoi_ssis_bernoulli", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def unit_row(ref) -> dict[str, float]:
    rho = 1.225
    u = 1.0
    a = 1.0
    p_inf = 101325.0
    head = ref.bernoulli_head(p_inf, u, 0.0, density_kg_m3=rho)
    v_eq = ref.cylinder_surface_speed(math.pi / 2, freestream_mps=u, radius_m=a)
    p_eq = ref.pressure_from_bernoulli(head, v_eq, 0.0, density_kg_m3=rho)
    head_residual = ref.streamline_head_residual(
        [
            {"pressure_pa": p_inf, "speed_mps": u, "height_m": 0.0},
            {"pressure_pa": p_eq, "speed_mps": v_eq, "height_m": 0.0},
        ],
        density_kg_m3=rho,
    )
    cp = ref.pressure_coefficient(v_eq, u)
    cp_identity_error = abs(cp - (1.0 - (v_eq / u) ** 2))
    stag = ref.cylinder_surface_cp(0.0, freestream_mps=u, radius_m=a)
    equ = ref.cylinder_surface_cp(math.pi / 2, freestream_mps=u, radius_m=a)
    forces = ref.cylinder_force_coefficients(
        freestream_mps=u, radius_m=a, circulation_m2_s=0.0, samples=512
    )
    gamma = 2.5
    lift = ref.kutta_joukowski_lift(
        freestream_mps=u, circulation_m2_s=gamma, density_kg_m3=rho
    )
    return {
        "head_residual_pa": head_residual,
        "cp_identity_error": cp_identity_error,
        "stagnation_cp_error": abs(stag - 1.0),
        "equator_cp_error": abs(equ + 3.0),
        "drag_abs": abs(forces["drag_coefficient"]),
        "kj_lift_error": abs(lift - rho * u * gamma),
    }


CHECKS = (
    ("B1", "head_residual_pa", 1e-9),
    ("B2", "cp_identity_error", 1e-12),
    ("B3a", "stagnation_cp_error", 1e-12),
    ("B3b", "equator_cp_error", 1e-12),
    ("B4", "drag_abs", 1e-9),
    ("B5", "kj_lift_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssis", type=Path, required=True, help="SciSeqInfSuites checkout")
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    ref = load_ssis(args.ssis.resolve())
    row = unit_row(ref)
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
