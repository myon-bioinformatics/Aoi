"""Research linear algebra and matrix identities: independent pre-registered CLI checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class LinearAlgebraMlTests(unittest.TestCase):
    SCRIPT = ROOT / "research/linear_algebra_ml_math.py"

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(self.SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK L1", proc.stdout)
        self.assertIn("OK L5", proc.stdout)
        self.assertIn("OK L8", proc.stdout)


class MatrixFactorizationTests(unittest.TestCase):
    SCRIPT = ROOT / "research/matrix_factorizations_math.py"

    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(self.SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 5):
            self.assertIn(f"OK MF{number}", proc.stdout)


if __name__ == "__main__":
    unittest.main()
