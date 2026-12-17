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

    def test_reusable_executable_inputs_are_not_an_rfp_bypass(self):
        for filename, key in (("reusable-follow-main.yml", "check"),
                              ("reusable-follow-main.yml", "after"),
                              ("reusable-pages-static.yml", "build"),
                              ("reusable-stdlib-runtime.yml", "commands")):
            for uses in ("./.github/workflows/" + filename,
                         "myon-bioinformatics/myon-bioinformatics/.github/workflows/" + filename + "@main",
                         "myon-bioinformatics/myon-bioinformatics/.github/workflows/" + filename + "@" + "a" * 40):
                with self.subTest(uses=uses, key=key):
                    doc = workflow()
                    job = {"uses": uses, "with": {key: "python -S tool.py --input file.json"}}
                    doc["jobs"]["shared"] = job
                    self.assertEqual(codes(doc), set())
                    for bad in ("python -c 'print(1)'", "for x in a b; do echo $x; done",
                                "curl a | tar xf -"):
                        job["with"][key] = bad
                        findings = na.rfp_workflow_findings(doc, "ci.yml")
                        self.assertEqual([(x["code"], x["location"]) for x in findings],
                                         [("imperative-input", "shared.with." + key)])
                    job["with"][key] = "${{ inputs.command }}"
                    self.assertEqual(codes(doc), {"unverified"})
                    job["with"][key] = ""
                    self.assertEqual(codes(doc), set())

    def test_stdlib_runtime_command_sequence_and_data_inputs(self):
        doc = workflow()
        doc["jobs"]["runtime"] = {
            "uses": "./.github/workflows/reusable-stdlib-runtime.yml",
            "with": {"commands": "python -S one.py\npython -S two.py",
                     "python-versions": '["3.12","3.15"]'},
        }
        self.assertEqual(codes(doc), set())
        doc["jobs"]["runtime"]["with"]["commands"] += "\npython -c 'print(1)'"
        self.assertEqual(codes(doc), {"imperative-input"})
        doc["jobs"]["runtime"]["with"]["commands"] = "python -S one.py\n${{ inputs.command }}"
        self.assertEqual(codes(doc), {"imperative-input"})
        # A coincidentally named data input on a different workflow is not shell.
        doc["jobs"]["runtime"]["uses"] = "example/other/.github/workflows/reusable-stdlib-runtime.yml@main"
        self.assertEqual(codes(doc), set())

    def test_github_script_is_embedded_implementation(self):
        doc = workflow()
        doc["jobs"]["test"]["steps"].append({
            "uses": "actions/github-script@" + "a" * 40,
            "with": {"script": "await github.rest.repos.get(context.repo)"},
        })
        findings = na.rfp_workflow_findings(doc, "ci.yml")
        self.assertEqual([(x["code"], x["location"]) for x in findings],
                         [("imperative-input", "test.steps[3].with.script")])

    def test_parallel_steps_preserve_declarative_policy_and_locations(self):
        doc = workflow()
        doc["jobs"]["test"]["steps"] = [{"parallel": [
            {"run": "python -S first.py"},
            {"uses": "actions/checkout@" + "a" * 40,
             "with": {"path": "second"}},
        ]}]
        self.assertEqual(codes(doc), set())
        doc["jobs"]["test"]["steps"][0]["parallel"] = [
            {"run": "python -c 'print(1)'"},
            {"uses": "actions/github-script@" + "a" * 40,
             "with": {"script": "await github.rest.repos.get(context.repo)"}},
        ]
        findings = na.rfp_workflow_findings(doc, "ci.yml")
        self.assertEqual([(x["code"], x["location"]) for x in findings], [
            ("imperative-run", "test.steps[1].parallel[1]"),
            ("imperative-input", "test.steps[1].parallel[2].with.script"),
        ])

    def test_parallel_artifact_producer_cannot_escape_collector_needs(self):
        doc = workflow()
        # The producer appears after the collector in this mapping; discovery
        # must not depend on declaration order or the collector's ancestors.
        doc["jobs"]["reports"] = {"steps": [{"parallel": [
            {"uses": "actions/upload-artifact@" + "a" * 40,
             "with": {"name": "parallel-report", "path": "report.xml"}},
        ]}]}
        collector = doc["jobs"]["failure-identity"]
        collector["with"]["expected-reports"] = '["parallel-report/report.xml"]'
        findings = na.rfp_workflow_findings(doc, "ci.yml")
        self.assertEqual([(x["code"], x["location"], x["detail"]) for x in findings], [
            ("producer-needs", "failure-identity", "include upstream producer reports"),
        ])
        collector["needs"].append("reports")
        self.assertEqual(codes(doc), set())

    def test_malformed_parallel_steps_remain_unverified(self):
        cycle = [{"parallel": None}]
        cycle[0]["parallel"] = cycle
        for value, location in (
            ({"run": "python -S tool.py"}, "test.steps[1].parallel"),
            (None, "test.steps[1].parallel"),
            (["python -S tool.py"], "test.steps[1].parallel[1]"),
            ([{"parallel": [{"run": "python -S tool.py"}]}],
             "test.steps[1].parallel[1].parallel"),
            (cycle, "test.steps[1].parallel[1].parallel"),
        ):
            with self.subTest(value=value):
                doc = workflow()
                doc["jobs"]["test"]["steps"] = [{"parallel": value}]
                findings = na.rfp_workflow_findings(doc, "ci.yml")
                self.assertEqual([(x["code"], x["location"]) for x in findings],
                                 [("unverified", location)])

    def test_background_commands_keep_policy_checks_at_the_native_step(self):
        doc = workflow()
        doc["jobs"]["test"]["steps"] = [
            {"id": "worker", "run": "python -S tool.py", "background": True},
            {"wait": "worker"}, {"wait-all": True}, {"cancel": "worker"},
        ]
        # Native syntax, target validity and lifecycle are the linter/runner's
        # responsibility. RFP still inspects the background command itself.
        self.assertEqual(codes(doc), set())
        doc["jobs"]["test"]["steps"][0]["run"] = "python -c 'print(1)'"
        findings = na.rfp_workflow_findings(doc, "ci.yml")
        self.assertEqual([(x["code"], x["location"]) for x in findings],
                         [("imperative-run", "test.steps[1]")])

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

    def test_rfp_report_exact_stdout_status_and_exclusive_write(self):
        # A deterministic JSON/YAML reader double exercises the real CLI,
        # not a replacement RFP policy. The real xprobe path below repeats it.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf = root / ".github/workflows"
            wf.mkdir(parents=True)
            path = wf / "ci.yml"
            reader = root / "reader.py"
            reader.write_text("import json\nload_yaml = json.loads\n", encoding="utf-8")
            report = root / "rfp.json"
            cmd = [sys.executable, "-S", str(Path(na.__file__).resolve()), "actionlint", "--rfp",
                   "--root", tmp, "--xprobe-source", str(reader), "--rfp-report", str(report)]
            for expected in (0, 1):
                doc = workflow()
                if expected:
                    doc["jobs"]["test"]["steps"].append({"run": "for x in a b; do echo $x; done"})
                path.write_text(json.dumps(doc), encoding="utf-8")
                result = subprocess.run(cmd, capture_output=True, timeout=30)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(report.read_bytes(), result.stdout)
                self.assertEqual(json.loads(result.stdout)["ok"], expected == 0)
                raw = report.read_bytes()
                again = subprocess.run(cmd, capture_output=True, timeout=30)
                self.assertNotEqual(again.returncode, 0)
                self.assertIn(b"could not be saved", again.stderr)
                self.assertEqual(report.read_bytes(), raw)
                report.unlink()
            missing = subprocess.run(cmd[:-2] + ["--rfp-report", str(root / "missing" / "report")],
                                     capture_output=True, timeout=30)
            self.assertNotEqual(missing.returncode, 0)
            self.assertFalse((root / "missing").exists())
            bad = subprocess.run([sys.executable, "-S", str(Path(na.__file__).resolve()),
                                  "actionlint", "--rfp-report", str(report)],
                                 capture_output=True, timeout=30)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn(b"require --rfp", bad.stderr)
            self.assertFalse(report.exists())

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
            path.write_text("name: CI\non: push\njobs:\n  shared:\n"
                            "    uses: myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-follow-main.yml@main\n"
                            "    with:\n      check: |\n        python -c 'print(1)'\n", encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"][0]["location"], "shared.with.check")
            parallel_yaml = (
                "name: CI\non: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n"
                "    steps:\n      - parallel:\n"
                "          - run: python -S first.py\n"
                "          - run: python -S second.py\n"
            )
            for command, expected in (("python -S first.py", 0),
                                      ("python -c 'print(1)'", 1)):
                with self.subTest(parallel_command=command):
                    path.write_text(parallel_yaml.replace("python -S first.py", command),
                                    encoding="utf-8")
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                    self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["ok"], expected == 0)
                    if expected:
                        self.assertEqual([(x["code"], x["location"]) for x in report["findings"]],
                                         [("imperative-run", "test.steps[1].parallel[1]")])
            path.write_text("jobs: [\n", encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["findings"][0]["code"], "unverified")
            report = Path(tmp) / "rfp.json"
            result = subprocess.run(cmd + ["--rfp-report", str(report)], capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(report.read_bytes(), result.stdout)
            self.assertEqual(json.loads(result.stdout)["findings"][0]["code"], "unverified")


    def test_real_deletion_mutation_cli(self):
        # Existing RFP CI supplies the accepted xprobe checkout and its
        # locked cli_args provider. No alternate staging or process engine.
        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real deletion provider is exercised by the RFP CI lane")
        from concurrent.futures import ThreadPoolExecutor
        from nagoyalib import load_cli_args

        xp = Path(source).resolve()
        cli = xp.parent / "vendor/cli_args.py"
        self.assertTrue(cli.is_file())
        runner = load_cli_args()
        workers = 1
        if os.environ.get("GITHUB_ACTIONS") == "true" and not os.environ.get("LOCALCI_INPUT_LOG"):
            yourself = runner.load_vendored(
                "nagoyaction_ci_yourself", Path(na.__file__).resolve().parent / "vendor/yourself.py")
            facts = yourself.resource_facts()
            cpus = facts["usable_cpus"] or facts["cpus"] or 1
            quota = facts["cpu_limit"]
            workers = max(1, min(2, cpus, int(quota) if quota is not None else cpus))
        originals = {
            "canonical.py": "def calculate(): return 42\n",
            "legacy.py": "from canonical import calculate\n",
            "provider.py": "def load_vendored(): return 42\ndef _load_polars_min(): return load_vendored()\n",
        }
        cases = [
            ('delete_files = ["legacy.py"]\n', "",
             "from pathlib import Path\nfrom canonical import calculate\n"
             "assert Path('legacy.py').is_file()\nprint(calculate())\n",
             "from canonical import calculate\nprint(calculate())\n"),
            ("", '\n[python_deletions]\n"provider.py" = ["_load_polars_min"]\n',
             "import provider\nprint(getattr(provider, '_load_polars_min')())\n",
             "import provider\nprint(provider.load_vendored())\n"),
            ("", '\n[python_import_deletions]\n"check.py" = ["old_binding"]\n',
             "import math as old_binding\nprint(old_binding.floor(42.5))\n",
             "import math as old_binding\nprint(42)\n"),
        ]

        def observe(case):
            option, tail, stale, migrated = case
            # Preserve the stale -> migrated sequence within one case, but
            # never share a mutable manifest, fixture or worktree across cases.
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for name, content in originals.items():
                    (root / name).write_text(content, encoding="utf-8")
                config = root / "probe.toml"
                cmd = runner.Command((sys.executable, "-S", str(Path(na.__file__).resolve()), "relocation",
                                      str(config), "--root", tmp, "--xprobe-source", str(xp),
                                      "--cli-args-source", str(cli)))
                entry = root / "check.py"
                config.write_text(
                    'entry = "check.py"\ncwd = "workspace"\n' + option +
                    '[files]\n"check.py" = "check.py"\n"canonical.py" = "canonical.py"\n'
                    '"legacy.py" = "legacy.py"\n"provider.py" = "provider.py"\n' + tail,
                    encoding="utf-8")
                observations = []
                for script in (stale, migrated):
                    entry.write_text(script, encoding="utf-8")
                    result = runner.run_command(cmd, timeout=90)
                    observations.append((result, entry.read_text(encoding="utf-8"),
                                         {name: (root / name).read_text(encoding="utf-8")
                                          for name in originals}))
                return observations

        with ThreadPoolExecutor(max_workers=workers) as pool:
            tasks = [pool.submit(observe, case) for case in cases]
            for (option, tail, stale, migrated), task in zip(cases, tasks, strict=True):
                with self.subTest(option=option, tail=tail):
                    expected_cases = ((stale, "deletion_failed", 1), (migrated, "pass", 0))
                    for (script, expected, code), (result, observed_entry, observed_originals) in zip(
                            expected_cases, task.result(), strict=True):
                        self.assertTrue(result.executed and not result.timed_out and not result.output_limited,
                                        result.stdout + result.stderr)
                        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                        report = json.loads(result.stdout)
                        self.assertEqual(report["schema"], "xprobe-deletion/1")
                        if "[python_import_deletions]" in tail:
                            self.assertEqual(report["deleted_imports"], {"check.py": ["old_binding"]})
                            self.assertTrue(report["candidate_attempted"])
                            self.assertEqual(report["mutation_plan"]["contents_changed"], 1)
                        self.assertEqual(report["status"], expected)
                        self.assertEqual(len(report["observations"]), 2)
                        self.assertEqual(report["observations"][0]["returncode"], 0)
                        if code:
                            self.assertEqual(report["observations"][1]["returncode"], 1)
                            self.assertIsNone(report["candidate_sha256"])
                        else:
                            self.assertEqual(report["baseline_sha256"], report["candidate_sha256"])
                        self.assertEqual(observed_entry, script)
                        self.assertEqual(observed_originals, originals)


    def test_real_candidate_cwd_mutation_cli(self):
        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real cwd mutation is exercised by the RFP CI lane")
        xp = Path(source).resolve()
        cli = xp.parent / "vendor/cli_args.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / "tools" / "check.py"
            entry.parent.mkdir()
            data = entry.parent / "input.txt"
            data.write_text("42", encoding="utf-8")
            config = root / "probe.toml"
            cmd = [sys.executable, "-S", str(Path(na.__file__).resolve()), "relocation",
                   str(config), "--root", tmp, "--xprobe-source", str(xp),
                   "--cli-args-source", str(cli)]
            relative = "from pathlib import Path\nprint(Path('input.txt').read_text())\n"
            explicit = "import sys\nfrom pathlib import Path\nprint(Path(sys.argv[1]).read_text())\n"
            silent = "from pathlib import Path\nprint(Path('input.txt').exists())\n"
            cases = [
                ("entry", "empty", relative, "relocated_failed", 1, [0, 1]),
                ("entry", "workspace", relative, "relocated_failed", 1, [0, 1]),
                ("entry", "empty", explicit, "pass", 0, [0, 0]),
                ("entry", "workspace", silent, "output_changed", 1, [0, 0]),
                ("empty", "entry", relative, "baseline_failed", 1, [1]),
                ("entry", "entry", relative, "pass", 0, [0, 0]),
            ]
            layout = '[files]\n"tools/check.py" = "tools/check.py"\n"tools/input.txt" = "tools/input.txt"\n'
            for baseline, candidate, script, status, exit_code, codes in cases:
                with self.subTest(baseline=baseline, candidate=candidate, status=status):
                    entry.write_text(script, encoding="utf-8")
                    args = 'args = ["@file:tools/input.txt"]\n' if script == explicit else ""
                    config.write_text(
                        f'entry = "tools/check.py"\ncwd = "{baseline}"\n'
                        f'candidate_cwd = "{candidate}"\n' + args + layout, encoding="utf-8")
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                    self.assertEqual(result.returncode, exit_code, result.stdout + result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["status"], status)
                    self.assertEqual(report["cwd_contract"], {"baseline": baseline, "candidate": candidate})
                    self.assertEqual(report["mutation_plan"], {
                        "workspace_root_changed": True, "relative_paths_changed": 0,
                        "contents_changed": 0, "files_removed": 0,
                    })
                    self.assertEqual(report["execution_condition_plan"], {
                        "cwd_mode_changed": baseline != candidate,
                        "cwd_location_changed": None if status == "baseline_failed" else baseline != candidate,
                        "environment_keys_changed": 0,
                    })
                    self.assertEqual(report["candidate_attempted"], status != "baseline_failed")
                    self.assertEqual([row["returncode"] for row in report["observations"]], codes)
                    self.assertEqual([row["cwd"] for row in report["observations"]],
                                     [baseline, candidate][:len(codes)])
                    self.assertEqual(entry.read_text(encoding="utf-8"), script)
                    self.assertEqual(data.read_text(encoding="utf-8"), "42")
            # Default applies the same declared mode to both executions.
            config.write_text('entry = "tools/check.py"\ncwd = "entry"\n' + layout, encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["cwd_contract"],
                             {"baseline": "entry", "candidate": "entry"})
            for invalid in ('candidate_cwd = "unknown"\n', 'candidate_cwd = true\n',
                            'candidate_cwd = "empty"\ndelete_files = ["tools/input.txt"]\n'):
                config.write_text('entry = "tools/check.py"\ncwd = "entry"\n' + invalid + layout,
                                  encoding="utf-8")
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("nagoyaction-relocation-error/1", result.stderr)


    def test_real_declared_environment_mutation_cli(self):
        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real environment mutation is exercised by the RFP CI lane")
        xp = Path(source).resolve()
        cli = xp.parent / "vendor/cli_args.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / "tool.py"
            config = root / "probe.toml"
            cmd = [sys.executable, "-S", str(Path(na.__file__).resolve()), "relocation",
                   str(config), "--root", tmp, "--xprobe-source", str(xp),
                   "--cli-args-source", str(cli)]
            parent = dict(os.environ, RFP_PROBE_AMBIENT="not declared",
                          RFP_PROBE_INPUT="ambient must not override")
            old = 'environment = { RFP_PROBE_INPUT = "synthetic-marker" }\n'
            renamed = 'candidate_environment = { RFP_PROBE_MOVED = "synthetic-marker" }\n'
            same = 'candidate_environment = { RFP_PROBE_INPUT = "synthetic-marker" }\n'
            layout = '[files]\n"tool.py" = "tool.py"\n'
            prefix = "import os\nassert 'RFP_PROBE_AMBIENT' not in os.environ\n"
            fixed = prefix + "print(os.environ['RFP_PROBE_INPUT'])\n"
            silent = prefix + "print(os.environ.get('RFP_PROBE_INPUT', 'absent'))\n"
            coordinated = (prefix + "from enum import Enum\n"
                           "class Key(Enum):\n    RFP_PROBE_INPUT = 1\n"
                           "print(os.environ[Key.RFP_PROBE_INPUT.name])\n")
            stale = coordinated + "print(os.environ['RFP_PROBE_INPUT'])\n"
            rule = '[python_renames."tool.py"]\nRFP_PROBE_INPUT = "RFP_PROBE_MOVED"\n'
            cases = [
                (old, renamed, fixed, "", "relocated_failed", [0, 1]),
                (old, renamed, silent, "", "output_changed", [0, 0]),
                (old, same, fixed, "", "pass", [0, 0]),
                (old, "", fixed, "", "pass", [0, 0]),
                (old, "candidate_environment = {}\n", fixed, "", "relocated_failed", [0, 1]),
                ("", same, fixed, "", "baseline_failed", [1]),
                (old, renamed, coordinated, rule, "pass", [0, 0]),
                (old, renamed, stale, rule, "relocated_failed", [0, 1]),
            ]
            for baseline, candidate, script, rules, status, codes in cases:
                with self.subTest(status=status, candidate=candidate, rules=rules, script=script):
                    entry.write_text(script, encoding="utf-8")
                    config.write_text('entry = "tool.py"\n' + baseline + candidate
                                      + layout + rules, encoding="utf-8")
                    result = subprocess.run(cmd, env=parent, capture_output=True,
                                            text=True, timeout=90)
                    self.assertEqual(result.returncode, int(status != "pass"),
                                     result.stdout + result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["status"], status)
                    self.assertEqual([row["returncode"] for row in report["observations"]], codes)
                    expected_base = ["RFP_PROBE_INPUT"] if baseline else []
                    expected_candidate = (["RFP_PROBE_MOVED"] if candidate == renamed else
                                          [] if candidate == "candidate_environment = {}\n" else
                                          ["RFP_PROBE_INPUT"] if candidate == same else expected_base)
                    self.assertEqual(report["environment_contract"],
                                     {"baseline": expected_base, "candidate": expected_candidate})
                    self.assertEqual(report["mutation_plan"], {
                        "workspace_root_changed": True, "relative_paths_changed": 0,
                        "contents_changed": int(bool(rules)), "files_removed": 0,
                    })
                    self.assertEqual(report["execution_condition_plan"], {
                        "cwd_mode_changed": False,
                        "cwd_location_changed": None if status == "baseline_failed" else False,
                        "environment_keys_changed": len(set(expected_base) ^ set(expected_candidate)),
                    })
                    self.assertEqual(report["candidate_attempted"], status != "baseline_failed")
                    self.assertNotIn("synthetic-marker", result.stdout)
                    self.assertEqual(entry.read_text(encoding="utf-8"), script)
            # A value-only change is effective even when the key names match.
            entry.write_text(fixed, encoding="utf-8")
            config.write_text('entry = "tool.py"\n' + old +
                              'candidate_environment = { RFP_PROBE_INPUT = "other-marker" }\n' +
                              layout, encoding="utf-8")
            result = subprocess.run(cmd, env=parent, capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["status"], "output_changed")
            self.assertTrue(report["candidate_attempted"])
            self.assertEqual(report["execution_condition_plan"], {
                "cwd_mode_changed": False, "cwd_location_changed": False,
                "environment_keys_changed": 1,
            })
            self.assertEqual(report["environment_contract"]["baseline"],
                             report["environment_contract"]["candidate"])
            self.assertNotIn("other-marker", result.stdout)
            self.assertNotIn("synthetic-marker", result.stdout)
            for invalid in ('environment = { HOME = "/tmp" }\n',
                            'environment = { PYTHONPATH = "unsafe" }\n',
                            'environment = { RFP_PROBE_INPUT = 1 }\n',
                            'environment = { RFP_PROBE_INPUT = "\\u0000" }\n',
                            'candidate_environment = []\n',
                            old + renamed + 'python_deletions = { "tool.py" = ["old"] }\n'):
                config.write_text('entry = "tool.py"\n' + invalid + layout, encoding="utf-8")
                result = subprocess.run(cmd, env=parent, capture_output=True,
                                        text=True, timeout=90)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("nagoyaction-relocation-error/1", result.stderr)


    def test_real_declared_stderr_observation_cli(self):
        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real stream comparison is exercised by the RFP CI lane")
        xp = Path(source).resolve()
        cli = xp.parent / "vendor/cli_args.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / "tool.py"
            config = root / "probe.toml"
            cmd = [sys.executable, "-S", str(Path(na.__file__).resolve()), "relocation",
                   str(config), "--root", tmp, "--xprobe-source", str(xp),
                   "--cli-args-source", str(cli)]
            cases = [
                # Same stdout and exit code; a hidden dependency affects stderr.
                (False, "import sys, pathlib\nprint('ok')\n"
                        "print(pathlib.Path(__file__).name, file=sys.stderr)\n", "pass", 0),
                (True, "import sys, pathlib\nprint('ok')\n"
                       "print(pathlib.Path(__file__).name, file=sys.stderr)\n", "output_changed", 1),
                # Equal concatenated bytes but different stream boundaries.
                (True, "import sys, pathlib\n"
                       "old = pathlib.Path(__file__).name == 'tool.py'\n"
                       "sys.stdout.write('ab' if old else 'a')\n"
                       "sys.stderr.write('c' if old else 'bc')\n", "output_changed", 1),
                (True, "import sys\nprint('ok')\nprint('fixed', file=sys.stderr)\n", "pass", 0),
            ]
            for compare, script, status, code in cases:
                with self.subTest(compare=compare, status=status, script=script):
                    entry.write_text(script, encoding="utf-8")
                    config.write_text(
                        'entry = "tool.py"\ncompare_stderr = ' + str(compare).lower()
                        + '\n[files]\n"tool.py" = "moved.py"\n', encoding="utf-8")
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                    self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["status"], status)
                    self.assertEqual(report["observation_contract"], "stdout+stderr" if compare else "stdout")
                    self.assertEqual([row["returncode"] for row in report["observations"]], [0, 0])
                    if status == "output_changed":
                        self.assertNotEqual(report["baseline_sha256"], report["relocated_sha256"])
                    else:
                        self.assertEqual(report["baseline_sha256"], report["relocated_sha256"])
                    self.assertEqual(entry.read_text(encoding="utf-8"), script)
            config.write_text(
                'entry = "tool.py"\ncompare_stderr = "true"\n[files]\n"tool.py" = "moved.py"\n',
                encoding="utf-8")
            invalid = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            self.assertEqual(invalid.returncode, 2, invalid.stdout + invalid.stderr)
            self.assertIn("nagoyaction-relocation-error/1", invalid.stderr)


    def test_real_scoped_name_mutation_cli(self):
        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real scoped mutation is exercised by the RFP CI lane")
        xp = Path(source).resolve()
        cli = xp.parent / "vendor/cli_args.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / "tool.py"
            config = root / "probe.toml"
            manifest = (
                'entry = "tool.py"\n[files]\n"tool.py" = "moved.py"\n'
                '[python_renames."tool.py"]\nvalue = "probe_local"\n'
                '[python_rename_scopes]\n"tool.py" = "first"\n'
            )
            config.write_text(manifest, encoding="utf-8")
            cmd = [sys.executable, "-S", str(Path(na.__file__).resolve()), "relocation",
                   str(config), "--root", tmp, "--xprobe-source", str(xp),
                   "--cli-args-source", str(cli)]
            clean = (
                "value = 100\n"
                "def first():\n    value = 42\n    return value\n"
                "def second():\n    value = 7\n    return locals()['value']\n"
                "print(value, first(), second())\n"
            )
            hidden = clean.replace("return value", "return locals()['value']", 1)
            for script, expected, code in ((clean, "pass", 0), (hidden, "relocated_failed", 1)):
                with self.subTest(expected=expected):
                    entry.write_text(script, encoding="utf-8")
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                    self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["status"], expected)
                    self.assertEqual(report["rename_scopes"], {"tool.py": "first"})
                    self.assertEqual(report["observations"][0]["returncode"], 0)
                    if code:
                        self.assertEqual(report["observations"][1]["returncode"], 1)
                        self.assertIsNone(report["relocated_sha256"])
                    else:
                        self.assertEqual(report["baseline_sha256"], report["relocated_sha256"])
                    self.assertEqual(entry.read_text(encoding="utf-8"), script)
                    self.assertFalse((root / "moved.py").exists())
            config.write_text(manifest.replace('"first"', '"missing"'), encoding="utf-8")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn("nagoyaction-relocation-error/1", result.stderr)



    def test_workflow_cache_plan_with_real_onto(self):
        import runpy
        from graphlib import CycleError
        from nagoyaction import workflow_cache_plan

        source = os.environ.get("RFP_ONTO_SOURCE")
        if not source:
            self.skipTest("real ONTO is exercised by the RFP CI lane")
        onto = runpy.run_path(source)
        order = onto["dependency_order"]

        def job(needs=(), digest="a" * 64, cacheable=True):
            return {"needs": list(needs), "input_sha256": digest, "cacheable": cacheable}

        baseline = {
            "source": job(),
            "python": job(("source",)),
            "javascript": job(("source",)),
            "python-tests": job(("python",)),
            "js-tests": job(("javascript",)),
            "publish": job(("python-tests", "js-tests"), cacheable=False),
        }
        current = copy.deepcopy(baseline)
        current["python"]["input_sha256"] = "b" * 64
        result = workflow_cache_plan(baseline, current, dependency_order=order)
        self.assertEqual(set(result["execute"]), {"python", "python-tests", "publish"})
        self.assertEqual(set(result["reuse_candidates"]), {"source", "javascript", "js-tests"})
        self.assertEqual(result["jobs"]["python"]["reasons"], ["input_changed"])
        self.assertEqual(result["jobs"]["python-tests"]["upstream_execute"], ["python"])
        self.assertIn("not_cacheable", result["jobs"]["publish"]["reasons"])
        self.assertNotIn("passed", result)
        self.assertNotIn("verified_restorations", result)

        # Candidate IDs cannot be passed as completed observations without
        # independent restoration evidence, even if a later job really ran.
        graph = onto["Graph"]()
        for name in current:
            graph.add(name, "Step")
        for name, spec in current.items():
            for dep in spec["needs"]:
                graph.link(name, "depends", dep)
        records = [{"id": name,
                    "status": "restored" if name in result["reuse_candidates"] else "completed"}
                   for name in result["order"]]
        conformance = onto["execution_conformance"](
            graph, records, step_type="Step", dependency_predicate="depends")
        self.assertFalse(conformance["passed"])
        self.assertTrue(any(f["kind"] == "unverified_restoration"
                            for f in conformance["findings"]))

        # An unknown baseline, changed needs, an added job or missing digest
        # must execute; changing only need order cannot invalidate a job.
        baseline["source"]["input_sha256"] = None
        current = copy.deepcopy(baseline)
        current["source"]["input_sha256"] = "a" * 64
        current["python"]["input_sha256"] = None
        current["js-tests"]["needs"] = ["source"]
        current["new"] = job()
        current["publish"]["needs"].reverse()
        report = workflow_cache_plan(baseline, current, dependency_order=order)
        self.assertEqual(set(report["execute"]), set(current))
        self.assertIn("unknown_baseline_input", report["jobs"]["source"]["reasons"])
        self.assertIn("unknown_input", report["jobs"]["python"]["reasons"])
        self.assertIn("dependencies_changed", report["jobs"]["js-tests"]["reasons"])
        self.assertIn("new_job", report["jobs"]["new"]["reasons"])
        self.assertNotIn("dependencies_changed", report["jobs"]["publish"]["reasons"])

        removed = workflow_cache_plan({"old": job(), "keep": job()},
                                      {"keep": job()}, dependency_order=order)
        self.assertEqual(removed["removed"], ["old"])
        self.assertEqual(removed["reuse_candidates"], ["keep"])
        self.assertEqual(workflow_cache_plan({}, {"new": job()},
                                            dependency_order=order)["execute"], ["new"])
        self.assertEqual(workflow_cache_plan({"old": job()}, {},
                                            dependency_order=order)["removed"], ["old"])

        invalid = [
            [], {"": job()}, {"a": {}}, {"a": job(("missing",))},
            {"a": job(digest="not-a-sha")}, {"a": job(cacheable=1)},
            {"a": job(), "b": job(("a", "a"))}, {"a": {**job(), "needs": "a"}},
        ]
        for inventory in invalid:
            for left, right in ((inventory, {}), ({}, inventory)):
                with self.subTest(inventory=inventory), self.assertRaises(ValueError):
                    workflow_cache_plan(left, right, dependency_order=order)
        cycle = {"a": job(("b",)), "b": job(("a",))}
        for left, right in ((cycle, {}), ({}, cycle)):
            with self.assertRaises(CycleError):
                workflow_cache_plan(left, right, dependency_order=order)

    def test_real_workflow_cache_replay_runs_only_necessary_jobs(self):
        import runpy
        from hashlib import sha256
        from time import perf_counter_ns
        from nagoyaction import workflow_cache_replay
        from nagoyalib.parallel import execute_dependencies

        source = os.environ.get("RFP_ONTO_SOURCE")
        if not source:
            self.skipTest("real ONTO is exercised by the RFP CI lane")
        onto = runpy.run_path(source)
        cccc = na._link_provider("makimonolib/_cacherecycle")
        self.assertIsNotNone(cccc)
        command = "import sys; sys.stdout.buffer.write(sys.argv[1].encode() + b':' + sys.stdin.buffer.read())"
        runtime = sha256(Path(sys.executable).read_bytes()).hexdigest()
        deps = {"python": [], "javascript": [], "python-tests": ["python"],
                "js-tests": ["javascript"], "join": ["python-tests", "js-tests"]}
        before = {name: name + "-v1" for name in deps}
        after = {**before, "python": "python-v2"}

        def inventory(labels):
            return {name: {"needs": needs, "cacheable": name != "join",
                           "input_sha256": sha256(json.dumps(
                               [runtime, command, labels[name]], separators=(",", ":")).encode()).hexdigest()}
                    for name, needs in deps.items()}

        with tempfile.TemporaryDirectory() as directory:
            cache = cccc.BinaryCache(Path(directory) / "ccz", max_bytes=4096)
            def replay(reference, observed, receipts, labels, fail=None, limit=4096):
                calls = []
                def run_job(name, inputs):
                    calls.append(name)
                    code = "raise SystemExit(7)" if name == fail else command
                    return subprocess.run(
                        [sys.executable, "-I", "-S", "-B", "-c", code, labels[name]],
                        input=b"|".join(inputs[k] for k in sorted(inputs)),
                        capture_output=True, check=True, timeout=10).stdout
                report, outputs = workflow_cache_replay(
                    reference, observed, baseline_receipts=receipts, cache=cache,
                    run_job=run_job, dependency_order=onto["dependency_order"],
                    graph_factory=onto["Graph"], compare=onto["execution_conformance"],
                    execute_dependencies=execute_dependencies, workers=2, max_output_bytes=limit)
                return report, outputs, calls

            base, base_outputs, calls = replay({}, inventory(before), {}, before)
            self.assertTrue(base["conformance"]["passed"])
            self.assertCountEqual(calls, deps)
            receipts = {name: row["receipt"] for name, row in base["jobs"].items()
                        if name != "join"}
            for name, receipt in receipts.items():
                data = base_outputs[name]
                self.assertEqual(receipt["sha256"], sha256(data).hexdigest())
                cache[receipt["key"]] = data

            start = perf_counter_ns()
            cold, expected, calls = replay({}, inventory(after), {}, after)
            cold_ns = perf_counter_ns() - start
            self.assertTrue(cold["conformance"]["passed"])
            self.assertCountEqual(calls, deps)
            start = perf_counter_ns()
            warm, actual, calls = replay(inventory(before), inventory(after), receipts, after)
            warm_ns = perf_counter_ns() - start
            self.assertTrue(warm["conformance"]["passed"])
            self.assertEqual(actual, expected)
            self.assertCountEqual(calls, ["python", "python-tests", "join"])
            self.assertEqual(warm["verified_restorations"], ["javascript", "js-tests"])
            self.assertEqual(warm["jobs"]["js-tests"]["receipt"], receipts["js-tests"])
            self.assertEqual(warm["jobs"]["js-tests"]["status"], "restored")

            missing = {name: receipt for name, receipt in receipts.items() if name != "javascript"}
            report, actual, calls = replay(inventory(before), inventory(after), missing, after)
            self.assertEqual(actual, expected)
            self.assertTrue(report["conformance"]["passed"])
            self.assertCountEqual(calls, deps)
            self.assertEqual(report["jobs"]["javascript"]["reason"], "missing_receipt")
            self.assertEqual(report["jobs"]["js-tests"]["reason"], "prerequisite_executed")

            key = receipts["javascript"]["key"]
            del cache[key]
            report, actual, calls = replay(inventory(before), inventory(after), receipts, after)
            self.assertTrue(report["conformance"]["passed"])
            self.assertEqual(actual, expected)
            self.assertEqual(report["jobs"]["javascript"]["reason"], "missing_cache")
            self.assertCountEqual(calls, deps)

            cache[key] = b"bad"
            report, outputs, calls = replay(inventory(before), inventory(after), receipts, after)
            self.assertFalse(report["conformance"]["passed"])
            self.assertEqual(report["jobs"]["javascript"]["error_type"], "IntegrityError")
            self.assertEqual(report["jobs"]["js-tests"]["status"], "blocked")
            self.assertEqual(report["jobs"]["join"]["status"], "blocked")
            self.assertCountEqual(calls, ["python", "python-tests"])
            self.assertNotIn("javascript", outputs)
            self.assertEqual(report["verified_restorations"], [])

            cache[key] = base_outputs["javascript"]
            wrong = copy.deepcopy(receipts)
            wrong["js-tests"]["prerequisite_sha256"]["javascript"] = "0" * 64
            report, outputs, calls = replay(inventory(before), inventory(after), wrong, after)
            self.assertFalse(report["conformance"]["passed"])
            self.assertEqual(report["jobs"]["js-tests"]["error_type"], "ValueError")
            self.assertEqual(report["verified_restorations"], ["javascript"])
            self.assertNotIn("js-tests", outputs)
            self.assertNotIn("join", calls)

            report, outputs, calls = replay(inventory(before), inventory(after), receipts, after,
                                             fail="python")
            self.assertFalse(report["conformance"]["passed"])
            self.assertEqual(report["jobs"]["python"]["error_type"], "CalledProcessError")
            self.assertEqual(report["jobs"]["python-tests"]["status"], "blocked")
            self.assertEqual(report["verified_restorations"], ["javascript", "js-tests"])
            self.assertEqual(calls, ["python"])

            report, outputs, calls = replay({}, inventory(after), {}, after, limit=1)
            self.assertFalse(report["conformance"]["passed"])
            self.assertEqual(outputs, {})
            self.assertCountEqual(calls, ["python", "javascript"])

            print("WORKFLOW_CACHE_REPLAY_EVIDENCE " + json.dumps({
                "jobs": len(deps), "cold_executed": len(deps),
                "warm_executed": 3, "verified_restorations": 2,
                "cold_ns": cold_ns, "warm_ns": warm_ns,
                "baseline_ccz_bytes": sum(p.stat().st_size for p in
                                          (Path(directory) / "ccz").glob("*.ccz")),
                "same_final_output": True, "missing_cache_executes": True,
                "corrupt_cache_blocks_dependents": True,
            }, sort_keys=True), flush=True)

    def test_ledger_write_budget_and_interrupted_execution(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pipeline = {"name": "予算", "_root": root, "failure_policy": "collect",
                        "step": [{"name": "first", "run": ["fixture", "日本語"],
                                  "needs": [], "timeout_seconds": 5},
                                 {"name": "next", "run": ["fixture", "next"],
                                  "needs": ["first"], "timeout_seconds": 5}]}
            calls = []

            def runner(argv, **kwargs):
                calls.append(argv[-1])
                return SimpleNamespace(returncode=0)

            sample = root / "sample.jsonl"
            with patch.object(na.secrets, "token_hex", return_value="a" * 32):
                self.assertEqual(na.run(pipeline, ledger=sample, runner=runner), 0)
                self.assertEqual(calls, ["日本語", "next"])
                if os.name == "posix":
                    self.assertEqual(sample.stat().st_mode & 0o777, 0o600)
                header, started, *_ = sample.read_bytes().splitlines(keepends=True)

                # Exact byte limits include multibyte UTF-8 and final LF.
                for limit, expected_rows, expected_calls in (
                    (len(header) - 1, 0, []),
                    (len(header) + len(started) - 1, 1, []),
                    (len(header) + len(started), 2, ["日本語"]),
                ):
                    path = root / f"bounded-{limit}.jsonl"
                    calls.clear()
                    with self.subTest(limit=limit), patch.object(na, "_LEDGER_LIMIT", limit):
                        with self.assertRaisesRegex(na.PipelineError, "byte limit"):
                            na.run(pipeline, ledger=path, runner=runner)
                        self.assertEqual(calls, expected_calls)
                        if expected_rows:
                            data = path.read_bytes()
                            self.assertLessEqual(len(data), limit)
                            rows = [json.loads(line) for line in data.splitlines()]
                            self.assertEqual(len(rows), expected_rows)
                            if expected_rows == 2:
                                self.assertEqual(rows[1]["status"], "started")
                        else:
                            self.assertFalse(path.exists())

                calls.clear()
                path = root / "row-limit.jsonl"
                with patch.object(na, "_LEDGER_MAX_RECEIPTS", 3):
                    with self.assertRaisesRegex(na.PipelineError, "row budget"):
                        na.run(pipeline, ledger=path, runner=runner)
                self.assertFalse(path.exists())
                self.assertEqual(calls, [])

                def interrupted(argv, **kwargs):
                    calls.append(argv[-1])
                    raise KeyboardInterrupt

                path = root / "interrupted.jsonl"
                with self.assertRaises(KeyboardInterrupt):
                    na.run(pipeline, ledger=path, runner=interrupted)
                self.assertEqual(calls, ["日本語"])
                rows = [json.loads(line) for line in path.read_bytes().splitlines()]
                self.assertEqual([r.get("status") for r in rows], [None, "started"])

            # Failed appends never manufacture a new file or overwrite evidence.
            missing = root / "missing.jsonl"
            with self.assertRaises(na.PipelineError):
                na._append_ledger_bytes(missing, b"{}\n")
            self.assertFalse(missing.exists())
            path.write_bytes(b'{"incomplete":')
            with self.assertRaisesRegex(na.PipelineError, "incomplete record"):
                na._append_ledger_bytes(path, b"{}\n")
            self.assertEqual(path.read_bytes(), b'{"incomplete":')
            original = sample.read_bytes()
            with self.assertRaisesRegex(na.PipelineError, "changed after diagnosis"):
                na._append_ledger_bytes(sample, b"{}\n", prefix_sha256="0" * 64)
            self.assertEqual(sample.read_bytes(), original)

    def test_retry_help_matches_preflight_option_restrictions(self):
        from contextlib import redirect_stdout
        from io import StringIO

        def help_text(command):
            output = StringIO()
            with redirect_stdout(output), self.assertRaises(SystemExit) as caught:
                na._parser().parse_args([command, "--help"])
            self.assertEqual(caught.exception.code, 0)
            return " ".join(output.getvalue().split())

        show = help_text("show")
        run = help_text("run")
        self.assertIn("does not execute pipeline steps", show)
        self.assertIn("execute and append", run)
        for command, text in (("show", show), ("run", run)):
            self.assertIn("--diagnose-with requires --retry-ledger", text)
            with self.assertRaisesRegex(na.PipelineError, "requires --retry-ledger"):
                na._retry_projection({}, na._parser().parse_args(
                    [command, "unused.toml", "--diagnose-with", "diagnostic"]), {})
        cases = (
            ("--offline",), ("--only", "step"), ("--from", "step"),
            ("--until", "step"), ("--json",), ("--format", "json"),
            ("--dry-run",), ("--receipt", "receipt.jsonl"), ("--ledger", "new.jsonl"),
        )
        for flags in cases:
            with self.subTest(flags=flags):
                self.assertIn(" ".join(flags) if flags[0] == "--format" else flags[0],
                              run.split("cannot combine with", 1)[1])
                args = na._parser().parse_args(["run", "unused.toml", "--retry-ledger",
                                               "missing.jsonl", *flags])
                with self.assertRaisesRegex(na.PipelineError, "collect text-mode|sole receipt destination"):
                    na._retry_projection({}, args, {})
        # JSON is permitted for preview, and explicit text is permitted for run.
        # Reaching the missing-file check proves options cleared preflight, not execution.
        for command, flags in (("show", ["--json"]), ("run", ["--format", "text"])):
            args = na._parser().parse_args([command, "unused.toml", "--retry-ledger",
                                           "missing.jsonl", *flags])
            with self.assertRaisesRegex(na.PipelineError, "ledger must be a regular local file"):
                na._retry_projection({}, args, {})

    def test_retry_from_erroroadrunner_observation_runs_dependency_closed_subset(self):
        # The RFP lane supplies the real, pinned diagnostic CLI. No persisted
        # plan/report files are needed; the original ledger remains a prefix.
        source = os.environ.get("RFP_ERROR_SOURCE")
        if not source:
            self.skipTest("real Err-o-RoadRunner is exercised by the RFP CI lane")
        source = Path(source).resolve()
        self.assertTrue(source.is_file(), source)
        from hashlib import sha256

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            helper = root / "job.py"
            helper.write_text("import sys\nfrom pathlib import Path\n"
                              "with Path('calls.txt').open('a') as f: f.write(sys.argv[1] + '\\n')\n"
                              "raise SystemExit(7 if sys.argv[1] == 'python' and Path('fail').exists() else 0)\n",
                              encoding="utf-8")
            (root / "fail").touch()
            specs = [("prepare", []), ("python", ["prepare"]),
                     ("python-tests", ["python"]), ("javascript", []),
                     ("js-tests", ["javascript"])]
            text = 'name = "demo"\nfailure_policy = "collect"\n'
            for name, needs in specs:
                text += ('\n[[step]]\nname = ' + json.dumps(name) + '\nrun = ' +
                         json.dumps([sys.executable, "-I", "-S", "-B", "job.py", name]) +
                         '\nneeds = ' + json.dumps(needs) + '\ntimeout_seconds = 10\n')
            pipeline = root / "pipeline.toml"
            pipeline.write_text(text, encoding="utf-8")
            checkout_entry = Path(na.__file__).resolve()
            # Ordinary run/show/retry must work with only the distributed entry.
            # Explicit ledger compression still uses the enrolled CCCC provider.
            entry = root / "nagoyaction.py"
            entry.write_bytes(checkout_entry.read_bytes())
            def cli(*args):
                target = checkout_entry if args[0] == "ledger" else entry
                return subprocess.run([sys.executable, "-I", "-S", str(target), *map(str, args)],
                                      cwd=root, capture_output=True, text=True, timeout=90)
            def read_rows():
                return [json.loads(line) for line in ledger.read_bytes().split(b"\n") if line]

            ledger = root / "ci.jsonl"
            first = cli("run", pipeline, "--ledger", ledger)
            self.assertEqual(first.returncode, 7, first.stdout + first.stderr)
            before = ledger.read_bytes()
            raw = read_rows()
            self.assertEqual(raw[0]["kind"], "plan")
            self.assertEqual(raw[0]["plan"], json.loads(cli("show", pipeline, "--json").stdout))
            self.assertEqual(raw[0]["run_id"], raw[1]["run_id"])
            self.assertEqual(cli("run", pipeline, "--ledger", ledger).returncode, 2)
            self.assertEqual(ledger.read_bytes(), before)
            opts = ("--retry-ledger", ledger, "--diagnose-with", sys.executable, source)
            first_calls = (root / "calls.txt").read_bytes()
            shown = cli("show", pipeline, "--json", *opts)
            self.assertEqual(shown.returncode, 0, shown.stderr)
            projected = json.loads(shown.stdout)
            self.assertEqual(projected["name"], "demo:retry")
            self.assertEqual([x["name"] for x in projected["steps"]],
                             ["prepare", "python", "python-tests"])
            self.assertEqual(ledger.read_bytes(), before)
            self.assertEqual((root / "calls.txt").read_bytes(), first_calls)
            # A second ordinary failure can be diagnosed again from the latest
            # projected plan, without creating another file or losing history.
            (root / "calls.txt").unlink()
            result = cli("run", pipeline, *opts)
            self.assertEqual(result.returncode, 7, result.stdout + result.stderr)
            self.assertEqual((root / "calls.txt").read_text().splitlines(),
                             ["prepare", "python"])
            second = ledger.read_bytes()
            self.assertTrue(second.startswith(before))
            rows = read_rows()
            diagnosis, header = rows[len(raw):len(raw) + 2]
            self.assertEqual(diagnosis["kind"], "diagnosis")
            self.assertEqual(diagnosis["prefix_sha256"], sha256(before).hexdigest())
            self.assertFalse(diagnosis["observation"]["provenance_verified"])
            self.assertFalse(diagnosis["observation"]["rerun_performed"])
            self.assertEqual(header["retry_of"], raw[0]["run_id"])
            self.assertEqual(header["plan"], projected)
            self.assertNotEqual(header["run_id"], raw[0]["run_id"])

            # Reuse the already collected real Err-o-RoadRunner report; do not
            # launch another run or parse XML/JSONL in the X-ray implementation.
            onto_source = os.environ.get("RFP_ONTO_SOURCE")
            if onto_source:
                import onto
                from ontolib.graph_algorithms import critical_path
                self.assertEqual(Path(onto.__file__).resolve(), Path(onto_source).resolve())
                providers = {"graph_factory": onto.Graph, "critical_path": critical_path}
                ids = {name: str(i) for i, (name, _) in enumerate(specs, 1)}
                jobs = {ids[name]: {"needs": [ids[dep] for dep in needs]}
                        for name, needs in specs}
                run = diagnosis["observation"]["runs"][0]
                self.assertEqual(run["run_id"], raw[0]["run_id"])
                report = na.pipeline_xray(jobs, **providers, receipt_run=run)
                self.assertIsNone(report["total_duration_s"])
                self.assertIsNone(report["critical_path_count"])
                self.assertEqual(report["unexecuted_jobs"], [ids["python-tests"]])
                self.assertIsNone(report["observed_wall_time_s"])
                for row in run["declared_steps"]:
                    observed = report["observations"][str(row["sequence"])]
                    self.assertEqual(observed["status"], row["status"])
                    self.assertEqual(observed["observed_duration_s"],
                                     row["elapsed_ms"] / 1000 if "elapsed_ms" in row else None)
                    self.assertIsNone(observed["wait_s"])
                # Independent hypothetical weights may cover even a blocked job.
                for spec in jobs.values():
                    spec["duration_s"] = 1
                jobs[ids["javascript"]]["duration_s"] = 2
                modeled = na.pipeline_xray(jobs, **providers, receipt_run=run)
                self.assertEqual(modeled["total_duration_s"], 3)
                self.assertEqual(modeled["critical_path_count"], 2)
                self.assertEqual(modeled["observations"], report["observations"])

            # Compact the closed first attempt; leave the latest failed attempt
            # readable and prove that retry never needs historical inflation.
            from unittest.mock import patch
            original_scan = na._ledger_scan(second)
            old_bytes = original_scan["latest_start"] - original_scan["archive_end"]
            with patch.object(na, "_LEDGER_HISTORY_LIMIT", na._LEDGER_LIMIT + old_bytes - 1):
                refused = na._compact_ledger(ledger)
                self.assertFalse(refused["compacted"])
                self.assertEqual(refused["reason"], "archive_budget")
                self.assertEqual(ledger.read_bytes(), second)
            packed = cli("ledger", "compact", ledger)
            self.assertEqual(packed.returncode, 0, packed.stderr)
            stats = json.loads(packed.stdout)
            self.assertTrue(stats["compacted"], stats)
            self.assertLess(stats["after_bytes"], stats["before_bytes"])
            self.assertEqual(stats["expanded_bytes"], len(second))
            self.assertEqual(cli("ledger", "history", ledger).stdout.encode("utf-8"), second)
            compacted = ledger.read_bytes()
            self.assertEqual(read_rows()[0]["kind"], "archive")
            self.assertEqual(json.loads(cli("ledger", "verify", ledger).stdout)["archives"], 1)
            self.assertFalse(json.loads(cli("ledger", "compact", ledger).stdout)["compacted"])
            self.assertEqual(ledger.read_bytes(), compacted)
            # The hot path checks the envelope without calling the inflater.
            provider = na._link_provider("makimonolib/_cacherecycle")
            with patch.object(provider, "inflate_verified", side_effect=AssertionError("unexpected inflation")):
                scan = na._ledger_scan(compacted)
                self.assertEqual(len(scan["attempts"]), 1)
                self.assertEqual(scan["attempts"][0]["run_id"], header["run_id"])
                projected, _ = na._retry_projection(
                    na.load(pipeline),
                    __import__("types").SimpleNamespace(cmd="show", retry_ledger=ledger,
                                                       diagnose_with=[sys.executable, str(source)]), {})
                self.assertEqual([step["name"] for step in projected["step"]],
                                 ["prepare", "python", "python-tests"])

            (root / "fail").unlink()
            (root / "calls.txt").unlink()
            result = cli("run", pipeline, *opts)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((root / "calls.txt").read_text().splitlines(),
                             ["prepare", "python", "python-tests"])
            self.assertTrue(ledger.read_bytes().startswith(compacted))
            rows = read_rows()
            history = cli("ledger", "history", ledger)
            self.assertEqual(history.returncode, 0, history.stderr)
            expanded = history.stdout.encode("utf-8")
            self.assertTrue(expanded.startswith(second))
            expanded_rows = [json.loads(line) for line in expanded.split(b"\n") if line]
            self.assertEqual(sum(row.get("kind") == "plan" for row in expanded_rows), 3)
            self.assertEqual(sum(row.get("kind") == "diagnosis" for row in expanded_rows), 2)
            again = json.loads(cli("ledger", "compact", ledger).stdout)
            self.assertTrue(again["compacted"], again)
            self.assertEqual(again["archives"], 2)
            self.assertEqual(cli("ledger", "history", ledger).stdout.encode("utf-8"), expanded)
            self.assertFalse(json.loads(cli("ledger", "verify", ledger).stdout)["execution_verified"])
            # Energy reads the restored history: three attempts, two superseded by a retry.
            energy = json.loads(cli("ledger", "energy", ledger, "--runner-label", "ubuntu-latest").stdout)
            self.assertEqual([row["retry_of"] for row in energy["attempts"]],
                             [None, *[row["run_id"] for row in energy["attempts"][:2]]])
            self.assertEqual(energy["attempts"][-1]["wasted_retry_joules"], 0.0)
            self.assertFalse(list(root.glob(".ledger-*")))
            # Tamper with stored payload while retaining the original digest,
            # then recompute the envelope to exercise CCCC's inner validation.
            final_packed = ledger.read_bytes()
            corrupt = read_rows()
            corrupt[0]["data"] = "AAAA"
            ledger.write_bytes(b"".join(na._ledger_line(row) for row in corrupt))
            self.assertEqual(cli("ledger", "verify", ledger).returncode, 2)
            corrupt[0]["record_sha256"] = na._ledger_archive_digest(corrupt[0])
            ledger.write_bytes(b"".join(na._ledger_line(row) for row in corrupt))
            corrupt_bytes = ledger.read_bytes()
            self.assertEqual(cli("ledger", "verify", ledger).returncode, 2)
            self.assertEqual(cli("ledger", "compact", ledger).returncode, 2)
            self.assertEqual(ledger.read_bytes(), corrupt_bytes)
            ledger.write_bytes(final_packed)
            self.assertEqual(list(root.glob("*.json")), [])
            self.assertEqual(list(root.glob("*.jsonl")), [ledger])
            final = ledger.read_bytes()
            self.assertEqual(cli("run", pipeline, *opts).returncode, 2)
            self.assertEqual(cli("run", pipeline, *opts, "--receipt", root / "other").returncode, 2)
            self.assertEqual(ledger.read_bytes(), final)
            self.assertFalse((root / "other").exists())

            for mutation in ("incomplete", "wrong_run", "wrong_plan", "bad_prefix", "duplicate_key"):
                altered = copy.deepcopy(raw if mutation != "bad_prefix" else expanded_rows)
                if mutation == "incomplete":
                    altered = altered[:2]
                elif mutation == "wrong_run":
                    altered[1]["run_id"] = "0" * 32
                elif mutation == "wrong_plan":
                    altered[0]["plan"]["steps"][1]["expanded_run"] = ["changed"]
                elif mutation == "bad_prefix":
                    altered[len(raw)]["prefix_sha256"] = "0" * 64
                data = b"".join((json.dumps(row) + "\n").encode() for row in altered)
                if mutation == "duplicate_key":
                    data = data.replace(b'{"schema":', b'{"kind":"plan","schema":', 1)
                ledger.write_bytes(data)
                with self.subTest(mutation=mutation):
                    self.assertEqual(cli("show", pipeline, "--json", *opts).returncode, 2)
                    self.assertEqual(ledger.read_bytes(), data)
            ledger.write_bytes(before)
            changed = text.replace('"job.py", "python"', '"job.py", "changed"')
            pipeline.write_text(changed, encoding="utf-8")
            self.assertNotEqual(changed, text)
            self.assertEqual(cli("show", pipeline, "--json", *opts).returncode, 2)
            self.assertEqual(ledger.read_bytes(), before)
            print("RETRY_LEDGER_EVIDENCE " + json.dumps({
                "persistent_jsonl_files": 1, "persistent_json_files": 0,
                "attempts": 3, "diagnoses": 2, "final_retry_executed": 3,
                "original_pipeline_steps": 5, "real_erroroadrunner": True,
                "archived_segments": 2, "expanded_bytes": len(expanded),
                "compacted_bytes": len(final_packed),
            }, sort_keys=True), flush=True)

    def test_real_checkpoint_replay_rejects_unverified_skip(self):
        # The existing RFP lane supplies canonical ONTO and cli_args checkouts.
        # Normal pytest runs without those explicit sources do not claim coverage.
        import runpy
        from hashlib import sha256
        from nagoyaction import (checkpoint_input_identity, pipeline_diagram_data,
                                 pipeline_execution_conformance, pipeline_step_ids, restore_checkpoint)

        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real checkpoint replay is exercised by the RFP CI lane")
        onto_source = os.environ.get("RFP_ONTO_SOURCE")
        self.assertTrue(onto_source, "missing pinned ONTO source")
        onto = runpy.run_path(onto_source)
        cli = runpy.run_path(str(Path(source).resolve().parent / "vendor/cli_args.py"))
        cccc = na._link_provider("makimonolib/_cacherecycle")
        ghi = na._link_provider("gh_identity")
        self.assertIsNotNone(cccc)
        self.assertIsNotNone(ghi)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = (
                "from pathlib import Path\nimport sys\n"
                "if sys.argv[1] == 'build':\n"
                "    Path('state.bin').write_bytes(b'checkpoint')\n"
                "else:\n"
                "    Path('result.bin').write_bytes(Path('state.bin').read_bytes() + b'!')\n"
            ).encode()
            def git(workspace, *args):
                return subprocess.run(["git", "-C", str(workspace), *args],
                                      check=True, capture_output=True, text=True).stdout.strip()

            def commit(workspace, message):
                git(workspace, "add", ".")
                git(workspace, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", message)

            def setup(name):
                workspace = root / name
                workspace.mkdir()
                git(workspace, "init", "-q", "--object-format=sha1")
                (workspace / "tool.py").write_bytes(original)
                commit(workspace, "initial " + name)
                return {"name": "checkpoint-demo", "_root": workspace, "step": [
                    {"name": "build", "run": [sys.executable, "-E", "-s", "-S", "tool.py", "build"],
                     "outputs": ["state.bin"]},
                    {"name": "finish", "run": [sys.executable, "-E", "-s", "-S", "tool.py", "finish"],
                     "outputs": ["result.bin"]}]}
            seen = []
            def runner(argv, *, cwd, check):
                seen.append((cwd.name, argv[-1]))
                env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
                env.update({k: str(cwd) for k in ("HOME", "USERPROFILE", "TMP", "TEMP", "TMPDIR")})
                return cli["run_command_bytes"](
                    cli["Command"](tuple(argv)), cwd=cwd, env=cli["build_env"](env, inherit=False),
                    stdin=b"", timeout=10, max_output_bytes=4096)
            def verify(plan, records, verified=()):
                return pipeline_execution_conformance(
                    plan, records, graph_factory=onto["Graph"],
                    compare=onto["execution_conformance"], verified_restorations=verified)

            base = setup("baseline")
            baseline = []
            base_plan = json.loads(na.show(base, json_output=True))
            # The caller owns this private fixture's one-file closure and fixed
            # isolated runner. This is not a production environment fingerprint.
            inputs = {"ghi": ghi, "paths": ["tool.py"],
                      "runtime_sha256": sha256(Path(sys.executable).read_bytes()).hexdigest(),
                      "contract_sha256": sha256(b"offline fixture; isolated runner v1").hexdigest()}
            baseline_identity = checkpoint_input_identity(base_plan, "build", **inputs)
            self.assertEqual(na.run(base, quiet=True, records=baseline, runner=runner), 0)
            self.assertEqual(checkpoint_input_identity(base_plan, "build", **inputs),
                             baseline_identity)
            self.assertTrue(verify(base_plan, baseline)["passed"])
            ids = pipeline_step_ids(base_plan)
            self.assertEqual(list(ids.values()),
                             [node["id"] for node in pipeline_diagram_data(base_plan)["nodes"]])
            data = (base["_root"] / "state.bin").read_bytes()
            expected = {"key": sha256(b"fixture-checkpoint").hexdigest(),
                        "sha256": sha256(data).hexdigest(), "size": len(data)}
            cache = cccc.BinaryCache(root / "cache", max_bytes=4096)
            replay = setup("replay")
            workspace = replay["_root"]
            (workspace / "unrelated.txt").write_text("changed outside declared scope")
            commit(workspace, "unrelated change")
            plan = json.loads(na.show(replay, json_output=True))
            observed = checkpoint_input_identity(plan, "build", **inputs)
            self.assertNotEqual(observed["commit_sha"], baseline_identity["commit_sha"])
            self.assertEqual(observed["identity"], baseline_identity["identity"])

            def restore(record=baseline[0], **overrides):
                options = {**inputs, "baseline_identity": baseline_identity, **overrides}
                return restore_checkpoint(plan, record, cache=cache, expected=expected, **options)

            with self.assertRaises(KeyError):
                restore()
            self.assertFalse((replay["_root"] / "state.bin").exists())
            cache[expected["key"]] = b"X" * len(data)
            with self.assertRaises(cccc.IntegrityError):
                restore()
            self.assertFalse((workspace / "state.bin").exists())
            cache[expected["key"]] = data
            for change in ({"runtime_sha256": "a" * 64}, {"contract_sha256": "b" * 64},
                           {"baseline_identity": None}, {"paths": ["unrelated.txt"]}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    restore(**change)
                self.assertFalse((workspace / "state.bin").exists())
            # Identical committed bytes and cache contents are insufficient if
            # the declared execution plan changes. Use real expanded plans, not
            # hand-crafted receipt fields, and do not execute the altered plan.
            changed_output = copy.deepcopy(replay)
            changed_output["step"][0]["outputs"] = ["other-state.bin"]
            changed_suffix = copy.deepcopy(replay)
            changed_suffix["step"][1]["run"][-1] = "different-finish"
            for changed in (changed_output, changed_suffix):
                changed_plan = json.loads(na.show(changed, json_output=True))
                self.assertNotEqual(changed_plan, plan)
                with self.subTest(plan=changed_plan), self.assertRaisesRegex(
                        ValueError, "input identity differs"):
                    restore_checkpoint(changed_plan, baseline[0], cache=cache,
                                       expected=expected, baseline_identity=baseline_identity,
                                       **inputs)
                self.assertFalse((workspace / "state.bin").exists())
                self.assertFalse((workspace / "other-state.bin").exists())
                self.assertFalse(list(workspace.glob(".checkpoint-*")))
                self.assertEqual(cache.restore_verified(expected["key"],
                                 sha256=expected["sha256"], size=expected["size"]), data)

            # A pre-existing identical file is not evidence of a verified
            # restoration and must never be overwritten or accepted as one.
            target = workspace / "state.bin"
            target.write_bytes(data)
            with self.assertRaises(FileExistsError):
                restore()
            self.assertEqual(target.read_bytes(), data)
            target.unlink()
            self.assertFalse(list(workspace.glob(".checkpoint-*")))

            tool = workspace / "tool.py"
            tool.write_bytes(original + b"# changed worktree\n")
            with self.assertRaisesRegex(ValueError, "worktree bytes"):
                restore()
            self.assertFalse((workspace / "state.bin").exists())
            commit(workspace, "changed input")
            with self.assertRaisesRegex(ValueError, "input identity differs"):
                restore()
            self.assertFalse((workspace / "state.bin").exists())
            tool.write_bytes(original)
            commit(workspace, "restore input")
            if os.name != "nt":
                mode = tool.stat().st_mode
                tool.chmod(mode | 0o100)
                with self.assertRaisesRegex(ValueError, "worktree mode"):
                    restore()
                tool.chmod(mode)
            tool.unlink()
            if os.name != "nt":
                tool.symlink_to(base["_root"] / "tool.py")
                with self.assertRaisesRegex(ValueError, "symlink"):
                    restore()
                tool.unlink()
            with self.assertRaises(FileNotFoundError):
                restore()
            tool.write_bytes(original)
            self.assertFalse((workspace / "state.bin").exists())
            restored, verified = restore()
            self.assertEqual(verified, ids["build"])
            self.assertEqual(restored["baseline_commit_sha"], baseline_identity["commit_sha"])
            self.assertEqual(restored["replay_commit_sha"], git(workspace, "rev-parse", "HEAD"))
            self.assertEqual(restored["scope_sha256"], baseline_identity["identity"]["scope_sha256"])
            with self.assertRaises(FileExistsError):
                restore()
            suffix = []
            self.assertEqual(na.run(replay, start="finish", quiet=True, runner=runner, records=suffix), 0)
            self.assertEqual((replay["_root"] / "result.bin").read_bytes(),
                             (base["_root"] / "result.bin").read_bytes())
            self.assertEqual(seen, [("baseline", "build"), ("baseline", "finish"), ("replay", "finish")])
            report = verify(plan, [restored, *suffix], [verified])
            self.assertTrue(report["passed"], report)
            self.assertEqual(report["observations"], [
                {"id": ids["build"], "status": "restored"},
                {"id": ids["finish"], "status": "completed"}])
            # Even a successful suffix with identical output cannot prove the skipped prerequisite.
            incomplete = verify(plan, suffix)
            self.assertFalse(incomplete["passed"])
            self.assertEqual(incomplete["missing_ids"], [ids["build"]])
            self.assertIn("prerequisites_unsatisfied", [f["kind"] for f in incomplete["findings"]])
            forged = verify(plan, [restored, *suffix])
            self.assertFalse(forged["passed"])
            self.assertIn("unverified_restoration", [f["kind"] for f in forged["findings"]])
            wrong = {**baseline[0], "argv": ["other"]}
            with self.assertRaisesRegex(ValueError, "command differs"):
                verify(plan, [wrong, *suffix])
            failed = {**baseline[0], "returncode": 7}
            with self.assertRaisesRegex(ValueError, "successful baseline"):
                restore(failed)
            self.assertEqual((base["_root"] / "tool.py").read_bytes(), original)
            self.assertEqual((replay["_root"] / "tool.py").read_bytes(), original)
            self.assertEqual((base["_root"] / "state.bin").read_bytes(), data)
            self.assertFalse(list(replay["_root"].glob(".checkpoint-*")))



    def test_real_declared_relocation_suite(self):
        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real factor suite is exercised by the RFP CI lane")
        xp = Path(source).resolve()
        cli = xp.parent / "vendor/cli_args.py"
        saka = os.environ.get("RFP_SAKA_SOURCE")
        self.assertTrue(saka, "missing pinned SakAnalytics source")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            provider = root / "provider.py"
            entry = root / "caller.py"
            config = root / "suite.toml"
            original = "def calculate(): return 42\n"
            clean = "import provider\nprint(provider.calculate())\n"
            provider.write_text(original, encoding="utf-8")
            entry.write_text(clean, encoding="utf-8")
            manifest = (
                'entry = "caller.py"\nseed = 42\nmax_order = 3\ncombination_count = 4\n'
                '[files]\n"provider.py" = "provider.py"\n"caller.py" = "caller.py"\n'
                '[factors.module.files]\n"provider.py" = "probe_module.py"\n'
                '[factors.module.python_renames."caller.py"]\nprovider = "probe_module"\n'
                '[factors.function.python_renames."provider.py"]\ncalculate = "probe_fn"\n'
                '[factors.function.python_renames."caller.py"]\ncalculate = "probe_fn"\n'
                '[factors.cwd]\ncandidate_cwd = "workspace"\n')
            cmd = [sys.executable, "-S", str(Path(na.__file__).resolve()), "relocation",
                   str(config), "--root", tmp, "--xprobe-source", str(xp), "--cli-args-source", str(cli), "--saka-source", saka]

            def invoke(text, code):
                config.write_text(text, encoding="utf-8")
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                if code == 2:
                    self.assertIn("nagoyaction-relocation-error/1", result.stderr)
                    return None
                return json.loads(result.stdout)

            config.write_text(manifest, encoding="utf-8")
            missing = subprocess.run(cmd[:-2], capture_output=True, text=True, timeout=90)
            self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)
            self.assertIn("nagoyaction-relocation-error/1", missing.stderr)
            full = invoke(manifest, 0)
            self.assertTrue(full["passed"])
            self.assertTrue(full["complete"])
            self.assertEqual(full["executed_count"], 7)
            self.assertEqual(full["plan"]["candidate_total"], 7)
            self.assertTrue(all(row["status"] == "pass" for row in full["results"]))
            sample = invoke(manifest.replace("combination_count = 4", "combination_count = 1"), 1)
            self.assertEqual(sample["status"], "incomplete")
            self.assertEqual(sample["executed_count"], 4)
            self.assertEqual(sample["plan"]["candidate_total"], 7)
            self.assertEqual(sample["plan"]["cases"], full["plan"]["cases"][:4])
            self.assertFalse(sample["passed"])

            hidden = clean + "print(getattr(provider, 'calculate')())\n"
            entry.write_text(hidden, encoding="utf-8")
            stale = invoke(manifest, 1)
            self.assertTrue(stale["complete"])
            self.assertEqual(stale["status"], "failed")
            for row in stale["results"]:
                expected = "relocated_failed" if "function" in row["factors"] else "pass"
                self.assertEqual(row["status"], expected, row)
            self.assertEqual(entry.read_text(encoding="utf-8"), hidden)
            self.assertEqual(provider.read_text(encoding="utf-8"), original)
            self.assertFalse((root / "probe_module.py").exists())
            entry.write_text(clean + "raise RuntimeError('baseline')\n", encoding="utf-8")
            baseline = invoke(manifest, 1)
            self.assertEqual(baseline["status"], "baseline_failed")
            self.assertEqual(baseline["executed_count"], 1)
            self.assertFalse(baseline["complete"])
            entry.write_text(clean, encoding="utf-8")
            invoke(manifest.replace("combination_count = 4", "combination_count = 64")
                   + '[factors.duplicate.python_renames."caller.py"]\ncalculate = "probe_other"\n', 2)
            self.assertEqual(entry.read_text(encoding="utf-8"), clean)


    def test_real_file_removal_combination_detects_shared_fallback(self):
        # Existing CI stages the actual providers for both supported runtimes.
        # Use the dictionary API directly, without a TOML/JSON manifest file.
        import hashlib
        import runpy

        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real removal suite is exercised by the RFP CI lane")
        xp_path = Path(source).resolve()
        saka_path = os.environ.get("RFP_SAKA_SOURCE")
        self.assertTrue(saka_path, "missing pinned SakAnalytics source")
        xp = runpy.run_path(str(xp_path))
        cli = runpy.run_path(str(xp_path.parent / "vendor/cli_args.py"))
        saka = cli["load_vendored"]("_nagoya_real_removal_metrics", saka_path)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            originals = {
                "tool.py": b"from pathlib import Path\n"
                           b"root = Path(__file__).parent\n"
                           b"for name in ('a.txt', 'b.txt'):\n"
                           b"    path = root / name\n"
                           b"    if path.is_file():\n"
                           b"        print(path.read_text(), end='')\n"
                           b"        break\n"
                           b"else:\n"
                           b"    raise FileNotFoundError('no declared input remains')\n",
                "a.txt": b"42\n", "b.txt": b"42\n",
            }
            for name, raw in originals.items():
                (root / name).write_bytes(raw)
            manifest = {
                "entry": "tool.py", "files": {name: name for name in originals},
                "seed": 42, "max_order": 2, "combination_count": 1,
                "factors": {"a": {"delete_files": ["a.txt"]},
                            "b": {"delete_files": ["b.txt"]}},
            }
            report = na.relocation_suite(
                root, manifest, planner=xp["relocation_factor_cases"],
                count_candidates=saka.combination_space_size,
                probe=xp["relocation_probe"], command=cli["Command"],
                run_bytes=cli["run_command_bytes"], build_env=cli["build_env"])
            self.assertEqual(report["status"], "failed")
            self.assertFalse(report["passed"])
            self.assertTrue(report["complete"])
            self.assertTrue(report["evidence_inventory"]["complete"])
            self.assertEqual(report["executed_count"], 3)
            rows = {row["id"]: row for row in report["results"]}
            self.assertEqual(set(rows), {"a", "b", "a+b"})
            baseline = hashlib.sha256(b"42\n").hexdigest()
            for ident, removed in (("a", ["a.txt"]), ("b", ["b.txt"]),
                                    ("a+b", ["a.txt", "b.txt"])):
                with self.subTest(ident=ident):
                    result = rows[ident]["report"]
                    self.assertEqual(result["schema"], "xprobe-deletion/1")
                    self.assertEqual(result["deleted_files"], removed)
                    self.assertEqual(result["mutation_plan"]["files_removed"], len(removed))
                    self.assertTrue(result["candidate_attempted"])
                    self.assertEqual(result["baseline_sha256"], baseline)
                    self.assertEqual(len(result["observations"]), 2)
                    self.assertEqual(result["observations"][0]["returncode"], 0)
                    if ident == "a+b":
                        self.assertEqual(rows[ident]["status"], "deletion_failed")
                        self.assertIsNone(result["candidate_sha256"])
                        self.assertEqual(result["observations"][1]["returncode"], 1)
                        self.assertEqual(result["error_type"], "CalledProcessError")
                    else:
                        self.assertEqual(rows[ident]["status"], "pass")
                        self.assertEqual(result["candidate_sha256"], baseline)
                        self.assertEqual(result["observations"][1]["returncode"], 0)
            self.assertEqual({name: (root / name).read_bytes() for name in originals}, originals)




    def test_real_suite_rejects_input_drift_with_equal_output(self):
        import runpy

        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real snapshot consistency is exercised by the RFP CI lane")
        xp_path = Path(source).resolve()
        saka_path = os.environ.get("RFP_SAKA_SOURCE")
        self.assertTrue(saka_path, "missing pinned SakAnalytics source")
        xp = runpy.run_path(str(xp_path))
        cli = runpy.run_path(str(xp_path.parent / "vendor/cli_args.py"))
        saka = cli["load_vendored"]("_nagoya_real_snapshot_metrics", saka_path)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            originals = {"tool.py": b"print(42)\n", "a.txt": b"first", "b.txt": b"other"}
            for name, raw in originals.items():
                (root / name).write_bytes(raw)
            calls, trials = [], []

            def probe(*args, **kwargs):
                if trials:
                    # Model an independent source edit between trials.
                    (root / "a.txt").write_bytes(b"changed")
                receipt = xp["relocation_probe"](*args, **kwargs)
                trials.append(receipt)
                return receipt

            def run_bytes(*args, **kwargs):
                calls.append(1)
                return cli["run_command_bytes"](*args, **kwargs)

            report = na.relocation_suite(
                root, {"entry": "tool.py", "files": {name: name for name in originals},
                       "factors": {"a": {"delete_files": ["a.txt"]},
                                   "b": {"delete_files": ["b.txt"]}},
                       "seed": 42, "max_order": 2, "combination_count": 1},
                planner=xp["relocation_factor_cases"],
                count_candidates=saka.combination_space_size, probe=probe,
                command=cli["Command"], run_bytes=run_bytes, build_env=cli["build_env"])
            self.assertEqual(report["status"], "baseline_changed")
            self.assertFalse(report["passed"])
            self.assertFalse(report["complete"])
            self.assertEqual(report["evidence_inventory"]["missing"], ["a+b"])
            self.assertEqual(len(calls), 4)
            self.assertEqual(len(trials), 2)
            self.assertEqual([row["status"] for row in report["results"]], ["pass", "pass"])
            reference, different = (report["baseline_drift"][key]
                                    for key in ("reference", "different"))
            self.assertEqual(reference["sha256"], different["sha256"])
            self.assertNotEqual(reference["snapshot_sha256"], different["snapshot_sha256"])
            for record, receipt in zip((reference, different), trials):
                self.assertEqual(record["snapshot_sha256"], receipt["baseline_snapshot_sha256"])
            self.assertEqual((root / "tool.py").read_bytes(), originals["tool.py"])
            self.assertEqual((root / "b.txt").read_bytes(), originals["b.txt"])
            self.assertEqual((root / "a.txt").read_bytes(), b"changed")

    def test_real_statement_removal_combination_detects_shared_binding(self):
        import runpy

        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real statement removal suite is exercised by the RFP CI lane")
        xp_path = Path(source).resolve()
        saka_path = os.environ.get("RFP_SAKA_SOURCE")
        self.assertTrue(saka_path, "missing pinned SakAnalytics source")
        xp = runpy.run_path(str(xp_path))
        cli = runpy.run_path(str(xp_path.parent / "vendor/cli_args.py"))
        saka = cli["load_vendored"]("_nagoya_real_statement_metrics", saka_path)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = (b"from math import floor as first\n"
                   b"def second(value):\n    return int(value)\n"
                   b"print((globals().get('first') or globals()['second'])(42.5))\n")
            (root / "tool.py").write_bytes(raw)
            report = na.relocation_suite(
                root, {"entry": "tool.py", "files": {"tool.py": "tool.py"},
                       "factors": {
                           "a": {"python_import_deletions": {"tool.py": ["first"]}},
                           "b": {"python_deletions": {"tool.py": ["second"]}}},
                       "seed": 42, "max_order": 2, "combination_count": 1},
                planner=xp["relocation_factor_cases"],
                count_candidates=saka.combination_space_size,
                probe=xp["relocation_probe"], command=cli["Command"],
                run_bytes=cli["run_command_bytes"], build_env=cli["build_env"])
            self.assertEqual(report["status"], "failed")
            self.assertTrue(report["complete"])
            self.assertEqual(report["executed_count"], 3)
            self.assertEqual([(r["id"], r["status"]) for r in report["results"]],
                             [("a", "pass"), ("b", "pass"), ("a+b", "deletion_failed")])
            for row in report["results"]:
                witness = row["report"]
                self.assertEqual(witness["mutation_plan"]["contents_changed"], 1)
                self.assertEqual(witness["mutation_plan"]["files_removed"], 0)
                self.assertEqual(witness["deleted_imports"] if "a" in row["factors"] else
                                 witness.get("deleted_imports", {}),
                                 {"tool.py": ["first"]} if "a" in row["factors"] else {})
                self.assertEqual(witness["deleted_definitions"],
                                 {"tool.py": ["second"]} if "b" in row["factors"] else {})
                self.assertEqual(len(witness["observations"]), 2)
            self.assertEqual((root / "tool.py").read_bytes(), raw)

    def test_real_cwd_factor_requires_distinct_logical_location(self):
        source = os.environ.get("RFP_XPROBE_SOURCE")
        if not source:
            self.skipTest("real cwd factor is exercised by the RFP CI lane")
        xp = Path(source).resolve()
        cli = xp.parent / "vendor/cli_args.py"
        saka = os.environ.get("RFP_SAKA_SOURCE")
        self.assertTrue(saka, "missing pinned SakAnalytics source")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = "print(42)\n"
            (root / "tool.py").write_text(script, encoding="utf-8")
            (root / "nested").mkdir()
            (root / "nested/tool.py").write_text(script, encoding="utf-8")
            config = root / "suite.toml"
            cmd = [sys.executable, "-S", str(Path(na.__file__).resolve()), "relocation",
                   str(config), "--root", tmp, "--xprobe-source", str(xp),
                   "--cli-args-source", str(cli), "--saka-source", saka]

            def invoke(entry, suite, code):
                declaration = f'entry = "{entry}"\ncwd = "workspace"\n'
                if not suite:
                    declaration += 'candidate_cwd = "entry"\n'
                declaration += f'[files]\n"{entry}" = "{entry}"\n'
                if suite:
                    declaration += '[factors.cwd]\ncandidate_cwd = "entry"\n'
                config.write_text(declaration, encoding="utf-8")
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                return json.loads(result.stdout)

            for suite in (False, True):
                with self.subTest(suite=suite):
                    alias = invoke("tool.py", suite, 1)
                    self.assertEqual(alias["status"], "incomplete" if suite else
                                     "insufficient_mutation")
                    if suite:
                        self.assertFalse(alias["complete"])
                        self.assertEqual(alias["results"][0]["status"], "insufficient_mutation")
                        alias = alias["results"][0]["report"]
                    self.assertEqual(alias["provider_status"], "pass")
                    self.assertTrue(alias["candidate_attempted"])
                    self.assertTrue(alias["execution_condition_plan"]["cwd_mode_changed"])
                    self.assertFalse(alias["execution_condition_plan"]["cwd_location_changed"])
                    self.assertEqual(alias["baseline_sha256"], alias["relocated_sha256"])

                    distinct = invoke("nested/tool.py", suite, 0)
                    self.assertEqual(distinct["status"], "pass")
                    if suite:
                        self.assertTrue(distinct["complete"])
                        distinct = distinct["results"][0]["report"]
                    self.assertTrue(distinct["execution_condition_plan"]["cwd_location_changed"])
                    self.assertEqual(distinct["baseline_sha256"], distinct["relocated_sha256"])
            self.assertEqual((root / "tool.py").read_text(encoding="utf-8"), script)
            self.assertEqual((root / "nested/tool.py").read_text(encoding="utf-8"), script)


if __name__ == "__main__":
    unittest.main()
