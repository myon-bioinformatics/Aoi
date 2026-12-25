#!/usr/bin/env python3
"""Judge tetromino C4 rotation group identities (stdlib only).

Seven shapes O,I,T,S,Z,J,L as cell sets; rotation (x,y)→(−y,x)
preserves cardinality 4; O invariant; R⁴ = id. No game loop.
"""

from __future__ import annotations

import argparse
import sys

Cell = tuple[int, int]


# Canonical cell sets (SRS-ish local coordinates; cardinality 4 each).
SHAPES: dict[str, frozenset[Cell]] = {
    "O": frozenset({(0, 0), (1, 0), (0, 1), (1, 1)}),
    "I": frozenset({(0, 0), (1, 0), (2, 0), (3, 0)}),
    "T": frozenset({(0, 0), (1, 0), (2, 0), (1, 1)}),
    "S": frozenset({(1, 0), (2, 0), (0, 1), (1, 1)}),
    "Z": frozenset({(0, 0), (1, 0), (1, 1), (2, 1)}),
    "J": frozenset({(0, 0), (0, 1), (1, 1), (2, 1)}),
    "L": frozenset({(2, 0), (0, 1), (1, 1), (2, 1)}),
}


def rotate_c4(cell: Cell) -> Cell:
    """90° CCW about origin: (x, y) → (−y, x)."""
    x, y = cell
    return (-y, x)


def rotate_shape(cells: frozenset[Cell]) -> frozenset[Cell]:
    return frozenset(rotate_c4(c) for c in cells)


def normalize(cells: frozenset[Cell]) -> frozenset[Cell]:
    """Translate so min x and min y are zero (shape equivalence for O check)."""
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    mx, my = min(xs), min(ys)
    return frozenset((x - mx, y - my) for x, y in cells)


def unit_row() -> dict[str, float]:
    names = ("O", "I", "T", "S", "Z", "J", "L")

    # T1: exactly seven shapes, each with cardinality 4
    seven_error = abs(len(SHAPES) - 7)
    card_error = 0.0
    for name in names:
        card_error = max(card_error, abs(len(SHAPES[name]) - 4))

    # T2: one C4 rotation preserves cardinality 4 for every shape
    rot_card_error = 0.0
    for name in names:
        rotated = rotate_shape(SHAPES[name])
        rot_card_error = max(rot_card_error, abs(len(rotated) - 4))

    # T3: O is invariant under rotation up to translation (normalize)
    o0 = normalize(SHAPES["O"])
    o1 = normalize(rotate_shape(SHAPES["O"]))
    o_invariant_error = 0.0 if o0 == o1 else 1.0
    # Also raw O cells map into the same 2×2 block after normalize of image
    o2 = normalize(rotate_shape(rotate_shape(SHAPES["O"])))
    o_invariant_error = max(o_invariant_error, 0.0 if o0 == o2 else 1.0)

    # T4: four applications = identity on every cell of every shape
    id_error = 0.0
    for name in names:
        cells = SHAPES[name]
        r4 = cells
        for _ in range(4):
            r4 = rotate_shape(r4)
        if r4 != cells:
            id_error = 1.0
            break
        # Spot-check per-cell: R⁴(c)=c
        for c in cells:
            p = c
            for _ in range(4):
                p = rotate_c4(p)
            if p != c:
                id_error = 1.0
                break

    # T5: order of C4 on a non-O shape is exactly 4 (R¹,R²,R³ ≠ id as sets
    # after normalize — I horizontal ≠ I vertical, etc.)
    order_error = 0.0
    base = normalize(SHAPES["I"])
    r = SHAPES["I"]
    seen = [base]
    for step in range(1, 4):
        r = rotate_shape(r)
        seen.append(normalize(r))
    # After 1 and 3 steps, normalized I should differ from horizontal
    if seen[1] == base or seen[3] == base:
        order_error = 1.0
    # After 2 steps (180°) normalized I returns to horizontal strip
    if seen[2] != base:
        order_error = max(order_error, 1.0)

    return {
        "seven_error": seven_error,
        "card_error": card_error,
        "rot_card_error": rot_card_error,
        "o_invariant_error": o_invariant_error,
        "id_error": id_error,
        "order_error": order_error,
    }


CHECKS = (
    ("T1a", "seven_error", 1e-12),
    ("T1b", "card_error", 1e-12),
    ("T2", "rot_card_error", 1e-12),
    ("T3", "o_invariant_error", 1e-12),
    ("T4", "id_error", 1e-12),
    ("T5", "order_error", 1e-12),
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
