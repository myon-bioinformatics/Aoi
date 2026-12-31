"""Aoi-owned rigid-pose and camera-projection primitives (AR / 3D foundation).

Stdlib only. Right-handed coordinates, quaternions ``(w, x, y, z)``, camera
looking down local ``-Z`` with ``+Y`` up; see ``poselib.pose`` for the fixed
conventions. Proposition checks stay in ``research/hamilton-algebra`` and
``research/six-dof-rigid-body``; this package is the reusable API.
"""

from poselib.pose import (
    IDENTITY_ROTATION,
    Mat3,
    Quat,
    RigidTransform,
    Vec3,
    apply_to_direction,
    apply_to_point,
    compose,
    focal_from_fov,
    fov_from_focal,
    identity_pose,
    inverse,
    look_at,
    matrix_to_quaternion,
    pose_from_axis_angle,
    pose_from_quaternion,
    project_point,
    project_world_point,
    quaternion_from_axis_angle,
    quaternion_normalize,
    quaternion_slerp,
    quaternion_to_matrix,
    relative_pose,
    unproject_pixel,
)

__all__ = (
    "IDENTITY_ROTATION",
    "Mat3",
    "Quat",
    "RigidTransform",
    "Vec3",
    "apply_to_direction",
    "apply_to_point",
    "compose",
    "focal_from_fov",
    "fov_from_focal",
    "identity_pose",
    "inverse",
    "look_at",
    "matrix_to_quaternion",
    "pose_from_axis_angle",
    "pose_from_quaternion",
    "project_point",
    "project_world_point",
    "quaternion_from_axis_angle",
    "quaternion_normalize",
    "quaternion_slerp",
    "quaternion_to_matrix",
    "relative_pose",
    "unproject_pixel",
)
