"""research/neural-architectures: pre-registered architecture formula checks."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/neural-architectures/neural_architectures_math.py"


class NeuralArchitecturesTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK N1", proc.stdout)
        self.assertIn("OK N4a", proc.stdout)
        self.assertIn("OK N8a", proc.stdout)


if __name__ == "__main__":
    unittest.main()
