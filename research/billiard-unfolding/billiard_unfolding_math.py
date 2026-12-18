#!/usr/bin/env python3
"""Rectangular billiard unfolding: N wall hits → X lattice ways into a pocket.

Classic method of images on a rectangle (square is the default aspect). A
primitive direction (m, n) with gcd(m, n) = 1 reaches a corner after exactly
m + n − 2 reflections. Pocket parity:

  NE (opposite): m odd,  n odd
  SE:            m odd,  n even
  NW:            m even, n odd

Combinatorial counts are independent of table aspect; aspect only sets the
launch angle θ = arctan((n·height)/(m·width)). Stdlib only — no animation,
no incidence/reflection-angle legends: just (m, n) pairs and X = |ways|.
"""

from __future__ import annotations

import argparse
import math
import sys
from math import gcd
from typing import Iterable

POCKETS = ("NE", "NW", "SE")
DEFAULT_N = 10  # textbook short: square table, 10 reflections into NE → X = 4


def _positive_int(value: int, name: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative int")
    return value


def _positive_size(value: int, name: str) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be an int >= 1")
    return value


def _pocket(value: str) -> str:
    key = value.upper()
    if key not in POCKETS:
        raise ValueError(f"pocket must be one of {POCKETS}")
    return key


def reflections(m: int, n: int) -> int:
    """Wall hits before the first corner for primitive lattice (m, n)."""
    m = _positive_size(m, "m")
    n = _positive_size(n, "n")
    if gcd(m, n) != 1:
        raise ValueError("m and n must be coprime (primitive path)")
    return m + n - 2


def pocket_of(m: int, n: int) -> str:
    """Corner hit by primitive (m, n) starting from SW."""
    m = _positive_size(m, "m")
    n = _positive_size(n, "n")
    if gcd(m, n) != 1:
        raise ValueError("m and n must be coprime (primitive path)")
    mo, no = m % 2, n % 2
    if mo and no:
        return "NE"
    if mo and not no:
        return "SE"
    if not mo and no:
        return "NW"
    raise ValueError("both even is impossible when gcd(m, n) = 1")


def launch_slope(m: int, n: int, *, width: float = 1.0, height: float = 1.0) -> float:
    """Unfolded slope dy/dx = (n·height)/(m·width) for rectangle width×height."""
    m = _positive_size(m, "m")
    n = _positive_size(n, "n")
    if not math.isfinite(width) or width <= 0:
        raise ValueError("width must be finite and positive")
    if not math.isfinite(height) or height <= 0:
        raise ValueError("height must be finite and positive")
    return (n * height) / (m * width)


def lattice_ways(n_reflections: int, *, pocket: str = "NE") -> list[tuple[int, int]]:
    """All primitive (m, n) with exactly ``n_reflections`` hits into ``pocket``.

    Enumerates m + n = N + 2 with gcd(m, n) = 1 and the pocket parity filter.
    No angle / path / condition legends — lattice pairs only.
    """
    n_ref = _positive_int(n_reflections, "n_reflections")
    target = _pocket(pocket)
    total = n_ref + 2
    out: list[tuple[int, int]] = []
    for m in range(1, total):
        n = total - m
        if gcd(m, n) != 1:
            continue
        if pocket_of(m, n) == target:
            out.append((m, n))
    return out


def count_ways(n_reflections: int, *, pocket: str = "NE") -> int:
    """X = number of lattice ways for N reflections into the pocket."""
    return len(lattice_ways(n_reflections, pocket=pocket))


def count_table(
    n_values: Iterable[int],
    *,
    pocket: str = "NE",
) -> list[dict[str, int | str]]:
    """Tabulate N → X for several reflection counts."""
    target = _pocket(pocket)
    rows: list[dict[str, int | str]] = []
    for n_ref in n_values:
        n_ref_i = _positive_int(n_ref, "n_reflections")
        rows.append(
            {
                "N": n_ref_i,
                "X": count_ways(n_ref_i, pocket=target),
                "pocket": target,
            }
        )
    return rows


def fold_point(x: float, y: float, *, width: float = 1.0, height: float = 1.0) -> tuple[float, float]:
    """Map unfolded plane coordinates back into [0, width] × [0, height]."""
    if not math.isfinite(width) or width <= 0:
        raise ValueError("width must be finite and positive")
    if not math.isfinite(height) or height <= 0:
        raise ValueError("height must be finite and positive")
    # Reflect across tile boundaries.
    tx = x / width
    ty = y / height
    ix, iy = math.floor(tx), math.floor(ty)
    fx, fy = tx - ix, ty - iy
    if ix % 2:
        fx = 1.0 - fx
    if iy % 2:
        fy = 1.0 - fy
    return fx * width, fy * height


def wall_hits_along_segment(m: int, n: int) -> int:
    """Count interior grid-line crossings on the segment (0,0)→(m,n).

    Equals m + n − gcd(m, n); for primitive paths this is m + n − 1 crossings
    of vertical or horizontal lines, of which the final lattice point is the
    corner (not a wall bounce). Wall reflections before the corner = m+n−2.
    """
    m = _positive_size(m, "m")
    n = _positive_size(n, "n")
    return m + n - gcd(m, n)


def unit_row(*, showcase_n: int = DEFAULT_N) -> dict[str, float]:
    """Identity row for pre-registered propositions (N→X and lattice filters)."""
    n_ref = _positive_int(showcase_n, "showcase_n")
    ways = lattice_ways(n_ref, pocket="NE")
    x = len(ways)

    # B1: showcase N=10 → classic X=4 with exact pairs
    expected_10 = {(1, 11), (5, 7), (7, 5), (11, 1)}
    ways_10 = set(lattice_ways(10, pocket="NE"))
    showcase_pair_error = 0.0 if ways_10 == expected_10 else 1.0
    showcase_count_error = abs(float(count_ways(10, pocket="NE")) - 4.0)

    # B2: every returned pair has reflections==N and pocket NE
    filter_error = 0.0
    for m, n in ways:
        if reflections(m, n) != n_ref or pocket_of(m, n) != "NE":
            filter_error = 1.0
            break

    # B3: odd N cannot hit NE (both parities odd ⇒ N+2 even ⇒ N even)
    odd_ne_error = 0.0
    for odd in (1, 3, 5, 7, 9, 11):
        if count_ways(odd, pocket="NE") != 0:
            odd_ne_error = 1.0
            break

    # B4: wall-hit identity vs m+n−gcd; primitive ⇒ reflections = crossings−1
    identity_error = 0.0
    for m, n in ((1, 1), (1, 2), (2, 1), (3, 4), (5, 7), (8, 15)):
        crossings = wall_hits_along_segment(m, n)
        if crossings != m + n - gcd(m, n):
            identity_error = 1.0
            break
        if gcd(m, n) == 1 and reflections(m, n) != crossings - 1:
            identity_error = 1.0
            break

    # B5: (m,n) ↔ (n,m) swaps NE with itself and SE↔NW
    swap_error = 0.0
    for m, n in ((1, 2), (3, 5), (4, 7)):
        if pocket_of(m, n) == "NE" and pocket_of(n, m) != "NE":
            swap_error = 1.0
        if pocket_of(m, n) == "SE" and pocket_of(n, m) != "NW":
            swap_error = 1.0
        if pocket_of(m, n) == "NW" and pocket_of(n, m) != "SE":
            swap_error = 1.0

    # B6: fold of endpoint (m,n) lands on the claimed pocket corner of unit square
    fold_error = 0.0
    corners = {"NE": (1.0, 1.0), "SE": (1.0, 0.0), "NW": (0.0, 1.0)}
    for m, n in ((1, 1), (1, 2), (2, 1), (3, 5), (5, 7)):
        px, py = fold_point(float(m), float(n))
        cx, cy = corners[pocket_of(m, n)]
        if abs(px - cx) > 1e-12 or abs(py - cy) > 1e-12:
            fold_error = 1.0
            break

    return {
        "showcase_n": float(n_ref),
        "showcase_x": float(x),
        "showcase_count_error": showcase_count_error,
        "showcase_pair_error": showcase_pair_error,
        "filter_error": filter_error,
        "odd_ne_error": odd_ne_error,
        "identity_error": identity_error,
        "swap_error": swap_error,
        "fold_error": fold_error,
    }


CHECKS = (
    ("B1a", "showcase_count_error", 1e-12),
    ("B1b", "showcase_pair_error", 1e-12),
    ("B2", "filter_error", 1e-12),
    ("B3", "odd_ne_error", 1e-12),
    ("B4", "identity_error", 1e-12),
    ("B5", "swap_error", 1e-12),
    ("B6", "fold_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--n",
        type=int,
        default=None,
        help="reflection count N; print X and lattice ways for --pocket",
    )
    parser.add_argument("--pocket", default="NE", help="NE (default), NW, or SE")
    parser.add_argument(
        "--table",
        type=int,
        nargs="*",
        default=None,
        help="print N→X rows for given N values (default 0..20 if flag alone)",
    )
    args = parser.parse_args(argv)

    if args.n is not None:
        pocket = _pocket(args.pocket)
        ways = lattice_ways(args.n, pocket=pocket)
        print(f"N={args.n} pocket={pocket} X={len(ways)}")
        for m, n in ways:
            slope = launch_slope(m, n)
            print(f"  (m,n)=({m},{n})  reflections={reflections(m, n)}  slope={slope:.6g}")

    if args.table is not None:
        values = args.table if args.table else list(range(0, 21))
        for row in count_table(values, pocket=args.pocket):
            print(f"N={row['N']:2d}  X={row['X']:2d}  pocket={row['pocket']}")

    if args.check or (args.n is None and args.table is None):
        row = unit_row()
        failed = []
        for pid, col, limit in CHECKS:
            value = row[col]
            ok = value < limit
            mark = "OK" if ok else "FAIL"
            print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g})")
            if not ok:
                failed.append(pid)
        if args.check and failed:
            print("failed:", ", ".join(failed), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
