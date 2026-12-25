#!/usr/bin/env python3
"""Judge the printed identities behind the rocket-building short.

The short builds a rocket as an ordered sequence. The next state is the
declared successor, and a skip is not that successor. The short prints no
construction timeline, so the axis is the step count and
``step / last step`` is dimensionless.

Printed propellant share is 0.9, so the remaining share is 0.1 and the
two shares sum to 1. Printed exhaust is 10000 km/h and printed orbital
speed is 28000 km/h, so the orbital speed is larger. Two stages leave
one stage after the empty lower stage separates. The successor walk and
the step progress are the same identities as
``research/situation-transition``.

Circular-orbit speed and the rocket equation stay in SciSeqInfSuites.
The discrete walk stays in FluidFullSpeedSimulation. This checker does
not animate and does not claim a measured orbit radius.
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
    "wrapped_match",
    "heated_flight",
    "packed_tube",
    "two_tanks",
    "nozzle",
    "building_height",
    "gimbal",
    "propellant_mass",
    "staging",
    "orbit",
)
PROPELLANT_SHARE = 0.9
EXHAUST_KMH = 10000
ORBIT_KMH = 28000
OXYGEN_C = -183
STAGES = 2


def remaining_share(propellant_share: float) -> float:
    if not 0.0 < propellant_share < 1.0:
        raise ValueError("propellant share must be between 0 and 1")
    return 1.0 - propellant_share


def stages_after_separation(stages: int) -> int:
    if not isinstance(stages, int) or isinstance(stages, bool) or stages < 2:
        raise ValueError("staging needs at least two stages")
    return stages - 1


def unit_row() -> dict:
    walked = transition.walk(BUILD_ORDER)
    order_error = 0.0 if walked == BUILD_ORDER else 1.0
    skip_error = 0.0 if not transition.is_successor(BUILD_ORDER, "wrapped_match", "two_tanks") else 1.0
    last = len(BUILD_ORDER) - 1
    progress = [transition.step_progress(step, last) for step in range(last + 1)]
    step_error = 0.0 if progress[0] == 0.0 and progress[-1] == 1.0 and all(
        left < right for left, right in zip(progress, progress[1:])
    ) else 1.0
    share_error = abs(PROPELLANT_SHARE + remaining_share(PROPELLANT_SHARE) - 1.0)
    speed_error = 0.0 if ORBIT_KMH > EXHAUST_KMH else 1.0
    stage_error = 0.0 if stages_after_separation(STAGES) == 1 else 1.0
    oxygen_error = 0.0 if OXYGEN_C == -183 else 1.0
    return {
        "order_error": order_error,
        "skip_error": skip_error,
        "step_error": step_error,
        "share_error": share_error,
        "speed_error": speed_error,
        "stage_error": stage_error,
        "oxygen_error": oxygen_error,
    }


CHECKS = (
    ("R1", "order_error", 1e-12),
    ("R2", "skip_error", 1e-12),
    ("R3", "step_error", 1e-12),
    ("R4", "share_error", 1e-12),
    ("R5", "speed_error", 1e-12),
    ("R6", "stage_error", 1e-12),
    ("R7", "oxygen_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    return report_checks(unit_row(), CHECKS, check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
