"""research/harmonic-addition: pre-registered sine and cosine checks."""

from __future__ import annotations

import subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/harmonic-addition/harmonic_addition_math.py"


class HarmonicAdditionTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK HA2", proc.stdout)
        self.assertIn("OK HA7", proc.stdout)
        self.assertIn("OK HA9", proc.stdout)
        self.assertIn("OK HA10", proc.stdout)


if __name__ == "__main__":
    unittest.main()
