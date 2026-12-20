"""research/free-schrodinger-packet: pre-registered free-packet checks."""

from __future__ import annotations

import os
import runpy
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/free-schrodinger-packet/schrodinger_packet_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    import math

    H_PLANCK = 6.62607015e-34

    def gaussian_wavepacket_spread(time_s=1.0e-12, *, initial_width_m=1.0e-9, mass_kg=9.1093837015e-31):
        hbar = H_PLANCK / (2.0 * math.pi)
        tau = (2.0 * mass_kg * initial_width_m * initial_width_m) / hbar
        sigma = initial_width_m * math.sqrt(1.0 + (time_s / tau) ** 2)
        return {
            "spreading_time_s": tau,
            "position_width_m": sigma,
        }
    """
)


class FreeSchrodingerPacketTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for pid in ("SP1", "SP2", "SP3", "SP4", "SP5", "SP6", "SP7"):
            self.assertIn(f"OK {pid}", proc.stdout)

    def test_start_width_and_units(self):
        self.assertEqual(MATH["HBAR"], 1.0)
        self.assertEqual(MATH["MASS"], 1.0)
        self.assertEqual(MATH["SIGMA0"], 0.80)
        self.assertAlmostEqual(MATH["printed_width"](0.0), 0.80)
        self.assertAlmostEqual(MATH["measured_sigma"](0.0), 0.80, places=5)
        self.assertEqual(MATH["DISPLAY_END"], 1.38)
        self.assertEqual(MATH["PRINTED_RATIO_NUM"], 3)
        self.assertEqual(MATH["PRINTED_RATIO_DEN"], 2)

    def test_width_increases_and_norm_stays_one(self):
        self.assertGreater(MATH["printed_width"](1.2), MATH["printed_width"](0.0))
        self.assertAlmostEqual(MATH["integrate_density"](0.0), 1.0, places=6)
        self.assertAlmostEqual(MATH["integrate_density"](1.2), 1.0, places=6)
        self.assertGreater(MATH["density"](0.0, 0.0), 0.0)
        psi = MATH["packet"](0.0, 0.0)
        self.assertAlmostEqual(MATH["density"](0.0, 0.0), abs(psi) ** 2)

    def test_rejects_odd_steps(self):
        with self.assertRaises(ValueError):
            MATH["simpson_real"](lambda x: 0.0, 0.0, 1.0, 3)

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
        self.assertIn("OK SP1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "exam_science_wave_induced_loop_jeans.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK SPX1", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "exam_science_wave_induced_loop_jeans.py").is_file(),
        "SSIS gaussian_wavepacket_spread not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue(
            (SSIS_ROOT / "ssislib" / "exam_science_wave_induced_loop_jeans.py").is_file(),
            "required SSIS checkout missing",
        )
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK SP1", proc.stdout)
        self.assertIn("OK SPX1 ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
