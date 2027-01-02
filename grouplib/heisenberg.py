"""Finite Weyl–Heisenberg (clock & shift) groups and phase-space functions on C^d (stdlib only).

Reuses ``root_of_unity`` and ``unitary_residual`` from ``grouplib.cyclotomic`` and
matrix/sequence helpers from ``grouplib.representations``.

Conventions:
- ``Z |k⟩ = ζ_d^k |k⟩`` (clock matrix, ``ζ_d = e^{2πi/d}``)
- ``X |k⟩ = |(k + 1) mod d⟩`` (shift matrix)
- Commutation relation: ``Z X = ζ_d X Z``
- Holonomy commutator: ``Z⁻¹ X⁻¹ Z X = ζ_d I``
- Group parametrization: ``(c, a, b) ∈ Z_d^3`` represents ``ζ_d^c X^a Z^b``
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence

from grouplib.cyclotomic import _clean_complex, root_of_unity, unitary_residual
from grouplib.representations import _check_complex_seq, _mat_inf_diff, _mat_mul_c
from grouplib.symmetric import _check_int

MAX_HEISENBERG_DIM = 64
MAX_HEISENBERG_GROUP_DIM = 12

__all__ = (
    "MAX_HEISENBERG_DIM",
    "MAX_HEISENBERG_GROUP_DIM",
    "clock_matrix",
    "shift_matrix",
    "weyl_operator",
    "weyl_heisenberg_mul",
    "weyl_heisenberg_inv",
    "weyl_heisenberg_group",
    "verify_weyl_commutation",
    "weyl_characteristic_function",
)


def _ring_name(d: int) -> str:
    if d in (1, 2):
        return "real"
    if d in (3, 6):
        return "eisenstein"
    if d == 4:
        return "gaussian"
    return "cyclotomic"


def _check_triple(elem: object, d: int, name: str) -> tuple[int, int, int]:
    if isinstance(elem, (str, bytes)) or not isinstance(elem, Sequence) or len(elem) != 3:
        raise ValueError(f"{name} must be a 3-tuple (c, a, b) of integers, got {elem!r}")
    c, a, b = elem[0], elem[1], elem[2]
    if type(c) is not int or type(a) is not int or type(b) is not int:
        raise ValueError(f"{name} entries must be integers, got {elem!r}")
    return (c % d, a % d, b % d)


def _identity_matrix(d: int) -> list[list[complex]]:
    return [[1.0 + 0.0j if i == j else 0.0j for j in range(d)] for i in range(d)]


def _mat_dagger(mat: list[list[complex]]) -> list[list[complex]]:
    d = len(mat)
    return [[mat[j][i].conjugate() for j in range(d)] for i in range(d)]


def _mat_pow(mat: list[list[complex]], exp: int) -> list[list[complex]]:
    d = len(mat)
    result = _identity_matrix(d)
    for _ in range(exp):
        result = _mat_mul_c(result, mat)
    return result


def clock_matrix(d: int) -> list[list[complex]]:
    """Return the ``d × d`` clock matrix ``Z = diag(1, ζ_d, ..., ζ_d^{d-1})``."""
    dim = _check_int(d, "d", low=1, high=MAX_HEISENBERG_DIM)
    return [
        [root_of_unity(dim, j) if j == k else 0.0j for k in range(dim)]
        for j in range(dim)
    ]


def shift_matrix(d: int) -> list[list[complex]]:
    """Return the ``d × d`` cyclic shift matrix ``X |k⟩ = |(k + 1) mod d⟩``."""
    dim = _check_int(d, "d", low=1, high=MAX_HEISENBERG_DIM)
    return [
        [1.0 + 0.0j if j == (k + 1) % dim else 0.0j for k in range(dim)]
        for j in range(dim)
    ]


def weyl_operator(
    d: int,
    a: int,
    b: int,
    *,
    phase_index: int = 0,
) -> list[list[complex]]:
    """Return the exact unitary operator ``ζ_d^{phase_index} X^a Z^b`` on ``C^d``."""
    dim = _check_int(d, "d", low=1, high=MAX_HEISENBERG_DIM)
    if type(a) is not int or type(b) is not int or type(phase_index) is not int:
        raise ValueError("a, b, and phase_index must be integers")
    a_mod = a % dim
    b_mod = b % dim
    p_mod = phase_index % dim
    mat = [[0.0j for _ in range(dim)] for _ in range(dim)]
    for k in range(dim):
        mat[(k + a_mod) % dim][k] = root_of_unity(dim, p_mod + b_mod * k)
    return mat


def weyl_heisenberg_mul(
    d: int,
    lhs: Sequence[int],
    rhs: Sequence[int],
) -> tuple[int, int, int]:
    """Multiply ``(c1, a1, b1) · (c2, a2, b2) = (c1 + c2 + b1*a2, a1 + a2, b1 + b2) mod d``."""
    dim = _check_int(d, "d", low=1, high=MAX_HEISENBERG_DIM)
    c1, a1, b1 = _check_triple(lhs, dim, "lhs")
    c2, a2, b2 = _check_triple(rhs, dim, "rhs")
    return ((c1 + c2 + b1 * a2) % dim, (a1 + a2) % dim, (b1 + b2) % dim)


def weyl_heisenberg_inv(d: int, elem: Sequence[int]) -> tuple[int, int, int]:
    """Invert ``(c, a, b)`` in the finite Weyl–Heisenberg group over ``Z_d``."""
    dim = _check_int(d, "d", low=1, high=MAX_HEISENBERG_DIM)
    c, a, b = _check_triple(elem, dim, "elem")
    return ((-c + a * b) % dim, (-a) % dim, (-b) % dim)


def weyl_heisenberg_group(d: int) -> dict[str, object]:
    """Enumerate the finite Weyl–Heisenberg group of order ``d^3`` over ``Z_d``."""
    dim = _check_int(d, "d", low=1, high=MAX_HEISENBERG_GROUP_DIM)
    elements = list(itertools.product(range(dim), repeat=3))
    center_elems = [(c, 0, 0) for c in range(dim)]
    return {
        "schema": "aoi-weyl-heisenberg/1",
        "dim": dim,
        "order": dim**3,
        "ring": _ring_name(dim),
        "center_order": dim,
        "quotient_phase_space_order": dim**2,
        "center": center_elems,
        "commutator_phase_index": 1 % dim,
        "elements": elements,
    }


def verify_weyl_commutation(d: int) -> dict[str, object]:
    """Verify Weyl commutation, holonomy, order, unitarity, and DFT duality residuals."""
    dim = _check_int(d, "d", low=1, high=MAX_HEISENBERG_DIM)
    zeta = root_of_unity(dim, 1)
    x_mat = shift_matrix(dim)
    z_mat = clock_matrix(dim)
    x_dag = _mat_dagger(x_mat)
    z_dag = _mat_dagger(z_mat)
    ident = _identity_matrix(dim)

    zx = _mat_mul_c(z_mat, x_mat)
    xz = _mat_mul_c(x_mat, z_mat)
    zeta_xz = [[zeta * val for val in row] for row in xz]
    commutation_error = _mat_inf_diff(zx, zeta_xz)

    holonomy = _mat_mul_c(_mat_mul_c(z_dag, x_dag), zx)
    zeta_ident = [[zeta * val for val in row] for row in ident]
    holonomy_error = _mat_inf_diff(holonomy, zeta_ident)

    x_order_error = _mat_inf_diff(_mat_pow(x_mat, dim), ident)
    z_order_error = _mat_inf_diff(_mat_pow(z_mat, dim), ident)

    scale = 1.0 / math.sqrt(dim)
    f_mat = [
        [scale * root_of_unity(dim, -k * j) for j in range(dim)]
        for k in range(dim)
    ]
    f_dag = _mat_dagger(f_mat)
    fourier_z_to_x_error = _mat_inf_diff(_mat_mul_c(_mat_mul_c(f_mat, z_mat), f_dag), x_mat)
    fourier_x_to_z_dag_error = _mat_inf_diff(_mat_mul_c(_mat_mul_c(f_mat, x_mat), f_dag), z_dag)

    x_unitary_error = unitary_residual(x_mat)
    z_unitary_error = unitary_residual(z_mat)

    max_err = max(
        commutation_error,
        holonomy_error,
        x_order_error,
        z_order_error,
        fourier_z_to_x_error,
        fourier_x_to_z_dag_error,
        x_unitary_error,
        z_unitary_error,
    )
    return {
        "schema": "aoi-weyl-commutation/1",
        "dim": dim,
        "ring": _ring_name(dim),
        "commutation_error": commutation_error,
        "holonomy_error": holonomy_error,
        "x_order_error": x_order_error,
        "z_order_error": z_order_error,
        "fourier_z_to_x_error": fourier_z_to_x_error,
        "fourier_x_to_z_dag_error": fourier_x_to_z_dag_error,
        "x_unitary_error": x_unitary_error,
        "z_unitary_error": z_unitary_error,
        "ok": max_err < 1e-11,
    }


def weyl_characteristic_function(state: Sequence[complex]) -> dict[str, object]:
    """Compute ``χ(a, b) = ⟨state | X^a Z^b | state⟩`` and its discrete Parseval residual."""
    vec = _check_complex_seq(state, "state", low=1, high=MAX_HEISENBERG_DIM)
    dim = len(vec)
    norm_sq = sum(z.real * z.real + z.imag * z.imag for z in vec)
    if not math.isfinite(norm_sq):
        raise ValueError("state norm squared must be finite")

    table: list[list[complex]] = []
    total_abs_sq = 0.0
    for a in range(dim):
        row: list[complex] = []
        for b in range(dim):
            val = sum(
                vec[(k + a) % dim].conjugate() * root_of_unity(dim, b * k) * vec[k]
                for k in range(dim)
            )
            cleaned = _clean_complex(val)
            row.append(cleaned)
            total_abs_sq += cleaned.real * cleaned.real + cleaned.imag * cleaned.imag
        table.append(row)

    parseval_sum = total_abs_sq / dim
    parseval_error = abs(parseval_sum - norm_sq * norm_sq)
    return {
        "schema": "aoi-weyl-characteristic/1",
        "dim": dim,
        "ring": _ring_name(dim),
        "table": table,
        "norm_sq": norm_sq,
        "parseval_sum": parseval_sum,
        "parseval_error": parseval_error,
    }
