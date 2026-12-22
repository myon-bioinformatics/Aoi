"""research/six-post-identities: printed vector, integral, series, and count checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/six-post-identities/six_post_math.py"


class SixPostIdentityTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK S4", proc.stdout)
        self.assertIn("OK L3", proc.stdout)
        self.assertIn("OK F7", proc.stdout)
        self.assertIn("OK A1", proc.stdout)


if __name__ == "__main__":
    unittest.main()
