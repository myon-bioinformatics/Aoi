"""research/rocket-build: printed identities for the rocket-building short."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/rocket-build/rocket_build_math.py"


class RocketBuildTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK R1", proc.stdout)
        self.assertIn("OK R4", proc.stdout)
        self.assertIn("OK R7", proc.stdout)


if __name__ == "__main__":
    unittest.main()
