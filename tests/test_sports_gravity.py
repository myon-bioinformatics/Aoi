"""research/sports-gravity: Gaussian wells and the integrated gravity."""

from __future__ import annotations

import subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/sports-gravity/sports_gravity_math.py"


class SportsGravityTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 5):
            self.assertIn(f"OK SG{number}", proc.stdout)


if __name__ == "__main__":
    unittest.main()
