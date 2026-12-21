"""research/kelvin-wake: deep-water wavelength and half-angle."""

from __future__ import annotations

import subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/kelvin-wake/kelvin_wake_math.py"


class KelvinWakeTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 4):
            self.assertIn(f"OK KW{number}", proc.stdout)

    def test_local_ssis_crosscheck_when_the_sibling_checkout_is_present(self):
        sibling = ROOT.parent / "SciSeqInfSuites"
        if not (sibling / "ssislib" / "kelvin_wake_reference.py").is_file():
            self.skipTest("SciSeqInfSuites checkout is not beside Aoi")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check", "--ssis", str(sibling)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK KWX", proc.stdout)


if __name__ == "__main__":
    unittest.main()
