"""Use actual show/run outputs; no execution is initiated by projection."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from nagoyaction import show, run, pipeline_diagram_data


class DiagramRecordsTests(unittest.TestCase):
    def test_declaration_and_partial_receipts(self):
        p = {"name": "demo", "_root": Path("."),
             "step": [{"name": "get", "run": ["private", "argument"], "network": True},
                      {"name": "verify", "run": ["verify"]},
                      {"name": "publish", "run": ["publish"]}]}
        plan = json.loads(show(p, json_output=True))
        self.assertIn("宣言のみ", pipeline_diagram_data(plan)["nodes"][0]["note"])
        records = []
        seen = []
        def runner(argv, **kwargs):
            seen.append(argv)
            return SimpleNamespace(returncode=7)
        self.assertEqual(run(p, offline=True, quiet=True, runner=runner, records=records), 7)
        original = copy.deepcopy((plan, records))
        data = pipeline_diagram_data(plan, records=records)
        self.assertEqual((plan, records), original)
        self.assertEqual(seen, [["verify"]])
        self.assertIn("skipped: offline", data["nodes"][0]["note"])
        self.assertEqual(data["nodes"][1]["tone"], "danger")
        self.assertIn("実行証跡なし", data["nodes"][2]["note"])
        self.assertNotIn("private", json.dumps(data))
        first, second, third = (n["id"] for n in data["nodes"])
        self.assertEqual(data["edges"], [
            {"source": first, "target": second, "label": "宣言順"},
            {"source": second, "target": third, "label": "宣言順"}])
        wrong = copy.deepcopy(records)
        wrong[1]["argv"] = ["other"]
        with self.assertRaises(ValueError):
            pipeline_diagram_data(plan, records=wrong)
        with self.assertRaises(ValueError):
            pipeline_diagram_data(plan, records=list(reversed(records)))
        for receipt in ({**records[0], "pipeline": "other"},
                        {**records[0], "reason": "unknown"},
                        {**records[0], "restored": True},
                        {**records[1], "restored": True}):
            with self.subTest(receipt=receipt), self.assertRaises(ValueError):
                pipeline_diagram_data(plan, records=[receipt])

    def test_unnamed_plan_and_dry_run(self):
        p = {"_root": Path("."), "step": [{"name": "x", "run": ["x"]}]}
        plan = json.loads(show(p, json_output=True))
        records = []
        self.assertEqual(run(p, dry_run=True, quiet=True, records=records), 0)
        self.assertEqual(plan["name"], "")
        self.assertIsNone(records[0]["pipeline"])
        self.assertIn("skipped: dry-run", pipeline_diagram_data(plan, records=records)["nodes"][0]["note"])
        missing = {k: v for k, v in records[0].items() if k != "pipeline"}
        with self.assertRaises(ValueError):
            pipeline_diagram_data(plan, records=[missing])


    def test_step_identity_survives_insertion(self):
        def snapshot(names):
            p = {"name": "demo", "_root": Path("."),
                 "step": [{"name": name, "run": ["echo"]} for name in names]}
            return pipeline_diagram_data(json.loads(show(p, json_output=True)))

        before, after = snapshot(["取得", "検証"]), snapshot(["取得", "準備", "検証"])
        old = {node["label"]: node["id"] for node in before["nodes"]}
        new = {node["label"]: node["id"] for node in after["nodes"]}
        self.assertEqual(old, {name: new[name] for name in old})
        self.assertEqual(len(set(new.values()) - set(old.values())), 1)
        self.assertEqual(after["rows"], [[new[name]] for name in ("取得", "準備", "検証")])
