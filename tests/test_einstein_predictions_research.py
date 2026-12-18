"""research/einstein-predictions, residue-theorem, measure-space checkers."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SSIS = ROOT.parent / "SciSeqInfSuites"


def _run(script: Path, *extra: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-S", str(script), "--check", *extra]
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)


class EinsteinPredictionsResearchTests(unittest.TestCase):
    def test_einstein_math_against_sibling_ssis(self):
        if not (SSIS / "ssislib" / "einstein_gr_reference.py").is_file():
            self.skipTest("sibling SciSeqInfSuites einstein_gr_reference missing")
        result = _run(
            ROOT / "research/einstein-predictions/einstein_math.py",
            "--ssis",
            str(SSIS),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_residue_math(self):
        result = _run(ROOT / "research/residue-theorem/residue_math.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_measure_space_math(self):
        result = _run(ROOT / "research/measure-space/measure_space_math.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
