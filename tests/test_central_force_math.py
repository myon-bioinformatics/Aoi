"""research/central_force_math: Binet / effective-potential generic checks (#1114)."""

from __future__ import annotations

import importlib.util
import math
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/central_force_math.py"

_spec = importlib.util.spec_from_file_location("central_force_math", SCRIPT)
assert _spec is not None and _spec.loader is not None
cf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cf)


class CentralForceMathTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK C1", proc.stdout)
        self.assertIn("OK C6", proc.stdout)
        self.assertIn("OK C7", proc.stdout)

    def test_binet_power_law_special_cases(self):
        # n=2: constant forcing k/h^2; n=3: forcing linear in u
        self.assertAlmostEqual(
            cf.power_law_binet_rhs(0.7, coupling=2.0, exponent=2.0, specific_angular_momentum=1.0),
            2.0,
        )
        self.assertAlmostEqual(
            cf.power_law_binet_rhs(0.7, coupling=2.0, exponent=3.0, specific_angular_momentum=1.0),
            1.4,
        )

    def test_linear_ode_regimes_and_initial_values(self):
        self.assertEqual(cf.linear_ode_regime(0.5), "trigonometric")
        self.assertEqual(cf.linear_ode_regime(-0.5), "hyperbolic")
        self.assertEqual(cf.linear_ode_regime(0.0), "quadratic")
        for coefficient in (0.64, -0.49, 0.0):
            self.assertAlmostEqual(
                cf.linear_ode_solution(
                    0.0, coefficient=coefficient, forcing=1.1, u0=0.9, du0=-0.4
                ),
                0.9,
            )

    def test_circular_orbit_stability_threshold(self):
        self.assertEqual(cf.circular_stability(2.0), "stable")
        self.assertEqual(cf.circular_stability(3.0), "marginal")
        self.assertEqual(cf.circular_stability(4.0), "unstable")
        radius = cf.circular_radius(coupling=2.0, exponent=2.0, angular_momentum=1.3)
        self.assertAlmostEqual(radius, 1.69 / 2.0)
        self.assertAlmostEqual(
            cf.effective_potential_derivative(
                radius, coupling=2.0, exponent=2.0, angular_momentum=1.3
            ),
            0.0,
            places=12,
        )
        with self.assertRaises(ValueError):
            cf.circular_radius(coupling=2.0, exponent=3.0, angular_momentum=1.3)

    def test_potential_and_turning_point(self):
        self.assertAlmostEqual(cf.power_law_potential(math.e, coupling=2.0, exponent=1.0), 2.0)
        self.assertAlmostEqual(cf.power_law_potential(2.0, coupling=2.0, exponent=2.0), -1.0)
        energy = cf.effective_potential(1.4, coupling=2.0, exponent=2.0, angular_momentum=1.3)
        self.assertAlmostEqual(
            cf.radial_kinetic_energy(
                1.4, energy=energy, coupling=2.0, exponent=2.0, angular_momentum=1.3
            ),
            0.0,
            places=12,
        )

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            cf.binet_rhs(0.0, force_at_radius=lambda r: -1.0, specific_angular_momentum=1.0)
        with self.assertRaises(ValueError):
            cf.power_law_binet_rhs(
                1.0, coupling=2.0, exponent=2.0, specific_angular_momentum=0.0
            )
        with self.assertRaises(ValueError):
            cf.effective_potential(-1.0, coupling=2.0, exponent=2.0, angular_momentum=1.0)
        with self.assertRaises(ValueError):
            cf.circular_radius(coupling=2.0, exponent=2.0, angular_momentum=0.0)


if __name__ == "__main__":
    unittest.main()
