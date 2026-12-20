"""research/sphere-surface-element: pre-registered spherical area-element checks."""

from __future__ import annotations

import math
import runpy
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/sphere-surface-element/sphere_surface_math.py"
MATH = runpy.run_path(str(SCRIPT))


class SphereSurfaceElementTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK SE1", proc.stdout)
        self.assertIn("OK SE2", proc.stdout)
        self.assertIn("OK SE3", proc.stdout)
        self.assertIn("OK SE4", proc.stdout)

    def test_unit_sphere_area_and_i5_reuse(self):
        area = MATH["midpoint_surface_integral"](lambda _t, _p: 1.0, 1.0)
        self.assertAlmostEqual(area, 4.0 * math.pi, places=3)
        self.assertLess(MATH["integral_types_i5_flux_error"](), 1e-3)

    def test_sides_at_equator(self):
        radius = 2.5
        theta = math.pi / 2.0
        phi = 0.4
        self.assertAlmostEqual(MATH["meridian_speed"](radius, theta, phi), radius, places=6)
        self.assertAlmostEqual(MATH["latitude_speed"](radius, theta, phi), radius, places=6)
        self.assertAlmostEqual(
            MATH["printed_area_element"](radius, theta),
            radius * radius,
            places=12,
        )


if __name__ == "__main__":
    unittest.main()
