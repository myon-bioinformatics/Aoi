"""Unit tests for triglib.magsafe (Aoi#706)."""

from __future__ import annotations

import math
import unittest

from triglib import (
    MAGSAFE_DEFAULT_PARAMS,
    MAGSAFE_SCHEMA,
    magsafe_evaluate,
    magsafe_gradient,
    magsafe_potential,
    normalize_angle_deg,
)


class MagSafeMathTests(unittest.TestCase):
    def test_periodic_angle_normalization_boundaries(self) -> None:
        cases = [
            (-540.0, 180.0),
            (-360.0, 0.0),
            (-181.0, 179.0),
            (-180.0, -180.0),
            (-0.0, 0.0),
            (0.0, 0.0),
            (180.0, 180.0),
            (181.0, -179.0),
            (360.0, 0.0),
            (540.0, -180.0),
        ]
        for raw, expected_abs in cases:
            with self.subTest(raw=raw):
                got = normalize_angle_deg(raw)
                self.assertGreaterEqual(got, -180.0)
                self.assertLessEqual(got, 180.0)
                if expected_abs == 0.0:
                    self.assertEqual(got, 0.0)
                    self.assertEqual(math.copysign(1.0, got), 1.0)
                else:
                    self.assertAlmostEqual(abs(got), abs(expected_abs), places=12)

        wrapped = magsafe_evaluate(x_mm=0.0, y_mm=0.0, delta_theta_deg=361.0)
        direct = magsafe_evaluate(x_mm=0.0, y_mm=0.0, delta_theta_deg=1.0)
        self.assertEqual(wrapped["schema"], MAGSAFE_SCHEMA)
        self.assertEqual(wrapped["delta_theta_deg"], direct["delta_theta_deg"])
        self.assertAlmostEqual(float(wrapped["potential"]), float(direct["potential"]), places=12)
        self.assertTrue(wrapped["snapped"])

    def test_symmetry_properties(self) -> None:
        for r in (0.0, 3.0, 8.0, 15.0):
            for deg in (10.0, 45.0, 90.0, 150.0):
                with self.subTest(r=r, deg=deg):
                    u_pos = magsafe_potential(r_mm=r, delta_theta_deg=deg)
                    u_neg = magsafe_potential(r_mm=r, delta_theta_deg=-deg)
                    self.assertAlmostEqual(u_pos, u_neg, places=12)

                    g_pos = magsafe_gradient(x_mm=r, y_mm=0.0, delta_theta_deg=deg)
                    g_neg = magsafe_gradient(x_mm=r, y_mm=0.0, delta_theta_deg=-deg)
                    self.assertAlmostEqual(float(g_pos["torque"]), -float(g_neg["torque"]), places=12)
                    self.assertLess(float(g_pos["torque"]), 0.0)
                    self.assertGreater(float(g_neg["torque"]), 0.0)

        zero_t = magsafe_gradient(x_mm=5.0, y_mm=2.0, delta_theta_deg=0.0)
        pi_t = magsafe_gradient(x_mm=5.0, y_mm=2.0, delta_theta_deg=180.0)
        self.assertEqual(zero_t["torque"], 0.0)
        self.assertAlmostEqual(float(pi_t["torque"]), 0.0, places=12)

        g1 = magsafe_gradient(x_mm=4.0, y_mm=-3.0, delta_theta_deg=25.0)
        g2 = magsafe_gradient(x_mm=-4.0, y_mm=3.0, delta_theta_deg=25.0)
        self.assertAlmostEqual(float(g1["potential"]), float(g2["potential"]), places=12)
        self.assertAlmostEqual(float(g1["force_x"]), -float(g2["force_x"]), places=12)
        self.assertAlmostEqual(float(g1["force_y"]), -float(g2["force_y"]), places=12)

    def test_origin_and_near_zero_stability(self) -> None:
        for x, y in ((0.0, 0.0), (1e-15, 0.0), (0.0, -1e-12)):
            with self.subTest(x=x, y=y):
                res = magsafe_gradient(x_mm=x, y_mm=y, delta_theta_deg=30.0)
                self.assertTrue(res["degenerate_r"])
                self.assertEqual(res["force_x"], 0.0)
                self.assertEqual(res["force_y"], 0.0)
                self.assertEqual(res["force_r"], 0.0)
                self.assertTrue(math.isfinite(float(res["potential"])))
                self.assertTrue(math.isfinite(float(res["torque"])))

        # Continuity approaching r -> 0+
        near = magsafe_gradient(x_mm=1e-6, y_mm=0.0, delta_theta_deg=0.0)
        self.assertFalse(near["degenerate_r"])
        self.assertLess(abs(float(near["force_x"])), 1e-6)
        self.assertEqual(near["force_y"], 0.0)

    def test_analytical_derivatives_match_finite_differences(self) -> None:
        hx = 1e-6
        hd = 1e-5
        for x, y, deg in ((3.5, -2.0, 20.0), (7.5, 4.0, -65.0), (-5.0, 1.5, 130.0)):
            with self.subTest(x=x, y=y, deg=deg):
                g = magsafe_gradient(x_mm=x, y_mm=y, delta_theta_deg=deg)
                u_xp = magsafe_potential(r_mm=math.hypot(x + hx, y), delta_theta_deg=deg)
                u_xm = magsafe_potential(r_mm=math.hypot(x - hx, y), delta_theta_deg=deg)
                u_yp = magsafe_potential(r_mm=math.hypot(x, y + hx), delta_theta_deg=deg)
                u_ym = magsafe_potential(r_mm=math.hypot(x, y - hx), delta_theta_deg=deg)
                u_tp = magsafe_potential(r_mm=math.hypot(x, y), delta_theta_deg=deg + hd)
                u_tm = magsafe_potential(r_mm=math.hypot(x, y), delta_theta_deg=deg - hd)
                self.assertAlmostEqual(float(g["force_x"]), -(u_xp - u_xm) / (2 * hx), places=7)
                self.assertAlmostEqual(float(g["force_y"]), -(u_yp - u_ym) / (2 * hx), places=7)
                self.assertAlmostEqual(float(g["torque"]), -(u_tp - u_tm) / (2 * math.radians(hd)), places=7)

    def test_capture_zone_and_snap_thresholds(self) -> None:
        cap = MAGSAFE_DEFAULT_PARAMS["capture_radius_mm"]
        er = MAGSAFE_DEFAULT_PARAMS["eps_r_mm"]
        ed = MAGSAFE_DEFAULT_PARAMS["eps_deg"]

        at_cap = magsafe_evaluate(x_mm=cap, y_mm=0.0, delta_theta_deg=0.0)
        out_cap = magsafe_evaluate(x_mm=cap + 1e-9, y_mm=0.0, delta_theta_deg=0.0)
        self.assertTrue(at_cap["in_capture_zone"])
        self.assertEqual(at_cap["zone"], "capture")
        self.assertFalse(out_cap["in_capture_zone"])
        self.assertEqual(out_cap["zone"], "free")

        snapped = magsafe_evaluate(x_mm=er, y_mm=0.0, delta_theta_deg=ed)
        miss_r = magsafe_evaluate(x_mm=er + 1e-6, y_mm=0.0, delta_theta_deg=ed)
        miss_a = magsafe_evaluate(x_mm=er, y_mm=0.0, delta_theta_deg=ed + 1e-6)
        self.assertTrue(snapped["snapped"])
        self.assertEqual(snapped["zone"], "snapped")
        self.assertFalse(miss_r["snapped"])
        self.assertEqual(miss_r["zone"], "capture")
        self.assertFalse(miss_a["snapped"])
        self.assertEqual(miss_a["zone"], "capture")

        far = magsafe_evaluate(x_mm=100.0, y_mm=0.0, delta_theta_deg=45.0)
        self.assertLess(abs(float(far["potential"])), 1e-6)
        self.assertLess(abs(float(far["force_r"])), 1e-6)
        self.assertLess(abs(float(far["torque"])), 1e-6)

    def test_invalid_inputs_rejected(self) -> None:
        for bad in (float("nan"), float("inf"), float("-inf"), True, False):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalize_angle_deg(bad)  # type: ignore[arg-type]
                with self.assertRaises(ValueError):
                    magsafe_potential(r_mm=bad, delta_theta_deg=0.0)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            magsafe_potential(r_mm=-0.1, delta_theta_deg=0.0)
        with self.assertRaises(ValueError):
            magsafe_potential(r_mm=1.0, delta_theta_deg=0.0, sigma_r_mm=0.0)
        with self.assertRaises(ValueError):
            magsafe_potential(r_mm=1.0, delta_theta_deg=0.0, sigma_align_mm=-1.0)
        with self.assertRaises(ValueError):
            magsafe_gradient(x_mm=1.0, y_mm=0.0, delta_theta_deg=0.0, u_radial=-1.0)
        with self.assertRaises(ValueError):
            magsafe_gradient(x_mm=1.0, y_mm=0.0, delta_theta_deg=0.0, eps=-1e-9)
        with self.assertRaises(ValueError):
            magsafe_evaluate(x_mm=1.0, y_mm=0.0, delta_theta_deg=0.0, capture_radius_mm=0.0)
        with self.assertRaises(ValueError):
            magsafe_evaluate(x_mm=1.0, y_mm=0.0, delta_theta_deg=0.0, eps_deg=181.0)


if __name__ == "__main__":
    unittest.main()
