import unittest

from dragolib.gait import gait_comparison_gif


class GaitComparisonTests(unittest.TestCase):
    def test_reject_misaligned_tracks_before_optional_rendering(self):
        first = [{"phase": 0}]
        for last in ([], [{"phase": .5}], first * 2):
            with self.assertRaises(ValueError):
                gait_comparison_gif({"a": first, "b": first, "c": last}, "", image_modules=())
        with self.assertRaises(ValueError):
            gait_comparison_gif({"a": first}, "", image_modules=())
        with self.assertRaises(ValueError):
            gait_comparison_gif(dict.fromkeys("abc", first), "", image_modules=(), duration_ms=95)
