"""research/billiard-unfolding: N→X lattice-way identity checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/billiard-unfolding/billiard_unfolding_math.py"


class BilliardUnfoldingTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK B1a", proc.stdout)
        self.assertIn("OK B3", proc.stdout)
        self.assertIn("OK B6", proc.stdout)

    def test_n10_ne_is_four_ways(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--n", "10", "--pocket", "NE"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("N=10 pocket=NE X=4", proc.stdout)
        for pair in ("(1,11)", "(5,7)", "(7,5)", "(11,1)"):
            self.assertIn(pair, proc.stdout)


if __name__ == "__main__":
    unittest.main()
