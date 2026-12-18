"""research/geared-five-bar: pre-registered coupler geometry checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/geared-five-bar/geared_five_bar_math.py"


class GearedFiveBarTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK G1", proc.stdout)
        self.assertIn("OK G2", proc.stdout)
        self.assertIn("OK G3b", proc.stdout)


if __name__ == "__main__":
    unittest.main()
