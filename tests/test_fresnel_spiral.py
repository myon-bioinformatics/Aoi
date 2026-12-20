"""research/fresnel-spiral: pre-registered Fresnel / Euler-spiral checks."""

from __future__ import annotations

import runpy
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/fresnel-spiral/fresnel_spiral_math.py"
MATH = runpy.run_path(str(SCRIPT))


class FresnelSpiralTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FS1", proc.stdout)
        self.assertIn("OK FS2", proc.stdout)
        self.assertIn("OK FS3", proc.stdout)
        self.assertIn("OK FS4", proc.stdout)
        self.assertIn("OK FS5", proc.stdout)
        self.assertIn("OK FS6", proc.stdout)

    def test_origin_edge_and_sine(self):
        self.assertEqual(MATH["fresnel"](0.0), 0j)
        self.assertAlmostEqual(MATH["chord_intensity"](0.0), 0.25)
        self.assertAlmostEqual(MATH["math"].sqrt(MATH["math"].pi / 8.0), 0.6266570686577501)
        peak_t, peak_i = MATH["first_peak"]()
        self.assertGreater(peak_t, 1.1)
        self.assertLess(peak_t, 1.4)
        self.assertAlmostEqual(peak_i, 1.37, places=2)

    def test_rejects_nonfinite_and_odd_steps(self):
        with self.assertRaises(ValueError):
            MATH["fresnel"](float("nan"))
        with self.assertRaises(ValueError):
            MATH["simpson_complex"](lambda u: 0j, 0.0, 1.0, 3)


if __name__ == "__main__":
    unittest.main()
