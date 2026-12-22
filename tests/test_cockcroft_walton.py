"""research/cockcroft-walton: charge sharing and the settled ladder potentials."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/cockcroft-walton/cockcroft_walton_math.py"
SSIS = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))


class CockcroftWaltonIdentityTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK C4", proc.stdout)

    def test_local_ssis_crosscheck_when_the_sibling_checkout_is_present(self):
        if not (SSIS / "ssislib" / "cockcroft_walton_reference.py").is_file():
            self.skipTest("SSIS Cockcroft-Walton checkout unavailable")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check", "--ssis", str(SSIS)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK CX", proc.stdout)


if __name__ == "__main__":
    unittest.main()
