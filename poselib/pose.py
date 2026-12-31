"""Rigid pose (SE(3)) and pinhole projection primitives for AR / 3D work.

Stdlib only. Conventions, fixed here so every consumer shares one meaning:

- Right-handed coordinates; vectors are column vectors, ``p' = R p + t``.
- Quaternions are ``(w, x, y, z)`` and unit length for rotations.
- A camera looks down its local ``-Z`` axis with ``+X`` right and ``+Y`` up
  (OpenGL / WebXR style). Pixel ``v`` therefore grows downward:
  ``u = cx + fx * x / (-z)``, ``v = cy - fy * y / (-z)`` for ``z < 0``.
- ``compose(a, b)`` applies ``b`` first, then ``a`` (matrix product order).

The proposition side stays in ``research/hamilton-algebra`` (quaternion
algebra) and ``research/six-dof-rigid-body`` (Euler ZYX / SO(3) checks);
this package is the reusable API those checks do not provide: pose
composition and inversion, quaternion <-> matrix conversion, slerp,
look-at camera pose, and perspective projection / unprojection.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass

Vec3 = tuple[float, float, float]
Mat3 = tuple[Vec3, Vec3, Vec3]
Quat = tuple[float, float, float, float]  # (w, x, y, z)


def _finite(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number, got {value!r}")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return result


def _vec3(value: Vec3, name: str) -> Vec3:
    try:
        x, y, z = value
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a 3-vector, got {value!r}") from exc
    return (_finite(x, f"{name}[0]"), _finite(y, f"{name}[1]"), _finite(z, f"{name}[2]"))


def _quat(value: Quat, name: str = "quaternion") -> Quat:
    try:
        w, x, y, z = value
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a 4-vector (w, x, y, z), got {value!r}") from exc
    return (
        _finite(w, f"{name}[0]"),
        _finite(x, f"{name}[1]"),
        _finite(y, f"{name}[2]"),
        _finite(z, f"{name}[3]"),
    )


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


# Squaring smaller lengths can yield subnormal results (or zero). Retain the
# ordinary arithmetic exactly, but scale before squaring outside that range.
_MIN_SAFE_NORM = math.sqrt(sys.float_info.min)


def _scaled_unit(values: tuple[float, ...], name: str) -> tuple[float, ...]:
    if not all(math.isfinite(v) for v in values):
        raise ValueError(f"{name} must be finite")
    scale = max(abs(v) for v in values)
    if scale == 0.0:
        raise ValueError(f"{name} must be non-zero")
    scaled = tuple(v / scale for v in values)
    length = math.hypot(*scaled)
    return tuple(v / length for v in scaled)


def _unit(a: Vec3, name: str) -> Vec3:
    length = _norm(a)
    if not math.isfinite(length) or length < _MIN_SAFE_NORM:
        x, y, z = _scaled_unit(a, name)
        return (x, y, z)
    return (a[0] / length, a[1] / length, a[2] / length)


def _mat_vec(r: Mat3, v: Vec3) -> Vec3:
    return (_dot(r[0], v), _dot(r[1], v), _dot(r[2], v))


def _mat_t_vec(r: Mat3, v: Vec3) -> Vec3:
    return (
        r[0][0] * v[0] + r[1][0] * v[1] + r[2][0] * v[2],
        r[0][1] * v[0] + r[1][1] * v[1] + r[2][1] * v[2],
        r[0][2] * v[0] + r[1][2] * v[1] + r[2][2] * v[2],
    )


def _mat_mul(a: Mat3, b: Mat3) -> Mat3:
    return tuple(
        tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] for j in range(3))
        for i in range(3)
    )  # type: ignore[return-value]


IDENTITY_ROTATION: Mat3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


@dataclass(frozen=True)
class RigidTransform:
    """A rigid pose ``p' = rotation @ p + translation`` (an element of SE(3))."""

    rotation: Mat3 = IDENTITY_ROTATION
    translation: Vec3 = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        rows = tuple(_vec3(row, f"rotation[{i}]") for i, row in enumerate(self.rotation))
        if len(rows) != 3:
            raise ValueError(f"rotation must have 3 rows, got {self.rotation!r}")
        object.__setattr__(self, "rotation", rows)
        object.__setattr__(self, "translation", _vec3(self.translation, "translation"))


def identity_pose() -> RigidTransform:
    return RigidTransform()


def quaternion_normalize(q: Quat) -> Quat:
    w, x, y, z = _quat(q)
    length = math.sqrt(w * w + x * x + y * y + z * z)
    if not math.isfinite(length) or length < _MIN_SAFE_NORM:
        w, x, y, z = _scaled_unit((w, x, y, z), "quaternion")
        return (w, x, y, z)
    return (w / length, x / length, y / length, z / length)


def quaternion_from_axis_angle(axis: Vec3, angle_rad: float) -> Quat:
    unit = _unit(_vec3(axis, "axis"), "axis")
    half = _finite(angle_rad, "angle_rad") / 2.0
    s = math.sin(half)
    return (math.cos(half), unit[0] * s, unit[1] * s, unit[2] * s)


def quaternion_to_matrix(q: Quat) -> Mat3:
    """Rotation matrix of a quaternion (normalized first; sign-insensitive)."""
    w, x, y, z = quaternion_normalize(q)
    return (
        (1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - w * z), 2.0 * (x * z + w * y)),
        (2.0 * (x * y + w * z), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - w * x)),
        (2.0 * (x * z - w * y), 2.0 * (y * z + w * x), 1.0 - 2.0 * (x * x + y * y)),
    )


def matrix_to_quaternion(r: Mat3) -> Quat:
    """Unit quaternion of a rotation matrix, with canonical sign ``w >= 0``.

    Uses the largest-diagonal branch so 180-degree rotations stay stable.
    The input is assumed to be a rotation matrix; it is not re-orthonormalized.
    """
    rows = tuple(_vec3(row, f"rotation[{i}]") for i, row in enumerate(r))
    if len(rows) != 3:
        raise ValueError(f"rotation must have 3 rows, got {r!r}")
    (m00, m01, m02), (m10, m11, m12), (m20, m21, m22) = rows
    trace = m00 + m11 + m22
    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        q = (s / 4.0, (m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s)
    elif m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2.0
        q = ((m21 - m12) / s, s / 4.0, (m01 + m10) / s, (m02 + m20) / s)
    elif m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2.0
        q = ((m02 - m20) / s, (m01 + m10) / s, s / 4.0, (m12 + m21) / s)
    else:
        s = math.sqrt(1.0 + m22 - m00 - m11) * 2.0
        q = ((m10 - m01) / s, (m02 + m20) / s, (m12 + m21) / s, s / 4.0)
    w, x, y, z = quaternion_normalize(q)
    if w < 0.0:
        w, x, y, z = -w, -x, -y, -z
    return (w, x, y, z)


def quaternion_slerp(q0: Quat, q1: Quat, t: float) -> Quat:
    """Shortest-arc spherical interpolation between two orientations."""
    fraction = _finite(t, "t")
    if not 0.0 <= fraction <= 1.0:
        raise ValueError(f"t must be in [0, 1], got {t!r}")
    a = quaternion_normalize(q0)
    b = quaternion_normalize(q1)
    dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]
    if dot < 0.0:  # q and -q are the same rotation; take the short arc
        b = (-b[0], -b[1], -b[2], -b[3])
        dot = -dot
    if dot > 1.0 - 1e-12:  # nearly identical: normalized lerp is stable here
        return quaternion_normalize(
            tuple(a[i] + fraction * (b[i] - a[i]) for i in range(4))  # type: ignore[arg-type]
        )
    theta = math.acos(min(1.0, dot))
    sin_theta = math.sin(theta)
    wa = math.sin((1.0 - fraction) * theta) / sin_theta
    wb = math.sin(fraction * theta) / sin_theta
    return tuple(wa * a[i] + wb * b[i] for i in range(4))  # type: ignore[return-value]


def pose_from_quaternion(q: Quat, translation: Vec3 = (0.0, 0.0, 0.0)) -> RigidTransform:
    return RigidTransform(quaternion_to_matrix(q), translation)


def pose_from_axis_angle(
    axis: Vec3, angle_rad: float, translation: Vec3 = (0.0, 0.0, 0.0)
) -> RigidTransform:
    return pose_from_quaternion(quaternion_from_axis_angle(axis, angle_rad), translation)


def compose(a: RigidTransform, b: RigidTransform) -> RigidTransform:
    """The pose that applies ``b`` first, then ``a``."""
    rotated = _mat_vec(a.rotation, b.translation)
    return RigidTransform(
        _mat_mul(a.rotation, b.rotation),
        (
            rotated[0] + a.translation[0],
            rotated[1] + a.translation[1],
            rotated[2] + a.translation[2],
        ),
    )


def inverse(pose: RigidTransform) -> RigidTransform:
    """The inverse pose: ``compose(pose, inverse(pose))`` is the identity."""
    r = pose.rotation
    transposed: Mat3 = (
        (r[0][0], r[1][0], r[2][0]),
        (r[0][1], r[1][1], r[2][1]),
        (r[0][2], r[1][2], r[2][2]),
    )
    back = _mat_t_vec(r, pose.translation)
    return RigidTransform(transposed, (-back[0], -back[1], -back[2]))


def relative_pose(a: RigidTransform, b: RigidTransform) -> RigidTransform:
    """``b`` expressed in ``a``'s frame: ``compose(inverse(a), b)``."""
    return compose(inverse(a), b)


def apply_to_point(pose: RigidTransform, point: Vec3) -> Vec3:
    rotated = _mat_vec(pose.rotation, _vec3(point, "point"))
    return (
        rotated[0] + pose.translation[0],
        rotated[1] + pose.translation[1],
        rotated[2] + pose.translation[2],
    )


def apply_to_direction(pose: RigidTransform, direction: Vec3) -> Vec3:
    """Rotate a direction; translation does not apply."""
    return _mat_vec(pose.rotation, _vec3(direction, "direction"))


def look_at(eye: Vec3, target: Vec3, up: Vec3 = (0.0, 1.0, 0.0)) -> RigidTransform:
    """Camera pose (camera -> world) at ``eye`` looking at ``target``.

    The camera looks down its local ``-Z``; ``up`` only fixes the roll and
    must not be parallel to the viewing direction.
    """
    eye_v = _vec3(eye, "eye")
    target_v = _vec3(target, "target")
    up_v = _vec3(up, "up")
    forward = _unit(
        (target_v[0] - eye_v[0], target_v[1] - eye_v[1], target_v[2] - eye_v[2]),
        "target - eye",
    )
    right = _unit(_cross(forward, up_v), "up (parallel to viewing direction?)")
    true_up = _cross(right, forward)
    back = (-forward[0], -forward[1], -forward[2])
    # Columns are the camera axes in world coordinates.
    rotation: Mat3 = (
        (right[0], true_up[0], back[0]),
        (right[1], true_up[1], back[1]),
        (right[2], true_up[2], back[2]),
    )
    return RigidTransform(rotation, eye_v)


def focal_from_fov(fov_rad: float, size_px: float) -> float:
    """Focal length in pixels for a field of view spanning ``size_px`` pixels."""
    fov = _finite(fov_rad, "fov_rad")
    size = _finite(size_px, "size_px")
    if not 0.0 < fov < math.pi:
        raise ValueError(f"fov_rad must be in (0, pi), got {fov_rad!r}")
    if size <= 0.0:
        raise ValueError(f"size_px must be positive, got {size_px!r}")
    return (size / 2.0) / math.tan(fov / 2.0)


def fov_from_focal(focal_px: float, size_px: float) -> float:
    focal = _finite(focal_px, "focal_px")
    size = _finite(size_px, "size_px")
    if focal <= 0.0:
        raise ValueError(f"focal_px must be positive, got {focal_px!r}")
    if size <= 0.0:
        raise ValueError(f"size_px must be positive, got {size_px!r}")
    return 2.0 * math.atan((size / 2.0) / focal)


def _intrinsics(fx: float, fy: float, cx: float, cy: float) -> tuple[float, float, float, float]:
    fx_v, fy_v = _finite(fx, "fx"), _finite(fy, "fy")
    if fx_v <= 0.0 or fy_v <= 0.0:
        raise ValueError(f"fx and fy must be positive, got fx={fx!r}, fy={fy!r}")
    return fx_v, fy_v, _finite(cx, "cx"), _finite(cy, "cy")


def project_point(
    point_camera: Vec3, *, fx: float, fy: float, cx: float, cy: float
) -> tuple[float, float, float]:
    """Project a camera-frame point to ``(u, v, depth)`` pixels.

    ``depth`` is the positive distance along the viewing direction (``-z``).
    Points on or behind the camera plane (``z >= 0``) raise ``ValueError``
    instead of projecting to a mirrored pixel.
    """
    x, y, z = _vec3(point_camera, "point_camera")
    fx_v, fy_v, cx_v, cy_v = _intrinsics(fx, fy, cx, cy)
    if z >= 0.0:
        raise ValueError(f"point is on or behind the camera plane (z={z!r} >= 0)")
    depth = -z
    return (cx_v + fx_v * x / depth, cy_v - fy_v * y / depth, depth)


def unproject_pixel(
    u: float, v: float, depth: float, *, fx: float, fy: float, cx: float, cy: float
) -> Vec3:
    """The camera-frame point at pixel ``(u, v)`` and viewing ``depth`` (> 0)."""
    u_v, v_v = _finite(u, "u"), _finite(v, "v")
    depth_v = _finite(depth, "depth")
    if depth_v <= 0.0:
        raise ValueError(f"depth must be positive, got {depth!r}")
    fx_v, fy_v, cx_v, cy_v = _intrinsics(fx, fy, cx, cy)
    return (
        (u_v - cx_v) * depth_v / fx_v,
        -(v_v - cy_v) * depth_v / fy_v,
        -depth_v,
    )


def project_world_point(
    camera_pose: RigidTransform,
    point_world: Vec3,
    *,
    fx: float,
    fy: float,
    cx: float,
    cy: float,
) -> tuple[float, float, float]:
    """Project a world point through a camera pose (camera -> world)."""
    point_camera = apply_to_point(inverse(camera_pose), point_world)
    return project_point(point_camera, fx=fx, fy=fy, cx=cx, cy=cy)
