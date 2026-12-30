"""MagSafe magnetic ring effective potential, gradient/torque, and snap thresholds (stdlib only).

Pure mathematical primitives for the MagSafe alignment model:
- Periodic angle normalization into ``[-180.0, 180.0]`` degrees.
- Singularity-free radial + alignment-bar effective potential ``U(r, delta_theta)``.
- Analytical force ``(force_x, force_y, force_r)`` and restoring ``torque`` without ``1/r``.
- Capture-zone and ``snapped`` epsilon-threshold classification.

Time integration belongs to ``FluidFullSpeedSimulation`` and rendering to ``DRAgoWing``.
"""

from __future__ import annotations

import math
from types import MappingProxyType
from typing import Any

from triglib.primitives import _finite, angle_to_trig, normalize_2d

MAGSAFE_SCHEMA = "aoi-trig-magsafe/1"

MAGSAFE_DEFAULT_PARAMS = MappingProxyType(
    {
        "u_radial": 1.0,
        "u_align": 0.35,
        "sigma_r_mm": 7.5,
        "sigma_align_mm": 10.0,
        "capture_radius_mm": 18.0,
        "eps_r_mm": 0.5,
        "eps_deg": 2.0,
        "eps": 1e-12,
    }
)


def _clean_zero(value: float) -> float:
    return 0.0 if value == 0.0 else value


def _nonnegative(value: Any, name: str) -> float:
    number = _finite(value, name)
    if number < 0.0:
        raise ValueError(f"{name} must be nonnegative")
    return _clean_zero(number)


def _positive(value: Any, name: str) -> float:
    number = _finite(value, name)
    if number <= 0.0:
        raise ValueError(f"{name} must be positive")
    return number


def normalize_angle_deg(angle_deg: float) -> float:
    """Normalize an angle in degrees into ``[-180.0, 180.0]`` without returning ``-0.0``."""
    angle = _finite(angle_deg, "angle_deg")
    return _clean_zero(math.remainder(angle, 360.0))


def magsafe_potential(
    *,
    r_mm: float,
    delta_theta_deg: float,
    u_radial: float = MAGSAFE_DEFAULT_PARAMS["u_radial"],
    u_align: float = MAGSAFE_DEFAULT_PARAMS["u_align"],
    sigma_r_mm: float = MAGSAFE_DEFAULT_PARAMS["sigma_r_mm"],
    sigma_align_mm: float = MAGSAFE_DEFAULT_PARAMS["sigma_align_mm"],
) -> float:
    """Evaluate the effective potential ``U(r, delta_theta)`` of the ring + alignment bar."""
    r = _nonnegative(r_mm, "r_mm")
    ur = _nonnegative(u_radial, "u_radial")
    ua = _nonnegative(u_align, "u_align")
    sr = _positive(sigma_r_mm, "sigma_r_mm")
    sa = _positive(sigma_align_mm, "sigma_align_mm")
    norm_deg = normalize_angle_deg(delta_theta_deg)
    cos_t = angle_to_trig(theta=math.radians(norm_deg))["cos"]
    exp_r = math.exp(-0.5 * (r / sr) ** 2)
    exp_a = math.exp(-0.5 * (r / sa) ** 2)
    return _clean_zero(-ur * exp_r - ua * exp_a * cos_t)


def magsafe_gradient(
    *,
    x_mm: float,
    y_mm: float,
    delta_theta_deg: float,
    u_radial: float = MAGSAFE_DEFAULT_PARAMS["u_radial"],
    u_align: float = MAGSAFE_DEFAULT_PARAMS["u_align"],
    sigma_r_mm: float = MAGSAFE_DEFAULT_PARAMS["sigma_r_mm"],
    sigma_align_mm: float = MAGSAFE_DEFAULT_PARAMS["sigma_align_mm"],
    eps: float = MAGSAFE_DEFAULT_PARAMS["eps"],
) -> dict[str, object]:
    """Compute potential, analytical derivatives, forces, and restoring torque (no ``1/r``)."""
    x = _finite(x_mm, "x_mm")
    y = _finite(y_mm, "y_mm")
    ur = _nonnegative(u_radial, "u_radial")
    ua = _nonnegative(u_align, "u_align")
    sr = _positive(sigma_r_mm, "sigma_r_mm")
    sa = _positive(sigma_align_mm, "sigma_align_mm")
    guard = _nonnegative(eps, "eps")

    r = math.hypot(x, y)
    unit = normalize_2d(x=x, y=y, eps=guard)
    norm_deg = normalize_angle_deg(delta_theta_deg)
    trig = angle_to_trig(theta=math.radians(norm_deg))

    exp_r = math.exp(-0.5 * (r / sr) ** 2)
    exp_a = math.exp(-0.5 * (r / sa) ** 2)
    potential = -ur * exp_r - ua * exp_a * trig["cos"]
    k_r = (ur / (sr * sr)) * exp_r + (ua / (sa * sa)) * exp_a * trig["cos"]

    if unit["degenerate"]:
        du_dr = 0.0
        force_x = 0.0
        force_y = 0.0
    else:
        du_dr = r * k_r
        force_x = -x * k_r
        force_y = -y * k_r
    du_dtheta = ua * exp_a * trig["sin"]

    return {
        "r_mm": _clean_zero(r),
        "delta_theta_deg": norm_deg,
        "potential": _clean_zero(potential),
        "du_dr": _clean_zero(du_dr),
        "du_dtheta": _clean_zero(du_dtheta),
        "force_r": _clean_zero(-du_dr),
        "force_x": _clean_zero(force_x),
        "force_y": _clean_zero(force_y),
        "torque": _clean_zero(-du_dtheta),
        "unit_x": _clean_zero(unit["x"]),
        "unit_y": _clean_zero(unit["y"]),
        "degenerate_r": bool(unit["degenerate"]),
    }


def magsafe_evaluate(
    *,
    x_mm: float,
    y_mm: float,
    delta_theta_deg: float,
    u_radial: float = MAGSAFE_DEFAULT_PARAMS["u_radial"],
    u_align: float = MAGSAFE_DEFAULT_PARAMS["u_align"],
    sigma_r_mm: float = MAGSAFE_DEFAULT_PARAMS["sigma_r_mm"],
    sigma_align_mm: float = MAGSAFE_DEFAULT_PARAMS["sigma_align_mm"],
    capture_radius_mm: float = MAGSAFE_DEFAULT_PARAMS["capture_radius_mm"],
    eps_r_mm: float = MAGSAFE_DEFAULT_PARAMS["eps_r_mm"],
    eps_deg: float = MAGSAFE_DEFAULT_PARAMS["eps_deg"],
    eps: float = MAGSAFE_DEFAULT_PARAMS["eps"],
) -> dict[str, object]:
    """Evaluate MagSafe effective potential, forces, torque, and capture/snapped zone."""
    capture_r = _positive(capture_radius_mm, "capture_radius_mm")
    er = _nonnegative(eps_r_mm, "eps_r_mm")
    ed = _nonnegative(eps_deg, "eps_deg")
    if ed > 180.0:
        raise ValueError("eps_deg must be in [0, 180]")

    result = magsafe_gradient(
        x_mm=x_mm,
        y_mm=y_mm,
        delta_theta_deg=delta_theta_deg,
        u_radial=u_radial,
        u_align=u_align,
        sigma_r_mm=sigma_r_mm,
        sigma_align_mm=sigma_align_mm,
        eps=eps,
    )
    r = float(result["r_mm"])
    norm_deg = float(result["delta_theta_deg"])
    in_capture_zone = r <= capture_r
    radial_snapped = r <= er
    angle_snapped = abs(norm_deg) <= ed
    snapped = radial_snapped and angle_snapped
    zone = "snapped" if snapped else ("capture" if in_capture_zone else "free")
    return {
        "schema": MAGSAFE_SCHEMA,
        **result,
        "in_capture_zone": in_capture_zone,
        "radial_snapped": radial_snapped,
        "angle_snapped": angle_snapped,
        "snapped": snapped,
        "zone": zone,
    }
