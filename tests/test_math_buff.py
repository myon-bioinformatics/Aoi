"""Real math provider composition and fail-closed Baikiruto dispatch tests."""
import json
import math
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import aoi  # activate existing Aoi checkout environment for standalone unittest
from scripts import buff_spell, math_buff as buff, workshop_buff


def request(key, capability, arguments=None, *, scope="run/one", observation=None):
    row = {"id": key, "scope": scope, "capability": capability}
    if arguments is not None:
        row["arguments"] = arguments
    if observation is not None:
        row["observation"] = observation
    return row


SCALAR = {"facts": {"x": 3}, "condition": {"col": "x", "op": "==", "value": 3}}
COLLECTION = {"facts": {"x": ["a", "b"]},
              "condition": {"col": "x", "op": "contains_all", "value": ["b"]}}
CASES = [
    request("scalar", "scalar.condition", SCALAR),
    request("collection", "collection.condition", COLLECTION),
    request("logic", "logic.facts", {"rule": ["AND", "a", "b"], "facts": {"a": True}}),
    request("proportion", "statistics.proportion", {"numerator": 2, "denominator": 3, "total": 5}),
    request("entailment", "logic.entailment", {"premises": ["a"], "conclusion": "a"}),
    request("graph", "graph.order", {"edges": [{"source": "a", "target": "b"}]}),
    request("conditional", "statistics.conditional", {"observations": [["a", True, True], ["b", True, None]]}),
    request("geometry", "geometry.coordinate_error", {"points": [[0, 0]], "restored": [[3, 4]]}),
    request("partition", "partition.signatures", {"signatures": [[True], [False], [True]], "width": 1}),
    request("matrix", "matrix.approximation", {"matrix": [[2, 0], [0, 0]], "rank": 1, "max_abs_error": 1e-8}),
    request("physics", "physics.harmonic_state", {"x0": 1, "v0": 0, "omega": 1, "t": math.pi/2}),
    request("topology", "topology.homology", {"generators": [["a", "b"], ["b", "c"], ["a", "c"]]}),
    request("cover", "collection.cover", {"universe": ["a", "b"],
                                           "candidate_sets": {"a": ["a"], "b": ["b"]}}),
]


class MathBuffTest(unittest.TestCase):
    def test_answer_public_contract_and_fail_closed(self):
        from copy import deepcopy
        cases = [
            (CASES[0], "boolean", "TRUE", 5),
            (request("false", "scalar.condition", {"facts": {"x": 2},
                     "condition": {"col": "x", "op": "==", "value": 3}}), "boolean", "FALSE", 5),
            (request("unknown", "scalar.condition", {"facts": {},
                     "condition": {"col": "x", "op": "==", "value": 3}}), "tri_state", "UNKNOWN", 5),
            (request("zero", "statistics.proportion", {"numerator": 0, "denominator": 3,
                     "total": 5}), "rate", "0.0", 20),
            (request("variance", "statistics.variance_bound", {"lo": -2, "hi": 6}), "integer", "16", 50),
            (CASES[-1], "minimum_cover_size", "2", 100),
        ]
        with patch.object(buff, "_load", side_effect=AssertionError("provider loaded")), \
             patch.object(buff_spell, "codec", side_effect=AssertionError("codec loaded")):
            for req, presentation, _, _ in cases:
                result = buff.answer(req, presentation, tension=0)
                self.assertEqual((result["route"], result["answer"]), ("fallback", None))
                self.assertEqual(result["cost"]["actual_calls"], 0)
            with self.assertRaises(ValueError):
                buff.answer(CASES[0], "rate", tension=0)
            with self.assertRaises(ValueError):
                buff.answer({**CASES[0], "observation": None}, "boolean", tension=0)
            with self.assertRaises(ValueError):
                buff.answer(request("missing", "scalar.condition"), "boolean", tension=0)
            with self.assertRaises(ValueError):
                buff.answer(CASES[0], "boolean", tension=5, max_calls=0)
            with self.assertRaises(ValueError):
                buff.answer(CASES[0], "boolean", tension=5, max_pack_bytes=0)
        for req, presentation, expected, level in cases:
            with self.subTest(req=req["id"]):
                result = buff.answer(req, presentation, tension=level)
                self.assertEqual((result["route"], result["answer"]), ("direct", expected))
                self.assertTrue(result["spell_verified"])
                self.assertEqual(result["cost"]["actual_calls"], 1)
                self.assertEqual(result["cost"]["model_calls"], 0)
                for mutate in ("scope", "spell", "status"):
                    altered = deepcopy(result)
                    if mutate == "scope":
                        altered["row"]["scope"] = "other"
                    elif mutate == "spell":
                        altered["spell_verified"] = False
                    else:
                        altered["row"]["status"] = "unavailable"
                    with self.assertRaises(ValueError):
                        buff._direct_projection(req, presentation, altered)
        with self.assertRaises(ValueError):
            buff.answer(cases[2][0], "boolean", tension=5)
        with patch.object(buff, "_load", side_effect=ImportError("missing provider")):
            with self.assertRaises(ValueError):
                buff.answer(CASES[0], "boolean", tension=5)
        with patch.object(buff, "_load", return_value=(
                lambda **kwargs: {"complete": True, "method": "greedy", "size": 2}, {}, None)):
            with self.assertRaises(ValueError):
                buff.answer(CASES[-1], "minimum_cover_size", tension=100)
        with patch.object(buff_spell, "issue", return_value="tampered"), \
             patch.object(buff, "_load", side_effect=AssertionError("provider loaded")):
            with self.assertRaises(ValueError):
                buff.answer(CASES[0], "boolean", tension=5)

    def test_tier_planning_only_selects_requested_functions(self):
        with patch.object(buff, "_load", side_effect=AssertionError("provider loaded")), \
             patch.object(buff_spell, "codec", side_effect=AssertionError("codec loaded")):
            for level, count in zip(buff.LEVELS, (0, 1, 4, 9, 13), strict=True):
                plan = buff.prepare(CASES, tension=level, max_calls=64, max_pack_bytes=16384)
                self.assertEqual(plan["cost"]["planned_calls"], count)
                self.assertEqual(len(plan["capabilities"]), count)
                self.assertIsNone(plan["spell"])
            self.assertEqual(buff.prepare(CASES[:1], tension=100)["capabilities"], ["scalar.condition"])
            theorem = next(x for x in buff.catalog(50) if x["id"] == "logic.entailment")
            self.assertEqual(theorem["proposition"]["formal"][0]["theorems"][0], "entailed_iff")
            self.assertEqual(buff.prepare([], tension=100, portable=True)["cost"]["spell_bytes"], 0)

    def test_known_false_and_zero_skip_codec_and_provider(self):
        rows = [request("false", "scalar.condition", observation={"scope": "run/one", "source": "caller", "value": False}),
                request("zero", "statistics.proportion", observation={"scope": "run/one", "source": "caller", "value": 0}),
                request("unknown", "scalar.condition", observation={"scope": "run/one", "source": "caller", "value": None}),
                CASES[-1]]
        with patch.object(buff, "_load", side_effect=AssertionError("provider loaded")), \
             patch.object(buff_spell, "codec", side_effect=AssertionError("codec loaded")):
            result = buff.run(rows, tension=0, spell="not read")
        self.assertEqual([r["status"] for r in result["rows"]],
                         ["provided", "provided", "blocked_tension", "blocked_tension"])
        self.assertIs(result["rows"][0]["value"], False)
        self.assertEqual(result["rows"][1]["value"], 0)
        self.assertEqual(result["cost"]["actual_calls"], 0)
        self.assertEqual(result["cost"]["model_calls"], 0)
        self.assertIsNone(result["spell_verified"])

    def test_exact_budget_duplicate_and_scope(self):
        plan = buff.prepare(CASES[:1], tension=5)
        size = plan["cost"]["manifest_bytes"]
        self.assertEqual(buff.prepare(CASES[:1], tension=5, max_pack_bytes=size)["cost"]["planned_calls"], 1)
        self.assertEqual(buff.prepare(CASES[:1], tension=5, max_pack_bytes=size-1)["rows"][0]["status"], "blocked_bytes")
        duplicate = request("again", "scalar.condition", dict(reversed(list(SCALAR.items()))))
        other = request("other", "scalar.condition", SCALAR, scope="run/two",
                        observation={"scope": "run/one", "source": "caller", "value": False})
        result = buff.run([CASES[0], duplicate, other], tension=100, max_calls=1)
        self.assertEqual(result["cost"]["actual_calls"], 1)
        self.assertTrue(result["rows"][1]["reused"])
        self.assertIs(result["rows"][1]["value"], True)
        self.assertEqual(result["rows"][2]["status"], "blocked_calls")
        self.assertEqual(result["rows"][2]["observation_status"], "scope_mismatch")
        self.assertIsNot(result["rows"][0]["source"], result["rows"][1]["source"])

    def test_real_bundled_providers_and_unknown(self):
        rows = [CASES[i] for i in (0, 1, 3, 6, 7, 8, 9, 12)]
        rows += [request("absent", "scalar.condition", {"facts": {}, "condition": SCALAR["condition"]}),
                 request("stale", "scalar.condition", SCALAR,
                         observation={"scope": "run/other", "source": "caller", "value": False})]
        plan = buff.prepare(rows, tension=100, portable=True, max_calls=16, max_pack_bytes=16384)
        result = buff.run(rows, tension=100, spell=plan["spell"], max_calls=16, max_pack_bytes=16384)
        r = {x["id"]: x for x in result["rows"]}
        self.assertTrue(result["spell_verified"])
        self.assertIs(r["scalar"]["value"], True)
        self.assertIs(r["collection"]["value"], True)
        self.assertEqual(r["proportion"]["value"]["inconclusive"], 2)
        self.assertEqual(r["conditional"]["value"]["given_true"]["bounds"], {"lower": .5, "upper": 1})
        self.assertEqual(r["geometry"]["value"]["max_distance"], 5)
        self.assertEqual(r["partition"]["value"], [[[False], [1]], [[True], [0, 2]]])
        self.assertTrue(r["matrix"]["value"]["accepted"])
        self.assertTrue(r["cover"]["value"]["complete"])
        self.assertEqual(r["absent"]["status"], "unknown")
        self.assertIsNone(r["absent"]["value"])
        self.assertIs(r["stale"]["value"], True)
        self.assertEqual(result["cost"]["model_calls"], 0)
        for row in result["rows"]:
            self.assertRegex(row["source"]["module_file_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(result["cost"]["load_attempts"].count("scalar.condition"), 1)
        self.assertNotIn("collection.condition", result["cost"]["load_attempts"])

    def test_spell_is_only_selected_manifest_and_rejects_tampering(self):
        rows = [request("secret-request", "scalar.condition",
                        {"facts": {"secret": "private-case"}, "condition": {"col": "secret", "op": "==", "value": "private-case"}})]
        plan = buff.prepare(rows, tension=100, portable=True)
        expected = buff._manifest(plan["capabilities"])
        self.assertNotIn(b"private-case", expected)
        self.assertNotIn(b"secret-request", expected)
        self.assertEqual(buff_spell.verify(plan["spell"], expected), expected)
        with patch.object(buff, "_load", side_effect=AssertionError("provider loaded before verification")):
            for token in (plan["spell"][:-3], workshop_buff.issue(), "x" * (buff.MAX_SPELL_CHARS+1)):
                with self.subTest(token=token[:10]), self.assertRaises(ValueError):
                    buff.run(rows, tension=100, spell=token)
            other = buff.prepare([CASES[1]], tension=20, portable=True)["spell"]
            with self.assertRaises(ValueError):
                buff.run(rows, tension=100, spell=other)

    def test_invalid_input_never_dispatches_any_partial_batch(self):
        bad = [
            request("bad", "os.system", {"command": "echo nope"}),
            request("bad", "scalar.condition", COLLECTION),
            request("bad", "logic.entailment", {"premises": ["a"], "conclusion": "a", "limit": 999}),
            request("bad", "scalar.condition", {"facts": {"x": float("nan")}, "condition": SCALAR["condition"]}),
            request("bad", "scalar.condition", {"facts": {"x": 1}, "condition": SCALAR["condition"], "arbitrary": True}),
            CASES[0],
        ]
        with patch.object(buff, "_load", side_effect=AssertionError):
            for row in bad:
                with self.subTest(row=row), self.assertRaises(ValueError):
                    buff.run([CASES[0], row], tension=100)
            for level in (True, 1, 101, 20.0):
                with self.assertRaises(ValueError):
                    buff.run(CASES, tension=level)
            for calls in (-1, True, 65):
                with self.assertRaises(ValueError):
                    buff.run(CASES, tension=100, max_calls=calls)
        self.assertEqual(buff.run([request("missing", "scalar.condition")], tension=5)["rows"][0]["status"], "missing_input")

    def test_missing_provider_and_invalid_domain_are_not_false(self):
        with patch.object(buff, "_load", side_effect=ModuleNotFoundError("optional provider")) as load:
            result = buff.run([CASES[2], request("second", "logic.facts",
                             {"rule": "b", "facts": {}})], tension=20)
        self.assertEqual(load.call_count, 1)
        self.assertEqual([r["status"] for r in result["rows"]], ["unavailable", "unavailable"])
        self.assertEqual(result["cost"]["actual_calls"], 0)
        row = buff.run([request("invalid", "statistics.proportion",
                        {"numerator": 4, "denominator": 3, "total": 5})], tension=20)["rows"][0]
        self.assertEqual(row["status"], "invalid")
        self.assertNotIn("value", row)

    def test_jsonl_entry_and_no_provider_at_import(self):
        from aoi_paths import load_cli_args
        runner = load_cli_args()
        root = Path(__file__).resolve().parents[1]
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        records = [
            {"action": "run", "requests": [CASES[0]], "tension": 5},
            {"action": "run", "requests": [CASES[0]], "tension": 0},
            {"action": "answer", "request": CASES[0], "presentation": "boolean", "tension": 5},
            {"action": "answer", "request": CASES[0], "presentation": "boolean", "tension": 0},
            {"action": "answer", "request": CASES[0], "presentation": "boolean", "receipt": {"spell_verified": True}},
        ]
        payload = "\n".join([json.dumps(records[0]), '{"action":"catalog","action":"run"}',
                             *(json.dumps(record) for record in records[1:])])+"\n"
        process = runner.run_command(runner.Command((sys.executable, "-S", "-m", "scripts.math_buff")),
                                     cwd=root, env=env, stdin=payload, timeout=30)
        self.assertEqual(process.returncode, 1, process.stderr)
        first, invalid, zero, direct, fallback, forged = map(json.loads, process.stdout.splitlines())
        self.assertIs(first["rows"][0]["value"], True)
        self.assertIn("error", invalid)
        self.assertEqual(zero["cost"]["actual_calls"], 0)
        self.assertEqual((direct["route"], direct["answer"]), ("direct", "TRUE"))
        self.assertEqual((fallback["route"], fallback["answer"]), ("fallback", None))
        self.assertIn("error", forged)
        code = """
import sys
import aoi
from scripts import math_buff
names = ("pythlib.conditions", "sakalib.metrics", "ontautology", "ontolib.graph_algorithms",
         "ssislib.math_primitives", "topolib.topology", "queryu_cacherecycle")
assert not set(names).intersection(sys.modules)
math_buff.prepare([], tension=100, portable=True)
math_buff.run([], tension=0)
assert not set(names).intersection(sys.modules)
"""
        fresh = runner.run_command(runner.Command((sys.executable, "-S", "-c", code)),
                                   cwd=root, env=env, timeout=30)
        self.assertEqual(fresh.returncode, 0, fresh.stderr)


    @unittest.skipUnless(os.environ.get("AOI_MATH_BUFF_EXTERNAL") == "1",
                         "optional external provider checkouts not enabled")
    def test_real_external_functions(self):
        rows = [CASES[i] for i in (2, 4, 5, 10, 11)]
        rows += [request("inconsistent", "logic.entailment",
                         {"premises": ["a", ["NOT", "a"]], "conclusion": "b"}),
                 request("counterexample", "logic.entailment",
                         {"premises": ["a"], "conclusion": "b"}),
                 request("cycle", "graph.order", {"edges": [{"source": "a", "target": "b"},
                                                            {"source": "b", "target": "a"}]}),
                 request("filled", "topology.homology", {"generators": [["a", "b", "c"]]})]
        result = buff.run(rows, tension=100, max_calls=16, max_pack_bytes=16384)
        r = {x["id"]: x for x in result["rows"]}
        self.assertEqual(r["logic"]["status"], "unknown")
        self.assertEqual(r["logic"]["value"]["missing"], ["b"])
        self.assertEqual(r["entailment"]["value"]["verdict"], "entailed")
        self.assertEqual(r["inconsistent"]["value"]["verdict"], "inconsistent-premises")
        self.assertEqual(r["counterexample"]["value"]["verdict"], "counterexample")
        self.assertEqual(r["graph"]["value"]["order"], ["a", "b"])
        self.assertEqual(r["cycle"]["value"]["order"], [])
        self.assertIsNotNone(r["cycle"]["value"]["cycle"])
        self.assertAlmostEqual(r["physics"]["value"][0], 0, places=14)
        self.assertAlmostEqual(r["physics"]["value"][1], -1, places=14)
        self.assertEqual(r["topology"]["value"]["betti"], [1, 1])
        self.assertEqual(r["filled"]["value"]["betti"], [1, 0, 0])
        self.assertEqual(result["cost"]["actual_calls"], len(rows))
        self.assertEqual(result["cost"]["model_calls"], 0)


GRAPH = {"nodes": ["a", "b", "c", "d"], "edges": [
    ["a", "r", "b"], ["b", "r", "c"], ["a", "r", "c"]]}
WEIGHTS = [["a", "r", "b", 1], ["b", "r", "c", 2], ["a", "r", "c", 7]]
RULE_A = {"m_and_bits": [0], "or_clauses": [], "m_not_bits": []}
RULE_B = {"m_and_bits": [], "or_clauses": [[0, 1]], "m_not_bits": []}
EXTENDED = [
    request("chord", "graph.chord_witness", {"edges": GRAPH["edges"][:2]}),
    request("dom", "graph.dominators", {"edges": GRAPH["edges"], "roots": ["a"], "nodes": ["d"]}),
    request("shortest", "graph.shortest_path", {"graph": GRAPH, "start": "a", "weights": WEIGHTS}),
    request("components", "graph.strong_components", {"graph": {"nodes": GRAPH["nodes"],
        "edges": [["a", "r", "b"], ["b", "r", "a"], ["b", "r", "c"]]}}),
    request("bipartite", "graph.bipartite", {"graph": GRAPH}),
    request("forest", "graph.minimum_forest", {"graph": GRAPH, "weights": WEIGHTS}),
    request("flow", "graph.maximum_flow", {"graph": GRAPH, "source": "a", "sink": "c",
        "capacities": [["a", "r", "b", 3], ["b", "r", "c", 4], ["a", "r", "c", 2]]}),
    request("weighted", "statistics.weighted", {"weights": {"a": 2, "b": 3, "c": 5},
        "observations": {"a": True, "b": False, "c": None}}),
    request("density", "statistics.density", {"count": 3, "exposure": 2}),
    request("affine", "statistics.affine_moments", {"mean": 2, "variance": 4, "scale": -3, "offset": 1}),
    request("variance", "statistics.variance_bound", {"lo": -2, "hi": 6}),
    request("implies", "logic.mask_implication", {"a": RULE_A, "b": RULE_B}),
    request("split", "physics.quantity_split", {"amount": 11, "share": 2**47}),
    request("integral", "calculus.cumulative_integral", {"xs": [0, 1, 2], "ys": [0, 2, 4]}),
    request("derivative", "calculus.derivative", {"coeffs": [0, 0, 1], "x": 3}),
    request("simpson", "calculus.integrate_simpson", {"coeffs": [0, 2], "a": 0, "b": 1, "steps": 4}),
    request("damped", "physics.damped_oscillator",
            {"x0": 1, "v0": 0, "damping": 0, "omega0": 1, "t": 0}),
    request("elliptic", "physics.elliptic_k", {"k": 0}),
    request("relax", "physics.relaxation", {"y0": 1, "y_eq": 0, "rate": 1, "t": 0}),
    request("ontology", "ontology.property_violations", {
        "table": {"properties": {"relations": {"r": {"domain": {"types": ["A"]}}}}},
        "edges": [{"kind": "r", "source": "a", "target": "b"}],
        "node_types": {"a": "B", "b": "B"}}),
    request("trig_forward", "trig.angle_to_trig", {"theta": 0.0}),
    request("trig_back", "trig.trig_to_angle", {"cos": 0.0, "sin": 1.0}),
    request("trig_round", "trig.angle_roundtrip", {"theta": math.pi / 3}),
    request("trig_nfold", "trig.nfold", {"theta": math.pi / 5, "n": 3}),
    request("trig_phasor", "trig.phasor_roundtrip", {"theta": -math.pi / 4}),
    request("trig_wave", "trig.wave_roundtrip", {
        "components": [
            {"frequency_hz": 2.0, "amplitude": 1.5, "phase_rad": 0.3},
            {"frequency_hz": 5.0, "amplitude": 0.5, "phase_rad": -0.7},
        ],
        "sample_rate_hz": 64.0,
        "samples": 64,
        "offset": 0.25,
        "max_error": 1e-9,
    }),
]


class PropositionBuffTest(unittest.TestCase):
    def test_tension_prefix_preserved_with_full_catalog_and_reversed_input(self):
        for requests in (CASES + EXTENDED, list(reversed(CASES + EXTENDED))):
            for calls, budget in ((64, 16384), (9, 16384), (64, 4096), (0, 0)):
                previous = set()
                for level in buff.LEVELS:
                    with self.subTest(calls=calls, budget=budget, level=level):
                        plan = buff.prepare(requests, tension=level, max_calls=calls,
                                            max_pack_bytes=budget)
                        selected = set(plan["capabilities"])
                        self.assertLessEqual(previous, selected)
                        self.assertLessEqual(plan["cost"]["planned_calls"], calls)
                        self.assertLessEqual(plan["cost"]["manifest_bytes"], budget)
                        self.assertEqual([row["id"] for row in plan["rows"]],
                                         [req["id"] for req in requests])
                        previous = selected
        plan = buff.prepare(CASES + EXTENDED, tension=100, max_calls=64, max_pack_bytes=16384)
        self.assertEqual(len(plan["capabilities"]), 28)
        self.assertIn("ontology.property_violations", plan["capabilities"])
        self.assertEqual([r["capability"] for r in plan["rows"] if r["status"] == "blocked_bytes"],
                         ["matrix.approximation", "physics.harmonic_state", "topology.homology",
                          "collection.cover", "graph.minimum_forest", "graph.maximum_flow",
                          "physics.damped_oscillator", "physics.elliptic_k", "trig.nfold",
                          "trig.phasor_roundtrip", "trig.wave_roundtrip"])

    def test_priority_budget_tension_and_spell_verification(self):
        requests = CASES + EXTENDED
        priority = ["graph.maximum_flow", "ontology.property_violations"]
        low = buff.prepare(requests, tension=50, max_calls=1, priority=priority)
        self.assertEqual(low["capabilities"], ["ontology.property_violations"])
        full = buff.prepare(requests, tension=100, max_calls=64, max_pack_bytes=16384,
                            portable=True, priority=priority)
        self.assertEqual(full["priority"], priority)
        self.assertEqual(len(full["capabilities"]), 28)
        self.assertTrue(set(priority) <= set(full["capabilities"]))
        self.assertEqual([r["capability"] for r in full["rows"] if r["status"] == "blocked_bytes"],
                         ["matrix.approximation", "physics.harmonic_state", "topology.homology",
                          "collection.cover", "graph.minimum_forest", "calculus.integrate_simpson",
                          "physics.damped_oscillator", "physics.elliptic_k", "physics.relaxation",
                          "trig.phasor_roundtrip", "trig.wave_roundtrip"])
        self.assertEqual(buff_spell.verify(full["spell"], buff._manifest(full["capabilities"]),
                                          max_chars=buff.MAX_SPELL_CHARS),
                         buff._manifest(full["capabilities"]))
        with patch.object(buff, "_load", side_effect=AssertionError("unexpected dispatch")):
            with self.assertRaises(ValueError):
                buff.run(requests, tension=100, max_calls=64, max_pack_bytes=16384, spell=full["spell"])
        # A priority cannot insert an unrequested capability or bypass an exact byte limit.
        size = buff.prepare(CASES[:1], tension=5)["cost"]["manifest_bytes"]
        for budget, count in ((size - 1, 0), (size, 1)):
            plan = buff.prepare(CASES[:1], tension=100, max_pack_bytes=budget, priority=priority)
            self.assertEqual(plan["cost"]["planned_calls"], count)
            self.assertTrue(set(plan["capabilities"]) <= {"scalar.condition"})

    def test_priority_reuse_and_input_order(self):
        requests = [CASES[0], CASES[1], dict(CASES[1], id="duplicate"),
                    dict(CASES[1], id="different_scope", scope="run/two")]
        priority = ["collection.condition"]
        plan = buff.prepare(requests, tension=100, max_calls=1, priority=priority, portable=True)
        result = buff.run(requests, tension=100, max_calls=1, priority=priority, spell=plan["spell"])
        self.assertEqual(result["cost"]["actual_calls"], 1)
        self.assertEqual([row["id"] for row in result["rows"]], [req["id"] for req in requests])
        self.assertEqual([row["status"] for row in result["rows"]],
                         ["blocked_calls", "computed", "computed", "blocked_calls"])
        self.assertEqual(result["rows"][2]["reused_from"], CASES[1]["id"])
        self.assertTrue(result["rows"][2]["reused"])
        self.assertEqual(result["rows"][1]["request_sha256"], result["rows"][2]["request_sha256"])
        self.assertNotEqual(result["rows"][1]["request_sha256"], result["rows"][3]["request_sha256"])
        self.assertEqual(result["rows"][1]["value"], result["rows"][2]["value"])
        self.assertEqual(result["rows"][1]["request_sha256"],
                         buff.prepare(CASES[1:2], tension=20)["rows"][0]["request_sha256"])

    def test_invalid_priorities_fail_closed(self):
        with patch.object(buff, "_load", side_effect=AssertionError("unexpected dispatch")), \
             patch.object(buff_spell, "codec", side_effect=AssertionError("unexpected codec")):
            for priority in (True, "scalar.condition", {}, [["scalar.condition"]], [False],
                             ["os.system"], ["scalar.condition", "scalar.condition"]):
                with self.subTest(priority=priority), self.assertRaises(ValueError):
                    buff.run(CASES, tension=100, priority=priority)
                with self.subTest(priority=priority), self.assertRaises(ValueError):
                    buff.prepare(CASES, tension=100, priority=priority, portable=True)

    @unittest.skipUnless(os.environ.get("AOI_MATH_BUFF_EXTERNAL") == "1",
                         "optional external provider checkouts not enabled")
    def test_full_catalog_runtime_protected_lower_tier(self):
        requests = CASES + EXTENDED
        options = {"max_calls": 64, "max_pack_bytes": 16384}
        lower = buff.run(requests, tension=50, **options)
        higher = buff.run(requests, tension=100, **options)
        preferred = buff.run(requests, tension=100,
                             priority=["graph.maximum_flow", "ontology.property_violations"],
                             **options)
        self.assertEqual([r["cost"]["actual_calls"] for r in (lower, higher, preferred)],
                         [22, 27, 27])
        for result in (higher, preferred):
            values = {row["id"]: (row["status"], row["value"], row["request_sha256"])
                      for row in result["rows"] if "value" in row}
            for row in lower["rows"]:
                if "value" in row:
                    self.assertEqual(values[row["id"]],
                                     (row["status"], row["value"], row["request_sha256"]))
        self.assertEqual(next(r for r in preferred["rows"] if r["id"] == "flow")["value"]["value"], 5)
        self.assertEqual(next(r for r in higher["rows"] if r["id"] == "ontology")["value"][0][0]["property"],
                         "domain")

    def test_catalog_all_have_precise_contracts_and_only_requested_are_packed(self):
        catalog = buff.catalog()
        self.assertEqual({r["capability"] for r in CASES + EXTENDED}, {c["id"] for c in catalog})
        self.assertEqual(len(catalog), 39)
        for capability in catalog:
            proposition = capability["proposition"]
            self.assertTrue(proposition["statement"] and proposition["premises"] and proposition["witness"])
            self.assertEqual(bool(proposition["formal"]), proposition["proof_status"] == "formal_model_reference")
            for ref in proposition["formal"]:
                self.assertRegex(ref["revision"], r"^[0-9a-f]{40}$")
                self.assertTrue(ref["theorems"])
        with patch.object(buff, "_load", side_effect=AssertionError("unexpected dispatch")):
            plan = buff.prepare([EXTENDED[2]], tension=100, portable=True)
            self.assertEqual(plan["capabilities"], ["graph.shortest_path"])
            self.assertEqual(plan["manifest"]["scope"], "math-buff/2")
            self.assertNotIn("weights", plan["rows"][0])
            self.assertNotIn("graph.maximum_flow", buff_spell.verify(plan["spell"],
                             buff._manifest(plan["capabilities"]), max_chars=buff.MAX_SPELL_CHARS).decode())

    def test_exact_input_binding_of_reusable_observations(self):
        req = CASES[0]
        row = buff.run([req], tension=5)["rows"][0]
        observation = {"scope": req["scope"], "source": "caller-run/one",
                        "value": row["value"], "request_sha256": row["request_sha256"]}
        same = dict(req, id="reused", observation=observation)
        changed = dict(same, id="changed", arguments={"facts": {"x": 4}, "condition": SCALAR["condition"]})
        stale = dict(same, id="stale", scope="run/two")
        unbound = dict(same, id="unbound", observation={k: v for k, v in observation.items() if k != "request_sha256"})
        with patch.object(buff, "_load", side_effect=AssertionError("unexpected dispatch")):
            result = buff.run([same, changed, stale, unbound], tension=0)
        self.assertEqual([r["status"] for r in result["rows"]],
                         ["provided", "blocked_tension", "blocked_tension", "blocked_tension"])
        self.assertEqual([r.get("observation_status") for r in result["rows"]],
                         [None, "request_mismatch", "scope_mismatch", "request_mismatch"])
        self.assertEqual(result["cost"]["actual_calls"], 0)
        self.assertIs(buff.run([changed], tension=5)["rows"][0]["value"], False)

    def test_bundled_statistics_and_symbolic_rules(self):
        rows = EXTENDED[7:12] + [
            request("reverse", "logic.mask_implication", {"a": RULE_B, "b": RULE_A}),
            request("oversize", "logic.mask_implication", {"a": dict(RULE_A, m_and_bits=[4096]), "b": RULE_B}),
            request("overwide", "partition.signatures", {"signatures": [], "width": 13}),
        ]
        result = buff.run(rows, tension=100, max_calls=16, max_pack_bytes=16384)
        actual = {r["id"]: r for r in result["rows"]}
        self.assertEqual(actual["weighted"]["value"]["weighted"]["rate"], .4)
        self.assertEqual(actual["density"]["value"]["rate"], 1.5)
        self.assertEqual(actual["affine"]["value"]["mean"], -5)
        self.assertEqual(actual["affine"]["value"]["variance"], 36)
        self.assertEqual(actual["variance"]["value"], 16)
        self.assertIs(actual["implies"]["value"], True)
        self.assertIs(actual["reverse"]["value"], False)
        self.assertEqual(actual["oversize"]["status"], "invalid")
        self.assertEqual(actual["overwide"]["status"], "invalid")
        self.assertEqual(result["cost"]["dispatch_attempts"]-result["cost"]["actual_calls"], 2)
        self.assertEqual(result["cost"]["model_calls"], 0)

    @unittest.skipUnless(os.environ.get("AOI_MATH_BUFF_EXTERNAL") == "1",
                         "optional external provider checkouts not enabled")
    def test_graph_algorithms_and_bound_no_witness(self):
        rows = EXTENDED[:7] + [
            request("closed", "graph.chord_witness", {"edges": GRAPH["edges"]}),
            request("two_colors", "graph.bipartite", {"graph": {"nodes": GRAPH["nodes"], "edges": GRAPH["edges"][:2]}}),
            request("negative", "graph.shortest_path", {"graph": GRAPH, "start": "a",
                "weights": WEIGHTS[:2]+[["a","r","c",-1]]}),
            request("dangling", "graph.shortest_path", {"graph": {"nodes": ["a"], "edges": GRAPH["edges"]}, "start": "a"}),
            request("duplicate_weights", "graph.shortest_path", {"graph": GRAPH, "start": "a",
                "weights": WEIGHTS + [WEIGHTS[0]]}),
            request("capacity", "graph.maximum_flow", {"graph": GRAPH,"source":"a","sink":"c",
                "capacities":[["a","r","b",-1],["b","r","c",4],["a","r","c",2]]}),
        ]
        result = buff.run(rows, tension=100, max_calls=32, max_pack_bytes=16384)
        actual = {r["id"]: r for r in result["rows"]}
        self.assertEqual(actual["chord"]["value"], [0,1])
        self.assertEqual(actual["dom"]["value"]["unreachable"], ["d"])
        self.assertEqual(actual["shortest"]["value"]["distance"], {"a":0,"b":1,"c":3,"d":None})
        self.assertEqual(actual["components"]["value"], [["a","b"],["c"],["d"]])
        self.assertEqual(actual["bipartite"]["status"], "computed")
        self.assertIsNone(actual["bipartite"]["value"])
        self.assertEqual(actual["forest"]["value"]["weight"], 3)
        self.assertEqual(actual["forest"]["value"]["components"], 2)
        self.assertEqual(actual["flow"]["value"]["value"], 5)
        self.assertEqual(actual["flow"]["value"]["source_side"], ["a"])
        self.assertEqual(actual["closed"]["status"], "computed")
        self.assertIsNone(actual["closed"]["value"])
        self.assertEqual(set(actual["two_colors"]["value"]["left"]), {"a","c","d"})
        for key in ("negative", "dangling", "duplicate_weights", "capacity"):
            self.assertEqual(actual[key]["status"], "invalid", actual[key])
        # A conclusive no-witness result can be reused, but only for this exact snapshot.
        closed = rows[7]
        obs = dict(scope=closed["scope"], source="caller", value=None,
                   request_sha256=actual["closed"]["request_sha256"])
        cached = buff.run([dict(closed, observation=obs)], tension=0)
        self.assertEqual(cached["rows"][0]["status"], "provided")
        self.assertEqual(cached["cost"]["actual_calls"], 0)
        self.assertEqual(actual["shortest"]["source"]["constructor"]["function"], "Graph")

    @unittest.skipUnless(os.environ.get("AOI_MATH_BUFF_EXTERNAL") == "1",
                         "optional external provider checkouts not enabled")
    def test_scientific_and_ontology_examples(self):
        rows = EXTENDED[12:] + [
            request("bad_share", "physics.quantity_split", {"amount": 11, "share": 2**48+1}),
            request("bad_amount", "physics.quantity_split", {"amount": -1, "share": 1}),
            request("short_samples", "calculus.cumulative_integral", {"xs": [0,1], "ys":[0]}),
            request("bad_poly", "calculus.derivative", {"coeffs": [], "x": 0}),
        ]
        result = buff.run(rows, tension=100, max_calls=32, max_pack_bytes=16384)
        actual = {r["id"]: r for r in result["rows"]}
        self.assertEqual(sum(actual["split"]["value"]), 11)
        self.assertEqual(actual["integral"]["value"], [0,1,4])
        self.assertAlmostEqual(actual["derivative"]["value"], 6.0, places=6)
        self.assertAlmostEqual(actual["simpson"]["value"], 1.0, places=12)
        self.assertEqual(actual["damped"]["value"][0], 1.0)
        self.assertAlmostEqual(actual["elliptic"]["value"], math.pi / 2.0, places=12)
        self.assertEqual(actual["relax"]["value"], 1.0)
        self.assertEqual(actual["ontology"]["value"][0][0]["property"], "domain")
        for key in ("bad_share", "bad_amount", "short_samples", "bad_poly"):
            self.assertEqual(actual[key]["status"], "invalid", actual[key])
