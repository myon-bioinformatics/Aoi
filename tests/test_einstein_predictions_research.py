"""research/einstein-predictions, residue-theorem, measure-space checkers."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SSIS = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))


def _run(script: Path, *extra: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-S", str(script), "--check", *extra]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if "--ssis" in extra:
        # The existing JUnit lane retains stderr, including successful diagnostics.
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
    return result


class EinsteinPredictionsResearchTests(unittest.TestCase):
    def test_einstein_math_against_sibling_ssis(self):
        if not (SSIS / "ssislib" / "einstein_gr_reference.py").is_file():
            if os.environ.get("AOI_C004_REAL_INTEGRATION") == "1":
                self.fail("required SSIS module missing: einstein_gr_reference.py")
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

    def test_near_contour_residue_against_sibling_ssis(self):
        if not (SSIS / "ssislib" / "calculus.py").is_file():
            if os.environ.get("AOI_C004_REAL_INTEGRATION") == "1":
                self.fail("required SSIS module missing: calculus.py")
            self.skipTest("sibling SciSeqInfSuites calculus missing")
        result = _run(
            ROOT / "research/residue-theorem/residue_math.py",
            "--ssis", str(SSIS),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("boundary_rotated:", result.stdout)
        self.assertIn("signed_pair:", result.stdout)
        self.assertIn("calls=1539", result.stdout)

    def test_residue_rejects_on_and_outside_contour(self):
        import runpy

        integrate = runpy.run_path(str(ROOT / "research/residue-theorem/residue_math.py"))[
            "pole_integral"
        ]
        for invalid in (1, 1.2, complex(float("nan"), 0)):
            with self.subTest(pole=invalid), self.assertRaises(ValueError):
                integrate([invalid], [1], integrate_simpson=self.fail)

    def test_measure_space_math(self):
        result = _run(ROOT / "research/measure-space/measure_space_math.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
