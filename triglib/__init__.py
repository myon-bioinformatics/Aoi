"""Aoi-owned trigonometry primitives for math-buff dispatch.

Stdlib only. Does not reimplement SSIS physics sampling ownership; wave
round-trip here is the reversible math transform (synthesize → recover).
"""

from triglib.magsafe import (
    MAGSAFE_DEFAULT_PARAMS,
    MAGSAFE_SCHEMA,
    magsafe_evaluate,
    magsafe_gradient,
    magsafe_potential,
    normalize_angle_deg,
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
    "MAGSAFE_SCHEMA",
    "MAGSAFE_DEFAULT_PARAMS",
    "normalize_angle_deg",
    "magsafe_potential",
    "magsafe_gradient",
    "magsafe_evaluate",
)
