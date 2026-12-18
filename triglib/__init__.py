"""Aoi-owned trigonometry primitives for math-buff dispatch.

Stdlib only. Does not reimplement SSIS physics sampling ownership; wave
round-trip here is the reversible math transform (synthesize → recover).
"""

from triglib.primitives import (
    angle_roundtrip,
    angle_to_trig,
    nfold,
    phasor_roundtrip,
    trig_to_angle,
    wave_roundtrip,
)

__all__ = (
    "angle_to_trig",
    "trig_to_angle",
    "angle_roundtrip",
    "nfold",
    "phasor_roundtrip",
    "wave_roundtrip",
)
