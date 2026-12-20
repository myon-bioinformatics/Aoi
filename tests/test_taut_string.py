"""research/taut-string: pre-registered taut-string impulse checks."""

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
SCRIPT = ROOT / "research/taut-string/taut_string_math.py"
MATH = runpy.run_path(str(SCRIPT))
# Optional sibling / env checkout pinned in README (SSIS PR #312 merge).
SSIS_ROOT = Path(os.environ.get("AOI_C004_SSIS_ROOT", os.environ.get("AOI_SSIS_ROOT", str(ROOT.parent / "SciSeqInfSuites"))))

_STUB_SSIS = textwrap.dedent(
    """\
    def center_of_mass_velocity(v1, v2, *, mass1, mass2):
        return (mass1 * v1 + mass2 * v2) / (mass1 + mass2)

    def _state(v1, v2, *, mass1, mass2):
        v_com = center_of_mass_velocity(v1, v2, mass1=mass1, mass2=mass2)
        rel_after = -(v1 - v2)
        u1 = v_com + (mass2 / (mass1 + mass2)) * rel_after
        u2 = v_com - (mass1 / (mass1 + mass2)) * rel_after
        ke_before = 0.5 * mass1 * v1 * v1 + 0.5 * mass2 * v2 * v2
        ke_after = 0.5 * mass1 * u1 * u1 + 0.5 * mass2 * u2 * u2
        return {
            "u1": u1,
            "u2": u2,
            "impulse": mass1 * (u1 - v1),
            "kinetic_energy_before": ke_before,
            "kinetic_energy_after": ke_after,
            "center_of_mass_velocity_before": v_com,
            "center_of_mass_velocity_after": center_of_mass_velocity(
                u1, u2, mass1=mass1, mass2=mass2
            ),
        }

    def taut_impulse_elastic(v1, v2=0.0, *, mass1=1.0, mass2=3.0):
        return _state(v1, v2, mass1=mass1, mass2=mass2)

    def taut_impulse_via_collision(v1, v2=0.0, *, mass1=1.0, mass2=3.0):
        return _state(v1, v2, mass1=mass1, mass2=mass2)

    def string_slacks_after(u1, u2):
        return u1 < u2
    """
)


class TautStringTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK T1", proc.stdout)
        self.assertIn("OK T2", proc.stdout)
        self.assertIn("OK T3a", proc.stdout)
        self.assertIn("OK T4a", proc.stdout)
        self.assertIn("OK T5a", proc.stdout)
        self.assertIn("OK T6", proc.stdout)
        self.assertIn("OK T7", proc.stdout)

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
        self.assertIn("OK T1", proc.stdout)

    def test_ssis_stub_crosscheck_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = root / "ssislib"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "taut_string_reference.py").write_text(_STUB_SSIS, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, "-S", str(SCRIPT), "--ssis", str(root), "--check"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK TX1", proc.stdout)
        self.assertIn("OK TX9", proc.stdout)
        self.assertIn("OK TX11", proc.stdout)

    @unittest.skipUnless(
        os.environ.get("AOI_C004_REAL_INTEGRATION") == "1"
        or ((SSIS_ROOT / "ssislib" / "taut_string_reference.py").is_file()),
        "SSIS taut_string reference not checked out",
    )
    def test_ssis_crosscheck_passes(self):
        for module in ("taut_string_reference.py",):
            self.assertTrue((SSIS_ROOT / "ssislib" / module).is_file(), f"required SSIS module missing: {module}")
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--ssis", str(SSIS_ROOT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK T1", proc.stdout)
        for number in range(1, 12):
            self.assertIn(f"OK TX{number} ", proc.stdout)
        self.assertNotIn("skip/partial SSIS", proc.stdout)


    def test_exam_solution_and_slack(self):
        u1, u2 = MATH["elastic_post_velocities"](
            2.0, 0.0, mass1=1.0, mass2=3.0, restitution=1.0
        )
        self.assertAlmostEqual(u1, -1.0)
        self.assertAlmostEqual(u2, 1.0)
        self.assertAlmostEqual(
            MATH["com_velocity"](2.0, 0.0, mass1=1.0, mass2=3.0),
            0.5,
        )
        self.assertAlmostEqual(MATH["restitution"](2.0, 0.0, u1, u2), 1.0)
        self.assertTrue(
            MATH["string_slacks"](length=1.0, rate_after=u1 - u2, dt=1e-3)
        )
        self.assertFalse(
            MATH["string_slacks"](length=1.0, rate_after=2.0, dt=1e-3)
        )

    def test_rejects_nonpositive_mass_and_nonseparating_state(self):
        with self.assertRaises(ValueError):
            MATH["com_velocity"](2.0, 0.0, mass1=0.0, mass2=3.0)
        with self.assertRaises(ValueError):
            MATH["unit_row"](v1=0.0, v2=0.0)
        with self.assertRaises(ValueError):
            MATH["elastic_post_velocities"](
                2.0, 0.0, mass1=1.0, mass2=3.0, restitution=1.5
            )


if __name__ == "__main__":
    unittest.main()
