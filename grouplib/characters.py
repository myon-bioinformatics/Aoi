"""Finite-group character tables, orthogonality verification, and irrep decomposition (stdlib only).

Reuses ``root_of_unity`` from ``grouplib.cyclotomic``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

from grouplib.cyclotomic import root_of_unity

__all__ = (
    "verify_character_table",
    "character_table",
    "decompose_representation",
    "tensor_product_character",
)


def _check_complex_entry(val: object, name: str) -> complex:
    if isinstance(val, bool) or not isinstance(val, (int, float, complex)):
        raise ValueError(f"{name} must be numeric, got {val!r}")
    z = complex(val)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        raise ValueError(f"{name} must be finite, got {val!r}")
    return z


def verify_character_table(table: Mapping[str, object]) -> dict[str, object]:
    """Verify row/column Schur orthogonality and ``sum d_i^2 == |G|`` for a character table."""
    if not isinstance(table, Mapping):
        raise ValueError("table must be a mapping")
    class_sizes_raw = table.get("class_sizes")
    chars_raw = table.get("characters")
    if isinstance(class_sizes_raw, (str, bytes)) or not isinstance(class_sizes_raw, Sequence) or not class_sizes_raw:
        raise ValueError("table['class_sizes'] must be a non-empty sequence of positive integers")
    class_sizes: list[int] = []
    for idx, s in enumerate(class_sizes_raw):
        if type(s) is not int or s < 1:
            raise ValueError(f"class_sizes[{idx}] must be a positive integer, got {s!r}")
        class_sizes.append(s)
    order = sum(class_sizes)
    n_cls = len(class_sizes)

    if isinstance(chars_raw, (str, bytes)) or not isinstance(chars_raw, Sequence) or len(chars_raw) != n_cls:
        raise ValueError("table['characters'] must be a square matrix matching len(class_sizes)")
    chars: list[list[complex]] = []
    for i, row in enumerate(chars_raw):
        if isinstance(row, (str, bytes)) or not isinstance(row, Sequence) or len(row) != n_cls:
            raise ValueError(f"characters[{i}] must have length {n_cls}")
        chars.append([_check_complex_entry(v, f"characters[{i}][{j}]") for j, v in enumerate(row)])

    first_err = 0.0
    for i in range(n_cls):
        for j in range(n_cls):
            inner = sum(class_sizes[k] * chars[i][k] * chars[j][k].conjugate() for k in range(n_cls)) / order
            expected = 1.0 + 0.0j if i == j else 0.0j
            first_err = max(first_err, abs(inner - expected))

    second_err = 0.0
    for k in range(n_cls):
        for m in range(n_cls):
            inner = sum(chars[i][k] * chars[i][m].conjugate() for i in range(n_cls))
            expected = complex(order / class_sizes[k], 0.0) if k == m else 0.0j
            second_err = max(second_err, abs(inner - expected))

    dims_raw = [chars[i][0] for i in range(n_cls)]
    dims_int_ok = all(abs(d.imag) < 1e-11 and d.real > 0.5 and abs(d.real - round(d.real)) < 1e-11 for d in dims_raw)
    dim_sum = sum(round(d.real) ** 2 for d in dims_raw) if dims_int_ok else -1
    dimension_sum_ok = dims_int_ok and dim_sum == order
    ok = dimension_sum_ok and first_err < 1e-11 and second_err < 1e-11
    return {
        "schema": "aoi-character-table-check/1",
        "order": order,
        "first_orthogonality_error": first_err,
        "second_orthogonality_error": second_err,
        "dimension_sum_ok": dimension_sum_ok,
        "ok": ok,
    }


def _cyclic_table(name: str, order: int, class_names: tuple[str, ...], irrep_names: tuple[str, ...]) -> dict[str, object]:
    return {
        "name": name,
        "class_names": class_names,
        "class_sizes": (1,) * order,
        "irrep_names": irrep_names,
        "characters": [[root_of_unity(order, j * k) for k in range(order)] for j in range(order)],
        "is_abelian": True,
    }


def _raw_tables() -> dict[str, dict[str, object]]:
    w1 = root_of_unity(3, 1)
    w2 = root_of_unity(3, 2)
    return {
        "C3": _cyclic_table("C3", 3, ("E", "C3", "C3^2"), ("A", "E1", "E2")),
        "C4": _cyclic_table("C4", 4, ("E", "C4", "C2", "C4^3"), ("A", "B", "E1", "E2")),
        "C6": _cyclic_table("C6", 6, ("E", "C6", "C3", "C2", "C3^2", "C6^5"), ("A", "B", "E1a", "E1b", "E2a", "E2b")),
        "D3": {
            "name": "D3",
            "class_names": ("E", "2C3", "3s"),
            "class_sizes": (1, 2, 3),
            "irrep_names": ("A1", "A2", "E"),
            "characters": [
                [1, 1, 1],
                [1, 1, -1],
                [2, -1, 0],
            ],
            "is_abelian": False,
        },
        "D4": {
            "name": "D4",
            "class_names": ("E", "C2", "2C4", "2C2'", "2C2''"),
            "class_sizes": (1, 1, 2, 2, 2),
            "irrep_names": ("A1", "A2", "B1", "B2", "E"),
            "characters": [
                [1, 1, 1, 1, 1],
                [1, 1, 1, -1, -1],
                [1, 1, -1, 1, -1],
                [1, 1, -1, -1, 1],
                [2, -2, 0, 0, 0],
            ],
            "is_abelian": False,
        },
        "Q8": {
            "name": "Q8",
            "class_names": ("1", "-1", "2i", "2j", "2k"),
            "class_sizes": (1, 1, 2, 2, 2),
            "irrep_names": ("A1", "A2", "B1", "B2", "E"),
            "characters": [
                [1, 1, 1, 1, 1],
                [1, 1, 1, -1, -1],
                [1, 1, -1, 1, -1],
                [1, 1, -1, -1, 1],
                [2, -2, 0, 0, 0],
            ],
            "is_abelian": False,
        },
        "D6": {
            "name": "D6",
            "class_names": ("E", "C2", "2C3", "2C6", "3C2'", "3C2''"),
            "class_sizes": (1, 1, 2, 2, 3, 3),
            "irrep_names": ("A1", "A2", "B1", "B2", "E1", "E2"),
            "characters": [
                [1, 1, 1, 1, 1, 1],
                [1, 1, 1, 1, -1, -1],
                [1, -1, 1, -1, 1, -1],
                [1, -1, 1, -1, -1, 1],
                [2, -2, -1, 1, 0, 0],
                [2, 2, -1, -1, 0, 0],
            ],
            "is_abelian": False,
        },
        "A4": {
            "name": "A4",
            "class_names": ("E", "3C2", "4C3", "4C3^2"),
            "class_sizes": (1, 3, 4, 4),
            "irrep_names": ("A", "E1", "E2", "T"),
            "characters": [
                [1, 1, 1, 1],
                [1, 1, w1, w2],
                [1, 1, w2, w1],
                [3, -1, 0, 0],
            ],
            "is_abelian": False,
        },
        "S4": {
            "name": "S4",
            "class_names": ("E", "6C2", "8C3", "6C4", "3C2'"),
            "class_sizes": (1, 6, 8, 6, 3),
            "irrep_names": ("A1", "A2", "E", "T1", "T2"),
            "characters": [
                [1, 1, 1, 1, 1],
                [1, -1, 1, -1, 1],
                [2, 0, -1, 0, 2],
                [3, -1, 0, 1, -1],
                [3, 1, 0, -1, -1],
            ],
            "is_abelian": False,
        },
    }


def character_table(name: str) -> dict[str, object]:
    """Return a verified character table for ``C3, C4, C6, D3, D4, D6, Q8, A4, S4``."""
    tables = _raw_tables()
    if not isinstance(name, str) or name not in tables:
        known = ", ".join(sorted(tables))
        raise ValueError(f"unknown group {name!r}; choose from {known}")
    raw = tables[name]
    chars = [[complex(v) for v in row] for row in raw["characters"]]  # type: ignore[union-attr]
    class_sizes = tuple(raw["class_sizes"])  # type: ignore[arg-type]
    out: dict[str, object] = {
        "schema": "aoi-character-table/1",
        "name": raw["name"],
        "order": sum(class_sizes),
        "class_names": tuple(raw["class_names"]),  # type: ignore[arg-type]
        "class_sizes": class_sizes,
        "irrep_names": tuple(raw["irrep_names"]),  # type: ignore[arg-type]
        "characters": chars,
        "dimensions": tuple(round(row[0].real) for row in chars),
        "is_abelian": bool(raw["is_abelian"]),
    }
    check = verify_character_table(out)
    out["first_orthogonality_error"] = check["first_orthogonality_error"]
    out["second_orthogonality_error"] = check["second_orthogonality_error"]
    out["ok"] = check["ok"]
    if not check["ok"]:
        raise ValueError(f"internal character table verification failed for {name}")
    return out


def decompose_representation(
    table: Mapping[str, object],
    character: Sequence[complex],
) -> dict[str, object]:
    """Decompose a finite-group character into non-negative integer irrep multiplicities."""
    check = verify_character_table(table)
    if not check["ok"]:
        raise ValueError("table failed Schur orthogonality verification")
    class_sizes = list(table["class_sizes"])  # type: ignore[arg-type]
    irrep_names = list(table["irrep_names"])  # type: ignore[arg-type]
    chars = [[complex(v) for v in row] for row in table["characters"]]  # type: ignore[union-attr]
    n_cls = len(class_sizes)
    if isinstance(character, (str, bytes)) or not isinstance(character, Sequence) or len(character) != n_cls:
        raise ValueError(f"character must be a sequence of length {n_cls}")
    chi = [_check_complex_entry(v, f"character[{k}]") for k, v in enumerate(character)]
    order = sum(class_sizes)

    multiplicities: dict[str, int] = {}
    max_int_err = 0.0
    for idx, irrep in enumerate(irrep_names):
        m_val = sum(class_sizes[k] * chi[k] * chars[idx][k].conjugate() for k in range(n_cls)) / order
        if abs(m_val.imag) > 1e-9:
            raise ValueError(f"non-real multiplicity {m_val!r} for irrep {irrep}")
        rounded = round(m_val.real)
        err = abs(m_val - rounded)
        max_int_err = max(max_int_err, err)
        if rounded < 0 or err > 1e-9:
            raise ValueError(f"invalid multiplicity {m_val!r} for irrep {irrep}")
        if rounded > 0:
            multiplicities[irrep] = rounded

    reconstructed = [
        sum(multiplicities.get(irrep_names[idx], 0) * chars[idx][k] for idx in range(n_cls))
        for k in range(n_cls)
    ]
    recon_err = max(abs(reconstructed[k] - chi[k]) for k in range(n_cls))
    dim = round(chi[0].real)
    return {
        "schema": "aoi-irrep-decomposition/1",
        "multiplicities": multiplicities,
        "integrality_error": max_int_err,
        "dimension": dim,
        "reconstructed_error": recon_err,
    }


def tensor_product_character(
    table: Mapping[str, object],
    irrep_a: str,
    irrep_b: str,
) -> dict[str, object]:
    """Compute the pointwise product of two named irreps and decompose it into irreps."""
    irrep_names = list(table["irrep_names"])  # type: ignore[arg-type]
    if irrep_a not in irrep_names:
        raise ValueError(f"unknown irrep {irrep_a!r}")
    if irrep_b not in irrep_names:
        raise ValueError(f"unknown irrep {irrep_b!r}")
    chars = [[complex(v) for v in row] for row in table["characters"]]  # type: ignore[union-attr]
    row_a = chars[irrep_names.index(irrep_a)]
    row_b = chars[irrep_names.index(irrep_b)]
    prod = [a * b for a, b in zip(row_a, row_b, strict=True)]
    decomp = decompose_representation(table, prod)
    return {
        "schema": "aoi-tensor-product/1",
        "irrep_a": irrep_a,
        "irrep_b": irrep_b,
        "character": prod,
        "multiplicities": decomp["multiplicities"],
        "dimension": decomp["dimension"],
    }
