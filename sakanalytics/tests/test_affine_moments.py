"""Verify moment identities against the standard library's independent calculations."""
import math
import statistics
import pytest
from sakanalytics import affine_moments, population_variance_upper_bound


@pytest.mark.parametrize("scale, offset", [(4, 7), (-3, 100), (0.5, -20), (0, 5), (1, 0)])
def test_affine_moments_match_transformed_data(scale, offset):
    values = [-2, 0, 1, 5]
    transformed = [scale * x + offset for x in values]
    result = affine_moments(statistics.mean(values), statistics.pvariance(values),
                            scale=scale, offset=offset)
    assert result["mean"] == pytest.approx(statistics.mean(transformed))
    assert result["variance"] == pytest.approx(statistics.pvariance(transformed))
    assert result["population_stddev"] == pytest.approx(statistics.pstdev(transformed))


def test_affine_moments_and_range_examples():
    assert affine_moments(0, 3, scale=4, offset=7)["variance"] == 48
    assert affine_moments(2, 5, scale=-2, offset=100)["variance"] == 20
    assert population_variance_upper_bound(0, 6) == 9
    assert population_variance_upper_bound(-3, 3) == statistics.pvariance([-3, 3])
    assert population_variance_upper_bound(4, 4) == 0
    assert statistics.pvariance([0, 1, 4, 6]) < population_variance_upper_bound(0, 6)


@pytest.mark.parametrize("mean,var,scale,offset", [(0, -1, 1, 0), (True, 1, 1, 0),
    (0, 1, math.nan, 0), (0, 1, 1, math.inf)])
def test_invalid_moments(mean, var, scale, offset):
    with pytest.raises(ValueError):
        affine_moments(mean, var, scale=scale, offset=offset)


@pytest.mark.parametrize("lo,hi", [(2, 1), (0, math.inf), (math.nan, 0), (True, 3)])
def test_invalid_range(lo, hi):
    with pytest.raises(ValueError):
        population_variance_upper_bound(lo, hi)
