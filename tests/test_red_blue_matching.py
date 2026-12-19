"""research/red-blue-matching: non-crossing matching identity checks."""

from __future__ import annotations

import runpy
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/red-blue-matching/red_blue_matching_math.py"
MATH = runpy.run_path(str(SCRIPT))


class RedBlueMatchingTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK N1a", proc.stdout)
        self.assertIn("OK N4", proc.stdout)
        self.assertIn("OK N7", proc.stdout)
        self.assertIn("OK N8", proc.stdout)
        self.assertIn("final_crossings=0", proc.stdout.replace(" ", ""))

    def test_n100_resolves_without_crossings(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--n", "100"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("n=100", proc.stdout)
        self.assertIn("final_crossings=0", proc.stdout)

    def test_tiny_crossing_is_not_lost_to_sign_product_underflow(self):
        t = 1e-90
        red = [(0.0, 0.0), (0.0, t)]
        blue = [(t, t), (t, 0.0)]
        self.assertEqual(MATH["crossing_pairs"](red, blue, (0, 1)), ((0, 1),))
        resolved = MATH["resolve_crossings"](red, blue, (0, 1))
        self.assertEqual(resolved["matching"], (1, 0))
        self.assertEqual(resolved["steps"], 1)

    def test_nearly_collinear_binary_floats_have_exact_orientation(self):
        n = 2**27
        pts = [(0.0, 0.0), (float(n), float(n - 1)), (float(n + 1), float(n))]
        self.assertEqual(MATH["orientation"](*pts), 1)
        self.assertIsNone(MATH["collinear_triple"](pts))
        self.assertEqual(MATH["collinear_triple"]([(0.0, 0.0), (1e-200, 1e-200), (2e-200, 2e-200)]), (0, 1, 2))

    def test_rejects_collinear_and_bad_matching(self):
        with self.assertRaises(ValueError):
            MATH["resolve_crossings"](
                [(0.0, 0.0), (1.0, 0.0)],
                [(2.0, 0.0), (0.0, 1.0)],
                (0, 1),
            )
        red, blue = MATH["parabola_instance"](3)
        with self.assertRaises(ValueError):
            MATH["crossing_pairs"](red, blue, (0, 0, 1))
        with self.assertRaises(ValueError):
            MATH["parabola_instance"](0)


if __name__ == "__main__":
    unittest.main()
