"""research/circle-of-apollonius: pre-registered locus checks."""

from __future__ import annotations

import subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/circle-of-apollonius/circle_of_apollonius_math.py"


class CircleOfApolloniusTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK AC1", proc.stdout)
        self.assertIn("OK AC5", proc.stdout)
        self.assertIn("OK AC7", proc.stdout)


if __name__ == "__main__":
    unittest.main()
