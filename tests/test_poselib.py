"""Aoi poselib: SE(3) pose composition/inversion and pinhole projection."""

from __future__ import annotations

import math
import unittest

from poselib import (
    RigidTransform,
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

INTRINSICS = {"fx": 600.0, "fy": 600.0, "cx": 320.0, "cy": 240.0}


class PoseTests(unittest.TestCase):
    def assertVecAlmostEqual(self, got, want, places=12):
        self.assertEqual(len(got), len(want))
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, w, places=places)

    def test_quarter_turn_about_z_maps_x_to_y(self):
        pose = pose_from_axis_angle((0.0, 0.0, 2.0), math.pi / 2.0, (1.0, 0.0, 0.0))
        self.assertVecAlmostEqual(apply_to_point(pose, (1.0, 0.0, 0.0)), (1.0, 1.0, 0.0))
        # Directions rotate but do not translate.
        self.assertVecAlmostEqual(apply_to_direction(pose, (1.0, 0.0, 0.0)), (0.0, 1.0, 0.0))

    def test_compose_applies_right_operand_first_and_inverse_roundtrips(self):
        a = pose_from_axis_angle((0.0, 1.0, 0.0), 0.7, (1.0, -2.0, 0.5))
        b = pose_from_axis_angle((1.0, 1.0, 0.0), -1.1, (0.25, 3.0, -1.0))
        point = (0.4, -0.9, 2.0)
        self.assertVecAlmostEqual(
            apply_to_point(compose(a, b), point),
            apply_to_point(a, apply_to_point(b, point)),
        )
        identity = compose(a, inverse(a))
        self.assertVecAlmostEqual(apply_to_point(identity, point), point)
        self.assertVecAlmostEqual(identity.translation, (0.0, 0.0, 0.0))
        self.assertVecAlmostEqual(
            apply_to_point(relative_pose(a, compose(a, b)), point),
            apply_to_point(b, point),
        )
        self.assertEqual(identity_pose(), RigidTransform())

    def test_quaternion_matrix_roundtrip_including_half_turns(self):
        for axis, angle in (
            ((0.0, 0.0, 1.0), 0.3),
            ((1.0, 0.0, 0.0), math.pi),  # 180-degree branch (x largest)
            ((0.0, 1.0, 0.0), math.pi),
            ((0.0, 0.0, 1.0), math.pi),
            ((1.0, 2.0, 3.0), 2.4),
            ((1.0, 1.0, 1.0), 2.0 * math.pi / 3.0),
        ):
            with self.subTest(axis=axis, angle=angle):
                q = quaternion_from_axis_angle(axis, angle)
                back = matrix_to_quaternion(quaternion_to_matrix(q))
                # q and -q are one rotation; the canonical sign is w >= 0.
                self.assertGreaterEqual(back[0], 0.0)
                sign = 1.0 if sum(x * y for x, y in zip(q, back)) >= 0.0 else -1.0
                self.assertVecAlmostEqual(back, tuple(sign * c for c in q))
        # Non-unit input is normalized, sign does not matter.
        q = quaternion_from_axis_angle((0.0, 0.0, 1.0), math.pi / 2.0)
        scaled = tuple(-3.0 * c for c in q)
        self.assertEqual(quaternion_to_matrix(scaled), quaternion_to_matrix(q))
        pose = pose_from_quaternion(q, (1.0, 2.0, 3.0))
        self.assertVecAlmostEqual(apply_to_point(pose, (1.0, 0.0, 0.0)), (1.0, 3.0, 3.0))

    def test_normalization_is_scale_invariant_for_extreme_finite_inputs(self):
        for scale in (1e308, 1e-155, 1e-300, math.ulp(0.0)):
            with self.subTest(scale=scale):
                want = 1.0 / math.sqrt(2.0)
                q = quaternion_normalize((scale, -scale, 0.0, 0.0))
                self.assertVecAlmostEqual(q, (want, -want, 0.0, 0.0))
                self.assertAlmostEqual(math.hypot(*q), 1.0)
                pose = pose_from_axis_angle((scale, 0.0, 0.0), math.pi / 2.0)
                self.assertVecAlmostEqual(apply_to_direction(pose, (0.0, 1.0, 0.0)),
                                          (0.0, 0.0, 1.0))
                self.assertVecAlmostEqual(apply_to_direction(pose_from_quaternion(q), (0.0, 1.0, 0.0)),
                                          (0.0, 0.0, -1.0))
        for q in ((0.0, 0.0, 0.0, 0.0), (math.nan, 1.0, 0.0, 0.0), (math.inf, 1.0, 0.0, 0.0)):
            with self.subTest(q=q), self.assertRaises(ValueError):
                quaternion_normalize(q)
        for axis in ((0.0, 0.0, 0.0), (math.nan, 0.0, 0.0), (math.inf, 0.0, 0.0)):
            with self.subTest(axis=axis), self.assertRaises(ValueError):
                quaternion_from_axis_angle(axis, math.pi / 2.0)
        with self.assertRaises(ValueError):
            look_at((-1e308, 0.0, 0.0), (1e308, 0.0, 0.0))

    def test_ordinary_normalization_keeps_existing_arithmetic_exact(self):
        for q in ((1.0, -2.0, 3.0, -4.0), (0.0, 0.2, 0.3, 0.4), (2.0, 0.0, 0.0, 0.0)):
            w, x, y, z = q
            length = math.sqrt(w*w + x*x + y*y + z*z)
            self.assertEqual(quaternion_normalize(q), tuple(v/length for v in q))
        for axis in ((1.0, 2.0, 3.0), (0.01, -0.2, 0.4), (0.0, 0.0, 3.0)):
            x, y, z = axis
            length = math.sqrt(x*x + y*y + z*z)
            half = 0.35
            sine = math.sin(half)
            self.assertEqual(quaternion_from_axis_angle(axis, 0.7),
                             (math.cos(half), (x/length)*sine, (y/length)*sine, (z/length)*sine))

    def test_slerp_midpoint_and_short_arc(self):
        q0 = quaternion_from_axis_angle((0.0, 0.0, 1.0), 0.0)
        q1 = quaternion_from_axis_angle((0.0, 0.0, 1.0), math.pi / 2.0)
        mid = quaternion_slerp(q0, q1, 0.5)
        want = quaternion_from_axis_angle((0.0, 0.0, 1.0), math.pi / 4.0)
        self.assertVecAlmostEqual(mid, want)
        self.assertVecAlmostEqual(quaternion_slerp(q0, q1, 0.0), q0)
        # Negated endpoint is the same rotation; slerp must not swing around.
        negated = tuple(-c for c in q1)
        self.assertVecAlmostEqual(quaternion_slerp(q0, negated, 1.0), q1)
        with self.assertRaises(ValueError):
            quaternion_slerp(q0, q1, 1.5)


class CameraTests(unittest.TestCase):
    def assertVecAlmostEqual(self, got, want, places=12):
        for g, w in zip(got, want):
            self.assertAlmostEqual(g, w, places=places)

    def test_look_at_axes_and_world_projection(self):
        camera = look_at((0.0, 0.0, 5.0), (0.0, 0.0, 0.0))
        # Target projects to the principal point at depth 5.
        u, v, depth = project_world_point(camera, (0.0, 0.0, 0.0), **INTRINSICS)
        self.assertVecAlmostEqual((u, v, depth), (320.0, 240.0, 5.0))
        # World +X is camera right (u grows); world +Y is camera up (v shrinks).
        u_right, _, _ = project_world_point(camera, (1.0, 0.0, 0.0), **INTRINSICS)
        _, v_up, _ = project_world_point(camera, (0.0, 1.0, 0.0), **INTRINSICS)
        self.assertAlmostEqual(u_right, 320.0 + 600.0 / 5.0)
        self.assertAlmostEqual(v_up, 240.0 - 600.0 / 5.0)
        with self.assertRaises(ValueError):
            look_at((0.0, 0.0, 0.0), (0.0, 1.0, 0.0))  # up parallel to view
        with self.assertRaises(ValueError):
            look_at((1.0, 1.0, 1.0), (1.0, 1.0, 1.0))  # eye == target

    def test_project_unproject_roundtrip_and_behind_camera(self):
        point = (0.3, -0.2, -2.0)
        u, v, depth = project_point(point, **INTRINSICS)
        self.assertAlmostEqual(depth, 2.0)
        self.assertVecAlmostEqual(unproject_pixel(u, v, depth, **INTRINSICS), point)
        for behind in ((0.0, 0.0, 0.0), (1.0, 0.0, 1.0)):
            with self.subTest(behind=behind), self.assertRaises(ValueError):
                project_point(behind, **INTRINSICS)
        with self.assertRaises(ValueError):
            unproject_pixel(320.0, 240.0, 0.0, **INTRINSICS)
        with self.assertRaises(ValueError):
            project_point(point, fx=0.0, fy=600.0, cx=320.0, cy=240.0)

    def test_fov_focal_roundtrip(self):
        focal = focal_from_fov(math.pi / 2.0, 640.0)
        self.assertAlmostEqual(focal, 320.0)
        self.assertAlmostEqual(fov_from_focal(focal, 640.0), math.pi / 2.0)
        for bad in ((0.0, 640.0), (math.pi, 640.0), (1.0, 0.0)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                focal_from_fov(*bad)

    def test_invalid_inputs_raise(self):
        for make in (
            lambda: pose_from_axis_angle((0.0, 0.0, 0.0), 1.0),
            lambda: pose_from_quaternion((0.0, 0.0, 0.0, 0.0)),
            lambda: RigidTransform(translation=(math.nan, 0.0, 0.0)),
            lambda: RigidTransform(translation=(True, 0.0, 0.0)),
            lambda: apply_to_point(identity_pose(), (1.0, 2.0)),
        ):
            with self.assertRaises(ValueError):
                make()


if __name__ == "__main__":
    unittest.main()
