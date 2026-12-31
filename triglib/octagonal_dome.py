"""Octagonal / surface-of-revolution geometry for dome sections (stdlib only).

Generic mathematics layer for github.io #1118 (Brunelleschi dome): the
closed-form membrane forces live in SSIS and the discrete ring-stacking
simulation in FluidFullSpeedSimulation; this module only supplies the
geometry both sides draw -- a regular n-gon plan (n = 8 for the octagonal
dome), a spherical meridian point with tangent/normal/curvature, a double
shell (inner/outer) section, and the generic judgement of whether a thrust
line eccentricity stays inside a section (and inside its middle third,
the no-tension kern for a rectangular section).

No building-specific dimensions are baked in; every length is caller input
in one consistent unit.
"""

from __future__ import annotations

import math

from triglib.primitives import _finite

__all__ = (
    "regular_polygon_geometry",
    "spherical_meridian_point",
    "double_shell_section",
    "thrust_line_section_check",
)

_MAX_SIDES = 360


def _positive(value: float, name: str) -> float:
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be a finite number > 0")
    return result


def regular_polygon_geometry(*, sides: int = 8, circumradius: float = 1.0,
                             rotation_rad: float = 0.0) -> dict:
    """Regular ``sides``-gon plan geometry from its circumradius.

    Vertices start at ``rotation_rad`` and go counter-clockwise.  For the
    octagonal dome plan (``sides=8``) the apothem/circumradius ratio is
    cos(pi/8) and each rib direction is a vertex direction.
    """
    if type(sides) is not int or not 3 <= sides <= _MAX_SIDES:
        raise ValueError(f"sides must be an integer in 3..{_MAX_SIDES}")
    radius = _positive(circumradius, "circumradius")
    rotation = _finite(rotation_rad, "rotation_rad")
    half = math.pi / sides
    apothem = radius * math.cos(half)
    side = 2.0 * radius * math.sin(half)
    vertices = [
        {
            "angle_rad": rotation + 2.0 * math.pi * k / sides,
            "x": radius * math.cos(rotation + 2.0 * math.pi * k / sides),
            "y": radius * math.sin(rotation + 2.0 * math.pi * k / sides),
        }
        for k in range(sides)
    ]
    return {
        "schema": "aoi-trig-regular-polygon/1",
        "sides": sides,
        "circumradius": radius,
        "apothem": apothem,
        "apothem_ratio": apothem / radius,
        "side_length": side,
        "perimeter": sides * side,
        "area": 0.5 * sides * radius * radius * math.sin(2.0 * half),
        "interior_angle_rad": (sides - 2) * math.pi / sides,
        "central_angle_rad": 2.0 * half,
        "vertices": vertices,
    }


def spherical_meridian_point(*, radius: float = 1.0, phi_rad: float = 0.0) -> dict:
    """Point on a spherical meridian, ``phi`` from the crown (vertical axis).

    Returns the section coordinates (``x`` horizontal from the axis, ``y``
    height above the sphere centre), the unit tangent pointing down-meridian,
    the outward unit normal, and the meridian curvature ``1 / radius``.
    """
    r = _positive(radius, "radius")
    phi = _finite(phi_rad, "phi_rad")
    if not 0.0 <= phi < math.pi:
        raise ValueError("phi_rad must be in [0, pi)")
    sin_phi, cos_phi = math.sin(phi), math.cos(phi)
    return {
        "schema": "aoi-trig-spherical-meridian/1",
        "radius": r,
        "phi_rad": phi,
        "x": r * sin_phi,
        "y": r * cos_phi,
        "parallel_radius": r * sin_phi,
        "tangent": {"x": cos_phi, "y": -sin_phi},
        "normal": {"x": sin_phi, "y": cos_phi},
        "curvature": 1.0 / r,
    }


def double_shell_section(*, sides: int = 8, outer_circumradius: float = 1.0,
                         shell_thickness: float = 0.05,
                         inner_circumradius: float | None = None) -> dict:
    """Inner/outer regular-polygon shells and the gap between them.

    ``inner_circumradius`` defaults to ``outer - shell_thickness`` (the
    thickness measured along a rib/vertex direction); pass it explicitly
    when the two shells are known independently.  The apothem gap (flat-to-
    flat) is reported beside the rib gap because they differ by cos(pi/n).
    """
    outer = regular_polygon_geometry(sides=sides, circumradius=outer_circumradius)
    thickness = _positive(shell_thickness, "shell_thickness")
    inner_radius = (
        outer["circumradius"] - thickness
        if inner_circumradius is None
        else _positive(inner_circumradius, "inner_circumradius")
    )
    if inner_radius >= outer["circumradius"]:
        raise ValueError("inner_circumradius must be < outer_circumradius")
    inner = regular_polygon_geometry(sides=sides, circumradius=inner_radius)
    return {
        "schema": "aoi-trig-double-shell/1",
        "sides": sides,
        "outer": outer,
        "inner": inner,
        "rib_gap": outer["circumradius"] - inner["circumradius"],
        "apothem_gap": outer["apothem"] - inner["apothem"],
        "annulus_area": outer["area"] - inner["area"],
    }


def thrust_line_section_check(*, eccentricity: float, thickness: float) -> dict:
    """Judge a thrust-line eccentricity against a section of ``thickness``.

    ``eccentricity`` is the signed offset of the thrust line from the section
    centreline.  ``within_section`` is ``|e| <= t/2``; ``within_middle_third``
    is ``|e| <= t/6`` (the kern: a rectangular section then stays fully in
    compression under the resultant).  Ratios are normalised so the section
    edge is 1.0 and the kern edge is 1/3.
    """
    e = _finite(eccentricity, "eccentricity")
    t = _positive(thickness, "thickness")
    ratio = abs(e) / (t / 2.0)
    return {
        "schema": "aoi-trig-thrust-line-section/1",
        "eccentricity": e,
        "thickness": t,
        "eccentricity_ratio": ratio,
        "within_section": ratio <= 1.0,
        "within_middle_third": ratio <= 1.0 / 3.0,
        "margin_to_edge": t / 2.0 - abs(e),
        "regime": (
            "middle_third" if ratio <= 1.0 / 3.0
            else "within_section" if ratio <= 1.0
            else "outside_section"
        ),
    }
