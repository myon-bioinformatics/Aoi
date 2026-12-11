"""Existing SVD bases as portable, explicitly approximate matrix records."""
import copy
import json
import math
import unittest

from pythlib.matrix_factors import (identity_matrix, unit_vector, matrix_approximation,
                                    matrix_approximation_view, restore_matrix_factors)


class MatrixFactorsTests(unittest.TestCase):
    def test_standard_basis(self):
        for n in (1, 3, 64):
            expected = [[int(i == j) for j in range(n)] for i in range(n)]
            self.assertEqual(identity_matrix(n), expected)
            self.assertEqual([unit_vector(n, i) for i in range(n)], expected)
        first = identity_matrix(3)
        first[0][0] = 9
        self.assertEqual(identity_matrix(3)[0][0], 1)
        for n in (0, 65, True, 3.0):
            with self.assertRaises(ValueError):
                identity_matrix(n)
        for index in (-1, 3, True):
            with self.assertRaises(ValueError):
                unit_vector(3, index)

    def test_view_revalidates_error_and_source(self):
        for source, rank, budget in (([[1, 2], [2, 4]], 1, 1e-10),
                                     ([[2, 0], [0, 1]], 1, 0.5),
                                     ([[0, 0]], 1, 0)):
            trial = matrix_approximation(source, rank=rank, max_abs_error=budget)
            view = matrix_approximation_view(source, json.loads(json.dumps(trial)))
            self.assertEqual(view["source"], source)
            self.assertEqual(view["approximation"], restore_matrix_factors(trial["factors"]))
            self.assertEqual(view["accepted"], trial["accepted"])
            self.assertEqual(view["max_abs_error"], trial["max_abs_error"])
            for key, value in (("max_abs_error", -1), ("accepted", not trial["accepted"]),
                               ("requested_rank", 0)):
                with self.assertRaises(ValueError):
                    matrix_approximation_view(source, {**trial, key: value})
            with self.assertRaises(ValueError):
                matrix_approximation_view([[1]], trial)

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
        trial = matrix_approximation([[1]], rank=1, max_abs_error=0.1)
        for source in ([[None]], [[True]], [[math.inf]], [[2**53+1]], [[1, 2]]):
            with self.subTest(source=source), self.assertRaises(ValueError):
                matrix_approximation_view(source, trial)
        for rank, budget in ((True, 0), (2, 0), (1, -1), (1, float("inf"))):
            with self.assertRaises(ValueError):
                matrix_approximation([[1]], rank=rank, max_abs_error=budget)
        record = matrix_approximation([[1]], rank=1, max_abs_error=1e-10)["factors"]
        for key, value in (("u", [[2.0]]), ("s", [float("nan")]), ("vt", [[]]), ("shape", [1, 2])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                restore_matrix_factors({**record, key: value})


if __name__ == "__main__":
    unittest.main()
