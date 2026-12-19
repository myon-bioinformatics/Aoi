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
