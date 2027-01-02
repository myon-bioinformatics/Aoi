"""Unitary C_n / torus DFTs, character projectors, D_4/D_6 lattice orbits, and SU(2) double cover (stdlib only).

Extends ``grouplib.cyclotomic`` with:
- Unitary DFT / IDFT, circular convolution, convolution theorem check, and irrep projectors on C_n.
- Separable multi-dimensional unitary DFT / IDFT on C_{n_1} × ... × C_{n_d}.
- Exact D_4 orbits on Gaussian Z[i] (90°), exact D_6 orbits on Eisenstein Z[ω] (60°), and 2D reciprocal basis.
- SU(2) -> SO(3) double cover on C^2 and binary cyclic / dihedral groups 2C_n, 2D_n ⊂ SU(2).
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Sequence

from grouplib.cyclotomic import (
    EisensteinInt,
    GaussianInt,
    _check_pair,
    _clean_complex,
    _clean_float,
    eisenstein_conj,
    eisenstein_rotate_60,
    gaussian_conj,
    gaussian_rotate_90,
    root_of_unity,
)
from grouplib.symmetric import _check_int

__all__ = (
    "cyclic_dft",
    "cyclic_idft",
    "cyclic_convolution",
    "convolution_theorem_check",
    "cyclic_projector_matrix",
    "verify_projector_decomposition",
    "torus_dft",
    "torus_idft",
    "gaussian_d4_orbit",
    "eisenstein_d6_orbit",
    "reciprocal_basis_2d",
    "su2_from_axis_angle",
    "su2_mul",
    "su2_to_so3",
    "binary_cyclic_group",
    "binary_dihedral_group",
)


def _check_complex_seq(values: Sequence[complex], name: str, *, low: int = 1, high: int = 256) -> list[complex]:
    if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
        raise ValueError(f"{name} must be a sequence of finite numbers")
    n = len(values)
    if n < low or n > high:
        raise ValueError(f"{name} length must be in [{low}, {high}], got {n}")
    out: list[complex] = []
    for idx, val in enumerate(values):
        if isinstance(val, bool) or not isinstance(val, (int, float, complex)):
            raise ValueError(f"{name}[{idx}] must be numeric, got {val!r}")
        z = complex(val)
        if not (math.isfinite(z.real) and math.isfinite(z.imag)):
            raise ValueError(f"{name}[{idx}] must be finite, got {val!r}")
        out.append(z)
    return out


def _mat_mul_c(a: list[list[complex]], b: list[list[complex]]) -> list[list[complex]]:
    n = len(a)
    return [[sum(a[i][m] * b[m][j] for m in range(n)) for j in range(n)] for i in range(n)]


def _mat_inf_diff(a: list[list[complex]], b: list[list[complex]]) -> float:
    n = len(a)
    return max(abs(a[i][j] - b[i][j]) for i in range(n) for j in range(n))


# ---- Unitary DFT, circular convolution, and C_n irrep projectors ----


def cyclic_dft(signal: Sequence[complex]) -> list[complex]:
    """Return unitary DFT ``X_k = (1/sqrt(n)) sum_j x_j * ζ_n^{-jk}``."""
    xs = _check_complex_seq(signal, "signal")
    n = len(xs)
    scale = 1.0 / math.sqrt(n)
    return [
        _clean_complex(scale * sum(xs[j] * root_of_unity(n, -j * k) for j in range(n)))
        for k in range(n)
    ]


def cyclic_idft(spectrum: Sequence[complex]) -> list[complex]:
    """Return unitary inverse DFT ``x_j = (1/sqrt(n)) sum_k X_k * ζ_n^{+jk}``."""
    spec = _check_complex_seq(spectrum, "spectrum")
    n = len(spec)
    scale = 1.0 / math.sqrt(n)
    return [
        _clean_complex(scale * sum(spec[k] * root_of_unity(n, j * k) for k in range(n)))
        for j in range(n)
    ]


def cyclic_convolution(a: Sequence[complex], b: Sequence[complex]) -> list[complex]:
    """Return exact circular convolution ``(a * b)_m = sum_j a_j * b_{(m-j) mod n}``."""
    va = _check_complex_seq(a, "a")
    vb = _check_complex_seq(b, "b")
    if len(va) != len(vb):
        raise ValueError(f"convolution lengths must match: {len(va)} != {len(vb)}")
    n = len(va)
    return [_clean_complex(sum(va[j] * vb[(m - j) % n] for j in range(n))) for m in range(n)]


def convolution_theorem_check(a: Sequence[complex], b: Sequence[complex]) -> dict[str, object]:
    """Verify ``DFT(a * b) == sqrt(n) * DFT(a) * DFT(b)`` and Parseval norms."""
    va = _check_complex_seq(a, "a")
    vb = _check_complex_seq(b, "b")
    if len(va) != len(vb):
        raise ValueError(f"convolution lengths must match: {len(va)} != {len(vb)}")
    n = len(va)
    conv = cyclic_convolution(va, vb)
    lhs = cyclic_dft(conv)
    da = cyclic_dft(va)
    db = cyclic_dft(vb)
    scale = math.sqrt(n)
    rhs = [scale * x * y for x, y in zip(da, db, strict=True)]
    max_err = max(abs(x - y) for x, y in zip(lhs, rhs, strict=True))
    pa_err = abs(sum(abs(x) ** 2 for x in va) - sum(abs(x) ** 2 for x in da))
    pb_err = abs(sum(abs(x) ** 2 for x in vb) - sum(abs(x) ** 2 for x in db))
    return {
        "schema": "aoi-group-convolution-check/1",
        "length": n,
        "max_error": max_err,
        "parseval_error_a": pa_err,
        "parseval_error_b": pb_err,
        "ok": max_err < 1e-11 and pa_err < 1e-11 and pb_err < 1e-11,
    }


def cyclic_projector_matrix(n: int, mode_k: int) -> list[list[complex]]:
    """Return the C_n character projector ``P_k[i][j] = (1/n) * ζ_n^{k*(i-j)}``."""
    order = _check_int(n, "n", low=1, high=64)
    if type(mode_k) is not int:
        raise ValueError(f"mode_k must be an integer, got {mode_k!r}")
    inv_n = 1.0 / order
    return [
        [_clean_complex(inv_n * root_of_unity(order, mode_k * (i - j))) for j in range(order)]
        for i in range(order)
    ]


def verify_projector_decomposition(n: int) -> dict[str, object]:
    """Verify idempotence, mutual orthogonality, hermiticity, and completeness of C_n projectors."""
    order = _check_int(n, "n", low=1, high=32)
    projectors = [cyclic_projector_matrix(order, k) for k in range(order)]
    idem_err = 0.0
    ortho_err = 0.0
    herm_err = 0.0
    zero_mat = [[0.0j] * order for _ in range(order)]

    for k, pk in enumerate(projectors):
        idem_err = max(idem_err, _mat_inf_diff(_mat_mul_c(pk, pk), pk))
        pk_dag = [[pk[j][i].conjugate() for j in range(order)] for i in range(order)]
        herm_err = max(herm_err, _mat_inf_diff(pk_dag, pk))
        for m in range(k + 1, order):
            ortho_err = max(ortho_err, _mat_inf_diff(_mat_mul_c(pk, projectors[m]), zero_mat))

    total = [
        [sum(projectors[k][i][j] for k in range(order)) for j in range(order)]
        for i in range(order)
    ]
    ident = [[1.0 + 0.0j if i == j else 0.0j for j in range(order)] for i in range(order)]
    comp_err = _mat_inf_diff(total, ident)

    return {
        "schema": "aoi-group-projectors/1",
        "order": order,
        "idempotent_error": idem_err,
        "orthogonality_error": ortho_err,
        "hermitian_error": herm_err,
        "completeness_error": comp_err,
        "ok": max(idem_err, ortho_err, herm_err, comp_err) < 1e-11,
    }


def _torus_transform(grid: Sequence, fn) -> list:
    if isinstance(grid, (str, bytes)) or not isinstance(grid, Sequence) or not grid:
        raise ValueError("grid must be a non-empty rectangular nested sequence")
    first = grid[0]
    if isinstance(first, Sequence) and not isinstance(first, (str, bytes)):
        rows = [_torus_transform(sub, fn) for sub in grid]
        shape = len(rows[0])
        if any(len(r) != shape for r in rows):
            raise ValueError("grid must be rectangular along every axis")
        if isinstance(rows[0][0], list):
            # 3D: transform along axis 0 recursively over (j, k) slices
            cols = len(rows[0][0])
            out = [[[0.0j] * cols for _ in range(shape)] for _ in range(len(rows))]
            for j in range(shape):
                for k in range(cols):
                    fiber = fn([rows[i][j][k] for i in range(len(rows))])
                    for i, val in enumerate(fiber):
                        out[i][j][k] = val
            return out
        # 2D: transform along axis 0 after each row has been transformed along axis 1
        out2 = [[0.0j] * shape for _ in range(len(rows))]
        for j in range(shape):
            fiber = fn([rows[i][j] for i in range(len(rows))])
            for i, val in enumerate(fiber):
                out2[i][j] = val
        return out2
    return fn(grid)


def torus_dft(grid: Sequence) -> list:
    """Separable unitary DFT on ``C_{n_1} × ... × C_{n_d}`` for 1D, 2D, or 3D nested grids."""
    return _torus_transform(grid, cyclic_dft)


def torus_idft(spectrum: Sequence) -> list:
    """Separable unitary inverse DFT on ``C_{n_1} × ... × C_{n_d}`` for 1D, 2D, or 3D nested grids."""
    return _torus_transform(spectrum, cyclic_idft)


# ---- D_4 / D_6 lattice orbits & 2D reciprocal basis ----


def gaussian_d4_orbit(a: GaussianInt) -> list[GaussianInt]:
    """Return sorted unique orbit of a Gaussian integer under D_4 (rotations + conjugation)."""
    z = _check_pair(a, "a")
    cz = gaussian_conj(z)
    return sorted({gaussian_rotate_90(base, k) for base in (z, cz) for k in range(4)})


def eisenstein_d6_orbit(a: EisensteinInt) -> list[EisensteinInt]:
    """Return sorted unique orbit of an Eisenstein integer under D_6 (60° rotations + conjugation)."""
    z = _check_pair(a, "a")
    cz = eisenstein_conj(z)
    return sorted({eisenstein_rotate_60(base, k) for base in (z, cz) for k in range(6)})


def reciprocal_basis_2d(a1: Sequence[float], a2: Sequence[float]) -> dict[str, object]:
    """Compute 2D reciprocal lattice basis ``b1, b2`` satisfying ``a_i · b_j = 2π δ_{ij}``."""
    def _vec2(v: Sequence[float], name: str) -> tuple[float, float]:
        if isinstance(v, (str, bytes)) or not isinstance(v, Sequence) or len(v) != 2:
            raise ValueError(f"{name} must be a 2-sequence of finite real numbers")
        x, y = v[0], v[1]
        if isinstance(x, bool) or isinstance(y, bool) or not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
            raise ValueError(f"{name} entries must be finite real numbers")
        fx, fy = float(x), float(y)
        if not (math.isfinite(fx) and math.isfinite(fy)):
            raise ValueError(f"{name} entries must be finite")
        return (fx, fy)

    v1 = _vec2(a1, "a1")
    v2 = _vec2(a2, "a2")
    det = v1[0] * v2[1] - v1[1] * v2[0]
    if abs(det) <= 1e-12:
        raise ValueError("lattice basis vectors a1 and a2 must be linearly independent")

    factor = math.tau / det
    b1 = (_clean_float(factor * v2[1]), _clean_float(-factor * v2[0]))
    b2 = (_clean_float(-factor * v1[1]), _clean_float(factor * v1[0]))
    dots = (
        v1[0] * b1[0] + v1[1] * b1[1],
        v1[0] * b2[0] + v1[1] * b2[1],
        v2[0] * b1[0] + v2[1] * b1[1],
        v2[0] * b2[0] + v2[1] * b2[1],
    )
    ortho_err = max(
        abs(dots[0] - math.tau),
        abs(dots[1]),
        abs(dots[2]),
        abs(dots[3] - math.tau),
    )
    return {
        "schema": "aoi-group-reciprocal-2d/1",
        "b1": b1,
        "b2": b2,
        "cell_area": abs(det),
        "orthogonality_error": ortho_err,
    }


# ---- SU(2) -> SO(3) double cover & binary cyclic/dihedral groups on C^2 ----


def _check_axis3(axis: Sequence[float]) -> tuple[float, float, float]:
    if isinstance(axis, (str, bytes)) or not isinstance(axis, Sequence) or len(axis) != 3:
        raise ValueError("axis must be a 3-sequence of finite real numbers")
    coords: list[float] = []
    for i, v in enumerate(axis):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f"axis[{i}] must be a real number, got {v!r}")
        fv = float(v)
        if not math.isfinite(fv):
            raise ValueError(f"axis[{i}] must be finite, got {v!r}")
        coords.append(fv)
    norm = math.sqrt(coords[0] ** 2 + coords[1] ** 2 + coords[2] ** 2)
    if norm <= 1e-15:
        raise ValueError("axis must be non-zero")
    return (coords[0] / norm, coords[1] / norm, coords[2] / norm)


def su2_from_axis_angle(axis: Sequence[float], theta_rad: float) -> list[list[complex]]:
    """Return ``U(n, θ) = cos(θ/2) I - i sin(θ/2) (n · σ)`` in ``SU(2)``."""
    nx, ny, nz = _check_axis3(axis)
    if isinstance(theta_rad, bool) or not isinstance(theta_rad, (int, float)):
        raise ValueError(f"theta_rad must be a real number, got {theta_rad!r}")
    th = float(theta_rad)
    if not math.isfinite(th):
        raise ValueError(f"theta_rad must be finite, got {theta_rad!r}")
    c = math.cos(0.5 * th)
    s = math.sin(0.5 * th)
    return [
        [_clean_complex(complex(c, -s * nz)), _clean_complex(complex(-s * ny, -s * nx))],
        [_clean_complex(complex(s * ny, -s * nx)), _clean_complex(complex(c, s * nz))],
    ]


def su2_mul(a: list[list[complex]], b: list[list[complex]]) -> list[list[complex]]:
    """Multiply two 2×2 complex matrices."""
    if len(a) != 2 or len(b) != 2 or any(len(r) != 2 for r in a + b):
        raise ValueError("matrices must be 2x2")
    return [
        [
            _clean_complex(a[i][0] * b[0][j] + a[i][1] * b[1][j])
            for j in range(2)
        ]
        for i in range(2)
    ]


_PAULI = (
    ((0.0j, 1.0 + 0.0j), (1.0 + 0.0j, 0.0j)),
    ((0.0j, -1.0j), (1.0j, 0.0j)),
    ((1.0 + 0.0j, 0.0j), (0.0j, -1.0 + 0.0j)),
)


def su2_to_so3(u: list[list[complex]]) -> list[list[float]]:
    """Map ``U ∈ SU(2)`` to ``R ∈ SO(3)`` via ``R_{ij} = 0.5 Re tr(σ_i U σ_j U†)``."""
    if len(u) != 2 or any(len(r) != 2 for r in u):
        raise ValueError("u must be a 2x2 matrix")
    u_dag = [[u[j][i].conjugate() for j in range(2)] for i in range(2)]
    rot: list[list[float]] = []
    for si in _PAULI:
        si_l = [list(si[0]), list(si[1])]
        row: list[float] = []
        for sj in _PAULI:
            sj_l = [list(sj[0]), list(sj[1])]
            prod = su2_mul(su2_mul(si_l, u), su2_mul(sj_l, u_dag))
            val = 0.5 * (prod[0][0] + prod[1][1]).real
            row.append(_clean_float(0.0 if abs(val) < 1e-15 else val))
        rot.append(row)
    return rot


def _mat_key(u: list[list[complex]], digits: int = 8) -> tuple[float, ...]:
    return tuple(
        _clean_float(round(c, digits))
        for r in u
        for z in r
        for c in (z.real, z.imag)
    )


def _generate_su2_group(generators: Sequence[list[list[complex]]], max_order: int) -> list[list[list[complex]]]:
    ident = [[1.0 + 0.0j, 0.0j], [0.0j, 1.0 + 0.0j]]
    seen: dict[tuple[float, ...], list[list[complex]]] = {_mat_key(ident): ident}
    queue: deque[list[list[complex]]] = deque((ident,))
    while queue:
        cur = queue.popleft()
        for g in generators:
            nxt = su2_mul(cur, g)
            key = _mat_key(nxt)
            if key not in seen:
                if len(seen) >= max_order:
                    raise ValueError(f"SU(2) subgroup order exceeds max_order={max_order}")
                seen[key] = nxt
                queue.append(nxt)
    return [seen[k] for k in sorted(seen)]


def binary_cyclic_group(n: int) -> dict[str, object]:
    """Generate the binary cyclic group ``2C_n ⊂ SU(2)`` of order ``2n``."""
    order_n = _check_int(n, "n", low=1, high=32)
    gen = su2_from_axis_angle((0.0, 0.0, 1.0), math.tau / order_n)
    elements = _generate_su2_group((gen,), max_order=2 * order_n)
    power = [[1.0 + 0.0j, 0.0j], [0.0j, 1.0 + 0.0j]]
    for _ in range(order_n):
        power = su2_mul(power, gen)
    minus_i = [[-1.0 + 0.0j, 0.0j], [0.0j, -1.0 + 0.0j]]
    half_turn_is_minus = _mat_inf_diff(power, minus_i) < 1e-12
    return {
        "schema": "aoi-group-su2-binary/1",
        "family": "2C",
        "n": order_n,
        "order": len(elements),
        "half_turn_is_minus_identity": half_turn_is_minus,
        "elements": elements,
    }


def binary_dihedral_group(n: int) -> dict[str, object]:
    """Generate the binary dihedral group ``2D_n ⊂ SU(2)`` of order ``4n`` (``2D_2 ≅ Q_8``)."""
    order_n = _check_int(n, "n", low=1, high=16)
    gen_a = su2_from_axis_angle((0.0, 0.0, 1.0), math.tau / order_n)
    gen_b = su2_from_axis_angle((1.0, 0.0, 0.0), math.pi)
    elements = _generate_su2_group((gen_a, gen_b), max_order=4 * order_n)
    return {
        "schema": "aoi-group-su2-binary/1",
        "family": "2D",
        "n": order_n,
        "order": len(elements),
        "half_turn_is_minus_identity": True,
        "elements": elements,
    }
