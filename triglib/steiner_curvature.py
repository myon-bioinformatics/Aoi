"""Steiner's formula, intrinsic volumes, curvature & Gauss-Bonnet primitives (stdlib only).

Generic differential/integral geometry utilities distilled from the classic
parallel-body expansion (Steiner's formula):

- 2D convex body offset by ``rho >= 0``:
  ``A(rho) = A + L*rho + pi*rho^2``, ``L(rho) = L + 2*pi*rho``.
- 3D convex body offset by ``rho >= 0``:
  ``V(rho) = V + S*rho + M*rho^2 + (4*pi/3)*rho^3``,
  ``S(rho) = S + 2*M*rho + 4*pi*rho^2``,
  ``M(rho) = M + 4*pi*rho``,
  where ``M = integral(H dA)`` is total mean curvature (so ``V''(0) = 2M`` is
  the first variation of surface area and ``V'''(0) = 8*pi = 4*pi*chi`` for a
  genus-0 closed surface by Gauss-Bonnet).
- Hadwiger intrinsic volumes (3D): ``V0 = 1``, ``V1 = M / pi``, ``V2 = S / 2``,
  ``V3 = V`` (and 2D: ``V0 = 1``, ``V1 = L / 2``, ``V2 = A``).

No physical constants (Earth radius, water surface tension) are baked in.
Physical Young-Laplace pressure (``Delta P = 2 * sigma / r``) and surface
energy (``U = sigma * A``) remain in ``SciSeqInfSuites/ssislib/capillarity_reference.py``.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

from triglib.primitives import _finite

__all__ = (
    "surface_curvature",
    "gauss_bonnet_total_curvature",
    "polyhedron_gauss_bonnet",
    "polyhedron_total_mean_curvature",
    "convex_body_measures",
    "steiner_2d",
    "steiner_3d",
    "volume_derivative_by_parameter",
)


def _positive(value: float, name: str) -> float:
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be a finite number > 0")
    return result


def _nonnegative(value: float, name: str) -> float:
    result = _finite(value, name)
    if result < 0.0:
        raise ValueError(f"{name} must be a finite number >= 0")
    return result


def _curvature_from_radius(value: float, name: str) -> float:
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a non-zero real number or +-inf")
    try:
        radius = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a non-zero real number or +-inf") from exc
    if math.isnan(radius):
        raise ValueError(f"{name} must not be NaN")
    if math.isinf(radius):
        return 0.0
    if radius == 0.0:
        raise ValueError(f"{name} must be non-zero")
    return 1.0 / radius


def _no_negative_zero(value: float) -> float:
    return 0.0 if value == 0.0 else value


def _strict_int(value: int, name: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    return value


def surface_curvature(
    *,
    k1: float | None = None,
    k2: float | None = None,
    r1: float | None = None,
    r2: float | None = None,
) -> dict:
    """Compute mean, Gaussian, and classification curvature metrics at a surface point.

    Supply either both principal curvatures ``(k1, k2)`` or both principal
    radii of curvature ``(r1, r2)``. Infinite radius maps to zero curvature;
    zero radius, ``NaN``, booleans, and mixing ``k*`` with ``r*`` are rejected.
    """
    has_k = (k1 is not None) or (k2 is not None)
    has_r = (r1 is not None) or (r2 is not None)
    if has_k and has_r:
        raise ValueError("supply either (k1, k2) or (r1, r2), not both")
    if has_k:
        if k1 is None or k2 is None:
            raise ValueError("both k1 and k2 must be supplied")
        kappa_1 = _no_negative_zero(_finite(k1, "k1"))
        kappa_2 = _no_negative_zero(_finite(k2, "k2"))
    elif has_r:
        if r1 is None or r2 is None:
            raise ValueError("both r1 and r2 must be supplied")
        kappa_1 = _no_negative_zero(_curvature_from_radius(r1, "r1"))
        kappa_2 = _no_negative_zero(_curvature_from_radius(r2, "r2"))
    else:
        raise ValueError("supply either (k1, k2) or (r1, r2)")

    mean_curvature = _no_negative_zero(0.5 * (kappa_1 + kappa_2))
    twice_mean_curvature = _no_negative_zero(kappa_1 + kappa_2)
    gaussian_curvature = _no_negative_zero(kappa_1 * kappa_2)

    if kappa_1 == 0.0 and kappa_2 == 0.0:
        classification = "planar"
    elif gaussian_curvature > 0.0:
        classification = "elliptic"
    elif gaussian_curvature < 0.0:
        classification = "hyperbolic"
    else:
        classification = "parabolic"

    return {
        "schema": "aoi-trig-surface-curvature/1",
        "kappa_1": kappa_1,
        "kappa_2": kappa_2,
        "mean_curvature": mean_curvature,
        "twice_mean_curvature": twice_mean_curvature,
        "gaussian_curvature": gaussian_curvature,
        "classification": classification,
        "is_minimal": mean_curvature == 0.0,
    }


def gauss_bonnet_total_curvature(
    *,
    genus: int | None = None,
    euler_characteristic: int | None = None,
) -> dict:
    """Return total Gaussian curvature ``2*pi*chi`` and Steiner 3rd derivative ``4*pi*chi``.

    Supply exactly one of non-negative ``genus`` (closed orientable surface,
    ``chi = 2 - 2*g``) or ``euler_characteristic``.
    """
    if (genus is not None) == (euler_characteristic is not None):
        raise ValueError("supply exactly one of genus or euler_characteristic")
    if genus is not None:
        g = _strict_int(genus, "genus")
        if g < 0:
            raise ValueError("genus must be >= 0")
        chi = 2 - 2 * g
        resolved_genus: int | None = g
    else:
        assert euler_characteristic is not None
        chi = _strict_int(euler_characteristic, "euler_characteristic")
        resolved_genus = (2 - chi) // 2 if chi <= 2 and chi % 2 == 0 else None

    return {
        "schema": "aoi-trig-gauss-bonnet/1",
        "euler_characteristic": chi,
        "genus": resolved_genus,
        "total_gaussian_curvature": _no_negative_zero(2.0 * math.pi * chi),
        "steiner_third_derivative": _no_negative_zero(4.0 * math.pi * chi),
    }


def polyhedron_gauss_bonnet(vertex_angle_sums: Iterable[float]) -> dict:
    """Compute Descartes angular defects and Euler characteristic from vertex angle sums.

    Each entry is the sum of incident face angles (in radians, finite and > 0)
    around one vertex. For a closed polyhedron, ``sum(2*pi - theta_v) = 2*pi*chi``.
    """
    if isinstance(vertex_angle_sums, (str, bytes, dict)):
        raise ValueError("vertex_angle_sums must be a sequence or iterable of numbers")
    defects: list[float] = []
    for idx, angle_sum in enumerate(vertex_angle_sums):
        val = _positive(angle_sum, f"vertex_angle_sums[{idx}]")
        defects.append(_no_negative_zero(2.0 * math.pi - val))
    if not defects:
        raise ValueError("vertex_angle_sums must not be empty")

    total_defect = math.fsum(defects)
    chi_real = total_defect / (2.0 * math.pi)
    return {
        "schema": "aoi-trig-polyhedron-gauss-bonnet/1",
        "vertex_count": len(defects),
        "angular_defects": defects,
        "total_angular_defect": total_defect,
        "euler_characteristic_real": chi_real,
        "nearest_euler_characteristic": round(chi_real),
        "is_convex_vertices": all(d >= 0.0 for d in defects),
    }


def polyhedron_total_mean_curvature(edges: Iterable[tuple[float, float] | dict]) -> dict:
    """Compute total mean curvature ``M = (1/2) * sum(length * exterior_dihedral_rad)``.

    Each item is either a 2-tuple/list ``(length, exterior_dihedral_rad)`` or a
    dict with keys ``{"length", "exterior_dihedral_rad"}``.
    """
    if isinstance(edges, (str, bytes, dict)):
        raise ValueError("edges must be a sequence or iterable of edge specs")
    edge_contribs: list[float] = []
    lengths: list[float] = []
    for idx, item in enumerate(edges):
        if isinstance(item, dict):
            if set(item) != {"length", "exterior_dihedral_rad"}:
                raise ValueError(f"edges[{idx}] must have exactly keys 'length' and 'exterior_dihedral_rad'")
            raw_len = item["length"]
            raw_ang = item["exterior_dihedral_rad"]
        elif isinstance(item, (tuple, list)) and len(item) == 2:
            raw_len, raw_ang = item
        else:
            raise ValueError(f"edges[{idx}] must be (length, exterior_dihedral_rad) or matching dict")
        length = _nonnegative(raw_len, f"edges[{idx}].length")
        angle = _nonnegative(raw_ang, f"edges[{idx}].exterior_dihedral_rad")
        if angle > math.pi:
            raise ValueError(f"edges[{idx}].exterior_dihedral_rad must be in [0, pi]")
        lengths.append(length)
        edge_contribs.append(0.5 * length * angle)

    if not edge_contribs:
        raise ValueError("edges must not be empty")

    total_m = math.fsum(edge_contribs)
    return {
        "schema": "aoi-trig-polyhedron-mean-curvature/1",
        "edge_count": len(edge_contribs),
        "total_edge_length": math.fsum(lengths),
        "total_mean_curvature": total_m,
        "area_first_variation": 2.0 * total_m,
        "intrinsic_volume_v1": total_m / math.pi,
        "mean_width": total_m / (2.0 * math.pi),
    }


_BODY_PARAMS: dict[str, tuple[str, ...]] = {
    "sphere": ("radius",),
    "cube": ("side",),
    "box": ("a", "b", "c"),
    "cylinder": ("radius", "height"),
    "capsule": ("radius", "height"),
    "regular_tetrahedron": ("side",),
}


def convex_body_measures(kind: str, **params: float) -> dict:
    """Exact volume, surface area, total mean curvature, and intrinsic volumes for 3D convex bodies.

    Supported ``kind`` values: ``sphere(radius)``, ``cube(side)``, ``box(a, b, c)``,
    ``cylinder(radius, height)``, ``capsule(radius, height)`` (``height >= 0``),
    and ``regular_tetrahedron(side)``.
    """
    if kind not in _BODY_PARAMS:
        raise ValueError(f"unsupported convex body kind: {kind!r}")
    required = set(_BODY_PARAMS[kind])
    if set(params) != required:
        raise ValueError(f"{kind} requires exact parameters {sorted(required)}")

    if kind == "sphere":
        r = _positive(params["radius"], "radius")
        volume = (4.0 / 3.0) * math.pi * r**3
        surface_area = 4.0 * math.pi * r**2
        total_m = 4.0 * math.pi * r
    elif kind == "cube":
        a = _positive(params["side"], "side")
        volume = a**3
        surface_area = 6.0 * a**2
        total_m = 3.0 * math.pi * a
    elif kind == "box":
        a = _positive(params["a"], "a")
        b = _positive(params["b"], "b")
        c = _positive(params["c"], "c")
        volume = a * b * c
        surface_area = 2.0 * (a * b + b * c + c * a)
        total_m = math.pi * (a + b + c)
    elif kind == "cylinder":
        r = _positive(params["radius"], "radius")
        h = _positive(params["height"], "height")
        volume = math.pi * r**2 * h
        surface_area = 2.0 * math.pi * r**2 + 2.0 * math.pi * r * h
        total_m = math.pi**2 * r + math.pi * h
    elif kind == "capsule":
        r = _positive(params["radius"], "radius")
        h = _nonnegative(params["height"], "height")
        volume = math.pi * r**2 * h + (4.0 / 3.0) * math.pi * r**3
        surface_area = 2.0 * math.pi * r * h + 4.0 * math.pi * r**2
        total_m = math.pi * h + 4.0 * math.pi * r
    else:  # regular_tetrahedron
        a = _positive(params["side"], "side")
        volume = a**3 / (6.0 * math.sqrt(2.0))
        surface_area = math.sqrt(3.0) * a**2
        total_m = 3.0 * a * math.acos(-1.0 / 3.0)

    return {
        "schema": "aoi-trig-convex-body/1",
        "kind": kind,
        "volume": volume,
        "surface_area": surface_area,
        "total_mean_curvature": total_m,
        "area_first_variation": 2.0 * total_m,
        "mean_width": total_m / (2.0 * math.pi),
        "intrinsic_volumes": {
            "V0": 1.0,
            "V1": total_m / math.pi,
            "V2": 0.5 * surface_area,
            "V3": volume,
        },
    }


def steiner_2d(*, area: float, perimeter: float, offset: float = 0.0) -> dict:
    """Evaluate 2D Steiner parallel-body expansion at non-negative normal offset ``rho``."""
    a0 = _nonnegative(area, "area")
    l0 = _nonnegative(perimeter, "perimeter")
    rho = _nonnegative(offset, "offset")

    delta_area = l0 * rho + math.pi * rho**2
    delta_perimeter = 2.0 * math.pi * rho
    area_rho = a0 + delta_area
    perimeter_rho = l0 + delta_perimeter

    return {
        "schema": "aoi-trig-steiner-2d/1",
        "offset": rho,
        "area": area_rho,
        "perimeter": perimeter_rho,
        "delta_area": delta_area,
        "delta_perimeter": delta_perimeter,
        "derivatives_at_zero": {
            "d0_area": a0,
            "d1_perimeter": l0,
            "d2_total_curvature": 2.0 * math.pi,
        },
        "intrinsic_volumes": {
            "V0": 1.0,
            "V1": 0.5 * l0,
            "V2": a0,
        },
        "offset_intrinsic_volumes": {
            "V0": 1.0,
            "V1": 0.5 * perimeter_rho,
            "V2": area_rho,
        },
    }


def steiner_3d(
    *,
    volume: float,
    surface_area: float,
    total_mean_curvature: float,
    offset: float = 0.0,
) -> dict:
    """Evaluate 3D Steiner parallel-body expansion at non-negative normal offset ``rho``."""
    v0 = _nonnegative(volume, "volume")
    s0 = _nonnegative(surface_area, "surface_area")
    m0 = _nonnegative(total_mean_curvature, "total_mean_curvature")
    rho = _nonnegative(offset, "offset")

    delta_volume = s0 * rho + m0 * rho**2 + (4.0 / 3.0) * math.pi * rho**3
    delta_surface_area = 2.0 * m0 * rho + 4.0 * math.pi * rho**2
    delta_m = 4.0 * math.pi * rho

    v_rho = v0 + delta_volume
    s_rho = s0 + delta_surface_area
    m_rho = m0 + delta_m

    return {
        "schema": "aoi-trig-steiner-3d/1",
        "offset": rho,
        "volume": v_rho,
        "surface_area": s_rho,
        "total_mean_curvature": m_rho,
        "delta_volume": delta_volume,
        "delta_surface_area": delta_surface_area,
        "delta_total_mean_curvature": delta_m,
        "derivatives_at_zero": {
            "d0_volume": v0,
            "d1_surface_area": s0,
            "d2_twice_mean_curvature": 2.0 * m0,
            "d3_twice_gauss_bonnet": 8.0 * math.pi,
        },
        "intrinsic_volumes": {
            "V0": 1.0,
            "V1": m0 / math.pi,
            "V2": 0.5 * s0,
            "V3": v0,
        },
        "offset_intrinsic_volumes": {
            "V0": 1.0,
            "V1": m_rho / math.pi,
            "V2": 0.5 * s_rho,
            "V3": v_rho,
        },
    }


def volume_derivative_by_parameter(*, surface_area: float, normal_offset_rate: float) -> dict:
    """Compute ``dV/dp = S * (drho/dp)`` for a uniform normal offset parameterized by ``p``.

    Highlights why differentiating a cube by side length ``a`` (``drho/da = 1/2``)
    yields ``3a^2 = S/2`` whereas differentiating by inradius ``r = a/2``
    (``drho/dr = 1``) yields ``S = 24r^2 = 6a^2``.
    """
    area = _nonnegative(surface_area, "surface_area")
    rate = _finite(normal_offset_rate, "normal_offset_rate")
    deriv = _no_negative_zero(area * rate)
    return {
        "schema": "aoi-trig-normal-offset-derivative/1",
        "surface_area": area,
        "normal_offset_rate": rate,
        "volume_derivative": deriv,
        "matches_surface_area": math.isclose(rate, 1.0, rel_tol=1e-12, abs_tol=1e-12),
    }
