"""research/cylindrical-coordinates: pre-registered cylindrical identities."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/cylindrical-coordinates/cylindrical_coordinates_math.py"


class CylindricalCoordinatesTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK C1", proc.stdout)
        self.assertIn("OK C2", proc.stdout)
        self.assertIn("OK C3", proc.stdout)
        self.assertIn("OK C6", proc.stdout)


if __name__ == "__main__":
    unittest.main()
