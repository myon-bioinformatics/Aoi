"""MagSafe magnetic ring effective potential, forces, and snap-state checks (stdlib only).

Models a circular magnet array plus an alignment bar with a singularity-free
radial/rotational effective potential U(r, Δθ), periodic angle normalization
in (-180°, 180°], exact analytic derivatives (no 1/r division), and caller-
overridable ε convergence predicates for capture and snapped states.
"""

from __future__ import annotations

import math

from triglib.primitives import _finite, _tolerance, angle_to_trig, normalize_2d

DEFAULT_OUTER_RADIUS_MM = 27.5
DEFAULT_INNER_RADIUS_MM = 22.5
DEFAULT_CAPTURE_RADIUS_MM = 18.0
DEFAULT_RADIAL_SCALE_MM = 8.1
DEFAULT_ANGULAR_SCALE_MM = 8.1
DEFAULT_RADIAL_STRENGTH = 1.0
DEFAULT_ANGULAR_STRENGTH = 0.35
DEFAULT_SNAP_RADIUS_EPS_MM = 0.5
DEFAULT_SNAP_ANGLE_EPS_DEG = 1.5

__all__ = (
    "DEFAULT_OUTER_RADIUS_MM",
    "DEFAULT_INNER_RADIUS_MM",
    "DEFAULT_CAPTURE_RADIUS_MM",
    "DEFAULT_RADIAL_SCALE_MM",
    "DEFAULT_ANGULAR_SCALE_MM",
    "DEFAULT_RADIAL_STRENGTH",
    "DEFAULT_ANGULAR_STRENGTH",
    "DEFAULT_SNAP_RADIUS_EPS_MM",
    "DEFAULT_SNAP_ANGLE_EPS_DEG",
    "normalize_angle_deg",
    "normalize_angle_rad",
    "angle_diff_deg",
    "magsafe_potential",
    "magsafe_force_2d",
    "classify_magsafe_state",
)


def _zero_clean(value: float) -> float:
    return 0.0 if value == 0.0 else value


def _non_negative(value: float, name: str) -> float:
    result = _finite(value, name)
    if result < 0.0:
        raise ValueError(f"{name} must be a finite number >= 0")
    return _zero_clean(result)


def _positive(value: float, name: str) -> float:
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be a finite number > 0")
    return result


def normalize_angle_deg(angle_deg: float) -> float:
    """Wrap a finite angle in degrees into (-180.0, 180.0] without -0.0 or -180.0."""
    angle = _finite(angle_deg, "angle_deg")
    wrapped = math.remainder(angle, 360.0)
    if wrapped == -180.0:
        return 180.0
    return _zero_clean(wrapped)


def normalize_angle_rad(angle_rad: float) -> float:
    """Wrap a finite angle in radians into (-pi, pi] without -0.0 or -pi."""
    angle = _finite(angle_rad, "angle_rad")
    wrapped = math.remainder(angle, math.tau)
    if wrapped == -math.pi:
        return math.pi
    return _zero_clean(wrapped)


def angle_diff_deg(angle_deg: float, target_deg: float = 0.0) -> float:
    """Signed shortest difference angle_deg - target_deg wrapped into (-180.0, 180.0]."""
    angle = _finite(angle_deg, "angle_deg")
    target = _finite(target_deg, "target_deg")
    return normalize_angle_deg(angle - target)


def _potential_terms(
    *,
    r_mm: float,
    delta_theta_deg: float,
    radial_strength: float,
    angular_strength: float,
    radial_scale_mm: float,
    angular_scale_mm: float,
) -> dict[str, float]:
    r = _non_negative(r_mm, "r_mm")
    norm_deg = normalize_angle_deg(delta_theta_deg)
    k_r = _non_negative(radial_strength, "radial_strength")
    k_t = _non_negative(angular_strength, "angular_strength")
    sigma_r = _positive(radial_scale_mm, "radial_scale_mm")
    sigma_t = _positive(angular_scale_mm, "angular_scale_mm")

    theta_rad = math.radians(norm_deg)
    trig = angle_to_trig(theta=theta_rad)
    w_r = math.exp(-0.5 * (r / sigma_r) ** 2)
    w_t = math.exp(-0.5 * (r / sigma_t) ** 2)

    u_radial = _zero_clean(-k_r * w_r)
    u_angular = _zero_clean(-k_t * w_t * trig["cos"])
    u_total = _zero_clean(u_radial + u_angular)

    stiffness = (k_r / (sigma_r * sigma_r)) * w_r + (k_t / (sigma_t * sigma_t)) * w_t * trig["cos"]
    dU_dr = _zero_clean(r * stiffness)
    f_radial = _zero_clean(-dU_dr)
    dU_dtheta_rad = _zero_clean(k_t * w_t * trig["sin"])
    torque = _zero_clean(-dU_dtheta_rad)

    return {
        "r_mm": r,
        "delta_theta_deg": norm_deg,
        "delta_theta_rad": _zero_clean(theta_rad),
        "potential": u_total,
        "potential_radial": u_radial,
        "potential_angular": u_angular,
        "stiffness": _zero_clean(stiffness),
        "dU_dr": dU_dr,
        "dU_dtheta_rad": dU_dtheta_rad,
        "force_radial": f_radial,
        "torque": torque,
        "radial_envelope": _zero_clean(w_r),
        "angular_envelope": _zero_clean(w_t),
    }


def magsafe_potential(
    *,
    r_mm: float,
    delta_theta_deg: float,
    radial_strength: float = DEFAULT_RADIAL_STRENGTH,
    angular_strength: float = DEFAULT_ANGULAR_STRENGTH,
    radial_scale_mm: float = DEFAULT_RADIAL_SCALE_MM,
    angular_scale_mm: float = DEFAULT_ANGULAR_SCALE_MM,
) -> dict[str, object]:
    """Evaluate U(r, Δθ), its exact analytic derivatives, radial force, and torque."""
    terms = _potential_terms(
        r_mm=r_mm,
        delta_theta_deg=delta_theta_deg,
        radial_strength=radial_strength,
        angular_strength=angular_strength,
        radial_scale_mm=radial_scale_mm,
        angular_scale_mm=angular_scale_mm,
    )
    return {
        "schema": "aoi-trig-magsafe-potential/1",
        "r_mm": terms["r_mm"],
        "delta_theta_deg": terms["delta_theta_deg"],
        "delta_theta_rad": terms["delta_theta_rad"],
        "potential": terms["potential"],
        "potential_radial": terms["potential_radial"],
        "potential_angular": terms["potential_angular"],
        "dU_dr": terms["dU_dr"],
        "dU_dtheta_rad": terms["dU_dtheta_rad"],
        "force_radial": terms["force_radial"],
        "torque": terms["torque"],
        "radial_envelope": terms["radial_envelope"],
        "angular_envelope": terms["angular_envelope"],
    }


def magsafe_force_2d(
    *,
    dx_mm: float,
    dy_mm: float,
    delta_theta_deg: float,
    eps: float = 1e-12,
    radial_strength: float = DEFAULT_RADIAL_STRENGTH,
    angular_strength: float = DEFAULT_ANGULAR_STRENGTH,
    radial_scale_mm: float = DEFAULT_RADIAL_SCALE_MM,
    angular_scale_mm: float = DEFAULT_ANGULAR_SCALE_MM,
) -> dict[str, object]:
    """Singularity-free Cartesian gradient/force and alignment torque at (dx_mm, dy_mm, Δθ)."""
    dx = _zero_clean(_finite(dx_mm, "dx_mm"))
    dy = _zero_clean(_finite(dy_mm, "dy_mm"))
    tol = _tolerance(eps)
    r_mm = math.hypot(dx, dy)
    unit = normalize_2d(x=dx, y=dy, eps=tol)

    terms = _potential_terms(
        r_mm=r_mm,
        delta_theta_deg=delta_theta_deg,
        radial_strength=radial_strength,
        angular_strength=angular_strength,
        radial_scale_mm=radial_scale_mm,
        angular_scale_mm=angular_scale_mm,
    )

    if unit["degenerate"]:
        grad_x = 0.0
        grad_y = 0.0
        fx = 0.0
        fy = 0.0
        force_mag = 0.0
    else:
        stiffness = terms["stiffness"]
        grad_x = _zero_clean(stiffness * dx)
        grad_y = _zero_clean(stiffness * dy)
        fx = _zero_clean(-grad_x)
        fy = _zero_clean(-grad_y)
        force_mag = _zero_clean(math.hypot(fx, fy))

    return {
        "schema": "aoi-trig-magsafe-force/1",
        "dx_mm": dx,
        "dy_mm": dy,
        "r_mm": _zero_clean(r_mm),
        "degenerate_center": bool(unit["degenerate"]),
        "unit_radial": {"x": _zero_clean(unit["x"]), "y": _zero_clean(unit["y"])},
        "grad_x": grad_x,
        "grad_y": grad_y,
        "fx": fx,
        "fy": fy,
        "force_magnitude": force_mag,
        "torque": terms["torque"],
        "potential": terms["potential"],
        "delta_theta_deg": terms["delta_theta_deg"],
    }


def classify_magsafe_state(
    *,
    r_mm: float,
    delta_theta_deg: float,
    capture_radius_mm: float = DEFAULT_CAPTURE_RADIUS_MM,
    snap_radius_eps_mm: float = DEFAULT_SNAP_RADIUS_EPS_MM,
    snap_angle_eps_deg: float = DEFAULT_SNAP_ANGLE_EPS_DEG,
    speed_mm_s: float | None = None,
    angular_speed_deg_s: float | None = None,
    snap_speed_eps_mm_s: float | None = None,
    snap_angular_speed_eps_deg_s: float | None = None,
) -> dict[str, object]:
    """Classify a MagSafe offset as 'snapped', 'capturing', or 'outside' via ε thresholds."""
    r = _non_negative(r_mm, "r_mm")
    norm_deg = normalize_angle_deg(delta_theta_deg)
    capture_r = _positive(capture_radius_mm, "capture_radius_mm")
    r_eps = _non_negative(snap_radius_eps_mm, "snap_radius_eps_mm")
    a_eps = _non_negative(snap_angle_eps_deg, "snap_angle_eps_deg")

    if (speed_mm_s is None) != (snap_speed_eps_mm_s is None):
        raise ValueError("speed_mm_s and snap_speed_eps_mm_s must be provided together")
    if (angular_speed_deg_s is None) != (snap_angular_speed_eps_deg_s is None):
        raise ValueError("angular_speed_deg_s and snap_angular_speed_eps_deg_s must be provided together")

    velocity_snapped = True
    if speed_mm_s is not None and snap_speed_eps_mm_s is not None:
        v = _finite(speed_mm_s, "speed_mm_s")
        v_eps = _non_negative(snap_speed_eps_mm_s, "snap_speed_eps_mm_s")
        if abs(v) > v_eps:
            velocity_snapped = False
    if angular_speed_deg_s is not None and snap_angular_speed_eps_deg_s is not None:
        w = _finite(angular_speed_deg_s, "angular_speed_deg_s")
        w_eps = _non_negative(snap_angular_speed_eps_deg_s, "snap_angular_speed_eps_deg_s")
        if abs(w) > w_eps:
            velocity_snapped = False

    in_capture_zone = r <= capture_r
    position_snapped = (r <= r_eps) and (abs(norm_deg) <= a_eps)
    snapped = in_capture_zone and position_snapped and velocity_snapped
    state = "snapped" if snapped else ("capturing" if in_capture_zone else "outside")

    return {
        "schema": "aoi-trig-magsafe-state/1",
        "state": state,
        "in_capture_zone": in_capture_zone,
        "snapped": snapped,
        "r_mm": r,
        "delta_theta_deg": norm_deg,
        "radial_margin_mm": _zero_clean(capture_r - r),
        "angle_margin_deg": _zero_clean(a_eps - abs(norm_deg)),
        "capture_radius_mm": capture_r,
        "snap_radius_eps_mm": r_eps,
        "snap_angle_eps_deg": a_eps,
    }
