"""Polyhedral SU(2) binary groups (2T, 2O, 2I), SO(3) rotations (T, O, I), ADE/McKay summary, and spin characters (stdlib only).

Reuses ``su2_from_axis_angle``, ``su2_mul``, ``su2_to_so3``, and ``_mat_inf_diff`` from
``grouplib.representations``.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Sequence

from grouplib.representations import (
    _clean_float,
    _mat_inf_diff,
    su2_from_axis_angle,
    su2_mul,
    su2_to_so3,
)
from grouplib.symmetric import _check_int

__all__ = (
    "binary_tetrahedral_group",
    "binary_octahedral_group",
    "binary_icosahedral_group",
    "polyhedral_rotation_group",
    "ade_mckay_summary",
    "so3_irrep_character",
    "su2_irrep_character",
)

_PHI = (1.0 + math.sqrt(5.0)) * 0.5
_INV_PHI = 1.0 / _PHI
_IDENT_2 = [[1.0 + 0.0j, 0.0j], [0.0j, 1.0 + 0.0j]]
_MINUS_IDENT_2 = [[-1.0 + 0.0j, 0.0j], [0.0j, -1.0 + 0.0j]]
_IDENT_3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def _mat2_key(u: list[list[complex]], digits: int) -> tuple[float, ...]:
    return tuple(
        _clean_float(round(c, digits))
        for row in u
        for z in row
        for c in (z.real, z.imag)
    )


def _mat3_key(r: list[list[float]], digits: int) -> tuple[float, ...]:
    return tuple(_clean_float(round(val, digits)) for row in r for val in row)


def _mat3_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [
        [sum(a[i][m] * b[m][j] for m in range(3)) for j in range(3)]
        for i in range(3)
    ]


def _mat3_det(r: list[list[float]]) -> float:
    return (
        r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1])
        - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
        + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0])
    )


def _mat3_orth_error(r: list[list[float]]) -> float:
    rt = [[r[j][i] for j in range(3)] for i in range(3)]
    prod = _mat3_mul(rt, r)
    return max(abs(prod[i][j] - _IDENT_3[i][j]) for i in range(3) for j in range(3))


def _mat3_order(r: list[list[float]], *, max_order: int = 12) -> int:
    cur = r
    for k in range(1, max_order + 1):
        if max(abs(cur[i][j] - _IDENT_3[i][j]) for i in range(3) for j in range(3)) < 1e-6:
            return k
        cur = _mat3_mul(cur, r)
    raise ValueError(f"SO(3) element order exceeds {max_order}")


def _mat2_order(u: list[list[complex]], *, max_order: int = 20) -> int:
    cur = u
    for k in range(1, max_order + 1):
        if _mat_inf_diff(cur, _IDENT_2) < 1e-6:
            return k
        cur = su2_mul(cur, u)
    raise ValueError(f"SU(2) element order exceeds {max_order}")


def _generate_su2(
    generators: Sequence[list[list[complex]]],
    *,
    expected_order: int,
    digits: int = 6,
) -> list[list[list[complex]]]:
    seen: dict[tuple[float, ...], list[list[complex]]] = {_mat2_key(_IDENT_2, digits): _IDENT_2}
    queue: deque[list[list[complex]]] = deque((_IDENT_2,))
    while queue:
        cur = queue.popleft()
        for g in generators:
            nxt = su2_mul(cur, g)
            key = _mat2_key(nxt, digits)
            if key not in seen:
                if len(seen) >= expected_order:
                    raise ValueError(f"SU(2) subgroup order exceeds expected_order={expected_order}")
                seen[key] = nxt
                queue.append(nxt)
    if len(seen) != expected_order:
        raise ValueError(f"expected SU(2) group order {expected_order}, got {len(seen)}")
    return [seen[k] for k in sorted(seen)]


def _binary_polyhedral(
    family: str,
    ade_type: str,
    expected_order: int,
    so3_order: int,
    generators: Sequence[list[list[complex]]],
) -> dict[str, object]:
    elements = _generate_su2(generators, expected_order=expected_order, digits=6)
    hist: dict[int, int] = {}
    has_minus = False
    for u in elements:
        o = _mat2_order(u)
        hist[o] = hist.get(o, 0) + 1
        if _mat_inf_diff(u, _MINUS_IDENT_2) < 1e-6:
            has_minus = True
    return {
        "schema": "aoi-group-su2-polyhedral/1",
        "family": family,
        "ade_type": ade_type,
        "order": len(elements),
        "so3_order": so3_order,
        "order_histogram": dict(sorted(hist.items())),
        "contains_minus_identity": has_minus,
        "elements": elements,
    }


def binary_tetrahedral_group() -> dict[str, object]:
    """Generate the binary tetrahedral group ``2T ⊂ SU(2)`` (order 24, ADE ``E6``)."""
    gens = (
        su2_from_axis_angle((1.0, 1.0, 1.0), math.tau / 3.0),
        su2_from_axis_angle((1.0, 0.0, 0.0), math.pi),
    )
    return _binary_polyhedral("2T", "E6", 24, 12, gens)


def binary_octahedral_group() -> dict[str, object]:
    """Generate the binary octahedral group ``2O ⊂ SU(2)`` (order 48, ADE ``E7``)."""
    gens = (
        su2_from_axis_angle((1.0, 1.0, 1.0), math.tau / 3.0),
        su2_from_axis_angle((0.0, 0.0, 1.0), math.tau / 4.0),
    )
    return _binary_polyhedral("2O", "E7", 48, 24, gens)


def binary_icosahedral_group() -> dict[str, object]:
    """Generate the binary icosahedral group ``2I ⊂ SU(2)`` (order 120, ADE ``E8``)."""
    gens = (
        su2_from_axis_angle((1.0, 1.0, 1.0), math.tau / 3.0),
        su2_from_axis_angle((_INV_PHI, 1.0, 0.0), math.tau / 5.0),
    )
    return _binary_polyhedral("2I", "E8", 120, 60, gens)


def polyhedral_rotation_group(name: str) -> dict[str, object]:
    """Project ``2T/2O/2I`` via the 2-to-1 double cover ``SU(2) -> SO(3)`` to ``T/O/I``."""
    if not isinstance(name, str) or name not in ("T", "O", "I"):
        raise ValueError(f"unknown polyhedral group {name!r}; choose from T, O, I")
    if name == "T":
        binary = binary_tetrahedral_group()
        iso = "A4"
    elif name == "O":
        binary = binary_octahedral_group()
        iso = "S4"
    else:
        binary = binary_icosahedral_group()
        iso = "A5"

    so3_map: dict[tuple[float, ...], list[list[float]]] = {}
    max_orth = 0.0
    max_det = 0.0
    for u in binary["elements"]:  # type: ignore[union-attr]
        rot = su2_to_so3(u)
        max_orth = max(max_orth, _mat3_orth_error(rot))
        max_det = max(max_det, abs(_mat3_det(rot) - 1.0))
        key = _mat3_key(rot, 6)
        if key not in so3_map:
            so3_map[key] = rot

    expected = int(binary["so3_order"])  # type: ignore[arg-type]
    if len(so3_map) != expected:
        raise ValueError(f"expected SO(3) order {expected} for {name}, got {len(so3_map)}")
    elements = [so3_map[k] for k in sorted(so3_map)]
    hist: dict[int, int] = {}
    for rot in elements:
        o = _mat3_order(rot)
        hist[o] = hist.get(o, 0) + 1

    return {
        "schema": "aoi-group-so3-polyhedral/1",
        "name": name,
        "isomorphic_to": iso,
        "double_cover_family": f"2{name}",
        "order": len(elements),
        "double_cover_order": int(binary["order"]),  # type: ignore[arg-type]
        "order_histogram": dict(sorted(hist.items())),
        "max_orthogonality_error": max_orth,
        "max_det_error": max_det,
        "elements": elements,
    }


def ade_mckay_summary(name: str, *, n: int | None = None) -> dict[str, object]:
    """Return McKay ADE classification metadata for finite subgroups of ``SU(2)``."""
    if not isinstance(name, str) or name not in ("2C", "2D", "2T", "2O", "2I"):
        raise ValueError(f"unknown ADE binary family {name!r}; choose from 2C, 2D, 2T, 2O, 2I")
    if name == "2C":
        order_n = _check_int(n, "n", low=2, high=1024)
        return {
            "schema": "aoi-ade-mckay/1",
            "family": "2C",
            "n": order_n,
            "ade_type": f"A{order_n - 1}",
            "rank": order_n - 1,
            "order": order_n,
            "so3_order": order_n if order_n % 2 == 0 else None,
            "coxeter_number": order_n,
        }
    if name == "2D":
        order_n = _check_int(n, "n", low=2, high=1024)
        return {
            "schema": "aoi-ade-mckay/1",
            "family": "2D",
            "n": order_n,
            "ade_type": f"D{order_n + 2}",
            "rank": order_n + 2,
            "order": 4 * order_n,
            "so3_order": 2 * order_n,
            "coxeter_number": 2 * order_n,
        }
    specs = {
        "2T": ("E6", 6, 24, 12, 12),
        "2O": ("E7", 7, 48, 24, 18),
        "2I": ("E8", 8, 120, 60, 30),
    }
    ade_type, rank, order, so3_order, coxeter = specs[name]
    return {
        "schema": "aoi-ade-mckay/1",
        "family": name,
        "n": None,
        "ade_type": ade_type,
        "rank": rank,
        "order": order,
        "so3_order": so3_order,
        "coxeter_number": coxeter,
    }


def _check_real(val: object, name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a finite real number, got {val!r}")
    out = float(val)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite, got {val!r}")
    return out


def su2_irrep_character(two_j: int, theta_rad: float) -> float:
    """Return spin-``j = two_j / 2`` irreducible character ``χ_j(θ) = sin((2j+1)θ/2) / sin(θ/2)``."""
    k = _check_int(two_j, "two_j", low=0, high=200)
    theta = _check_real(theta_rad, "theta_rad")
    half = 0.5 * theta
    denom = math.sin(half)
    if abs(denom) < 1e-12:
        sign = -1.0 if (math.cos(half) < 0.0 and (k % 2 == 1)) else 1.0
        return _clean_float(sign * (k + 1))
    return _clean_float(math.sin((k + 1) * half) / denom)


def so3_irrep_character(l: int, theta_rad: float) -> float:
    """Return integer-``l`` SO(3) irreducible character ``χ_l(θ) = sin((l+1/2)θ) / sin(θ/2)``."""
    ang_l = _check_int(l, "l", low=0, high=100)
    return su2_irrep_character(2 * ang_l, theta_rad)
