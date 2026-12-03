"""Orthonormal coordinate frames; the existing SVD remains in pythdragoras."""
import math

from pythdragoras import svd


def _coordinate_scalar(value):
    if type(value) not in (int, float):
        raise ValueError("coordinate must be a finite number")
    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError("coordinate out of range") from error
    if not math.isfinite(value):
        raise ValueError("coordinate must be finite")
    return value


def _coordinate_rows(rows, width=None):
    result = []
    for row in rows:
        if len(result) >= 100_000:
            raise ValueError("at most 100000 coordinate rows")
        if not isinstance(row, (tuple, list)):
            raise ValueError("expected coordinate row")
        if width is None:
            width = len(row)
        if not 1 <= width <= 3 or len(row) != width:
            raise ValueError("coordinate row width mismatch")
        result.append([_coordinate_scalar(v) for v in row])
    if not result:
        raise ValueError("at least one coordinate row required")
    return result


def restore_coordinate_frame(origin, basis, coefficients, *, step):
    """Restore approximate world coordinates from an explicit orthonormal frame.

    Basis rows are unit vectors in world axes. Coefficients are integer grid
    indices; step is in the caller's coordinate unit. No molecular semantics.
    """
    if not isinstance(origin, (tuple, list)) or len(origin) not in (2, 3):
        raise ValueError("origin must have two or three coordinates")
    origin = [_coordinate_scalar(v) for v in origin]
    dims = len(origin)
    vectors = _coordinate_rows(basis, dims)
    if len(vectors) > dims:
        raise ValueError("too many basis vectors")
    for i, u in enumerate(vectors):
        for j, v in enumerate(vectors):
            product = math.fsum(a * b for a, b in zip(u, v))
            if not math.isclose(product, float(i == j), rel_tol=0., abs_tol=1e-10):
                raise ValueError("basis must be orthonormal")
    step = _coordinate_scalar(step)
    if step <= 0:
        raise ValueError("step must be positive")
    points = []
    for row in coefficients:
        if (not isinstance(row, (tuple, list)) or len(row) != len(vectors)
                or any(type(v) is not int or abs(v) > 2**53 for v in row)):
            raise ValueError("expected exactly representable integer grid indices")
        if len(points) >= 100_000:
            raise ValueError("at most 100000 coordinate rows")
        try:
            point = [math.fsum([origin[j]] + [step * q * u[j]
                                for q, u in zip(row, vectors)]) for j in range(dims)]
        except (OverflowError, ValueError) as error:
            raise ValueError("restored coordinate out of range") from error
        points.append([_coordinate_scalar(v) for v in point])
    if not points:
        raise ValueError("at least one coordinate row required")
    return points


def approximate_coordinates(points, *, step, basis="identity", rank=None, origin=None):
    """Return a quantized 2D/3D frame and measured reconstruction error.

    Default: identity matrix and zero origin. Optionally choose centered SVD
    axes (using the existing solver) and an explicit reduced rank. All grid
    indices round to nearest, ties to even. This is deliberately lossy:
    the caller must retain authoritative coordinates separately.
    """
    points = _coordinate_rows(points)
    dims = len(points[0])
    if dims not in (2, 3) or basis not in ("identity", "svd"):
        raise ValueError("expected 2D/3D coordinates and identity or svd basis")
    rank = dims if rank is None else rank
    if type(rank) is not int or not 1 <= rank <= dims:
        raise ValueError("invalid coordinate rank")
    step = _coordinate_scalar(step)
    if step <= 0:
        raise ValueError("step must be positive")
    if origin is None:
        origin = ([0.] * dims if basis == "identity" else
                  [math.fsum(row[j] / len(points) for row in points) for j in range(dims)])
    elif not isinstance(origin, (tuple, list)) or len(origin) != dims:
        raise ValueError("origin dimension mismatch")
    origin = [_coordinate_scalar(v) for v in origin]
    centered = [[_coordinate_scalar(v - o) for v, o in zip(row, origin)] for row in points]
    identity = [[float(i == j) for j in range(dims)] for i in range(dims)]
    vectors = identity
    if basis == "svd":
        scale = max(abs(v) for row in centered for v in row)
        if scale:
            # Scale before Jacobi; pad short matrices so Vt has all axes,
            # including zero-variance axes. Zero rows do not change X^T X.
            normalized = [[v / scale for v in row] for row in centered]
            normalized += [[0.] * dims for _ in range(max(0, dims - len(normalized)))]
            _, _, vectors = svd(normalized)
    vectors = vectors[:rank]
    coefficients = []
    for row in centered:
        ticks = []
        for u in vectors:
            try:
                coordinate = math.fsum(a * b for a, b in zip(row, u)) / step
            except (OverflowError, ValueError) as error:
                raise ValueError("grid index out of range") from error
            if not math.isfinite(coordinate) or abs(coordinate) > 2**53:
                raise ValueError("grid index out of range")
            ticks.append(round(coordinate))
        coefficients.append(ticks)
    restored = restore_coordinate_frame(origin, vectors, coefficients, step=step)
    errors = [_coordinate_scalar(math.dist(a, b)) for a, b in zip(points, restored)]
    maximum = max(errors)
    rms = maximum * math.sqrt(math.fsum((v / maximum)**2 for v in errors) / len(errors)) if maximum else 0.
    return {"schema": "coordinate-approximation/1", "basis_kind": basis,
            "origin": origin, "basis": vectors, "rank": rank, "step": step,
            "coefficients": coefficients,
            "error": {"max_distance": maximum, "rms_distance": rms,
                      "point_distances": errors}}
