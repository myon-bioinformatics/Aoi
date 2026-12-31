"""Exact roots of unity (Z[i] 90°, Z[ω] 60°/120°), cyclic characters, and C^d monomial groups (stdlib only).

Covers:
- Exact Gaussian integer ring Z[i] (i² = -1, C_4 = <i>, 90° quarter-turns).
- Exact Eisenstein integer ring Z[ω] (ω = e^{2πi/3}, ω² = -1-ω, ζ_6 = -ω² = 1+ω = e^{iπ/3},
  C_6 = <ζ_6> 60° steps, C_3 = <ω> 120° steps).
- General n-th roots of unity, rational angle-to-cyclic-order classification, and C_n character tables.
- Multi-dimensional complex planes C^d: monomial group C_m ≀ S_d, diagonal torus C_{n_1}×...×C_{n_d},
  and Shephard–Todd complex reflection groups G(m, p, d) ⊂ U(d).
"""

from __future__ import annotations

import cmath
import itertools
import math
from collections.abc import Iterable, Sequence
from fractions import Fraction

from grouplib.symmetric import (
    _check_int,
    compose_perm,
    cycle_decomposition,
    invert_perm,
    perm_parity,
    symmetric_group,
    validate_permutation,
)

GaussianInt = tuple[int, int]  # (a, b) representing a + b*i
EisensteinInt = tuple[int, int]  # (a, b) representing a + b*ω

__all__ = (
    "GaussianInt",
    "EisensteinInt",
    "gaussian_add",
    "gaussian_mul",
    "gaussian_conj",
    "gaussian_norm",
    "gaussian_rotate_90",
    "gaussian_to_complex",
    "eisenstein_add",
    "eisenstein_mul",
    "eisenstein_conj",
    "eisenstein_norm",
    "eisenstein_rotate_60",
    "eisenstein_rotate_120",
    "eisenstein_to_complex",
    "root_of_unity",
    "angle_to_cyclic_order",
    "cyclic_phase_group",
    "complex_monomial_identity",
    "complex_monomial_compose",
    "complex_monomial_invert",
    "complex_monomial_order",
    "complex_monomial_matrix",
    "complex_monomial_act",
    "complex_monomial_det",
    "unitary_residual",
    "complex_torus_group",
    "complex_reflection_group",
)

_SQRT3_HALF = math.sqrt(3.0) * 0.5


def _clean_float(val: float) -> float:
    return 0.0 if val == 0.0 else val


def _clean_complex(z: complex) -> complex:
    return complex(_clean_float(z.real), _clean_float(z.imag))


def _check_pair(value: object, name: str) -> tuple[int, int]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence) or len(value) != 2:
        raise ValueError(f"{name} must be a 2-tuple of integers, got {value!r}")
    a, b = value[0], value[1]
    if type(a) is not int or type(b) is not int:
        raise ValueError(f"{name} entries must be integers, got {value!r}")
    return (a, b)


# ---- Gaussian integers Z[i] (90° / C_4) ----


def gaussian_add(a: GaussianInt, b: GaussianInt) -> GaussianInt:
    a0, a1 = _check_pair(a, "a")
    b0, b1 = _check_pair(b, "b")
    return (a0 + b0, a1 + b1)


def gaussian_mul(a: GaussianInt, b: GaussianInt) -> GaussianInt:
    a0, a1 = _check_pair(a, "a")
    b0, b1 = _check_pair(b, "b")
    return (a0 * b0 - a1 * b1, a0 * b1 + a1 * b0)


def gaussian_conj(a: GaussianInt) -> GaussianInt:
    a0, a1 = _check_pair(a, "a")
    return (a0, -a1)


def gaussian_norm(a: GaussianInt) -> int:
    a0, a1 = _check_pair(a, "a")
    return a0 * a0 + a1 * a1


def gaussian_rotate_90(a: GaussianInt, steps: int = 1) -> GaussianInt:
    """Exact rotation by ``90° * steps`` via multiplication by ``i^steps`` in Z[i]."""
    x, y = _check_pair(a, "a")
    if type(steps) is not int:
        raise ValueError(f"steps must be an integer, got {steps!r}")
    r = steps % 4
    if r == 0:
        return (x, y)
    if r == 1:
        return (-y, x)
    if r == 2:
        return (-x, -y)
    return (y, -x)


def gaussian_to_complex(a: GaussianInt) -> complex:
    a0, a1 = _check_pair(a, "a")
    return _clean_complex(complex(float(a0), float(a1)))


# ---- Eisenstein integers Z[ω] (60° / C_6, 120° / C_3) ----


def eisenstein_add(a: EisensteinInt, b: EisensteinInt) -> EisensteinInt:
    a0, a1 = _check_pair(a, "a")
    b0, b1 = _check_pair(b, "b")
    return (a0 + b0, a1 + b1)


def eisenstein_mul(a: EisensteinInt, b: EisensteinInt) -> EisensteinInt:
    """Multiply ``(a0 + a1*ω)(b0 + b1*ω)`` using ``ω² = -1 - ω``."""
    a0, a1 = _check_pair(a, "a")
    b0, b1 = _check_pair(b, "b")
    return (a0 * b0 - a1 * b1, a0 * b1 + a1 * b0 - a1 * b1)


def eisenstein_conj(a: EisensteinInt) -> EisensteinInt:
    """Conjugate ``a0 + a1*ω`` using ``conj(ω) = ω² = -1 - ω``."""
    a0, a1 = _check_pair(a, "a")
    return (a0 - a1, -a1)


def eisenstein_norm(a: EisensteinInt) -> int:
    """Exact algebraic norm ``N(a0 + a1*ω) = a0² - a0*a1 + a1² >= 0``."""
    a0, a1 = _check_pair(a, "a")
    return a0 * a0 - a0 * a1 + a1 * a1


def eisenstein_rotate_60(a: EisensteinInt, steps: int = 1) -> EisensteinInt:
    """Exact rotation by ``60° * steps`` via multiplication by ``ζ_6 = 1 + ω = -ω²``."""
    x, y = _check_pair(a, "a")
    if type(steps) is not int:
        raise ValueError(f"steps must be an integer, got {steps!r}")
    for _ in range(steps % 6):
        x, y = x - y, x
    return (x, y)


def eisenstein_rotate_120(a: EisensteinInt, steps: int = 1) -> EisensteinInt:
    """Exact rotation by ``120° * steps`` via multiplication by ``ω``."""
    x, y = _check_pair(a, "a")
    if type(steps) is not int:
        raise ValueError(f"steps must be an integer, got {steps!r}")
    for _ in range(steps % 3):
        x, y = -y, x - y
    return (x, y)


def eisenstein_to_complex(a: EisensteinInt) -> complex:
    a0, a1 = _check_pair(a, "a")
    return _clean_complex(complex(a0 - 0.5 * a1, _SQRT3_HALF * a1))


# ---- General n-th roots of unity & cyclic character tables ----


def root_of_unity(n: int, k: int = 1) -> complex:
    """Return ``e^{2πi k / n}`` with exact values on quarter-turns."""
    order = _check_int(n, "n", low=1)
    if type(k) is not int:
        raise ValueError(f"k must be an integer, got {k!r}")
    rem = k % order
    if (4 * rem) % order == 0:
        quarter = (4 * rem) // order
        return (1.0 + 0.0j, 0.0 + 1.0j, -1.0 + 0.0j, 0.0 - 1.0j)[quarter % 4]
    return _clean_complex(cmath.rect(1.0, math.tau * rem / order))


def angle_to_cyclic_order(angle_deg: float, *, max_order: int = 360) -> dict[str, object]:
    """Classify a rational angle in degrees into its cyclic group order and algebraic ring."""
    if isinstance(angle_deg, bool) or not isinstance(angle_deg, (int, float)):
        raise ValueError(f"angle_deg must be a finite real number, got {angle_deg!r}")
    angle = float(angle_deg)
    if not math.isfinite(angle):
        raise ValueError(f"angle_deg must be finite, got {angle_deg!r}")
    limit = _check_int(max_order, "max_order", low=1, high=10_000)

    wrapped = angle % 360.0
    frac = Fraction(wrapped / 360.0).limit_denominator(limit)
    approx_deg = float(frac) * 360.0
    err = min(abs(wrapped - approx_deg), 360.0 - abs(wrapped - approx_deg))
    if err > 1e-9:
        raise ValueError(f"angle_deg={angle_deg} is not a rational multiple of 360° with order <= {limit}")

    order = frac.denominator
    step = frac.numerator % order
    if order in (1, 2):
        ring, symbol = "real", ("1" if order == 1 else "-1")
    elif order == 3:
        ring, symbol = "eisenstein", "ω"
    elif order == 4:
        ring, symbol = "gaussian", "i"
    elif order == 6:
        ring, symbol = "eisenstein", "ζ_6 = -ω² = 1+ω"
    else:
        ring, symbol = "cyclotomic", f"ζ_{order}"

    return {
        "schema": "aoi-group-cyclic-angle/1",
        "angle_deg": _clean_float(wrapped),
        "order": order,
        "step_index": step,
        "ring": ring,
        "generator_symbol": symbol,
        "generator_complex": root_of_unity(order, 1),
    }


def cyclic_phase_group(n: int) -> dict[str, object]:
    """Return C_n as roots of unity, its algebraic ring tag, and full character table."""
    order = _check_int(n, "n", low=1, high=64)
    elements = [root_of_unity(order, k) for k in range(order)]
    char_table = [[root_of_unity(order, j * k) for k in range(order)] for j in range(order)]
    ortho_err = 0.0
    for j in range(order):
        for m in range(order):
            inner = sum(char_table[j][k] * char_table[m][k].conjugate() for k in range(order)) / order
            expected = 1.0 + 0.0j if j == m else 0.0j
            ortho_err = max(ortho_err, abs(inner - expected))

    if order in (1, 2):
        ring = "real"
    elif order == 4:
        ring = "gaussian"
    elif order in (3, 6):
        ring = "eisenstein"
    else:
        ring = "cyclotomic"

    return {
        "schema": "aoi-group-cyclic-phase/1",
        "order": order,
        "angle_step_deg": 360.0 / order,
        "ring": ring,
        "elements": elements,
        "character_table": char_table,
        "orthogonality_error": ortho_err,
    }


# ---- Multi-dimensional C^d: monomial group C_m ≀ S_d and Shephard–Todd G(m, p, d) ----


def _validate_monomial(m: int, elem: dict[str, object]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    order = _check_int(m, "m", low=1, high=128)
    if not isinstance(elem, dict) or "perm" not in elem or "phases" not in elem:
        raise ValueError("monomial element must be a dict with 'perm' and 'phases'")
    perm = validate_permutation(elem["perm"])  # type: ignore[arg-type]
    raw_phases = elem["phases"]
    if isinstance(raw_phases, (str, bytes)) or not isinstance(raw_phases, Sequence):
        raise ValueError("phases must be a sequence of integers")
    if len(raw_phases) != len(perm):
        raise ValueError(f"phases length ({len(raw_phases)}) must match perm degree ({len(perm)})")
    phases: list[int] = []
    for idx, val in enumerate(raw_phases):
        if type(val) is not int:
            raise ValueError(f"phases[{idx}] must be an integer, got {val!r}")
        phases.append(val % order)
    return perm, tuple(phases)


def complex_monomial_identity(m: int, d: int) -> dict[str, tuple[int, ...]]:
    _check_int(m, "m", low=1, high=128)
    dim = _check_int(d, "d", low=1, high=16)
    return {"perm": tuple(range(dim)), "phases": (0,) * dim}


def complex_monomial_compose(
    m: int,
    left: dict[str, object],
    right: dict[str, object],
) -> dict[str, tuple[int, ...]]:
    """Compose two elements of ``C_m ≀ S_d`` matching unitary matrix product ``U(left) @ U(right)``."""
    lp, lph = _validate_monomial(m, left)
    rp, rph = _validate_monomial(m, right)
    if len(lp) != len(rp):
        raise ValueError(f"monomial dimensions must match: {len(lp)} != {len(rp)}")
    perm = compose_perm(lp, rp)
    lp_inv = invert_perm(lp)
    phases = tuple((lph[i] + rph[lp_inv[i]]) % m for i in range(len(lp)))
    return {"perm": perm, "phases": phases}


def complex_monomial_invert(m: int, elem: dict[str, object]) -> dict[str, tuple[int, ...]]:
    """Return the inverse of ``elem`` in ``C_m ≀ S_d`` (matches conjugate transpose ``U†``)."""
    perm, phases = _validate_monomial(m, elem)
    p_inv = invert_perm(perm)
    ph_inv = tuple((-phases[perm[i]]) % m for i in range(len(perm)))
    return {"perm": p_inv, "phases": ph_inv}


def complex_monomial_order(m: int, elem: dict[str, object], *, max_order: int = 4096) -> int:
    """Return the exact operator order using the disjoint permutation cycles.

    A cycle of length L contributes phase exponent S after L applications;
    its block order is L*m/gcd(m,S). The whole operator order is their LCM.
    It need not equal the first return of a particular vector.
    """
    perm, phases = _validate_monomial(m, elem)
    limit = _check_int(max_order, "max_order", low=1)
    _check_int(len(perm), "d", low=1, high=16)
    order = math.lcm(*(
        len(cycle) * m // math.gcd(m, sum(phases[i] for i in cycle))
        for cycle in cycle_decomposition(perm, include_fixed=True)
    ))
    if order > limit:
        raise ValueError(f"monomial element order exceeds max_order={limit}")
    return order


def complex_monomial_matrix(m: int, elem: dict[str, object]) -> list[list[complex]]:
    """Return the d × d unitary monomial matrix representing ``elem`` on C^d."""
    perm, phases = _validate_monomial(m, elem)
    d = len(perm)
    p_inv = invert_perm(perm)
    mat = [[0.0j] * d for _ in range(d)]
    for i in range(d):
        mat[i][p_inv[i]] = root_of_unity(m, phases[i])
    return mat


def complex_monomial_act(
    m: int,
    elem: dict[str, object],
    vec: Sequence[complex],
) -> tuple[complex, ...]:
    """Apply ``elem`` to a vector in C^d: ``(g · z)_i = ζ_m^{phases[i]} * z[perm^{-1}(i)]``."""
    perm, phases = _validate_monomial(m, elem)
    if isinstance(vec, (str, bytes)) or not isinstance(vec, Sequence) or len(vec) != len(perm):
        raise ValueError(f"vec must be a sequence of length {len(perm)}")
    parsed: list[complex] = []
    for idx, val in enumerate(vec):
        if isinstance(val, bool) or not isinstance(val, (int, float, complex)):
            raise ValueError(f"vec[{idx}] must be numeric, got {val!r}")
        z = complex(val)
        if not (math.isfinite(z.real) and math.isfinite(z.imag)):
            raise ValueError(f"vec[{idx}] must be finite, got {val!r}")
        parsed.append(z)
    p_inv = invert_perm(perm)
    return tuple(_clean_complex(root_of_unity(m, phases[i]) * parsed[p_inv[i]]) for i in range(len(perm)))


def complex_monomial_det(m: int, elem: dict[str, object]) -> complex:
    """Return exact determinant ``sgn(perm) * ζ_m^{sum(phases)}``."""
    perm, phases = _validate_monomial(m, elem)
    sign = int(perm_parity(perm)["sign"])
    return _clean_complex(sign * root_of_unity(m, sum(phases)))


def unitary_residual(matrix: Sequence[Sequence[complex]]) -> float:
    """Return ``max_{i,j} |(U† U - I_d)_{ij}|`` for a square complex matrix."""
    d = len(matrix)
    if d == 0 or any(len(row) != d for row in matrix):
        raise ValueError("matrix must be a non-empty square matrix")
    entries = [[complex(value) for value in row] for row in matrix]
    if any(not (math.isfinite(z.real) and math.isfinite(z.imag)) for row in entries for z in row):
        raise ValueError("matrix entries must be finite")
    err = 0.0
    for i in range(d):
        for j in range(d):
            entry = sum(entries[k][i].conjugate() * entries[k][j] for k in range(d))
            if not (math.isfinite(entry.real) and math.isfinite(entry.imag)):
                return math.inf  # finite inputs whose Gram product overflows are not unitary
            expected = 1.0 + 0.0j if i == j else 0.0j
            err = max(err, abs(entry - expected))
    return err


def complex_torus_group(orders: Sequence[int], *, max_order: int = 512) -> dict[str, object]:
    """Build the finite diagonal abelian torus ``C_{n_1} × ... × C_{n_d}`` acting on C^d."""
    if isinstance(orders, (str, bytes)) or not isinstance(orders, Sequence) or not orders:
        raise ValueError("orders must be a non-empty sequence of positive integers")
    ords = tuple(_check_int(v, f"orders[{i}]", low=1, high=64) for i, v in enumerate(orders))
    limit = _check_int(max_order, "max_order", low=1)
    total = math.prod(ords)
    if total > limit:
        raise ValueError(f"torus group order {total} exceeds max_order={limit}")
    elements = [
        {
            "phases": phases,
            "vector": tuple(root_of_unity(n, k) for n, k in zip(ords, phases, strict=True)),
        }
        for phases in itertools.product(*(range(n) for n in ords))
    ]
    return {
        "schema": "aoi-group-complex-torus/1",
        "dimension": len(ords),
        "orders": ords,
        "order": len(elements),
        "is_abelian": True,
        "elements": elements,
    }


def complex_reflection_group(
    m: int,
    p: int,
    d: int,
    *,
    max_order: int = 512,
) -> dict[str, object]:
    """Enumerate the Shephard–Todd complex reflection group ``G(m, p, d) ⊂ U(d)``."""
    order_m = _check_int(m, "m", low=1, high=64)
    div_p = _check_int(p, "p", low=1, high=order_m)
    dim = _check_int(d, "d", low=1, high=6)
    if order_m % div_p != 0:
        raise ValueError(f"p={div_p} must divide m={order_m}")
    limit = _check_int(max_order, "max_order", low=1)

    expected_order = ((order_m**dim) * math.factorial(dim)) // div_p
    if expected_order > limit:
        raise ValueError(f"G({order_m}, {div_p}, {dim}) order {expected_order} exceeds max_order={limit}")

    perms = symmetric_group(dim)
    elements: list[dict[str, tuple[int, ...]]] = []
    for perm in perms:
        for phases in itertools.product(range(order_m), repeat=dim):
            if sum(phases) % div_p == 0:
                elements.append({"perm": perm, "phases": phases})

    is_abelian = all(
        complex_monomial_compose(order_m, a, b) == complex_monomial_compose(order_m, b, a)
        for i, a in enumerate(elements)
        for b in elements[i + 1 :]
    ) if len(elements) <= 72 else (dim == 1 or (dim == 2 and order_m == 1))

    return {
        "schema": "aoi-group-complex-reflection/1",
        "m": order_m,
        "p": div_p,
        "d": dim,
        "order": len(elements),
        "is_abelian": is_abelian,
        "elements": elements,
    }
