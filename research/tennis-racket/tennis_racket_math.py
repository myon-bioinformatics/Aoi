#!/usr/bin/env python3
"""Judge tennis-racket / intermediate-axis identities (math side).

Source: https://x.com/matharium/status/2134322616655626269

Printed inertias I1=0.42, I2=0.75, I3=1.15. Axis 2 is intermediate and
unstable; axes 1 and 3 are stable. Torque-free Euler equations linearize
to δ̈ = ((I2−I1)(I3−I2)/(I1 I3)) ω² δ. At 2 turns/s, ω=4π and
λ≈6.569 s⁻¹, printed as 6.5. The overlay prints flips every 1.7 s.
The caption's 1% nudge is not a video overlay and is not registered.
Conservation of |L| and rotational energy is checked as a derivative
identity of the torque-free Euler equations. Physics closed forms stay
in SciSeqInfSuites: Euler RHS / kinetic energy in
rigid_body_6dof_reference, and intermediate-axis growth in
tennis_racket_reference (PR #317 merge 6c779478; blob matches head 2b32adb6).
Aoi does not own those closed forms. Does not duplicate
research/six-dof-rigid-body D1–D6.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any


I1 = 0.42
I2 = 0.75
I3 = 1.15
TURNS_PER_S = 2.0
OMEGA = 2.0 * math.pi * TURNS_PER_S  # 4π rad/s
PRINTED_LAMBDA = 6.5
PRINTED_FLIP_S = 1.7
DERIVED_LAMBDA = 6.569363062410023

# Optional --ssis pin: SciSeqInfSuites PR #317 merge on main.
# tennis_racket_reference.py blob matches PR head
# 2b32adb6fa77b4a42584640c74b330640bbe6099. --ssis still loads whatever
# checkout is given.
SSIS_RIGID_BODY_SHA = "6c779478ede2e193354f17b6e0252b6fe9f60f27"
SSIS_TENNIS_SHA = "6c779478ede2e193354f17b6e0252b6fe9f60f27"

# Generic body rates used for conservation and Euler-print checks.
SAMPLE_OMEGA = (
    (0.30, -0.20, 0.50),
    (-0.40, 0.15, 0.25),
    (0.10, 0.80, -0.35),
    (0.0, OMEGA, 0.0),
    (OMEGA, 0.0, 0.0),
    (0.0, 0.0, OMEGA),
)


def _require_positive_inertia(i1: float, i2: float, i3: float) -> tuple[float, float, float]:
    values = (float(i1), float(i2), float(i3))
    if not all(math.isfinite(v) and v > 0.0 for v in values):
        raise ValueError("principal inertias must be finite and positive")
    return values


def euler_omega_dot(
    w1: float,
    w2: float,
    w3: float,
    *,
    i1: float = I1,
    i2: float = I2,
    i3: float = I3,
) -> tuple[float, float, float]:
    """Torque-free Euler RHS matching the printed cyclic equations."""
    ix, iy, iz = _require_positive_inertia(i1, i2, i3)
    a = float(w1)
    b = float(w2)
    c = float(w3)
    return (
        ((iy - iz) / ix) * b * c,
        ((iz - ix) / iy) * c * a,
        ((ix - iy) / iz) * a * b,
    )


def angular_momentum(
    w1: float,
    w2: float,
    w3: float,
    *,
    i1: float = I1,
    i2: float = I2,
    i3: float = I3,
) -> tuple[float, float, float]:
    ix, iy, iz = _require_positive_inertia(i1, i2, i3)
    return (ix * float(w1), iy * float(w2), iz * float(w3))


def l_squared(w1: float, w2: float, w3: float, **inertia) -> float:
    lx, ly, lz = angular_momentum(w1, w2, w3, **inertia)
    return lx * lx + ly * ly + lz * lz


def rotational_energy(w1: float, w2: float, w3: float, **inertia) -> float:
    ix, iy, iz = _require_positive_inertia(
        inertia.get("i1", I1),
        inertia.get("i2", I2),
        inertia.get("i3", I3),
    )
    a, b, c = float(w1), float(w2), float(w3)
    return 0.5 * (ix * a * a + iy * b * b + iz * c * c)


def intermediate_growth_coeff(
    *,
    i1: float = I1,
    i2: float = I2,
    i3: float = I3,
) -> float:
    """((I2−I1)(I3−I2)/(I1 I3)). Positive iff I2 is strictly intermediate."""
    ix, iy, iz = _require_positive_inertia(i1, i2, i3)
    return ((iy - ix) * (iz - iy)) / (ix * iz)


def axis_squared_rate_coeff(axis: int, **inertia) -> float:
    """Coefficient of ω² in the linearized δ̈ = k ω² δ about a principal axis."""
    ix, iy, iz = _require_positive_inertia(
        inertia.get("i1", I1),
        inertia.get("i2", I2),
        inertia.get("i3", I3),
    )
    if axis == 1:
        return ((iz - ix) * (ix - iy)) / (iy * iz)
    if axis == 2:
        return intermediate_growth_coeff(i1=ix, i2=iy, i3=iz)
    if axis == 3:
        return ((iy - iz) * (iz - ix)) / (ix * iy)
    raise ValueError("axis must be 1, 2 or 3")


def linearized_pair_matrix(axis: int, omega: float, **inertia) -> tuple[tuple[float, float], tuple[float, float]]:
    """Linearized (δω_a, δω_b) matrix for spin about a principal axis."""
    ix, iy, iz = _require_positive_inertia(
        inertia.get("i1", I1),
        inertia.get("i2", I2),
        inertia.get("i3", I3),
    )
    rate = float(omega)
    if axis == 2:
        # δ1' = ((I2−I3)/I1) Ω δ3 ; δ3' = ((I1−I2)/I3) Ω δ1
        return (
            (0.0, ((iy - iz) / ix) * rate),
            (((ix - iy) / iz) * rate, 0.0),
        )
    if axis == 1:
        return (
            (0.0, ((iz - ix) / iy) * rate),
            (((ix - iy) / iz) * rate, 0.0),
        )
    if axis == 3:
        return (
            (0.0, ((iy - iz) / ix) * rate),
            (((iz - ix) / iy) * rate, 0.0),
        )
    raise ValueError("axis must be 1, 2 or 3")


def finite_difference_linearization(
    axis: int,
    omega: float,
    *,
    eps: float = 1e-6,
    **inertia,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Central-difference Jacobian of the transverse Euler RHS."""
    rate = float(omega)
    if axis == 2:
        base = (0.0, rate, 0.0)
        trans = (0, 2)
    elif axis == 1:
        base = (rate, 0.0, 0.0)
        trans = (1, 2)
    elif axis == 3:
        base = (0.0, 0.0, rate)
        trans = (0, 1)
    else:
        raise ValueError("axis must be 1, 2 or 3")

    def rhs_trans(delta_a: float, delta_b: float) -> tuple[float, float]:
        w = list(base)
        w[trans[0]] += delta_a
        w[trans[1]] += delta_b
        dw = euler_omega_dot(w[0], w[1], w[2], **inertia)
        return dw[trans[0]], dw[trans[1]]

    j00 = (rhs_trans(eps, 0.0)[0] - rhs_trans(-eps, 0.0)[0]) / (2.0 * eps)
    j01 = (rhs_trans(0.0, eps)[0] - rhs_trans(0.0, -eps)[0]) / (2.0 * eps)
    j10 = (rhs_trans(eps, 0.0)[1] - rhs_trans(-eps, 0.0)[1]) / (2.0 * eps)
    j11 = (rhs_trans(0.0, eps)[1] - rhs_trans(0.0, -eps)[1]) / (2.0 * eps)
    return ((j00, j01), (j10, j11))


def conservation_rates(w1: float, w2: float, w3: float, **inertia) -> tuple[float, float]:
    """Return (d|L|²/dt, dE/dt) along the torque-free Euler field."""
    dw1, dw2, dw3 = euler_omega_dot(w1, w2, w3, **inertia)
    lx, ly, lz = angular_momentum(w1, w2, w3, **inertia)
    ix, iy, iz = _require_positive_inertia(
        inertia.get("i1", I1),
        inertia.get("i2", I2),
        inertia.get("i3", I3),
    )
    dl2 = 2.0 * (lx * ix * dw1 + ly * iy * dw2 + lz * iz * dw3)
    de = ix * w1 * dw1 + iy * w2 * dw2 + iz * w3 * dw3
    return dl2, de


def unit_row() -> dict[str, float]:
    # TR1: printed inertias and intermediate-axis ordering.
    inertia_order_error = max(abs(I1 - 0.42), abs(I2 - 0.75), abs(I3 - 1.15))
    if not (I1 < I2 < I3):
        inertia_order_error = max(inertia_order_error, 1.0)
    k2 = intermediate_growth_coeff()
    if not (k2 > 0.0):
        inertia_order_error = max(inertia_order_error, 1.0)
    if not (axis_squared_rate_coeff(1) < 0.0 and axis_squared_rate_coeff(3) < 0.0):
        inertia_order_error = max(inertia_order_error, 1.0)

    # TR2: printed Euler equations vs the local RHS.
    euler_print_error = 0.0
    for w1, w2, w3 in SAMPLE_OMEGA:
        d1, d2, d3 = euler_omega_dot(w1, w2, w3)
        euler_print_error = max(
            euler_print_error,
            abs(I1 * d1 - (I2 - I3) * w2 * w3),
            abs(I2 * d2 - (I3 - I1) * w3 * w1),
            abs(I3 * d3 - (I1 - I2) * w1 * w2),
        )

    # TR3: linearization about axis 2.
    linearization_error = 0.0
    analytic = linearized_pair_matrix(2, OMEGA)
    numeric = finite_difference_linearization(2, OMEGA)
    for i in range(2):
        for j in range(2):
            linearization_error = max(
                linearization_error,
                abs(analytic[i][j] - numeric[i][j]),
            )
    product = analytic[0][1] * analytic[1][0]
    formula = intermediate_growth_coeff() * OMEGA * OMEGA
    linearization_error = max(linearization_error, abs(product - formula))
    if not (formula > 0.0):
        linearization_error = max(linearization_error, 1.0)

    # TR4: ω=4π at 2 turns/s; λ≈6.569; printed 6.5 is a coarse round.
    growth = math.sqrt(formula)
    growth_rate_error = max(
        abs(OMEGA - 4.0 * math.pi),
        abs(TURNS_PER_S * 2.0 * math.pi - 4.0 * math.pi),
        abs(growth - DERIVED_LAMBDA),
    )
    # 6.5 is the post/video rounding, not identical to λ.
    if not (0.05 < abs(growth - PRINTED_LAMBDA) < 0.10):
        growth_rate_error = max(growth_rate_error, 1.0)
    if round(growth, 3) != 6.569:
        growth_rate_error = max(growth_rate_error, 1.0)

    # TR5: largest and smallest axes have negative squared rates.
    stable_axis_error = 0.0
    for axis in (1, 3):
        coeff = axis_squared_rate_coeff(axis)
        mat = linearized_pair_matrix(axis, OMEGA)
        fd = finite_difference_linearization(axis, OMEGA)
        stable_axis_error = max(stable_axis_error, abs(mat[0][1] * mat[1][0] - coeff * OMEGA * OMEGA))
        for i in range(2):
            for j in range(2):
                stable_axis_error = max(stable_axis_error, abs(mat[i][j] - fd[i][j]))
        if not (coeff < 0.0):
            stable_axis_error = max(stable_axis_error, 1.0)
        if not (mat[0][1] * mat[1][0] < 0.0):
            stable_axis_error = max(stable_axis_error, 1.0)

    # TR6: printed 1.7 s overlay. Do not treat 1% as a video measurement.
    flip_overlay_error = abs(PRINTED_FLIP_S - 1.7)
    # 1.7 s is not 1/λ and not π/λ.
    if abs(PRINTED_FLIP_S - 1.0 / growth) < 0.2:
        flip_overlay_error = max(flip_overlay_error, 1.0)
    if abs(PRINTED_FLIP_S - math.pi / growth) < 0.2:
        flip_overlay_error = max(flip_overlay_error, 1.0)

    # TR7: derivative identities for |L|² and rotational energy.
    conservation_error = 0.0
    for w1, w2, w3 in SAMPLE_OMEGA:
        dl2, de = conservation_rates(w1, w2, w3)
        conservation_error = max(conservation_error, abs(dl2), abs(de))
        # Algebraic expansion used in the README derivation.
        mix = w1 * w2 * w3
        l_poly = I1 * (I2 - I3) + I2 * (I3 - I1) + I3 * (I1 - I2)
        e_poly = (I2 - I3) + (I3 - I1) + (I1 - I2)
        conservation_error = max(
            conservation_error,
            abs(l_poly),
            abs(e_poly),
            abs(mix * l_poly),
            abs(mix * e_poly),
        )

    return {
        "inertia_order_error": inertia_order_error,
        "euler_print_error": euler_print_error,
        "linearization_error": linearization_error,
        "growth_rate_error": growth_rate_error,
        "stable_axis_error": stable_axis_error,
        "flip_overlay_error": flip_overlay_error,
        "conservation_error": conservation_error,
    }


CHECKS = (
    ("TR1", "inertia_order_error", 1e-12),
    ("TR2", "euler_print_error", 1e-12),
    ("TR3", "linearization_error", 1e-9),
    ("TR4", "growth_rate_error", 1e-12),
    ("TR5", "stable_axis_error", 1e-12),
    ("TR6", "flip_overlay_error", 1e-12),
    ("TR7", "conservation_error", 1e-9),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS rigid_body_6dof_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "rigid_body_6dof_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.rigid_body_6dof_reference as ref  # noqa: WPS433 — sibling provider
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS rigid_body_6dof_reference: {exc}"
    return ref, None


def try_load_tennis_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS tennis_racket_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "tennis_racket_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.tennis_racket_reference as ref  # noqa: WPS433 — sibling provider
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS tennis_racket_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Cross-check printed Euler RHS and rotational energy against SSIS.

    Consumes euler_rigid_body_omega_dot_rhs and rigid_body_kinetic_energy_j.
    Growth-rate closed forms are checked separately against
    tennis_racket_reference when that module is present.
    """
    errors: dict[str, float] = {}
    rhs_fn = getattr(ref, "euler_rigid_body_omega_dot_rhs", None)
    ke_fn = getattr(ref, "rigid_body_kinetic_energy_j", None)

    if callable(rhs_fn):
        rhs_err = 0.0
        try:
            for w1, w2, w3 in SAMPLE_OMEGA:
                local = euler_omega_dot(w1, w2, w3)
                raw = rhs_fn(
                    w1,
                    w2,
                    w3,
                    0.0,
                    0.0,
                    0.0,
                    ix_kg_m2=I1,
                    iy_kg_m2=I2,
                    iz_kg_m2=I3,
                )
                rhs_err = max(
                    rhs_err,
                    abs(float(raw["p_dot_rad_s2"]) - local[0]),
                    abs(float(raw["q_dot_rad_s2"]) - local[1]),
                    abs(float(raw["r_dot_rad_s2"]) - local[2]),
                )
            errors["ssis_euler_rhs_error"] = rhs_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_euler_rhs_error"] = float("nan")
            print(f"warn SSIS euler_rigid_body_omega_dot_rhs: {exc}", file=sys.stderr)

    if callable(ke_fn):
        ke_err = 0.0
        try:
            for w1, w2, w3 in SAMPLE_OMEGA:
                local_e = rotational_energy(w1, w2, w3)
                raw = ke_fn(
                    0.0,
                    0.0,
                    0.0,
                    w1,
                    w2,
                    w3,
                    mass_kg=1.0,
                    ix_kg_m2=I1,
                    iy_kg_m2=I2,
                    iz_kg_m2=I3,
                )
                ke_err = max(
                    ke_err,
                    abs(float(raw["rotational_ke_j"]) - local_e),
                    abs(float(raw["kinetic_energy_j"]) - local_e),
                )
            errors["ssis_energy_error"] = ke_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_energy_error"] = float("nan")
            print(f"warn SSIS rigid_body_kinetic_energy_j: {exc}", file=sys.stderr)

    return errors


def tennis_growth_crosscheck_row(ref: Any) -> dict[str, float]:
    """Cross-check local λ and axis stability against SSIS closed forms.

    Consumes intermediate_axis_growth_rate and
    principal_axis_spin_stability from tennis_racket_reference.
    Aoi still does not export those names as its owner API.
    """
    errors: dict[str, float] = {}
    local_lambda = math.sqrt(intermediate_growth_coeff()) * abs(OMEGA)
    growth_fn = getattr(ref, "intermediate_axis_growth_rate", None)
    if callable(growth_fn):
        try:
            raw = float(growth_fn(I1, I2, I3, OMEGA))
            errors["ssis_growth_rate_error"] = abs(raw - local_lambda)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_growth_rate_error"] = float("nan")
            print(f"warn SSIS intermediate_axis_growth_rate: {exc}", file=sys.stderr)

    stab_fn = getattr(ref, "principal_axis_spin_stability", None)
    if callable(stab_fn):
        try:
            stab_err = 0.0
            for axis in (1, 2, 3):
                raw = stab_fn(I1, I2, I3, OMEGA, spin_axis=axis)
                local_sigma = axis_squared_rate_coeff(axis) * OMEGA * OMEGA
                stab_err = max(
                    stab_err,
                    abs(float(raw["growth_rate_squared_s_inv2"]) - local_sigma),
                )
                if axis == 2:
                    stab_err = max(
                        stab_err,
                        abs(float(raw["growth_rate_s_inv"]) - local_lambda),
                        abs(float(raw["lambda_s_inv"]) - local_lambda),
                    )
                    if float(raw["unstable"]) != 1.0 or local_sigma <= 0.0:
                        stab_err = max(stab_err, 1.0)
                else:
                    if float(raw["growth_rate_s_inv"]) != 0.0 or local_sigma >= 0.0:
                        stab_err = max(stab_err, 1.0)
                    if float(raw["stable"]) != 1.0:
                        stab_err = max(stab_err, 1.0)
            errors["ssis_stability_error"] = stab_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_stability_error"] = float("nan")
            print(f"warn SSIS principal_axis_spin_stability: {exc}", file=sys.stderr)

    return errors


SSIS_CHECKS = (
    ("TRX1", "ssis_euler_rhs_error", 1e-12),
    ("TRX2", "ssis_energy_error", 1e-12),
    ("TRX3", "ssis_growth_rate_error", 1e-12),
    ("TRX4", "ssis_stability_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/rigid_body_6dof_reference.py "
            f"(optional; Euler/KE pin {SSIS_RIGID_BODY_SHA[:8]}; "
            f"growth-rate pin {SSIS_TENNIS_SHA[:8]}, PR #317)"
        ),
    )
    args = parser.parse_args(argv)
    row = unit_row()
    checks: list[tuple[str, str, float]] = list(CHECKS)

    if args.ssis is not None:
        ref, reason = try_load_ssis(args.ssis)
        if reason:
            print(f"skip/partial SSIS: {reason}")
        elif ref is not None:
            cross = ssis_crosscheck_row(ref)
            tennis, tennis_reason = try_load_tennis_ssis(args.ssis)
            if tennis_reason:
                print(f"skip/partial SSIS growth-rate: {tennis_reason}")
            elif tennis is not None:
                cross.update(tennis_growth_crosscheck_row(tennis))
            row.update(cross)
            matched = 0
            for item in SSIS_CHECKS:
                if item[1] in cross:
                    checks.append(item)
                    matched += 1
            if matched == 0:
                print("skip/partial SSIS: rigid_body_6dof_reference has no comparable names")

    failed: list[str] = []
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
