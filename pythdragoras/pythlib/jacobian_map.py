"""General-purpose 2D smooth map Jacobian utilities (stdlib-only).

Provides analytic and central finite-difference 2x2 Jacobian evaluation,
determinant and orientation classification, local tangent parallelogram
geometry and collinearity checks, singular point and fold curve location,
2D Newton local inversion, and grid/curve deformation sampling.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable, Literal, Sequence

__all__ = [
    "CurveDeformation",
    "GridDeformation",
    "InverseResult",
    "JacobianAnalysis",
    "JacobianFn",
    "Map2D",
    "Matrix2x2",
    "Orientation",
    "ParallelogramGeometry",
    "Point2D",
    "SamplePoint",
    "SingularPoint",
    "analyze_jacobian",
    "area_scale_factor",
    "bisect_singular_point",
    "classify_orientation",
    "deform_grid",
    "evaluate_jacobian",
    "find_fold_curve",
    "invert_local_map",
    "is_collinear",
    "jacobian_central_diff",
    "jacobian_columns",
    "jacobian_determinant",
    "parallelogram_geometry",
    "sample_curve",
]

Point2D = tuple[float, float]
Matrix2x2 = tuple[tuple[float, float], tuple[float, float]]
Orientation = Literal["preserved", "singular", "flipped"]
Map2D = Callable[[float, float], Sequence[float]]
JacobianFn = Callable[[float, float], Sequence[Sequence[float]]]

_GOLDEN_RATIO_INV = (math.sqrt(5.0) - 1.0) / 2.0


@dataclass(frozen=True, slots=True)
class ParallelogramGeometry:
    """Geometry of the local parallelogram spanned by Jacobian columns."""

    e_x: Point2D
    e_y: Point2D
    norm_x: float
    norm_y: float
    signed_area: float
    unsigned_area: float
    sin_angle: float
    cos_angle: float
    angle_rad: float | None
    is_collinear: bool
    has_zero_vector: bool


@dataclass(frozen=True, slots=True)
class JacobianAnalysis:
    """Summary of the local Jacobian of a 2D map at a single point."""

    point: Point2D
    matrix: Matrix2x2
    determinant: float
    area_scale: float
    orientation: Orientation
    parallelogram: ParallelogramGeometry
    method: Literal["analytic", "central_diff"]


@dataclass(frozen=True, slots=True)
class SingularPoint:
    """Located singular point where det J(x, y) vanishes."""

    point: Point2D
    determinant: float
    t: float
    iterations: int
    converged: bool
    source: Literal["endpoint", "bracket", "grid_sample", "local_minimum"]
    slice_axis: Literal["segment", "x", "y"]
    slice_value: float | None


@dataclass(frozen=True, slots=True)
class InverseResult:
    """Result of local 2D map inversion via Newton's method."""

    point: Point2D
    image: Point2D
    residual: Point2D
    residual_norm: float
    last_step_norm: float
    iterations: int
    determinant: float
    orientation: Orientation
    method: Literal["analytic", "central_diff"]


@dataclass(frozen=True, slots=True)
class SamplePoint:
    """Domain point paired with its image and local Jacobian analysis."""

    point: Point2D
    image: Point2D
    jacobian: JacobianAnalysis


@dataclass(frozen=True, slots=True)
class CurveDeformation:
    """Sampled image of a constant-x or constant-y coordinate line."""

    axis: Literal["x", "y"]
    fixed_value: float
    samples: tuple[SamplePoint, ...]


@dataclass(frozen=True, slots=True)
class GridDeformation:
    """Sampled deformation of a rectangular grid over [x_min, x_max] x [y_min, y_max]."""

    x_bounds: tuple[float, float]
    y_bounds: tuple[float, float]
    x_values: tuple[float, ...]
    y_values: tuple[float, ...]
    constant_x_lines: tuple[CurveDeformation, ...]
    constant_y_lines: tuple[CurveDeformation, ...]
    grid_points: tuple[tuple[SamplePoint, ...], ...]


def _validate_scalar(
    value: object,
    name: str,
    *,
    positive: bool = False,
    nonnegative: bool = False,
) -> float:
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite real number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} is out of floating-point range") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite real number")
    if positive and result <= 0.0:
        raise ValueError(f"{name} must be positive")
    if nonnegative and result < 0.0:
        raise ValueError(f"{name} must be nonnegative")
    return result


def _validate_int(value: object, name: str, *, minimum: int = 1) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _validate_point(point: object, name: str) -> Point2D:
    if not isinstance(point, (tuple, list)) or len(point) != 2:
        raise ValueError(f"{name} must be a 2-element tuple or list")
    return (
        _validate_scalar(point[0], f"{name}[0]"),
        _validate_scalar(point[1], f"{name}[1]"),
    )


def _validate_matrix(matrix: object, name: str = "jacobian") -> Matrix2x2:
    if not isinstance(matrix, (tuple, list)) or len(matrix) != 2:
        raise ValueError(f"{name} must be a 2x2 nested tuple or list")
    row0 = _validate_point(matrix[0], f"{name}[0]")
    row1 = _validate_point(matrix[1], f"{name}[1]")
    return (row0, row1)


def _validate_bounds(bounds: object, name: str) -> tuple[float, float]:
    lo, hi = _validate_point(bounds, name)
    if lo >= hi:
        raise ValueError(f"{name} must satisfy lo < hi")
    return (lo, hi)


def _validate_map_sources(
    map_fn: Map2D | None,
    jacobian_fn: JacobianFn | None,
) -> None:
    if map_fn is None and jacobian_fn is None:
        raise ValueError("either map_fn or jacobian_fn must be provided")
    if map_fn is not None and not callable(map_fn):
        raise ValueError("map_fn must be callable")
    if jacobian_fn is not None and not callable(jacobian_fn):
        raise ValueError("jacobian_fn must be callable")


def _eval_map(map_fn: Map2D, x: float, y: float) -> Point2D:
    return _validate_point(map_fn(x, y), "map_fn(x, y)")


def _linspace(lo: float, hi: float, count: int) -> tuple[float, ...]:
    span = hi - lo
    denom = count - 1
    return tuple(lo + span * (i / denom) for i in range(count))


def _resolve_jacobian(
    x: float,
    y: float,
    *,
    map_fn: Map2D | None,
    jacobian_fn: JacobianFn | None,
    step: float,
) -> tuple[Matrix2x2, Literal["analytic", "central_diff"]]:
    _validate_map_sources(map_fn, jacobian_fn)
    if jacobian_fn is not None:
        return _validate_matrix(jacobian_fn(x, y), "jacobian_fn(x, y)"), "analytic"
    assert map_fn is not None
    return jacobian_central_diff(map_fn, x, y, step=step), "central_diff"


def jacobian_central_diff(
    map_fn: Map2D,
    x: float,
    y: float,
    *,
    step: float = 1e-6,
) -> Matrix2x2:
    """Estimate the 2x2 Jacobian of map_fn at (x, y) via central differences."""
    if not callable(map_fn):
        raise ValueError("map_fn must be callable")
    xv = _validate_scalar(x, "x")
    yv = _validate_scalar(y, "y")
    h = _validate_scalar(step, "step", positive=True)

    xp = _validate_scalar(xv + h, "x + step")
    xm = _validate_scalar(xv - h, "x - step")
    dx = xp - xm
    if not math.isfinite(dx) or dx <= 0.0:
        raise ValueError("step is too small to resolve x at this magnitude")

    yp = _validate_scalar(yv + h, "y + step")
    ym = _validate_scalar(yv - h, "y - step")
    dy = yp - ym
    if not math.isfinite(dy) or dy <= 0.0:
        raise ValueError("step is too small to resolve y at this magnitude")

    u_xp, v_xp = _eval_map(map_fn, xp, yv)
    u_xm, v_xm = _eval_map(map_fn, xm, yv)
    u_yp, v_yp = _eval_map(map_fn, xv, yp)
    u_ym, v_ym = _eval_map(map_fn, xv, ym)

    du_dx = _validate_scalar((u_xp - u_xm) / dx, "du/dx")
    dv_dx = _validate_scalar((v_xp - v_xm) / dx, "dv/dx")
    du_dy = _validate_scalar((u_yp - u_ym) / dy, "du/dy")
    dv_dy = _validate_scalar((v_yp - v_ym) / dy, "dv/dy")
    return ((du_dx, du_dy), (dv_dx, dv_dy))


def evaluate_jacobian(
    x: float,
    y: float,
    *,
    map_fn: Map2D | None = None,
    jacobian_fn: JacobianFn | None = None,
    step: float = 1e-6,
) -> Matrix2x2:
    """Evaluate the 2x2 Jacobian analytically or with central finite differences."""
    xv = _validate_scalar(x, "x")
    yv = _validate_scalar(y, "y")
    matrix, _ = _resolve_jacobian(
        xv,
        yv,
        map_fn=map_fn,
        jacobian_fn=jacobian_fn,
        step=step,
    )
    return matrix


def jacobian_determinant(matrix: Matrix2x2 | Sequence[Sequence[float]]) -> float:
    """Return det J = (du/dx)(dv/dy) - (du/dy)(dv/dx) for a 2x2 Jacobian matrix."""
    (a, b), (c, d) = _validate_matrix(matrix)
    return _validate_scalar(a * d - b * c, "determinant")


def area_scale_factor(matrix: Matrix2x2 | Sequence[Sequence[float]]) -> float:
    """Return the local unsigned area scaling factor |det J|."""
    return abs(jacobian_determinant(matrix))


def classify_orientation(det: float, *, tol: float = 1e-12) -> Orientation:
    """Classify local orientation from det J into preserved, singular, or flipped."""
    value = _validate_scalar(det, "det")
    tolerance = _validate_scalar(tol, "tol", nonnegative=True)
    if value > tolerance:
        return "preserved"
    if value < -tolerance:
        return "flipped"
    return "singular"


def jacobian_columns(
    matrix: Matrix2x2 | Sequence[Sequence[float]],
) -> tuple[Point2D, Point2D]:
    """Return the local tangent vectors (e_x, e_y) forming the Jacobian columns."""
    (a, b), (c, d) = _validate_matrix(matrix)
    return ((a, c), (b, d))


def _vector_pair_geometry(
    e_x: Point2D,
    e_y: Point2D,
    tolerance: float,
) -> ParallelogramGeometry:
    norm_x = _validate_scalar(math.hypot(e_x[0], e_x[1]), "norm_x")
    norm_y = _validate_scalar(math.hypot(e_y[0], e_y[1]), "norm_y")
    signed_area = _validate_scalar(e_x[0] * e_y[1] - e_x[1] * e_y[0], "signed_area")
    unsigned_area = abs(signed_area)

    if norm_x <= tolerance or norm_y <= tolerance:
        return ParallelogramGeometry(
            e_x=e_x,
            e_y=e_y,
            norm_x=norm_x,
            norm_y=norm_y,
            signed_area=signed_area,
            unsigned_area=unsigned_area,
            sin_angle=0.0,
            cos_angle=0.0,
            angle_rad=None,
            is_collinear=True,
            has_zero_vector=True,
        )

    ux, uy = e_x[0] / norm_x, e_x[1] / norm_x
    vx, vy = e_y[0] / norm_y, e_y[1] / norm_y
    raw_sin = abs(ux * vy - uy * vx)
    sin_angle = min(1.0, raw_sin)
    raw_cos = ux * vx + uy * vy
    cos_angle = max(-1.0, min(1.0, raw_cos))
    angle_rad = math.acos(cos_angle)
    return ParallelogramGeometry(
        e_x=e_x,
        e_y=e_y,
        norm_x=norm_x,
        norm_y=norm_y,
        signed_area=signed_area,
        unsigned_area=unsigned_area,
        sin_angle=sin_angle,
        cos_angle=cos_angle,
        angle_rad=angle_rad,
        is_collinear=sin_angle <= tolerance,
        has_zero_vector=False,
    )


def is_collinear(
    e_x: Sequence[float],
    e_y: Sequence[float],
    *,
    tol: float = 1e-12,
) -> bool:
    """Return True if two 2D vectors are zero-length or collinear within tol."""
    vx = _validate_point(e_x, "e_x")
    vy = _validate_point(e_y, "e_y")
    tolerance = _validate_scalar(tol, "tol", nonnegative=True)
    return _vector_pair_geometry(vx, vy, tolerance).is_collinear


def parallelogram_geometry(
    matrix: Matrix2x2 | Sequence[Sequence[float]],
    *,
    tol: float = 1e-12,
) -> ParallelogramGeometry:
    """Compute column tangent vectors, areas, angle, and degeneracy of a 2x2 Jacobian."""
    tolerance = _validate_scalar(tol, "tol", nonnegative=True)
    e_x, e_y = jacobian_columns(matrix)
    return _vector_pair_geometry(e_x, e_y, tolerance)


def analyze_jacobian(
    x: float,
    y: float,
    *,
    map_fn: Map2D | None = None,
    jacobian_fn: JacobianFn | None = None,
    step: float = 1e-6,
    tol: float = 1e-12,
) -> JacobianAnalysis:
    """Evaluate and summarize the 2D Jacobian, area scale, orientation, and tangent cell."""
    xv = _validate_scalar(x, "x")
    yv = _validate_scalar(y, "y")
    tolerance = _validate_scalar(tol, "tol", nonnegative=True)
    matrix, method = _resolve_jacobian(
        xv,
        yv,
        map_fn=map_fn,
        jacobian_fn=jacobian_fn,
        step=step,
    )
    det = jacobian_determinant(matrix)
    orientation = classify_orientation(det, tol=tolerance)
    geom = parallelogram_geometry(matrix, tol=tolerance)
    return JacobianAnalysis(
        point=(xv, yv),
        matrix=matrix,
        determinant=det,
        area_scale=abs(det),
        orientation=orientation,
        parallelogram=geom,
        method=method,
    )


def _point_on_segment(start: Point2D, end: Point2D, t: float) -> Point2D:
    return (
        start[0] + t * (end[0] - start[0]),
        start[1] + t * (end[1] - start[1]),
    )


def _det_at(
    point: Point2D,
    *,
    map_fn: Map2D | None,
    jacobian_fn: JacobianFn | None,
    step: float,
) -> float:
    matrix, _ = _resolve_jacobian(
        point[0],
        point[1],
        map_fn=map_fn,
        jacobian_fn=jacobian_fn,
        step=step,
    )
    return jacobian_determinant(matrix)


def _bisect_bracket(
    start: Point2D,
    end: Point2D,
    t_lo: float,
    t_hi: float,
    d_lo: float,
    *,
    map_fn: Map2D | None,
    jacobian_fn: JacobianFn | None,
    step: float,
    det_tol: float,
    param_tol: float,
    max_iter: int,
    slice_axis: Literal["segment", "x", "y"],
    slice_value: float | None,
) -> SingularPoint:
    lo, hi = t_lo, t_hi
    sign_lo = d_lo > 0.0
    mid = lo
    pt = start
    d_mid = d_lo

    for iteration in range(1, max_iter + 1):
        mid = 0.5 * (lo + hi)
        pt = _point_on_segment(start, end, mid)
        d_mid = _det_at(pt, map_fn=map_fn, jacobian_fn=jacobian_fn, step=step)
        if abs(d_mid) <= det_tol or (hi - lo) <= param_tol:
            return SingularPoint(
                point=pt,
                determinant=d_mid,
                t=mid,
                iterations=iteration,
                converged=True,
                source="bracket",
                slice_axis=slice_axis,
                slice_value=slice_value,
            )
        if (d_mid > 0.0) == sign_lo:
            lo = mid
        else:
            hi = mid

    return SingularPoint(
        point=pt,
        determinant=d_mid,
        t=mid,
        iterations=max_iter,
        converged=False,
        source="bracket",
        slice_axis=slice_axis,
        slice_value=slice_value,
    )


def bisect_singular_point(
    start: Sequence[float],
    end: Sequence[float],
    *,
    map_fn: Map2D | None = None,
    jacobian_fn: JacobianFn | None = None,
    step: float = 1e-6,
    det_tol: float = 1e-12,
    param_tol: float = 1e-12,
    max_iter: int = 100,
) -> SingularPoint:
    """Locate a singular point where det J = 0 along the segment [start, end]."""
    p0 = _validate_point(start, "start")
    p1 = _validate_point(end, "end")
    _validate_map_sources(map_fn, jacobian_fn)
    d_tol = _validate_scalar(det_tol, "det_tol", nonnegative=True)
    p_tol = _validate_scalar(param_tol, "param_tol", nonnegative=True)
    limit = _validate_int(max_iter, "max_iter", minimum=1)

    d0 = _det_at(p0, map_fn=map_fn, jacobian_fn=jacobian_fn, step=step)
    if abs(d0) <= d_tol:
        return SingularPoint(
            point=p0,
            determinant=d0,
            t=0.0,
            iterations=0,
            converged=True,
            source="endpoint",
            slice_axis="segment",
            slice_value=None,
        )

    d1 = _det_at(p1, map_fn=map_fn, jacobian_fn=jacobian_fn, step=step)
    if abs(d1) <= d_tol:
        return SingularPoint(
            point=p1,
            determinant=d1,
            t=1.0,
            iterations=0,
            converged=True,
            source="endpoint",
            slice_axis="segment",
            slice_value=None,
        )

    if (d0 > 0.0) == (d1 > 0.0):
        raise ValueError("segment endpoints do not bracket a sign change in det J")

    return _bisect_bracket(
        p0,
        p1,
        0.0,
        1.0,
        d0,
        map_fn=map_fn,
        jacobian_fn=jacobian_fn,
        step=step,
        det_tol=d_tol,
        param_tol=p_tol,
        max_iter=limit,
        slice_axis="segment",
        slice_value=None,
    )


def _refine_abs_det_minimum(
    start: Point2D,
    end: Point2D,
    t_lo: float,
    t_hi: float,
    *,
    map_fn: Map2D | None,
    jacobian_fn: JacobianFn | None,
    step: float,
    det_tol: float,
    param_tol: float,
    max_iter: int,
    slice_axis: Literal["x", "y"],
    slice_value: float,
) -> SingularPoint | None:
    a, b = t_lo, t_hi
    c = b - _GOLDEN_RATIO_INV * (b - a)
    d = a + _GOLDEN_RATIO_INV * (b - a)
    fc = abs(_det_at(_point_on_segment(start, end, c), map_fn=map_fn, jacobian_fn=jacobian_fn, step=step))
    fd = abs(_det_at(_point_on_segment(start, end, d), map_fn=map_fn, jacobian_fn=jacobian_fn, step=step))

    iterations = 0
    for iteration in range(1, max_iter + 1):
        iterations = iteration
        if (b - a) <= param_tol:
            break
        if fc <= fd:
            b, d, fd = d, c, fc
            c = b - _GOLDEN_RATIO_INV * (b - a)
            fc = abs(_det_at(_point_on_segment(start, end, c), map_fn=map_fn, jacobian_fn=jacobian_fn, step=step))
        else:
            a, c, fc = c, d, fd
            d = a + _GOLDEN_RATIO_INV * (b - a)
            fd = abs(_det_at(_point_on_segment(start, end, d), map_fn=map_fn, jacobian_fn=jacobian_fn, step=step))

    best_t = 0.5 * (a + b)
    best_pt = _point_on_segment(start, end, best_t)
    best_det = _det_at(best_pt, map_fn=map_fn, jacobian_fn=jacobian_fn, step=step)
    if abs(best_det) <= det_tol:
        return SingularPoint(
            point=best_pt,
            determinant=best_det,
            t=best_t,
            iterations=iterations,
            converged=True,
            source="local_minimum",
            slice_axis=slice_axis,
            slice_value=slice_value,
        )
    return None


def _scan_slice(
    start: Point2D,
    end: Point2D,
    samples: int,
    *,
    map_fn: Map2D | None,
    jacobian_fn: JacobianFn | None,
    step: float,
    det_tol: float,
    param_tol: float,
    max_iter: int,
    minima_tol: float | None,
    slice_axis: Literal["x", "y"],
    slice_value: float,
) -> list[SingularPoint]:
    ts = _linspace(0.0, 1.0, samples)
    dets = [
        _det_at(_point_on_segment(start, end, t), map_fn=map_fn, jacobian_fn=jacobian_fn, step=step)
        for t in ts
    ]
    found: list[SingularPoint] = []
    near_zero = [abs(d) <= det_tol for d in dets]

    for i, (t_val, d_val) in enumerate(zip(ts, dets)):
        if near_zero[i]:
            found.append(
                SingularPoint(
                    point=_point_on_segment(start, end, t_val),
                    determinant=d_val,
                    t=t_val,
                    iterations=0,
                    converged=True,
                    source="grid_sample",
                    slice_axis=slice_axis,
                    slice_value=slice_value,
                )
            )
            continue
        if i > 0 and not near_zero[i - 1] and (dets[i - 1] > 0.0) != (d_val > 0.0):
            found.append(
                _bisect_bracket(
                    start,
                    end,
                    ts[i - 1],
                    t_val,
                    dets[i - 1],
                    map_fn=map_fn,
                    jacobian_fn=jacobian_fn,
                    step=step,
                    det_tol=det_tol,
                    param_tol=param_tol,
                    max_iter=max_iter,
                    slice_axis=slice_axis,
                    slice_value=slice_value,
                )
            )

    if minima_tol is not None:
        for i in range(1, len(ts) - 1):
            if near_zero[i] or near_zero[i - 1] or near_zero[i + 1]:
                continue
            cur = abs(dets[i])
            left = abs(dets[i - 1])
            right = abs(dets[i + 1])
            if cur <= minima_tol and cur <= left and cur <= right and (cur < left or cur < right):
                candidate = _refine_abs_det_minimum(
                    start,
                    end,
                    ts[i - 1],
                    ts[i + 1],
                    map_fn=map_fn,
                    jacobian_fn=jacobian_fn,
                    step=step,
                    det_tol=det_tol,
                    param_tol=param_tol,
                    max_iter=max_iter,
                    slice_axis=slice_axis,
                    slice_value=slice_value,
                )
                if candidate is not None:
                    found.append(candidate)

    found.sort(key=lambda sp: sp.t)
    return found


def find_fold_curve(
    x_bounds: Sequence[float],
    y_bounds: Sequence[float],
    *,
    map_fn: Map2D | None = None,
    jacobian_fn: JacobianFn | None = None,
    step: float = 1e-6,
    grid_x: int = 40,
    grid_y: int = 40,
    det_tol: float = 1e-12,
    param_tol: float = 1e-12,
    max_iter: int = 100,
    direction: Literal["vertical", "horizontal", "both"] = "vertical",
    minima_tol: float | None = None,
) -> tuple[SingularPoint, ...]:
    """Scan vertical and/or horizontal slices over a domain to locate det J = 0 points."""
    x_lo, x_hi = _validate_bounds(x_bounds, "x_bounds")
    y_lo, y_hi = _validate_bounds(y_bounds, "y_bounds")
    _validate_map_sources(map_fn, jacobian_fn)
    nx = _validate_int(grid_x, "grid_x", minimum=2)
    ny = _validate_int(grid_y, "grid_y", minimum=2)
    d_tol = _validate_scalar(det_tol, "det_tol", nonnegative=True)
    p_tol = _validate_scalar(param_tol, "param_tol", nonnegative=True)
    limit = _validate_int(max_iter, "max_iter", minimum=1)
    if direction not in ("vertical", "horizontal", "both"):
        raise ValueError("direction must be 'vertical', 'horizontal', or 'both'")
    m_tol: float | None = None
    if minima_tol is not None:
        m_tol = _validate_scalar(minima_tol, "minima_tol", nonnegative=True)
        if m_tol < d_tol:
            raise ValueError("minima_tol must be >= det_tol")

    results: list[SingularPoint] = []
    if direction in ("vertical", "both"):
        for x_val in _linspace(x_lo, x_hi, nx):
            results.extend(
                _scan_slice(
                    (x_val, y_lo),
                    (x_val, y_hi),
                    ny,
                    map_fn=map_fn,
                    jacobian_fn=jacobian_fn,
                    step=step,
                    det_tol=d_tol,
                    param_tol=p_tol,
                    max_iter=limit,
                    minima_tol=m_tol,
                    slice_axis="x",
                    slice_value=x_val,
                )
            )
    if direction in ("horizontal", "both"):
        for y_val in _linspace(y_lo, y_hi, ny):
            results.extend(
                _scan_slice(
                    (x_lo, y_val),
                    (x_hi, y_val),
                    nx,
                    map_fn=map_fn,
                    jacobian_fn=jacobian_fn,
                    step=step,
                    det_tol=d_tol,
                    param_tol=p_tol,
                    max_iter=limit,
                    minima_tol=m_tol,
                    slice_axis="y",
                    slice_value=y_val,
                )
            )
    return tuple(results)


def invert_local_map(
    map_fn: Map2D,
    target: Sequence[float],
    initial_guess: Sequence[float],
    *,
    jacobian_fn: JacobianFn | None = None,
    step: float = 1e-6,
    det_tol: float = 1e-12,
    residual_tol: float = 1e-12,
    step_tol: float = 1e-12,
    max_iter: int = 50,
) -> InverseResult:
    """Invert a smooth 2D map locally via Newton's method where det J != 0."""
    if not callable(map_fn):
        raise ValueError("map_fn must be callable")
    if jacobian_fn is not None and not callable(jacobian_fn):
        raise ValueError("jacobian_fn must be callable")
    tu, tv = _validate_point(target, "target")
    x, y = _validate_point(initial_guess, "initial_guess")
    d_tol = _validate_scalar(det_tol, "det_tol", nonnegative=True)
    r_tol = _validate_scalar(residual_tol, "residual_tol", nonnegative=True)
    s_tol = _validate_scalar(step_tol, "step_tol", nonnegative=True)
    limit = _validate_int(max_iter, "max_iter", minimum=1)

    u, v = _eval_map(map_fn, x, y)
    ru, rv = u - tu, v - tv
    res_norm = math.hypot(ru, rv)
    if res_norm <= r_tol:
        matrix, method = _resolve_jacobian(
            x, y, map_fn=map_fn, jacobian_fn=jacobian_fn, step=step
        )
        det = jacobian_determinant(matrix)
        return InverseResult(
            point=(x, y),
            image=(u, v),
            residual=(ru, rv),
            residual_norm=res_norm,
            last_step_norm=0.0,
            iterations=0,
            determinant=det,
            orientation=classify_orientation(det, tol=d_tol),
            method=method,
        )

    for iteration in range(1, limit + 1):
        matrix, method = _resolve_jacobian(
            x, y, map_fn=map_fn, jacobian_fn=jacobian_fn, step=step
        )
        (a, b), (c, d) = matrix
        det = jacobian_determinant(matrix)
        if abs(det) <= d_tol:
            raise ValueError(
                f"singular Jacobian at ({x}, {y}) with det={det}"
            )
        dx = _validate_scalar((d * ru - b * rv) / det, "newton step dx")
        dy = _validate_scalar((-c * ru + a * rv) / det, "newton step dy")
        step_norm = math.hypot(dx, dy)

        x = _validate_scalar(x - dx, "iterate x")
        y = _validate_scalar(y - dy, "iterate y")
        u, v = _eval_map(map_fn, x, y)
        ru, rv = u - tu, v - tv
        res_norm = math.hypot(ru, rv)

        if res_norm <= r_tol or step_norm <= s_tol:
            final_matrix, final_method = _resolve_jacobian(
                x, y, map_fn=map_fn, jacobian_fn=jacobian_fn, step=step
            )
            final_det = jacobian_determinant(final_matrix)
            return InverseResult(
                point=(x, y),
                image=(u, v),
                residual=(ru, rv),
                residual_norm=res_norm,
                last_step_norm=step_norm,
                iterations=iteration,
                determinant=final_det,
                orientation=classify_orientation(final_det, tol=d_tol),
                method=final_method,
            )

    raise ValueError(
        f"Newton inverse did not converge in {limit} iterations (residual={res_norm})"
    )


def sample_curve(
    map_fn: Map2D,
    points: Sequence[Sequence[float]],
    *,
    jacobian_fn: JacobianFn | None = None,
    step: float = 1e-6,
    tol: float = 1e-12,
) -> tuple[SamplePoint, ...]:
    """Evaluate map_fn and local Jacobian analysis along a sequence of 2D points."""
    if not callable(map_fn):
        raise ValueError("map_fn must be callable")
    if isinstance(points, (str, bytes)) or not isinstance(points, Sequence) or len(points) == 0:
        raise ValueError("points must be a non-empty sequence of 2D points")
    if jacobian_fn is not None and not callable(jacobian_fn):
        raise ValueError("jacobian_fn must be callable")
    tolerance = _validate_scalar(tol, "tol", nonnegative=True)

    sampled: list[SamplePoint] = []
    for index, raw_point in enumerate(points):
        xv, yv = _validate_point(raw_point, f"points[{index}]")
        image = _eval_map(map_fn, xv, yv)
        analysis = analyze_jacobian(
            xv,
            yv,
            map_fn=map_fn,
            jacobian_fn=jacobian_fn,
            step=step,
            tol=tolerance,
        )
        sampled.append(SamplePoint(point=(xv, yv), image=image, jacobian=analysis))
    return tuple(sampled)


def deform_grid(
    map_fn: Map2D,
    x_bounds: Sequence[float],
    y_bounds: Sequence[float],
    *,
    jacobian_fn: JacobianFn | None = None,
    step: float = 1e-6,
    num_x: int = 5,
    num_y: int = 5,
    samples_per_line: int = 21,
    tol: float = 1e-12,
) -> GridDeformation:
    """Sample constant-x lines, constant-y lines, and grid intersections under map_fn."""
    if not callable(map_fn):
        raise ValueError("map_fn must be callable")
    x_lo, x_hi = _validate_bounds(x_bounds, "x_bounds")
    y_lo, y_hi = _validate_bounds(y_bounds, "y_bounds")
    nx = _validate_int(num_x, "num_x", minimum=2)
    ny = _validate_int(num_y, "num_y", minimum=2)
    ns = _validate_int(samples_per_line, "samples_per_line", minimum=2)

    x_values = _linspace(x_lo, x_hi, nx)
    y_values = _linspace(y_lo, y_hi, ny)
    x_dense = _linspace(x_lo, x_hi, ns)
    y_dense = _linspace(y_lo, y_hi, ns)

    constant_x_lines = tuple(
        CurveDeformation(
            axis="x",
            fixed_value=xv,
            samples=sample_curve(
                map_fn,
                [(xv, yv) for yv in y_dense],
                jacobian_fn=jacobian_fn,
                step=step,
                tol=tol,
            ),
        )
        for xv in x_values
    )
    constant_y_lines = tuple(
        CurveDeformation(
            axis="y",
            fixed_value=yv,
            samples=sample_curve(
                map_fn,
                [(xv, yv) for xv in x_dense],
                jacobian_fn=jacobian_fn,
                step=step,
                tol=tol,
            ),
        )
        for yv in y_values
    )
    grid_points = tuple(
        sample_curve(
            map_fn,
            [(xv, yv) for xv in x_values],
            jacobian_fn=jacobian_fn,
            step=step,
            tol=tol,
        )
        for yv in y_values
    )
    return GridDeformation(
        x_bounds=(x_lo, x_hi),
        y_bounds=(y_lo, y_hi),
        x_values=x_values,
        y_values=y_values,
        constant_x_lines=constant_x_lines,
        constant_y_lines=constant_y_lines,
        grid_points=grid_points,
    )
