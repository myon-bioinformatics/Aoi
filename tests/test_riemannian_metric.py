"""research/riemannian-metric: pre-registered metric identities."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/riemannian-metric/riemannian_metric_math.py"


class RiemannianMetricTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK R1", proc.stdout)
        self.assertIn("OK R3", proc.stdout)
        self.assertIn("OK R4", proc.stdout)
        self.assertIn("OK R5", proc.stdout)


if __name__ == "__main__":
    unittest.main()
