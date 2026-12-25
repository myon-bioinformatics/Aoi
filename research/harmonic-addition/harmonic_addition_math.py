#!/usr/bin/env python3
"""Judge harmonic-addition identities for sine plus cosine.

The angle starts at the right horizontal and grows counterclockwise.
A unit gondola at angle x has height sin x. The gondola 90 degrees
ahead has height sin(x + π/2) = cos x. Those two heights do not peak
together, and their sum is one wave of amplitude √2, shifted by 45
degrees. The same sum is the height of the diagonal of two
perpendicular rods, and that diagonal keeps its length and its 45
degree lead while the wheel turns. In general a sin x + b cos x has
amplitude √(a² + b²). Different periods do not collapse to one sine.
A half-turn shift cancels. Sound-wave cancellation lives in
SciSeqInfSuites. Discrete wheel samples live in
FluidFullSpeedSimulation. Sine and cosine come from triglib. No
animation.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from triglib import angle_to_trig, trig_to_angle  # noqa: E402


def trig(theta: float) -> tuple[float, float]:
    row = angle_to_trig(theta=theta)
    return row["sin"], row["cos"]


def combined(amplitude_sin: float, amplitude_cos: float, theta: float) -> float:
    sine, cosine = trig(theta)
    return amplitude_sin * sine + amplitude_cos * cosine


def amplitude_and_phase(amplitude_sin: float, amplitude_cos: float) -> tuple[float, float]:
    radius = math.hypot(amplitude_sin, amplitude_cos)
    if radius == 0.0:
        raise ValueError("at least one amplitude must be nonzero")
    phase = trig_to_angle(cos=amplitude_sin / radius, sin=amplitude_cos / radius)["theta"]
    return radius, phase


def unit_row() -> dict[str, float]:
    shift_error = 0.0
    identity_error = 0.0
    root_two = math.sqrt(2.0)
    for step in range(24):
        theta = step * math.pi / 12.0
        sine, cosine = trig(theta)
        ahead_sine, _ = trig(theta + math.pi / 2.0)
        shift_error = max(shift_error, abs(ahead_sine - cosine))
        rebuilt = root_two * trig(theta + math.pi / 4.0)[0]
        identity_error = max(identity_error, abs(sine + cosine - rebuilt))

    peak_error = 0.0
    samples = [combined(1.0, 1.0, step * math.pi / 180.0) for step in range(360)]
    peak = max(samples)
    peak_angle = samples.index(peak)
    peak_error = max(peak_error, abs(peak - root_two))
    peak_error = max(peak_error, abs(peak_angle - 45))
    top_sine, top_cosine = trig(math.pi / 2.0)
    peak_error = max(peak_error, abs(top_sine - 1.0), abs(top_cosine))
    together_error = max(0.0, 0.5 - (2.0 - peak))

    diagonal_error = 0.0
    lead_error = 0.0
    for step in range(16):
        theta = step * math.pi / 8.0
        sine, cosine = trig(theta)
        blue_sine, blue_cosine = trig(theta + math.pi / 2.0)
        sum_x = cosine + blue_cosine
        sum_y = sine + blue_sine
        diagonal_error = max(diagonal_error, abs(math.hypot(sum_x, sum_y) - root_two))
        diagonal_error = max(diagonal_error, abs(sum_y - (sine + cosine)))
        lead = trig_to_angle(cos=sum_x, sin=sum_y)["theta"] - theta
        lead = math.atan2(math.sin(lead), math.cos(lead))
        lead_error = max(lead_error, abs(lead - math.pi / 4.0))
        dot = cosine * blue_cosine + sine * blue_sine
        diagonal_error = max(diagonal_error, abs(dot))

    radius, phase = amplitude_and_phase(3.0, 4.0)
    three_four_error = abs(radius - 5.0)
    three_four_error = max(three_four_error, abs(phase - math.atan2(4.0, 3.0)))
    peak_three = combined(3.0, 4.0, math.pi / 2.0 - phase)
    three_four_error = max(three_four_error, abs(peak_three - 5.0))
    three_four_error = max(three_four_error, max(0.0, peak_three - 6.9))

    mixed_error = 0.0
    mixed_gap = 0.0
    for step in range(48):
        theta = step * math.pi / 24.0
        mixed = trig(theta)[0] + trig(2.0 * theta)[1]
        single = root_two * trig(theta + math.pi / 4.0)[0]
        mixed_gap = max(mixed_gap, abs(mixed - single))
    if mixed_gap < 0.2:
        mixed_error = 1.0

    cancel_error = 0.0
    for step in range(16):
        theta = step * math.pi / 8.0
        cancel_error = max(cancel_error, abs(trig(theta)[0] + trig(theta + math.pi)[0]))

    return {
        "shift_error": shift_error,
        "identity_error": identity_error,
        "peak_error": peak_error,
        "together_error": together_error,
        "diagonal_error": diagonal_error,
        "lead_error": lead_error,
        "three_four_error": three_four_error,
        "mixed_error": mixed_error,
        "cancel_error": cancel_error,
        "mixed_gap": mixed_gap,
    }


CHECKS = (
    ("HA1", "shift_error", 1e-12),
    ("HA2", "identity_error", 1e-12),
    ("HA3", "peak_error", 1e-12),
    ("HA4", "together_error", 1e-12),
    ("HA5", "diagonal_error", 1e-12),
    ("HA6", "lead_error", 1e-12),
    ("HA7", "three_four_error", 1e-12),
    ("HA8", "mixed_error", 1e-12),
    ("HA9", "cancel_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    print(f"mixed gap={row['mixed_gap']:.6g}")
    try:
        amplitude_and_phase(0.0, 0.0)
    except ValueError:
        print("OK HA10 zero amplitudes rejected")
    else:
        print("FAIL HA10 zero amplitudes accepted")
        failed.append("HA10")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
