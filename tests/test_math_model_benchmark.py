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
                    context, receipt, answer = benchmark.math_context(case, tension)
                    self.assertIsNone(answer)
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
        calls, histories, help_calls = [], [], []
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
            if "response_format" in payload:
                self.assertEqual(payload["seed"], 2048)
                self.assertEqual(payload["response_format"], benchmark.HELP_RESPONSE)
                goal = payload["messages"][-1]["content"]
                fixture = next(c for c in benchmark.help_cases() if goal.startswith("Goal: " + c[1]))
                proposal = {"command": fixture[2], "options": fixture[3]}
                help_calls.append(payload)
                return {"tokens": len(json.dumps(payload["messages"])), "choices": [
                    {"message": {"content": json.dumps(proposal)}, "finish_reason": "stop"}]}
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
        self.assertEqual(len(help_calls), 15)
        selection = report["help_selection"]
        self.assertEqual(len(selection["samples"]), 15)
        self.assertEqual(len(selection["summaries"]), 3)
        for summary in selection["summaries"]:
            self.assertEqual(summary["selection_exact"], 5)
            self.assertEqual(summary["model_calls"], 5)
            self.assertEqual([c["actual_math_calls"] for c in summary["checks"]], [0, 0, 4, 4, 4])
            self.assertEqual([c["declared"] for c in summary["checks"]], [0, 0, 4, 4, 4])
            self.assertTrue(all(c["model_calls"] == 0 for c in summary["checks"]))
        self.assertTrue(all(r["executed_commands"] == 0 for r in selection["samples"]))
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

    def test_answer_evidence_distinguishes_format_value_and_missing_content(self):
        for content, finish, exact, expected, kind in [
            ("FALSE", "stop", True, "FALSE", "exact"),
            ("Answer: **FALSE**.", "stop", False, "FALSE", "format_only"),
            ("0.750", "stop", False, "0.75", "format_only"),
            ("TRUE", "stop", False, "FALSE", "wrong_value"),
            ("17", "stop", False, "16", "wrong_value"),
            ("It could be 16 or 17.", "stop", False, "16", "unclassified"),
            ("", "length", False, "16", "length_limit"),
            (None, "stop", False, "16", "no_final_answer"),
        ]:
            with self.subTest(kind=kind, content=content):
                response = {"choices": [{"message": {"content": content,
                            "reasoning_content": "16"}, "finish_reason": finish}]}
                result = benchmark.answer_evidence(response, expected, exact)
                self.assertEqual(result["answer_assessment"], kind)
                self.assertEqual(result["final_answer_preview"], content or "")
                self.assertEqual(result["finish_reason"], finish)

    def test_direct_projection_is_typed_and_uses_no_oracle(self):
        for case in benchmark.cases():
            with self.subTest(case=case["id"]):
                context, low, answer = benchmark.math_context(case, 0, direct=True)
                self.assertIsNone(context)
                self.assertIsNone(answer)
                self.assertEqual(low["cost"]["actual_calls"], 0)
                expected = case["expected"]
                case["expected"] = "WRONG ORACLE"
                context, receipt, answer = benchmark.math_context(case, 100, direct=True)
                self.assertIsNone(context)
                self.assertEqual(answer, expected)
                self.assertTrue(receipt["spell_verified"])
                self.assertEqual(receipt["cost"]["actual_calls"], 1)

    def test_selected_provider_failure_stops_before_model_evidence(self):
        from unittest.mock import patch
        case = benchmark.cases()[0]
        with patch.object(benchmark.math_buff, "_load", side_effect=ImportError("missing provider")):
            with self.assertRaisesRegex(ValueError, "did not execute"):
                benchmark.math_context(case, 5)

    def test_help_selection_rejects_malformed_unknown_and_wrong_surface(self):
        surfaces = benchmark.help_surfaces()
        def response(content, finish="stop", calls=None):
            return {"choices": [{"message": {"content": content, "tool_calls": calls},
                                 "finish_reason": finish}]}
        for raw, finish, status in (
            ('{"command":"show","options":["--json"]}', "length", "length_limit"),
            (None, "stop", "no_final_answer"),
            ("Here is JSON", "stop", "invalid_json"),
            ('{"command":"show","command":"run","options":["--json"]}', "stop", "invalid_json"),
            ('{"command":"show","options":["--json","--json"]}', "stop", "invalid_shape"),
            ('{"command":"shell","options":["--json"]}', "stop", "invalid_shape"),
            ('{"command":"show","options":["--json;evil"]}', "stop", "invalid_shape"),
            ('{"command":"none","options":["--json"]}', "stop", "invalid_shape"),
            ('{"command":"run","options":[]}', "stop", "invalid_shape"),
        ):
            with self.subTest(status=status, raw=raw):
                proposal, got = benchmark.help_proposal(response(raw, finish))
                self.assertEqual(got, status)
                self.assertIsNone(proposal)
                verification = benchmark.verify_help_proposal(proposal, surfaces)
                self.assertIsNone(verification["request"])
                self.assertTrue(all(c["actual_math_calls"] == 0 for c in verification["checks"]))
        proposal, status = benchmark.help_proposal(response('{"command":"show","options":["--only"]}'))
        self.assertEqual(status, "proposal")
        result = benchmark.verify_help_proposal(proposal, surfaces)
        self.assertEqual(result["request"]["arguments"]["condition"]["value"], ["--only"])
        self.assertEqual([c["status"] for c in result["checks"]],
                         ["blocked_tension", "blocked_tension", "not_declared", "not_declared", "not_declared"])
        chosen, status = benchmark.help_proposal(response('{"command":"run","options":["--only"]}'))
        self.assertEqual(status, "proposal")
        self.assertEqual([c["status"] for c in benchmark.verify_help_proposal(chosen, surfaces)["checks"]],
                         ["blocked_tension", "blocked_tension", "declared", "declared", "declared"])
        self.assertEqual(benchmark.help_proposal(response('{}', calls=[{"function": {}}]))[1],
                         "unsolicited_tool_call")

    def test_help_selection_never_confuses_declared_options_with_goal_quality(self):
        # Fake output is deliberately declared but semantically wrong for most goals.
        calls = []
        def post(path, payload):
            calls.append(payload)
            return {"choices": [{"message": {"content": '{"command":"run","options":["--offline"]}'},
                                 "finish_reason": "stop"}]}
        report = benchmark.run_help_selection(post, lambda *args: {"prompt_tokens": 10, "completion_tokens": 5},
                                             lambda *args, **kwargs: {"estimated": True},
                                             context_window=8192, repeats=1)
        self.assertEqual(len(calls), 15)
        for summary in report["summaries"]:
            self.assertEqual(summary["selection_exact"], 0)
            self.assertEqual(summary["checks"][2]["declared"], 5)
            self.assertEqual(summary["checks"][2]["declared_but_wrong_goal"], 5)
        raw = [p for p in calls if "Captured help data:" in p["messages"][-1]["content"]]
        names = [p for p in calls if "Observed declaration names" in p["messages"][-1]["content"]]
        baseline = [p for p in calls if p not in raw + names]
        self.assertEqual((len(raw), len(names), len(baseline)), (5, 5, 5))
        self.assertTrue(all("--retry-ledger" not in p["messages"][-1]["content"] for p in baseline))
        self.assertTrue(all("--retry-ledger" in p["messages"][-1]["content"] for p in raw + names))
        self.assertTrue(all(p["response_format"] == benchmark.HELP_RESPONSE for p in calls))

    def test_model_scope_preserves_full_suite_and_limits_math_only_changes(self):
        from scripts.model_integration import selected_models
        self.assertEqual(selected_models(False, False), [])
        self.assertEqual(selected_models(False, True), ["gguf"])
        self.assertEqual(len(selected_models(True, False)), 4)
        self.assertEqual(selected_models(True, True), selected_models(True, False))


if __name__ == "__main__":
    unittest.main()
