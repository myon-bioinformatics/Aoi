"""Test the factorial matrix without a model download; actual math providers are exercised."""
import json, unittest

import aoi
from scripts import math_model_benchmark as benchmark


class MathModelMatrixTest(unittest.TestCase):
    def test_real_provider_thresholds_and_observation_values(self):
        expected = {"scalar": False, "proportion": 0.75, "variance": 16,
                    "cover": 2, "missing": None}
        for case in benchmark.cases():
            for tension in benchmark.math_buff.LEVELS:
                with self.subTest(case=case["id"], tension=tension):
                    context, receipt = benchmark.math_context(case, tension)
                    row = receipt["row"]
                    active = tension >= case["threshold"]
                    self.assertEqual(receipt["cost"]["actual_calls"], int(active))
                    if not active:
                        self.assertIsNone(context)
                        self.assertIsNone(receipt["spell_verified"])
                        self.assertEqual(row["status"], "blocked_tension")
                        continue
                    self.assertTrue(receipt["spell_verified"])
                    self.assertEqual(json.loads(context)["value"], row["value"])
                    self.assertNotIn("expected", json.loads(context))
                    value = row["value"]
                    if case["id"] == "proportion":
                        value = value["rate"]
                    if case["id"] == "cover":
                        self.assertTrue(value["complete"])
                        value = value["size"]
                    self.assertEqual(value, expected[case["id"]])
                    self.assertRegex(row["source"]["module_file_sha256"], r"^[0-9a-f]{64}$")

    def test_complete_matrix_carries_only_verified_context(self):
        calls, histories = [], []
        def history(case):
            histories.append(case['id'])
            return [{"role": "system", "content": "system"},
                    {"role": "assistant", "content": "archived"},
                    {"role": "user", "content": case["prompt"]}]
        def plan(case):
            messages = history(case)
            return messages, messages if case["prior_user"] else [messages[0], messages[-1]], not case["prior_user"]
        def post(path, payload):
            self.assertEqual(path, "/v1/chat/completions")
            self.assertFalse(payload["cache_prompt"])
            self.assertEqual(payload["seed"], 1024)
            calls.append(payload)
            return {"tokens": len(json.dumps(payload["messages"]))}
        def score(answer, expected, latency, window):
            return dict(prompt_tokens=answer["tokens"], completion_tokens=1,
                        quality_exact=False)
        report = benchmark.run_matrix(post, history, plan, score,
                                      lambda *args, **kwargs: {"estimated": True},
                                      context_window=8192, repeats=1)
        self.assertEqual(len(calls), 111)
        self.assertEqual(len(histories), len(calls))  # bypass never even constructs a chat
        self.assertEqual(len(report["summaries"]), 25)
        self.assertEqual(len(report["samples"]), 125)
        model_rows = [r for r in report['samples'] if r['model_calls']]
        for row, call in zip(model_rows, calls, strict=True):
            expected_context = row["mode"] in ("math_buff", "combined") and row["tension"] >= row["required_tension"]
            self.assertEqual("Verified calculator observation" in call["messages"][0]["content"], expected_context)
            self.assertEqual(call["messages"][-1]["content"],
                             next(c["prompt"] for c in benchmark.cases() if c["id"] == row["case_id"]))
            if row["case_id"] == "missing":
                self.assertFalse(row["compacted"])
        for row in report['samples']:
            if not row['model_calls']:
                self.assertEqual(row['mode'], 'combined_direct')
                self.assertGreaterEqual(row['tension'], row['required_tension'])
                self.assertIsNone(row['prompt_sha256'])
                self.assertIsNone(row['compacted'])
                self.assertEqual((row['prompt_tokens'], row['completion_tokens'], row['model_ns']), (0, 0, 0))
                self.assertTrue(row['quality_exact'])
        direct_counts = dict(zip(benchmark.math_buff.LEVELS, (0, 2, 3, 4, 5), strict=True))
        for summary in report["summaries"]:
            self.assertEqual(summary["samples"], 5)
            self.assertIsNone(summary["measured_joules"])
            direct = direct_counts[summary['tension']] if summary['mode'] == 'combined_direct' else 0
            self.assertEqual(summary['quality_exact'], direct)
            self.assertEqual(summary['direct_samples'], direct)
            self.assertEqual(summary['model_calls'], 5-direct)

    def test_direct_projection_is_typed_and_uses_no_oracle(self):
        from copy import deepcopy
        for case in benchmark.cases():
            with self.subTest(case=case["id"]):
                _, low = benchmark.math_context(case, 0)
                self.assertIsNone(benchmark.direct_answer(case["request"], case["presentation"], low))
                _, receipt = benchmark.math_context(case, 100)
                expected = case["expected"]
                case["expected"] = "WRONG ORACLE"
                self.assertEqual(benchmark.direct_answer(case["request"], case["presentation"], receipt), expected)
                # A wrong scope, an unverified spell, or a failed provider must never yield a direct answer.
                for mutate in ("scope", "spell", "status"):
                    altered = deepcopy(receipt)
                    if mutate == "scope":
                        altered["row"]["scope"] = "other"
                    elif mutate == "spell":
                        altered["spell_verified"] = False
                    else:
                        altered["row"]["status"] = "unavailable"
                    with self.assertRaises(ValueError):
                        benchmark.direct_answer(case["request"], case["presentation"], altered)
                if case["id"] == "cover":
                    altered = deepcopy(receipt)
                    altered["row"]["value"]["method"] = "greedy"
                    with self.assertRaises(ValueError):
                        benchmark.direct_answer(case["request"], case["presentation"], altered)
                if case["id"] == "missing":
                    with self.assertRaises(ValueError):
                        benchmark.direct_answer(case["request"], "boolean", receipt)

    def test_selected_provider_failure_stops_before_model_evidence(self):
        from unittest.mock import patch
        case = benchmark.cases()[0]
        with patch.object(benchmark.math_buff, "_load", side_effect=ImportError("missing provider")):
            with self.assertRaisesRegex(ValueError, "did not execute"):
                benchmark.math_context(case, 5)

    def test_model_scope_preserves_full_suite_and_limits_math_only_changes(self):
        from scripts.model_integration import selected_models
        self.assertEqual(selected_models(False, False), [])
        self.assertEqual(selected_models(False, True), ["gguf"])
        self.assertEqual(len(selected_models(True, False)), 4)
        self.assertEqual(selected_models(True, True), selected_models(True, False))


if __name__ == "__main__":
    unittest.main()
