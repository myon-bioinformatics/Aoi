#!/usr/bin/env python3
"""Non-crossing red–blue matching: uncross by length descent (stdlib).

Fixed red points and blue points, equal counts, no three collinear.
A perfect matching joins each red point to a distinct blue point by a
straight segment. If two segments properly cross, swapping their blue
endpoints strictly decreases the total Euclidean length (triangle
inequality through the crossing). There are only n! matchings, so the
process cannot cycle and must stop at a crossing-free matching.

Crossing count itself need not fall: one swap can create new crossings
elsewhere. Length is the potential that still terminates.

No animation. Stdlib only.
"""

from __future__ import annotations

import argparse
import itertools
import math
import sys
from fractions import Fraction
from typing import Iterable, Sequence

Point = tuple[int | float, int | float]
GridPoint = tuple[int, int]
Matching = tuple[int, ...]

DEFAULT_N = 100
SHOWCASE_N = 6
MIN_LENGTH_N = 6
MAX_N = 128
MAX_ENUM_N = 7

# Integer general-position instance where one uncross raises the crossing count.
SHOWCASE_RED: tuple[Point, ...] = (
    (0.0, 27.0),
    (36.0, 6.0),
    (12.0, 25.0),
    (28.0, 20.0),
    (35.0, 5.0),
    (29.0, 5.0),
)
SHOWCASE_BLUE: tuple[Point, ...] = (
    (17.0, 39.0),
    (33.0, 20.0),
    (36.0, 34.0),
    (38.0, 23.0),
    (29.0, 0.0),
    (10.0, 34.0),
)
SHOWCASE_PERM: Matching = (0, 1, 2, 3, 5, 4)
SHOWCASE_SWAP = (2, 4)


def _finite_number(value: object, name: str) -> int | float:
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except OverflowError:
        raise ValueError(f"{name} must be a finite number") from None
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return value


def _point(value: Sequence[object], name: str) -> Point:
    if len(value) != 2:
        raise ValueError(f"{name} must be an (x, y) pair")
    return (_finite_number(value[0], f"{name}.x"), _finite_number(value[1], f"{name}.y"))


def _points(values: Iterable[Sequence[object]], name: str) -> tuple[Point, ...]:
    points = tuple(_point(item, f"{name}[{index}]") for index, item in enumerate(values))
    if len(set(points)) != len(points):
        raise ValueError(f"{name} points must be distinct")
    return points


def _positive_n(value: int, name: str = "n") -> int:
    if type(value) is not int or value < 1 or value > MAX_N:
        raise ValueError(f"{name} must be an int in 1..{MAX_N}")
    return value


def _integer_grid(points: Sequence[Point]) -> tuple[GridPoint, ...]:
    """Scale binary coordinates by one positive power of two without rounding."""
    ratios = [(x.as_integer_ratio(), y.as_integer_ratio()) for x, y in points]
    common = max((max(xd, yd) for (_, xd), (_, yd) in ratios), default=1)
    return tuple((xn * (common // xd), yn * (common // yd)) for (xn, xd), (yn, yd) in ratios)


def _determinant(a: GridPoint, b: GridPoint, c: GridPoint) -> int:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def orientation(a: Point, b: Point, c: Point) -> Fraction:
    """Exact twice-signed area of the represented coordinates, not rounded decimal inputs."""
    ax, ay, bx, by, cx, cy = (Fraction(v) for point in (a, b, c) for v in point)
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def distance(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def collinear_triple(points: Sequence[Point]) -> tuple[int, int, int] | None:
    """Return the first collinear index triple, or None in general position."""
    grid = _integer_grid(points)
    for i, j, k in itertools.combinations(range(len(grid)), 3):
        if _determinant(grid[i], grid[j], grid[k]) == 0:
            return (i, j, k)
    return None


def require_general_position(red: Sequence[Point], blue: Sequence[Point]) -> None:
    triple = collinear_triple(tuple(red) + tuple(blue))
    if triple is not None:
        raise ValueError(f"three points are collinear at indices {triple}")


def segments_properly_cross(p1: Point, p2: Point, q1: Point, q2: Point) -> bool:
    """True iff open segments p1p2 and q1q2 intersect at one interior point."""
    return _grid_segments_cross(*_integer_grid((p1, p2, q1, q2)))


def _grid_segments_cross(p1: GridPoint, p2: GridPoint, q1: GridPoint, q2: GridPoint) -> bool:
    o1 = _determinant(p1, p2, q1)
    o2 = _determinant(p1, p2, q2)
    if not (o1 < 0 < o2 or o2 < 0 < o1):
        return False
    o3 = _determinant(q1, q2, p1)
    o4 = _determinant(q1, q2, p2)
    return o3 < 0 < o4 or o4 < 0 < o3


def _as_matching(perm: Sequence[int], n: int) -> Matching:
    matching = tuple(perm)
    if len(matching) != n or sorted(matching) != list(range(n)):
        raise ValueError("matching must be a permutation of 0..n-1")
    return matching


def matching_length(red: Sequence[Point], blue: Sequence[Point], perm: Sequence[int]) -> float:
    matching = _as_matching(perm, len(red))
    return math.fsum(distance(red[i], blue[matching[i]]) for i in range(len(red)))


def crossing_pairs(
    red: Sequence[Point],
    blue: Sequence[Point],
    perm: Sequence[int],
) -> tuple[tuple[int, int], ...]:
    grid = _integer_grid(tuple(red) + tuple(blue))
    return _grid_crossings(grid[:len(red)], grid[len(red):], _as_matching(perm, len(red)))


def _grid_crossings(
    red: Sequence[GridPoint], blue: Sequence[GridPoint], matching: Matching,
) -> tuple[tuple[int, int], ...]:
    pairs: list[tuple[int, int]] = []
    for i, j in itertools.combinations(range(len(red)), 2):
        if _grid_segments_cross(red[i], blue[matching[i]], red[j], blue[matching[j]]):
            pairs.append((i, j))
    return tuple(pairs)


def swap_partners(perm: Sequence[int], i: int, j: int) -> Matching:
    matching = list(_as_matching(perm, len(perm)))
    if i == j or not (0 <= i < len(matching) and 0 <= j < len(matching)):
        raise ValueError("swap indices must be distinct and in range")
    matching[i], matching[j] = matching[j], matching[i]
    return tuple(matching)


def parabola_instance(n: int) -> tuple[tuple[Point, ...], tuple[Point, ...]]:
    """2n points on the parabola (k, k²). No three are collinear."""
    n = _positive_n(n)
    points = tuple((float(k), float(k * k)) for k in range(2 * n))
    return points[0::2], points[1::2]


def scrambled_matching(n: int) -> Matching:
    """Deterministic non-identity permutation used as a starting matching."""
    n = _positive_n(n)
    if n == 1:
        return (0,)
    perm = tuple((i * 37 + 11) % n for i in range(n))
    if len(set(perm)) != n:
        # Fall back to a reverse matching when the linear scramble is not bijective.
        return tuple(reversed(range(n)))
    return perm


def resolve_crossings(
    red: Sequence[Point],
    blue: Sequence[Point],
    perm: Sequence[int] | None = None,
    *,
    require_general: bool = True,
    max_steps: int | None = None,
) -> dict[str, object]:
    """Uncross the lexicographically first crossing pair until none remain."""
    red_pts = _points(red, "red")
    blue_pts = _points(blue, "blue")
    if len(red_pts) != len(blue_pts) or not red_pts:
        raise ValueError("red and blue must be nonempty and the same length")
    if len(set(red_pts + blue_pts)) != len(red_pts) + len(blue_pts):
        raise ValueError("red and blue points must be distinct")
    if require_general:
        require_general_position(red_pts, blue_pts)
    n = len(red_pts)
    matching = _as_matching(scrambled_matching(n) if perm is None else perm, n)
    limit = n * n * n if max_steps is None else max_steps
    if type(limit) is not int or limit < 1:
        raise ValueError("max_steps must be a positive int")

    history: list[dict[str, float | int | tuple[int, int]]] = []
    seen: set[Matching] = set()
    min_drop = math.inf
    increases = 0
    grid = _integer_grid(red_pts + blue_pts)
    red_grid, blue_grid = grid[:n], grid[n:]
    pairs = _grid_crossings(red_grid, blue_grid, matching)
    for step in range(limit + 1):
        length = matching_length(red_pts, blue_pts, matching)
        if matching in seen:
            raise RuntimeError("matching repeated before termination")
        seen.add(matching)
        if not pairs:
            return {
                "matching": matching,
                "steps": step,
                "crossings": 0,
                "length": length,
                "min_drop": 0.0 if min_drop is math.inf else min_drop,
                "crossing_increases": increases,
                "history": history,
            }
        if step == limit:
            raise RuntimeError("uncrossing exceeded max_steps")
        i, j = pairs[0]
        nxt = swap_partners(matching, i, j)
        next_length = matching_length(red_pts, blue_pts, nxt)
        drop = length - next_length
        if not next_length < length:
            raise RuntimeError("uncrossing did not strictly decrease total length")
        next_pairs = _grid_crossings(red_grid, blue_grid, nxt)
        next_crossings = len(next_pairs)
        if next_crossings > len(pairs):
            increases += 1
        min_drop = min(min_drop, drop)
        history.append(
            {
                "step": step,
                "pair": (i, j),
                "crossings_before": len(pairs),
                "crossings_after": next_crossings,
                "length_before": length,
                "length_after": next_length,
                "drop": drop,
            }
        )
        matching, pairs = nxt, next_pairs
    raise RuntimeError("uncrossing failed to terminate")


def all_matchings(n: int) -> Iterable[Matching]:
    if type(n) is not int or n < 1 or n > MAX_ENUM_N:
        raise ValueError(f"enumeration n must be an int in 1..{MAX_ENUM_N}")
    return itertools.permutations(range(n))


def minimum_length_matching(
    red: Sequence[Point],
    blue: Sequence[Point],
) -> tuple[Matching, float]:
    n = len(red)
    best: Matching | None = None
    best_length = math.inf
    for perm in all_matchings(n):
        length = matching_length(red, blue, perm)
        if length < best_length:
            best_length = length
            best = perm
    if best is None:
        raise RuntimeError("no matching enumerated")
    return best, best_length


def unit_row(*, n: int = DEFAULT_N) -> dict[str, float]:
    """Identity row for the pre-registered propositions."""
    n = _positive_n(n)

    # N1: showcase is general position; a collinear triple is detected.
    showcase_points = SHOWCASE_RED + SHOWCASE_BLUE
    general_position_error = 0.0 if collinear_triple(showcase_points) is None else 1.0
    collinear_detect_error = (
        0.0 if collinear_triple(((0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (0.0, 1.0))) == (0, 1, 2) else 1.0
    )

    # N2: there are n! perfect matchings.
    matching_count_error = 0.0
    for size in range(1, MIN_LENGTH_N + 1):
        if sum(1 for _ in all_matchings(size)) != math.factorial(size):
            matching_count_error = 1.0
            break
    if math.factorial(DEFAULT_N) != math.prod(range(1, DEFAULT_N + 1)):
        matching_count_error = 1.0

    # N3 / N4: showcase swap strictly shortens, and may raise the crossing count.
    before_pairs = crossing_pairs(SHOWCASE_RED, SHOWCASE_BLUE, SHOWCASE_PERM)
    swapped = swap_partners(SHOWCASE_PERM, *SHOWCASE_SWAP)
    after_pairs = crossing_pairs(SHOWCASE_RED, SHOWCASE_BLUE, swapped)
    before_length = matching_length(SHOWCASE_RED, SHOWCASE_BLUE, SHOWCASE_PERM)
    after_length = matching_length(SHOWCASE_RED, SHOWCASE_BLUE, swapped)
    length_drop = before_length - after_length
    length_drop_error = 0.0 if SHOWCASE_SWAP in before_pairs and length_drop > 0.0 else 1.0
    crossing_increase_error = (
        0.0 if len(after_pairs) > len(before_pairs) and length_drop > 0.0 else 1.0
    )

    # N5: uncrossing the showcase terminates with zero crossings.
    showcase_resolved = resolve_crossings(SHOWCASE_RED, SHOWCASE_BLUE, SHOWCASE_PERM)
    showcase_terminate_error = (
        0.0
        if showcase_resolved["crossings"] == 0 and int(showcase_resolved["steps"]) >= 1
        else 1.0
    )

    # N6: every minimum-length matching on the n=6 parabola instance is crossing-free.
    red6, blue6 = parabola_instance(MIN_LENGTH_N)
    best_perm, best_length = minimum_length_matching(red6, blue6)
    min_crossings = len(crossing_pairs(red6, blue6, best_perm))
    min_length_error = 0.0 if min_crossings == 0 else 1.0
    for perm in all_matchings(MIN_LENGTH_N):
        length = matching_length(red6, blue6, perm)
        if length <= best_length + 0.0 and crossing_pairs(red6, blue6, perm):
            # Ties at the minimum must also be crossing-free.
            if abs(length - best_length) <= 0.0:
                min_length_error = 1.0
                break

    # N7 / N8: the video size n=100 terminates; length never returns.
    red, blue = parabola_instance(n)
    start = scrambled_matching(n)
    start_crossings = len(crossing_pairs(red, blue, start))
    resolved = resolve_crossings(red, blue, start)
    hundred_error = 0.0
    if start_crossings < 1:
        hundred_error = 1.0
    if resolved["crossings"] != 0 or int(resolved["steps"]) < 1:
        hundred_error = 1.0
    if float(resolved["min_drop"]) <= 0.0:
        hundred_error = 1.0
    lengths = [matching_length(red, blue, start)]
    matching = start
    for row in resolved["history"]:  # type: ignore[union-attr]
        matching = swap_partners(matching, *row["pair"])  # type: ignore[index]
        lengths.append(float(row["length_after"]))  # type: ignore[index]
    descent_error = 0.0
    if any(lengths[i + 1] >= lengths[i] for i in range(len(lengths) - 1)):
        descent_error = 1.0
    if len(set(lengths)) != len(lengths):
        descent_error = 1.0

    return {
        "general_position_error": general_position_error,
        "collinear_detect_error": collinear_detect_error,
        "matching_count_error": matching_count_error,
        "length_drop_error": length_drop_error,
        "crossing_increase_error": crossing_increase_error,
        "showcase_terminate_error": showcase_terminate_error,
        "min_length_error": min_length_error,
        "hundred_error": hundred_error,
        "descent_error": descent_error,
        "showcase_length_drop": length_drop,
        "n": float(n),
        "start_crossings": float(start_crossings),
        "resolve_steps": float(resolved["steps"]),  # type: ignore[arg-type]
        "final_crossings": float(resolved["crossings"]),  # type: ignore[arg-type]
        "min_drop": float(resolved["min_drop"]),  # type: ignore[arg-type]
    }


CHECKS = (
    ("N1a", "general_position_error", 1e-12),
    ("N1b", "collinear_detect_error", 1e-12),
    ("N2", "matching_count_error", 1e-12),
    ("N3", "length_drop_error", 1e-12),
    ("N4", "crossing_increase_error", 1e-12),
    ("N5", "showcase_terminate_error", 1e-12),
    ("N6", "min_length_error", 1e-12),
    ("N7", "hundred_error", 1e-12),
    ("N8", "descent_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--n",
        type=int,
        default=None,
        help="resolve a scrambled matching on the n-point parabola instance",
    )
    args = parser.parse_args(argv)

    if args.n is not None:
        red, blue = parabola_instance(args.n)
        start = scrambled_matching(args.n)
        resolved = resolve_crossings(red, blue, start)
        print(
            f"n={args.n} start_crossings={len(crossing_pairs(red, blue, start))} "
            f"steps={resolved['steps']} final_crossings={resolved['crossings']} "
            f"min_drop={resolved['min_drop']:.6g}"
        )
        print("matching", " ".join(str(index) for index in resolved["matching"]))  # type: ignore[union-attr]

    if args.check or args.n is None:
        row = unit_row()
        failed = []
        for pid, col, limit in CHECKS:
            value = row[col]
            ok = value < limit
            mark = "OK" if ok else "FAIL"
            print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g})")
            if not ok:
                failed.append(pid)
        print(
            f"n={int(row['n'])} start_crossings={int(row['start_crossings'])} "
            f"steps={int(row['resolve_steps'])} final_crossings={int(row['final_crossings'])} "
            f"min_drop={row['min_drop']:.6g} showcase_drop={row['showcase_length_drop']:.6g}"
        )
        if args.check and failed:
            print("failed:", ", ".join(failed), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
