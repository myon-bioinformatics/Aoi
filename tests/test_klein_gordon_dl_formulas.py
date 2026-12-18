"""research/klein-gordon-dispersion and deep-learning-formulas checkers."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KG = ROOT / "research/klein-gordon-dispersion/klein_gordon_math.py"
DL = ROOT / "research/deep-learning-formulas/dl_math.py"


def _run(script: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-S", str(script), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class KleinGordonDlFormulasTests(unittest.TestCase):
    def test_klein_gordon_check_passes(self):
        proc = _run(KG)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK K1", proc.stdout)
        self.assertIn("OK K3a", proc.stdout)
        self.assertIn("OK K5b", proc.stdout)

    def test_dl_math_check_passes(self):
        proc = _run(DL)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK D1", proc.stdout)
        self.assertIn("OK D5a", proc.stdout)
        self.assertIn("OK D7d", proc.stdout)


if __name__ == "__main__":
    unittest.main()
