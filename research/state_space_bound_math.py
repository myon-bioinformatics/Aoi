#!/usr/bin/env python3
"""Generic state-space search, lower-bound and frame/queue mathematics.

Stdlib only. This is the Aoi (generic mathematics) layer for
myon-bioinformatics.github.io#1119 (a frame-timed discrete system where a
published input sequence gives an upper bound, a proof gives a lower bound,
and a bounded update queue overflows). It registers only the reusable
mathematics, not the closed-form frame/queue criteria (SSIS
``frame_queue_reference``) and not the discrete overflow simulation (FFS
``queue_overflow_sim``). No game data, ROM, addresses or material are used;
every number is a caller input.

- Reachability in a directed unweighted state graph: the breadth-first
  distance from a start state to any goal state is the exact minimum number
  of steps (frames, when one step is one frame), and ``None`` when no goal
  is reachable within the searched depth.
- Abstraction lower bound: if every concrete step is mirrored by an
  abstract step (a simulation, checkable over a finite edge list with
  ``abstraction_violations``), then the abstract breadth-first distance is
  a lower bound on the concrete distance -- an abstract goal cannot be
  reached sooner than the concrete system can reach a goal it abstracts.
- Bound sandwich: a lower bound ``L`` and a witnessed upper bound ``U``
  (an actual input sequence) bracket the optimum; ``U - L`` is the
  remaining gap and gap 0 proves optimality. ``L > U`` is inconsistent:
  one of the two inputs is wrong.
- Frame timing reconciliation: elapsed frames depend on the timing
  definition (difference of frame indices vs inclusive count differ by
  exactly one frame), and a reported (frames, seconds, fps) triple must
  satisfy ``seconds = frames / fps`` up to its rounding.
- Deterministic queue backlog (Lindley recursion):
  ``q[t+1] = max(0, q[t] + arrivals[t] - service)`` is the exact backlog
  of a work-conserving queue with constant service per frame; the first
  frame whose backlog exceeds a capacity is the overflow frame, and the
  pigeonhole bound ``ceil(total / window)`` lower-bounds the peak
  per-frame arrival load any schedule must absorb.
"""

from __future__ import annotations

import math
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from aoi_paths import check_main  # noqa: E402


def _finite(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _positive(value: float, name: str) -> float:
    number = _finite(value, name)
    if number <= 0.0:
        raise ValueError(f"{name} must be positive")
    return number


def _nonnegative_int(value: int, name: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return value


def shortest_distance(successors, start, is_goal, *, max_depth: int | None = None):
    """Exact minimum steps from ``start`` to a goal state, or ``None``.

    ``successors(state)`` yields the states reachable in one step;
    ``is_goal(state)`` marks goal states. Breadth-first order makes the
    first goal found a shortest one. ``max_depth`` bounds the search:
    ``None`` then means "no goal within ``max_depth`` steps", which is
    itself a lower-bound statement (distance > max_depth or unreachable).
    """
    if max_depth is not None:
        _nonnegative_int(max_depth, "max_depth")
    if is_goal(start):
        return 0
    seen = {start}
    frontier = deque([(start, 0)])
    while frontier:
        state, depth = frontier.popleft()
        if max_depth is not None and depth >= max_depth:
            continue
        for nxt in successors(state):
            if nxt in seen:
                continue
            if is_goal(nxt):
                return depth + 1
            seen.add(nxt)
            frontier.append((nxt, depth + 1))
    return None


def reachable_within(successors, start, is_goal, *, depth: int) -> bool:
    """Whether a goal is reachable in at most ``depth`` steps."""
    _nonnegative_int(depth, "depth")
    return shortest_distance(successors, start, is_goal, max_depth=depth) is not None


def abstraction_violations(concrete_edges, abstract_of, abstract_edges) -> list:
    """Concrete edges whose abstract image is missing from the abstract graph.

    ``concrete_edges`` and ``abstract_edges`` are iterables of
    ``(source, target)`` pairs and ``abstract_of`` maps a concrete state
    to its abstract state. An empty result over the full concrete edge
    set is exactly the simulation condition under which
    ``abstract_lower_bound`` is valid.
    """
    abstract = set(abstract_edges)
    return [
        (source, target)
        for source, target in concrete_edges
        if (abstract_of(source), abstract_of(target)) not in abstract
        and abstract_of(source) != abstract_of(target)
    ]


def abstract_lower_bound(abstract_successors, abstract_start, is_abstract_goal):
    """Breadth-first distance in the abstract graph: a concrete lower bound.

    Valid when the abstraction simulates the concrete system (see
    ``abstraction_violations``) and every concrete goal abstracts to an
    abstract goal. ``None`` (abstract goal unreachable) then proves the
    concrete goal unreachable too.
    """
    return shortest_distance(abstract_successors, abstract_start, is_abstract_goal)


def bound_sandwich(*, lower: int, upper: int) -> dict:
    """Bracket an optimum between a proved lower and a witnessed upper bound.

    ``gap == 0`` proves the witnessed sequence optimal. ``lower > upper``
    raises: a valid lower bound can never exceed a witnessed sequence, so
    one input (or its timing definition) is wrong.
    """
    low = _nonnegative_int(lower, "lower")
    high = _nonnegative_int(upper, "upper")
    if low > high:
        raise ValueError("lower bound exceeds upper bound: inconsistent inputs")
    return {"lower": low, "upper": high, "gap": high - low, "optimal": high == low}


def elapsed_frames(start_frame: int, end_frame: int, *, inclusive: bool = False) -> int:
    """Frames between two frame indices under one timing definition.

    The difference definition counts ``end - start``; the inclusive
    definition counts both endpoint frames, exactly one more. Mixing the
    two definitions shifts every bound by one frame, so a comparison of
    records must fix one definition first.
    """
    start = _nonnegative_int(start_frame, "start_frame")
    end = _nonnegative_int(end_frame, "end_frame")
    if end < start:
        raise ValueError("end_frame must not precede start_frame")
    return end - start + (1 if inclusive else 0)


def frames_to_seconds(frames: int, *, fps: float) -> float:
    """Seconds for ``frames`` frames at an explicit frame rate."""
    count = _nonnegative_int(frames, "frames")
    return count / _positive(fps, "fps")


def timing_residual_seconds(frames: int, *, seconds: float, fps: float) -> float:
    """``seconds - frames / fps``: zero for a consistent timing report.

    A residual near one frame period (``1 / fps``) is the signature of an
    inclusive-vs-difference definition mismatch, not of a faster sequence.
    """
    reported = _finite(seconds, "seconds")
    if reported < 0.0:
        raise ValueError("seconds must be nonnegative")
    return reported - frames_to_seconds(frames, fps=fps)


def backlog_series(arrivals, *, service_per_frame: float, initial: float = 0.0) -> list:
    """Exact backlog after each frame: ``q = max(0, q + arrivals[t] - service)``.

    ``arrivals[t]`` is the work arriving during frame ``t`` and
    ``service_per_frame`` the constant work the queue drains per frame.
    The returned list has one entry per frame, after that frame's service.
    """
    service = _positive(service_per_frame, "service_per_frame")
    backlog = _finite(initial, "initial")
    if backlog < 0.0:
        raise ValueError("initial must be nonnegative")
    series = []
    for amount in arrivals:
        arrived = _finite(amount, "arrivals")
        if arrived < 0.0:
            raise ValueError("arrivals must be nonnegative")
        backlog = max(0.0, backlog + arrived - service)
        series.append(backlog)
    return series


def first_overflow_frame(arrivals, *, service_per_frame: float, capacity: float,
                         initial: float = 0.0):
    """First frame index whose end-of-frame backlog exceeds ``capacity``.

    ``None`` when the backlog never exceeds it. Note the backlog is
    measured after service; a queue that must also hold the current
    frame's arrivals before service needs the stricter pre-service check
    ``initial + arrivals[0]`` style bound from the caller.
    """
    limit = _finite(capacity, "capacity")
    if limit < 0.0:
        raise ValueError("capacity must be nonnegative")
    for frame, backlog in enumerate(
        backlog_series(arrivals, service_per_frame=service_per_frame, initial=initial)
    ):
        if backlog > limit:
            return frame
    return None


def peak_load_lower_bound(*, total_arrivals: float, window_frames: int) -> float:
    """Pigeonhole bound: some frame in the window carries at least this load.

    If ``total_arrivals`` work arrives over ``window_frames`` frames, the
    busiest frame carries at least ``total / window``; no scheduling of
    the same total can flatten the peak below it.
    """
    total = _finite(total_arrivals, "total_arrivals")
    if total < 0.0:
        raise ValueError("total_arrivals must be nonnegative")
    if type(window_frames) is not int or window_frames < 1:
        raise ValueError("window_frames must be a positive integer")
    return total / window_frames


def unit_row(*, samples: int = 64) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    # A concrete toy graph: a line 0..n with a shortcut edge every 7 steps.
    def concrete_successors(state: int):
        yield state + 1
        if state % 7 == 0:
            yield state + 5

    goal = n

    # C1: BFS distance is exact -- the goal is reachable at that depth and
    # not one step sooner (the lower-bound reading of a bounded search).
    distance = shortest_distance(concrete_successors, 0, lambda s: s >= goal)
    exact_error = 0.0
    if distance is None or not reachable_within(
        concrete_successors, 0, lambda s: s >= goal, depth=distance
    ):
        exact_error = 1.0
    if distance is not None and distance > 0 and reachable_within(
        concrete_successors, 0, lambda s: s >= goal, depth=distance - 1
    ):
        exact_error = 1.0

    # C2: abstraction by blocks of 4 (edges kept between neighbouring
    # blocks) simulates the concrete graph, so its distance lower-bounds
    # the concrete distance; dropping a needed abstract edge is caught.
    block = 4
    concrete_edges = [
        (state, nxt)
        for state in range(goal + 6)
        for nxt in concrete_successors(state)
    ]
    abstract_edges = {
        (a, b)
        for a in range(goal // block + 3)
        for b in (a + 1, a + 2)
    }
    violations = abstraction_violations(
        concrete_edges, lambda s: s // block, abstract_edges
    )
    lower = abstract_lower_bound(
        lambda a: (a + 1, a + 2), 0, lambda a: a >= goal // block
    )
    abstraction_error = 0.0
    if violations or lower is None or distance is None or lower > distance:
        abstraction_error = 1.0
    broken = abstraction_violations(
        concrete_edges, lambda s: s // block, {(a, a + 1) for a in range(goal // block + 3)}
    )
    if not broken:
        abstraction_error = 1.0

    # C3: sandwich gap arithmetic; gap 0 is optimality, lower > upper raises.
    sandwich_error = 0.0
    row = bound_sandwich(lower=lower or 0, upper=distance or 0)
    if row["gap"] != (distance or 0) - (lower or 0):
        sandwich_error = 1.0
    if not bound_sandwich(lower=5, upper=5)["optimal"]:
        sandwich_error = 1.0
    try:
        bound_sandwich(lower=6, upper=5)
        sandwich_error = 1.0
    except ValueError:
        pass

    # C4: timing definitions differ by exactly one frame, and a consistent
    # (frames, seconds, fps) report has zero residual while an inclusive
    # count reported as a difference leaves a one-period residual.
    fps = 60.0
    timing_error = abs(
        elapsed_frames(10, 10 + n, inclusive=True) - elapsed_frames(10, 10 + n) - 1
    )
    timing_error = max(
        timing_error,
        abs(timing_residual_seconds(n, seconds=frames_to_seconds(n, fps=fps), fps=fps)),
        abs(
            timing_residual_seconds(
                n, seconds=frames_to_seconds(n + 1, fps=fps), fps=fps
            )
            - 1.0 / fps
        ),
    )

    # C5: Lindley backlog equals the reflected cumulative surplus, and the
    # first overflow frame is where the series first exceeds capacity.
    arrivals = [3.0 if t % 5 == 0 else 0.5 for t in range(n)]
    series = backlog_series(arrivals, service_per_frame=1.0)
    backlog_error = 0.0
    surplus = 0.0
    floor = 0.0
    for t, amount in enumerate(arrivals):
        surplus += amount - 1.0
        floor = min(floor, surplus)
        if abs(series[t] - (surplus - floor)) > 1e-12:
            backlog_error = 1.0
    capacity = max(series) - 0.25
    overflow = first_overflow_frame(arrivals, service_per_frame=1.0, capacity=capacity)
    if overflow is None or series[overflow] <= capacity:
        backlog_error = 1.0
    if overflow is not None and any(q > capacity for q in series[:overflow]):
        backlog_error = 1.0
    if first_overflow_frame(arrivals, service_per_frame=1.0, capacity=max(series)) is not None:
        backlog_error = 1.0

    # C6: pigeonhole peak bound is met or beaten by the actual peak, and
    # is tight for a flat arrival schedule.
    peak_error = 0.0
    bound = peak_load_lower_bound(total_arrivals=sum(arrivals), window_frames=n)
    if max(arrivals) < bound - 1e-12:
        peak_error = 1.0
    flat = [2.0] * n
    if abs(peak_load_lower_bound(total_arrivals=sum(flat), window_frames=n) - 2.0) > 1e-12:
        peak_error = 1.0

    # C7: unreachable goal is None, and abstract unreachability matches.
    unreachable_error = 0.0
    if shortest_distance(lambda s: (s,), 0, lambda s: s == 1) is not None:
        unreachable_error = 1.0
    if abstract_lower_bound(lambda a: (a,), 0, lambda a: a == 1) is not None:
        unreachable_error = 1.0

    return {
        "exact_distance_error": exact_error,
        "abstraction_error": abstraction_error,
        "sandwich_error": sandwich_error,
        "timing_error": timing_error,
        "backlog_error": backlog_error,
        "peak_bound_error": peak_error,
        "unreachable_error": unreachable_error,
    }


CHECKS = (
    ("C1", "exact_distance_error", 1e-12),
    ("C2", "abstraction_error", 1e-12),
    ("C3", "sandwich_error", 1e-12),
    ("C4", "timing_error", 1e-12),
    ("C5", "backlog_error", 1e-12),
    ("C6", "peak_bound_error", 1e-12),
    ("C7", "unreachable_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    return check_main(__doc__, unit_row, CHECKS, argv, samples=64)


if __name__ == "__main__":
    raise SystemExit(main())
