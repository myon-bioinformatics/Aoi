"""Unit tests for Aoi triglib grid placement (#1174)."""

from __future__ import annotations

import unittest

import aoi  # noqa: F401 — activate sibling path layout
from triglib import (
    clamp_point_to_bounds,
    classify_grid_placement,
    grid_cell_center,
    nearest_free_grid_cell,
    snap_to_grid_cell,
)


class GridPlacementMathTests(unittest.TestCase):
    def test_snap_cell_and_center(self):
        snapped = snap_to_grid_cell(x=25.0, y=5.0, cell_size=10.0)
        self.assertEqual(snapped["cell"], (2, 0))
        self.assertEqual(snapped["center"], (25.0, 5.0))
        self.assertEqual(snapped["offset"], (0.0, 0.0))
        # Boundary points belong to the right / lower cell (floor rule).
        self.assertEqual(
            snap_to_grid_cell(x=20.0, y=10.0, cell_size=10.0)["cell"], (2, 1))
        self.assertEqual(
            snap_to_grid_cell(x=-0.1, y=0.0, cell_size=10.0)["cell"], (-1, 0))
        self.assertEqual(
            grid_cell_center(column=7, row=7, cell_size=10.0), (75.0, 75.0))
        self.assertEqual(
            snap_to_grid_cell(
                x=105.0, y=55.0, cell_size=10.0,
                origin_x=100.0, origin_y=50.0)["cell"], (0, 0))

    def test_place_reject_bounds_and_occupied(self):
        board = {"columns": 8, "rows": 8, "cell_size": 10.0}
        placed = classify_grid_placement(x=25.0, y=35.0, **board)
        self.assertEqual(placed["state"], "place")
        self.assertEqual(placed["cell"], (2, 3))
        self.assertEqual(placed["center"], (25.0, 35.0))
        self.assertIsNone(placed["suggested_cell"])
        # Right / bottom edge exactly is outside, not clamped into place.
        for x, y in ((80.0, 5.0), (5.0, 80.0), (-1.0, 5.0), (5.0, -1.0)):
            rejected = classify_grid_placement(x=x, y=y, **board)
            self.assertEqual(rejected["state"], "reject_out_of_bounds")
        occupied = classify_grid_placement(
            x=25.0, y=35.0, occupied=((2, 3),), **board)
        self.assertEqual(occupied["state"], "reject_occupied")
        # Nearest free by Manhattan distance, ties by row then column.
        self.assertEqual(occupied["suggested_cell"], (2, 2))

    def test_nearest_free_and_full_board(self):
        self.assertEqual(
            nearest_free_grid_cell(
                column=0, row=0, columns=2, rows=2,
                occupied=((0, 0), (1, 0), (0, 1))),
            (1, 1))
        self.assertIsNone(
            nearest_free_grid_cell(
                column=0, row=0, columns=1, rows=1, occupied=((0, 0),)))
        full = classify_grid_placement(
            x=5.0, y=5.0, columns=1, rows=1, cell_size=10.0,
            occupied=((0, 0),))
        self.assertEqual(full["state"], "reject_occupied")
        self.assertIsNone(full["suggested_cell"])

    def test_free_placement_clamp(self):
        inside = clamp_point_to_bounds(
            x=5.0, y=5.0, min_x=0.0, min_y=0.0, max_x=10.0, max_y=10.0)
        self.assertEqual(inside["point"], (5.0, 5.0))
        self.assertFalse(inside["clamped"])
        outside = clamp_point_to_bounds(
            x=-3.0, y=12.0, min_x=0.0, min_y=0.0, max_x=10.0, max_y=10.0)
        self.assertEqual(outside["point"], (0.0, 10.0))
        self.assertTrue(outside["clamped_x"])
        self.assertTrue(outside["clamped_y"])

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            snap_to_grid_cell(x=0.0, y=0.0, cell_size=0.0)
        with self.assertRaises(ValueError):
            classify_grid_placement(
                x=0.0, y=0.0, columns=0, rows=8, cell_size=10.0)
        with self.assertRaises(ValueError):
            classify_grid_placement(
                x=0.0, y=0.0, columns=8, rows=8, cell_size=10.0,
                occupied=((8, 0),))
        with self.assertRaises(ValueError):
            classify_grid_placement(
                x=0.0, y=0.0, columns=8, rows=8, cell_size=10.0,
                occupied=((1.5, 0),))
        with self.assertRaises(ValueError):
            clamp_point_to_bounds(
                x=0.0, y=0.0, min_x=10.0, min_y=0.0, max_x=0.0, max_y=10.0)


if __name__ == "__main__":
    unittest.main()
