"""Unit tests for pythlib.jacobian_map."""

from __future__ import annotations

import math
import pytest

from pythlib.jacobian_map import (
    CurveDeformation,
    GridDeformation,
    InverseResult,
    JacobianAnalysis,
    ParallelogramGeometry,
    SamplePoint,
    SingularPoint,
    analyze_jacobian,
    area_scale_factor,
    bisect_singular_point,
    classify_orientation,
    deform_grid,
    evaluate_jacobian,
    find_fold_curve,
    invert_local_map,
    is_collinear,
    jacobian_central_diff,
    jacobian_columns,
    jacobian_determinant,
    parallelogram_geometry,
    sample_curve,
)


def _example_map(x: float, y: float) -> tuple[float, float]:
    """f(x, y) = (x^2 + y, x*y)."""
    return (x * x + y, x * y)


def _example_jac(x: float, y: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """J(x, y) = [[2x, 1], [y, x]], det J = 2x^2 - y."""
    return ((2.0 * x, 1.0), (y, x))


def _tangent_fold_jac(x: float, y: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """Jacobian with det J(x, y) = (y - x^2)^2, touching zero without changing sign."""
    diff = y - x * x
    return ((1.0, 0.0), (-2.0 * x * diff * diff, diff * diff))


class TestValidation:
    def test_scalar_validation_rejects_bad_types_and_ranges(self):
        with pytest.raises(ValueError, match="finite real number"):
            classify_orientation(True)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="finite real number"):
            classify_orientation("1.0")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="finite real number"):
            classify_orientation(float("nan"))
        with pytest.raises(ValueError, match="finite real number"):
            classify_orientation(float("inf"))
        with pytest.raises(ValueError, match="out of floating-point range"):
            classify_orientation(10**400)
        with pytest.raises(ValueError, match="nonnegative"):
            classify_orientation(1.0, tol=-1e-9)
        with pytest.raises(ValueError, match="positive"):
            jacobian_central_diff(_example_map, 1.0, 1.0, step=0.0)
        with pytest.raises(ValueError, match="positive"):
            jacobian_central_diff(_example_map, 1.0, 1.0, step=-1e-3)

    def test_point_matrix_bounds_and_source_validation(self):
        with pytest.raises(ValueError, match="2-element"):
            is_collinear((1.0,), (0.0, 1.0))
        with pytest.raises(ValueError, match="2-element"):
            is_collinear("12", (0.0, 1.0))  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="2x2"):
            jacobian_determinant(((1.0, 0.0),))
        with pytest.raises(ValueError, match="2x2"):
            jacobian_determinant("abcd")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="2-element"):
            jacobian_determinant(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
        with pytest.raises(ValueError, match="either map_fn or jacobian_fn"):
            evaluate_jacobian(1.0, 1.0)
        with pytest.raises(ValueError, match="map_fn must be callable"):
            evaluate_jacobian(1.0, 1.0, map_fn=123)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="jacobian_fn must be callable"):
            evaluate_jacobian(1.0, 1.0, jacobian_fn=123)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="map_fn must be callable"):
            jacobian_central_diff(123, 1.0, 1.0)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="lo < hi"):
            find_fold_curve((2.0, 1.0), (0.0, 1.0), jacobian_fn=_example_jac)
        with pytest.raises(ValueError, match="lo < hi"):
            find_fold_curve((1.0, 1.0), (0.0, 1.0), jacobian_fn=_example_jac)
        with pytest.raises(ValueError, match="integer >= 2"):
            find_fold_curve((0.0, 1.0), (0.0, 1.0), jacobian_fn=_example_jac, grid_x=1)
        with pytest.raises(ValueError, match="integer >= 2"):
            find_fold_curve((0.0, 1.0), (0.0, 1.0), jacobian_fn=_example_jac, grid_y=True)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="direction"):
            find_fold_curve((0.0, 1.0), (0.0, 1.0), jacobian_fn=_example_jac, direction="diag")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="minima_tol"):
            find_fold_curve(
                (0.0, 1.0),
                (0.0, 1.0),
                jacobian_fn=_example_jac,
                det_tol=1e-3,
                minima_tol=1e-6,
            )

    def test_step_underflow_and_bad_callable_outputs(self):
        with pytest.raises(ValueError, match="too small to resolve x"):
            jacobian_central_diff(_example_map, 1e16, 1.0, step=1e-6)
        with pytest.raises(ValueError, match="too small to resolve y"):
            jacobian_central_diff(_example_map, 1.0, 1e16, step=1e-6)
        with pytest.raises(ValueError, match="2-element"):
            jacobian_central_diff(lambda x, y: (x,), 1.0, 1.0)
        with pytest.raises(ValueError, match="2x2"):
            evaluate_jacobian(1.0, 1.0, jacobian_fn=lambda x, y: ((1.0,),))


class TestJacobianAndParallelogram:
    def test_example_map_key_points_analytic_and_numeric(self):
        cases = [
            ((1.0, 1.0), 1.0, 1.0, "preserved", False),
            ((1.5, 1.0), 3.5, 3.5, "preserved", False),
            ((1.0, 2.0), 0.0, 0.0, "singular", True),
            ((0.5, 3.0), -2.5, 2.5, "flipped", False),
            ((0.0, 0.0), 0.0, 0.0, "singular", True),
            ((2.0, 8.0), 0.0, 0.0, "singular", True),
        ]
        for (x, y), expected_det, expected_scale, expected_orient, expected_collinear in cases:
            analytic = analyze_jacobian(x, y, map_fn=_example_map, jacobian_fn=_example_jac)
            numeric = analyze_jacobian(x, y, map_fn=_example_map, step=1e-6)
            assert isinstance(analytic, JacobianAnalysis)
            assert analytic.method == "analytic"
            assert numeric.method == "central_diff"
            assert analytic.determinant == pytest.approx(expected_det, abs=1e-12)
            assert numeric.determinant == pytest.approx(expected_det, abs=1e-6)
            assert analytic.area_scale == pytest.approx(expected_scale, abs=1e-12)
            assert area_scale_factor(analytic.matrix) == pytest.approx(expected_scale, abs=1e-12)
            assert analytic.orientation == expected_orient
            assert analytic.parallelogram.is_collinear is expected_collinear
            assert analytic.parallelogram.e_x == (2.0 * x, y)
            assert analytic.parallelogram.e_y == (1.0, x)
            assert jacobian_columns(analytic.matrix) == ((2.0 * x, y), (1.0, x))

    def test_evaluate_jacobian_analytic_only(self):
        mat = evaluate_jacobian(1.5, 1.0, jacobian_fn=_example_jac)
        assert mat == ((3.0, 1.0), (1.0, 1.5))
        assert jacobian_determinant(mat) == pytest.approx(3.5)

    def test_parallelogram_zero_and_collinear_cases(self):
        zero_geom = parallelogram_geometry(((0.0, 1.0), (0.0, 2.0)))
        assert isinstance(zero_geom, ParallelogramGeometry)
        assert zero_geom.has_zero_vector is True
        assert zero_geom.is_collinear is True
        assert zero_geom.angle_rad is None
        assert zero_geom.sin_angle == 0.0
        assert zero_geom.cos_angle == 0.0

        singular_geom = parallelogram_geometry(_example_jac(1.0, 2.0))
        assert singular_geom.has_zero_vector is False
        assert singular_geom.is_collinear is True
        assert singular_geom.signed_area == pytest.approx(0.0)
        assert singular_geom.unsigned_area == pytest.approx(0.0)
        assert singular_geom.sin_angle == pytest.approx(0.0, abs=1e-12)
        assert singular_geom.angle_rad == pytest.approx(0.0, abs=1e-7)

        ortho_geom = parallelogram_geometry(((2.0, 0.0), (0.0, 3.0)))
        assert ortho_geom.is_collinear is False
        assert ortho_geom.signed_area == pytest.approx(6.0)
        assert ortho_geom.sin_angle == pytest.approx(1.0, abs=1e-12)
        assert ortho_geom.cos_angle == pytest.approx(0.0, abs=1e-12)
        assert ortho_geom.angle_rad == pytest.approx(math.pi / 2.0, abs=1e-12)

        assert is_collinear((2.0, 2.0), (1.0, 1.0)) is True
        assert is_collinear((0.0, 0.0), (1.0, 1.0)) is True
        assert is_collinear((1.0, 0.0), (0.0, 1.0)) is False


class TestSingularPointsAndFoldCurve:
    def test_bisect_singular_point_recovers_fold(self):
        sp = bisect_singular_point((1.0, 0.5), (1.0, 3.5), jacobian_fn=_example_jac)
        assert isinstance(sp, SingularPoint)
        assert sp.converged is True
        assert sp.source == "bracket"
        assert sp.slice_axis == "segment"
        assert sp.slice_value is None
        assert sp.point[0] == pytest.approx(1.0)
        assert sp.point[1] == pytest.approx(2.0, abs=1e-11)
        assert sp.determinant == pytest.approx(0.0, abs=1e-11)

    def test_bisect_singular_point_with_central_diff(self):
        sp = bisect_singular_point(
            (1.5, 1.0),
            (1.5, 6.0),
            map_fn=_example_map,
            det_tol=1e-7,
            param_tol=1e-10,
        )
        assert sp.converged is True
        assert sp.point[1] == pytest.approx(2.0 * 1.5 * 1.5, abs=1e-6)

    def test_bisect_singular_point_endpoints_nonbracket_and_max_iter(self):
        ep0 = bisect_singular_point((1.0, 2.0), (1.0, 4.0), jacobian_fn=_example_jac)
        assert ep0.source == "endpoint"
        assert ep0.t == 0.0
        assert ep0.iterations == 0

        ep1 = bisect_singular_point((1.0, 0.5), (1.0, 2.0), jacobian_fn=_example_jac)
        assert ep1.source == "endpoint"
        assert ep1.t == 1.0
        assert ep1.iterations == 0

        with pytest.raises(ValueError, match="do not bracket a sign change"):
            bisect_singular_point((1.0, 0.0), (1.0, 1.0), jacobian_fn=_example_jac)

        with pytest.raises(ValueError, match="do not bracket a sign change"):
            bisect_singular_point((1.0, 3.0), (1.0, 4.0), jacobian_fn=_example_jac)

        unconverged = bisect_singular_point(
            (1.0, 0.1),
            (1.0, 3.7),
            jacobian_fn=_example_jac,
            det_tol=0.0,
            param_tol=0.0,
            max_iter=2,
        )
        assert unconverged.converged is False
        assert unconverged.iterations == 2
        assert unconverged.source == "bracket"

    def test_find_fold_curve_vertical_horizontal_and_both(self):
        vertical = find_fold_curve(
            (0.5, 2.0),
            (0.0, 9.0),
            jacobian_fn=_example_jac,
            grid_x=10,
            grid_y=25,
            direction="vertical",
        )
        assert len(vertical) == 10
        for sp in vertical:
            x, y = sp.point
            assert sp.slice_axis == "x"
            assert sp.slice_value == pytest.approx(x)
            assert y == pytest.approx(2.0 * x * x, abs=1e-10)
            assert sp.determinant == pytest.approx(0.0, abs=1e-10)

        horizontal = find_fold_curve(
            (0.0, 2.5),
            (0.5, 8.0),
            jacobian_fn=_example_jac,
            grid_x=25,
            grid_y=10,
            direction="horizontal",
        )
        assert len(horizontal) == 10
        for sp in horizontal:
            x, y = sp.point
            assert sp.slice_axis == "y"
            assert sp.slice_value == pytest.approx(y)
            assert y == pytest.approx(2.0 * x * x, abs=1e-10)

        both = find_fold_curve(
            (0.5, 2.0),
            (0.5, 8.0),
            jacobian_fn=_example_jac,
            grid_x=7,
            grid_y=7,
            direction="both",
        )
        axes = {sp.slice_axis for sp in both}
        assert axes == {"x", "y"}
        assert any(sp.source == "grid_sample" for sp in both)

    def test_find_fold_curve_grid_sample_and_local_minimum(self):
        exact = find_fold_curve(
            (0.0, 2.0),
            (0.0, 4.0),
            jacobian_fn=_example_jac,
            grid_x=3,
            grid_y=3,
            direction="vertical",
        )
        assert any(sp.point == (1.0, 2.0) and sp.source == "grid_sample" for sp in exact)

        # Tangent fold: det J = (y - x^2)^2 >= 0 (no sign change)
        tangent = find_fold_curve(
            (1.0, 1.5),
            (0.0, 3.0),
            jacobian_fn=_tangent_fold_jac,
            grid_x=3,
            grid_y=11,
            det_tol=1e-8,
            param_tol=1e-9,
            max_iter=80,
            direction="vertical",
            minima_tol=0.5,
        )
        assert len(tangent) >= 2
        for sp in tangent:
            x, y = sp.point
            assert y == pytest.approx(x * x, abs=1e-3)
            assert sp.source in ("grid_sample", "local_minimum")

        # Refined minimum does not reach det_tol (returns None)
        no_root = find_fold_curve(
            (1.0, 1.2),
            (0.0, 3.0),
            jacobian_fn=lambda x, y: ((1.0, 0.0), (0.0, 0.05 + (y - 1.5) ** 2)),
            grid_x=2,
            grid_y=7,
            det_tol=1e-12,
            param_tol=1e-8,
            max_iter=1,
            direction="vertical",
            minima_tol=0.2,
        )
        assert no_root == ()

        # Asymmetric tangent minimum exercises both golden-section branches and param_tol break
        asymmetric = find_fold_curve(
            (1.0, 1.2),
            (0.0, 3.0),
            jacobian_fn=lambda x, y: ((1.0, 0.0), (0.0, (y - 1.37) ** 2)),
            grid_x=2,
            grid_y=10,
            det_tol=1e-10,
            param_tol=1e-8,
            max_iter=80,
            direction="vertical",
            minima_tol=0.5,
        )
        assert len(asymmetric) == 2
        assert all(sp.source == "local_minimum" for sp in asymmetric)
        assert all(sp.point[1] == pytest.approx(1.37, abs=1e-4) for sp in asymmetric)

        # Exact hit with minima_tol enabled skips adjacent local-minimum refinement
        exact_with_minima = find_fold_curve(
            (1.0, 1.5),
            (0.0, 3.0),
            jacobian_fn=_tangent_fold_jac,
            grid_x=2,
            grid_y=7,
            det_tol=1e-12,
            direction="vertical",
            minima_tol=0.5,
        )
        assert any(sp.point == (1.0, 1.0) and sp.source == "grid_sample" for sp in exact_with_minima)

        # Flat constant det has no strict local minimum
        flat = find_fold_curve(
            (0.0, 1.0),
            (0.0, 1.0),
            jacobian_fn=lambda x, y: ((2.0, 0.0), (0.0, 2.0)),
            grid_x=2,
            grid_y=5,
            det_tol=1e-12,
            direction="vertical",
            minima_tol=10.0,
        )
        assert flat == ()


class TestNewtonLocalInverse:
    def test_invert_local_map_analytic_and_numeric(self):
        target = _example_map(1.5, 1.0)
        res_analytic = invert_local_map(
            _example_map,
            target,
            (1.3, 1.2),
            jacobian_fn=_example_jac,
        )
        assert isinstance(res_analytic, InverseResult)
        assert res_analytic.method == "analytic"
        assert res_analytic.point[0] == pytest.approx(1.5, abs=1e-11)
        assert res_analytic.point[1] == pytest.approx(1.0, abs=1e-11)
        assert res_analytic.residual_norm <= 1e-12
        assert res_analytic.orientation == "preserved"
        assert res_analytic.determinant == pytest.approx(3.5, abs=1e-10)
        assert res_analytic.iterations >= 1

        res_numeric = invert_local_map(
            _example_map,
            target,
            (1.3, 1.2),
            step=1e-6,
        )
        assert res_numeric.method == "central_diff"
        assert res_numeric.point[0] == pytest.approx(1.5, abs=1e-10)
        assert res_numeric.point[1] == pytest.approx(1.0, abs=1e-10)

        flipped_target = _example_map(0.5, 3.0)
        res_flipped = invert_local_map(
            _example_map,
            flipped_target,
            (0.6, 2.7),
            jacobian_fn=_example_jac,
        )
        assert res_flipped.point[0] == pytest.approx(0.5, abs=1e-11)
        assert res_flipped.point[1] == pytest.approx(3.0, abs=1e-11)
        assert res_flipped.orientation == "flipped"
        assert res_flipped.determinant == pytest.approx(-2.5, abs=1e-10)

    def test_invert_local_map_initial_guess_exact_and_step_tol(self):
        target = _example_map(1.5, 1.0)
        exact = invert_local_map(
            _example_map,
            target,
            (1.5, 1.0),
            jacobian_fn=_example_jac,
        )
        assert exact.iterations == 0
        assert exact.last_step_norm == 0.0
        assert exact.residual_norm == 0.0

        via_step = invert_local_map(
            _example_map,
            target,
            (1.5 + 1e-6, 1.0),
            jacobian_fn=_example_jac,
            residual_tol=0.0,
            step_tol=1e-5,
        )
        assert via_step.iterations == 1
        assert via_step.last_step_norm <= 1e-5

    def test_invert_local_map_errors(self):
        with pytest.raises(ValueError, match="map_fn must be callable"):
            invert_local_map(123, (0.0, 0.0), (1.0, 1.0))  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="jacobian_fn must be callable"):
            invert_local_map(_example_map, (0.0, 0.0), (1.0, 1.0), jacobian_fn=123)  # type: ignore[arg-type]

        with pytest.raises(ValueError, match="singular Jacobian"):
            invert_local_map(
                _example_map,
                (1.0, 1.0),
                (1.0, 2.0),
                jacobian_fn=_example_jac,
            )

        with pytest.raises(ValueError, match="did not converge"):
            invert_local_map(
                _example_map,
                _example_map(1.5, 1.0),
                (2.5, 0.2),
                jacobian_fn=_example_jac,
                residual_tol=0.0,
                step_tol=0.0,
                max_iter=1,
            )


class TestGridAndCurveDeformation:
    def test_deform_grid_matches_parabola_and_line_equations(self):
        grid = deform_grid(
            _example_map,
            (1.0, 2.0),
            (1.0, 2.0),
            jacobian_fn=_example_jac,
            num_x=5,
            num_y=5,
            samples_per_line=17,
        )
        assert isinstance(grid, GridDeformation)
        assert grid.x_bounds == (1.0, 2.0)
        assert grid.y_bounds == (1.0, 2.0)
        assert len(grid.constant_x_lines) == 5
        assert len(grid.constant_y_lines) == 5
        assert len(grid.grid_points) == 5
        assert all(len(row) == 5 for row in grid.grid_points)

        # Constant x lines map to straight lines v = x * (u - x^2)
        for line in grid.constant_x_lines:
            assert isinstance(line, CurveDeformation)
            assert line.axis == "x"
            x = line.fixed_value
            assert len(line.samples) == 17
            for sp in line.samples:
                assert isinstance(sp, SamplePoint)
                u, v = sp.image
                assert v == pytest.approx(x * (u - x * x), abs=1e-12)
                assert sp.jacobian.point == sp.point

        # Constant y lines map to parabolas u = v^2 / y^2 + y
        for line in grid.constant_y_lines:
            line_y = line.fixed_value
            assert line.axis == "y"
            assert len(line.samples) == 17
            for sp in line.samples:
                u, v = sp.image
                assert u == pytest.approx((v * v) / (line_y * line_y) + line_y, abs=1e-12)

        top_left = grid.grid_points[-1][0]
        assert top_left.point == (1.0, 2.0)
        assert top_left.jacobian.orientation == "singular"
        assert top_left.jacobian.parallelogram.is_collinear is True

        bottom_left = grid.grid_points[0][0]
        assert bottom_left.point == (1.0, 1.0)
        assert bottom_left.jacobian.determinant == pytest.approx(1.0)
        assert bottom_left.jacobian.orientation == "preserved"

    def test_sample_curve_validation_and_deform_grid_validation(self):
        with pytest.raises(ValueError, match="map_fn must be callable"):
            sample_curve(123, [(1.0, 1.0)])  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="non-empty sequence"):
            sample_curve(_example_map, [])
        with pytest.raises(ValueError, match="non-empty sequence"):
            sample_curve(_example_map, "xy")  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="jacobian_fn must be callable"):
            sample_curve(_example_map, [(1.0, 1.0)], jacobian_fn=123)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="map_fn must be callable"):
            deform_grid(123, (0.0, 1.0), (0.0, 1.0))  # type: ignore[arg-type]
