"""research/euler-formula: pre-registered Euler identity checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/euler-formula/euler_math.py"


class EulerFormulaTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK E1", proc.stdout)
        self.assertIn("OK E3", proc.stdout)
        self.assertIn("OK E5", proc.stdout)


if __name__ == "__main__":
    unittest.main()
