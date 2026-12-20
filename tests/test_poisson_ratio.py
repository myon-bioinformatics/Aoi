"""research/poisson-ratio: pre-registered printed Poisson-ratio checks."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/poisson-ratio/poisson_ratio_math.py"
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    def video_horizontal_over_vertical(horizontal_change, vertical_change):
        return horizontal_change / vertical_change

    def engineering_poisson_ratio(transverse_strain, axial_strain):
        return -transverse_strain / axial_strain

    def video_poisson_display_facts():
        return {
            "video_wording": "横の変化 ÷ 縦の変化",
            "video_reports_fabricated_measurement": False,
            "video_itself_says_3d_printed": False,
            "matching_paper_doi": "10.1038/s41467-023-42068-x",
            "matching_paper_dataset_size": 965736,
            "matching_paper_optimized_nu21": -2.711,
            "matching_paper_training_minimum_nu21": -1.897,
            "paper_values_recomputed": False,
            "optimized_truss_geometry_invented": False,
        }

    def reentrant_honeycomb_poisson_ratio_model(h_over_l, theta_rad):
        return {"is_paper_lattice": False, "h_over_l": h_over_l, "theta_rad": theta_rad}
    """
)


class PoissonRatioTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK PR1", proc.stdout)
        self.assertIn("OK PR2", proc.stdout)
        self.assertIn("OK PR3", proc.stdout)
        self.assertIn("OK PR4", proc.stdout)

    def test_check_exit_code_without_flag_still_prints(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PR1", proc.stdout)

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
        self.assertIn("OK PR1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "poisson_ratio_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK PRX1", proc.stdout)
        self.assertIn("OK PRX3", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "poisson_ratio_reference.py").is_file(),
        "SSIS poisson_ratio_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue((SSIS_ROOT / "ssislib" / "poisson_ratio_reference.py").is_file(), "required SSIS checkout missing")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK PR1", proc.stdout)
        for number in range(1, 4):
            self.assertIn(f"OK PRX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
