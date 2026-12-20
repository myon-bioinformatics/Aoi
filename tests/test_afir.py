"""research/afir: pre-registered AFIR tilt-calculus checks."""

from __future__ import annotations

import runpy
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/afir/afir_math.py"
MATH = runpy.run_path(str(SCRIPT))


class AfirTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK AF1", proc.stdout)
        self.assertIn("OK AF2", proc.stdout)
        self.assertIn("OK AF3", proc.stdout)
        self.assertIn("OK AF4", proc.stdout)
        self.assertIn("OK AF5", proc.stdout)

    def test_model_barrier_and_display_values(self):
        self.assertAlmostEqual(MATH["model_potential"](0.0), 1.0)
        self.assertAlmostEqual(MATH["model_potential"](1.0), 0.0)
        self.assertEqual(MATH["DISPLAY_ONE_WATER_HITS"], 0)
        self.assertEqual(MATH["DISPLAY_TWO_WATER_HITS"], 67)
        self.assertEqual(MATH["DISPLAY_TRIALS"], 96)
        self.assertEqual(MATH["DISPLAY_ONE_WATER_EV"], 2.1)
        self.assertEqual(MATH["DISPLAY_TWO_WATER_EV"], 1.2)

    def test_linear_bias_tilts_gradient(self):
        self.assertAlmostEqual(MATH["biased_gradient"](0.0, 2.0), -2.0)
        self.assertAlmostEqual(MATH["biased_hessian"](0.3, 2.0), MATH["model_hessian"](0.3))


if __name__ == "__main__":
    unittest.main()
