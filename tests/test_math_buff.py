"""Real math provider composition and fail-closed Baikiruto dispatch tests."""
import json
import math
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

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
            self.assertEqual(theorem["proposition"]["theorem"], "entailed_iff")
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
        ]
        payload = "\n".join([json.dumps(records[0]), '{"action":"catalog","action":"run"}', json.dumps(records[1])])+"\n"
        process = runner.run_command(runner.Command((sys.executable, "-S", "-m", "scripts.math_buff")),
                                     cwd=root, env=env, stdin=payload, timeout=30)
        self.assertEqual(process.returncode, 1, process.stderr)
        first, invalid, zero = map(json.loads, process.stdout.splitlines())
        self.assertIs(first["rows"][0]["value"], True)
        self.assertIn("error", invalid)
        self.assertEqual(zero["cost"]["actual_calls"], 0)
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
