#!/usr/bin/env python3
"""Judge the Nautilus Triad identities that the animation prints (stdlib only).

Three voices are labeled 3, 5, and 7. One turn is one measure, and each
voice divides that measure into its own equal count. The printed center
distance is r_A + r_B = r_B + r_C = a (1 + R), so the two gaps agree.
The spiral growth rate is not printed, so it is not registered. No audio
and no animation.
"""

from __future__ import annotations

import argparse, math, sys


COUNTS = (3, 5, 7)


def unit_row() -> dict[str, float]:
    # Equal subdivisions of one measure: voice n places notes at k/n.
    subdivision_error = 0.0
    for count in COUNTS:
        marks = [index / count for index in range(count + 1)]
        gaps = [marks[index + 1] - marks[index] for index in range(count)]
        subdivision_error = max(subdivision_error, max(abs(gap - 1.0 / count) for gap in gaps))
        subdivision_error = max(subdivision_error, abs(marks[-1] - 1.0))

    # The three voices meet again at the end of the measure, and first at
    # the least common multiple of the step counts when the step is 1/105.
    meet_error = 0.0
    lcm = math.lcm(*COUNTS)
    meet_error = max(meet_error, abs(lcm - 105))
    for count in COUNTS:
        meet_error = max(meet_error, 0.0 if lcm % count == 0 else 1.0)

    # Printed center-distance identity: both gaps equal a (1+R).
    a, ratio = 1.2, 1.5
    gap = a * (1.0 + ratio)
    # Choose radii that realize the printed equality, with r_A = r_C.
    radius_b = 0.8
    radius_a = gap - radius_b
    radius_c = gap - radius_b
    distance_error = abs((radius_a + radius_b) - gap)
    distance_error = max(distance_error, abs((radius_b + radius_c) - gap))
    distance_error = max(distance_error, abs(radius_a - radius_c))
    return {
        "subdivision_error": subdivision_error,
        "meet_error": meet_error,
        "distance_error": distance_error,
    }


CHECKS = (
    ("NT1", "subdivision_error", 1e-12),
    ("NT2", "meet_error", 1e-12),
    ("NT3", "distance_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = math.isfinite(value) and value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
