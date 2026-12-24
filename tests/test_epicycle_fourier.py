"""research/epicycle-fourier: pre-registered epicycle and Fourier checks."""

from __future__ import annotations

import subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/epicycle-fourier/epicycle_fourier_math.py"


class EpicycleFourierTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK EF4", proc.stdout)
        self.assertIn("OK EF7", proc.stdout)
        self.assertIn("OK EF8", proc.stdout)
        self.assertIn("OK EF10", proc.stdout)


if __name__ == "__main__":
    unittest.main()
