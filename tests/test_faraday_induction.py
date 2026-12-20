"""research/faraday-induction: pre-registered flux derivative checks."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/faraday-induction/faraday_induction_math.py"
# Optional sibling checkout pinned in README (SSIS PR #316 merge).
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    import math

    def uniform_flux(b_tesla, area_m2, theta_rad):
        return b_tesla * area_m2 * math.cos(theta_rad)

    def generator_flux(b_tesla, area_m2, omega_rad_s, time_s):
        return b_tesla * area_m2 * math.cos(omega_rad_s * time_s)

    def faraday_emf(n_turns, dphi_dt):
        return -n_turns * dphi_dt

    def ac_generator_emf(n_turns, b_tesla, area_m2, omega_rad_s, time_s):
        return n_turns * b_tesla * area_m2 * omega_rad_s * math.sin(omega_rad_s * time_s)

    def motional_emf(b_tesla, length_m, velocity_m_s):
        return b_tesla * length_m * velocity_m_s

    def lenz_emf_sign(dphi_dt):
        if dphi_dt > 0.0:
            return -1
        if dphi_dt < 0.0:
            return 1
        return 0
    """
)


class FaradayInductionTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FI1", proc.stdout)
        self.assertIn("OK FI2", proc.stdout)
        self.assertIn("OK FI3", proc.stdout)
        self.assertIn("OK FI4", proc.stdout)
        self.assertIn("OK FI5", proc.stdout)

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
        self.assertIn("OK FI1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "faraday_induction_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FIX1", proc.stdout)
        self.assertIn("OK FIX3", proc.stdout)
        self.assertIn("OK FIX5", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or ((SSIS_ROOT / "ssislib" / "faraday_induction_reference.py").is_file()),
        "SSIS faraday_induction reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        for module in ("faraday_induction_reference.py",):
            self.assertTrue((SSIS_ROOT / "ssislib" / module).is_file(), f"required SSIS module missing: {module}")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FI1", proc.stdout)
        for number in range(1, 6):
            self.assertIn(f"OK FIX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)



if __name__ == "__main__":
    unittest.main()
