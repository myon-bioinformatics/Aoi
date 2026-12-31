"""Finite categories, group deloopings BG, functors, and natural transformations (stdlib only).

Provides algebraic verification plus deterministic 3D layer coordinates (``prism_3d``)
for natural-transformation commuting squares so a renderer (e.g. DRAgoWing) can
visualize functors at z=0 / z=1 and component arrows η_A without duplicating algebra.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from grouplib.symmetric import _validate_group, compose_perm

__all__ = (
    "verify_category",
    "group_as_category",
    "verify_functor",
    "verify_natural_transformation",
)


def _check_objects(objects: Sequence[str], label: str = "objects") -> list[str]:
    if isinstance(objects, (str, bytes)) or not isinstance(objects, Sequence) or not objects:
        raise ValueError(f"{label} must be a non-empty sequence of strings")
    out: list[str] = []
    seen: set[str] = set()
    for obj in objects:
        if not isinstance(obj, str) or not obj:
            raise ValueError(f"{label} entries must be non-empty strings, got {obj!r}")
        if obj in seen:
            raise ValueError(f"{label} contains duplicate object {obj!r}")
        seen.add(obj)
        out.append(obj)
    return out


def verify_category(
    *,
    objects: Sequence[str],
    morphisms: Mapping[str, tuple[str, str]],
    identities: Mapping[str, str],
    composition: Mapping[tuple[str, str], str],
) -> dict[str, object]:
    """Verify typing, completeness, identity laws, and associativity for a finite category."""
    objs = _check_objects(objects)
    obj_set = set(objs)
    violations: list[str] = []

    morph_map: dict[str, tuple[str, str]] = {}
    for name, endpoints in morphisms.items():
        if not isinstance(name, str) or not name:
            raise ValueError(f"morphism name must be a non-empty string, got {name!r}")
        if not isinstance(endpoints, tuple) or len(endpoints) != 2:
            raise ValueError(f"morphism {name!r} endpoints must be a (src, dst) tuple")
        src, dst = endpoints
        if src not in obj_set or dst not in obj_set:
            violations.append(f"morphism {name!r} has unknown endpoint ({src!r}, {dst!r})")
        morph_map[name] = (src, dst)

    for obj in objs:
        id_name = identities.get(obj)
        if id_name is None:
            violations.append(f"missing identity morphism for object {obj!r}")
        elif id_name not in morph_map:
            violations.append(f"identity {id_name!r} for object {obj!r} is not in morphisms")
        elif morph_map[id_name] != (obj, obj):
            violations.append(f"identity {id_name!r} for object {obj!r} has endpoints {morph_map[id_name]!r}")

    for (g, f), h in composition.items():
        if g not in morph_map or f not in morph_map:
            violations.append(f"composition references unknown morphism ({g!r}, {f!r})")
            continue
        if h not in morph_map:
            violations.append(f"composition ({g!r} o {f!r}) yields unknown morphism {h!r}")
            continue
        src_g, dst_g = morph_map[g]
        src_f, dst_f = morph_map[f]
        if src_g != dst_f:
            violations.append(f"non-composable pair ({g!r}: {src_g}->{dst_g}, {f!r}: {src_f}->{dst_f})")
        elif morph_map[h] != (src_f, dst_g):
            violations.append(
                f"composition ({g!r} o {f!r}) = {h!r} has wrong endpoints {morph_map[h]!r}, expected ({src_f!r}, {dst_g!r})"
            )

    # Check completeness of composable pairs
    for g, (src_g, _) in morph_map.items():
        for f, (_, dst_f) in morph_map.items():
            if src_g == dst_f and (g, f) not in composition:
                violations.append(f"missing composition for composable pair ({g!r}, {f!r})")

    # Identity laws
    for f, (src_f, dst_f) in morph_map.items():
        id_src = identities.get(src_f)
        id_dst = identities.get(dst_f)
        if id_src is not None and (f, id_src) in composition and composition[(f, id_src)] != f:
            violations.append(f"right identity failed: {f!r} o {id_src!r} != {f!r}")
        if id_dst is not None and (id_dst, f) in composition and composition[(id_dst, f)] != f:
            violations.append(f"left identity failed: {id_dst!r} o {f!r} != {f!r}")

    # Associativity: h o (g o f) == (h o g) o f
    if not violations:
        for f, (_, dst_f) in morph_map.items():
            for g, (src_g, dst_g) in morph_map.items():
                if src_g != dst_f:
                    continue
                gf = composition[(g, f)]
                for h, (src_h, _) in morph_map.items():
                    if src_h != dst_g:
                        continue
                    hg = composition[(h, g)]
                    lhs = composition[(h, gf)]
                    rhs = composition[(hg, f)]
                    if lhs != rhs:
                        violations.append(
                            f"associativity failed: {h!r} o ({g!r} o {f!r}) = {lhs!r} != {rhs!r} = ({h!r} o {g!r}) o {f!r}"
                        )
                        break

    return {
        "schema": "aoi-group-category/1",
        "ok": len(violations) == 0,
        "object_count": len(objs),
        "morphism_count": len(morph_map),
        "violations": violations,
    }


def _perm_label(perm: tuple[int, ...]) -> str:
    return "(" + ",".join(str(x) for x in perm) + ")"


def group_as_category(
    elements: Iterable[Sequence[int]],
    *,
    object_name: str = "*",
) -> dict[str, object]:
    """Deloop a finite permutation group into a single-object category ``BG``."""
    if not isinstance(object_name, str) or not object_name:
        raise ValueError("object_name must be a non-empty string")
    group = _validate_group(elements)
    degree = len(group[0])
    ident = tuple(range(degree))
    labels = {g: _perm_label(g) for g in group}
    morphisms = {labels[g]: (object_name, object_name) for g in group}
    identities = {object_name: labels[ident]}
    composition = {
        (labels[g], labels[f]): labels[compose_perm(g, f)]
        for g in group
        for f in group
    }
    return {
        "objects": [object_name],
        "morphisms": morphisms,
        "identities": identities,
        "composition": composition,
    }


def verify_functor(
    *,
    source: Mapping[str, object],
    target: Mapping[str, object],
    object_map: Mapping[str, str],
    morphism_map: Mapping[str, str],
) -> dict[str, object]:
    """Verify functor laws (typing, identities, composition preservation) between finite categories."""
    violations: list[str] = []
    src_objs: Sequence[str] = source["objects"]  # type: ignore[assignment]
    src_morphs: Mapping[str, tuple[str, str]] = source["morphisms"]  # type: ignore[assignment]
    src_ids: Mapping[str, str] = source["identities"]  # type: ignore[assignment]
    src_comp: Mapping[tuple[str, str], str] = source["composition"]  # type: ignore[assignment]

    tgt_objs = set(target["objects"])  # type: ignore[arg-type]
    tgt_morphs: Mapping[str, tuple[str, str]] = target["morphisms"]  # type: ignore[assignment]
    tgt_ids: Mapping[str, str] = target["identities"]  # type: ignore[assignment]
    tgt_comp: Mapping[tuple[str, str], str] = target["composition"]  # type: ignore[assignment]

    for obj in src_objs:
        if obj not in object_map:
            violations.append(f"object_map missing {obj!r}")
        elif object_map[obj] not in tgt_objs:
            violations.append(f"object_map[{obj!r}] = {object_map[obj]!r} not in target objects")

    for f, (a, b) in src_morphs.items():
        if f not in morphism_map:
            violations.append(f"morphism_map missing {f!r}")
            continue
        ff = morphism_map[f]
        if ff not in tgt_morphs:
            violations.append(f"morphism_map[{f!r}] = {ff!r} not in target morphisms")
            continue
        if a in object_map and b in object_map and tgt_morphs[ff] != (object_map[a], object_map[b]):
            violations.append(
                f"F({f!r}) = {ff!r} has endpoints {tgt_morphs[ff]!r}, expected ({object_map[a]!r}, {object_map[b]!r})"
            )

    for obj in src_objs:
        id_src = src_ids[obj]
        if obj in object_map and id_src in morphism_map:
            expected = tgt_ids.get(object_map[obj])
            if morphism_map[id_src] != expected:
                violations.append(f"identity not preserved for {obj!r}: F({id_src!r}) = {morphism_map[id_src]!r} != {expected!r}")

    for (g, f), gf in src_comp.items():
        if g in morphism_map and f in morphism_map and gf in morphism_map:
            fg, ff, fgf = morphism_map[g], morphism_map[f], morphism_map[gf]
            actual = tgt_comp.get((fg, ff))
            if actual != fgf:
                violations.append(f"composition not preserved: F({g!r} o {f!r}) = {fgf!r} != {actual!r} = F({g!r}) o F({f!r})")

    return {
        "schema": "aoi-group-functor/1",
        "ok": len(violations) == 0,
        "violations": violations,
    }


def verify_natural_transformation(
    *,
    source: Mapping[str, object],
    target: Mapping[str, object],
    functor_f: Mapping[str, Mapping[str, str]],
    functor_g: Mapping[str, Mapping[str, str]],
    components: Mapping[str, str],
) -> dict[str, object]:
    """Verify naturality squares η_B o F(f) == G(f) o η_A and emit 3D prism coordinates."""
    violations: list[str] = []
    src_objs: Sequence[str] = source["objects"]  # type: ignore[assignment]
    src_morphs: Mapping[str, tuple[str, str]] = source["morphisms"]  # type: ignore[assignment]
    tgt_morphs: Mapping[str, tuple[str, str]] = target["morphisms"]  # type: ignore[assignment]
    tgt_comp: Mapping[tuple[str, str], str] = target["composition"]  # type: ignore[assignment]

    f_obj = functor_f["object_map"]
    f_mor = functor_f["morphism_map"]
    g_obj = functor_g["object_map"]
    g_mor = functor_g["morphism_map"]

    for obj in src_objs:
        comp = components.get(obj)
        if comp is None:
            violations.append(f"missing component η_{obj}")
        elif comp not in tgt_morphs:
            violations.append(f"component η_{obj} = {comp!r} not in target morphisms")
        elif tgt_morphs[comp] != (f_obj[obj], g_obj[obj]):
            violations.append(
                f"component η_{obj} = {comp!r} has endpoints {tgt_morphs[comp]!r}, expected ({f_obj[obj]!r}, {g_obj[obj]!r})"
            )

    squares_checked = 0
    commuting_squares = 0
    prism_squares: list[dict[str, object]] = []
    for name, (a, b) in sorted(src_morphs.items()):
        eta_a = components.get(a)
        eta_b = components.get(b)
        if eta_a is None or eta_b is None or eta_a not in tgt_morphs or eta_b not in tgt_morphs:
            continue
        squares_checked += 1
        ff = f_mor[name]
        gf = g_mor[name]
        lhs = tgt_comp.get((eta_b, ff))
        rhs = tgt_comp.get((gf, eta_a))
        commutes = lhs is not None and lhs == rhs
        if commutes:
            commuting_squares += 1
        else:
            violations.append(
                f"naturality failed for {name!r}: η_{b} o F({name}) = {lhs!r} != {rhs!r} = G({name}) o η_{a}"
            )
        prism_squares.append(
            {
                "morphism": name,
                "source_object": a,
                "target_object": b,
                "f_morphism": ff,
                "g_morphism": gf,
                "eta_source": eta_a,
                "eta_target": eta_b,
                "lhs": lhs,
                "rhs": rhs,
                "commutes": commutes,
            }
        )

    # Deterministic 2-layer 3D coordinates (F at z=0, G at z=1) for external renderers.
    nodes_3d: list[dict[str, object]] = []
    for idx, obj in enumerate(src_objs):
        x = float(idx)
        nodes_3d.append({"id": f"F:{obj}", "object": obj, "functor": "F", "label": f_obj[obj], "xyz": [x, 0.0, 0.0]})
        nodes_3d.append({"id": f"G:{obj}", "object": obj, "functor": "G", "label": g_obj[obj], "xyz": [x, 0.0, 1.0]})

    edges_3d: list[dict[str, object]] = []
    for obj in src_objs:
        if obj in components:
            edges_3d.append({"kind": "component", "from": f"F:{obj}", "to": f"G:{obj}", "label": components[obj]})
    for sq in prism_squares:
        a, b = sq["source_object"], sq["target_object"]
        edges_3d.append({"kind": "F", "from": f"F:{a}", "to": f"F:{b}", "label": sq["f_morphism"]})
        edges_3d.append({"kind": "G", "from": f"G:{a}", "to": f"G:{b}", "label": sq["g_morphism"]})

    return {
        "schema": "aoi-group-nattrans/1",
        "ok": len(violations) == 0,
        "squares_checked": squares_checked,
        "commuting_squares": commuting_squares,
        "violations": violations,
        "prism_3d": {
            "nodes": nodes_3d,
            "edges": edges_3d,
            "squares": prism_squares,
        },
    }
