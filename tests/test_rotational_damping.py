"""research/rotational-damping: pre-registered rigid-rotor drag checks."""

from __future__ import annotations

import math, runpy, subprocess, sys, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/rotational-damping/rotational_damping_math.py"
MATH = runpy.run_path(str(SCRIPT))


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


if __name__ == "__main__":
    unittest.main()
