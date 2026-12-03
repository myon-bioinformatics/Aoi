"""Existing SVD bases as portable, explicitly approximate matrix records."""
import copy
import json
import math
import unittest

from pythlib.matrix_factors import matrix_approximation, restore_matrix_factors


class MatrixFactorsTests(unittest.TestCase):
    def test_rank_one_and_transpose(self):
        for source in ([[1, 2, 3], [2, 4, 6]], [[1, 2], [2, 4], [3, 6]]):
            trial = matrix_approximation(source, rank=1, max_abs_error=1e-10)
            self.assertTrue(trial["accepted"])
            factors = json.loads(json.dumps(trial["factors"], allow_nan=False))
            self.assertEqual(factors["shape"], [len(source), len(source[0])])
            self.assertEqual(len(factors["s"]), 1)
            out = restore_matrix_factors(factors)
            self.assertEqual(trial["max_abs_error"],
                             max(abs(a-b) for row, actual in zip(source, out)
                                 for a, b in zip(row, actual)))
            self.assertAlmostEqual(math.hypot(*(row[0] for row in factors["u"])), 1)
            self.assertAlmostEqual(math.hypot(*factors["vt"][0]), 1)

    def test_budget_failure_and_zero(self):
        source = [[2, 0], [0, 1]]
        before = copy.deepcopy(source)
        trial = matrix_approximation(source, rank=1, max_abs_error=0.5)
        self.assertFalse(trial["accepted"])
        self.assertEqual(trial["max_abs_error"], 1.0)
        self.assertEqual(source, before)
        full = matrix_approximation(source, rank=2, max_abs_error=1e-12)
        self.assertTrue(full["accepted"])
        zero = matrix_approximation([[0, 0, 0], [0, 0, 0]], rank=2, max_abs_error=0)
        self.assertTrue(zero["accepted"])
        self.assertEqual(zero["factors"]["s"], [])
        self.assertEqual(restore_matrix_factors(zero["factors"]), [[0]*3, [0]*3])

    def test_fail_closed(self):
        for source in ([], [[0], [0, 1]], [[True]], [[float("nan")]], [[2**53+1]], [[0]*65]):
            with self.subTest(source=str(source)), self.assertRaises(ValueError):
                matrix_approximation(source, rank=1, max_abs_error=0.1)
        for rank, budget in ((True, 0), (2, 0), (1, -1), (1, float("inf"))):
            with self.assertRaises(ValueError):
                matrix_approximation([[1]], rank=rank, max_abs_error=budget)
        record = matrix_approximation([[1]], rank=1, max_abs_error=1e-10)["factors"]
        for key, value in (("u", [[2.0]]), ("s", [float("nan")]), ("vt", [[]]), ("shape", [1, 2])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                restore_matrix_factors({**record, key: value})


if __name__ == "__main__":
    unittest.main()
