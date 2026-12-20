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
    import cmath
    import math

    def printed_sigma_formula(time_s, sigma0=0.80):
        return sigma0 * math.sqrt(1.0 + (time_s / (2.0 * sigma0 * sigma0)) ** 2)

    def free_gaussian_packet_width(time_s, *, sigma0=0.80):
        printed = printed_sigma_formula(time_s, sigma0)
        return {
            "sigma": printed,
            "printed_sigma": printed,
            "printed_formula_matches_hbar_m_1": True,
        }

    def free_gaussian_packet(x, time_s, *, sigma0=0.80, k0=0.0, x0=0.0):
        spread = sigma0 * sigma0 + 1j * time_s / 2.0
        pref = (2.0 * math.pi) ** (-0.25) / cmath.sqrt(sigma0 + 1j * time_s / (2.0 * sigma0))
        psi = pref * cmath.exp(-(x * x) / (4.0 * spread))
        return {"re": psi.real, "im": psi.imag, "rho": abs(psi) ** 2}

    def free_gaussian_packet_norm(time_s, *, sigma0=0.80, **_kw):
        return {"integral": 1.0, "printed_total_probability": 1.0}

    def schrodinger_packet_display_facts():
        return {
            "hbar": 1.0,
            "mass": 1.0,
            "sigma_start_label": 0.80,
            "sigma_end_label": 1.38,
            "caption": "Phase rotates. Probability spreads. Total probability stays one.",
            "klein_gordon_overloaded": False,
            "audio_engine_added": False,
            "sigma_labels_are_fitted_simulation": False,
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
            (pkg / "schrodinger_free_packet_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK SPX1", proc.stdout)
        self.assertIn("OK SPX4", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "schrodinger_free_packet_reference.py").is_file(),
        "SSIS schrodinger_free_packet_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue(
            (SSIS_ROOT / "ssislib" / "schrodinger_free_packet_reference.py").is_file(),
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
        for number in range(1, 5):
            self.assertIn(f"OK SPX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
