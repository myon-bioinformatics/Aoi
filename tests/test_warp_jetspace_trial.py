"""Regression checks of optional Warp trial output validation, without Warp."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


def load_trial():
    path = Path(__file__).resolve().parents[1] / "scripts/warp_jetspace_trial.py"
    spec = importlib.util.spec_from_file_location("warp_jetspace_trial", path)
    module = importlib.util.module_from_spec(spec)
    # No optional dependency is required by the ordinary test suite.
    with patch.dict("sys.modules", {"warp": None}):
        spec.loader.exec_module(module)
    return module


class WarpTrialValidationTests(unittest.TestCase):
    def test_closed_form_and_absent_optional_dependency(self):
        trial = load_trial()
        points = trial.POINTS
        values = [(1-x)**2 + 100*(y-x*x)**2 for x, y in points]
        grads = [(2*(x-1)-400*x*(y-x*x), 200*(y-x*x)) for x, y in points]
        hess = [((2-400*y+1200*x*x, -400*x), (-400*x, 200)) for x, y in points]
        trial.validate_trial(values, grads, grads, hess)
        with patch("builtins.print") as printed:
            trial.main()
        printed.assert_called_once_with("skip: warp-lang not installed (optional trial only)")

    def test_rejects_bad_values_shapes_and_second_gradient(self):
        trial = load_trial()
        good = [trial.EXPECTED_VALS, trial.EXPECTED_GRAD,
                trial.EXPECTED_GRAD, trial.EXPECTED_HESS]
        cases = [
            (0, []), (0, [6.5, 0.0, 4.0, 0.0]), (0, [float("nan"), 0.0, 4.0]),
            (1, [(-51.0,)] + trial.EXPECTED_GRAD[1:]),
            (2, [(0.0, 50.0)] + trial.EXPECTED_GRAD[1:]),
            (2, trial.EXPECTED_GRAD[:-1]),
            (3, [((102.0, -200.0),)] + trial.EXPECTED_HESS[1:]),
            (3, [((102.0, -200.0, 0.0), (-200.0, 200.0))]
             + trial.EXPECTED_HESS[1:]),
            (3, trial.EXPECTED_HESS[:-1]),
        ]
        for index, bad in cases:
            with self.subTest(index=index, bad=bad):
                args = good.copy()
                args[index] = bad
                with self.assertRaises(AssertionError):
                    trial.validate_trial(*args)
