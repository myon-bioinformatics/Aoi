"""Numerical independent oracles; neither chemistry nor external packages."""
import unittest

from pythlib.gradient_optimization import minimize_gradient


class GradientMinimizationTests(unittest.TestCase):
    def test_quadratic_analytic_minimum_and_nonincreasing_trace(self):
        def objective(x):
            return ((x[0] - 2)**2 + 3*(x[1] + 1)**2,
                    [2*(x[0]-2), 6*(x[1]+1)])
        result = minimize_gradient(objective, [4.0, 2.0], step_size=0.5,
                                   max_steps=500, gradient_tolerance=1e-5,
                                   energy_tolerance=0)
        self.assertTrue(result["converged"], result["status"])
        self.assertAlmostEqual(result["coordinates"][0], 2, places=4)
        self.assertAlmostEqual(result["coordinates"][1], -1, places=4)
        self.assertTrue(all(a["energy"] >= b["energy"]
                            for a,b in zip(result["trace"],result["trace"][1:])))
        self.assertLess(result["final_energy"], result["initial_energy"])

    def test_backtracking_rejects_overshoot(self):
        calls = []
        def objective(x):
            calls.append(x[0])
            return (x[0]**2, [2*x[0]])
        result = minimize_gradient(objective, [1], step_size=10,
                                   gradient_tolerance=1e-12)
        self.assertIn( -9.0, calls)  # first rejected trial
        self.assertLess(result["trace"][1]["step_length"], 10)
        self.assertLess(result["final_energy"], result["initial_energy"])
        self.assertEqual(result["trace"][0]["coordinates"], [1.0])

    def test_invalid_trial_domain_is_rejected_not_committed(self):
        def objective(x):
            if x[0] < 0:
                raise ValueError("domain boundary")
            return (x[0]**2, [2*x[0]])
        result = minimize_gradient(objective, [0.2], step_size=5, max_steps=8)
        self.assertTrue(all(point["coordinates"][0]>=0 for point in result["trace"]))
        self.assertLess(result["final_energy"], result["initial_energy"])

    def test_plateau_not_overclaimed_as_convergence(self):
        def objective(x):
            return ((x[0]-100)**2, [2*(x[0]-100)])
        result = minimize_gradient(objective, [0], max_steps=10,
                                   step_size=1e-7, energy_tolerance=1e-3,
                                   gradient_tolerance=1e-12)
        self.assertFalse(result["converged"])
        self.assertEqual(result["status"], "energy-plateau")

    def test_wrong_shapes_nan_and_bad_settings(self):
        cases = [
            lambda: minimize_gradient(lambda x: (1, []), [1]),
            lambda: minimize_gradient(lambda x: (float("nan"), [1]), [1]),
            lambda: minimize_gradient(lambda x: (1, [float("inf")]), [1]),
            lambda: minimize_gradient(lambda x: (1, [1]), [float("nan")]),
            lambda: minimize_gradient(lambda x: (1, [1]), [1], max_steps=True),
            lambda: minimize_gradient(lambda x: (1, [1]), [1], step_size=0),
            lambda: minimize_gradient(lambda x: (1, [1]), [1], armijo=1),
        ]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                case()

    def test_versioned_result_and_stalled_search(self):
        point = minimize_gradient(lambda x: (1, [1]), [0], max_backtracks=3)
        self.assertEqual(point['schema'], 'aoi-gradient-minimization/1')
        self.assertEqual(point['method'], 'normalized-steepest-descent-armijo')
        self.assertEqual(point['status'], 'line-search-stalled')
        self.assertFalse(point['converged'])
        self.assertEqual(point['accepted_steps'], 0)
        self.assertEqual(point['coordinates'], [0.0])
        self.assertEqual(len(point['trace']), 1)

    def test_determinism_and_stationary_point(self):
        f = lambda x: (sum(v*v for v in x), [2*v for v in x])
        a = minimize_gradient(f, [2, -3], step_size=0.1)
        b = minimize_gradient(f, [2, -3], step_size=0.1)
        self.assertEqual(a, b)
        point = minimize_gradient(f, [0, 0])
        self.assertTrue(point["converged"])
        self.assertEqual(point["accepted_steps"], 0)


if __name__ == "__main__":
    unittest.main()
