"""Aoi-owned trigonometry primitives for math-buff dispatch.

Stdlib only. Does not reimplement SSIS physics sampling ownership; wave
round-trip here is the reversible math transform (synthesize → recover).
"""

from triglib.magsafe import (
    angle_diff_deg,
    classify_magsafe_state,
    magsafe_force_2d,
    magsafe_potential,
    normalize_angle_deg,
    normalize_angle_rad,
)
from triglib.octagonal_dome import (
    double_shell_section,
    regular_polygon_geometry,
    spherical_meridian_point,
    thrust_line_section_check,
)
from triglib.primitives import (
    angle_roundtrip,
    angle_to_trig,
    clamp,
    degenerate_extent,
    nfold,
    normalize_2d,
    periodic_trace,
    phasor_roundtrip,
    polar_trace,
    quantize,
    trig_to_angle,
    wave_roundtrip,
)

__all__ = (
    "angle_to_trig",
    "trig_to_angle",
    "angle_roundtrip",
    "nfold",
    "periodic_trace",
    "phasor_roundtrip",
    "polar_trace",
    "wave_roundtrip",
    "normalize_2d",
    "clamp",
    "quantize",
    "degenerate_extent",
    "normalize_angle_deg",
    "normalize_angle_rad",
    "angle_diff_deg",
    "magsafe_potential",
    "magsafe_force_2d",
    "classify_magsafe_state",
    "regular_polygon_geometry",
    "spherical_meridian_point",
    "double_shell_section",
    "thrust_line_section_check",
)
