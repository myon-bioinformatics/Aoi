"""Regression tests for pythlib/pixel_arcade_engine.py transferred from Ironmate."""
from __future__ import annotations

import unittest

from pythlib import pixel_arcade_engine as pae


class PixelArcadeEngineTests(unittest.TestCase):
    def test_reversible_pixel_grid_swap_rollback_and_artifact_roundtrip(self):
        grid = pae.ReversiblePixelGrid(4, 4)
        artifact = {
            "schema": "ironmate-pixel-grid/1",
            "width": 4,
            "height": 4,
            "colors": ["#00000000", "#FF0000FF", "#00FF00FF"],
            "pixels": [
                [0, 0, 0, 0],
                [0, 1, 2, 0],
                [0, 0, 0, 0],
                [0, 0, 0, 0],
            ],
        }
        loaded = pae.ReversiblePixelGrid.from_artifact(artifact)
        self.assertEqual(loaded.active_count, 2)
        self.assertFalse(loaded.check_sentinel_collision())

        before = loaded.pixels
        loaded.swap_pixels_reversible(5, 0)
        self.assertTrue(loaded.check_sentinel_collision())
        self.assertNotEqual(loaded.pixels, before)
        loaded.rollback_all()
        self.assertEqual(loaded.pixels, before)
        self.assertFalse(loaded.check_sentinel_collision())
        self.assertEqual(loaded.to_artifact()["pixels"], artifact["pixels"])
        self.assertEqual(grid.active_count, 0)

    def test_invader_sparse_scanner_and_pacman_ghost_probes(self):
        pixels = [
            0, 0, 0, 0,
            0, 1, 1, 0,
            0, 1, 1, 0,
            0, 0, 0, 0,
        ]
        grid = pae.ReversiblePixelGrid(4, 4, pixels)
        scanner = pae.InvaderSparseScanner(grid, quota_per_frame=2)
        coords = list(scanner.iter_active_coords())
        self.assertEqual(coords, [(5, 1, 1), (6, 2, 1), (9, 1, 2), (10, 2, 2)])

        frames = list(scanner.iter_shift_frames(1, 0))
        self.assertGreaterEqual(len(frames), 1)

        probes = pae.PacmanGhostProbes(corner_pos=(0, 0))
        targets = probes.compute_targets(1, 1, 1, 0, (0, 0), (2, 2))
        self.assertIsInstance(targets, pae.ProbeTargets)
        direction = probes.estimate_local_direction(grid, 1, 1)
        self.assertEqual(len(direction), 2)

        down = probes.adaptive_downscale_2x(grid)
        self.assertEqual((down.width, down.height), (2, 2))
        self.assertGreaterEqual(down.active_count, 1)


if __name__ == "__main__":
    unittest.main()
