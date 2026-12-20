"""research/gamma-function: pre-registered Gamma identity checks."""

from __future__ import annotations

import runpy
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/gamma-function/gamma_function_math.py"
MATH = runpy.run_path(str(SCRIPT))


class GammaFunctionTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK GM1", proc.stdout)
        self.assertIn("OK GM2", proc.stdout)
        self.assertIn("OK GM3", proc.stdout)
        self.assertIn("OK GM4", proc.stdout)
        self.assertIn("OK GM5", proc.stdout)

    def test_half_and_factorial(self):
        self.assertAlmostEqual(MATH["gamma_integral"](0.5).real, MATH["math"].sqrt(MATH["math"].pi))
        self.assertAlmostEqual(MATH["gamma_integral"](1.0).real, 1.0)
        self.assertAlmostEqual(MATH["gamma_continued"](5).real, 24.0)
        self.assertAlmostEqual(MATH["gaussian_half"](), MATH["math"].sqrt(MATH["math"].pi))

    def test_rejects_integral_off_right_half_plane_and_poles(self):
        with self.assertRaises(ValueError):
            MATH["gamma_integral"](0.0)
        with self.assertRaises(ValueError):
            MATH["gamma_integral"](-0.5)
        with self.assertRaises(ValueError):
            MATH["gamma_continued"](-2)
        self.assertTrue(MATH["is_nonpositive_integer"](-3))
        self.assertFalse(MATH["is_nonpositive_integer"](-0.5))


if __name__ == "__main__":
    unittest.main()
