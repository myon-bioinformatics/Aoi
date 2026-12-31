"""3D工房向け退避判定・ダイヤル角度/ストッパーε・等間隔整列（Aoi #750）。"""
import math
import unittest

import aoi  # noqa: F401 — activate sibling path layout
from triglib import (
    clamp_forward_rotation,
    classify_stash_drop,
    equal_spacing_positions,
    forward_rotation_deg,
    polar_angle_deg,
    stopper_reached,
)


class PolarAngleTests(unittest.TestCase):
    def test_clockwise_from_top(self):
        self.assertEqual(polar_angle_deg(x=0, y=-1), 0.0)    # 真上
        self.assertEqual(polar_angle_deg(x=1, y=0), 90.0)    # 右
        self.assertEqual(polar_angle_deg(x=0, y=1), 180.0)   # 真下
        self.assertEqual(polar_angle_deg(x=-1, y=0), 270.0)  # 左

    def test_center_offset_and_undefined_center(self):
        self.assertAlmostEqual(
            polar_angle_deg(x=11, y=10, center_x=10, center_y=10), 90.0)
        with self.assertRaises(ValueError):
            polar_angle_deg(x=10, y=10, center_x=10, center_y=10)


class ForwardRotationTests(unittest.TestCase):
    def test_wraparound_boundary(self):
        self.assertEqual(forward_rotation_deg(start_deg=350, current_deg=10), 20.0)
        self.assertEqual(forward_rotation_deg(start_deg=10, current_deg=350), 340.0)
        self.assertEqual(forward_rotation_deg(start_deg=0, current_deg=360), 0.0)
        self.assertEqual(forward_rotation_deg(start_deg=359.5, current_deg=0.5), 1.0)

    def test_clamp_never_backwards_or_past_stopper(self):
        self.assertEqual(clamp_forward_rotation(rotation_deg=-5, travel_deg=100), 0.0)
        self.assertEqual(clamp_forward_rotation(rotation_deg=130, travel_deg=100), 100.0)
        self.assertEqual(clamp_forward_rotation(rotation_deg=42, travel_deg=100), 42.0)

    def test_stopper_epsilon_boundary(self):
        self.assertFalse(stopper_reached(rotation_deg=93.9, travel_deg=100, eps_deg=6))
        self.assertTrue(stopper_reached(rotation_deg=94.0, travel_deg=100, eps_deg=6))
        self.assertTrue(stopper_reached(rotation_deg=100.0, travel_deg=100, eps_deg=0))
        self.assertFalse(stopper_reached(rotation_deg=99.9, travel_deg=100, eps_deg=0))


class StashDropTests(unittest.TestCase):
    def test_outside_viewport_stashes_boundary_keeps(self):
        base = dict(width=400, height=300)
        self.assertEqual(classify_stash_drop(x=-1, y=150, **base)["state"], "stash")
        self.assertEqual(classify_stash_drop(x=401, y=150, **base)["state"], "stash")
        self.assertEqual(classify_stash_drop(x=0, y=150, **base)["state"], "keep")
        self.assertEqual(classify_stash_drop(x=400, y=300, **base)["state"], "keep")

    def test_flick_outward_stashes_inward_or_slow_keeps(self):
        base = dict(width=400, height=300, flick_speed=800)
        # 右端近くで右向きフリック → 退避
        r = classify_stash_drop(x=390, y=150, velocity_x=900, velocity_y=0, **base)
        self.assertEqual((r["state"], r["flicked"], r["nearest_edge"]),
                         ("stash", True, "right"))
        # 同じ速さでも内向き → 保持
        r = classify_stash_drop(x=390, y=150, velocity_x=-900, velocity_y=0, **base)
        self.assertEqual(r["state"], "keep")
        # 外向きでも遅い → 保持（しきい値境界は到達で退避）
        r = classify_stash_drop(x=390, y=150, velocity_x=799, velocity_y=0, **base)
        self.assertEqual(r["state"], "keep")
        r = classify_stash_drop(x=390, y=150, velocity_x=800, velocity_y=0, **base)
        self.assertEqual(r["state"], "stash")

    def test_margin_shrinks_visible_region(self):
        r = classify_stash_drop(x=10, y=150, width=400, height=300, margin=20)
        self.assertEqual((r["state"], r["outside"]), ("stash", True))
        with self.assertRaises(ValueError):
            classify_stash_drop(x=0, y=0, width=100, height=100, margin=50)


class EqualSpacingTests(unittest.TestCase):
    def test_positions_include_both_ends(self):
        self.assertEqual(equal_spacing_positions(count=3, start=0, end=10),
                         (0.0, 5.0, 10.0))
        self.assertEqual(equal_spacing_positions(count=1, start=0, end=10), (5.0,))
        self.assertEqual(equal_spacing_positions(count=2, start=10, end=0),
                         (10.0, 0.0))
        with self.assertRaises(ValueError):
            equal_spacing_positions(count=0, start=0, end=10)
        with self.assertRaises(ValueError):
            equal_spacing_positions(count=3, start=0, end=math.inf)


if __name__ == "__main__":
    unittest.main()
