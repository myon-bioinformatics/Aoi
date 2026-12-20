"""research/poisson-ratio: pre-registered printed Poisson-ratio checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/poisson-ratio/poisson_ratio_math.py"


class PoissonRatioTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK PR1", proc.stdout)
        self.assertIn("OK PR2", proc.stdout)
        self.assertIn("OK PR3", proc.stdout)
        self.assertIn("OK PR4", proc.stdout)

    def test_check_exit_code_without_flag_still_prints(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PR1", proc.stdout)


if __name__ == "__main__":
    unittest.main()
