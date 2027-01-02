"""Unit tests for Aoi triglib MagSafe gap attenuation / hysteresis (#1103)."""

from __future__ import annotations

import math
import unittest

import aoi  # noqa: F401 — activate sibling path layout
from triglib import magsafe_gap_attenuation, magsafe_gap_curve, magsafe_gap_state


class MagSafeGapMathTests(unittest.TestCase):
    def test_attenuation_endpoints_and_half_point(self):
        self.assertEqual(magsafe_gap_attenuation(gap_mm=0.0)["attenuation"], 1.0)
        half = magsafe_gap_attenuation(gap_mm=0.0)["half_attenuation_gap_mm"]
        self.assertAlmostEqual(half, 2.0 * (2.0 ** (1.0 / 3.0) - 1.0), places=12)
        self.assertAlmostEqual(
            magsafe_gap_attenuation(gap_mm=half)["attenuation"], 0.5, places=12)
        values = [magsafe_gap_attenuation(gap_mm=g)["attenuation"]
                  for g in (0.0, 1.0, 2.0, 4.0, 8.0)]
        self.assertEqual(values, sorted(values, reverse=True))
        # At gap == reference the factor is (1/2)**exponent exactly.
        self.assertAlmostEqual(
            magsafe_gap_attenuation(gap_mm=2.0, exponent=3.0)["attenuation"],
            0.125, places=12)

    def test_hysteresis_band_depends_on_history(self):
        # Inside (capture, release] the same gap is free or held.
        approaching = magsafe_gap_state(gap_mm=3.0, was_snapped=False)
        retreating = magsafe_gap_state(gap_mm=3.0, was_snapped=True)
        self.assertFalse(approaching["snapped"])
        self.assertEqual(approaching["regime"], "free")
        self.assertTrue(retreating["snapped"])
        self.assertEqual(retreating["regime"], "held")
        self.assertTrue(approaching["in_hysteresis_band"])
        self.assertEqual(approaching["hysteresis_band_mm"], 2.0)
        # Thresholds themselves: capture snaps, release still holds.
        self.assertTrue(magsafe_gap_state(gap_mm=2.0, was_snapped=False)["snapped"])
        self.assertTrue(magsafe_gap_state(gap_mm=4.0, was_snapped=True)["snapped"])
        released = magsafe_gap_state(gap_mm=4.5, was_snapped=True)
        self.assertFalse(released["snapped"])
        self.assertEqual(released["regime"], "released")
        self.assertAlmostEqual(released["margin_mm"], 2.5, places=12)

    def test_curve_branches_disagree_only_in_the_band(self):
        curve = magsafe_gap_curve()
        rows = curve["samples"]
        self.assertEqual(len(rows), 41)
        self.assertEqual(rows[0]["attenuation"], 1.0)
        for row in rows:
            disagree = row["approaching_snapped"] != row["retreating_snapped"]
            self.assertEqual(disagree, 2.0 < row["gap_mm"] <= 4.0)
        self.assertTrue(math.isfinite(curve["half_attenuation_gap_mm"]))

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            magsafe_gap_attenuation(gap_mm=-1.0)
        with self.assertRaises(ValueError):
            magsafe_gap_attenuation(gap_mm=1.0, reference_gap_mm=0.0)
        with self.assertRaises(ValueError):
            magsafe_gap_state(gap_mm=1.0, was_snapped=False,
                              capture_gap_mm=4.0, release_gap_mm=2.0)
        with self.assertRaises(ValueError):
            magsafe_gap_state(gap_mm=1.0, was_snapped=1)
        with self.assertRaises(ValueError):
            magsafe_gap_curve(sample_count=1)


if __name__ == "__main__":
    unittest.main()
