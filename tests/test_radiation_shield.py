"""research/radiation-shield: alpha daughter, gamma half layers, hydrogen scatter."""

from __future__ import annotations

import subprocess, sys, unittest
from pathlib import Path

import aoi_paths


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/radiation-shield/radiation_shield_math.py"
SSIS = aoi_paths.ssis_root()


class RadiationShieldTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 5):
            self.assertIn(f"OK RS{number}", proc.stdout)

    def test_local_ssis_crosscheck_when_the_sibling_checkout_is_present(self):
        if not (SSIS / "ssislib" / "radiation_shield_reference.py").is_file():
            self.skipTest("SSIS radiation shield checkout unavailable")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check", "--ssis", str(SSIS)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK RSX", proc.stdout)


if __name__ == "__main__":
    unittest.main()
