"""Use real acquisition output and real local queue history."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from queryu import acquire_required
from queryulib.task_queue import TaskQueue
from queryulib.diagram_records import acquisition_diagram_data, queue_history_diagram_data


class DiagramRecordsTests(unittest.TestCase):
    def test_real_acquisition_with_budget_and_unavailable(self):
        calls = []
        def fetch(key):
            calls.append(key)
            return {"state": "unavailable", "reason": "unknown", "source": "private"}
        report = acquire_required(lambda _: ["a", "b", "c"], fetch, max_requests=1,
                                  observations={"a": {"state": "observed", "value": "secret",
                                                       "source": "private"}})
        original = copy.deepcopy(report)
        data = acquisition_diagram_data(report)
        self.assertEqual(calls, ["b"])
        self.assertEqual(report, original)
        self.assertEqual(data["nodes"][-1]["note"], "budget")
        cards = {n["label"]: n for n in data["nodes"]}
        self.assertIn("unavailable", cards["b"]["note"])
        self.assertIn("unattempted", cards["c"]["note"])
        self.assertIn("引継ぎ観測", cards["a"]["note"])
        self.assertNotIn("secret", json.dumps(data))
        self.assertNotIn("private", json.dumps(data))
        self.assertEqual(data["edges"][0]["label"], "取得順")

    def test_queue_history_is_observed_not_inferred(self):
        with tempfile.TemporaryDirectory() as temp:
            queue = TaskQueue(Path(temp) / "queue.db", clock=lambda: 1)
            queue.enqueue("task", {"private_payload": "secret"})
            claim = queue.claim("private_worker")[0]
            queue.finish("task", claim["token"], state="failed", result={"secret": 1})
            queue.retry("task", expected_attempt=1)
            claim = queue.claim("private_worker")[0]
            queue.finish("task", claim["token"], state="succeeded", result={"secret": 2})
            status, history = queue.status("task"), queue.history("task")
            data = queue_history_diagram_data(status, history)
            self.assertEqual([n["note"] for n in data["nodes"][1:]], ["failed", "succeeded"])
            self.assertEqual(queue.status("task"), status)
            self.assertEqual(queue.history("task"), history)
            text = json.dumps(data)
            for secret in ("private_payload", "private_worker", "secret", claim["token"]):
                self.assertNotIn(secret, text)
            limited = queue_history_diagram_data(status, history[:1])
            self.assertEqual(len(limited["nodes"]), 2)
            with self.assertRaises(ValueError):
                queue_history_diagram_data(status, list(reversed(history)))


    def test_fact_identity_survives_reordering(self):
        def snapshot(keys):
            result = acquire_required(lambda _: keys, lambda _: {"state": "observed", "value": 1, "source": "fixture"},
                                      max_requests=len(keys))
            return acquisition_diagram_data(result)

        before, after = snapshot(["一", "二", "三"]), snapshot(["三", "二", "一"])
        ids = {node["label"]: node["id"] for node in before["nodes"]}
        self.assertEqual(ids, {node["label"]: node["id"] for node in after["nodes"]})
        order = [(edge["source"], edge["target"]) for edge in after["edges"]
                 if edge["label"] == "取得順"]
        self.assertEqual(order, [("scope", ids["三"]), (ids["三"], ids["二"]), (ids["二"], ids["一"])])
