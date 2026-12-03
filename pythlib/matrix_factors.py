"""Portable, explicitly approximate matrices using the historical SVD solver."""
import math

from pythdragoras import _mul, _t, svd


def _factor_number(value):
    if type(value) not in (int, float):
        raise ValueError("matrix factor requires a finite number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError("matrix factor number out of range") from exc
    if not math.isfinite(number) or (type(value) is int and int(number) != value):
        raise ValueError("matrix factor requires an exactly representable finite number")
    return number


def _factor_shape(shape):
    if (type(shape) is not list or len(shape) != 2
            or any(type(v) is not int or not 1 <= v <= 64 for v in shape)):
        raise ValueError("matrix factor shape must contain two dimensions in 1..64")
    return shape


def restore_matrix_factors(record):
    """Reconstruct a bounded SVD approximation, not an exact source matrix."""
    if (type(record) is not dict
            or set(record) != {"schema", "shape", "u", "s", "vt"}
            or record["schema"] != "pythdragoras-matrix-factors/1"):
        raise ValueError("invalid matrix factor record")
    m, n = _factor_shape(record["shape"])
    if any(type(record[key]) is not list for key in ("u", "s", "vt")):
        raise ValueError("matrix factors must be arrays")
    k = len(record["s"])
    if not 0 <= k <= min(m, n) or len(record["u"]) != m or len(record["vt"]) != k:
        raise ValueError("matrix factor shape mismatch")
    if (any(type(row) is not list or len(row) != k for row in record["u"])
            or any(type(row) is not list or len(row) != n for row in record["vt"])):
        raise ValueError("matrix factor row shape mismatch")
    u = [[_factor_number(v) for v in row] for row in record["u"]]
    vt = [[_factor_number(v) for v in row] for row in record["vt"]]
    s = [_factor_number(v) for v in record["s"]]
    if any(v <= 0 for v in s) or any(a < b for a, b in zip(s, s[1:])):
        raise ValueError("singular values must be positive and descending")
    # Finite engineering checks of both bases, not a general SVD proof.
    for basis in (_t(u), vt):
        for i, a in enumerate(basis):
            for j, b in enumerate(basis[:i+1]):
                if not math.isclose(math.fsum(x*y for x, y in zip(a, b)),
                                    float(i == j), rel_tol=1e-8, abs_tol=1e-8):
                    raise ValueError("matrix factor basis is not orthonormal")
    if not k:
        return [[0.0] * n for _ in range(m)]
    try:
        result = _mul([[v * sigma for v, sigma in zip(row, s)] for row in u], vt)
    except (OverflowError, ValueError) as exc:
        raise ValueError("matrix factor reconstruction overflow") from exc
    if not all(math.isfinite(v) for row in result for v in row):
        raise ValueError("nonfinite reconstructed value")
    return result


def matrix_approximation(matrix, *, rank, max_abs_error):
    """Reuse svd(); return factors and observed reconstruction error separately.

    A caller supplies an error budget. Failure to meet it does not replace the
    original matrix. No automatic rank choice, quantization or cache writes.
    """
    if type(matrix) is not list or not matrix or type(matrix[0]) is not list:
        raise ValueError("matrix must be a nonempty rectangular list")
    m, n = _factor_shape([len(matrix), len(matrix[0])])
    if any(type(row) is not list or len(row) != n for row in matrix):
        raise ValueError("matrix must be rectangular")
    source = [[_factor_number(v) for v in row] for row in matrix]
    if type(rank) is not int or not 1 <= rank <= min(m, n):
        raise ValueError("rank must be in 1..min(shape)")
    budget = _factor_number(max_abs_error)
    if budget < 0:
        raise ValueError("max_abs_error must be nonnegative")
    scale = max(abs(v) for row in source for v in row)
    if scale:
        u, s, vt = svd([[v / scale for v in row] for row in source])
        keep = [k for k in range(rank) if s[k] * scale > 0.0]
        record = {"schema": "pythdragoras-matrix-factors/1", "shape": [m, n],
                  "u": [[row[k] for k in keep] for row in u],
                  "s": [s[k] * scale for k in keep], "vt": [vt[k] for k in keep]}
    else:
        record = {"schema": "pythdragoras-matrix-factors/1", "shape": [m, n],
                  "u": [[] for _ in range(m)], "s": [], "vt": []}
    approx = restore_matrix_factors(record)
    error = max(abs(a-b) for row, restored in zip(source, approx)
                for a, b in zip(row, restored))
    if not math.isfinite(error):
        raise ValueError("matrix approximation error is nonfinite")
    return {"factors": record, "requested_rank": rank, "max_abs_error": error,
            "error_budget": budget, "accepted": error <= budget}

def identity_matrix(size):
    """Exact square identity in the existing bounded matrix domain."""
    _factor_shape([size, size])
    return [[int(i == j) for j in range(size)] for i in range(size)]


def unit_vector(size, index):
    """One exact standard basis vector (zero-based index)."""
    _factor_shape([1, size])
    if type(index) is not int or not 0 <= index < size:
        raise ValueError("unit vector index outside dimension")
    return [int(i == index) for i in range(size)]


def matrix_approximation_view(matrix, trial):
    """Validate a stored trial against its source and return neutral numeric rows.

    Display consumers may use the approximation even when over budget, but
    must retain accepted=False. No automatic substitution or quantization.
    """
    if (type(trial) is not dict or set(trial) != {
            "factors", "requested_rank", "max_abs_error", "error_budget", "accepted"}):
        raise ValueError("invalid matrix approximation trial")
    approx = restore_matrix_factors(trial["factors"])
    m, n = trial["factors"]["shape"]
    if (type(matrix) is not list or len(matrix) != m
            or any(type(row) is not list or len(row) != n for row in matrix)):
        raise ValueError("source and approximation shape mismatch")
    source = [[_factor_number(v) for v in row] for row in matrix]
    rank = trial["requested_rank"]
    if (type(rank) is not int or not 1 <= rank <= min(m, n)
            or len(trial["factors"]["s"]) > rank):
        raise ValueError("invalid requested rank")
    budget = _factor_number(trial["error_budget"])
    recorded = _factor_number(trial["max_abs_error"])
    error = max(abs(a-b) for row, restored in zip(source, approx)
                for a, b in zip(row, restored))
    if not math.isfinite(error) or budget < 0 or recorded < 0:
        raise ValueError("invalid approximation error")
    accepted = error <= budget
    if error != recorded or type(trial["accepted"]) is not bool or trial["accepted"] != accepted:
        raise ValueError("approximation metadata does not match source")
    return {"shape": [m, n], "source": source, "approximation": approx,
            "rank": len(trial["factors"]["s"]), "requested_rank": rank,
            "max_abs_error": error, "error_budget": budget, "accepted": accepted}

