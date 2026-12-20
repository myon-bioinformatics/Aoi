"""research/tennis-racket: pre-registered intermediate-axis checks."""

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
SCRIPT = ROOT / "research/tennis-racket/tennis_racket_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    def euler_rigid_body_omega_dot_rhs(
        roll_p_rad_s,
        pitch_q_rad_s,
        yaw_r_rad_s,
        tau_x_nm=0.0,
        tau_y_nm=0.0,
        tau_z_nm=0.0,
        *,
        ix_kg_m2=1.0,
        iy_kg_m2=1.0,
        iz_kg_m2=1.0,
    ):
        p, q, r = roll_p_rad_s, pitch_q_rad_s, yaw_r_rad_s
        ix, iy, iz = ix_kg_m2, iy_kg_m2, iz_kg_m2
        return {
            "p_dot_rad_s2": (tau_x_nm - (iz - iy) * q * r) / ix,
            "q_dot_rad_s2": (tau_y_nm - (ix - iz) * r * p) / iy,
            "r_dot_rad_s2": (tau_z_nm - (iy - ix) * p * q) / iz,
        }

    def rigid_body_kinetic_energy_j(
        surge_u_mps,
        sway_v_mps,
        heave_w_mps,
        roll_p_rad_s,
        pitch_q_rad_s,
        yaw_r_rad_s,
        *,
        mass_kg=1.0,
        ix_kg_m2=1.0,
        iy_kg_m2=1.0,
        iz_kg_m2=1.0,
    ):
        ke_rot = 0.5 * (
            ix_kg_m2 * roll_p_rad_s * roll_p_rad_s
            + iy_kg_m2 * pitch_q_rad_s * pitch_q_rad_s
            + iz_kg_m2 * yaw_r_rad_s * yaw_r_rad_s
        )
        ke_trans = 0.5 * mass_kg * (
            surge_u_mps * surge_u_mps
            + sway_v_mps * sway_v_mps
            + heave_w_mps * heave_w_mps
        )
        return {
            "rotational_ke_j": ke_rot,
            "kinetic_energy_j": ke_trans + ke_rot,
        }
    """
)


class TennisRacketTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK TR1", proc.stdout)
        self.assertIn("OK TR3", proc.stdout)
        self.assertIn("OK TR4", proc.stdout)
        self.assertIn("OK TR5", proc.stdout)
        self.assertIn("OK TR6", proc.stdout)
        self.assertIn("OK TR7", proc.stdout)
        self.assertNotIn("1%", proc.stdout)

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
        self.assertIn("OK TR1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "rigid_body_6dof_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK TRX1", proc.stdout)
        self.assertIn("OK TRX2", proc.stdout)
        self.assertIn("skip/partial SSIS growth-rate", proc.stdout)
        self.assertNotIn("OK TRX3", proc.stdout)

    def test_ssis_growth_stub_crosscheck_passes(self):
        tennis_stub = textwrap.dedent(
            """\
            import math

            def intermediate_axis_growth_rate(i1, i2, i3, omega):
                return abs(omega) * math.sqrt((i2 - i1) * (i3 - i2) / (i1 * i3))

            def principal_axis_spin_stability(i1, i2, i3, omega, *, spin_axis=2):
                omega_sq = omega * omega
                if spin_axis == 1:
                    sigma_sq = omega_sq * (i3 - i1) * (i1 - i2) / (i2 * i3)
                elif spin_axis == 2:
                    sigma_sq = omega_sq * (i2 - i1) * (i3 - i2) / (i1 * i3)
                else:
                    sigma_sq = omega_sq * (i2 - i3) * (i3 - i1) / (i1 * i2)
                growth = math.sqrt(sigma_sq) if sigma_sq > 0.0 else 0.0
                return {
                    "growth_rate_squared_s_inv2": sigma_sq,
                    "growth_rate_s_inv": growth,
                    "lambda_s_inv": growth,
                    "unstable": 1.0 if sigma_sq > 0.0 else 0.0,
                    "stable": 0.0 if sigma_sq > 0.0 else 1.0,
                }
            """
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "rigid_body_6dof_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            (pkg / "tennis_racket_reference.py").write_text(tennis_stub, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK TRX3", proc.stdout)
        self.assertIn("OK TRX4", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or ((SSIS_ROOT / "ssislib" / "rigid_body_6dof_reference.py").is_file() and (SSIS_ROOT / "ssislib" / "tennis_racket_reference.py").is_file()),
        "SSIS tennis_racket reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        for module in ("rigid_body_6dof_reference.py", "tennis_racket_reference.py"):
            self.assertTrue((SSIS_ROOT / "ssislib" / module).is_file(), f"required SSIS module missing: {module}")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK TR1", proc.stdout)
        for number in range(1, 5):
            self.assertIn(f"OK TRX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


    def test_derived_lambda_and_axis_signs(self):
        k2 = MATH["intermediate_growth_coeff"]()
        lam = MATH["math"].sqrt(k2) * MATH["OMEGA"]
        self.assertAlmostEqual(MATH["OMEGA"], 4.0 * MATH["math"].pi)
        self.assertAlmostEqual(lam, MATH["DERIVED_LAMBDA"], places=12)
        self.assertGreater(k2, 0.0)
        self.assertLess(MATH["axis_squared_rate_coeff"](1), 0.0)
        self.assertLess(MATH["axis_squared_rate_coeff"](3), 0.0)
        dl2, de = MATH["conservation_rates"](0.3, -0.2, 0.5)
        self.assertAlmostEqual(dl2, 0.0, places=12)
        self.assertAlmostEqual(de, 0.0, places=12)

    def test_rejects_nonpositive_inertia(self):
        with self.assertRaises(ValueError):
            MATH["euler_omega_dot"](0.1, 0.2, 0.3, i1=0.0, i2=0.75, i3=1.15)
        with self.assertRaises(ValueError):
            MATH["axis_squared_rate_coeff"](4)


if __name__ == "__main__":
    unittest.main()
