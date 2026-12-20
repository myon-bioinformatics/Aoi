"""research/wave-interface: pre-registered interface and area-lever checks."""

from __future__ import annotations

import math, os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/wave-interface/wave_interface_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_INTERFACE = textwrap.dedent(
    """\
    def characteristic_impedance(density_kg_m3, sound_speed_mps):
        return float(density_kg_m3) * float(sound_speed_mps)

    def normal_incidence_interface(impedance_1, impedance_2):
        z1 = float(impedance_1)
        z2 = float(impedance_2)
        total = z1 + z2
        reflection = (z2 - z1) / total
        transmission = 2.0 * z2 / total
        return {
            "pressure_reflection": reflection,
            "pressure_transmission": transmission,
            "intensity_reflection": reflection * reflection,
            "intensity_transmission": 4.0 * z1 * z2 / (total * total),
        }

    def wave_interface_facts():
        return {"aoi_owns_identity_checks": True, "ssis_exposes_closed_form": True}
    """
)

_STUB_LEVER = textwrap.dedent(
    """\
    def ideal_area_lever_pressure_ratio(area_in, area_out, *, arm_in=1.0, arm_out=1.0):
        return {"pressure_ratio": (float(area_in) / float(area_out)) * (float(arm_in) / float(arm_out))}

    def ideal_area_lever_facts():
        return {"aoi_owns_identity_checks": True, "ssis_exposes_closed_form": True}
    """
)


class WaveInterfaceTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for number in range(1, 7):
            self.assertIn(f"OK WI{number}", proc.stdout)

    def test_air_water_intensity_is_about_one_thousandth(self):
        z_air = MATH["characteristic_impedance"](1.204, 343.0)
        z_water = MATH["characteristic_impedance"](998.0, 1482.0)
        tau = MATH["intensity_transmission"](z_air, z_water)
        self.assertGreater(tau, 0.001)
        self.assertLess(tau, 0.002)
        self.assertAlmostEqual(
            MATH["pressure_reflection"](z_air, z_water) ** 2 + tau, 1.0, places=12
        )

    def test_rejects_nonpositive_impedance(self):
        with self.assertRaises(ValueError):
            MATH["pressure_reflection"](0.0, 1.0)
        with self.assertRaises(ValueError):
            MATH["area_lever_pressure_ratio"](1.0, 1.0, 1.0, math.nan)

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
        self.assertIn("OK WI1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "wave_interface_reference.py").write_text(_STUB_INTERFACE, encoding="utf-8")
            (pkg / "ideal_area_lever_reference.py").write_text(_STUB_LEVER, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK WIX1", proc.stdout)
        self.assertIn("OK WIX4", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or ((SSIS_ROOT / "ssislib" / "wave_interface_reference.py").is_file()
            and (SSIS_ROOT / "ssislib" / "ideal_area_lever_reference.py").is_file()),
        "SSIS wave-interface modules not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        for module in ("wave_interface_reference.py", "ideal_area_lever_reference.py"):
            self.assertTrue((SSIS_ROOT / "ssislib" / module).is_file(), f"required SSIS module missing: {module}")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK WI1", proc.stdout)
        for number in range(1, 5):
            self.assertIn(f"OK WIX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
