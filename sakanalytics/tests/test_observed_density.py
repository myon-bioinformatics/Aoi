"""Density has an explicit exposure and is not restricted to a proportion."""
import pytest

from sakanalytics import observed_density


@pytest.mark.parametrize("count,exposure,rate,reason", [
    (10, 2, 5.0, None),
    (1, 4, 0.25, None),
    (3, 0.5, 6.0, None),
    (0, 2, 0.0, None),
    (3, None, None, "exposure_unknown"),
    (0, None, None, "exposure_unknown"),
    (3, 0, None, "zero_exposure"),
    (0, 0, None, "zero_exposure"),
    (3, -0.0, None, "zero_exposure"),
])
def test_density_and_undefined_exposure(count, exposure, rate, reason):
    assert observed_density(count, exposure) == {
        "count": count, "exposure": exposure, "rate": rate, "none_reason": reason,
    }


def test_count_remains_an_exact_integer():
    count = 2 ** 100 + 1
    result = observed_density(count, 1)
    assert result["count"] == count
    assert type(result["count"]) is int


@pytest.mark.parametrize("count,exposure", [
    (-1, 1), (True, 1), (False, 1), (1.0, 1), (None, 1), ("1", 1),
    (1, -1), (1, True), (1, False), (1, "1"),
    (1, float("nan")), (1, float("inf")), (1, -float("inf")),
    (1, 10 ** 400), (10 ** 400, 1), (10 ** 300, 1e-300),
])
def test_invalid_counts_exposure_and_unrepresentable_density_fail(count, exposure):
    with pytest.raises(ValueError):
        observed_density(count, exposure)
