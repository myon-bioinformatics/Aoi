"""research/vector-derivatives: pre-registered operator identity checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/vector_derivatives_math.py"


class VectorDerivativesTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK V1", proc.stdout)
        self.assertIn("OK V3", proc.stdout)
        self.assertIn("OK V5", proc.stdout)
        self.assertIn("OK V6", proc.stdout)


if __name__ == "__main__":
    unittest.main()
