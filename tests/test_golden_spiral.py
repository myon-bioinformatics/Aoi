"""research/golden-spiral: pre-registered golden logarithmic-spiral checks."""

from __future__ import annotations

import math, os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/golden-spiral/golden_spiral_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    import math

    def golden_ratio():
        return 0.5 * (1.0 + math.sqrt(5.0))

    def golden_spiral_growth_rate():
        return 2.0 * math.log(golden_ratio()) / math.pi

    def golden_spiral_radius(theta_rad, *, a=1.0):
        return a * math.exp(golden_spiral_growth_rate() * theta_rad)

    def golden_spiral_point(theta_rad, *, a=1.0):
        radius = golden_spiral_radius(theta_rad, a=a)
        return {
            "theta_rad": theta_rad,
            "a": a,
            "radius": radius,
            "x": radius * math.cos(theta_rad),
            "y": radius * math.sin(theta_rad),
            "growth_rate": golden_spiral_growth_rate(),
            "golden_ratio": golden_ratio(),
        }

    def golden_spiral_state(theta_rad, *, a=1.0):
        point = golden_spiral_point(theta_rad, a=a)
        return {
            **point,
            "quarter_turn_radius_ratio": golden_ratio(),
            "is_geometry": True,
            "is_dissipation_law": False,
            "golden_spin_conserves_energy": False,
        }

    def golden_spiral_geometry_facts():
        phi = golden_ratio()
        return {
            "golden_ratio": phi,
            "growth_rate": golden_spiral_growth_rate(),
            "quarter_turn_radius_multiplier": phi,
            "is_geometry": True,
            "is_dissipation_law": False,
            "golden_ratio_self_similarity_is_dissipation": False,
            "aoi_owns_identity_checks": True,
        }
    """
)


class GoldenSpiralTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK GS1", proc.stdout)
        self.assertIn("OK GS2", proc.stdout)
        self.assertIn("OK GS3", proc.stdout)
        self.assertIn("OK GS4", proc.stdout)
        self.assertIn("OK GS5", proc.stdout)

    def test_phi_and_quarter_turn(self):
        phi = MATH["PHI"]
        self.assertAlmostEqual(phi, (1.0 + math.sqrt(5.0)) / 2.0)
        self.assertAlmostEqual(phi, 1.6180339887, places=10)
        radius = MATH["logarithmic_radius"]
        self.assertAlmostEqual(radius(math.pi / 2.0) / radius(0.0), phi)
        self.assertAlmostEqual(
            MATH["golden_k"](),
            2.0 * math.log(phi) / math.pi,
        )

    def test_rejects_nonfinite_and_nonpositive_scale(self):
        with self.assertRaises(ValueError):
            MATH["logarithmic_radius"](float("nan"))
        with self.assertRaises(ValueError):
            MATH["logarithmic_radius"](0.0, a=0.0)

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
        self.assertIn("OK GS1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "golden_spiral_geometry_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK GSX1", proc.stdout)
        self.assertIn("OK GSX5", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "golden_spiral_geometry_reference.py").is_file(),
        "SSIS golden_spiral_geometry_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue(
            (SSIS_ROOT / "ssislib" / "golden_spiral_geometry_reference.py").is_file(),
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
        self.assertIn("OK GS1", proc.stdout)
        for number in range(1, 6):
            self.assertIn(f"OK GSX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
