"""MagSafe case-gap attenuation and snap/peel hysteresis (stdlib only).

Generic mathematics layer for github.io #1103 Phase 2: the ring
potential itself lives in ``triglib/magsafe.py``; this module adds the
two caller-parameterised effects a case between phone and charger
introduces, without claiming measured values for any product.

Gap attenuation is the one-parameter family

    A(g) = (g0 / (g0 + g)) ** p

with caller-supplied reference gap ``g0`` and exponent ``p``: ``A(0)``
is 1, ``A`` decreases monotonically, and ``A`` halves at
``g = g0 * (2 ** (1/p) - 1)``.  The defaults (``g0 = 2 mm``,
``p = 3``, a dipole-like falloff) are illustrative scales for the
workshop slider, not a specification or a measurement.

Hysteresis separates the capture threshold (approaching: snap when
the gap closes to ``capture_gap_mm``) from the release threshold
(retreating: let go only once the gap opens past
``release_gap_mm >= capture_gap_mm``).  Inside the band between the
thresholds the state depends on history, which is the whole point of
the model; ``magsafe_gap_curve`` returns both branches so the loop
can be drawn as one picture.
"""

from __future__ import annotations

from triglib.primitives import _finite

__all__ = (
    "magsafe_gap_attenuation",
    "magsafe_gap_state",
    "magsafe_gap_curve",
)

_MAX_SAMPLES = 401


def _non_negative(value: float, name: str) -> float:
    result = _finite(value, name)
    if result < 0.0:
        raise ValueError(f"{name} must be a finite number >= 0")
    return 0.0 if result == 0.0 else result


def _positive(value: float, name: str) -> float:
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be a finite number > 0")
    return result


def _thresholds(capture_gap_mm: float, release_gap_mm: float) -> tuple[float, float]:
    capture = _non_negative(capture_gap_mm, "capture_gap_mm")
    release = _non_negative(release_gap_mm, "release_gap_mm")
    if release < capture:
        raise ValueError(
            "release_gap_mm must be >= capture_gap_mm "
            "(a narrower release threshold is not hysteresis)")
    return capture, release


def magsafe_gap_attenuation(*, gap_mm: float, reference_gap_mm: float = 2.0,
                            exponent: float = 3.0) -> dict:
    """Attenuation factor ``(g0/(g0+g))**p`` at one case gap."""
    gap = _non_negative(gap_mm, "gap_mm")
    reference = _positive(reference_gap_mm, "reference_gap_mm")
    power = _positive(exponent, "exponent")
    attenuation = (reference / (reference + gap)) ** power
    return {
        "schema": "aoi-trig-magsafe-gap-attenuation/1",
        "gap_mm": gap,
        "reference_gap_mm": reference,
        "exponent": power,
        "attenuation": attenuation,
        "half_attenuation_gap_mm": reference * (2.0 ** (1.0 / power) - 1.0),
    }


def magsafe_gap_state(*, gap_mm: float, was_snapped: bool,
                      capture_gap_mm: float = 2.0,
                      release_gap_mm: float = 4.0) -> dict:
    """Snap state at one gap, given whether it was snapped before.

    Approaching (``was_snapped`` false) snaps at ``gap <= capture``;
    retreating (true) holds until ``gap > release``.  ``margin_mm`` is
    the distance to the threshold that would flip the current state.
    """
    gap = _non_negative(gap_mm, "gap_mm")
    capture, release = _thresholds(capture_gap_mm, release_gap_mm)
    if type(was_snapped) is not bool:
        raise ValueError("was_snapped must be a bool")
    snapped = gap <= release if was_snapped else gap <= capture
    threshold = release if snapped else capture
    return {
        "schema": "aoi-trig-magsafe-gap-state/1",
        "gap_mm": gap,
        "was_snapped": was_snapped,
        "snapped": snapped,
        "capture_gap_mm": capture,
        "release_gap_mm": release,
        "hysteresis_band_mm": release - capture,
        "in_hysteresis_band": capture < gap <= release,
        "margin_mm": abs(gap - threshold),
        "regime": (
            "held" if snapped and was_snapped
            else "captured" if snapped
            else "released" if was_snapped
            else "free"
        ),
    }


def magsafe_gap_curve(*, max_gap_mm: float = 8.0, sample_count: int = 41,
                      reference_gap_mm: float = 2.0, exponent: float = 3.0,
                      capture_gap_mm: float = 2.0,
                      release_gap_mm: float = 4.0) -> dict:
    """Both hysteresis branches sampled over ``[0, max_gap_mm]``.

    Each row carries the attenuation and the snapped flag on the
    approaching branch (history: never snapped) and the retreating
    branch (history: snapped at zero gap), so the band where the two
    disagree is exactly the hysteresis loop.
    """
    max_gap = _positive(max_gap_mm, "max_gap_mm")
    capture, release = _thresholds(capture_gap_mm, release_gap_mm)
    if type(sample_count) is not int or not 2 <= sample_count <= _MAX_SAMPLES:
        raise ValueError(f"sample_count must be an integer in 2..{_MAX_SAMPLES}")
    rows = []
    for i in range(sample_count):
        gap = max_gap * i / (sample_count - 1)
        rows.append({
            "gap_mm": gap,
            "attenuation": magsafe_gap_attenuation(
                gap_mm=gap, reference_gap_mm=reference_gap_mm,
                exponent=exponent)["attenuation"],
            "approaching_snapped": gap <= capture,
            "retreating_snapped": gap <= release,
        })
    return {
        "schema": "aoi-trig-magsafe-gap-curve/1",
        "max_gap_mm": max_gap,
        "sample_count": sample_count,
        "capture_gap_mm": capture,
        "release_gap_mm": release,
        "hysteresis_band_mm": release - capture,
        "half_attenuation_gap_mm": magsafe_gap_attenuation(
            gap_mm=0.0, reference_gap_mm=reference_gap_mm,
            exponent=exponent)["half_attenuation_gap_mm"],
        "samples": rows,
    }
