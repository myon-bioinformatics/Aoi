"""research/fourier-square: odd harmonics and heat-mode decay."""

from __future__ import annotations

import os, subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/fourier-square/fourier_square_math.py"
SSIS = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))


class FourierSquareTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 5):
            self.assertIn(f"OK FS{number}", proc.stdout)

    def test_local_ssis_crosscheck_when_the_series_is_present(self):
        module = SSIS / "ssislib" / "heat_diffusion_1d_reference.py"
        if not module.is_file() or "heat_diffusion_1d_series" not in module.read_text(encoding="utf-8"):
            self.skipTest("SSIS heat series checkout unavailable")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check", "--ssis", str(SSIS)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FSX", proc.stdout)


if __name__ == "__main__":
    unittest.main()
