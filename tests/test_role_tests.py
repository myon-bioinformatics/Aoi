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

from nagoyalib import load_cli_args
from nagoyalib.role_tests import role_test_plan, role_test_report


FIXTURE = Path(__file__).parent / "fixtures" / "role_tests.json"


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
                         "weighted_proportion": saka.weighted_observed_proportion,
                         "density": saka.observed_density}

    def setUp(self):
        self.fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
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

    def test_real_dragowing_keeps_role_ids_and_relations(self):
        dra = self.optional_provider("RFP_DRA_SOURCE", "nagoya_role_tests_dragowing")
        projected = self.projected()
        nodes = [row["id"] for row in projected["graph"]["nodes"]]
        triples = projected["graph"]["edges"]
        edges = [(source, target) for source, _, target in triples]
        relations = [relation for _, relation, _ in triples]
        spec = dra.graph_figure(nodes, edges, directed=True, edge_labels=relations,
                                title="Synthetic role plan: declared relations")
        marker = next(trace for trace in spec["data"] if "ids" in trace)
        self.assertEqual(marker["ids"], nodes)
        actual_edges = [tuple(edge) for trace in spec["data"] if "meta" in trace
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
