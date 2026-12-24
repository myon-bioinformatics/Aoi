#!/usr/bin/env python3
"""Judge a quarter-turn tile and a one-cell board advance.

A rectangular tile of sides (width, height) turned by 90 degrees becomes
(height, width). Four turns restore the sides. A non-square tile changes
orientation after one turn. Each typed character advances the board by
one cell, so after n characters the column index is n when the first
cell is 0. Gravity and the rubber band live in SciSeqInfSuites. The
discrete feed lives in FluidFullSpeedSimulation. No animation.
"""

from __future__ import annotations

import argparse, sys


Tile = tuple[int, int]


def quarter_turn(tile: Tile) -> Tile:
    width, height = tile
    if width <= 0 or height <= 0:
        raise ValueError("tile sides must be positive")
    return (height, width)


def advance_column(column: int, typed: int) -> int:
    if column < 0 or typed < 0:
        raise ValueError("column and typed count must be nonnegative")
    return column + typed


def unit_row() -> dict[str, float]:
    square_error = abs(quarter_turn((2, 2))[0] - 2) + abs(quarter_turn((2, 2))[1] - 2)
    swap_error = 0.0
    tile = (3, 1)
    turned = quarter_turn(tile)
    swap_error = max(swap_error, abs(turned[0] - 1), abs(turned[1] - 3))

    restore_error = 0.0
    current = (3, 1)
    for _ in range(4):
        current = quarter_turn(current)
    restore_error = abs(current[0] - 3) + abs(current[1] - 1)

    orientation_error = 0.0 if quarter_turn((3, 1)) != (3, 1) else 1.0

    advance_error = 0.0
    for typed in range(0, 6):
        advance_error = max(advance_error, abs(advance_column(0, typed) - typed))
    advance_error = max(advance_error, abs(advance_column(2, 3) - 5))

    return {
        "square_error": float(square_error),
        "swap_error": float(swap_error),
        "restore_error": float(restore_error),
        "orientation_error": float(orientation_error),
        "advance_error": float(advance_error),
    }


CHECKS = (
    ("QT1", "square_error", 1e-12),
    ("QT2", "swap_error", 1e-12),
    ("QT3", "restore_error", 1e-12),
    ("QT4", "orientation_error", 1e-12),
    ("QT5", "advance_error", 1e-12),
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
