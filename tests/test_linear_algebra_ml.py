"""research/linear-algebra-ml: pre-registered LA-for-ML identity checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/linear-algebra-ml/linear_algebra_ml_math.py"


class LinearAlgebraMlTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK L1", proc.stdout)
        self.assertIn("OK L5", proc.stdout)
        self.assertIn("OK L8", proc.stdout)


if __name__ == "__main__":
    unittest.main()
