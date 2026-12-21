"""research/kelvin-wake: deep-water wavelength and half-angle."""

from __future__ import annotations

import math, os, runpy, subprocess, sys, unittest
from types import SimpleNamespace
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/kelvin-wake/kelvin_wake_math.py"
SSIS = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))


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
        if not (SSIS / "ssislib" / "kelvin_wake_reference.py").is_file():
            if os.environ.get("AOI_C004_REAL_INTEGRATION") == "1":
                self.fail("required SSIS module missing: kelvin_wake_reference.py")
            self.skipTest("SSIS Kelvin wake checkout unavailable")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check", "--ssis", str(SSIS)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        self.assertIn("OK KWX", proc.stdout)

    def test_invalid_provider_values_fail_crosscheck(self):
        judge = runpy.run_path(str(SCRIPT))
        compare = judge["ssis_error"]
        facts = {"aoi_owns_identity_checks": True, "ssis_exposes_closed_form": True}
        for invalid in (float("nan"), float("inf"), -float("inf"), True, "0", None, 10**400):
            for field in ("wavelength", "angle"):
                with self.subTest(field=field, invalid=invalid):
                    provider = SimpleNamespace(
                        deep_water_transverse_wavelength=lambda speed, **kwargs: (
                            invalid if field == "wavelength" else judge["wavelength"](speed)),
                        kelvin_wake_half_angle=lambda: invalid if field == "angle" else math.asin(1/3),
                        kelvin_wake_facts=lambda: facts,
                    )
                    self.assertFalse(math.isfinite(compare(provider)))
        provider = SimpleNamespace(
            deep_water_transverse_wavelength=lambda speed, **kwargs: judge["wavelength"](speed),
            kelvin_wake_half_angle=lambda: math.asin(1/3),
            kelvin_wake_facts=lambda: facts,
        )
        self.assertEqual(compare(provider), 0.0)


if __name__ == "__main__":
    unittest.main()
