"""Public ordered-coordinate error measurement, independent of frame generation."""
import math

from pythlib.coordinate_frames import approximate_coordinates, coordinate_error, restore_coordinate_frame
import pytest


class TestCoordinateError:
    def test_exact_and_known_distances(self):
        points = [[0, 0, 0], [2, 3, 4]]
        assert coordinate_error(points, points, max_error=0) == {"max_distance": 0., "rms_distance": 0., "point_distances": [0., 0.]}
        result = coordinate_error(points, [[3, 4, 0], [2, 3, 4]], max_error=5)
        assert result["point_distances"] == [5., 0.]
        assert result["max_distance"] == 5.
        assert result["rms_distance"] == pytest.approx(math.sqrt(25 / 2), rel=0, abs=5e-08)

    def test_shared_kernel_for_restored_frame(self):
        points = [[0.002, 0.004, 0.007], [1.003, 2.004, 3.005]]
        frame = approximate_coordinates(points, step=.01, max_error=.01)
        restored = restore_coordinate_frame(frame["origin"], frame["basis"],
                                            frame["coefficients"], step=frame["step"])
        assert coordinate_error(points, restored, max_error=.01) == frame["error"]

    def test_reject_mismatch_or_nonfinite(self, subtests):
        for left, right in (([], []), ([[1, 2]], [[1, 2, 3]]),
                            ([[1, 2], [3, 4]], [[1, 2]]),
                            ([[float("nan"), 1]], [[0, 1]]),
                            ([[0, 0]], [[float("inf"), 0]]),
                            ([[0]], [[0]])):
            with subtests.test(left=left, right=right), pytest.raises(ValueError):
                coordinate_error(left, right)
        for limit in (-1, float("nan"), 0.5, True):
            with subtests.test(limit=limit), pytest.raises(ValueError):
                coordinate_error([[0, 0]], [[1, 0]], max_error=limit)

    def test_large_finite_distances_do_not_square_overflow(self):
        result = coordinate_error([[0, 0], [0, 0]], [[1e200, 0], [0, 0]])
        assert math.isfinite(result["rms_distance"])
        assert (result["rms_distance"] / 1e200) == pytest.approx(math.sqrt(.5), rel=0, abs=5e-08)
