"""research/random-walk-recurrence: pre-registered lattice return checks."""

from __future__ import annotations

import subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/random-walk-recurrence/random_walk_recurrence_math.py"


class RandomWalkRecurrenceTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK RW2", proc.stdout)
        self.assertIn("OK RW8", proc.stdout)
        self.assertIn("OK RW11", proc.stdout)
        self.assertIn("OK RW11b", proc.stdout)


if __name__ == "__main__":
    unittest.main()
