"""Use actual show/run outputs; no execution is initiated by projection."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from nagoyaction import show, run
from nagoyalib.diagram_records import pipeline_diagram_data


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
        self.assertEqual(data["edges"], [
            {"source": "step-1", "target": "step-2", "label": "宣言順"},
            {"source": "step-2", "target": "step-3", "label": "宣言順"}])
        wrong = copy.deepcopy(records)
        wrong[1]["argv"] = ["other"]
        with self.assertRaises(ValueError):
            pipeline_diagram_data(plan, records=wrong)
        with self.assertRaises(ValueError):
            pipeline_diagram_data(plan, records=list(reversed(records)))

    def test_unnamed_plan_and_dry_run(self):
        p = {"_root": Path("."), "step": [{"name": "x", "run": ["x"]}]}
        plan = json.loads(show(p, json_output=True))
        records = []
        self.assertEqual(run(p, dry_run=True, quiet=True, records=records), 0)
        self.assertEqual(plan["name"], "")
        self.assertIsNone(records[0]["pipeline"])
        self.assertIn("skipped: dry-run", pipeline_diagram_data(plan, records=records)["nodes"][0]["note"])
