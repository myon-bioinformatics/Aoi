"""Scalar and finite-set condition evaluation for observation-driven decisions."""
import copy
import itertools
import json
from pathlib import Path
import subprocess
import sys
from pythlib.conditions import (COMPARISON_OPS, ConditionError, compare_condition, compare_conditions, conjunction,
                                disjunction, set_cover_min)
import pytest


def condition(op, value, col="elapsed"):
    return {"col": col, "op": op, "value": value}


class TestFactComparisons:
    def test_grace_boundary(self, subtests):
        for n, expected in ((3599, False), (3600, True), (3601, True)):
            with subtests.test(n=n):
                assert compare_condition({"elapsed": n}, condition(">=", 3600)) is expected

    def test_known_zero_false_and_unknown_differ(self):
        assert compare_condition({"elapsed": 0}, condition("==", 0)) is True
        assert compare_condition({"elapsed": False}, condition("==", False)) is True
        assert compare_condition({"elapsed": False}, condition("==", True)) is False
        for facts in ({}, {"elapsed": None}):
            assert compare_condition(facts, condition(">=", 3600)) is None
            assert compare_condition(facts, condition("!=", 3600)) is None

    def test_comparisons_without_coercion(self):
        for op, expected in (("<", True), ("<=", True), (">", False),
                             (">=", False), ("==", False), ("!=", True)):
            assert compare_condition({"elapsed": 1}, condition(op, 1.5)) is expected
        assert compare_condition({"elapsed": 2**100 + 1}, condition(">", 2**100))
        assert compare_condition({"elapsed": "main"}, condition("==", "main"))
        assert not compare_condition({"elapsed": "PR"}, condition("==", "main"))

    def test_invalid_not_unknown_or_false(self, subtests):
        for facts, rule in (({"elapsed": True}, condition("==", 1)),
                            ({"elapsed": "1"}, condition("!=", 1)),
                            ({"elapsed": float("nan")}, condition("==", 1)),
                            ({}, condition("==", float("inf"))),
                            ({}, condition("==", None)),
                            ({}, condition(">", False)),
                            ({}, condition("eval", 1)),
                            ({}, condition("==", 1, "")),
                            ([], condition("==", 1))):
            with subtests.test(facts=facts, rule=rule), pytest.raises(ConditionError):
                compare_condition(facts, rule)

    def test_set_conditions_match_independent_membership_oracle(self, subtests):
        subsets = [tuple(v for v, included in zip((1, 2, 3), flags) if included)
                   for flags in itertools.product((False, True), repeat=3)]
        for actual, target in itertools.product(subsets, repeat=2):
            facts = {"elapsed": list(actual) + list(actual)}
            with subtests.test(actual=actual, target=target):
                assert compare_condition(facts, condition("intersects", target)) is any(item in actual for item in target)
                assert compare_condition(facts, condition("contains_all", target)) is all(item in actual for item in target)

    def test_set_observation_unknown_is_not_an_empty_collection(self):
        for op in ("intersects", "contains_all"):
            for facts in ({}, {"elapsed": None}):
                assert compare_condition(facts, condition(op, [])) is None
                assert compare_condition(facts, condition(op, [1])) is None
            assert not compare_condition({"elapsed": []}, condition(op, [1]))
        assert compare_condition({"elapsed": []}, condition("contains_all", []))
        assert not compare_condition({"elapsed": []}, condition("intersects", []))

    def test_composite_ids_and_types_are_preserved(self):
        profile = ("ONTO", ("ONTO", "TaxOntOy"))
        facts = {"elapsed": {profile, ("code", 1, 2), ("code", 1, 3)}}
        original = facts["elapsed"].copy()
        assert compare_condition(facts, condition("intersects", [["ONTO", ["ONTO", "TaxOntOy"]]]))
        assert compare_condition(facts, condition("contains_all", [["code", 1, 2], ["code", 1, 3]]))
        assert not compare_condition(facts, condition("intersects", [["ONTO", ["TaxOntOy", "ONTO"]]]))
        assert not compare_condition(facts, condition("intersects", [["code", True, 2]]))
        assert not compare_condition({"elapsed": [True]}, condition("intersects", [1]))
        assert compare_condition({"elapsed": frozenset({1})}, condition("contains_all", [1.0]))
        assert facts["elapsed"] == original

    def test_set_invalid_values_fail_even_when_observation_is_missing(self, subtests):
        for op in ("intersects", "contains_all"):
            for value in ("123", {"1": 2}, 1, None, [None], [float("nan")], [{"id": 1}]):
                with subtests.test(op=op, value=value), pytest.raises(ConditionError):
                    compare_condition({}, condition(op, value))
            for value in ("123", {"1": 2}, 1, [None], [float("inf")], iter([1])):
                with subtests.test(op=op, observed=value), pytest.raises(ConditionError):
                    compare_condition({"elapsed": value}, condition(op, [1]))

    def test_polars_comparison_table_matches_scalar_core(self):
        # Existing optional analysis dependency; no runtime dependency added.
        try:
            import polars as pl
        except ImportError:
            pytest.skip("Polars parity runs in the analysis environment")
        from pythlib.propositions import OPS, _cond
        assert COMPARISON_OPS == OPS
        rows = [None, -1, 0, 1, 2]
        frame = pl.DataFrame({"elapsed": rows})
        for op, threshold in itertools.product(("<", "<=", ">", ">=", "==", "!="), (0, 1)):
            rule = condition(op, threshold)
            expected = frame.select(_cond([rule], frame.columns)).to_series().to_list()
            assert [compare_condition({"elapsed": x}, rule) for x in rows] == expected


class TestNamedConditions:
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
        assert compare_conditions(facts, rules) == {
            "covered": True, "forbidden_absent": True, "missing": None,
            "exact": False, "known_empty": True,
        }
        assert (facts, rules) == before
        assert list(compare_conditions(facts, rules)) == list(rules)

    def test_named_conditions_reject_empty_invalid_and_masked_errors(self, subtests):
        valid = condition("==", 1)
        for rules in ({}, [], {" ": valid}, {1: valid},
                      {"ok": valid, "bad": condition("unknown", 1)}):
            with subtests.test(rules=rules), pytest.raises(ConditionError):
                compare_conditions({"elapsed": 1}, rules)
        with pytest.raises(ConditionError):
            compare_conditions([], {"ok": valid})

    def test_nonvacuous_coverage_is_nonempty_and_has_no_missing_members(self, subtests):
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
            with subtests.test(required=required, observed=observed):
                assert compare_condition(facts, rule) is oracle
                assert (facts, rule) == original

        assert compare_condition({"observed": []},
                                          condition("contains_all", [], "observed"))
        assert not compare_condition({"observed": []},
                                           condition("covers_nonempty", [], "observed"))
        assert not compare_condition({},
                                           condition("covers_nonempty", [], "observed"))
        assert compare_condition({},
                                            condition("covers_nonempty", ["a"], "observed")) is None
        assert compare_condition({"observed": None},
                                            condition("covers_nonempty", ["a"], "observed")) is None
        assert compare_conditions({"observed": []}, {
            "required_coverage": condition("covers_nonempty", ["a"], "observed"),
            "empty_universe": condition("covers_nonempty", [], "observed"),
            "old_vacuity": condition("contains_all", [], "observed"),
        }) == {"required_coverage": False, "empty_universe": False, "old_vacuity": True}
        assert compare_condition({"observed": ["a", "extra"]},
                                          condition("covers_nonempty", ["a"], "observed"))
        assert not compare_condition({"observed": ["a", "extra"]},
                                           condition("set_equals", ["a"], "observed"))
        for invalid in (["a", None], [float("nan")], {"a": 1}, "a"):
            with subtests.test(invalid=invalid), pytest.raises(ConditionError):
                compare_condition({"observed": invalid},
                                  condition("covers_nonempty", [], "observed"))

    def test_new_set_conditions_match_independent_oracles(self, subtests):
        subsets = [tuple(v for v, included in zip((1, 2, 3), flags) if included)
                   for flags in itertools.product((False, True), repeat=3)]
        for actual, target in itertools.product(subsets, repeat=2):
            with subtests.test(actual=actual, target=target):
                facts = {"elapsed": list(actual) + list(actual)}
                assert compare_condition(facts, condition("disjoint", target)) is (not any(item in actual for item in target))
                assert compare_condition(facts, condition("set_equals", target)) is (all(item in actual for item in target)
                              and all(item in target for item in actual))
        for op in ("disjoint", "set_equals"):
            assert compare_condition({}, condition(op, [])) is None
            assert compare_condition({"elapsed": None}, condition(op, [])) is None
            with pytest.raises(ConditionError):
                compare_condition({}, condition(op, [None]))
            with pytest.raises(ConditionError):
                compare_condition({"elapsed": [float("nan")]}, condition(op, []))
        assert compare_condition({"elapsed": [True]}, condition("disjoint", [1]))
        assert not compare_condition({"elapsed": [True]}, condition("set_equals", [1]))


class TestOrderedConditions:
    def test_order_and_multiplicity_match_independent_oracle(self, subtests):
        sequences = [seq for length in range(4) for seq in itertools.product(("a", "b"), repeat=length)]
        for actual, target in itertools.product(sequences, repeat=2):
            facts = {"observed": list(actual)}
            rule = condition("sequence_equals", target, "observed")
            before = copy.deepcopy((facts, rule))
            with subtests.test(actual=actual, target=target):
                assert compare_condition(facts, rule) is (actual == target)
                assert (facts, rule) == before

    def test_typed_composite_sequences_round_trip_through_json(self):
        facts = {"observed": [("home", 1), ("school", True), ("home", 1.0)]}
        rule = condition("sequence_equals", [["home", 1.0], ["school", True], ["home", 1]], "observed")
        assert compare_condition(facts, rule)
        assert compare_condition(json.loads(json.dumps(facts)), rule)
        rule["value"][1][1] = 1
        assert not compare_condition(facts, rule)
        assert not compare_condition({"elapsed": [["a", "b"]]}, condition("sequence_equals", [["b", "a"]]))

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
        assert compare_conditions(facts, rules) == {
            "route": True, "reordered": False, "missing_visit": False,
            "same_members": True, "unobserved": None, "known_empty": True, "required_visit": False,
        }
        assert (facts, rules) == before
        assert compare_condition({"elapsed": None}, condition("sequence_equals", ["a"])) is None

    def test_sequence_rejects_unordered_or_invalid_inputs_before_comparison(self, subtests):
        for value in (None, "ab", {"a": 1}, {"a"}, frozenset({"a"}), iter(["a"]),
                      1, [None], [float("nan")], [[float("inf")]], [{"a": 1}]):
            with subtests.test(target=value), pytest.raises(ConditionError):
                compare_condition({}, condition("sequence_equals", value))
        for value in ("ab", {"a": 1}, {"a"}, frozenset({"a"}), iter(["a"]),
                      1, [None], [float("nan")], [[float("inf")]], [{"a": 1}]):
            with subtests.test(observed=value), pytest.raises(ConditionError):
                compare_condition({"elapsed": value}, condition("sequence_equals", []))


class TestSetCover:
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
            assert result["cover"] == list(names)
            assert result["uncovered"] == sorted(set(universe) - hits)
            assert result["complete"] == (len(hits) == len(universe))
            assert result["method"] == "exact"
            assert result["unique"] == {
                n: [item for item in universe if item in sets[n]
                    and sum(item in members for members in sets.values()) == 1] for n in sets}
            assert sets == before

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
                    pytest.fail("unattainable target triggered unnecessary subset search")
                yield combo

        with patch("pythlib.conditions.itertools.combinations", counted):
            result = set_cover_min(["a", "missing"], sets)
            assert result["cover"] == ["s00"]
            assert result["uncovered"] == ["missing"]
            assert not result["complete"]
            assert result["method"] == "exact"
            assert visited == [(), ("s00",)]
            visited.clear()
            result = set_cover_min(["missing"], sets)
            assert result["cover"] == []
            assert result["uncovered"] == ["missing"]
            assert not result["complete"]
            assert result["method"] == "exact"
            assert visited == []
        assert sets == original

    def test_greedy_is_explicit_not_a_minimum_certificate(self):
        universe = list("123456")
        sets = {"A": list("123"), "B": list("456"), "C": list("2345")}
        assert set_cover_min(universe, sets)["cover"] == ["A", "B"]
        result = set_cover_min(universe, sets, limit=2)
        assert (result["method"], result["cover"]) == ("greedy", ["A", "B", "C"])
        assert result["complete"]
        sets.update({f"empty{i}": [] for i in range(16)})
        assert set_cover_min(universe, sets)["method"] == "greedy"

    def test_missing_empty_and_malformed(self):
        assert set_cover_min([], {})["cover"] == []
        result = set_cover_min(["a", "b", "a"], {"one": ["a", "a", "outside"]})
        assert result["uncovered"] == ["b"]
        assert result["unique"] == {"one": ["a"]}
        assert not result["complete"]
        for universe, sets, limit in (("a", {}, None), ([1], {}, None),
                                      (["a"], {"x": "a"}, None),
                                      (["a"], {"": []}, None),
                                      (["a"], {"x": [1]}, None),
                                      (["a"], {}, True), (["a"], {}, -1)):
            with pytest.raises(ValueError):
                set_cover_min(universe, sets, limit=limit)


class TestFactComparisonCLI:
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
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout) == compare_conditions(**request)
        assert json.loads(result.stdout) == {"coverage": True, "exact": False, "missing": None, "nonvacuous": False}

    def test_cover_matches_provider_and_retains_uncovered_and_method(self):
        for sets in ({"A": ["a", "b"], "B": ["b"], "C": ["c"]},
                     {"A": ["a"]}, {f"s{i}": ["a"] for i in range(19)}):
            request = {"universe": ["a", "b", "c"], "candidate_sets": sets}
            result = self.invoke("set-cover", json.dumps(request).encode())
            assert result.returncode == 0, result.stderr
            assert json.loads(result.stdout) == set_cover_min(**request)

    def test_reject_invalid_input_without_partial_verdict(self, subtests):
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
            with subtests.test(command=command, size=len(payload)):
                result = self.invoke(command, payload)
                assert result.returncode == 2, result.stderr
                assert result.stdout == b""


def test_explicit_kleene_combination_keeps_unknown_and_rejects_lookalikes():
    values = (True, False, None)
    assert conjunction([]) is True and disjunction([]) is False
    for size in range(1, 5):
        for verdicts in itertools.product(values, repeat=size):
            both = conjunction(verdicts)
            either = disjunction(iter(verdicts))  # any iterable, consumed once
            assert both is (False if False in verdicts else None if None in verdicts else True)
            assert either is (True if True in verdicts else None if None in verdicts else False)
            # De Morgan over the three values, with unknown as its own negation.
            flipped = [None if verdict is None else not verdict for verdict in verdicts]
            assert disjunction(flipped) is (None if both is None else not both)
    # 0 == False and 1 == True in Python: a count or a flag must never pass as a verdict.
    for lookalike in (0, 1, 0.0, "true", [], {}):
        for combine in (conjunction, disjunction):
            with pytest.raises(ConditionError, match="True, False or None"):
                combine([True, lookalike])
    facts = {"elapsed": 10}
    verdicts = compare_conditions(facts, {"fast": {"col": "elapsed", "op": "<", "value": 60},
                                          "quiet": {"col": "silence", "op": "<", "value": 5}})
    assert verdicts == {"fast": True, "quiet": None}
    assert conjunction(verdicts.values()) is None and disjunction(verdicts.values()) is True


class TestRangeObservations:
    def test_matches_independent_witness_point_oracle(self, subtests):
        bounds = (None, -2, -1, 0, 1, 2, 3)
        for lo, hi in itertools.product(bounds, repeat=2):
            if lo is None and hi is None:
                continue
            if lo is not None and hi is not None and lo > hi:
                continue
            for target in (-1, 0, 1, 2):
                candidates = [
                    target - 0.5, target, target + 0.5,
                    lo - 1 if lo is not None else target - 10,
                    hi + 1 if hi is not None else target + 10,
                ]
                if lo is not None:
                    candidates.append(lo)
                if hi is not None:
                    candidates.append(hi)
                witnesses = [
                    w for w in candidates
                    if (lo is None or w >= lo) and (hi is None or w <= hi)
                ]
                assert witnesses
                for op, fn in COMPARISON_OPS.items():
                    results = [fn(w, target) for w in witnesses]
                    oracle = True if all(results) else False if not any(results) else None
                    with subtests.test(lo=lo, hi=hi, op=op, target=target):
                        got = compare_condition({"x": {"min": lo, "max": hi}}, condition(op, target, "x"))
                        assert got is oracle

    def test_degenerate_point_interval_and_bigint_precision(self):
        for value in (-1, 0, 1, 2):
            for target in (-1, 0, 1, 2):
                for op in COMPARISON_OPS:
                    assert (
                        compare_condition({"x": {"min": value, "max": value}}, condition(op, target, "x"))
                        is compare_condition({"x": value}, condition(op, target, "x"))
                    )
        big = 2**100
        assert compare_condition({"x": {"min": big + 1, "max": big + 2}}, condition(">", big, "x")) is True
        assert compare_condition({"x": {"min": big + 1, "max": big + 2}}, condition("==", big, "x")) is False
        assert compare_condition({"x": {"min": big, "max": big}}, condition("==", big, "x")) is True
        assert compare_condition({"x": {"min": big, "max": big + 1}}, condition(">", big, "x")) is None

    def test_multi_condition_kleene_scenario(self):
        facts = {
            "straddling": {"min": 80_000, "max": 120_000},
            "above": {"min": 120_000, "max": None},
            "below": {"min": None, "max": 80_000},
        }
        verdicts = compare_conditions(facts, {
            "straddling_ok": condition(">=", 100_000, "straddling"),
            "above_ok": condition(">=", 100_000, "above"),
            "below_ok": condition(">=", 100_000, "below"),
        })
        assert verdicts == {"straddling_ok": None, "above_ok": True, "below_ok": False}
        assert conjunction([verdicts["straddling_ok"], verdicts["above_ok"]]) is None
        assert conjunction(verdicts.values()) is False

    def test_invalid_ranges_raise(self, subtests):
        bad_ranges = (
            {"min": 10, "max": 5},
            {"min": None, "max": None},
            {},
            {"min": 1},
            {"max": 2},
            {"min": 1, "max": 2, "extra": 0},
            {"min": True, "max": 2},
            {"min": 1, "max": False},
            {"min": "1", "max": 2},
            {"min": float("nan"), "max": 2},
            {"min": 1, "max": float("inf")},
            {"min": float("-inf"), "max": 2},
            {"min": [1], "max": 2},
        )
        for bad in bad_ranges:
            with subtests.test(bad=bad), pytest.raises(ConditionError):
                compare_condition({"x": bad}, condition(">=", 1, "x"))
        for rule in (
            condition("==", "text", "x"),
            condition("==", True, "x"),
            condition("intersects", [1], "x"),
            condition("sequence_equals", [1], "x"),
        ):
            with subtests.test(rule=rule), pytest.raises(ConditionError):
                compare_condition({"x": {"min": 1, "max": 2}}, rule)
        with pytest.raises(ConditionError):
            compare_condition({"x": 1}, condition(">=", {"min": 0, "max": 2}, "x"))

    def test_cli_conditions_round_trip_with_range_facts(self):
        request = {
            "facts": {
                "straddling": {"min": 80_000, "max": 120_000},
                "above": {"min": 120_000, "max": None},
                "below": {"min": None, "max": 80_000},
            },
            "conditions": {
                "straddling_ok": condition(">=", 100_000, "straddling"),
                "above_ok": condition(">=", 100_000, "above"),
                "below_ok": condition(">=", 100_000, "below"),
            },
        }
        result = subprocess.run(
            [sys.executable, "-S", "-B", str(Path(__file__).resolve().parents[1] / "pythdragoras.py"), "conditions"],
            input=json.dumps(request).encode(), capture_output=True, timeout=20,
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout) == compare_conditions(**request)
        assert json.loads(result.stdout) == {"straddling_ok": None, "above_ok": True, "below_ok": False}

