"""Existing SVD bases as portable, explicitly approximate matrix records."""
import copy
import json
import math

from pythlib.matrix_factors import (identity_matrix, unit_vector, matrix_approximation,
                                    matrix_approximation_view, restore_matrix_factors)
import pytest


class TestMatrixFactors:
    def test_standard_basis(self):
        for n in (1, 3, 64):
            expected = [[int(i == j) for j in range(n)] for i in range(n)]
            assert identity_matrix(n) == expected
            assert [unit_vector(n, i) for i in range(n)] == expected
        first = identity_matrix(3)
        first[0][0] = 9
        assert identity_matrix(3)[0][0] == 1
        for n in (0, 65, True, 3.0):
            with pytest.raises(ValueError):
                identity_matrix(n)
        for index in (-1, 3, True):
            with pytest.raises(ValueError):
                unit_vector(3, index)

    def test_view_revalidates_error_and_source(self):
        for source, rank, budget in (([[1, 2], [2, 4]], 1, 1e-10),
                                     ([[2, 0], [0, 1]], 1, 0.5),
                                     ([[0, 0]], 1, 0)):
            trial = matrix_approximation(source, rank=rank, max_abs_error=budget)
            view = matrix_approximation_view(source, json.loads(json.dumps(trial)))
            assert view["source"] == source
            assert view["approximation"] == restore_matrix_factors(trial["factors"])
            assert view["accepted"] == trial["accepted"]
            assert view["max_abs_error"] == trial["max_abs_error"]
            for key, value in (("max_abs_error", -1), ("accepted", not trial["accepted"]),
                               ("requested_rank", 0)):
                with pytest.raises(ValueError):
                    matrix_approximation_view(source, {**trial, key: value})
            with pytest.raises(ValueError):
                matrix_approximation_view([[1]], trial)

    def test_rank_one_and_transpose(self):
        for source in ([[1, 2, 3], [2, 4, 6]], [[1, 2], [2, 4], [3, 6]]):
            trial = matrix_approximation(source, rank=1, max_abs_error=1e-10)
            assert trial["accepted"]
            factors = json.loads(json.dumps(trial["factors"], allow_nan=False))
            assert factors["shape"] == [len(source), len(source[0])]
            assert len(factors["s"]) == 1
            out = restore_matrix_factors(factors)
            assert trial["max_abs_error"] == max(abs(a-b) for row, actual in zip(source, out)
                                 for a, b in zip(row, actual))
            assert math.hypot(*(row[0] for row in factors["u"])) == pytest.approx(1, rel=0, abs=5e-08)
            assert math.hypot(*factors["vt"][0]) == pytest.approx(1, rel=0, abs=5e-08)

    def test_budget_failure_and_zero(self):
        source = [[2, 0], [0, 1]]
        before = copy.deepcopy(source)
        trial = matrix_approximation(source, rank=1, max_abs_error=0.5)
        assert not trial["accepted"]
        assert trial["max_abs_error"] == 1.0
        assert source == before
        full = matrix_approximation(source, rank=2, max_abs_error=1e-12)
        assert full["accepted"]
        zero = matrix_approximation([[0, 0, 0], [0, 0, 0]], rank=2, max_abs_error=0)
        assert zero["accepted"]
        assert zero["factors"]["s"] == []
        assert restore_matrix_factors(zero["factors"]) == [[0]*3, [0]*3]

    def test_fail_closed(self, subtests):
        for source in ([], [[0], [0, 1]], [[True]], [[float("nan")]], [[2**53+1]], [[0]*65]):
            with subtests.test(source=str(source)), pytest.raises(ValueError):
                matrix_approximation(source, rank=1, max_abs_error=0.1)
        trial = matrix_approximation([[1]], rank=1, max_abs_error=0.1)
        for source in ([[None]], [[True]], [[math.inf]], [[2**53+1]], [[1, 2]]):
            with subtests.test(source=source), pytest.raises(ValueError):
                matrix_approximation_view(source, trial)
        for rank, budget in ((True, 0), (2, 0), (1, -1), (1, float("inf"))):
            with pytest.raises(ValueError):
                matrix_approximation([[1]], rank=rank, max_abs_error=budget)
        record = matrix_approximation([[1]], rank=1, max_abs_error=1e-10)["factors"]
        for key, value in (("u", [[2.0]]), ("s", [float("nan")]), ("vt", [[]]), ("shape", [1, 2])):
            with subtests.test(key=key), pytest.raises(ValueError):
                restore_matrix_factors({**record, key: value})
