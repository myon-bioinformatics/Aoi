"""research/situation-transition: ordered-transition identities."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/situation-transition/situation_transition_math.py"


class SituationTransitionTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK T1", proc.stdout)
        self.assertIn("OK T4", proc.stdout)
        self.assertIn("OK T8", proc.stdout)
        self.assertIn("OK T9", proc.stdout)
        self.assertIn("OK T10", proc.stdout)


if __name__ == "__main__":
    unittest.main()
