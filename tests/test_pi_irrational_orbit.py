"""research/pi-irrational-orbit: pre-registered π-orbit identity checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/pi-irrational-orbit/pi_irrational_orbit_math.py"


class PiIrrationalOrbitTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK P1", proc.stdout)
        self.assertIn("OK P2a", proc.stdout)
        self.assertIn("OK P4", proc.stdout)


if __name__ == "__main__":
    unittest.main()
