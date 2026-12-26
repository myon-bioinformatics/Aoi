"""research/ballot-lead: pre-registered always-lead ballot checks."""

from __future__ import annotations

import os, subprocess, sys, unittest
from pathlib import Path

import aoi_paths


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/ballot_lead_math.py"
SSIS_ROOT = aoi_paths.ssis_root()


class BallotLeadTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK BL2", proc.stdout)
        self.assertIn("OK BL5", proc.stdout)
        self.assertIn("OK BL8", proc.stdout)
        self.assertIn("OK BL12", proc.stdout)

    def test_ssis_missing_skips_without_failing_local(self):
        missing = ROOT / "does-not-exist-ssis"
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(missing), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("skip/partial SSIS", proc.stdout)
        self.assertIn("OK BL1", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "lattice_brownian_reference.py").is_file(),
        "SSIS lattice Brownian reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        module = SSIS_ROOT / "ssislib" / "lattice_brownian_reference.py"
        self.assertTrue(module.is_file(), "required SSIS module missing: lattice_brownian_reference.py")
        text = module.read_text(encoding="utf-8")
        if "brownian_barrier_reference" not in text:
            if os.environ.get("AOI_C004_REAL_INTEGRATION") == "1":
                self.fail("required SSIS barrier forms are not in this checkout")
            self.skipTest("SSIS barrier forms are not in this checkout")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK BL1", proc.stdout)
        for number in range(1, 9):
            self.assertIn(f"OK BX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
