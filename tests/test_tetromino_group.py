"""research/tetromino-group: pre-registered C4 group checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/tetromino-group/tetromino_group_math.py"


class TetrominoGroupTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK T1a", proc.stdout)
        self.assertIn("OK T3", proc.stdout)
        self.assertIn("OK T4", proc.stdout)


if __name__ == "__main__":
    unittest.main()
