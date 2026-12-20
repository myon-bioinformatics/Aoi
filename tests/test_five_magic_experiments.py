"""research/five-magic-experiments: printed chain formula and caption checks."""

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
SCRIPT = ROOT / "research/five-magic-experiments/five_magic_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    import math

    def falling_chain_scale(time_s, *, mass_kg=1.0, length_m=1.0, gravity=9.80665):
        t_end = math.sqrt((2.0 * length_m) / gravity)
        if time_s <= t_end:
            y = 0.5 * gravity * time_s * time_s
            frac = min(1.0, y / length_m)
            return {
                "falling": True,
                "fallen_length_m": y,
                "scale_mass_kg": 3.0 * mass_kg * frac,
            }
        return {
            "falling": False,
            "fallen_length_m": length_m,
            "scale_mass_kg": mass_kg,
        }
    """
)


class FiveMagicExperimentsTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FM1", proc.stdout)
        self.assertIn("OK FM2", proc.stdout)
        self.assertIn("OK FM3", proc.stdout)

    def test_printed_formula_and_sampled_labels(self):
        self.assertAlmostEqual(MATH["printed_scale_mg"](1.0, 1.0, falling=True), 3.0)
        self.assertAlmostEqual(MATH["printed_scale_mg"](1.0, 1.0, falling=False), 1.0)
        self.assertEqual(MATH["DISPLAY_FALL_MG"], 1.59)
        self.assertEqual(MATH["DISPLAY_REST_MG"], 1.00)
        self.assertFalse(MATH["WAVES_HAVE_FORMULA"])
        self.assertFalse(MATH["SNAP_HAVE_FORMULA"])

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
        self.assertIn("OK FM1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "falling_chain_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK FMX1", proc.stdout)
        self.assertIn("OK FMX2", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "falling_chain_reference.py").is_file(),
        "SSIS falling_chain_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue(
            (SSIS_ROOT / "ssislib" / "falling_chain_reference.py").is_file(),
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
        self.assertIn("OK FM1", proc.stdout)
        self.assertIn("OK FMX1 ", proc.stdout)
        self.assertIn("OK FMX2 ", proc.stdout)
        illustrative = (SSIS_ROOT / "ssislib" / "illustrative_experiments_reference.py").is_file()
        if os.environ.get("AOI_C004_REAL_INTEGRATION") == "1":
            self.assertTrue(illustrative, "required SSIS illustrative-experiments checkout missing")
        if illustrative:
            self.assertIn("OK FMX3 ", proc.stdout)
            self.assertIn("OK FMX4 ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
