"""Regression checks for NagoyAction's declarative CI inspection."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import nagoyaction as na


PRODUCER = "${{ contains(needs.*.result, 'failure') }}"
GATE = "${{ !cancelled() && (needs.changes.outputs.product_changed == 'true' || contains(needs.*.result, 'failure')) }}"


def workflow():
    return {"jobs": {
        "changes": {"uses": "./.github/workflows/changes.yml"},
        "vendor": {"needs": "changes", "steps": [{"run": "python -S vendor_sync.py check"}]},
        "test": {"needs": "vendor", "steps": [
            {"run": "uv run --locked pytest --junitxml=report.xml"},
            {"uses": "actions/upload-artifact@" + "a" * 40,
             "with": {"name": "junit-test", "path": "report.xml"}},
        ]},
        "failure-identity": {"needs": ["changes", "vendor", "test"],
            "if": GATE, "uses": na._RFP_COLLECTOR + "main",
            "permissions": {"contents": "read", "actions": "read"},
            "with": {"producer-failed": PRODUCER,
                     "expected-reports": '["junit-test/report.xml"]'}},
    }}


def codes(doc):
    return {row["code"] for row in na.rfp_workflow_findings(doc, ".github/workflows/ci.yml")}


class RfpContract(unittest.TestCase):
    def test_direct_canonical_invocations(self):
        self.assertEqual(codes(workflow()), set())
        for command in (
            "python -S nagoyaction.py run pipeline.toml --offline",
            "olnm actionlint --strict",
            "uv run --locked pytest -q -c pyproject.toml",
            "python -S tool.py --value 'a;b'",
            "python -S tool.py \\\n  --input input.json",
            "# platform setup\nset -euo pipefail\npython -S tool.py",
            "python -S tool.py --value '${{ inputs.value }}'",
        ):
            with self.subTest(command=command):
                self.assertFalse(na._rfp_inline_run(command))

    def test_inline_implementations_are_not_declarations(self):
        for command in (
            "python - <<'PY'\nprint(1)\nPY",
            "if true; then python tool.py; fi",
            "for x in a b; do echo $x; done",
            "python -S -c 'print(1)'",
            "uv run python -c 'print(1)'",
            "node --eval='console.log(1)'",
            "bash -c 'echo foo'",
            "curl a | tar xf -",
            "echo a && echo b",
            "echo $(git rev-parse HEAD)",
            "A=1 python tool.py",
            "python tool.py\npython other.py",
        ):
            with self.subTest(command=command):
                self.assertTrue(na._rfp_inline_run(command))

    def test_missing_producer_and_failure_gate(self):
        doc = workflow()
        collector = doc["jobs"]["failure-identity"]
        del collector["with"]["producer-failed"]
        collector["if"] = "${{ !cancelled() && needs.changes.outputs.product_changed == 'true' }}"
        collector["needs"] = ["test"]
        collector["permissions"]["actions"] = "write"
        self.assertEqual(codes(doc), {"producer-failed", "failure-gate", "producer-needs", "collector-permissions"})

    def test_local_reusable_collector_is_not_a_policy_bypass(self):
        doc = workflow()
        collector = doc["jobs"]["failure-identity"]
        collector["uses"] = "./.github/workflows/reusable-junit-identity.yml"
        self.assertEqual(codes(doc), set())
        del collector["with"]["producer-failed"]
        collector["needs"] = ["test"]
        collector["permissions"]["actions"] = "write"
        collector["if"] = "${{ !cancelled() && needs.changes.outputs.product_changed == 'true' }}"
        self.assertEqual(codes(doc), {"producer-failed", "failure-gate", "producer-needs", "collector-permissions"})

    def test_failure_only_gate_with_exact_producer_condition(self):
        for uses in (na._RFP_COLLECTOR + "main", "./.github/workflows/reusable-junit-identity.yml"):
            for gate in (
                "${{ !cancelled() && contains(needs.*.result, 'failure') }}",
                "${{ !cancelled() && (contains(needs.*.result, 'failure')) }}",
            ):
                with self.subTest(uses=uses, gate=gate):
                    doc = workflow()
                    collector = doc["jobs"]["failure-identity"]
                    collector.update(uses=uses, **{"if": gate})
                    self.assertEqual(codes(doc), set())
                    collector["if"] = gate.replace("contains", "!contains")
                    self.assertIn("failure-gate", codes(doc))
        for gate in (
            "${{ contains(needs.*.result, 'failure') }}",
            "${{ !cancelled() && contains(needs.*.result, 'success') }}",
            "${{ !cancelled() && contains(needs.*.result, 'failure') && false }}",
        ):
            self.assertFalse(na._rfp_gate(gate))

    def test_suppression_and_static_artifact_producer(self):
        doc = workflow()
        collector = doc["jobs"]["failure-identity"]
        collector["if"] = "${{ !cancelled() && (true || (false || contains(needs.*.result, 'failure'))) }}"
        collector["needs"] = ["changes", "vendor"]
        self.assertEqual(codes(doc), {"failure-gate", "producer-needs"})
        collector["if"] = "${{ !cancelled() }}"
        collector["needs"].append("test")
        self.assertEqual(codes(doc), set())

    def test_wrong_primary_name_and_unavailable_loader_are_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf = root / ".github/workflows"
            wf.mkdir(parents=True)
            path = wf / "python-tests.yml"
            path.write_text("test fixture", encoding="utf-8")
            findings = na.rfp_workflow_check(root, load_yaml=lambda _: workflow())
            self.assertEqual([x["code"] for x in findings], ["primary-ci-name"])
            def unavailable(_):
                raise RuntimeError("backend unavailable")
            self.assertEqual(na.rfp_workflow_check(root, load_yaml=unavailable)[0]["code"], "unverified")

    def test_real_xprobe_cli(self):
        # The dedicated CI lane supplies xprobe and its existing locked Node
        # readers; the usual stdlib/self-test run does not install extra tools.
        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real xprobe backend is exercised by the RFP CI lane")
        root_script = Path(na.__file__).resolve()
        with tempfile.TemporaryDirectory() as tmp:
            wf = Path(tmp) / ".github/workflows"
            wf.mkdir(parents=True)
            path = wf / "ci.yml"
            # JSON is valid YAML, but the negative cases below use native YAML.
            path.write_text(json.dumps(workflow()), encoding="utf-8")
            cmd = [sys.executable, "-S", str(root_script), "actionlint", "--rfp",
                   "--root", tmp, "--xprobe-source", str(Path(source).resolve())]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(json.loads(result.stdout)["ok"])
            local = workflow()
            local["jobs"]["failure-identity"]["uses"] = "./.github/workflows/reusable-junit-identity.yml"
            local["jobs"]["failure-identity"]["if"] = "${{ !cancelled() && contains(needs.*.result, 'failure') }}"
            path.write_text(json.dumps(local), encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            del local["jobs"]["failure-identity"]["with"]["producer-failed"]
            path.write_text(json.dumps(local), encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("producer-failed", {row["code"] for row in json.loads(result.stdout)["findings"]})
            path.write_text("name: CI\non: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: |\n          python -c 'print(1)'\n          echo done\n", encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"][0]["code"], "imperative-run")
            path.write_text("jobs: [\n", encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"][0]["code"], "unverified")


if __name__ == "__main__":
    unittest.main()
