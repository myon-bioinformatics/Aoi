"""Unit tests for nagoyalib.pipeline_xray."""

from __future__ import annotations

import math
import unittest

from nagoyalib.pipeline_xray import pipeline_xray


class PipelineXrayTests(unittest.TestCase):
    def test_identifies_critical_bottleneck_and_shadowed_parallel_job(self) -> None:
        jobs = {
            "lint": {"needs": [], "duration_s": 10.0},
            "slow-build": {"needs": [], "duration_s": 80.0},
            "package": {"needs": ["lint", "slow-build"], "duration_s": 20.0},
        }
        res = pipeline_xray(jobs)
        self.assertAlmostEqual(res["total_duration_s"], 100.0, places=6)
        self.assertEqual(res["critical_jobs"], ["slow-build", "package"])
        self.assertEqual(res["shadowed_jobs"], ["lint"])
        self.assertAlmostEqual(res["slack_s"]["lint"], 70.0, places=6)

    def test_invalid_inputs_and_cycle_rejected(self) -> None:
        with self.assertRaises(ValueError):
            pipeline_xray({})
        with self.assertRaises(ValueError):
            pipeline_xray({"a": {"needs": ["missing"], "duration_s": 1.0}})
        with self.assertRaises(ValueError):
            pipeline_xray({"a": {"needs": [], "duration_s": math.nan}})
        with self.assertRaises(ValueError):
            pipeline_xray({"a": {"needs": ["b"], "duration_s": 1.0}, "b": {"needs": ["a"], "duration_s": 1.0}})

    def test_missing_duration_is_not_an_observed_zero(self) -> None:
        with self.assertRaisesRegex(ValueError, "duration_s"):
            pipeline_xray({"unobserved": {}})
        self.assertEqual(pipeline_xray({"observed": {"duration_s": 0}})["total_duration_s"], 0.0)

    def test_rejects_numeric_overflow_before_emitting_a_report(self) -> None:
        with self.assertRaisesRegex(ValueError, "duration_s"):
            pipeline_xray({"a": {"duration_s": 10**1000}})
        with self.assertRaisesRegex(ValueError, "path duration"):
            pipeline_xray({"a": {"duration_s": 1e308},
                           "b": {"needs": ["a"], "duration_s": 1e308}})

    def test_job_and_edge_order_do_not_change_the_result(self) -> None:
        jobs = {"a": {"duration_s": 4}, "b": {"duration_s": 9},
                "c": {"duration_s": 1, "needs": ["a", "b"]}}
        reordered = {**dict(reversed(list(jobs.items()))),
                     "c": {"duration_s": 1, "needs": ["b", "a", "a"]}}
        self.assertEqual(pipeline_xray(jobs), pipeline_xray(reordered))


if __name__ == "__main__":
    unittest.main()
