"""Cosets, normal subgroups, quotient groups, center, and abelianization (stdlib only).

Reuses permutation validation and subgroup generation from ``grouplib.symmetric``.
All outputs are deterministic (sorted tuples of permutations; identity coset at index 0).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from grouplib.symmetric import (
    DEFAULT_MAX_ORDER,
    _validate_group,
    compose_perm,
    generate_subgroup,
    identity_perm,
    invert_perm,
)

__all__ = (
    "left_cosets",
    "right_cosets",
    "is_normal_subgroup",
    "quotient_group",
    "center",
    "commutator_subgroup",
    "abelianization",
)


def _validate_group_and_subgroup(
    group: Iterable[Sequence[int]],
    subgroup: Iterable[Sequence[int]],
) -> tuple[list[tuple[int, ...]], list[tuple[int, ...]]]:
    grp = _validate_group(group)
    sub = _validate_group(subgroup)
    if len(grp[0]) != len(sub[0]):
        raise ValueError(
            f"group degree ({len(grp[0])}) and subgroup degree ({len(sub[0])}) must match"
        )
    if not set(sub).issubset(set(grp)):
        raise ValueError("subgroup must be a subset of group")
    if len(grp) % len(sub) != 0:
        raise ValueError("subgroup order must divide group order")
    return grp, sub


def left_cosets(
    group: Iterable[Sequence[int]],
    subgroup: Iterable[Sequence[int]],
) -> tuple[tuple[tuple[int, ...], ...], ...]:
    """Return all distinct left cosets ``gH`` as sorted tuples of permutation tuples."""
    grp, sub = _validate_group_and_subgroup(group, subgroup)
    seen: set[tuple[tuple[int, ...], ...]] = set()
    for g in grp:
        coset = tuple(sorted(compose_perm(g, h) for h in sub))
        seen.add(coset)
    return tuple(sorted(seen))


def right_cosets(
    group: Iterable[Sequence[int]],
    subgroup: Iterable[Sequence[int]],
) -> tuple[tuple[tuple[int, ...], ...], ...]:
    """Return all distinct right cosets ``Hg`` as sorted tuples of permutation tuples."""
    grp, sub = _validate_group_and_subgroup(group, subgroup)
    seen: set[tuple[tuple[int, ...], ...]] = set()
    for g in grp:
        coset = tuple(sorted(compose_perm(h, g) for h in sub))
        seen.add(coset)
    return tuple(sorted(seen))


def is_normal_subgroup(
    group: Iterable[Sequence[int]],
    subgroup: Iterable[Sequence[int]],
) -> bool:
    """Return ``True`` iff ``subgroup`` is normal in ``group`` (``gH == Hg`` for all ``g``)."""
    grp, sub = _validate_group_and_subgroup(group, subgroup)
    sub_set = set(sub)
    for g in grp:
        g_inv = invert_perm(g)
        for h in sub:
            if compose_perm(compose_perm(g, h), g_inv) not in sub_set:
                return False
    return True


def quotient_group(
    group: Iterable[Sequence[int]],
    subgroup: Iterable[Sequence[int]],
) -> dict[str, object]:
    """Build the quotient group ``G/N`` for a normal subgroup ``N ◁ G``."""
    grp, sub = _validate_group_and_subgroup(group, subgroup)
    if not is_normal_subgroup(grp, sub):
        raise ValueError("subgroup is not normal in group")

    ident_coset = tuple(sub)
    coset_set: set[tuple[tuple[int, ...], ...]] = {ident_coset}
    for g in grp:
        coset_set.add(tuple(sorted(compose_perm(g, h) for h in sub)))
    others = sorted(c for c in coset_set if c != ident_coset)
    cosets = [ident_coset, *others]

    projection: dict[tuple[int, ...], int] = {}
    for idx, coset in enumerate(cosets):
        for elem in coset:
            projection[elem] = idx

    q_order = len(cosets)
    if len(grp) != len(sub) * q_order:
        raise ValueError("Lagrange order check failed for quotient group")

    table: list[list[int]] = []
    for i in range(q_order):
        rep_i = cosets[i][0]
        row: list[int] = []
        for j in range(q_order):
            rep_j = cosets[j][0]
            prod_idx = projection[compose_perm(rep_i, rep_j)]
            # Directly verify representative independence against left/right shifts.
            for a in cosets[i]:
                if projection[compose_perm(a, rep_j)] != prod_idx:
                    raise ValueError("coset multiplication is not well-defined")
            for b in cosets[j]:
                if projection[compose_perm(rep_i, b)] != prod_idx:
                    raise ValueError("coset multiplication is not well-defined")
            row.append(prod_idx)
        table.append(row)

    element_orders: list[int] = []
    for i in range(q_order):
        cur = i
        steps = 1
        while cur != 0:
            cur = table[cur][i]
            steps += 1
            if steps > q_order:
                raise ValueError("quotient element failed to close at identity coset")
        element_orders.append(steps)

    is_abelian = all(
        table[i][j] == table[j][i] for i in range(q_order) for j in range(i + 1, q_order)
    )
    return {
        "schema": "aoi-quotient-group/1",
        "group_order": len(grp),
        "subgroup_order": len(sub),
        "quotient_order": q_order,
        "cosets": cosets,
        "projection": projection,
        "cayley_table": table,
        "element_orders": element_orders,
        "is_abelian": is_abelian,
    }


def center(group: Iterable[Sequence[int]]) -> list[tuple[int, ...]]:
    """Return the sorted center ``Z(G) = {z ∈ G : zg = gz for all g ∈ G}``."""
    grp = _validate_group(group)
    return [
        z for z in grp if all(compose_perm(z, g) == compose_perm(g, z) for g in grp)
    ]


def commutator_subgroup(
    group: Iterable[Sequence[int]],
    *,
    max_order: int = DEFAULT_MAX_ORDER,
) -> list[tuple[int, ...]]:
    """Return the derived/commutator subgroup ``[G, G] = ⟨ghg⁻¹h⁻¹⟩``."""
    grp = _validate_group(group)
    degree = len(grp[0])
    gens: set[tuple[int, ...]] = {identity_perm(degree)}
    for g in grp:
        g_inv = invert_perm(g)
        for h in grp:
            h_inv = invert_perm(h)
            gens.add(compose_perm(compose_perm(g, h), compose_perm(g_inv, h_inv)))
    return generate_subgroup(sorted(gens), max_order=max_order)["elements"]  # type: ignore[return-value]


def abelianization(
    group: Iterable[Sequence[int]],
    *,
    max_order: int = DEFAULT_MAX_ORDER,
) -> dict[str, object]:
    """Return the abelianization quotient ``G / [G, G]``."""
    grp = _validate_group(group)
    derived = commutator_subgroup(grp, max_order=max_order)
    return quotient_group(grp, derived)
