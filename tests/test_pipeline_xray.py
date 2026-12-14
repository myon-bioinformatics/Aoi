"""Unit tests for canonical pipeline timing analysis."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, call

from nagoyaction import pipeline_xray as _pipeline_xray


def pipeline_xray(jobs, **kwargs):
    import onto
    from ontolib.graph_algorithms import critical_path

    source = Path(os.environ["RFP_ONTO_SOURCE"]).resolve()
    if Path(onto.__file__).resolve() != source:
        raise AssertionError("unexpected ONTO provider")
    return _pipeline_xray(jobs, graph_factory=onto.Graph, critical_path=critical_path, **kwargs)


@unittest.skipUnless(os.environ.get("RFP_ONTO_SOURCE"), "real ONTO is exercised by the RFP CI lane")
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
        for spec in ({}, {"duration_s": None}):
            report = pipeline_xray({"unobserved": spec})
            self.assertIsNone(report["total_duration_s"])
            self.assertIsNone(report["critical_jobs"])
            self.assertIsNone(report["critical_edges"])
            self.assertIsNone(report["critical_path_count"])
            self.assertIsNone(report["shadowed_jobs"])
            self.assertEqual(report["slack_s"], {"unobserved": None})
            self.assertEqual(report["missing_duration_jobs"], ["unobserved"])
            self.assertEqual(report["unexecuted_jobs"], [])
        report = pipeline_xray({"observed": {"duration_s": 0, "status": "completed",
                                               "observed_duration_s": 0}})
        self.assertEqual(report["total_duration_s"], 0.0)
        self.assertEqual(report["observations"]["observed"]["observed_duration_s"], 0.0)
        self.assertEqual(report["critical_path_count"], 1)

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


    def test_incomplete_branch_does_not_prove_global_criticality(self):
        report = pipeline_xray({"fast": {"duration_s": 3}, "missing": {},
                                "join": {"needs": ["fast", "missing"], "duration_s": 2}})
        self.assertEqual(report["earliest_start_s"], {"fast": 0, "missing": 0, "join": None})
        self.assertEqual(report["earliest_finish_s"], {"fast": 3, "missing": None, "join": None})
        self.assertIsNone(report["total_duration_s"])
        self.assertIsNone(report["critical_path_count"])
        self.assertTrue(all(x is None for x in report["slack_s"].values()))
        # The graph must still be validated when durations are missing.
        with self.assertRaisesRegex(ValueError, "cycle"):
            pipeline_xray({"x": {"needs": ["y"]}, "y": {"needs": ["x"]}})

    def test_all_tied_paths_and_only_tight_edges(self):
        # 0.1 + 0.2 and 0.3 are exact decimal ties, not a floating point accident.
        report = pipeline_xray({"a": {"duration_s": 0.1},
                                "b": {"duration_s": 0.2, "needs": ["a"]},
                                "c": {"duration_s": 0.3},
                                "join": {"duration_s": 0, "needs": ["a", "b", "c"]},
                                "isolated": {"duration_s": 0.3}})
        self.assertEqual(report["total_duration_s"], 0.3)
        self.assertEqual(set(report["critical_jobs"]), {"a", "b", "c", "join", "isolated"})
        self.assertEqual({tuple(e) for e in report["critical_edges"]},
                         {("a", "b"), ("b", "join"), ("c", "join")})
        self.assertEqual(report["critical_path_count"], 3)
        self.assertEqual(report["shadowed_jobs"], [])

    def test_exponentially_many_paths_are_counted_not_listed(self):
        jobs = {"start": {"duration_s": 1}}
        previous = ["start"]
        for i in range(30):
            current = [f"{i}-a", f"{i}-b"]
            for n in current:
                jobs[n] = {"duration_s": 1, "needs": previous}
            previous = current
        jobs["end"] = {"duration_s": 1, "needs": previous}
        report = pipeline_xray(jobs)
        self.assertEqual(report["total_duration_s"], 32)
        self.assertEqual(report["critical_path_count"], 2**30)
        self.assertEqual(len(report["critical_edges"]), 120)

    def test_actual_wall_time_wait_and_slack_are_distinct(self):
        report = pipeline_xray({
            "a": {"duration_s": 8, "status": "completed", "started_s": 2, "finished_s": 10},
            "b": {"duration_s": 3, "status": "completed", "started_s": 4, "finished_s": 7},
            "c": {"duration_s": 2, "needs": ["a", "b"], "status": "completed",
                  "started_s": 13, "finished_s": 15},
        }, run_started_s=0, run_finished_s=17)
        self.assertEqual(report["total_duration_s"], 10)
        self.assertEqual(report["observed_wall_time_s"], 17)
        self.assertEqual(report["slack_s"]["b"], 5)
        self.assertEqual(report["observations"]["b"]["wait_s"], 4)
        self.assertEqual(report["observations"]["c"]["wait_s"], 3)
        self.assertEqual(report["observations"]["c"]["observed_duration_s"], 2)
        self.assertEqual(report["observations"]["a"]["wait_s"], 2)
        self.assertEqual(report["unexecuted_jobs"], [])

    def test_unknown_wait_and_explicit_nonexecution(self):
        report = pipeline_xray({
            "a": {"duration_s": 5, "status": "completed", "observed_duration_s": 6},
            "b": {"needs": ["a"], "status": "outcome_unobserved", "started_s": 10},
            "c": {"needs": ["b"], "status": "blocked"},
            "d": {"status": "not_run"}, "e": {},
        })
        self.assertIsNone(report["observed_wall_time_s"])
        self.assertIsNone(report["observations"]["b"]["wait_s"])
        self.assertIsNone(report["observations"]["b"]["observed_duration_s"])
        self.assertIsNone(report["observations"]["c"]["observed_duration_s"])
        self.assertEqual(set(report["unexecuted_jobs"]), {"c", "d"})
        self.assertEqual(report["observations"]["e"]["status"], "evidence_missing")
        self.assertEqual(report["observations"]["a"]["observed_duration_s"], 6)

    def test_observation_projection_does_not_invent_timestamps_or_model_weights(self):
        jobs = {"1": {"duration_s": 1}, "2": {"needs": ["1"]},
                "3": {"needs": ["2"]}, "4": {}, "5": {}}
        run = {"run_id": "a" * 32, "declared_steps": [
            {"sequence": 1, "needs": [], "status": "completed", "elapsed_ms": 0},
            {"sequence": 2, "needs": [1], "status": "failed", "elapsed_ms": 250,
             "failure_kind": "nonzero_exit"},
            {"sequence": 3, "needs": [2], "status": "blocked"},
            {"sequence": 4, "needs": [], "status": "outcome_unobserved"},
            {"sequence": 5, "needs": [], "status": "evidence_missing"},
        ]}
        report = pipeline_xray(jobs, receipt_run=run)
        self.assertEqual(report["observed_run_id"], "a" * 32)
        self.assertEqual(report["observations"]["1"]["observed_duration_s"], 0)
        self.assertEqual(report["observations"]["2"]["observed_duration_s"], 0.25)
        self.assertEqual(report["observations"]["2"]["failure_kind"], "nonzero_exit")
        self.assertEqual(report["unexecuted_jobs"], ["3"])
        self.assertIsNone(report["observed_wall_time_s"])
        self.assertIsNone(report["total_duration_s"])
        for row in report["observations"].values():
            self.assertIsNone(row["wait_s"])

    def test_invalid_evidence_fails_closed(self):
        for spec in ({"duration_s": True}, {"duration_s": -1}, {"duration_s": math.inf},
                     {"duration_s": "1"}, {"status": "not_run", "observed_duration_s": 0},
                     {"status": "evidence_missing", "started_s": 0},
                     {"status": "outcome_unobserved", "finished_s": 0},
                     {"status": "completed", "started_s": 2, "finished_s": 1}):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                pipeline_xray({"a": spec})
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            pipeline_xray({"a": {"status": "completed", "finished_s": 5},
                           "b": {"needs": ["a"], "status": "completed", "started_s": 4}})
        with self.assertRaisesRegex(ValueError, "outside run"):
            pipeline_xray({"a": {"status": "completed", "finished_s": 5}}, run_finished_s=4)
        with self.assertRaisesRegex(ValueError, "before it starts"):
            pipeline_xray({"a": {}}, run_started_s=5, run_finished_s=4)

    def test_rejects_mismatched_or_contradictory_receipts(self):
        job = {"1": {}}
        valid = {"sequence": 1, "needs": [], "status": "completed", "elapsed_ms": 2}
        for rows in ([], [valid, valid], [{**valid, "needs": [2]}],
                     [{**valid, "elapsed_ms": -1}], [{**valid, "elapsed_ms": None}],
                     [{**valid, "status": "not_run"}], [{**valid, "status": []}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                pipeline_xray(job, receipt_run={"run_id": "a" * 32, "declared_steps": rows})
        with self.assertRaisesRegex(ValueError, "contradicts"):
            pipeline_xray({"1": {"status": "completed", "observed_duration_s": 3}},
                          receipt_run={"run_id": "a" * 32, "declared_steps": [valid]})

    def test_very_small_positive_slack_is_not_zero(self):
        report = pipeline_xray({"a": {"duration_s": 1e-10}, "b": {"duration_s": 2e-10}})
        self.assertEqual(report["critical_jobs"], ["b"])
        self.assertEqual(report["slack_s"]["a"], 1e-10)

    def test_large_integer_slack_survives_adapter(self):
        report = pipeline_xray({"a": {"duration_s": 10**16},
                                "b": {"duration_s": 10**16 + 1}})
        self.assertEqual(report["critical_jobs"], ["b"])
        self.assertEqual(report["slack_s"], {"a": 1.0, "b": 0.0})

    def test_return_contract_and_canonical_order(self):
        jobs = {"z": {"duration_s": 0}, "a": {"needs": ["z"], "duration_s": 1},
                "b": {"duration_s": 0}}
        report = pipeline_xray(jobs)
        self.assertEqual(list(report["earliest_start_s"]), ["z", "b", "a"])
        self.assertEqual(list(report["observations"]), ["z", "b", "a"])
        self.assertEqual(report["critical_edges"], [["z", "a"]])
        self.assertEqual(set(report), {
            "total_duration_s", "missing_duration_jobs", "earliest_start_s",
            "earliest_finish_s", "critical_jobs", "shadowed_jobs", "critical_edges",
            "critical_path_count", "slack_s", "observed_run_id", "observed_wall_time_s",
            "observations", "unexecuted_jobs"})
        self.assertEqual(json.loads(json.dumps(report)), report)
        self.assertEqual(json.dumps(report), json.dumps(pipeline_xray(dict(reversed(list(jobs.items()))))))


class PipelineXrayProviderTests(unittest.TestCase):
    def test_explicit_provider_receives_model_only_and_is_used_once(self):
        graph = Mock()
        factory = Mock(return_value=graph)
        model = {"total_duration": 2.0, "missing_duration_nodes": [],
                 "earliest_start": {"a": 0.0, "b": 0.0},
                 "earliest_finish": {"a": 0.0, "b": 2.0},
                 "slack": {"a": 0.0, "b": 0.0}, "critical_nodes": ["a", "b"],
                 "shadowed_nodes": [], "critical_edges": [("a", "b")],
                 "critical_path_count": 1}
        provider = Mock(return_value=model)
        jobs = {"b": {"needs": ["a", "a"], "duration_s": 2, "status": "completed",
                      "observed_duration_s": 9, "cpu_s": 1, "runner": "ubuntu-slim"},
                "a": {"duration_s": 0}}
        report = _pipeline_xray(jobs, graph_factory=factory, critical_path=provider)
        factory.assert_called_once_with()
        self.assertEqual(graph.method_calls, [call.add("a", "Job"), call.add("b", "Job"),
                                             call.link("b", "depends", "a")])
        provider.assert_called_once_with(graph, durations={"a": 0, "b": 2},
                                         predicates=["depends"], direction="in")
        self.assertEqual(report["total_duration_s"], model["total_duration"])
        self.assertEqual(report["critical_edges"], [["a", "b"]])
        self.assertEqual(report["observations"]["b"]["observed_duration_s"], 9)
        self.assertEqual(report["observations"]["b"]["energy_time_basis"], "cpu")
        self.assertEqual(model["critical_edges"], [("a", "b")])
        with self.assertRaisesRegex(ValueError, "non-empty"):
            _pipeline_xray({}, graph_factory=factory, critical_path=provider)
        factory.assert_called_once_with()
        self.assertEqual(provider.call_count, 1)


@unittest.skipUnless(os.environ.get("RFP_ONTO_SOURCE"), "real ONTO is exercised by the RFP CI lane")
class XrayEnergy(unittest.TestCase):
    def test_rows_carry_estimate_and_basis(self):
        report = pipeline_xray({
            "cpu": {"status": "completed", "observed_duration_s": 10, "cpu_s": 1.5, "runner": "ubuntu-latest"},
            "wall": {"status": "failed", "started_s": 2, "finished_s": 4.5, "runner": "ubuntu-slim"},
            "unpriced": {"status": "completed", "observed_duration_s": 3},
            "untimed": {"status": "blocked", "runner": "ubuntu-latest"},
        })
        rows = report["observations"]
        self.assertEqual((rows["cpu"]["estimated_joules"], rows["cpu"]["energy_time_basis"]), (1.5 * 4.26, "cpu"))
        self.assertEqual((rows["wall"]["estimated_joules"], rows["wall"]["energy_time_basis"]), (2.5 * 4.26, "wall"))
        self.assertEqual((rows["cpu"]["vcpus"], rows["cpu"]["vcpus_source"]), (4, "table"))
        self.assertEqual((rows["wall"]["vcpus"], rows["wall"]["vcpus_source"]), (1, "table"))
        for name in ("unpriced", "untimed"):
            self.assertEqual((rows[name]["estimated_joules"], rows[name]["energy_time_basis"]), (None, None))
            self.assertEqual((rows[name]["vcpus"], rows[name]["vcpus_source"]), (None, None))

    def test_refuses_unknown_runner_and_nonterminal_cpu_time(self):
        with self.assertRaisesRegex(ValueError, "unknown runner label"):
            pipeline_xray({"a": {"runner": "self-hosted"}})
        with self.assertRaisesRegex(ValueError, "nonterminal job has terminal timing evidence"):
            pipeline_xray({"a": {"status": "blocked", "cpu_s": 1}})
        with self.assertRaisesRegex(ValueError, "cpu_s must be finite"):
            pipeline_xray({"a": {"status": "completed", "cpu_s": -1}})


if __name__ == "__main__":
    unittest.main()
