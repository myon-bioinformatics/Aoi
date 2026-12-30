"""Unit tests for Aoi triglib MagSafe potential, force, angle, and snap-state APIs (#706)."""

from __future__ import annotations

import math
import unittest

import aoi  # noqa: F401 — activate sibling path layout
from triglib import (
    angle_diff_deg,
    classify_magsafe_state,
    magsafe_force_2d,
    magsafe_potential,
    normalize_angle_deg,
    normalize_angle_rad,
)


class MagSafeMathTests(unittest.TestCase):
    def test_periodic_angle_normalization(self):
        cases = [
            (0.0, 0.0),
            (-0.0, 0.0),
            (180.0, 180.0),
            (-180.0, 180.0),
            (360.0, 0.0),
            (-360.0, 0.0),
            (540.0, 180.0),
            (-540.0, 180.0),
            (725.5, 5.5),
            (-725.5, -5.5),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                got = normalize_angle_deg(raw)
                self.assertEqual(got, expected)
                self.assertFalse(math.copysign(1.0, got) < 0 and got == 0.0)
                self.assertGreater(got, -180.0)
                self.assertLessEqual(got, 180.0)

        self.assertEqual(normalize_angle_rad(-0.0), 0.0)
        self.assertEqual(normalize_angle_rad(-math.pi), math.pi)
        self.assertEqual(normalize_angle_rad(math.tau), 0.0)
        self.assertAlmostEqual(normalize_angle_rad(2.5 * math.pi), 0.5 * math.pi, places=12)
        self.assertAlmostEqual(normalize_angle_rad(-2.5 * math.pi), -0.5 * math.pi, places=12)
        self.assertEqual(angle_diff_deg(10.0, 350.0), 20.0)
        self.assertEqual(angle_diff_deg(350.0, 10.0), -20.0)
        self.assertEqual(angle_diff_deg(-90.0, 90.0), 180.0)

    def test_symmetry_and_rotational_invariance(self):
        for r in (0.0, 2.5, 8.1, 18.0, 30.0):
            for angle in (15.0, 45.0, 90.0, 135.0, 179.5):
                with self.subTest(r=r, angle=angle):
                    pos = magsafe_potential(r_mm=r, delta_theta_deg=angle)
                    neg = magsafe_potential(r_mm=r, delta_theta_deg=-angle)
                    shifted = magsafe_potential(r_mm=r, delta_theta_deg=angle + 360.0)
                    self.assertAlmostEqual(pos["potential"], neg["potential"], places=12)
                    self.assertAlmostEqual(pos["force_radial"], neg["force_radial"], places=12)
                    self.assertAlmostEqual(pos["torque"], -neg["torque"], places=12)
                    self.assertAlmostEqual(pos["potential"], shifted["potential"], places=12)
                    self.assertAlmostEqual(pos["torque"], shifted["torque"], places=12)
                    if r > 0:
                        self.assertLess(pos["force_radial"], 0.0)
                    if 0.0 < angle < 180.0:
                        self.assertLess(pos["torque"], 0.0)

        # 2D rotational invariance of force magnitude
        base = magsafe_force_2d(dx_mm=6.0, dy_mm=0.0, delta_theta_deg=30.0)
        for phi in (0.0, 37.0, 90.0, 143.0, 270.0):
            rad = math.radians(phi)
            rot = magsafe_force_2d(dx_mm=6.0 * math.cos(rad), dy_mm=6.0 * math.sin(rad), delta_theta_deg=30.0)
            self.assertAlmostEqual(rot["force_magnitude"], base["force_magnitude"], places=12)
            self.assertAlmostEqual(rot["potential"], base["potential"], places=12)
            self.assertAlmostEqual(rot["torque"], base["torque"], places=12)

    def test_origin_stability_without_division_by_zero_or_negative_zero(self):
        pot = magsafe_potential(r_mm=0.0, delta_theta_deg=0.0)
        for key in ("dU_dr", "dU_dtheta_rad", "force_radial", "torque"):
            self.assertEqual(pot[key], 0.0)
            self.assertGreaterEqual(math.copysign(1.0, pot[key]), 0.0)
        self.assertTrue(math.isfinite(pot["potential"]))
        self.assertAlmostEqual(pot["potential"], -1.35, places=12)

        origin = magsafe_force_2d(dx_mm=0.0, dy_mm=0.0, delta_theta_deg=25.0)
        self.assertTrue(origin["degenerate_center"])
        for key in ("grad_x", "grad_y", "fx", "fy", "force_magnitude"):
            self.assertEqual(origin[key], 0.0)
            self.assertGreaterEqual(math.copysign(1.0, origin[key]), 0.0)
        self.assertTrue(math.isfinite(origin["potential"]))
        self.assertLess(origin["torque"], 0.0)

        tiny = magsafe_force_2d(dx_mm=1e-13, dy_mm=-1e-13, delta_theta_deg=0.0, eps=1e-12)
        self.assertTrue(tiny["degenerate_center"])
        self.assertEqual((tiny["fx"], tiny["fy"]), (0.0, 0.0))

    def test_analytic_derivatives_match_central_finite_differences(self):
        dr = 1e-5
        dtheta_rad = 1e-6
        dtheta_deg = math.degrees(dtheta_rad)
        for r in (0.5, 4.0, 8.1, 14.0):
            for angle in (-120.0, -35.0, 0.0, 28.0, 150.0):
                with self.subTest(r=r, angle=angle):
                    center = magsafe_potential(r_mm=r, delta_theta_deg=angle)
                    u_rp = magsafe_potential(r_mm=r + dr, delta_theta_deg=angle)["potential"]
                    u_rm = magsafe_potential(r_mm=r - dr, delta_theta_deg=angle)["potential"]
                    fd_r = (u_rp - u_rm) / (2.0 * dr)
                    self.assertAlmostEqual(center["dU_dr"], fd_r, places=7)
                    self.assertAlmostEqual(center["force_radial"], -fd_r, places=7)

                    u_tp = magsafe_potential(r_mm=r, delta_theta_deg=angle + dtheta_deg)["potential"]
                    u_tm = magsafe_potential(r_mm=r, delta_theta_deg=angle - dtheta_deg)["potential"]
                    fd_t = (u_tp - u_tm) / (2.0 * dtheta_rad)
                    self.assertAlmostEqual(center["dU_dtheta_rad"], fd_t, places=7)
                    self.assertAlmostEqual(center["torque"], -fd_t, places=7)

        # Check Cartesian gradient matches radial force
        f2d = magsafe_force_2d(dx_mm=3.0, dy_mm=4.0, delta_theta_deg=40.0)
        pot = magsafe_potential(r_mm=5.0, delta_theta_deg=40.0)
        self.assertAlmostEqual(f2d["force_magnitude"], abs(pot["force_radial"]), places=12)
        self.assertAlmostEqual(f2d["fx"] * 0.6 + f2d["fy"] * 0.8, pot["force_radial"], places=12)

    def test_classify_magsafe_state_boundaries(self):
        snapped_edge = classify_magsafe_state(
            r_mm=0.5,
            delta_theta_deg=-1.5,
            capture_radius_mm=18.0,
            snap_radius_eps_mm=0.5,
            snap_angle_eps_deg=1.5,
        )
        self.assertEqual(snapped_edge["state"], "snapped")
        self.assertTrue(snapped_edge["snapped"])
        self.assertTrue(snapped_edge["in_capture_zone"])

        just_outside_r = classify_magsafe_state(
            r_mm=0.5 + 1e-9,
            delta_theta_deg=0.0,
            capture_radius_mm=18.0,
            snap_radius_eps_mm=0.5,
            snap_angle_eps_deg=1.5,
        )
        self.assertEqual(just_outside_r["state"], "capturing")
        self.assertFalse(just_outside_r["snapped"])

        just_outside_theta = classify_magsafe_state(
            r_mm=0.0,
            delta_theta_deg=1.5 + 1e-9,
            capture_radius_mm=18.0,
            snap_radius_eps_mm=0.5,
            snap_angle_eps_deg=1.5,
        )
        self.assertEqual(just_outside_theta["state"], "capturing")
        self.assertFalse(just_outside_theta["snapped"])

        capture_edge = classify_magsafe_state(r_mm=18.0, delta_theta_deg=0.0, capture_radius_mm=18.0)
        self.assertEqual(capture_edge["state"], "capturing")
        self.assertTrue(capture_edge["in_capture_zone"])

        outside_edge = classify_magsafe_state(r_mm=18.0 + 1e-9, delta_theta_deg=0.0, capture_radius_mm=18.0)
        self.assertEqual(outside_edge["state"], "outside")
        self.assertFalse(outside_edge["in_capture_zone"])

        # snap_radius_eps_mm > capture_radius_mm still requires in_capture_zone
        capped = classify_magsafe_state(
            r_mm=5.0,
            delta_theta_deg=0.0,
            capture_radius_mm=4.0,
            snap_radius_eps_mm=10.0,
            snap_angle_eps_deg=5.0,
        )
        self.assertEqual(capped["state"], "outside")
        self.assertFalse(capped["snapped"])

        # Optional speed gating
        moving = classify_magsafe_state(
            r_mm=0.1,
            delta_theta_deg=0.2,
            speed_mm_s=2.0,
            snap_speed_eps_mm_s=0.5,
        )
        self.assertEqual(moving["state"], "capturing")
        settled = classify_magsafe_state(
            r_mm=0.1,
            delta_theta_deg=0.2,
            speed_mm_s=0.5,
            snap_speed_eps_mm_s=0.5,
            angular_speed_deg_s=-1.0,
            snap_angular_speed_eps_deg_s=1.0,
        )
        self.assertEqual(settled["state"], "snapped")

    def test_invalid_inputs_rejected(self):
        for bad in (math.nan, math.inf, -math.inf, True, False, "1.0"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalize_angle_deg(bad)  # type: ignore[arg-type]
                with self.assertRaises(ValueError):
                    normalize_angle_rad(bad)  # type: ignore[arg-type]
                with self.assertRaises(ValueError):
                    magsafe_potential(r_mm=bad, delta_theta_deg=0.0)  # type: ignore[arg-type]

        with self.assertRaises(ValueError):
            magsafe_potential(r_mm=-0.1, delta_theta_deg=0.0)
        with self.assertRaises(ValueError):
            magsafe_potential(r_mm=1.0, delta_theta_deg=0.0, radial_scale_mm=0.0)
        with self.assertRaises(ValueError):
            magsafe_potential(r_mm=1.0, delta_theta_deg=0.0, angular_scale_mm=-1.0)
        with self.assertRaises(ValueError):
            magsafe_potential(r_mm=1.0, delta_theta_deg=0.0, radial_strength=-1.0)
        with self.assertRaises(ValueError):
            magsafe_force_2d(dx_mm=1.0, dy_mm=0.0, delta_theta_deg=0.0, eps=-1e-9)
        with self.assertRaises(ValueError):
            classify_magsafe_state(r_mm=0.0, delta_theta_deg=0.0, capture_radius_mm=0.0)
        with self.assertRaises(ValueError):
            classify_magsafe_state(r_mm=0.0, delta_theta_deg=0.0, snap_radius_eps_mm=-0.1)
        with self.assertRaises(ValueError):
            classify_magsafe_state(r_mm=0.0, delta_theta_deg=0.0, speed_mm_s=0.1)
        with self.assertRaises(ValueError):
            classify_magsafe_state(r_mm=0.0, delta_theta_deg=0.0, snap_angular_speed_eps_deg_s=1.0)


if __name__ == "__main__":
    unittest.main()
