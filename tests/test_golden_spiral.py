"""research/golden-spiral: pre-registered golden logarithmic-spiral checks."""

from __future__ import annotations

import math, runpy, subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/golden-spiral/golden_spiral_math.py"
MATH = runpy.run_path(str(SCRIPT))


class GoldenSpiralTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK GS1", proc.stdout)
        self.assertIn("OK GS2", proc.stdout)
        self.assertIn("OK GS3", proc.stdout)
        self.assertIn("OK GS4", proc.stdout)
        self.assertIn("OK GS5", proc.stdout)

    def test_phi_and_quarter_turn(self):
        phi = MATH["PHI"]
        self.assertAlmostEqual(phi, (1.0 + math.sqrt(5.0)) / 2.0)
        self.assertAlmostEqual(phi, 1.6180339887, places=10)
        radius = MATH["logarithmic_radius"]
        self.assertAlmostEqual(radius(math.pi / 2.0) / radius(0.0), phi)
        self.assertAlmostEqual(
            MATH["golden_k"](),
            2.0 * math.log(phi) / math.pi,
        )

    def test_rejects_nonfinite_and_nonpositive_scale(self):
        with self.assertRaises(ValueError):
            MATH["logarithmic_radius"](float("nan"))
        with self.assertRaises(ValueError):
            MATH["logarithmic_radius"](0.0, a=0.0)


if __name__ == "__main__":
    unittest.main()
