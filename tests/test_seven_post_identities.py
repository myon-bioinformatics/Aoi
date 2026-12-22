"""research/seven-post-identities: printed poster and mechanism identities."""

from __future__ import annotations

import os, subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/seven-post-identities/seven_post_math.py"
SSIS = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))


class SevenPostIdentityTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK M1", proc.stdout)

    def test_local_ssis_crosscheck_when_the_sibling_checkout_is_present(self):
        if not (SSIS / "ssislib" / "flux_quantum_reference.py").is_file():
            self.skipTest("SSIS seven-post checkout unavailable")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check", "--ssis", str(SSIS)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK SX", proc.stdout)


if __name__ == "__main__":
    unittest.main()
