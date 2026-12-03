"""Scalar condition evaluation for observation-driven decisions."""
import itertools
import unittest
from pythlib.conditions import COMPARISON_OPS, ConditionError, compare_condition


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


if __name__ == "__main__":
    unittest.main()
