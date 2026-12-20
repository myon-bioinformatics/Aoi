"""research/afir: pre-registered AFIR tilt-calculus checks."""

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
SCRIPT = ROOT / "research/afir/afir_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    import math

    def double_well_model_energy(x, barrier_height=1.0):
        return barrier_height * (x * x - 1.0) ** 2

    def unbiased_model_barrier(barrier_height=1.0):
        return double_well_model_energy(0.0, barrier_height=barrier_height)

    def linear_bias_model_potential(x, linear_bias, barrier_height=1.0):
        return double_well_model_energy(x, barrier_height=barrier_height) + linear_bias * x

    def linear_bias_model_slope(x, linear_bias, barrier_height=1.0):
        return 4.0 * barrier_height * x ** 3 - 4.0 * barrier_height * x + linear_bias

    def critical_linear_bias(barrier_height=1.0):
        return 8.0 * barrier_height / (3.0 * math.sqrt(3.0))

    def apply_then_remove_linear_bias(linear_bias, barrier_height=1.0, path_samples=201):
        return {
            "bias_exceeds_critical": linear_bias > critical_linear_bias(barrier_height),
            "crossed_to_product": linear_bias > critical_linear_bias(barrier_height),
            "pushed_path_is_approximate": True,
            "video_dft_reproduced": False,
            "unbiased_barrier_on_approximate_path": barrier_height,
        }

    def video_afir_display_facts():
        return {
            "one_water_orientations_reacted": 0,
            "orientation_count": 96,
            "one_water_pass_height_ev": 2.1,
            "two_water_orientations_reacted": 67,
            "two_water_pass_height_ev": 1.2,
            "model_reproduces_video_dft": False,
            "afir_formula_printed": False,
        }
    """
)


class AfirTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK AF1", proc.stdout)
        self.assertIn("OK AF2", proc.stdout)
        self.assertIn("OK AF3", proc.stdout)
        self.assertIn("OK AF4", proc.stdout)
        self.assertIn("OK AF5", proc.stdout)

    def test_model_barrier_and_display_values(self):
        self.assertAlmostEqual(MATH["model_potential"](0.0), 1.0)
        self.assertAlmostEqual(MATH["model_potential"](1.0), 0.0)
        self.assertEqual(MATH["DISPLAY_ONE_WATER_HITS"], 0)
        self.assertEqual(MATH["DISPLAY_TWO_WATER_HITS"], 67)
        self.assertEqual(MATH["DISPLAY_TRIALS"], 96)
        self.assertEqual(MATH["DISPLAY_ONE_WATER_EV"], 2.1)
        self.assertEqual(MATH["DISPLAY_TWO_WATER_EV"], 1.2)

    def test_linear_bias_tilts_gradient(self):
        self.assertAlmostEqual(MATH["biased_gradient"](0.0, 2.0), -2.0)
        self.assertAlmostEqual(MATH["biased_hessian"](0.3, 2.0), MATH["model_hessian"](0.3))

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
        self.assertIn("OK AF1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "afir_linear_bias_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK AFX1", proc.stdout)
        self.assertIn("OK AFX3", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "afir_linear_bias_reference.py").is_file(),
        "SSIS afir_linear_bias_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue((SSIS_ROOT / "ssislib" / "afir_linear_bias_reference.py").is_file(), "required SSIS checkout missing")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK AF1", proc.stdout)
        for number in range(1, 4):
            self.assertIn(f"OK AFX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
