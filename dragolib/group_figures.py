"""Pure render.curve/1 and accessible static SVG converters for group-symmetry figures (stdlib only).

Consumes caller-supplied coordinates from Aoi (``grouplib``) and FluidFullSpeedSimulation
(``fluidlib``) without duplicating any group algebra, physics equations, or ODE integration.
Every stroked hollow SVG shape carries an explicit ``fill="none"`` and every SVG carries
``role="img"`` + escaped ``aria-label`` (compatible with BlueProbe's static hygiene audit).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from html import escape

RENDER_CURVE_SCHEMA = "render.curve/1"

__all__ = (
    "RENDER_CURVE_SCHEMA",
    "roots_of_unity_curves",
    "complex_orbit_curves",
    "nattrans_prism_curves",
    "quotient_coset_curves",
    "weyl_holonomy_curves",
    "brillouin_zone_curves",
    "polyhedron_wireframe_curves",
    "crystal_field_level_curves",
    "render_group_svg",
)


def _zero_clean(val: float) -> float:
    return 0.0 if val == 0.0 else val


def _finite(val: object, name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a finite real number, got {val!r}")
    out = float(val)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite, got {val!r}")
    return _zero_clean(out)


def _int_min(val: object, name: str, minimum: int) -> int:
    if type(val) is not int or val < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}, got {val!r}")
    return val


def _pt(x: float, y: float, precision: int) -> list[float]:
    return [_zero_clean(round(x, precision)), _zero_clean(round(y, precision))]


def _circle_points(radius: float, segments: int, precision: int) -> list[list[float]]:
    pts = [_pt(radius * math.cos(math.tau * i / segments), radius * math.sin(math.tau * i / segments), precision) for i in range(segments)]
    pts.append(list(pts[0]))
    return pts


def roots_of_unity_curves(
    points: Sequence[Sequence[float]],
    *,
    order: int | None = None,
    segments: int = 72,
    precision: int = 4,
) -> dict[str, object]:
    """Build render.curve/1 unit circle, orbit polygon, and radial spokes from caller points."""
    seg = _int_min(segments, "segments", 8)
    prec = _int_min(precision, "precision", 0)
    if isinstance(points, (str, bytes)) or not isinstance(points, Sequence):
        raise ValueError("points must be a sequence of (x, y) pairs")

    parsed: list[list[float]] = []
    max_r = 1.0
    for idx, pair in enumerate(points):
        if isinstance(pair, (str, bytes)) or not isinstance(pair, Sequence) or len(pair) != 2:
            raise ValueError(f"points[{idx}] must be a (x, y) pair")
        px = _finite(pair[0], f"points[{idx}][0]")
        py = _finite(pair[1], f"points[{idx}][1]")
        max_r = max(max_r, math.hypot(px, py))
        parsed.append(_pt(px, py, prec))

    curves: list[dict[str, object]] = [
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "unit_circle",
            "kind": "ring",
            "closed": True,
            "active": True,
            "points": _circle_points(max_r, seg, prec),
            "meta": {"radius": _zero_clean(round(max_r, prec))},
        }
    ]
    if len(parsed) >= 2:
        closed = len(parsed) >= 3
        poly = list(parsed) + ([list(parsed[0])] if closed else [])
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": "orbit_polygon",
                "kind": "polygon",
                "closed": closed,
                "active": True,
                "points": poly,
                "meta": {"vertex_count": len(parsed), "order": order},
            }
        )
    for idx, pt in enumerate(parsed):
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": f"spoke_{idx}",
                "kind": "spoke",
                "closed": False,
                "active": True,
                "points": [_pt(0.0, 0.0, prec), pt],
                "meta": {"index": idx},
            }
        )
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "roots_of_unity",
        "curves": curves,
    }


def complex_orbit_curves(
    observations: Iterable[dict[str, object]],
    *,
    axis_index: int = 0,
    segments: int = 72,
    precision: int = 4,
) -> dict[str, object]:
    """Convert FFSS ``simulate_complex_monomial_orbit`` observations into render.curve/1."""
    axis = _int_min(axis_index, "axis_index", 0)
    seg = _int_min(segments, "segments", 8)
    prec = _int_min(precision, "precision", 0)

    pts: list[list[float]] = []
    steps: list[object] = []
    max_r = 0.0
    for idx, obs in enumerate(observations):
        if not isinstance(obs, dict) or "z" not in obs:
            raise ValueError(f"observations[{idx}] must be a dict containing 'z'")
        z_vec = obs["z"]
        if isinstance(z_vec, (str, bytes)) or not isinstance(z_vec, Sequence) or axis >= len(z_vec):
            raise ValueError(f"observations[{idx}].z missing axis_index={axis}")
        pair = z_vec[axis]
        if isinstance(pair, (str, bytes)) or not isinstance(pair, Sequence) or len(pair) != 2:
            raise ValueError(f"observations[{idx}].z[{axis}] must be a (re, im) pair")
        re = _finite(pair[0], f"observations[{idx}].z[{axis}][0]")
        im = _finite(pair[1], f"observations[{idx}].z[{axis}][1]")
        max_r = max(max_r, math.hypot(re, im))
        pts.append(_pt(re, im, prec))
        steps.append(obs.get("step"))

    curves: list[dict[str, object]] = []
    if max_r > 0.0:
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": "orbit_radius_ring",
                "kind": "ring",
                "closed": True,
                "active": True,
                "points": _circle_points(max_r, seg, prec),
                "meta": {"radius": _zero_clean(round(max_r, prec))},
            }
        )
    curves.append(
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": f"complex_orbit_axis_{axis}",
            "kind": "trajectory",
            "closed": False,
            "active": len(pts) >= 2,
            "points": pts,
            "meta": {"axis_index": axis, "point_count": len(pts), "steps": steps},
        }
    )
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "complex_orbit",
        "curves": curves,
    }


def nattrans_prism_curves(
    prism_3d: dict[str, object],
    *,
    precision: int = 4,
) -> dict[str, object]:
    """Project Aoi ``prism_3d`` natural-transformation coordinates into 2D isometric render.curve/1."""
    prec = _int_min(precision, "precision", 0)
    if not isinstance(prism_3d, dict) or "nodes" not in prism_3d or "edges" not in prism_3d:
        raise ValueError("prism_3d must be a dict with 'nodes' and 'edges'")

    def proj(xyz: Sequence[float]) -> list[float]:
        if len(xyz) != 3:
            raise ValueError("node xyz must have 3 coordinates")
        x = _finite(xyz[0], "x")
        y = _finite(xyz[1], "y")
        z = _finite(xyz[2], "z")
        return _pt(x - 0.5 * y, 0.5 * y + 0.85 * z, prec)

    node_pos: dict[str, list[float]] = {}
    for node in prism_3d["nodes"]:  # type: ignore[union-attr]
        nid = str(node["id"])
        node_pos[nid] = proj(node["xyz"])

    curves: list[dict[str, object]] = []
    for idx, edge in enumerate(prism_3d["edges"]):  # type: ignore[union-attr]
        src = str(edge["from"])
        dst = str(edge["to"])
        if src not in node_pos or dst not in node_pos:
            raise ValueError(f"edge {idx} references unknown node ({src!r}, {dst!r})")
        p0, p1 = node_pos[src], node_pos[dst]
        if p0 == p1:
            # Self-loop morphism (e.g. BG single-object category): draw compact loop above/below node.
            kind = str(edge.get("kind", "F"))
            offset = 0.28 if kind == "G" else -0.28
            loop = [p0, _pt(p0[0] + 0.22, p0[1] + offset, prec), _pt(p0[0] - 0.22, p0[1] + offset, prec), p0]
            curves.append(
                {
                    "schema": RENDER_CURVE_SCHEMA,
                    "id": f"prism_edge_{idx}",
                    "kind": kind,
                    "closed": True,
                    "active": True,
                    "points": loop,
                    "meta": {"label": str(edge.get("label", "")), "self_loop": True},
                }
            )
        else:
            curves.append(
                {
                    "schema": RENDER_CURVE_SCHEMA,
                    "id": f"prism_edge_{idx}",
                    "kind": str(edge.get("kind", "edge")),
                    "closed": False,
                    "active": True,
                    "points": [p0, p1],
                    "meta": {"label": str(edge.get("label", "")), "self_loop": False},
                }
            )

    squares = prism_3d.get("squares") or []
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "nattrans_prism",
        "meta": {"node_count": len(node_pos), "square_count": len(squares)},  # type: ignore[arg-type]
        "curves": curves,
    }


def quotient_coset_curves(
    cosets: Sequence[Sequence[object]],
    *,
    segments: int = 72,
    precision: int = 4,
) -> dict[str, object]:
    """Build render.curve/1 unit-circle partition polygons and spokes from caller cosets."""
    seg = _int_min(segments, "segments", 8)
    prec = _int_min(precision, "precision", 0)
    if isinstance(cosets, (str, bytes)) or not isinstance(cosets, Sequence) or not cosets:
        raise ValueError("cosets must be a non-empty sequence of non-empty sequences")

    sub_order: int | None = None
    for idx, coset in enumerate(cosets):
        if isinstance(coset, (str, bytes)) or not isinstance(coset, Sequence) or not coset:
            raise ValueError(f"cosets[{idx}] must be a non-empty sequence")
        if sub_order is None:
            sub_order = len(coset)
        elif len(coset) != sub_order:
            raise ValueError("all cosets must share the same size (Lagrange check)")

    assert sub_order is not None
    q_order = len(cosets)
    total = q_order * sub_order
    curves: list[dict[str, object]] = [
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "unit_circle",
            "kind": "ring",
            "closed": True,
            "active": True,
            "points": _circle_points(1.0, seg, prec),
            "meta": {"radius": 1.0},
        }
    ]
    for c_idx in range(q_order):
        pts = [
            _pt(
                math.cos(math.tau * (c_idx * sub_order + e_idx) / total),
                math.sin(math.tau * (c_idx * sub_order + e_idx) / total),
                prec,
            )
            for e_idx in range(sub_order)
        ]
        closed = len(pts) >= 3
        poly = list(pts) + ([list(pts[0])] if closed else [])
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": f"coset_{c_idx}",
                "kind": "coset",
                "closed": closed,
                "active": len(pts) >= 2,
                "points": poly,
                "meta": {"coset_index": c_idx, "size": sub_order},
            }
        )
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": f"coset_spoke_{c_idx}",
                "kind": "spoke",
                "closed": False,
                "active": True,
                "points": [_pt(0.0, 0.0, prec), pts[0]],
                "meta": {"coset_index": c_idx},
            }
        )
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "quotient_cosets",
        "meta": {"quotient_order": q_order, "subgroup_order": sub_order},
        "curves": curves,
    }


def weyl_holonomy_curves(
    loop_observations: Iterable[dict[str, object]],
    *,
    axis_index: int = 0,
    segments: int = 72,
    precision: int = 4,
) -> dict[str, object]:
    """Convert FFSS ``simulate_weyl_holonomy_loop`` observations into render.curve/1."""
    axis = _int_min(axis_index, "axis_index", 0)
    seg = _int_min(segments, "segments", 8)
    prec = _int_min(precision, "precision", 0)

    pts: list[list[float]] = []
    gates: list[object] = []
    max_r = 0.0
    for idx, obs in enumerate(loop_observations):
        if not isinstance(obs, dict) or "psi" not in obs:
            raise ValueError(f"loop_observations[{idx}] must be a dict containing 'psi'")
        psi = obs["psi"]
        if isinstance(psi, (str, bytes)) or not isinstance(psi, Sequence) or axis >= len(psi):
            raise ValueError(f"loop_observations[{idx}].psi missing axis_index={axis}")
        pair = psi[axis]
        if isinstance(pair, (str, bytes)) or not isinstance(pair, Sequence) or len(pair) != 2:
            raise ValueError(f"loop_observations[{idx}].psi[{axis}] must be a (re, im) pair")
        re = _finite(pair[0], f"loop_observations[{idx}].psi[{axis}][0]")
        im = _finite(pair[1], f"loop_observations[{idx}].psi[{axis}][1]")
        max_r = max(max_r, math.hypot(re, im))
        pts.append(_pt(re, im, prec))
        gates.append(obs.get("gate"))

    curves: list[dict[str, object]] = []
    if max_r > 0.0:
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": "orbit_radius_ring",
                "kind": "ring",
                "closed": True,
                "active": True,
                "points": _circle_points(max_r, seg, prec),
                "meta": {"radius": _zero_clean(round(max_r, prec))},
            }
        )
    curves.append(
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "holonomy_path",
            "kind": "trajectory",
            "closed": False,
            "active": len(pts) >= 2,
            "points": pts,
            "meta": {"axis_index": axis, "point_count": len(pts), "gates": gates},
        }
    )
    if pts:
        origin = _pt(0.0, 0.0, prec)
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": "holonomy_init_spoke",
                "kind": "F",
                "closed": False,
                "active": True,
                "points": [origin, pts[0]],
                "meta": {"gate": gates[0]},
            }
        )
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": "holonomy_final_spoke",
                "kind": "G",
                "closed": False,
                "active": True,
                "points": [origin, pts[-1]],
                "meta": {"gate": gates[-1]},
            }
        )
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "weyl_holonomy",
        "curves": curves,
    }


def brillouin_zone_curves(
    lattice: str = "hexagonal",
    *,
    precision: int = 4,
) -> dict[str, object]:
    """Build render.curve/1 1st Brillouin zone, irreducible wedge, and symmetry spokes."""
    if not isinstance(lattice, str) or lattice not in ("square", "hexagonal"):
        raise ValueError(f"lattice must be 'square' or 'hexagonal', got {lattice!r}")
    prec = _int_min(precision, "precision", 0)
    origin = _pt(0.0, 0.0, prec)

    if lattice == "square":
        corners = [
            _pt(math.pi, math.pi, prec),
            _pt(-math.pi, math.pi, prec),
            _pt(-math.pi, -math.pi, prec),
            _pt(math.pi, -math.pi, prec),
        ]
        wedge = [origin, _pt(math.pi, 0.0, prec), _pt(math.pi, math.pi, prec), origin]
        point_group = "D4"
    else:
        k_radius = 4.0 * math.pi / 3.0
        corners = [
            _pt(k_radius * math.cos(k * math.pi / 3.0), k_radius * math.sin(k * math.pi / 3.0), prec)
            for k in range(6)
        ]
        m_pt = _pt(0.0, 2.0 * math.pi / math.sqrt(3.0), prec)
        k_pt = _pt(k_radius, 0.0, prec)
        wedge = [origin, m_pt, k_pt, origin]
        point_group = "D6"

    curves: list[dict[str, object]] = [
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "bz_boundary",
            "kind": "polygon",
            "closed": True,
            "active": True,
            "points": list(corners) + [list(corners[0])],
            "meta": {"lattice": lattice, "point_group": point_group},
        },
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "irreducible_wedge",
            "kind": "trajectory",
            "closed": True,
            "active": True,
            "points": wedge,
            "meta": {"path": "G-X-M-G" if lattice == "square" else "G-M-K-G"},
        },
    ]
    for idx, corner in enumerate(corners):
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": f"corner_spoke_{idx}",
                "kind": "spoke",
                "closed": False,
                "active": True,
                "points": [origin, corner],
                "meta": {"index": idx},
            }
        )
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "brillouin_zone",
        "meta": {"lattice": lattice, "point_group": point_group, "vertex_count": len(corners)},
        "curves": curves,
    }


def polyhedron_wireframe_curves(
    solid: str = "octahedron",
    *,
    yaw_deg: float = 25.0,
    pitch_deg: float = 20.0,
    precision: int = 4,
) -> dict[str, object]:
    """Build render.curve/1 orthogonal wireframe edges and axis spokes for Platonic solids."""
    if not isinstance(solid, str) or solid not in ("tetrahedron", "octahedron", "cube", "icosahedron"):
        raise ValueError(
            f"solid must be one of tetrahedron, octahedron, cube, icosahedron; got {solid!r}"
        )
    yaw = math.radians(_finite(yaw_deg, "yaw_deg"))
    pitch = math.radians(_finite(pitch_deg, "pitch_deg"))
    prec = _int_min(precision, "precision", 0)

    def normalize(xyz: tuple[float, float, float]) -> tuple[float, float, float]:
        mag = math.sqrt(xyz[0] * xyz[0] + xyz[1] * xyz[1] + xyz[2] * xyz[2])
        return (xyz[0] / mag, xyz[1] / mag, xyz[2] / mag)

    if solid == "tetrahedron":
        verts = [normalize(v) for v in ((1.0, 1.0, 1.0), (1.0, -1.0, -1.0), (-1.0, 1.0, -1.0), (-1.0, -1.0, 1.0))]
        point_group = "T"
        expected_edges = 6
    elif solid == "octahedron":
        verts = [
            (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0),
            (0.0, 1.0, 0.0), (0.0, -1.0, 0.0),
            (0.0, 0.0, 1.0), (0.0, 0.0, -1.0),
        ]
        point_group = "O"
        expected_edges = 12
    elif solid == "cube":
        verts = [
            normalize((sx, sy, sz))
            for sx in (-1.0, 1.0)
            for sy in (-1.0, 1.0)
            for sz in (-1.0, 1.0)
        ]
        point_group = "O"
        expected_edges = 12
    else:
        phi = (1.0 + math.sqrt(5.0)) * 0.5
        raw_v = []
        for s1 in (-1.0, 1.0):
            for s2 in (-1.0, 1.0):
                raw_v.append((0.0, s1, s2 * phi))
                raw_v.append((s1, s2 * phi, 0.0))
                raw_v.append((s2 * phi, 0.0, s1))
        verts = [normalize(v) for v in raw_v]
        point_group = "I"
        expected_edges = 30

    dists = [
        math.dist(verts[i], verts[j])
        for i in range(len(verts))
        for j in range(i + 1, len(verts))
    ]
    min_dist = min(dists)
    edges = [
        (i, j)
        for i in range(len(verts))
        for j in range(i + 1, len(verts))
        if math.dist(verts[i], verts[j]) <= min_dist * 1.05
    ]
    if len(edges) != expected_edges:
        raise ValueError(f"unexpected edge count for {solid}: {len(edges)} != {expected_edges}")

    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    def proj(xyz: tuple[float, float, float]) -> list[float]:
        x, y, z = xyz
        x1 = cy * x + sy * z
        z1 = -sy * x + cy * z
        y2 = cp * y - sp * z1
        return _pt(x1, y2, prec)

    projected = [proj(v) for v in verts]
    curves: list[dict[str, object]] = []
    for idx, (i, j) in enumerate(edges):
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": f"edge_{idx}",
                "kind": "polygon",
                "closed": False,
                "active": True,
                "points": [projected[i], projected[j]],
                "meta": {"u": i, "v": j},
            }
        )
    origin = _pt(0.0, 0.0, prec)
    for axis_name, axis_vec in (("x", (1.0, 0.0, 0.0)), ("y", (0.0, 1.0, 0.0)), ("z", (0.0, 0.0, 1.0))):
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": f"axis_{axis_name}",
                "kind": "spoke",
                "closed": False,
                "active": True,
                "points": [origin, proj(axis_vec)],
                "meta": {"axis": axis_name},
            }
        )
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "polyhedron_wireframe",
        "meta": {
            "solid": solid,
            "point_group": point_group,
            "vertex_count": len(verts),
            "edge_count": len(edges),
        },
        "curves": curves,
    }


def crystal_field_level_curves(
    levels: Sequence[dict[str, object]],
    *,
    precision: int = 4,
) -> dict[str, object]:
    """Convert SSIS ``crystal_field_splitting`` levels into render.curve/1 energy-level bars."""
    prec = _int_min(precision, "precision", 0)
    if isinstance(levels, (str, bytes)) or not isinstance(levels, Sequence) or not levels:
        raise ValueError("levels must be a non-empty sequence of level dicts")

    parsed: list[tuple[str, int, float]] = []
    max_deg = 1
    for idx, item in enumerate(levels):
        if not isinstance(item, dict):
            raise ValueError(f"levels[{idx}] must be a dict")
        label = item.get("label")
        if not isinstance(label, str) or not label:
            raise ValueError(f"levels[{idx}]['label'] must be a non-empty string")
        deg = _int_min(item.get("degeneracy"), f"levels[{idx}]['degeneracy']", 1)
        energy = _finite(item.get("energy_ev"), f"levels[{idx}]['energy_ev']")
        max_deg = max(max_deg, deg)
        parsed.append((label, deg, energy))

    slot_width = 0.55
    gap = 0.2
    half_span = 0.5 * (max_deg * slot_width + (max_deg - 1) * gap) + 0.35
    curves: list[dict[str, object]] = [
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "barycenter",
            "kind": "ring",
            "closed": False,
            "active": True,
            "points": [_pt(-half_span, 0.0, prec), _pt(half_span, 0.0, prec)],
            "meta": {"energy_ev": 0.0},
        }
    ]
    for label, deg, energy in parsed:
        kind = "F" if energy < 0.0 else ("G" if energy > 0.0 else "component")
        total_w = deg * slot_width + (deg - 1) * gap
        start_x = -0.5 * total_w
        for orb_idx in range(deg):
            x0 = start_x + orb_idx * (slot_width + gap)
            x1 = x0 + slot_width
            curves.append(
                {
                    "schema": RENDER_CURVE_SCHEMA,
                    "id": f"level_{label}_{orb_idx}",
                    "kind": kind,
                    "closed": False,
                    "active": True,
                    "points": [_pt(x0, energy, prec), _pt(x1, energy, prec)],
                    "meta": {"label": label, "degeneracy": deg, "energy_ev": energy},
                }
            )
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "crystal_field_levels",
        "meta": {"level_count": len(parsed), "total_degeneracy": sum(d for _, d, _ in parsed)},
        "curves": curves,
    }


_KIND_STYLES = {
    "ring": ("#94a3b8", "1.2", ' stroke-dasharray="4 3"'),
    "polygon": ("#0284c7", "2.0", ""),
    "coset": ("#0d9488", "2.0", ""),
    "spoke": ("#64748b", "1.2", ""),
    "trajectory": ("#2563eb", "2.0", ""),
    "F": ("#0284c7", "1.8", ""),
    "G": ("#7c3aed", "1.8", ""),
    "component": ("#16a34a", "2.0", ' stroke-dasharray="5 3"'),
}


def render_group_svg(
    bundle: dict[str, object],
    *,
    width: int = 360,
    height: int = 360,
    title: str = "Group Symmetry Figure",
) -> str:
    """Render a group render.curve/1 bundle as an accessible SVG with explicit fill='none'."""
    w = _int_min(width, "width", 64)
    h = _int_min(height, "height", 64)
    if not isinstance(bundle, dict) or bundle.get("schema") != RENDER_CURVE_SCHEMA:
        raise ValueError("bundle must be a render.curve/1 dict")
    curves = bundle.get("curves")
    if not isinstance(curves, list):
        raise ValueError("bundle['curves'] must be a list")

    all_pts = [
        pt
        for curve in curves
        if curve.get("active") and isinstance(curve.get("points"), list)
        for pt in curve["points"]
    ]
    if all_pts:
        xs = [float(p[0]) for p in all_pts]
        ys = [float(p[1]) for p in all_pts]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
    else:
        min_x, max_x, min_y, max_y = -1.0, 1.0, -1.0, 1.0

    span_x = max(1e-6, max_x - min_x)
    span_y = max(1e-6, max_y - min_y)
    pad = 24.0
    scale = min((w - 2.0 * pad) / span_x, (h - 2.0 * pad) / span_y)
    cx = 0.5 * (min_x + max_x)
    cy = 0.5 * (min_y + max_y)

    def map_pt(pt: Sequence[float]) -> tuple[float, float]:
        sx = 0.5 * w + (float(pt[0]) - cx) * scale
        sy = 0.5 * h - (float(pt[1]) - cy) * scale
        return (sx, sy)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title, quote=True)}">'
    ]
    for curve in curves:
        if not curve.get("active"):
            continue
        pts = curve.get("points") or []
        if len(pts) < 2:
            continue
        kind = str(curve.get("kind", "trajectory"))
        color, stroke_w, extra = _KIND_STYLES.get(kind, ("#334155", "1.5", ""))
        coord_str = " ".join(f"{sx:.2f},{sy:.2f}" for sx, sy in (map_pt(p) for p in pts))
        parts.append(
            f'<polyline class="{escape(kind, quote=True)}" fill="none" stroke="{color}" '
            f'stroke-width="{stroke_w}" stroke-linecap="round" stroke-linejoin="round"{extra} '
            f'points="{coord_str}"/>'
        )
    parts.append("</svg>")
    return "\n".join(parts)
