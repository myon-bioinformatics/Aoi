"""research/trig-core: pre-registered generic trigonometry identity checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/trig-core/trig_core_math.py"


class TrigCoreTests(unittest.TestCase):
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
        self.assertIn("OK G4", proc.stdout)
        self.assertIn("OK G8", proc.stdout)
        self.assertIn("OK G9", proc.stdout)


if __name__ == "__main__":
    unittest.main()
