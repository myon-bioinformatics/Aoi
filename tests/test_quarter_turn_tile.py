"""research/quarter-turn-tile: pre-registered quarter-turn checks."""

from __future__ import annotations

import subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/quarter-turn-tile/quarter_turn_tile_math.py"


class QuarterTurnTileTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK QT2", proc.stdout)
        self.assertIn("OK QT5", proc.stdout)


if __name__ == "__main__":
    unittest.main()
