"""research/rutherford-scattering-math: pre-registered trig identity checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/rutherford-scattering-math/rutherford_scattering_math.py"


class RutherfordScatteringMathTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK R1a", proc.stdout)
        self.assertIn("OK R4", proc.stdout)
        self.assertIn("OK R6a", proc.stdout)


if __name__ == "__main__":
    unittest.main()
