"""Finite permutation groups, actions, Burnside counting, and homomorphisms (stdlib only).

Permutations act on ``{0, 1, ..., n-1}`` in tuple form: ``perm[i]`` is the image of ``i``.
Composition uses standard function order: ``compose_perm(left, right)[i] == left[right[i]]``.
"""

from __future__ import annotations

import itertools
import math
from collections import deque
from collections.abc import Iterable, Mapping, Sequence

MAX_DEGREE = 128
MAX_SYMMETRIC_N = 6
DEFAULT_MAX_ORDER = 5040

__all__ = (
    "MAX_DEGREE",
    "MAX_SYMMETRIC_N",
    "DEFAULT_MAX_ORDER",
    "validate_permutation",
    "identity_perm",
    "compose_perm",
    "invert_perm",
    "cycle_decomposition",
    "cycle_type",
    "perm_order",
    "perm_parity",
    "generate_subgroup",
    "cyclic_group",
    "dihedral_group",
    "symmetric_group",
    "alternating_group",
    "cayley_table",
    "conjugacy_classes",
    "generator_tuple_orbits",
    "group_action_orbit",
    "group_action_stabilizer",
    "orbit_stabilizer_check",
    "burnside_orbit_count",
    "is_homomorphism",
    "permutation_matrix",
    "permutation_character",
)


def _check_int(value: object, name: str, *, low: int, high: int | None = None) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if value < low or (high is not None and value > high):
        bound = f"[{low}, {high}]" if high is not None else f">= {low}"
        raise ValueError(f"{name} must be in {bound}, got {value}")
    return value


def validate_permutation(perm: Sequence[int]) -> tuple[int, ...]:
    """Validate and return a permutation tuple on ``0..n-1``."""
    if isinstance(perm, (str, bytes)) or not isinstance(perm, Sequence):
        raise ValueError("permutation must be a non-empty sequence of integers")
    n = len(perm)
    if n < 1 or n > MAX_DEGREE:
        raise ValueError(f"permutation degree must be in [1, {MAX_DEGREE}], got {n}")
    out: list[int] = []
    seen = [False] * n
    for idx, val in enumerate(perm):
        if type(val) is not int:
            raise ValueError(f"permutation[{idx}] must be an integer, got {val!r}")
        if val < 0 or val >= n or seen[val]:
            raise ValueError(f"permutation must be a bijection on 0..{n - 1}, got {tuple(perm)!r}")
        seen[val] = True
        out.append(val)
    return tuple(out)


def _validate_group(elements: Iterable[Sequence[int]]) -> list[tuple[int, ...]]:
    """Validate a non-empty finite closed permutation group and return sorted elements."""
    raw = [validate_permutation(p) for p in elements]
    if not raw:
        raise ValueError("group elements must be non-empty")
    degree = len(raw[0])
    if any(len(p) != degree for p in raw):
        raise ValueError("all group elements must share the same degree")
    uniq = sorted(set(raw))
    if len(uniq) != len(raw):
        raise ValueError("group elements must be unique")
    elem_set = set(uniq)
    ident = identity_perm(degree)
    if ident not in elem_set:
        raise ValueError("group must contain the identity permutation")
    for g in uniq:
        if invert_perm(g) not in elem_set:
            raise ValueError(f"group is missing inverse of {g!r}")
    for a in uniq:
        for b in uniq:
            if compose_perm(a, b) not in elem_set:
                raise ValueError(f"group is not closed under composition: {a!r} o {b!r}")
    return uniq


def identity_perm(n: int) -> tuple[int, ...]:
    """Return the identity permutation on ``0..n-1``."""
    deg = _check_int(n, "n", low=1, high=MAX_DEGREE)
    return tuple(range(deg))


def compose_perm(left: Sequence[int], right: Sequence[int]) -> tuple[int, ...]:
    """Return ``left o right`` where ``(left o right)(i) = left[right[i]]``."""
    a = validate_permutation(left)
    b = validate_permutation(right)
    if len(a) != len(b):
        raise ValueError(f"permutation degrees must match: {len(a)} != {len(b)}")
    return tuple(a[b[i]] for i in range(len(a)))


def invert_perm(perm: Sequence[int]) -> tuple[int, ...]:
    """Return the inverse permutation ``p^{-1}``."""
    p = validate_permutation(perm)
    inv = [0] * len(p)
    for i, target in enumerate(p):
        inv[target] = i
    return tuple(inv)


def cycle_decomposition(perm: Sequence[int], *, include_fixed: bool = False) -> list[tuple[int, ...]]:
    """Return disjoint cycles, each starting at its minimum element, sorted ascending."""
    if type(include_fixed) is not bool:
        raise ValueError("include_fixed must be bool")
    p = validate_permutation(perm)
    visited = [False] * len(p)
    cycles: list[tuple[int, ...]] = []
    for start in range(len(p)):
        if visited[start]:
            continue
        cur = start
        cyc: list[int] = []
        while not visited[cur]:
            visited[cur] = True
            cyc.append(cur)
            cur = p[cur]
        if include_fixed or len(cyc) > 1:
            cycles.append(tuple(cyc))
    cycles.sort(key=lambda c: c[0])
    return cycles


def cycle_type(perm: Sequence[int]) -> tuple[int, ...]:
    """Return descending tuple of all cycle lengths (including 1-cycles), summing to degree."""
    cycles = cycle_decomposition(perm, include_fixed=True)
    return tuple(sorted((len(c) for c in cycles), reverse=True))


def perm_order(perm: Sequence[int]) -> int:
    """Return the group-theoretic order of ``perm`` (LCM of cycle lengths)."""
    return math.lcm(*cycle_type(perm))


def perm_parity(perm: Sequence[int]) -> dict[str, int | bool]:
    """Return transposition count, sign (+1/-1), and evenness of ``perm``."""
    transpositions = sum(length - 1 for length in cycle_type(perm))
    sign = 1 if transpositions % 2 == 0 else -1
    return {
        "transposition_count": transpositions,
        "sign": sign,
        "is_even": sign == 1,
    }


def generate_subgroup(
    generators: Iterable[Sequence[int]],
    *,
    max_order: int = DEFAULT_MAX_ORDER,
) -> dict[str, object]:
    """Generate the finite subgroup closed under composition and inversion via BFS."""
    limit = _check_int(max_order, "max_order", low=1)
    gens = [validate_permutation(g) for g in generators]
    if not gens:
        raise ValueError("generators must be non-empty")
    degree = len(gens[0])
    if any(len(g) != degree for g in gens):
        raise ValueError("all generators must share the same degree")

    step_set: list[tuple[int, ...]] = []
    seen_steps: set[tuple[int, ...]] = set()
    for g in gens:
        for cand in (g, invert_perm(g)):
            if cand not in seen_steps:
                seen_steps.add(cand)
                step_set.append(cand)

    ident = identity_perm(degree)
    seen: set[tuple[int, ...]] = {ident}
    queue: deque[tuple[int, ...]] = deque((ident,))
    while queue:
        cur = queue.popleft()
        for step in step_set:
            nxt = compose_perm(cur, step)
            if nxt not in seen:
                if len(seen) >= limit:
                    raise ValueError(f"subgroup order exceeds max_order={limit}")
                seen.add(nxt)
                queue.append(nxt)

    elements = sorted(seen)
    is_abelian = all(
        compose_perm(a, b) == compose_perm(b, a)
        for i, a in enumerate(elements)
        for b in elements[i + 1 :]
    )
    return {
        "schema": "aoi-group-subgroup/1",
        "degree": degree,
        "order": len(elements),
        "elements": elements,
        "is_abelian": is_abelian,
    }


def cyclic_group(n: int) -> list[tuple[int, ...]]:
    """Return the cyclic group C_n acting on n points."""
    deg = _check_int(n, "n", low=1, high=64)
    return [tuple((i + k) % deg for i in range(deg)) for k in range(deg)]


def dihedral_group(n: int) -> list[tuple[int, ...]]:
    """Return the dihedral group D_n (order 2n) acting on the n vertices of a regular n-gon."""
    deg = _check_int(n, "n", low=3, high=32)
    rot = tuple((i + 1) % deg for i in range(deg))
    refl = tuple((deg - 1 - i) for i in range(deg))
    return generate_subgroup((rot, refl), max_order=2 * deg)["elements"]  # type: ignore[return-value]


def symmetric_group(n: int) -> list[tuple[int, ...]]:
    """Return the full symmetric group S_n (order n!, 1 <= n <= MAX_SYMMETRIC_N)."""
    deg = _check_int(n, "n", low=1, high=MAX_SYMMETRIC_N)
    return [tuple(p) for p in itertools.permutations(range(deg))]


def alternating_group(n: int) -> list[tuple[int, ...]]:
    """Return the alternating group A_n of even permutations in S_n."""
    return [p for p in symmetric_group(n) if perm_parity(p)["is_even"]]


def cayley_table(elements: Iterable[Sequence[int]]) -> dict[str, object]:
    """Return the indexed multiplication table and abelian flag of a finite permutation group."""
    group = _validate_group(elements)
    index = {g: i for i, g in enumerate(group)}
    table = [[index[compose_perm(a, b)] for b in group] for a in group]
    order = len(group)
    is_abelian = all(table[i][j] == table[j][i] for i in range(order) for j in range(i + 1, order))
    return {
        "schema": "aoi-group-cayley/1",
        "order": order,
        "elements": group,
        "table": table,
        "is_abelian": is_abelian,
    }


def conjugacy_classes(elements: Iterable[Sequence[int]]) -> list[list[tuple[int, ...]]]:
    """Partition a finite permutation group into conjugacy classes ``{g x g^{-1}}``."""
    group = _validate_group(elements)
    inverses = [invert_perm(g) for g in group]
    remaining = set(group)
    classes: list[list[tuple[int, ...]]] = []
    for x in group:
        if x not in remaining:
            continue
        cls = sorted({compose_perm(compose_perm(g, x), g_inv) for g, g_inv in zip(group, inverses, strict=True)})
        remaining.difference_update(cls)
        classes.append(cls)
    classes.sort(key=lambda c: (len(c), c[0]))
    return classes


def generator_tuple_orbits(
    generators: Iterable[Sequence[int]],
    items: Iterable[Sequence[int]] | None = None,
    *,
    unordered: bool = False,
    max_items: int = 16384,
    max_steps: int = 1_000_000,
) -> list[list[tuple[int, ...]]]:
    """Partition a finite tuple domain under the supplied permutation generators.

    With no items, the domain consists of the degree's singleton tuples.
    Otherwise every item must be a unique nonempty tuple of the same length,
    with entries in the permutation's domain. Repeated coordinates (loops)
    are valid. Ordered tuples are the default; unordered=True explicitly
    identifies coordinate permutations by sorting, and rejects duplicate
    representatives rather than losing occurrences. The supplied tuple
    domain must be closed under every generator, or no partition is returned.

    Only the induced action on these tuples is explored, not the full group.
    Forward generator steps suffice: a permutation of a finite closed
    domain has its inverse among its positive powers. Both input sizes and
    traversal steps are bounded; a limit raises rather than returning a
    truncated partition. For the trivial group supply identity_perm(n).
    """
    limit = _check_int(max_items, "max_items", low=1)
    budget = _check_int(max_steps, "max_steps", low=1)
    if type(unordered) is not bool:
        raise ValueError("unordered must be bool")

    steps: set[tuple[int, ...]] = set()
    degree = None
    try:
        supplied = iter(generators)
    except TypeError as exc:
        raise ValueError("generators must be iterable") from exc
    for index, gen in enumerate(supplied):
        if index >= budget:
            raise ValueError(f"generator input exceeds max_steps={budget}")
        perm = validate_permutation(gen)
        if degree is None:
            degree = len(perm)
        elif len(perm) != degree:
            raise ValueError("all generators must share the same degree")
        steps.add(perm)
    if degree is None:
        raise ValueError("generators must be non-empty; supply the identity for the trivial group")

    def canonical(values):
        return tuple(sorted(values)) if unordered else tuple(values)

    universe: set[tuple[int, ...]] = set()
    arity = None
    domain = ((point,) for point in range(degree)) if items is None else items
    try:
        supplied_items = iter(domain)
    except TypeError as exc:
        raise ValueError("action items must be iterable") from exc
    for index, item in enumerate(supplied_items):
        if index >= limit:
            raise ValueError(f"tuple domain exceeds max_items={limit}")
        if isinstance(item, (str, bytes)) or not isinstance(item, Sequence):
            raise ValueError("action item must be a sequence of domain indices")
        if not 1 <= len(item) <= MAX_DEGREE:
            raise ValueError(f"action tuple arity must be in [1, {MAX_DEGREE}]")
        if arity is None:
            arity = len(item)
        elif len(item) != arity:
            raise ValueError("all action tuples must have the same arity")
        for point in item:
            _check_int(point, "tuple point", low=0, high=degree - 1)
        value = canonical(item)
        if value in universe:
            raise ValueError("action items must be unique after the requested normalization")
        universe.add(value)

    if len(universe) * len(steps) > budget:
        raise ValueError(f"tuple action exceeds max_steps={budget}")
    remaining = set(universe)
    partitions = []
    sorted_steps = sorted(steps)
    for seed in sorted(universe):
        if seed not in remaining:
            continue
        remaining.remove(seed)
        queue = deque((seed,))
        orbit = [seed]
        while queue:
            current = queue.popleft()
            for gen in sorted_steps:
                target = canonical(gen[point] for point in current)
                if target not in universe:
                    raise ValueError(f"tuple domain is not closed: {current!r} maps to {target!r}")
                if target in remaining:
                    remaining.remove(target)
                    orbit.append(target)
                    queue.append(target)
        partitions.append(sorted(orbit))
    return partitions


def group_action_orbit(elements: Iterable[Sequence[int]], point: int) -> list[int]:
    """Return the sorted orbit ``{g(point) : g in G}``."""
    group = _validate_group(elements)
    degree = len(group[0])
    pt = _check_int(point, "point", low=0, high=degree - 1)
    return sorted({g[pt] for g in group})


def group_action_stabilizer(elements: Iterable[Sequence[int]], point: int) -> list[tuple[int, ...]]:
    """Return the stabilizer subgroup ``{g in G : g(point) == point}``."""
    group = _validate_group(elements)
    degree = len(group[0])
    pt = _check_int(point, "point", low=0, high=degree - 1)
    return [g for g in group if g[pt] == pt]


def orbit_stabilizer_check(elements: Iterable[Sequence[int]], point: int) -> dict[str, object]:
    """Verify the Orbit-Stabilizer identity ``|G| == |Orb(x)| * |Stab(x)|``."""
    group = _validate_group(elements)
    orb = group_action_orbit(group, point)
    stab = group_action_stabilizer(group, point)
    product = len(orb) * len(stab)
    return {
        "order": len(group),
        "point": point,
        "orbit_size": len(orb),
        "stabilizer_size": len(stab),
        "product": product,
        "ok": len(group) == product,
    }


def burnside_orbit_count(
    elements: Iterable[Sequence[int]],
    *,
    colors: int | None = None,
) -> dict[str, object]:
    """Count orbits on points (colors=None) or k-colorings via Burnside's lemma."""
    group = _validate_group(elements)
    order = len(group)
    if colors is None:
        total = sum(permutation_character(g) for g in group)
        if total % order != 0:
            raise RuntimeError("Burnside sum is not divisible by group order")
        return {
            "schema": "aoi-group-burnside/1",
            "mode": "points",
            "order": order,
            "colors": None,
            "fixed_point_sum": total,
            "orbit_count": total // order,
        }
    k = _check_int(colors, "colors", low=1, high=64)
    total = sum(k ** len(cycle_type(g)) for g in group)
    if total % order != 0:
        raise RuntimeError("Polya/Burnside coloring sum is not divisible by group order")
    return {
        "schema": "aoi-group-burnside/1",
        "mode": "colorings",
        "order": order,
        "colors": k,
        "fixed_point_sum": total,
        "orbit_count": total // order,
    }


def is_homomorphism(
    domain_elements: Iterable[Sequence[int]],
    mapping: Mapping[Sequence[int], Sequence[int]],
) -> dict[str, object]:
    """Check whether ``mapping`` is a group homomorphism ``G -> S_m`` on all pairs."""
    group = _validate_group(domain_elements)
    normalized: dict[tuple[int, ...], tuple[int, ...]] = {}
    for key, val in mapping.items():
        k = validate_permutation(key)
        v = validate_permutation(val)
        normalized[k] = v

    missing = [g for g in group if g not in normalized]
    if missing:
        raise ValueError(f"mapping is missing domain elements, e.g. {missing[0]!r}")

    images = [normalized[g] for g in group]
    codomain_deg = len(images[0])
    if any(len(img) != codomain_deg for img in images):
        raise ValueError("all mapping images must share the same codomain degree")

    counterexample = None
    for a in group:
        for b in group:
            lhs = normalized[compose_perm(a, b)]
            rhs = compose_perm(normalized[a], normalized[b])
            if lhs != rhs:
                counterexample = {"a": a, "b": b, "phi_ab": lhs, "phi_a_phi_b": rhs}
                break
        if counterexample is not None:
            break

    cod_ident = identity_perm(codomain_deg)
    kernel = [g for g in group if normalized[g] == cod_ident]
    image_set = sorted(set(images))
    return {
        "schema": "aoi-group-homomorphism/1",
        "ok": counterexample is None,
        "domain_order": len(group),
        "kernel_order": len(kernel),
        "image_order": len(image_set),
        "counterexample": counterexample,
    }


def permutation_matrix(perm: Sequence[int]) -> list[list[int]]:
    """Return the n x n permutation matrix P with ``P[perm[i]][i] = 1``."""
    p = validate_permutation(perm)
    n = len(p)
    mat = [[0] * n for _ in range(n)]
    for col, row in enumerate(p):
        mat[row][col] = 1
    return mat


def permutation_character(perm: Sequence[int]) -> int:
    """Return the trace of the permutation matrix (count of fixed points)."""
    p = validate_permutation(perm)
    return sum(1 for i, target in enumerate(p) if i == target)
