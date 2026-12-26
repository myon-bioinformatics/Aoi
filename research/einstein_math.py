#!/usr/bin/env python3
"""Judge pre-registered Einstein math propositions against SSIS numbers.

Uses SSIS closed forms and SSIS numerical calculus (derivative / Simpson).
Stdlib only. Does not run FFSS. Does not invent GR solvers beyond SSIS.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from aoi_paths import load_ssis as _load_ssis, report_checks  # noqa: E402


def load_ssis(ssis_root: Path):
    modules, reason = _load_ssis(ssis_root, "einstein_gr_reference", "calculus")
    if reason:
        raise SystemExit(reason)
    return modules["einstein_gr_reference"], modules["calculus"]


def unit_row(ref, calculus) -> dict[str, float]:
    beta = 0.6
    factor = ref.lorentz_time_factor(beta)
    mass = 1.0e30
    rs = ref.schwarzschild_radius_m(mass)
    rsh = ref.schwarzschild_shadow_radius_m(mass)
    ratio = ref.shadow_over_horizon_ratio()
    catalog = ref.prediction_catalog()
    unconfirmed = sum(1 for row in catalog if row["status"] == "unconfirmed")

    # E5: τ = ∫_0^T √(1−β²) dt equals proper_time(T, β) for constant β.
    t_end = 10.0
    integrated = calculus.integrate_simpson(
        lambda _t, b=beta: ref.lorentz_time_factor(b),
        0.0,
        t_end,
        steps=64,
    )
    proper = ref.proper_time(t_end, beta)

    # E6: d/dβ √(1−β²) = −β / √(1−β²) via central difference vs closed form.
    numeric = calculus.derivative(ref.lorentz_time_factor, beta, h=1e-7)
    analytic = -beta / factor

    return {
        "lorentz_factor_error": abs(factor - math.sqrt(1.0 - beta * beta)),
        "horizon_identity_error": abs(
            rs - 2.0 * ref.G_NEWTON * mass / (ref.C_MPS * ref.C_MPS)
        ),
        "shadow_ratio_error": abs(rsh / rs - ratio) + abs(ratio - math.sqrt(27.0) / 2.0),
        "unconfirmed_count": float(unconfirmed),
        "proper_time_integral_error": abs(integrated - proper),
        "lorentz_derivative_error": abs(numeric - analytic),
    }


CHECKS = (
    ("E1", "lorentz_factor_error", 1e-12, "<"),
    ("E2", "horizon_identity_error", 1e-12, "<"),
    ("E3", "shadow_ratio_error", 1e-12, "<"),
    ("E4", "unconfirmed_count", 2.0, "=="),
    ("E5", "proper_time_integral_error", 1e-10, "<"),
    ("E6", "lorentz_derivative_error", 1e-6, "<"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssis", type=Path, required=True, help="SciSeqInfSuites checkout")
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    ref, calculus = load_ssis(args.ssis.resolve())
    row = unit_row(ref, calculus)
    return report_checks(row, CHECKS, check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
