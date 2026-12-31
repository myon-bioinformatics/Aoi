"""research/state_space_bound_math: search / lower-bound / queue checks (#1119)."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/state_space_bound_math.py"

_spec = importlib.util.spec_from_file_location("state_space_bound_math", SCRIPT)
assert _spec is not None and _spec.loader is not None
sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb)


class StateSpaceBoundMathTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK C1", proc.stdout)
        self.assertIn("OK C2", proc.stdout)
        self.assertIn("OK C5", proc.stdout)

    def test_shortest_distance_exact_and_bounded(self):
        successors = lambda s: (s + 1, s + 3)  # noqa: E731
        self.assertEqual(sb.shortest_distance(successors, 0, lambda s: s >= 10), 4)
        self.assertTrue(sb.reachable_within(successors, 0, lambda s: s >= 10, depth=4))
        self.assertFalse(sb.reachable_within(successors, 0, lambda s: s >= 10, depth=3))
        self.assertIsNone(sb.shortest_distance(lambda s: (s,), 0, lambda s: s == 1))
        self.assertEqual(sb.shortest_distance(successors, 10, lambda s: s >= 10), 0)

    def test_abstraction_lower_bound_and_violations(self):
        concrete_edges = [(s, s + 1) for s in range(12)] + [(0, 5)]
        abstract_of = lambda s: s // 4  # noqa: E731
        good = {(0, 1), (1, 2), (2, 3)}
        self.assertEqual(sb.abstraction_violations(concrete_edges, abstract_of, good), [])
        self.assertTrue(sb.abstraction_violations(concrete_edges, abstract_of, {(0, 1)}))
        lower = sb.abstract_lower_bound(lambda a: (a + 1,), 0, lambda a: a >= 3)
        self.assertEqual(lower, 3)
        concrete = sb.shortest_distance(lambda s: (s + 1,), 0, lambda s: s >= 12)
        self.assertLessEqual(lower, concrete)

    def test_bound_sandwich(self):
        self.assertEqual(
            sb.bound_sandwich(lower=90, upper=100),
            {"lower": 90, "upper": 100, "gap": 10, "optimal": False},
        )
        self.assertTrue(sb.bound_sandwich(lower=100, upper=100)["optimal"])
        with self.assertRaises(ValueError):
            sb.bound_sandwich(lower=101, upper=100)

    def test_frame_timing_definitions(self):
        self.assertEqual(sb.elapsed_frames(10, 110), 100)
        self.assertEqual(sb.elapsed_frames(10, 110, inclusive=True), 101)
        self.assertAlmostEqual(sb.frames_to_seconds(120, fps=60.0), 2.0)
        self.assertAlmostEqual(
            sb.timing_residual_seconds(120, seconds=2.0, fps=60.0), 0.0, places=12
        )
        # Inclusive count reported against a difference definition: +1 period.
        self.assertAlmostEqual(
            sb.timing_residual_seconds(120, seconds=121 / 60.0, fps=60.0),
            1 / 60.0,
            places=12,
        )
        with self.assertRaises(ValueError):
            sb.elapsed_frames(110, 10)

    def test_backlog_and_overflow(self):
        arrivals = [5.0, 0.0, 0.0, 4.0]
        self.assertEqual(
            sb.backlog_series(arrivals, service_per_frame=2.0), [3.0, 1.0, 0.0, 2.0]
        )
        self.assertEqual(
            sb.first_overflow_frame(arrivals, service_per_frame=2.0, capacity=2.5), 0
        )
        self.assertIsNone(
            sb.first_overflow_frame(arrivals, service_per_frame=2.0, capacity=3.0)
        )
        self.assertAlmostEqual(
            sb.peak_load_lower_bound(total_arrivals=9.0, window_frames=4), 2.25
        )

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            sb.bound_sandwich(lower=-1, upper=5)
        with self.assertRaises(ValueError):
            sb.frames_to_seconds(10, fps=0.0)
        with self.assertRaises(ValueError):
            sb.backlog_series([1.0], service_per_frame=0.0)
        with self.assertRaises(ValueError):
            sb.backlog_series([-1.0], service_per_frame=1.0)
        with self.assertRaises(ValueError):
            sb.peak_load_lower_bound(total_arrivals=1.0, window_frames=0)


if __name__ == "__main__":
    unittest.main()
