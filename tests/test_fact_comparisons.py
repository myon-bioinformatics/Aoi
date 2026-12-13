"""Scalar and finite-set condition evaluation for observation-driven decisions."""
import copy
import itertools
import json
from pathlib import Path
import subprocess
import sys
import unittest
from pythlib.conditions import COMPARISON_OPS, ConditionError, compare_condition, compare_conditions, set_cover_min


def condition(op, value, col="elapsed"):
    return {"col": col, "op": op, "value": value}


class FactComparisons(unittest.TestCase):
    def test_grace_boundary(self):
        for n, expected in ((3599, False), (3600, True), (3601, True)):
            with self.subTest(n=n):
                self.assertIs(compare_condition({"elapsed": n}, condition(">=", 3600)), expected)

    def test_known_zero_false_and_unknown_differ(self):
        self.assertIs(compare_condition({"elapsed": 0}, condition("==", 0)), True)
        self.assertIs(compare_condition({"elapsed": False}, condition("==", False)), True)
        self.assertIs(compare_condition({"elapsed": False}, condition("==", True)), False)
        for facts in ({}, {"elapsed": None}):
            self.assertIsNone(compare_condition(facts, condition(">=", 3600)))
            self.assertIsNone(compare_condition(facts, condition("!=", 3600)))

    def test_comparisons_without_coercion(self):
        for op, expected in (("<", True), ("<=", True), (">", False),
                             (">=", False), ("==", False), ("!=", True)):
            self.assertIs(compare_condition({"elapsed": 1}, condition(op, 1.5)), expected)
        self.assertTrue(compare_condition({"elapsed": 2**100 + 1}, condition(">", 2**100)))
        self.assertTrue(compare_condition({"elapsed": "main"}, condition("==", "main")))
        self.assertFalse(compare_condition({"elapsed": "PR"}, condition("==", "main")))

    def test_invalid_not_unknown_or_false(self):
        for facts, rule in (({"elapsed": True}, condition("==", 1)),
                            ({"elapsed": "1"}, condition("!=", 1)),
                            ({"elapsed": float("nan")}, condition("==", 1)),
                            ({}, condition("==", float("inf"))),
                            ({}, condition("==", None)),
                            ({}, condition(">", False)),
                            ({}, condition("eval", 1)),
                            ({}, condition("==", 1, "")),
                            ([], condition("==", 1))):
            with self.subTest(facts=facts, rule=rule), self.assertRaises(ConditionError):
                compare_condition(facts, rule)

    def test_set_conditions_match_independent_membership_oracle(self):
        subsets = [tuple(v for v, included in zip((1, 2, 3), flags) if included)
                   for flags in itertools.product((False, True), repeat=3)]
        for actual, target in itertools.product(subsets, repeat=2):
            facts = {"elapsed": list(actual) + list(actual)}
            with self.subTest(actual=actual, target=target):
                self.assertIs(compare_condition(facts, condition("intersects", target)),
                              any(item in actual for item in target))
                self.assertIs(compare_condition(facts, condition("contains_all", target)),
                              all(item in actual for item in target))

    def test_set_observation_unknown_is_not_an_empty_collection(self):
        for op in ("intersects", "contains_all"):
            for facts in ({}, {"elapsed": None}):
                self.assertIsNone(compare_condition(facts, condition(op, [])))
                self.assertIsNone(compare_condition(facts, condition(op, [1])))
            self.assertFalse(compare_condition({"elapsed": []}, condition(op, [1])))
        self.assertTrue(compare_condition({"elapsed": []}, condition("contains_all", [])))
        self.assertFalse(compare_condition({"elapsed": []}, condition("intersects", [])))

    def test_composite_ids_and_types_are_preserved(self):
        profile = ("ONTO", ("ONTO", "TaxOntOy"))
        facts = {"elapsed": {profile, ("code", 1, 2), ("code", 1, 3)}}
        original = facts["elapsed"].copy()
        self.assertTrue(compare_condition(facts, condition("intersects", [["ONTO", ["ONTO", "TaxOntOy"]]])))
        self.assertTrue(compare_condition(facts, condition("contains_all", [["code", 1, 2], ["code", 1, 3]])))
        self.assertFalse(compare_condition(facts, condition("intersects", [["ONTO", ["TaxOntOy", "ONTO"]]])))
        self.assertFalse(compare_condition(facts, condition("intersects", [["code", True, 2]])))
        self.assertFalse(compare_condition({"elapsed": [True]}, condition("intersects", [1])))
        self.assertTrue(compare_condition({"elapsed": frozenset({1})}, condition("contains_all", [1.0])))
        self.assertEqual(facts["elapsed"], original)

    def test_set_invalid_values_fail_even_when_observation_is_missing(self):
        for op in ("intersects", "contains_all"):
            for value in ("123", {"1": 2}, 1, None, [None], [float("nan")], [{"id": 1}]):
                with self.subTest(op=op, value=value), self.assertRaises(ConditionError):
                    compare_condition({}, condition(op, value))
            for value in ("123", {"1": 2}, 1, [None], [float("inf")], iter([1])):
                with self.subTest(op=op, observed=value), self.assertRaises(ConditionError):
                    compare_condition({"elapsed": value}, condition(op, [1]))

    def test_polars_comparison_table_matches_scalar_core(self):
        # Existing optional analysis dependency; no runtime dependency added.
        try:
            import polars as pl
        except ImportError:
            self.skipTest("Polars parity runs in the analysis environment")
        from pythlib.propositions import OPS, _cond
        self.assertEqual(COMPARISON_OPS, OPS)
        rows = [None, -1, 0, 1, 2]
        frame = pl.DataFrame({"elapsed": rows})
        for op, threshold in itertools.product(("<", "<=", ">", ">=", "==", "!="), (0, 1)):
            rule = condition(op, threshold)
            expected = frame.select(_cond([rule], frame.columns)).to_series().to_list()
            self.assertEqual([compare_condition({"elapsed": x}, rule) for x in rows], expected)


class NamedConditions(unittest.TestCase):
    def test_named_conditions_reuse_facts_and_preserve_unknown(self):
        facts = {"observed": [["source", 10], ["source", 10]], "empty": []}
        rules = {
            "covered": condition("contains_all", [["source", 10]], "observed"),
            "forbidden_absent": condition("disjoint", [["source", 20]], "observed"),
            "missing": condition("set_equals", [], "missing"),
            "exact": condition("set_equals", [["source", 10], ["source", 20]], "observed"),
            "known_empty": condition("set_equals", [], "empty"),
        }
        before = copy.deepcopy((facts, rules))
        self.assertEqual(compare_conditions(facts, rules), {
            "covered": True, "forbidden_absent": True, "missing": None,
            "exact": False, "known_empty": True,
        })
        self.assertEqual((facts, rules), before)
        self.assertEqual(list(compare_conditions(facts, rules)), list(rules))

    def test_named_conditions_reject_empty_invalid_and_masked_errors(self):
        valid = condition("==", 1)
        for rules in ({}, [], {" ": valid}, {1: valid},
                      {"ok": valid, "bad": condition("unknown", 1)}):
            with self.subTest(rules=rules), self.assertRaises(ConditionError):
                compare_conditions({"elapsed": 1}, rules)
        with self.assertRaises(ConditionError):
            compare_conditions([], {"ok": valid})

    def test_nonvacuous_coverage_is_nonempty_and_has_no_missing_members(self):
        # U is the independently declared required universe; U \\ O is the
        # missing complement. Every subset pair has an independent oracle.
        domain = ("a", "b", "c")
        subsets = [tuple(v for v, flag in zip(domain, flags) if flag)
                   for flags in itertools.product((False, True), repeat=len(domain))]
        for required, observed in itertools.product(subsets, repeat=2):
            facts = {"observed": list(observed) + list(observed)}
            rule = condition("covers_nonempty", list(required), "observed")
            original = copy.deepcopy((facts, rule))
            oracle = bool(required) and not (set(required) - set(observed))
            with self.subTest(required=required, observed=observed):
                self.assertIs(compare_condition(facts, rule), oracle)
                self.assertEqual((facts, rule), original)

        self.assertTrue(compare_condition({"observed": []},
                                          condition("contains_all", [], "observed")))
        self.assertFalse(compare_condition({"observed": []},
                                           condition("covers_nonempty", [], "observed")))
        self.assertFalse(compare_condition({},
                                           condition("covers_nonempty", [], "observed")))
        self.assertIsNone(compare_condition({},
                                            condition("covers_nonempty", ["a"], "observed")))
        self.assertIsNone(compare_condition({"observed": None},
                                            condition("covers_nonempty", ["a"], "observed")))
        self.assertEqual(compare_conditions({"observed": []}, {
            "required_coverage": condition("covers_nonempty", ["a"], "observed"),
            "empty_universe": condition("covers_nonempty", [], "observed"),
            "old_vacuity": condition("contains_all", [], "observed"),
        }), {"required_coverage": False, "empty_universe": False, "old_vacuity": True})
        self.assertTrue(compare_condition({"observed": ["a", "extra"]},
                                          condition("covers_nonempty", ["a"], "observed")))
        self.assertFalse(compare_condition({"observed": ["a", "extra"]},
                                           condition("set_equals", ["a"], "observed")))
        for invalid in (["a", None], [float("nan")], {"a": 1}, "a"):
            with self.subTest(invalid=invalid), self.assertRaises(ConditionError):
                compare_condition({"observed": invalid},
                                  condition("covers_nonempty", [], "observed"))

    def test_new_set_conditions_match_independent_oracles(self):
        subsets = [tuple(v for v, included in zip((1, 2, 3), flags) if included)
                   for flags in itertools.product((False, True), repeat=3)]
        for actual, target in itertools.product(subsets, repeat=2):
            with self.subTest(actual=actual, target=target):
                facts = {"elapsed": list(actual) + list(actual)}
                self.assertIs(compare_condition(facts, condition("disjoint", target)),
                              not any(item in actual for item in target))
                self.assertIs(compare_condition(facts, condition("set_equals", target)),
                              all(item in actual for item in target)
                              and all(item in target for item in actual))
        for op in ("disjoint", "set_equals"):
            self.assertIsNone(compare_condition({}, condition(op, [])))
            self.assertIsNone(compare_condition({"elapsed": None}, condition(op, [])))
            with self.assertRaises(ConditionError):
                compare_condition({}, condition(op, [None]))
            with self.assertRaises(ConditionError):
                compare_condition({"elapsed": [float("nan")]}, condition(op, []))
        self.assertTrue(compare_condition({"elapsed": [True]}, condition("disjoint", [1])))
        self.assertFalse(compare_condition({"elapsed": [True]}, condition("set_equals", [1])))


class OrderedConditions(unittest.TestCase):
    def test_order_and_multiplicity_match_independent_oracle(self):
        sequences = [seq for length in range(4) for seq in itertools.product(("a", "b"), repeat=length)]
        for actual, target in itertools.product(sequences, repeat=2):
            facts = {"observed": list(actual)}
            rule = condition("sequence_equals", target, "observed")
            before = copy.deepcopy((facts, rule))
            with self.subTest(actual=actual, target=target):
                self.assertIs(compare_condition(facts, rule), actual == target)
                self.assertEqual((facts, rule), before)

    def test_typed_composite_sequences_round_trip_through_json(self):
        facts = {"observed": [("home", 1), ("school", True), ("home", 1.0)]}
        rule = condition("sequence_equals", [["home", 1.0], ["school", True], ["home", 1]], "observed")
        self.assertTrue(compare_condition(facts, rule))
        self.assertTrue(compare_condition(json.loads(json.dumps(facts)), rule))
        rule["value"][1][1] = 1
        self.assertFalse(compare_condition(facts, rule))
        self.assertFalse(compare_condition({"elapsed": [["a", "b"]]}, condition("sequence_equals", [["b", "a"]])))

    def test_named_replay_distinguishes_sequence_set_and_missing(self):
        facts = {"observed": ["🏠", "🏫", "🏠"], "empty": []}
        rules = {
            "route": condition("sequence_equals", ["🏠", "🏫", "🏠"], "observed"),
            "reordered": condition("sequence_equals", ["🏫", "🏠", "🏠"], "observed"),
            "missing_visit": condition("sequence_equals", ["🏠", "🏫"], "observed"),
            "same_members": condition("set_equals", ["🏠", "🏫"], "observed"),
            "unobserved": condition("sequence_equals", [], "missing"),
            "known_empty": condition("sequence_equals", [], "empty"),
            "required_visit": condition("sequence_equals", ["🏠"], "empty"),
        }
        before = copy.deepcopy((facts, rules))
        self.assertEqual(compare_conditions(facts, rules), {
            "route": True, "reordered": False, "missing_visit": False,
            "same_members": True, "unobserved": None, "known_empty": True, "required_visit": False,
        })
        self.assertEqual((facts, rules), before)
        self.assertIsNone(compare_condition({"elapsed": None}, condition("sequence_equals", ["a"])))

    def test_sequence_rejects_unordered_or_invalid_inputs_before_comparison(self):
        for value in (None, "ab", {"a": 1}, {"a"}, frozenset({"a"}), iter(["a"]),
                      1, [None], [float("nan")], [[float("inf")]], [{"a": 1}]):
            with self.subTest(target=value), self.assertRaises(ConditionError):
                compare_condition({}, condition("sequence_equals", value))
        for value in ("ab", {"a": 1}, {"a"}, frozenset({"a"}), iter(["a"]),
                      1, [None], [float("nan")], [[float("inf")]], [{"a": 1}]):
            with self.subTest(observed=value), self.assertRaises(ConditionError):
                compare_condition({"elapsed": value}, condition("sequence_equals", []))


class SetCoverTests(unittest.TestCase):
    def test_exact_matches_independent_exhaustive_subset_oracle(self):
        universe = ["a", "b", "c"]
        subsets = [list(item for item, flag in zip(universe, flags) if flag)
                   for flags in itertools.product((False, True), repeat=3)]
        for a, b, c in itertools.product(subsets, repeat=3):
            sets = {"z": a, "m": b, "n": c}
            before = copy.deepcopy(sets)
            candidates = []
            for flags in itertools.product((False, True), repeat=3):
                names = tuple(n for n, take in zip(sorted(sets), flags) if take)
                hits = {item for item in universe if any(item in sets[n] for n in names)}
                candidates.append((-len(hits), len(names), names, hits))
            _, _, names, hits = min(candidates, key=lambda row: row[:3])
            result = set_cover_min(universe, sets)
            self.assertEqual(result["cover"], list(names))
            self.assertEqual(result["uncovered"], sorted(set(universe) - hits))
            self.assertEqual(result["complete"], len(hits) == len(universe))
            self.assertEqual(result["method"], "exact")
            self.assertEqual(result["unique"], {
                n: [item for item in universe if item in sets[n]
                    and sum(item in members for members in sets.values()) == 1] for n in sets})
            self.assertEqual(sets, before)

    def test_incomplete_exact_cover_stops_at_attainable_universe(self):
        from unittest.mock import patch

        sets = {f"s{i:02}": ["a", "outside"] for i in range(18)}
        original = copy.deepcopy(sets)
        combinations = itertools.combinations
        visited = []

        def counted(names, size):
            for combo in combinations(names, size):
                visited.append(combo)
                if len(visited) > 2:
                    self.fail("unattainable target triggered unnecessary subset search")
                yield combo

        with patch("pythlib.conditions.itertools.combinations", counted):
            result = set_cover_min(["a", "missing"], sets)
            self.assertEqual(result["cover"], ["s00"])
            self.assertEqual(result["uncovered"], ["missing"])
            self.assertFalse(result["complete"])
            self.assertEqual(result["method"], "exact")
            self.assertEqual(visited, [(), ("s00",)])
            visited.clear()
            result = set_cover_min(["missing"], sets)
            self.assertEqual(result["cover"], [])
            self.assertEqual(result["uncovered"], ["missing"])
            self.assertFalse(result["complete"])
            self.assertEqual(result["method"], "exact")
            self.assertEqual(visited, [])
        self.assertEqual(sets, original)

    def test_greedy_is_explicit_not_a_minimum_certificate(self):
        universe = list("123456")
        sets = {"A": list("123"), "B": list("456"), "C": list("2345")}
        self.assertEqual(set_cover_min(universe, sets)["cover"], ["A", "B"])
        result = set_cover_min(universe, sets, limit=2)
        self.assertEqual((result["method"], result["cover"]), ("greedy", ["A", "B", "C"]))
        self.assertTrue(result["complete"])
        sets.update({f"empty{i}": [] for i in range(16)})
        self.assertEqual(set_cover_min(universe, sets)["method"], "greedy")

    def test_missing_empty_and_malformed(self):
        self.assertEqual(set_cover_min([], {})["cover"], [])
        result = set_cover_min(["a", "b", "a"], {"one": ["a", "a", "outside"]})
        self.assertEqual(result["uncovered"], ["b"])
        self.assertEqual(result["unique"], {"one": ["a"]})
        self.assertFalse(result["complete"])
        for universe, sets, limit in (("a", {}, None), ([1], {}, None),
                                      (["a"], {"x": "a"}, None),
                                      (["a"], {"": []}, None),
                                      (["a"], {"x": [1]}, None),
                                      (["a"], {}, True), (["a"], {}, -1)):
            with self.assertRaises(ValueError):
                set_cover_min(universe, sets, limit=limit)


class FactComparisonCLI(unittest.TestCase):
    def invoke(self, command, payload):
        return subprocess.run(
            [sys.executable, "-S", "-B", str(Path(__file__).resolve().parents[1] / "pythdragoras.py"), command],
            input=payload, capture_output=True, timeout=20)

    def test_named_conditions_match_canonical_provider(self):
        request = {"facts": {"observed": ["a", "b"], "known": 7},
                   "conditions": {
                       "coverage": condition("covers_nonempty", ["a", "b"], "observed"),
                       "exact": condition("set_equals", ["a"], "observed"),
                       "missing": condition("==", 0, "unknown"),
                       "nonvacuous": condition("covers_nonempty", [], "observed"),
                   }}
        result = self.invoke("conditions", json.dumps(request).encode())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), compare_conditions(**request))
        self.assertEqual(json.loads(result.stdout),
                         {"coverage": True, "exact": False, "missing": None, "nonvacuous": False})

    def test_cover_matches_provider_and_retains_uncovered_and_method(self):
        for sets in ({"A": ["a", "b"], "B": ["b"], "C": ["c"]},
                     {"A": ["a"]}, {f"s{i}": ["a"] for i in range(19)}):
            request = {"universe": ["a", "b", "c"], "candidate_sets": sets}
            result = self.invoke("set-cover", json.dumps(request).encode())
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), set_cover_min(**request))

    def test_reject_invalid_input_without_partial_verdict(self):
        cases = [
            ("conditions", b'{"facts":{},"conditions":{}}'),
            ("conditions", b'{"facts":{},"facts":{},"conditions":{}}'),
            ("conditions", b'{"facts":{"x":NaN},"conditions":{}}'),
            ("conditions", b'{"facts":{},"conditions":{},"extra":true}'),
            ("conditions", b"\xff"),
            ("conditions", b" " * ((1 << 20) + 1)),
            ("set-cover", b'{"universe":["a"],"candidate_sets":{"x":[1]}}'),
            ("set-cover", b'{"universe":["a"],"candidate_sets":{},"limit":100}'),
        ]
        for command, payload in cases:
            with self.subTest(command=command, size=len(payload)):
                result = self.invoke(command, payload)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
