"""research/rotational-damping: pre-registered rigid-rotor drag checks."""

from __future__ import annotations

import math, os, runpy, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/rotational-damping/rotational_damping_math.py"
MATH = runpy.run_path(str(SCRIPT))
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    import math

    def rigid_rotor_linear_drag_state(
        time_s,
        *,
        inertia_kg_m2=1.0,
        drag_b=0.2,
        omega0_rad_s=10.0,
    ):
        energy0 = 0.5 * inertia_kg_m2 * omega0_rad_s * omega0_rad_s
        if drag_b == 0.0:
            omega = omega0_rad_s
            energy = energy0
            tau = math.inf
        else:
            tau = inertia_kg_m2 / drag_b
            omega = omega0_rad_s * math.exp(-(drag_b / inertia_kg_m2) * time_s)
            energy = energy0 * math.exp(-2.0 * (drag_b / inertia_kg_m2) * time_s)
        return {
            "time_s": time_s,
            "inertia_kg_m2": inertia_kg_m2,
            "drag_b": drag_b,
            "omega0_rad_s": omega0_rad_s,
            "tau_s": tau,
            "omega_rad_s": omega,
            "energy0_j": energy0,
            "kinetic_energy_j": energy,
            "vacuum_limit": drag_b == 0.0,
            "decays": drag_b > 0.0 and time_s > 0.0,
            "golden_ratio_in_drag_law": False,
            "golden_spin_conserves_energy": False,
        }

    def rigid_rotor_vacuum_limit(time_s, *, inertia_kg_m2=1.0, omega0_rad_s=10.0):
        return rigid_rotor_linear_drag_state(
            time_s,
            inertia_kg_m2=inertia_kg_m2,
            drag_b=0.0,
            omega0_rad_s=omega0_rad_s,
        )

    def rigid_rotor_linear_drag_facts():
        return {
            "golden_ratio_in_drag_law": False,
            "golden_spin_conserves_energy": False,
            "is_dissipation_law": True,
            "is_geometry": False,
            "animation": False,
        }
    """
)


class RotationalDampingTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK RD1", proc.stdout)
        self.assertIn("OK RD2", proc.stdout)
        self.assertIn("OK RD3", proc.stdout)
        self.assertIn("OK RD4", proc.stdout)
        self.assertIn("OK RD5", proc.stdout)
        self.assertIn("OK RD6", proc.stdout)

    def test_closed_forms_and_zero_drag(self):
        omega = MATH["omega"]
        energy = MATH["kinetic_energy"]
        inertia, b, omega0, time = 2.0, 0.5, 3.0, 0.8
        self.assertAlmostEqual(
            omega(time, omega0=omega0, b=b, inertia=inertia),
            omega0 * math.exp(-(b / inertia) * time),
        )
        energy0 = 0.5 * inertia * omega0 * omega0
        self.assertAlmostEqual(
            energy(time, omega0=omega0, b=b, inertia=inertia),
            energy0 * math.exp(-2.0 * (b / inertia) * time),
        )
        self.assertAlmostEqual(omega(4.0, omega0=omega0, b=0.0, inertia=inertia), omega0)
        self.assertAlmostEqual(energy(4.0, omega0=omega0, b=0.0, inertia=inertia), energy0)
        self.assertLess(abs(omega(1.0, omega0=omega0, b=b, inertia=inertia)), abs(omega0))

    def test_rejects_nonfinite_and_nonpositive_inertia(self):
        with self.assertRaises(ValueError):
            MATH["omega"](float("nan"), omega0=1.0, b=0.1, inertia=1.0)
        with self.assertRaises(ValueError):
            MATH["omega"](0.0, omega0=1.0, b=0.1, inertia=0.0)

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
        self.assertIn("OK RD1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "rigid_rotor_linear_drag_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK RDX1", proc.stdout)
        self.assertIn("OK RDX5", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or (SSIS_ROOT / "ssislib" / "rigid_rotor_linear_drag_reference.py").is_file(),
        "SSIS rigid_rotor_linear_drag_reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        self.assertTrue(
            (SSIS_ROOT / "ssislib" / "rigid_rotor_linear_drag_reference.py").is_file(),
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
        self.assertIn("OK RD1", proc.stdout)
        for number in range(1, 6):
            self.assertIn(f"OK RDX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


if __name__ == "__main__":
    unittest.main()
