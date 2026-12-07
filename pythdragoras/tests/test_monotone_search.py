import math, unittest

from pythlib.monotone_search import bisect_boundary


class MonotoneSearchTests(unittest.TestCase):
    def test_analytic_boundaries(self):
        for threshold in (-1.0, -0.25, 0.0, 0.123, 1.0):
            for inclusive in (False, True):
                predicate = (lambda x: x <= threshold) if inclusive else (lambda x: x < threshold)
                self.assertAlmostEqual(bisect_boundary(predicate, -1, 1), threshold, places=14)

    def test_saturation_and_zero_budget(self):
        self.assertAlmostEqual(bisect_boundary(lambda _: True, 0, 1), 1)
        self.assertAlmostEqual(bisect_boundary(lambda _: False, 0, 1), 0)
        self.assertEqual(bisect_boundary(lambda _: self.fail("predicate called"), -2, 6, 0), 2)
        self.assertEqual(bisect_boundary(lambda _: self.fail("predicate called"), 3, 3), 3)

    def test_original_midpoint_sequence_for_bounded_budgets(self):
        def original(predicate, lo, hi, steps):
            for _ in range(steps):
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if predicate(mid) else (lo, mid)
            return 0.5 * (lo + hi)
        for threshold in (-0.3, 0.0, 0.71):
            for steps in (0, 1, 2, 8, 32, 48, 200):
                predicate = lambda x: x < threshold
                self.assertEqual(bisect_boundary(predicate, -1.0, 1.0, steps),
                                 original(predicate, -1.0, 1.0, steps))

    def test_budget_and_floating_point_stagnation(self):
        seen = []
        def below(x):
            seen.append(x)
            return x < 0.42
        self.assertTrue(0 <= bisect_boundary(below, 0, 1, 4) <= 1)
        self.assertEqual(len(seen), 4)
        seen.clear()
        self.assertAlmostEqual(bisect_boundary(below, 0, 1, 200), 0.42)
        self.assertLess(len(seen), 200)
        self.assertEqual(len(set(seen)), len(seen))

    def test_extreme_and_adjacent_bounds(self):
        self.assertTrue(math.isfinite(bisect_boundary(lambda x: x < 1.5e308, 1e308, 1.7e308)))
        self.assertAlmostEqual(bisect_boundary(lambda x: x < 0, -1e308, 1e308) / 1e308, 0)
        lo, hi = 1.0, math.nextafter(1.0, math.inf)
        self.assertIn(bisect_boundary(lambda _: self.fail("predicate called"), lo, hi), (lo, hi))

    def test_rejects_bad_contract(self):
        for lo, hi, steps in ((2, 1, 3), (0, math.inf, 3), (math.nan, 1, 3),
                              (False, 1, 3), (0, 1, -1), (0, 1, True), (0, 1, 1.5)):
            with self.subTest(lo=lo, hi=hi, steps=steps):
                with self.assertRaises(ValueError):
                    bisect_boundary(lambda _: True, lo, hi, steps)
        with self.assertRaises(ValueError):
            bisect_boundary(None, 0, 1)
        with self.assertRaises(RuntimeError):
            def failing(_):
                raise RuntimeError("predicate failed")
            bisect_boundary(failing, 0, 1)

    def test_overflow_midpoints_at_zero_and_positive_budgets(self):
        for lo, hi in ((1e308, 1.7e308), (-1.7e308, -1e308)):
            midpoint = lo * 0.5 + hi * 0.5
            self.assertEqual(bisect_boundary(lambda _: self.fail("called"), lo, hi, 0), midpoint)
            seen = []
            def below(x):
                self.assertTrue(math.isfinite(x))
                self.assertTrue(lo <= x <= hi)
                seen.append(x)
                return x < midpoint
            self.assertAlmostEqual(bisect_boundary(below, lo, hi) / midpoint, 1)
            self.assertTrue(seen)
