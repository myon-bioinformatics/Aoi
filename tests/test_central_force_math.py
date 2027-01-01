"""research/central_force_math: Binet / effective-potential generic checks (#1114)."""

from __future__ import annotations

import importlib.util
import math
import subprocess
import sys
import unittest
from pathlib import Path
from decimal import Decimal, localcontext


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

    def test_linear_ode_near_critical_forcing_matches_independent_series(self):
        # Solve u'' + c*u = d independently by the Taylor recurrence.
        # The recurrence includes theta^k in each term and avoids any
        # division by c, shifted particular solution or trig evaluation.
        def reference(theta, coefficient, forcing, u0, du0):
            with localcontext() as context:
                context.prec = 90
                t, c, d, start, slope = map(Decimal.from_float, map(float,
                    (theta, coefficient, forcing, u0, du0)))
                terms = [start, slope*t, (d-c*start)*t*t/2]
                for k in range(3, 180):
                    terms.append(-c*t*t*terms[k-2]/(k*(k-1)))
                return float(sum(terms))

        for coefficient in (0.0, 1e-16, -1e-16, 1e-12, -1e-12,
                            1e-8, -1e-8, 0.64, -0.49, 5e-324, -5e-324):
            for theta in (-2.0, 0.0, 1.0, 2.5):
                for forcing, u0, du0 in ((1., 1., 0.), (-.7, .5, -.3),
                                         (0., .8, .2), (2., 0., 0.)):
                    with self.subTest(c=coefficient, theta=theta, forcing=forcing,
                                      u0=u0, du0=du0):
                        expected = reference(theta, coefficient, forcing, u0, du0)
                        got = cf.linear_ode_solution(theta, coefficient=coefficient,
                                                     forcing=forcing, u0=u0, du0=du0)
                        self.assertTrue(math.isclose(got, expected, rel_tol=3e-14,
                                                     abs_tol=2e-14), (got, expected))

        # Numerical branch boundary is on phase, not on coefficient sign.
        # Long intervals at small |c| cross it and reach complete periods.
        for coefficient in (1e-16, -1e-16):
            for phase in (0.999999, 1.0, 1.000001, 2*math.pi):
                theta = phase / math.sqrt(abs(coefficient))
                expected = reference(theta, coefficient, 1e-16, 1., 1e-8)
                got = cf.linear_ode_solution(theta, coefficient=coefficient,
                                             forcing=1e-16, u0=1., du0=1e-8)
                self.assertTrue(math.isclose(got, expected, rel_tol=3e-14,
                                             abs_tol=2e-14), (coefficient, phase, got, expected))

        # The scaled phase can underflow while the physical forcing term
        # is finite: it must use the removable limit, not divide by zero.
        # theta=1e-162 makes sqrt(abs(c))*theta round to exactly zero
        # (1e-150 would leave it nonzero and never reach the fallback);
        # the limit is 0.5*forcing*theta**2 = 5e-17.
        for coefficient in (5e-324, -5e-324):
            self.assertEqual(math.sqrt(abs(coefficient)) * 1e-162, 0.0)
            got = cf.linear_ode_solution(1e-162, coefficient=coefficient,
                                         forcing=1e308, u0=0., du0=0.)
            self.assertTrue(math.isclose(got, 5e-17, rel_tol=2e-15),
                            (coefficient, got))

        # Long phase at tiny c: d/abs(c) overflows before the small
        # trigonometric factor applies, although the result is finite
        # (~3e307 by high-precision reference; unscaled form gives inf).
        coefficient, forcing = 1e-320, 1e19
        theta = 2 * math.pi / math.sqrt(coefficient)
        got = cf.linear_ode_solution(theta, coefficient=coefficient,
                                     forcing=forcing, u0=1., du0=0.)
        self.assertTrue(math.isfinite(got), got)
        self.assertTrue(math.isclose(got, 2.999552958798838e307,
                                     rel_tol=1e-12), got)
        self.assertEqual(cf.linear_ode_solution(1., coefficient=0.,
                                               forcing=1., u0=1., du0=0.), 1.5)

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
