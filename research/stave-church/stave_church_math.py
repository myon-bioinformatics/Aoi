#!/usr/bin/env python3
"""Judge the generic identities behind the stave-church assembly.

The short builds Borgund stave church as an ordered sequence. The next
state is the declared successor, and a skip is not that successor. The
short prints no construction timeline, so the axis is the step count and
``step / last step`` is dimensionless. A zero-duration hop still advances
by one step.

Four beams make four corners. ``n`` wall boards have ``n - 1`` seams.
Each covering scale can close one seam below it, and the wall has no gap
when every seam is covered. Adding a roof tier increases the tier count
by one. The successor walk and the step progress are the same identities
as ``research/situation-transition``.

Snow sliding off a pitched roof is a friction closed form and stays in
SciSeqInfSuites. The discrete walk stays in FluidFullSpeedSimulation.
This checker does not animate and does not claim a measured pitch.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

_TRANSITION = Path(__file__).resolve().parents[1] / "situation-transition" / "situation_transition_math.py"
_SPEC = importlib.util.spec_from_file_location("situation_transition_math", _TRANSITION)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError("situation-transition math is missing")
transition = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(transition)

BUILD_ORDER = (
    "soil_post",
    "stone_base",
    "four_beams",
    "mast_posts",
    "corner_posts",
    "wind_braces",
    "wall_boards",
    "wedge",
    "steep_roofs",
    "wooden_scales",
    "pine_tar",
    "standing",
)
FRAME_BEAMS = 4
MODEL_BOARDS = 8
MODEL_ROOF_TIERS = 3
MATERIALS = ("stone", "wood", "tar")


def frame_corners(beams: int) -> int:
    """A closed frame of ``beams`` sides has the same number of corners."""
    if not isinstance(beams, int) or isinstance(beams, bool) or beams < 3:
        raise ValueError("a closed frame needs at least three beams")
    return beams


def board_seams(boards: int) -> int:
    """``n`` boards in one wall have ``n - 1`` seams."""
    if not isinstance(boards, int) or isinstance(boards, bool) or boards < 1:
        raise ValueError("boards must be a positive integer")
    return boards - 1


def uncovered_seams(seams: int, covers: int) -> int:
    """Seams left open after one cover per seam. Extra covers do not reopen a seam."""
    if not isinstance(seams, int) or not isinstance(covers, int) or isinstance(seams, bool) or isinstance(covers, bool):
        raise ValueError("seams and covers must be integers")
    if seams < 0 or covers < 0:
        raise ValueError("seams and covers must be nonnegative")
    return max(seams - covers, 0)


def add_roof_tier(tiers: int) -> int:
    if not isinstance(tiers, int) or isinstance(tiers, bool) or tiers < 0:
        raise ValueError("tiers must be a nonnegative integer")
    return tiers + 1


def unit_row() -> dict[str, float]:
    order_error = 0.0 if transition.walk(BUILD_ORDER) == BUILD_ORDER else 1.0

    skip_error = 0.0
    if transition.is_successor(BUILD_ORDER, "stone_base", "wall_boards"):
        skip_error = 1.0
    if not transition.is_successor(BUILD_ORDER, "stone_base", "four_beams"):
        skip_error = 1.0
    if transition.is_successor(BUILD_ORDER, "wedge", "standing"):
        skip_error = 1.0

    last = len(BUILD_ORDER) - 1
    progress = [transition.step_progress(step, last) for step in range(last + 1)]
    step_error = 0.0
    if progress[0] != 0.0 or progress[-1] != 1.0:
        step_error = 1.0
    if any(later <= earlier for earlier, later in zip(progress, progress[1:])):
        step_error = 1.0

    frame_error = 0.0 if frame_corners(FRAME_BEAMS) == 4 else 1.0
    seam_error = abs(board_seams(MODEL_BOARDS) - (MODEL_BOARDS - 1))
    cover_error = 0.0
    seams = board_seams(MODEL_BOARDS)
    if uncovered_seams(seams, seams) != 0:
        cover_error = 1.0
    if uncovered_seams(seams, seams - 1) != 1:
        cover_error = 1.0
    tier_error = 0.0
    tiers = 0
    for _ in range(MODEL_ROOF_TIERS):
        tiers = add_roof_tier(tiers)
    if tiers != MODEL_ROOF_TIERS:
        tier_error = 1.0
    material_error = 0.0 if MATERIALS == ("stone", "wood", "tar") else 1.0
    return {
        "order_error": order_error,
        "skip_error": skip_error,
        "step_error": step_error,
        "frame_error": frame_error,
        "seam_error": seam_error,
        "cover_error": cover_error,
        "tier_error": tier_error,
        "material_error": material_error,
    }


CHECKS = (
    ("C1", "order_error", 1e-12),
    ("C2", "skip_error", 1e-12),
    ("C3", "step_error", 1e-12),
    ("C4", "frame_error", 1e-12),
    ("C5", "seam_error", 1e-12),
    ("C6", "cover_error", 1e-12),
    ("C7", "tier_error", 1e-12),
    ("C8", "material_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
