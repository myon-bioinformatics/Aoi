"""research/faraday-induction: pre-registered flux derivative checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/faraday-induction/faraday_induction_math.py"


class FaradayInductionTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FI1", proc.stdout)
        self.assertIn("OK FI2", proc.stdout)
        self.assertIn("OK FI3", proc.stdout)
        self.assertIn("OK FI4", proc.stdout)
        self.assertIn("OK FI5", proc.stdout)


if __name__ == "__main__":
    unittest.main()
