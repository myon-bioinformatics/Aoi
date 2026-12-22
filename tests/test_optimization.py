"""Numerical independent oracles; neither chemistry nor external packages."""

from pythlib.gradient_optimization import minimize_gradient
import pytest


class TestGradientMinimization:
    def test_quadratic_analytic_minimum_and_nonincreasing_trace(self):
        def objective(x):
            return ((x[0] - 2)**2 + 3*(x[1] + 1)**2,
                    [2*(x[0]-2), 6*(x[1]+1)])
        result = minimize_gradient(objective, [4.0, 2.0], step_size=0.5,
                                   max_steps=500, gradient_tolerance=1e-5,
                                   energy_tolerance=0)
        assert result["converged"], result["status"]
        assert result["coordinates"][0] == pytest.approx(2, rel=0, abs=5e-05)
        assert result["coordinates"][1] == pytest.approx(-1, rel=0, abs=5e-05)
        assert all(a["energy"] >= b["energy"]
                            for a,b in zip(result["trace"],result["trace"][1:]))
        assert result["final_energy"] < result["initial_energy"]

    def test_backtracking_rejects_overshoot(self):
        calls = []
        def objective(x):
            calls.append(x[0])
            return (x[0]**2, [2*x[0]])
        result = minimize_gradient(objective, [1], step_size=10,
                                   gradient_tolerance=1e-12)
        assert (-9.0) in calls  # first rejected trial
        assert result["trace"][1]["step_length"] < 10
        assert result["final_energy"] < result["initial_energy"]
        assert result["trace"][0]["coordinates"] == [1.0]

    def test_invalid_trial_domain_is_rejected_not_committed(self):
        def objective(x):
            if x[0] < 0:
                raise ValueError("domain boundary")
            return (x[0]**2, [2*x[0]])
        result = minimize_gradient(objective, [0.2], step_size=5, max_steps=8)
        assert all(point["coordinates"][0]>=0 for point in result["trace"])
        assert result["final_energy"] < result["initial_energy"]

    def test_plateau_not_overclaimed_as_convergence(self):
        def objective(x):
            return ((x[0]-100)**2, [2*(x[0]-100)])
        result = minimize_gradient(objective, [0], max_steps=10,
                                   step_size=1e-7, energy_tolerance=1e-3,
                                   gradient_tolerance=1e-12)
        assert not result["converged"]
        assert result["status"] == "energy-plateau"

    def test_wrong_shapes_nan_and_bad_settings(self, subtests):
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
            with subtests.test(case=case), pytest.raises(ValueError):
                case()

    def test_versioned_result_and_stalled_search(self):
        point = minimize_gradient(lambda x: (1, [1]), [0], max_backtracks=3)
        assert point['schema'] == 'aoi-gradient-minimization/1'
        assert point['method'] == 'normalized-steepest-descent-armijo'
        assert point['status'] == 'line-search-stalled'
        assert not point['converged']
        assert point['accepted_steps'] == 0
        assert point['coordinates'] == [0.0]
        assert len(point['trace']) == 1

    def test_determinism_and_stationary_point(self):
        f = lambda x: (sum(v*v for v in x), [2*v for v in x])
        a = minimize_gradient(f, [2, -3], step_size=0.1)
        b = minimize_gradient(f, [2, -3], step_size=0.1)
        assert a == b
        point = minimize_gradient(f, [0, 0])
        assert point["converged"]
        assert point["accepted_steps"] == 0
