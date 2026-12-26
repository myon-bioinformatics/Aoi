#!/usr/bin/env python3
"""Judge ballot-lead identities for a red lead that never ties.

Red has more votes than blue. The ballots are counted in a uniformly
random order. Red leads for the whole count when every prefix has more
red votes than blue votes. The first vote is red with probability
red / (red + blue). A count that starts with blue must tie later,
because the lead starts negative and ends positive. Reflecting a
red-start count through its first tie pairs it with a blue-start count,
so the always-lead probability is (red - blue) / (red + blue).

The video count is 51 red and 49 blue, so that probability is 1/50.
Exact enumeration checks the same fraction on small counts. The
absorbing-barrier Brownian closed forms stay in SciSeqInfSuites.
Discrete vote shuffles stay in FluidFullSpeedSimulation. No animation.
"""

from __future__ import annotations

import argparse, math, sys
from itertools import combinations
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from aoi_paths import check_exit, check_lines, load_ssis  # noqa: E402


VIDEO_RED = 51
VIDEO_BLUE = 49
SSIS_LATTICE_SHA = "9ddc3cac887bdf247ac2d7546717577e311f215e"


def _votes(red_votes: int, blue_votes: int) -> tuple[int, int]:
    if isinstance(red_votes, bool) or isinstance(blue_votes, bool):
        raise ValueError("vote counts must be positive integers")
    if not isinstance(red_votes, int) or not isinstance(blue_votes, int):
        raise ValueError("vote counts must be positive integers")
    if red_votes <= 0 or blue_votes <= 0:
        raise ValueError("vote counts must be positive integers")
    return red_votes, blue_votes


def ballot_probability(red_votes: int, blue_votes: int) -> float:
    """Return (red - blue) / (red + blue) when red leads, else 0."""
    red, blue = _votes(red_votes, blue_votes)
    if red <= blue:
        return 0.0
    return (red - blue) / (red + blue)


def lead_path(order: tuple[int, ...]) -> tuple[int, ...]:
    lead = 0
    path = []
    for vote in order:
        if vote not in (0, 1):
            raise ValueError("each vote must be 0 or 1")
        lead += 1 if vote == 1 else -1
        path.append(lead)
    return tuple(path)


def always_leads(path: tuple[int, ...]) -> bool:
    return bool(path) and min(path) > 0


def first_tie_index(path: tuple[int, ...]) -> int | None:
    for index, lead in enumerate(path):
        if lead == 0:
            return index
    return None


def reflect_prefix(order: tuple[int, ...]) -> tuple[int, ...]:
    path = lead_path(order)
    tie = first_tie_index(path)
    if tie is None:
        raise ValueError("order never ties")
    flipped = tuple(1 - vote for vote in order[: tie + 1])
    return flipped + order[tie + 1 :]


def enumerate_orders(red_votes: int, blue_votes: int) -> list[tuple[int, ...]]:
    red, blue = _votes(red_votes, blue_votes)
    total = red + blue
    orders = []
    for positions in combinations(range(total), red):
        chosen = set(positions)
        orders.append(tuple(1 if index in chosen else 0 for index in range(total)))
    return orders


def classify_counts(red_votes: int, blue_votes: int) -> dict[str, int]:
    orders = enumerate_orders(red_votes, blue_votes)
    always = 0
    starts_blue = 0
    red_then_tie = 0
    blue_without_tie = 0
    lead_mismatch = 0
    for order in orders:
        path = lead_path(order)
        if path[-1] != red_votes - blue_votes:
            lead_mismatch += 1
        tied = first_tie_index(path) is not None
        if always_leads(path):
            always += 1
        if order[0] == 0:
            starts_blue += 1
            if not tied:
                blue_without_tie += 1
        elif tied:
            red_then_tie += 1
    return {
        "orders": len(orders),
        "always": always,
        "starts_blue": starts_blue,
        "red_then_tie": red_then_tie,
        "blue_without_tie": blue_without_tie,
        "lead_mismatch": lead_mismatch,
    }


def unit_row() -> dict[str, float]:
    first_red_error = abs(VIDEO_RED / (VIDEO_RED + VIDEO_BLUE) - 0.51)
    probability_error = abs(ballot_probability(VIDEO_RED, VIDEO_BLUE) - 0.02)
    formula_error = abs(
        ballot_probability(VIDEO_RED, VIDEO_BLUE)
        - (VIDEO_RED / (VIDEO_RED + VIDEO_BLUE) - VIDEO_BLUE / (VIDEO_RED + VIDEO_BLUE))
    )

    small_error = 0.0
    reflection_error = 0.0
    blue_tie_error = 0.0
    lead_error = 0.0
    catalan_error = 0.0
    for blue in range(1, 6):
        red = blue + 1
        counts = classify_counts(red, blue)
        expected = ballot_probability(red, blue)
        small_error = max(small_error, abs(counts["always"] / counts["orders"] - expected))
        reflection_error = max(reflection_error, abs(counts["starts_blue"] - counts["red_then_tie"]))
        blue_tie_error = max(blue_tie_error, counts["blue_without_tie"])
        lead_error = max(lead_error, counts["lead_mismatch"])
        catalan_error = max(catalan_error, abs(expected - 1.0 / (2 * blue + 1)))

    for red, blue in ((4, 2), (5, 2), (6, 3), (5, 3)):
        counts = classify_counts(red, blue)
        small_error = max(
            small_error,
            abs(counts["always"] / counts["orders"] - ballot_probability(red, blue)),
        )
        reflection_error = max(reflection_error, abs(counts["starts_blue"] - counts["red_then_tie"]))
        blue_tie_error = max(blue_tie_error, counts["blue_without_tie"])
        lead_error = max(lead_error, counts["lead_mismatch"])

    behind_error = 0.0 if ballot_probability(3, 3) == 0.0 and ballot_probability(2, 5) == 0.0 else 1.0

    sample = (1, 0, 1, 1)
    reflected = reflect_prefix(sample)
    reflection_map_error = 0.0
    if reflected[0] != 0 or lead_path(reflected)[-1] != 2:
        reflection_map_error = 1.0
    if reflect_prefix(reflected) != sample:
        reflection_map_error = 1.0

    video_count_error = abs(math.comb(VIDEO_RED + VIDEO_BLUE, VIDEO_RED) - 98913082887808032681188722800)

    return {
        "first_red_error": first_red_error,
        "probability_error": probability_error,
        "formula_error": formula_error,
        "small_error": small_error,
        "reflection_error": reflection_error,
        "blue_tie_error": float(blue_tie_error),
        "lead_error": float(lead_error),
        "catalan_error": catalan_error,
        "behind_error": behind_error,
        "reflection_map_error": reflection_map_error,
        "video_count_error": float(video_count_error),
    }


CHECKS = (
    ("BL1", "first_red_error", 1e-12),
    ("BL2", "probability_error", 1e-12),
    ("BL3", "formula_error", 1e-12),
    ("BL4", "small_error", 1e-12),
    ("BL5", "reflection_error", 1e-12),
    ("BL6", "blue_tie_error", 1e-12),
    ("BL7", "lead_error", 1e-12),
    ("BL8", "catalan_error", 1e-12),
    ("BL9", "behind_error", 1e-12),
    ("BL10", "reflection_map_error", 1e-12),
    ("BL11", "video_count_error", 1e-12),
)


def ssis_crosscheck_row(ref, calculus) -> dict[str, float]:
    errors: dict[str, float] = {}
    row = ref.brownian_barrier_reference(1.0, start_m=1.0, position_m=1.0, diffusivity_m2_s=0.5)
    errors["ssis_probability_gap"] = abs(float(row["probability_gap"]))
    survival = float(ref.barrier_survival_probability(1.0, start_m=1.0, diffusivity_m2_s=0.5))
    hitting = float(ref.barrier_hitting_probability(1.0, start_m=1.0, diffusivity_m2_s=0.5))
    errors["ssis_partition_error"] = abs(survival + hitting - 1.0)
    errors["ssis_zero_time_error"] = abs(float(ref.barrier_survival_probability(0.0, start_m=1.0)) - 1.0)
    density = float(ref.first_passage_density(1.0, start_m=1.0, diffusivity_m2_s=0.5))
    errors["ssis_density_error"] = 0.0 if density > 0.0 else 1.0
    slope = float(
        calculus.derivative(
            lambda time: ref.barrier_survival_probability(time, start_m=1.0, diffusivity_m2_s=0.5),
            1.0,
        )
    )
    errors["ssis_derivative_error"] = abs(slope + density)
    mass = float(
        calculus.integrate_simpson(
            lambda time: ref.first_passage_density(time, start_m=1.0, diffusivity_m2_s=0.5),
            1.0e-3,
            1.0,
            steps=400,
        )
    )
    errors["ssis_integral_error"] = abs(mass - hitting)
    matched = float(ref.matched_diffusion_coefficient(dimension=1, step_length_m=1.0, step_time_s=1.0))
    errors["ssis_diffusion_error"] = abs(matched - 0.5)
    absorbing = float(
        ref.absorbing_barrier_density(1.0, 1.0, start_m=1.0, diffusivity_m2_s=0.5)
    )
    free = float(ref.brownian_transition_density(1.0, 0.0, diffusivity_m2_s=0.5))
    errors["ssis_reflection_error"] = 0.0 if 0.0 < absorbing < free else 1.0
    return errors


SSIS_CHECKS = (
    ("BX1", "ssis_probability_gap", 1e-12),
    ("BX2", "ssis_partition_error", 1e-12),
    ("BX3", "ssis_zero_time_error", 1e-12),
    ("BX4", "ssis_density_error", 1e-12),
    ("BX5", "ssis_derivative_error", 1e-6),
    ("BX6", "ssis_integral_error", 1e-3),
    ("BX7", "ssis_diffusion_error", 1e-12),
    ("BX8", "ssis_reflection_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/lattice_brownian_reference.py "
            f"(optional; barrier forms added after {SSIS_LATTICE_SHA[:8]})"
        ),
    )
    args = parser.parse_args(argv)
    row = unit_row()
    checks: list[tuple] = list(CHECKS)

    if args.ssis is not None:
        loaded, reason = load_ssis(args.ssis, "lattice_brownian_reference", "calculus")
        if reason:
            print(f"skip/partial SSIS: {reason}")
        elif loaded is not None:
            ref = loaded["lattice_brownian_reference"]
            calculus = loaded["calculus"]
            if not hasattr(ref, "brownian_barrier_reference"):
                print("skip/partial SSIS: lattice_brownian_reference has no barrier forms")
            else:
                cross = ssis_crosscheck_row(ref, calculus)
                row.update(cross)
                checks.extend(SSIS_CHECKS)

    failed = check_lines(row, checks)
    try:
        ballot_probability(0, 1)
    except ValueError:
        print("OK BL12 nonpositive votes rejected")
    else:
        print("FAIL BL12 nonpositive votes accepted")
        failed.append("BL12")
    return check_exit(failed, check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
