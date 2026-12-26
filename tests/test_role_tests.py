"""Real-provider role/proposition contracts, using explicitly synthetic evidence.

RFP_ONTO_SOURCE, RFP_PYTH_SOURCE and RFP_SAKA_SOURCE are verified source files
staged by the calling CI lane. No sibling discovery, downloads or fallback.
Optional RFP_XPROBE_SOURCE/RFP_DRA_SOURCE/RFP_TC_SOURCE exercise their actual
providers. An explicitly configured missing/broken provider must fail.
"""
from copy import deepcopy
from graphlib import CycleError
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

import tempfile

import nagoyaction as na
from nagoyalib import load_cli_args, load_json_structure
from nagoyalib.role_tests import checkout_scope_report, role_test_evidence, role_test_plan, role_test_report


FIXTURE = Path(__file__).parent / "fixtures" / "role_tests.toon"  # 📜 TOON original


class CheckoutScopeTests(unittest.TestCase):
    def setUp(self):
        self.scope = "candidate/fixture/run-1/attempt-1"
        self.declared = [
            {"id": "parity", "repository": "myon-bioinformatics/ONTO",
             "commit_sha": "a" * 40, "root_tree_sha": "b" * 40},
            {"id": "graph", "repository": "myon-bioinformatics/ONTO",
             "commit_sha": "c" * 40, "root_tree_sha": "d" * 40},
        ]

    def report(self, rows, **kwargs):
        return checkout_scope_report(
            self.declared, rows, expected_scope=self.scope,
            observed_scope=kwargs.get("scope", self.scope))

    def test_distinct_roles_for_one_repository_and_reordered_receipts(self):
        observed = deepcopy(self.declared)
        original = deepcopy(observed)
        report = self.report(observed)
        self.assertEqual(report, self.report(observed[::-1]))
        self.assertEqual(report["gate"], "passed")
        self.assertIs(report["all_matched"], True)
        self.assertEqual(report["verdicts"], {"graph": True, "parity": True})
        report["checks"][0]["observed"][0]["commit_sha"] = "e" * 40
        self.assertEqual(observed, original)
        self.assertEqual(self.declared, original)

    def test_missing_duplicate_and_unexpected_are_not_success(self):
        for rows, key in ((self.declared[:1], "missing"),
                          ([self.declared[0], *self.declared], "duplicates"),
                          ([*self.declared, dict(self.declared[0], id="other")], "unexpected")):
            with self.subTest(key=key):
                report = self.report(rows)
                self.assertEqual(report["gate"], "incomplete")
                self.assertIsNone(report["all_matched"])
                self.assertTrue(report["inventory"][key])
        partial = [dict(self.declared[0], root_tree_sha=None), self.declared[1]]
        report = self.report(partial)
        self.assertIsNone(report["verdicts"]["parity"])
        self.assertEqual(report["gate"], "incomplete")
        duplicate = self.report([*self.declared, dict(self.declared[0], commit_sha="e"*40)])
        self.assertEqual(duplicate["checks"][1]["state"], "ambiguous")
        self.assertIsNone(duplicate["verdicts"]["parity"])

    def test_known_mismatch_is_not_hidden_by_missing_other_evidence(self):
        for key, value in (("repository", "myon-bioinformatics/TaxOntOy"),
                           ("commit_sha", "e"*40), ("root_tree_sha", "e"*40)):
            with self.subTest(key=key):
                report = self.report([dict(self.declared[0], **{key: value})])
                self.assertEqual(report["gate"], "failed")
                self.assertIs(report["all_matched"], False)
                self.assertIs(report["verdicts"]["parity"], False)
                self.assertIsNone(report["verdicts"]["graph"])
        wrong = [dict(self.declared[0], commit_sha="e"*40, root_tree_sha=None)]
        self.assertIs(self.report(wrong)["all_matched"], False)

    def test_scope_and_malformed_identities_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "scope mismatch"):
            self.report(self.declared, scope=self.scope.replace("attempt-1", "attempt-2"))
        for rows in (None, [{**self.declared[0], "commit_sha": "main"}],
                     [{**self.declared[0], "root_tree_sha": "a"*39}],
                     [{**self.declared[0], "repository": "https://github.com/o/r"}],
                     [{**self.declared[0], "id": " parity"}],
                     [{**self.declared[0], "extra": True}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.report(rows)
        for declared in ([], [self.declared[0], self.declared[0]],
                         [dict(self.declared[0], commit_sha=None)]):
            with self.subTest(declared=declared), self.assertRaises(ValueError):
                checkout_scope_report(declared, [], expected_scope=self.scope,
                                      observed_scope=self.scope)

    def test_git_null_object_id_cannot_establish_checkout_identity(self):
        for key in ("commit_sha", "root_tree_sha"):
            rows = [dict(self.declared[0], **{key: "0" * 40}), self.declared[1]]
            with self.subTest(field=key):
                with self.assertRaises(ValueError):
                    checkout_scope_report(rows, rows, expected_scope=self.scope, observed_scope=self.scope)
                with self.assertRaises(ValueError):
                    self.report(rows)
                rows[0][key] = None
                self.assertEqual(self.report(rows)["gate"], "incomplete")

    def test_real_gh_identity_observes_local_checkout_roles(self):
        # Local fixture only: independently record the Git identities when
        # committing, then observe the actual checkouts using the locked GHI.
        ghi = na._link_provider("gh_identity")
        self.assertIsNotNone(ghi)
        cli = load_cli_args()
        lock = json.loads((Path(na.__file__).resolve().parent / "vendor.lock.json").read_text())
        entry = next(row for row in lock["files"] if row["destination"] == "vendor/gh_identity.py")
        self.assertEqual(ghi.git_blob_sha(Path(ghi.__file__).read_bytes()), entry["blob_sha"])

        def git(root, *args):
            return cli.run_command(cli.Command(("git", *args)), cwd=root,
                                   check=True, timeout=10).stdout.strip()

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            graph, parity = root / "graph", root / "parity"
            graph.mkdir()
            git(graph, "init", "-q", "--object-format=sha1")
            (graph / "tracked.py").write_text("value = 1\n", encoding="utf-8")
            git(graph, "add", "tracked.py")
            git(graph, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "first")
            old_commit, old_tree = git(graph, "rev-parse", "HEAD"), git(graph, "rev-parse", "HEAD^{tree}")
            git(root, "clone", "-q", "--no-hardlinks", str(graph), str(parity))
            (graph / "tracked.py").write_text("value = 2\n", encoding="utf-8")
            git(graph, "add", "tracked.py")
            git(graph, "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "second")
            new_commit, new_tree = git(graph, "rev-parse", "HEAD"), git(graph, "rev-parse", "HEAD^{tree}")
            url = "https://github.com/myon-bioinformatics/ONTO.git"
            git(graph, "remote", "add", "origin", url)
            git(parity, "remote", "set-url", "origin", url)

            self.declared = [
                dict(self.declared[0], commit_sha=old_commit, root_tree_sha=old_tree),
                dict(self.declared[1], commit_sha=new_commit, root_tree_sha=new_tree),
            ]

            def observe(identity, checkout):
                scope = ghi.git_scope_identity(checkout, paths=["tracked.py"])
                return {"id": identity, "repository": ghi.remote_repository(checkout)["full_name"],
                        "commit_sha": scope["commit_sha"], "root_tree_sha": scope["root_tree_sha"]}

            self.assertNotEqual(old_tree, new_tree)
            self.assertIs(self.report([observe("parity", parity), observe("graph", graph)])["all_matched"], True)
            wrong = self.report([observe("parity", graph), observe("graph", graph)])
            self.assertEqual(wrong["gate"], "failed")
            self.assertEqual(wrong["checks"][1]["fields"],
                             {"repository": True, "commit_sha": False, "root_tree_sha": False})


class RoleTestsIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        required = ("RFP_ONTO_SOURCE", "RFP_PYTH_SOURCE", "RFP_SAKA_SOURCE")
        if not any(name in os.environ for name in required):
            raise unittest.SkipTest("explicit ONTO/PythDRagoras/SakAnalytics sources not staged")
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            raise RuntimeError("incomplete required provider staging: " + ", ".join(missing))
        cls.cli = load_cli_args()
        onto = cls.cli.load_vendored("nagoya_role_tests_onto", os.environ[required[0]])
        pyth = cls.cli.load_vendored("nagoya_role_tests_pyth", os.environ[required[1]])
        saka = cls.cli.load_vendored("nagoya_role_tests_saka", os.environ[required[2]])
        cls.providers = {"graph_factory": onto.Graph,
                         "execution_conformance": onto.execution_conformance,
                         "compare_condition": pyth.compare_condition,
                         "conjunction": pyth.conjunction,
                         "weighted_proportion": saka.weighted_observed_proportion,
                         "density": saka.observed_density}

    def setUp(self):
        self.fixture = load_json_structure().parse_toon(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(self.fixture["kind"], "synthetic")
        self.plan = deepcopy(self.fixture["plan"])
        self.scope = self.fixture["scope"]

    def projected(self, plan=None):
        return role_test_plan(self.plan if plan is None else plan,
                              graph_factory=self.providers["graph_factory"])

    def evidence(self, plan=None):
        return {"schema": "nagoyaction-role-evidence/1", "scope": self.scope,
                "plan_sha256": self.projected(plan)["definition_sha256"],
                "observations": deepcopy(self.fixture["observations"])}

    def report(self, evidence=None, *, plan=None, **kwargs):
        plan = self.plan if plan is None else plan
        return role_test_report(plan, self.evidence(plan) if evidence is None else evidence,
                                expected_scope=self.scope, **self.providers, **kwargs)

    def optional_provider(self, variable, name):
        if variable not in os.environ:
            self.skipTest(variable + " not staged")
        if not os.environ[variable]:
            self.fail(variable + " was configured without a source")
        return self.cli.load_vendored(name, os.environ[variable])

    @staticmethod
    def observation(evidence, ident):
        return next(row for row in evidence["observations"] if row["id"] == ident)

    def test_all_success_counts_unique_propositions_not_tests_or_role_links(self):
        result = self.report()
        self.assertEqual(result["gate"], "passed")
        self.assertEqual(result["propositions"], {
            "receipt_complete": True, "contract_holds": True, "optional_visual": True})
        self.assertEqual(result["roles"], {"observe": True, "judge": True})
        self.assertEqual(result["status_counts"], {"passed": 5})
        self.assertEqual(len(result["evaluations"]), 4)
        self.assertEqual(result["metrics"]["counts"], {
            "numerator": 3, "denominator": 3, "total": 3, "inconclusive": 0, "rate": 1})
        self.assertEqual(result["required_metrics"]["counts"]["total"], 2)
        self.assertEqual(result["metrics"]["weighted"]["total"], 6)
        self.assertEqual(result["density"]["satisfied_propositions_per_role"]["rate"], 1.5)
        self.assertEqual(result["density"]["unit"], "unique_propositions/declared_role")

    def test_one_observation_keeps_independent_proposition_verdicts(self):
        self.plan["propositions"].append({
            "id": "receipt_fresh", "roles": ["observe"], "required": True, "weight": 0})
        receipt = next(row for row in self.plan["tests"] if row["id"] == "receipt")
        receipt["checks"].append({
            "proposition": "receipt_fresh",
            "condition": {"col": "fresh", "op": "==", "value": True}})
        for fresh, expected, gate in ((True, True, "passed"),
                                      (False, False, "failed"),
                                      (None, None, "incomplete")):
            with self.subTest(fresh=fresh):
                evidence = self.evidence()
                record = self.observation(evidence, "receipt")
                if fresh is not None:
                    record["facts"]["fresh"] = fresh
                report = self.report(evidence)
                self.assertEqual(len(evidence["observations"]), 5)
                self.assertEqual(sum(row["id"] == "receipt" for row in evidence["observations"]), 1)
                self.assertEqual(report["gate"], gate)
                self.assertIs(report["propositions"]["receipt_complete"], True)
                self.assertIs(report["propositions"]["receipt_fresh"], expected)
                self.assertEqual(
                    [(row["proposition"], row["verdict"]) for row in report["evaluations"]
                     if row["test"] == "receipt"],
                    [("receipt_complete", True), ("receipt_fresh", expected)])
        for duplicate in (False, True):
            with self.subTest(duplicate=duplicate):
                evidence = self.evidence()
                record = self.observation(evidence, "receipt")
                record["facts"]["fresh"] = True
                if duplicate:
                    evidence["observations"].append(deepcopy(record))
                else:
                    record["status"] = "failed"
                report = self.report(evidence)
                self.assertNotEqual(report["gate"], "passed")
                self.assertIsNone(report["propositions"]["receipt_complete"])
                self.assertIsNone(report["propositions"]["receipt_fresh"])

    def test_ready_layers_keep_required_prerequisites_before_high_weight_optional(self):
        result = self.projected()
        self.assertEqual(result["ready_layers"], [
            ["setup", "independent"], ["receipt", "optional"], ["join"]])
        self.assertEqual(result["required_tests"], ["independent", "join", "receipt", "setup"])
        self.assertGreater(result["priorities"]["optional"]["lower"],
                           result["priorities"]["receipt"]["upper"])

    def test_unknown_factor_retains_interval(self):
        priority = self.projected()["priorities"]["receipt"]
        self.assertEqual((priority["lower"], priority["upper"]), (4, 5))
        self.assertEqual(priority["unknown_factors"], ["evidence_gap"])
        self.assertIsNone(priority["factors"]["evidence_gap"])
        self.plan["tests"][2]["factors"].pop("evidence_gap")
        self.assertEqual(self.projected()["priorities"]["receipt"], priority)

    def test_locator_renames_change_definition_identity_not_priority(self):
        original = self.projected()
        self.plan["roles"][0]["functions"] = ["moved/renamed.py:other", "new/package.py:fixture"]
        self.plan["roles"][1]["functions"] = ["another.py:check"]
        renamed = self.projected()
        self.assertNotEqual(original["definition_sha256"], renamed["definition_sha256"])
        for key in ("ready_layers", "required_tests", "priorities"):
            self.assertEqual(original[key], renamed[key])
        self.assertEqual(renamed["basis"], "declared_bindings_and_priority_factors")

    def documents(self):
        """Producer documents (status + facts and the producer's own schema field), keyed by test."""
        return {row["id"]: {"schema": "sentinel-facts/v1", "status": row["status"], "facts": row["facts"]}
                for row in deepcopy(self.fixture["observations"])}

    def test_received_documents_bind_to_the_same_evidence(self):
        documents = self.documents()
        original = deepcopy(documents)
        evidence = role_test_evidence(self.plan, documents, scope=self.scope,
                                      graph_factory=self.providers["graph_factory"])
        self.assertEqual(evidence, self.evidence())
        self.assertEqual(documents, original)
        self.assertEqual(self.report(evidence)["gate"], "passed")

    def test_received_documents_keep_a_missing_test_missing(self):
        documents = self.documents()
        del documents["receipt"]
        evidence = role_test_evidence(self.plan, documents, scope=self.scope,
                                      graph_factory=self.providers["graph_factory"])
        report = self.report(evidence)
        self.assertEqual(report["gate"], "incomplete")
        self.assertIn("receipt", report["inventory"]["missing"])

    def test_received_documents_are_rejected_not_repaired(self):
        for mutate in (lambda d: d.update(undeclared=d["setup"]),
                       lambda d: d["setup"].pop("status"),
                       lambda d: d["setup"].update(status=0),
                       lambda d: d["setup"].update(facts=[]),
                       lambda d: d.update(setup="passed")):
            documents = self.documents()
            mutate(documents)
            with self.subTest(documents=sorted(documents)), self.assertRaises(ValueError):
                role_test_evidence(self.plan, documents, scope=self.scope,
                                   graph_factory=self.providers["graph_factory"])
        with self.assertRaises(ValueError):
            role_test_evidence(self.plan, list(self.documents().values()), scope=self.scope,
                               graph_factory=self.providers["graph_factory"])
        unknown = self.documents()
        unknown["setup"]["status"] = "exploded"
        with self.assertRaises(ValueError):  # the report owns the status vocabulary
            self.report(role_test_evidence(self.plan, unknown, scope=self.scope,
                                           graph_factory=self.providers["graph_factory"]))

    def role_report_cli(self, documents, *, plan=None, extra=()):
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "plan.json").write_text(json.dumps(self.plan if plan is None else plan), encoding="utf-8")
            observed = []
            for name, document in documents.items():
                (root / f"{name}.json").write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
                observed += ["--observation", f"{name}={root / (name + '.json')}"]
            sources = [arg for flag, variable in (("--onto-source", "RFP_ONTO_SOURCE"),
                                                  ("--pyth-source", "RFP_PYTH_SOURCE"),
                                                  ("--saka-source", "RFP_SAKA_SOURCE"))
                       for arg in (flag, os.environ[variable])]
            return subprocess.run(
                [sys.executable, "-S", str(Path(na.__file__).resolve()), "role-report", str(root / "plan.json"),
                 "--scope", self.scope, *observed, *sources, *extra],
                capture_output=True, text=True, check=False, timeout=60)

    def test_role_report_command_gates_on_received_documents(self):
        passed = self.role_report_cli(self.documents())
        self.assertEqual(passed.returncode, 0, passed.stderr)
        self.assertEqual(json.loads(passed.stdout), self.report())
        hung = self.documents()  # what a 🧊 hang looks like in Err-o-RoadRunner's sentinel-facts/v1
        hung["independent"] = {"schema": "sentinel-facts/v1", "status": "timed_out",
                               "facts": {"independent_ok": False, "hung": True, "verdict": "🧊",
                                         "waiting_on": ["futex_do_wait"], "again_failure_ratio": None}}
        failed = self.role_report_cli(hung)
        report = json.loads(failed.stdout)
        self.assertEqual((failed.returncode, report["gate"]), (1, "failed"))
        self.assertEqual(report["status_counts"]["timed_out"], 1)
        missing = self.documents()
        del missing["receipt"]
        incomplete = self.role_report_cli(missing)
        self.assertEqual((incomplete.returncode, json.loads(incomplete.stdout)["gate"]), (1, "incomplete"))

    def test_role_report_command_reads_and_writes_toon(self):
        """📜 TOON files in (plan and observations, read by Ironmate's parse_json_or_toon), --format toon out."""
        import subprocess, tempfile
        from nagoyalib import load_json_structure
        toon = load_json_structure()
        sources = [arg for flag, variable in (("--onto-source", "RFP_ONTO_SOURCE"),
                                              ("--pyth-source", "RFP_PYTH_SOURCE"),
                                              ("--saka-source", "RFP_SAKA_SOURCE"))
                   for arg in (flag, os.environ[variable])]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "plan.toon").write_text(toon.dump_toon(self.plan), encoding="utf-8")
            observed = []
            for name, document in self.documents().items():
                (root / f"{name}.toon").write_text(toon.dump_toon(document), encoding="utf-8")
                observed += ["--observation", f"{name}={root / (name + '.toon')}"]
            command = [sys.executable, "-S", str(Path(na.__file__).resolve()), "role-report", str(root / "plan.toon"),
                       "--scope", self.scope, *observed, *sources]
            as_json = subprocess.run(command, capture_output=True, text=True, check=False, timeout=60)
            self.assertEqual(as_json.returncode, 0, as_json.stderr)
            self.assertEqual(json.loads(as_json.stdout), self.report())
            as_toon = subprocess.run([*command, "--format", "toon"], capture_output=True, text=True, check=False,
                                     timeout=60)
            self.assertEqual((as_toon.returncode, toon.parse_toon(as_toon.stdout)), (0, self.report()))

    def role_report_stream(self, plan, observations, stdin, extra=()):
        import subprocess
        sources = [arg for flag, variable in (("--onto-source", "RFP_ONTO_SOURCE"),
                                              ("--pyth-source", "RFP_PYTH_SOURCE"),
                                              ("--saka-source", "RFP_SAKA_SOURCE"))
                   for arg in (flag, os.environ[variable])]
        return subprocess.run(
            [sys.executable, "-S", str(Path(na.__file__).resolve()), "role-report", plan, "--scope", self.scope,
             *(arg for item in observations for arg in ("--observation", item)), *sources, *extra],
            input=stdin, capture_output=True, text=True, check=False, timeout=60)

    def test_role_report_command_receives_without_files(self):
        """Inline JSON, and one stdin document that brings its own plan (as a producer pipes it)."""
        documents = self.documents()
        inline = self.role_report_stream(
            json.dumps(self.plan), [f"{name}={json.dumps(document, ensure_ascii=False)}"
                                    for name, document in documents.items()], None)
        self.assertEqual(inline.returncode, 0, inline.stderr)
        self.assertEqual(json.loads(inline.stdout), self.report())
        plan = {"schema": "nagoyaction-role-tests/1",
                "roles": [{"id": "wrapped_command", "functions": ["erroroadrunner.py:run_command"]}],
                "propositions": [{"id": "not_hung", "roles": ["wrapped_command"], "required": True, "weight": 1}],
                "tests": [{"id": "run", "checks": [{"proposition": "not_hung", "condition":
                           {"col": "hung", "op": "==", "value": False}}], "needs": [], "factors": {}}],
                "priority_weights": {}}
        for hung, code, gate in ((False, 0, "passed"), (True, 1, "failed"), (None, 1, "incomplete")):
            carried = {"schema": "sentinel-facts/v1", "status": "passed", "facts": {"hung": hung}, "plan": plan}
            with self.subTest(hung=hung):
                piped = self.role_report_stream("-", ["run=-"], json.dumps(carried))
                self.assertEqual((piped.returncode, json.loads(piped.stdout)["gate"]), (code, gate), piped.stderr)
        mixed = self.role_report_stream(json.dumps(plan), ["run=-"], json.dumps(
            {"status": "passed", "facts": {"hung": False}}))
        self.assertEqual(mixed.returncode, 0, mixed.stderr)
        for stdin in ("", "not json", json.dumps({"status": "passed", "facts": {}})):  # no plan arrives
            with self.subTest(stdin=stdin):
                broken = self.role_report_stream("-", ["run=-"], stdin)
                self.assertEqual((broken.returncode, broken.stdout), (2, ""))

    def test_role_report_command_writes_the_report_and_keeps_one_line(self):
        """--report PATH: the same report in the file, one 🎭 line in the log, the same exit code."""
        plan = {"schema": "nagoyaction-role-tests/1",
                "roles": [{"id": "wrapped_command", "functions": ["erroroadrunner.py:run_command"]}],
                "propositions": [{"id": "not_hung", "roles": ["wrapped_command"], "required": True, "weight": 1}],
                "tests": [{"id": "run", "checks": [{"proposition": "not_hung", "condition":
                           {"col": "hung", "op": "==", "value": False}}], "needs": [], "factors": {}}],
                "priority_weights": {}}
        with tempfile.TemporaryDirectory() as directory:
            for hung, code, line in ((False, 0, "🎭 ✅ passed · 🏁 passed 1 · not_hung ✅\n"),
                                     (True, 1, "🎭 ❌ failed · 🏁 passed 1 · not_hung ❌\n"),
                                     (None, 1, "🎭 ❔ incomplete · 🏁 passed 1 · not_hung ❔\n")):
                carried = json.dumps({"schema": "sentinel-facts/v1", "status": "passed", "facts": {"hung": hung},
                                      "plan": plan})
                with self.subTest(hung=hung):
                    path = Path(directory) / f"new-{hung}" / "role-report.json"  # the directory is made
                    written = self.role_report_stream("-", ["run=-"], carried, ("--report", str(path)))
                    self.assertEqual((written.returncode, written.stdout), (code, line), written.stderr)
                    printed = self.role_report_stream("-", ["run=-"], carried)
                    self.assertEqual((printed.returncode, path.read_text(encoding="utf-8")), (code, printed.stdout))
            timed_out = json.dumps({"status": "timed_out", "facts": {"hung": True}, "plan": plan})
            path = Path(directory) / "timed-out.json"
            written = self.role_report_stream("-", ["run=-"], timed_out, ("--report", str(path)))
            self.assertEqual((written.returncode, written.stdout),
                             (1, "🎭 ❌ failed · 🏁 timed_out 1 · not_hung ❌\n"))
            several = self.role_report_cli(self.documents(), extra=("--report", str(path)))  # tests are named
            report = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual((several.returncode, report), (0, self.report()), several.stderr)
            self.assertTrue(several.stdout.startswith("🎭 ✅ passed · 🏁 passed "), several.stdout)
            self.assertEqual(several.stdout.rstrip("\n").split(" · ")[2:],
                             [f"{row['test']}/{row['proposition']} ✅" for row in report["evaluations"]])
            blocked = Path(directory) / "timed-out.json" / "role-report.json"  # a file is in the way
            refused = self.role_report_stream("-", ["run=-"], timed_out, ("--report", str(blocked)))
            self.assertEqual((refused.returncode, refused.stdout), (2, ""))
            self.assertEqual(json.loads(refused.stderr)["schema"], "nagoyaction-role-report-error/1")

    def test_role_report_command_fails_closed_on_bad_input(self):
        for documents, extra in ((dict(self.documents(), undeclared={"status": "passed", "facts": {}}), ()),
                                 (self.documents(), ("--observation", "setup=/nonexistent.json")),
                                 (self.documents(), ("--observation", "setup")),
                                 (self.documents(), ("--pyth-source", "/nonexistent/conditions.py"))):
            with self.subTest(extra=extra):
                result = self.role_report_cli(documents, extra=extra)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertEqual(json.loads(result.stderr)["schema"], "nagoyaction-role-report-error/1")
        # A condition provider without the three-valued conjunction cannot gate: no local substitute.
        with tempfile.TemporaryDirectory() as directory:
            older = Path(directory) / "conditions.py"
            older.write_text("def compare_condition(facts, condition):\n    return True\n", encoding="utf-8")
            result = self.role_report_cli(self.documents(), extra=("--pyth-source", str(older)))
            self.assertEqual((result.returncode, result.stdout), (2, ""))
            self.assertEqual(json.loads(result.stderr)["schema"], "nagoyaction-role-report-error/1")

    def test_required_false_is_failure_even_when_every_process_passed(self):
        evidence = self.evidence()
        self.observation(evidence, "join")["facts"]["accepted"] = False
        result = self.report(evidence)
        self.assertEqual(result["status_counts"], {"passed": 5})
        self.assertEqual(result["gate"], "failed")
        self.assertIs(result["propositions"]["contract_holds"], False)

    def test_required_zero_weight_still_gates(self):
        self.plan["propositions"][1]["weight"] = 0
        evidence = self.evidence()
        self.observation(evidence, "join")["facts"]["accepted"] = False
        result = self.report(evidence)
        self.assertEqual(result["metrics"]["weighted"]["rate"], 1)
        self.assertEqual(result["gate"], "failed")
        self.assertEqual(result["required_metrics"]["counts"]["total"], 2)

    def test_optional_false_stays_visible_without_negating_required_obligations(self):
        evidence = self.evidence()
        self.observation(evidence, "optional")["facts"]["visible"] = False
        result = self.report(evidence)
        self.assertEqual(result["gate"], "passed")
        self.assertIs(result["propositions"]["optional_visual"], False)
        self.assertIs(result["roles"]["judge"], False)
        self.assertEqual(result["required_metrics"]["counts"]["rate"], 1)
        self.assertEqual(result["metrics"]["counts"]["numerator"], 2)

    def test_missing_required_observation_is_unknown(self):
        evidence = self.evidence()
        evidence["observations"] = [row for row in evidence["observations"] if row["id"] != "join"]
        result = self.report(evidence)
        self.assertEqual(result["inventory"]["missing"], ["join"])
        self.assertEqual(result["gate"], "incomplete")
        self.assertIsNone(result["propositions"]["contract_holds"])
        self.assertEqual(result["metrics"]["counts"]["inconclusive"], 1)
        self.assertEqual(result["metrics"]["count_coverage"], 2 / 3)

    def test_missing_optional_observation_is_not_a_success(self):
        evidence = self.evidence()
        evidence["observations"] = [row for row in evidence["observations"] if row["id"] != "optional"]
        result = self.report(evidence)
        self.assertEqual(result["gate"], "passed")
        self.assertFalse(result["inventory"]["complete"])
        self.assertIsNone(result["propositions"]["optional_visual"])
        self.assertEqual(result["metrics"]["counts"]["inconclusive"], 1)

    def test_duplicate_observation_does_not_inflate_satisfied_count(self):
        evidence = self.evidence()
        evidence["observations"].append(deepcopy(self.observation(evidence, "join")))
        result = self.report(evidence)
        self.assertEqual(result["inventory"]["duplicates"], ["join"])
        self.assertEqual(result["status_counts"], {"passed": 6})
        self.assertEqual(result["metrics"]["counts"]["total"], 3)
        self.assertEqual(result["metrics"]["counts"]["numerator"], 2)
        self.assertIsNone(result["propositions"]["contract_holds"])
        self.assertEqual(result["gate"], "incomplete")

    def test_duplicate_setup_cannot_certify_dependent_propositions(self):
        evidence = self.evidence()
        evidence["observations"].append(deepcopy(self.observation(evidence, "setup")))
        result = self.report(evidence)
        self.assertEqual(result["gate"], "incomplete")
        self.assertEqual(result["propositions"], {
            "receipt_complete": None, "contract_holds": None, "optional_visual": None})
        self.assertEqual(result["metrics"]["counts"]["numerator"], 0)
        self.assertIsNone(result["metrics"]["counts"]["rate"])

    def test_unexpected_id_invalidates_inventory_without_creating_a_proposition(self):
        evidence = self.evidence()
        evidence["observations"].append({"id": "unplanned", "status": "passed", "facts": {}})
        result = self.report(evidence)
        self.assertEqual(result["inventory"]["unexpected"], ["unplanned"])
        self.assertEqual(result["gate"], "incomplete")
        self.assertEqual(result["metrics"]["counts"]["total"], 3)
        self.assertEqual(set(result["propositions"]), {"receipt_complete", "contract_holds", "optional_visual"})

    def test_wrong_scope_or_plan_hash_is_rejected(self):
        for key, value in (("scope", "synthetic/role-tests/run-1/attempt-2"),
                           ("plan_sha256", "0" * 64)):
            with self.subTest(key=key):
                evidence = self.evidence()
                evidence[key] = value
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    self.report(evidence)
        evidence = self.evidence()
        self.plan["priority_weights"]["impact"] = 4
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            self.report(evidence)

    def test_failed_independent_branch_preserves_completed_other_branch(self):
        evidence = self.evidence()
        self.observation(evidence, "independent")["status"] = "failed"
        self.observation(evidence, "join")["status"] = "blocked"
        result = self.report(evidence)
        self.assertEqual(result["gate"], "failed")
        self.assertEqual(result["status_counts"], {"blocked": 1, "failed": 1, "passed": 3})
        self.assertIn("test/receipt", result["conformance"]["satisfied_ids"])
        self.assertIn("test/optional", result["conformance"]["satisfied_ids"])
        self.assertIsNone(result["propositions"]["receipt_complete"])
        self.assertIsNone(result["propositions"]["contract_holds"])
        self.assertIs(result["propositions"]["optional_visual"], True)

    def test_downstream_claim_before_prerequisites_does_not_pass(self):
        evidence = self.evidence()
        evidence["observations"].insert(0, evidence["observations"].pop())
        result = self.report(evidence)
        self.assertEqual(result["gate"], "incomplete")
        self.assertIsNone(result["propositions"]["contract_holds"])
        self.assertIn("prerequisites_unsatisfied", {f["kind"] for f in result["conformance"]["findings"]})

    def test_blocked_cancelled_skipped_not_run_are_distinct_unknowns(self):
        for status in ("blocked", "cancelled", "skipped", "not_run"):
            with self.subTest(status=status):
                evidence = self.evidence()
                self.observation(evidence, "join")["status"] = status
                result = self.report(evidence)
                self.assertEqual(result["gate"], "incomplete")
                self.assertEqual(result["status_counts"][status], 1)
                self.assertIsNone(result["propositions"]["contract_holds"])

    def test_required_timeout_remains_failure(self):
        evidence = self.evidence()
        self.observation(evidence, "join")["status"] = "timed_out"
        result = self.report(evidence)
        self.assertEqual(result["gate"], "failed")
        self.assertEqual(result["status_counts"]["timed_out"], 1)

    def test_null_fact_and_missing_fact_are_unknown_not_false(self):
        for facts in ({}, {"accepted": None}):
            with self.subTest(facts=facts):
                evidence = self.evidence()
                self.observation(evidence, "join")["facts"] = facts
                result = self.report(evidence)
                self.assertIsNone(result["propositions"]["contract_holds"])
                self.assertEqual(result["gate"], "incomplete")

    def test_invalid_condition_value_is_not_silently_missing(self):
        evidence = self.evidence()
        self.observation(evidence, "join")["facts"]["accepted"] = 1
        with self.assertRaisesRegex(ValueError, "incompatible types"):
            self.report(evidence)

    def test_restore_requires_independent_verified_identity(self):
        evidence = self.evidence()
        self.observation(evidence, "setup")["status"] = "restored"
        self.assertEqual(self.report(evidence)["gate"], "incomplete")
        self.assertEqual(self.report(evidence, verified_restorations=["setup"])["gate"], "passed")
        for invalid in ("setup", b"setup", {"setup"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.report(evidence, verified_restorations=invalid)

    def test_unchecked_required_proposition_remains_uncovered(self):
        self.plan["tests"][-1]["checks"] = []
        result = self.report()
        self.assertEqual(result["uncovered_propositions"], ["contract_holds"])
        self.assertEqual(result["gate"], "incomplete")
        self.assertIsNone(result["propositions"]["contract_holds"])

    def test_unknown_prerequisite_and_dependency_cycle_are_rejected(self):
        self.plan["tests"][0]["needs"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unknown prerequisite"):
            self.projected()
        self.plan["tests"][0]["needs"] = ["join"]
        with self.assertRaises(CycleError):
            self.projected()

    def test_duplicate_definition_and_invalid_factors_are_rejected(self):
        original = deepcopy(self.plan)
        self.plan["propositions"].append(deepcopy(self.plan["propositions"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.projected()
        for value in (-1, 1.1, True, float("inf"), float("nan")):
            self.plan = deepcopy(original)
            self.plan["tests"][0]["factors"]["impact"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.projected()

    def test_seeded_scope_fault_is_observed_by_real_xprobe(self):
        xprobe = self.optional_provider("RFP_XPROBE_SOURCE", "nagoya_role_tests_xprobe")
        source = json.dumps(self.evidence(), ensure_ascii=False, sort_keys=True)

        def accepts(text):
            try:
                result = self.report(json.loads(text))
            except ValueError:
                return False
            return result["gate"] == "passed"

        context = {"source": source, "replacements": [["attempt-1", "attempt-2"]],
                   "seed": self.fixture["seed"], "count": 32,
                   "max_bytes": 1_000_000, "max_candidates": 10000}
        result = xprobe.probe_reference_mutations(**context, check=accepts)
        xprobe.verify_reference_mutation_receipt(result, context=context)
        self.assertIs(result["passed"], True)
        self.assertEqual(result["detected"], 1)
        self.assertEqual(result, xprobe.probe_reference_mutations(**context, check=accepts))

    def test_checkout_scope_fact_gates_role_report_with_real_providers(self):
        rows = [{"id": "parity", "repository": "myon-bioinformatics/ONTO",
                 "commit_sha": "a"*40, "root_tree_sha": "b"*40}]

        def evaluate(observed, scope=self.scope):
            check = checkout_scope_report(rows, observed, expected_scope=self.scope,
                                          observed_scope=scope)
            evidence = self.evidence()
            self.observation(evidence, "receipt")["facts"]["complete"] = check["all_matched"]
            return self.report(evidence)

        self.assertEqual(evaluate(rows)["gate"], "passed")
        self.assertEqual(evaluate([])["gate"], "incomplete")
        self.assertEqual(evaluate(rows + rows)["gate"], "incomplete")
        self.assertEqual(evaluate([dict(rows[0], commit_sha="c"*40)])["gate"], "failed")
        with self.assertRaisesRegex(ValueError, "scope mismatch"):
            evaluate(rows, "other-attempt")

    def test_checkout_scope_mutations_with_real_xprobe(self):
        xprobe = self.optional_provider("RFP_XPROBE_SOURCE", "nagoya_role_tests_checkout_xprobe")
        expected = [{"id": "parity", "repository": "myon-bioinformatics/ONTO",
                     "commit_sha": "a"*40, "root_tree_sha": "b"*40}]
        source = json.dumps({"scope": self.scope, "rows": expected}, sort_keys=True)

        def accepts(text):
            document = json.loads(text)
            try:
                result = checkout_scope_report(expected, document["rows"],
                    expected_scope=self.scope, observed_scope=document["scope"])
            except ValueError:
                return False
            return result["gate"] == "passed"

        context = {"source": source, "replacements": [
            ["a"*40, "c"*40], ["b"*40, "d"*40], ["attempt-1", "attempt-2"]],
            "seed": self.fixture["seed"], "count": 32,
            "max_bytes": 1_000_000, "max_candidates": 10000}
        receipt = xprobe.probe_reference_mutations(**context, check=accepts)
        xprobe.verify_reference_mutation_receipt(receipt, context=context)
        self.assertEqual(receipt["candidate_total"], 3)
        self.assertEqual(receipt["detected"], 3)
        self.assertTrue(receipt["passed"])

    def test_real_dragowing_keeps_role_ids_and_relations(self):
        dra = self.optional_provider("RFP_DRA_SOURCE", "nagoya_role_tests_dragowing")
        projected = self.projected()
        nodes = [row["id"] for row in projected["graph"]["nodes"]]
        triples = projected["graph"]["edges"]
        edges = [(source, target) for source, _, target in triples]
        relations = [relation for _, relation, _ in triples]
        for options in ({}, {"edge_outline": "#ffffff", "edge_widths": [6] * len(edges)},
                        {"edge_outline": "auto", "edge_widths": [6] * len(edges)}):
            with self.subTest(options=options):
                spec = dra.graph_figure(nodes, edges, directed=True, edge_labels=relations,
                                        title="Synthetic role plan: declared relations", **options)
                marker = next(trace for trace in spec["data"] if "ids" in trace)
                self.assertEqual(marker["ids"], nodes)
                # DRAW uses meta for presentation as well (label underlays, outline roles).
                # The actual edge traces still must carry every declared edge, exactly once.
                actual_edges = [tuple(edge) for trace in spec["data"] if trace["name"] == "辺"
                                for edge in trace["meta"]["edges"]]
                self.assertEqual(actual_edges, edges)
                labels = next(trace for trace in spec["data"] if trace["name"] == "関係")
                self.assertEqual(labels["text"], relations)
                self.assertEqual(json.loads(json.dumps(spec, allow_nan=False)), spec)

    def test_real_talkcompress_roundtrips_the_complete_report(self):
        if "RFP_TC_SOURCE" not in os.environ:
            self.skipTest("RFP_TC_SOURCE not staged")
        if not os.environ["RFP_TC_SOURCE"]:
            self.fail("RFP_TC_SOURCE was configured without a source")
        source = Path(os.environ["RFP_TC_SOURCE"]).resolve(strict=True)
        self.assertTrue(source.is_file())
        raw = json.dumps(self.report(), sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
        # The canonical entry needs its adjacent codec modules. Use a clean
        # child via cli_args instead of altering this test process's imports.
        code = (
            "import hashlib,json,runpy,sys\n"
            "provider=runpy.run_path(sys.argv[1])\n"
            "raw=sys.stdin.buffer.read()\n"
            "report,packet=provider['pack_json'](raw)\n"
            "assert packet is not None, report\n"
            "assert provider['unpack_json'](packet)==raw\n"
            "print(json.dumps({'roundtrip':True,'source_sha256':hashlib.sha256(raw).hexdigest(),"
            "'source_bytes':len(raw),'packet_bytes':len(packet)}))\n"
        )
        result = self.cli.run_command(
            self.cli.Command((sys.executable, "-E", "-s", "-S", "-c", code, str(source))),
            cwd=source.parent, stdin=raw, timeout=15, max_output_bytes=4096, check=True)
        measured = json.loads(result.stdout)
        self.assertIs(measured["roundtrip"], True)
        self.assertEqual(measured["source_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(measured["source_bytes"], len(raw))
        self.assertLess(measured["packet_bytes"], len(raw))


if __name__ == "__main__":
    unittest.main()
