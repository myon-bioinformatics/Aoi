#!/usr/bin/env python3
"""Judge the printed identities behind the secret-observatory short.

The short digs a hillside observatory as an ordered sequence. The next
state is the declared successor, and a skip is not that successor. The
short prints heights but no construction timeline, so the axis is the
step count and ``step / last step`` is dimensionless.

Printed heights 1, 3, 8, 12, 16 and 20 strictly increase. Landings come
every 4 m, and 20 / 4 = 5. A rock bolt holds only when it is longer than
the loose layer. A kept pillar splits one span into two. The successor
walk and the step progress are the same identities as
``research/situation-transition``.

Chute sliding and copper resistance are closed forms and stay in
SciSeqInfSuites. The discrete walk stays in FluidFullSpeedSimulation.
This checker does not animate and does not claim a measured pitch,
bolt length, or lightning current.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from aoi_paths import report_checks  # noqa: E402

_TRANSITION = Path(__file__).resolve().parents[1] / "situation_transition_math.py"
_SPEC = importlib.util.spec_from_file_location("situation_transition_math", _TRANSITION)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError("situation-transition math is missing")
transition = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(transition)

BUILD_ORDER = (
    "shovel",
    "rock_at_1m",
    "adit",
    "vertical_debris",
    "inclined_shaft",
    "stairs_buried_at_3m",
    "chute",
    "straight_slip",
    "landings",
    "dark_at_8m",
    "light_window",
    "water_at_12m",
    "side_ditch",
    "loose_roof_at_16m",
    "rock_bolts",
    "summit_at_20m",
    "lightning_rod",
    "pillar",
    "observatory",
)
PRINTED_HEIGHTS_M = (1, 3, 8, 12, 16, 20)
LANDING_SPACING_M = 4
SUMMIT_M = 20
MODEL_LOOSE_LAYER_M = 1.2
MODEL_BOLT_M = 2.0
MODEL_SHORT_BOLT_M = 0.8
MODEL_SPAN_M = 6.0


def heights_increase(heights: tuple[int, ...]) -> bool:
    return all(left < right for left, right in zip(heights, heights[1:]))


def landing_heights(spacing_m: int, summit_m: int) -> tuple[int, ...]:
    if spacing_m < 1 or summit_m < spacing_m or summit_m % spacing_m:
        raise ValueError("summit must be a positive multiple of the landing spacing")
    return tuple(range(spacing_m, summit_m + 1, spacing_m))


def bolt_reaches(bolt_m: float, loose_m: float) -> bool:
    if bolt_m <= 0 or loose_m <= 0:
        raise ValueError("bolt and loose layer must be positive")
    return bolt_m > loose_m


def pillar_spans(span_m: float) -> tuple[float, float]:
    if span_m <= 0:
        raise ValueError("span must be positive")
    half = span_m / 2.0
    return half, half


def unit_row() -> dict:
    walked = transition.walk(BUILD_ORDER)
    order_error = 0.0 if walked == BUILD_ORDER else 1.0
    skip_error = 0.0 if not transition.is_successor(BUILD_ORDER, "adit", "chute") else 1.0
    last = len(BUILD_ORDER) - 1
    progress = [transition.step_progress(step, last) for step in range(last + 1)]
    step_error = 0.0 if progress[0] == 0.0 and progress[-1] == 1.0 and all(
        left < right for left, right in zip(progress, progress[1:])
    ) else 1.0
    height_error = 0.0 if heights_increase(PRINTED_HEIGHTS_M) else 1.0
    landings = landing_heights(LANDING_SPACING_M, SUMMIT_M)
    landing_error = 0.0 if landings == (4, 8, 12, 16, 20) and SUMMIT_M // LANDING_SPACING_M == 5 else 1.0
    bolt_error = 0.0 if bolt_reaches(MODEL_BOLT_M, MODEL_LOOSE_LAYER_M) and not bolt_reaches(
        MODEL_SHORT_BOLT_M, MODEL_LOOSE_LAYER_M
    ) else 1.0
    left, right = pillar_spans(MODEL_SPAN_M)
    pillar_error = 0.0 if left == right == MODEL_SPAN_M / 2.0 and left + right == MODEL_SPAN_M else 1.0
    return {
        "order_error": order_error,
        "skip_error": skip_error,
        "step_error": step_error,
        "height_error": height_error,
        "landing_error": landing_error,
        "bolt_error": bolt_error,
        "pillar_error": pillar_error,
    }


CHECKS = (
    ("O1", "order_error", 1e-12),
    ("O2", "skip_error", 1e-12),
    ("O3", "step_error", 1e-12),
    ("O4", "height_error", 1e-12),
    ("O5", "landing_error", 1e-12),
    ("O6", "bolt_error", 1e-12),
    ("O7", "pillar_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    return report_checks(unit_row(), CHECKS, check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
