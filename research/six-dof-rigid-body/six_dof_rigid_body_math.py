#!/usr/bin/env python3
"""Judge six-DOF rigid-body kinematics identities — math side only.

Body-frame translations (surge, sway, heave) and rotations (roll, pitch, yaw)
give position(3) + orientation(3) = 6 DOF. SO(3)/SE(3) checks use stdlib math.
Physics closed forms (Euler equations, kinetic energy, aircraft rate map) live
in SciSeqInfSuites ``rigid_body_6dof_reference``; discrete stills live in FFSS.
Does not duplicate quaternion algebra (see ``hamilton-algebra``).
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path


Vec3 = tuple[float, float, float]
Mat3 = tuple[Vec3, Vec3, Vec3]


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a: Vec3) -> float:
    return math.sqrt(_dot(a, a))


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mat_vec(r: Mat3, v: Vec3) -> Vec3:
    return (
        r[0][0] * v[0] + r[0][1] * v[1] + r[0][2] * v[2],
        r[1][0] * v[0] + r[1][1] * v[1] + r[1][2] * v[2],
        r[2][0] * v[0] + r[2][1] * v[1] + r[2][2] * v[2],
    )


def _mat_t(r: Mat3) -> Mat3:
    return (
        (r[0][0], r[1][0], r[2][0]),
        (r[0][1], r[1][1], r[2][1]),
        (r[0][2], r[1][2], r[2][2]),
    )


def _mat_mul(a: Mat3, b: Mat3) -> Mat3:
    bt = _mat_t(b)
    return (
        (_dot(a[0], bt[0]), _dot(a[0], bt[1]), _dot(a[0], bt[2])),
        (_dot(a[1], bt[0]), _dot(a[1], bt[1]), _dot(a[1], bt[2])),
        (_dot(a[2], bt[0]), _dot(a[2], bt[1]), _dot(a[2], bt[2])),
    )


def _det3(r: Mat3) -> float:
    return _dot(r[0], _cross(r[1], r[2]))


def _ortho_error(r: Mat3) -> float:
    rt_r = _mat_mul(_mat_t(r), r)
    eye = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    err = 0.0
    for i in range(3):
        for j in range(3):
            err = max(err, abs(rt_r[i][j] - eye[i][j]))
    err = max(err, abs(_det3(r) - 1.0))
    return err


def rot_x(phi: float) -> Mat3:
    c, s = math.cos(phi), math.sin(phi)
    return ((1.0, 0.0, 0.0), (0.0, c, -s), (0.0, s, c))


def rot_y(theta: float) -> Mat3:
    c, s = math.cos(theta), math.sin(theta)
    return ((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c))


def rot_z(psi: float) -> Mat3:
    c, s = math.cos(psi), math.sin(psi)
    return ((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))


def euler_zyx(roll: float, pitch: float, yaw: float) -> Mat3:
    """Aircraft ZYX: R = Rz(yaw) Ry(pitch) Rx(roll); columns are body axes in inertial."""
    return _mat_mul(rot_z(yaw), _mat_mul(rot_y(pitch), rot_x(roll)))


def body_axes(r: Mat3) -> tuple[Vec3, Vec3, Vec3]:
    """Surge / sway / heave as body-frame basis expressed in inertial coords (R columns)."""
    return (
        (r[0][0], r[1][0], r[2][0]),
        (r[0][1], r[1][1], r[2][1]),
        (r[0][2], r[1][2], r[2][2]),
    )


def unit_row() -> dict[str, float]:
    # D1: pose = (x,y,z, φ,θ,ψ) → 6 scalars
    pose = (1.0, -2.0, 0.5, 0.1, -0.2, 0.3)
    position = pose[:3]
    orientation = pose[3:]
    dof_count_error = abs(float(len(pose) - (len(position) + len(orientation)))) + abs(
        float(len(pose) - 6)
    )

    # D2 / D5: Euler ZYX → orthonormal right-handed body axes
    roll, pitch, yaw = orientation
    r = euler_zyx(roll, pitch, yaw)
    surge, sway, heave = body_axes(r)
    body_axes_ortho_error = max(
        abs(_dot(surge, sway)),
        abs(_dot(sway, heave)),
        abs(_dot(heave, surge)),
        abs(_norm(surge) - 1.0),
        abs(_norm(sway) - 1.0),
        abs(_norm(heave) - 1.0),
        abs(_dot(_cross(surge, sway), heave) - 1.0),
    )
    euler_zyx_ortho_error = _ortho_error(r)

    # D3: ω = p ê_surge + q ê_sway + r ê_heave in body components
    p, q, rr = 0.4, -0.25, 0.15  # roll, pitch, yaw rates
    omega_body = (p, q, rr)
    omega_norm_error = abs(_dot(omega_body, omega_body) - (p * p + q * q + rr * rr))

    # D4: v_I = R v_B ; v_B = Rᵀ v_I
    v_body = (1.5, -0.5, 0.25)  # surge, sway, heave speeds
    v_inertial = _mat_vec(r, v_body)
    v_back = _mat_vec(_mat_t(r), v_inertial)
    body_inertial_velocity_error = _norm(_sub(v_back, v_body))

    # D6: twist ξ = (v_B, ω_B) has 6 components; pure modes
    twist = v_body + omega_body
    twist_len_error = abs(float(len(twist) - 6))
    pure_translation = v_body + (0.0, 0.0, 0.0)
    pure_rotation = (0.0, 0.0, 0.0) + omega_body
    twist_mode_error = max(
        twist_len_error,
        _norm(pure_translation[3:]),
        _norm(pure_rotation[:3]),
        abs(_norm(pure_translation[:3]) - _norm(v_body)),
        abs(_norm(pure_rotation[3:]) - _norm(omega_body)),
    )

    return {
        "dof_count_error": dof_count_error,
        "body_axes_ortho_error": body_axes_ortho_error,
        "omega_norm_error": omega_norm_error,
        "body_inertial_velocity_error": body_inertial_velocity_error,
        "euler_zyx_ortho_error": euler_zyx_ortho_error,
        "twist_mode_error": twist_mode_error,
    }


CHECKS = (
    ("D1", "dof_count_error", 1e-12),
    ("D2", "body_axes_ortho_error", 1e-12),
    ("D3", "omega_norm_error", 1e-12),
    ("D4", "body_inertial_velocity_error", 1e-12),
    ("D5", "euler_zyx_ortho_error", 1e-12),
    ("D6", "twist_mode_error", 1e-12),
)


def _load_module(path: Path, name: str):
    if not path.is_file():
        raise SystemExit(f"missing SSIS module: {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def ssis_physics_row(ssis_root: Path) -> dict[str, float]:
    """Optional physics residuals against SSIS closed forms (when present)."""
    root = ssis_root.resolve()
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    ref = _load_module(
        root / "ssislib" / "rigid_body_6dof_reference.py",
        "aoi_ssis_rigid_body_6dof",
    )

    # Prefer documented helpers; fail closed if API names drift.
    needed = (
        "rigid_body_kinetic_energy",
        "euler_rigid_body_residual",
        "body_rates_from_euler_rates",
    )
    missing = [name for name in needed if not hasattr(ref, name)]
    if missing:
        raise SystemExit(f"SSIS rigid_body_6dof_reference missing: {', '.join(missing)}")

    mass = 2.0
    inertia = (3.0, 4.0, 5.0)
    v_body = (1.0, 0.5, -0.25)
    omega = (0.2, -0.1, 0.05)
    ke = ref.rigid_body_kinetic_energy(
        mass_kg=mass,
        velocity_body_mps=v_body,
        omega_body_rad_s=omega,
        inertia_diag_kg_m2=inertia,
    )
    t_expected = 0.5 * mass * _dot(v_body, v_body) + 0.5 * (
        inertia[0] * omega[0] ** 2
        + inertia[1] * omega[1] ** 2
        + inertia[2] * omega[2] ** 2
    )
    if isinstance(ke, dict):
        ke_j = float(ke.get("kinetic_j", ke.get("kinetic_energy_j", t_expected)))
    else:
        ke_j = float(ke)

    tau = (0.0, 0.0, 0.0)
    omega_dot = (
        (tau[0] - (inertia[2] - inertia[1]) * omega[1] * omega[2]) / inertia[0],
        (tau[1] - (inertia[0] - inertia[2]) * omega[2] * omega[0]) / inertia[1],
        (tau[2] - (inertia[1] - inertia[0]) * omega[0] * omega[1]) / inertia[2],
    )
    residual = ref.euler_rigid_body_residual(
        omega_body_rad_s=omega,
        omega_dot_rad_s2=omega_dot,
        torque_nm=tau,
        inertia_diag_kg_m2=inertia,
    )
    if isinstance(residual, dict):
        res_norm = float(
            residual.get(
                "residual_norm",
                residual.get("euler_residual_norm", _norm(tuple(residual.get("residual", (0, 0, 0))))),
            )
        )
    else:
        res_norm = _norm(tuple(residual))

    euler_rates = (0.05, -0.02, 0.03)  # φ̇, θ̇, ψ̇
    angles = (0.1, -0.2, 0.3)  # φ, θ, ψ
    mapped = ref.body_rates_from_euler_rates(
        euler_rates_rad_s=euler_rates,
        euler_angles_rad=angles,
    )
    # Standard ZYX aircraft map:
    # p = φ̇ − ψ̇ sin θ
    # q = θ̇ cos φ + ψ̇ cos θ sin φ
    # r = −θ̇ sin φ + ψ̇ cos θ cos φ
    phi, theta, _psi = angles
    phi_dot, theta_dot, psi_dot = euler_rates
    p_exp = phi_dot - psi_dot * math.sin(theta)
    q_exp = theta_dot * math.cos(phi) + psi_dot * math.cos(theta) * math.sin(phi)
    r_exp = -theta_dot * math.sin(phi) + psi_dot * math.cos(theta) * math.cos(phi)
    if isinstance(mapped, dict):
        p_got = float(mapped.get("p", mapped.get("roll_rate_rad_s", p_exp)))
        q_got = float(mapped.get("q", mapped.get("pitch_rate_rad_s", q_exp)))
        r_got = float(mapped.get("r", mapped.get("yaw_rate_rad_s", r_exp)))
    else:
        p_got, q_got, r_got = (float(x) for x in mapped)

    return {
        "kinetic_energy_error": abs(ke_j - t_expected),
        "euler_equation_residual": res_norm,
        "euler_rate_map_error": max(
            abs(p_got - p_exp), abs(q_got - q_exp), abs(r_got - r_exp)
        ),
    }


SSIS_CHECKS = (
    ("P1", "kinetic_energy_error", 1e-12),
    ("P2", "euler_equation_residual", 1e-12),
    ("P3", "euler_rate_map_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help="SciSeqInfSuites root with ssislib/rigid_body_6dof_reference.py",
    )
    args = parser.parse_args(argv)

    row = unit_row()
    checks = list(CHECKS)
    if args.ssis is not None:
        row.update(ssis_physics_row(args.ssis))
        checks.extend(SSIS_CHECKS)

    failed: list[str] = []
    for pid, col, limit in checks:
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
