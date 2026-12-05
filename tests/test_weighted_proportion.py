"""Declared-population rates keep missing units and zero weights visible."""
from fractions import Fraction
from types import MappingProxyType

import pytest

from sakanalytics import weighted_observed_proportion


def test_counts_and_weights_have_explicit_different_denominators():
    weights = {"fast": 1, "critical": 7, "missing": 2, "blocked": 10}
    observations = {"fast": True, "critical": False, "blocked": None}
    result = weighted_observed_proportion(weights, observations)
    assert result == {
        "counts": {"numerator": 1, "denominator": 2, "total": 4,
                   "inconclusive": 2, "rate": 0.5},
        "weighted": {"numerator": 1.0, "denominator": 8.0, "total": 20.0,
                     "inconclusive": 12.0, "rate": 0.125},
        "count_coverage": 0.5,
        "weight_coverage": 0.4,
    }
    assert weights == {"fast": 1, "critical": 7, "missing": 2, "blocked": 10}
    assert observations == {"fast": True, "critical": False, "blocked": None}


def test_one_success_cannot_hide_an_unobserved_population():
    result = weighted_observed_proportion({"seen": 1, "missing": 99}, {"seen": True})
    assert result["counts"]["rate"] == result["weighted"]["rate"] == 1.0
    assert result["counts"]["inconclusive"] == 1
    assert result["count_coverage"] == 0.5
    assert result["weighted"]["inconclusive"] == 99
    assert result["weight_coverage"] == 0.01


@pytest.mark.parametrize("observations", [{}, {"unit": None}])
def test_no_observations_is_unknown_not_zero_success(observations):
    result = weighted_observed_proportion({"unit": 2}, observations)
    assert result["counts"]["rate"] is None
    assert result["weighted"]["rate"] is None
    assert result["count_coverage"] == result["weight_coverage"] == 0
    assert result["counts"]["inconclusive"] == 1
    assert result["weighted"]["inconclusive"] == 2


def test_empty_population_has_no_defined_rate_or_coverage():
    result = weighted_observed_proportion({}, {})
    assert result["counts"]["rate"] is result["weighted"]["rate"] is None
    assert result["count_coverage"] is result["weight_coverage"] is None
    assert result["counts"]["total"] == result["weighted"]["total"] == 0


def test_zero_weight_units_still_count():
    result = weighted_observed_proportion({"ok": 0, "failed": 0, "missing": 0},
                                         {"ok": True, "failed": False})
    assert result["counts"]["rate"] == 0.5
    assert result["counts"]["total"] == 3
    assert result["count_coverage"] == 2 / 3
    assert result["weighted"]["rate"] is result["weight_coverage"] is None


def test_unknown_weight_is_summed_independently_to_avoid_cancellation():
    result = weighted_observed_proportion({"seen": 1e20, "missing": 1e-20}, {"seen": True})
    assert result["weighted"]["inconclusive"] == 1e-20
    assert result["counts"]["inconclusive"] == 1


def test_integer_reference_order_and_positive_rescaling_invariance():
    weights = {"a": 3, "b": 11, "c": 17, "d": 5}
    observations = {"a": True, "b": False, "c": True}
    result = weighted_observed_proportion(MappingProxyType(weights), MappingProxyType(observations))
    assert result["weighted"]["rate"] == float(Fraction(20, 31))
    assert result["weight_coverage"] == float(Fraction(31, 36))
    reversed_result = weighted_observed_proportion(dict(reversed(weights.items())), observations)
    assert reversed_result == result
    scaled = weighted_observed_proportion({key: value * 16 for key, value in weights.items()}, observations)
    assert scaled["counts"] == result["counts"]
    assert scaled["weighted"]["rate"] == result["weighted"]["rate"]
    assert scaled["weight_coverage"] == result["weight_coverage"]


@pytest.mark.parametrize("weights,observations,match", [
    ([], {}, "mapping"), ({}, [], "mapping"),
    ({1: 1}, {}, "IDs"), ({"": 1}, {}, "IDs"), ({"  ": 1}, {}, "IDs"),
    ({"a": 1}, {None: True}, "IDs"), ({"a": 1}, {"": True}, "IDs"),
    ({"a": 1}, {"b": True}, "undeclared"),
    ({"a": 1}, {"b": None}, "undeclared"),
    ({"a": True}, {}, "finite"), ({"a": False}, {}, "finite"),
    ({"a": -1}, {}, "nonnegative"), ({"a": "1"}, {}, "finite"),
    ({"a": None}, {}, "finite"), ({"a": float("nan")}, {}, "finite"),
    ({"a": float("inf")}, {}, "finite"), ({"a": -float("inf")}, {}, "finite"),
    ({"a": 10 ** 400}, {}, "finite"),
    ({"a": 1e308, "b": 1e308}, {}, "finite"),
    ({"a": 1}, {"a": 1}, "True, False or None"),
    ({"a": 1}, {"a": 0}, "True, False or None"),
    ({"a": 1}, {"a": "passed"}, "True, False or None"),
    ({"a": 1}, {"a": []}, "True, False or None"),
])
def test_invalid_weights_ids_and_outcomes_fail(weights, observations, match):
    with pytest.raises(ValueError, match=match):
        weighted_observed_proportion(weights, observations)
