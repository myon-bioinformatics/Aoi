"""research/sphere-surface-element: pre-registered spherical area-element checks."""

from __future__ import annotations

import math
import os
import runpy
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/sphere-surface-element/sphere_surface_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    import math

    def spherical_patch_sides(radius, theta):
        return {
            "meridian_side_per_dtheta": radius,
            "parallel_side_per_dphi": radius * math.sin(theta),
        }

    def spherical_area_element(radius, theta, d_theta, d_phi):
        return {"area_element": radius * radius * math.sin(theta) * d_theta * d_phi}

    def sphere_surface_area(radius):
        return 4.0 * math.pi * radius * radius

    def sphere_constant_surface_integral(radius, value):
        return sphere_surface_area(radius) * value

    def sphere_area_from_polar_integral(radius, steps=200):
        closed = sphere_surface_area(radius)
        return {
            "polar_sine_integral": 2.0,
            "area_from_integral": closed,
            "closed_form_area": closed,
        }

    def sphere_surface_element_display_facts():
        return {"invents_second_integrator": False}
    """
)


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

    def test_ssis_missing_skips_without_failing_local(self):
        missing = ROOT / "does-not-exist-ssis"
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(missing), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertIn("OK SE1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "sphere_surface_element_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK SEX1", proc.stdout)
        self.assertIn("OK SEX3", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "sphere_surface_element_reference.py").is_file(),
        "SSIS sphere_surface_element_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue(
            (SSIS_ROOT / "ssislib" / "sphere_surface_element_reference.py").is_file(),
            "required SSIS checkout missing",
        )
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK SE1", proc.stdout)
        for number in range(1, 4):
            self.assertIn(f"OK SEX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
