"""research/entrance-exam-math: known-answer checks against existing APIs."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/entrance-exam-math/entrance_exam_math.py"
SSIS_ROOT = Path(
    os.environ.get(
        "AOI_C004_SSIS_ROOT",
        os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites")),
    )
)


def _real_ssis_ready() -> bool:
    return all((SSIS_ROOT / "ssislib" / f"{name}.py").is_file() for name in ("calculus", "math_primitives"))


class EntranceExamMathTests(unittest.TestCase):
    def test_local_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in (1, 2, 3, 4, 5, 6, 7, 16, 17, 18, 19):
            self.assertIn(f"OK EM{number} ", proc.stdout)
        self.assertIn("skip SSIS problems EM8-EM15 and EM20", proc.stdout)
        self.assertNotIn("OK EM8 ", proc.stdout)
        self.assertNotIn("OK EM20 ", proc.stdout)

    def test_missing_ssis_modules_fail_check(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(ROOT / "missing-ssis"), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)

    def test_wrong_known_answer_fails(self):
        sys.path.insert(0, str(SCRIPT.parent))
        import entrance_exam_math as exam

        row = exam.local_row()
        row["sequence_error"] = exam.identity_error(22.0, 21.0)
        self.assertGreater(row["sequence_error"], 0.0)
        self.assertFalse(row["sequence_error"] <= 0.0)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1" or _real_ssis_ready(),
        "SSIS calculus checkout not available",
    )
    def test_ssis_problems_match_known_answers(self):
        self.assertTrue(_real_ssis_ready(), "required SSIS checkout missing")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 21):
            self.assertIn(f"OK EM{number} ", proc.stdout)
        self.assertNotIn("skip", proc.stdout)


if __name__ == "__main__":
    unittest.main()
