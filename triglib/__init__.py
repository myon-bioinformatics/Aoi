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
from triglib.mesh3d import (
    UNIT_TO_METERS,
    inspect_mesh3d,
    mesh3d_export_payload,
    mesh3d_to_glb,
    mesh3d_to_stl_ascii,
    mesh3d_to_stl_binary,
    parse_glb_summary,
    transform_mesh3d,
    unit_scale_to_meters,
    validate_mesh3d,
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
from triglib.steiner_curvature import (
    convex_body_measures,
    gauss_bonnet_total_curvature,
    polyhedron_gauss_bonnet,
    polyhedron_total_mean_curvature,
    steiner_2d,
    steiner_3d,
    surface_curvature,
    volume_derivative_by_parameter,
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
    "surface_curvature",
    "gauss_bonnet_total_curvature",
    "polyhedron_gauss_bonnet",
    "polyhedron_total_mean_curvature",
    "convex_body_measures",
    "steiner_2d",
    "steiner_3d",
    "volume_derivative_by_parameter",
    "UNIT_TO_METERS",
    "unit_scale_to_meters",
    "validate_mesh3d",
    "transform_mesh3d",
    "inspect_mesh3d",
    "mesh3d_to_stl_ascii",
    "mesh3d_to_stl_binary",
    "mesh3d_to_glb",
    "parse_glb_summary",
    "mesh3d_export_payload",
)
