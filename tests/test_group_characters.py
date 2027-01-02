"""Tests for grouplib.characters (stdlib unittest only)."""

from __future__ import annotations

import unittest

from grouplib import (
    character_table,
    decompose_representation,
    tensor_product_character,
    verify_character_table,
)


class GroupCharactersTests(unittest.TestCase):
    def test_all_builtin_character_tables_pass_orthogonality(self) -> None:
        for name in ("C3", "C4", "C6", "D3", "D4", "D6", "Q8", "A4", "S4"):
            with self.subTest(group=name):
                tbl = character_table(name)
                self.assertEqual(tbl["schema"], "aoi-character-table/1")
                self.assertIs(tbl["ok"], True)
                self.assertLess(float(tbl["first_orthogonality_error"]), 1e-12)
                self.assertLess(float(tbl["second_orthogonality_error"]), 1e-12)
                self.assertIs(verify_character_table(tbl)["ok"], True)

    def test_d4_and_q8_share_identical_character_matrix(self) -> None:
        self.assertEqual(character_table("D4")["characters"], character_table("Q8")["characters"])

    def test_regular_and_clebsch_gordan_decompositions(self) -> None:
        s4 = character_table("S4")
        reg = decompose_representation(s4, [24, 0, 0, 0, 0])
        self.assertEqual(reg["schema"], "aoi-irrep-decomposition/1")
        self.assertEqual(reg["multiplicities"], {"A1": 1, "A2": 1, "E": 2, "T1": 3, "T2": 3})
        self.assertLess(float(reg["reconstructed_error"]), 1e-12)

        d3 = character_table("D3")
        self.assertEqual(tensor_product_character(d3, "E", "E")["multiplicities"], {"A1": 1, "A2": 1, "E": 1})

        d4 = character_table("D4")
        self.assertEqual(
            tensor_product_character(d4, "E", "E")["multiplicities"],
            {"A1": 1, "A2": 1, "B1": 1, "B2": 1},
        )

        d6 = character_table("D6")
        self.assertEqual(tensor_product_character(d6, "E1", "E1")["multiplicities"], {"A1": 1, "A2": 1, "E2": 1})
        self.assertEqual(tensor_product_character(d6, "E1", "E2")["multiplicities"], {"B1": 1, "B2": 1, "E1": 1})

        a4 = character_table("A4")
        self.assertEqual(
            tensor_product_character(a4, "T", "T")["multiplicities"],
            {"A": 1, "E1": 1, "E2": 1, "T": 2},
        )

        self.assertEqual(
            tensor_product_character(s4, "T1", "T2")["multiplicities"],
            {"A2": 1, "E": 1, "T1": 1, "T2": 1},
        )

    def test_negative_cases(self) -> None:
        with self.assertRaises(ValueError):
            character_table("NOPE")

        d3 = character_table("D3")
        with self.assertRaises(ValueError):
            decompose_representation(d3, [1, 0, 0])  # non-integer multiplicities
        with self.assertRaises(ValueError):
            decompose_representation(d3, [-1, -1, -1])  # negative multiplicity
        with self.assertRaises(ValueError):
            tensor_product_character(d3, "E", "MISSING")

        corrupt = dict(d3)
        corrupt["characters"] = [[1, 1, 1], [1, 1, 1], [2, -1, 0]]
        self.assertIs(verify_character_table(corrupt)["ok"], False)


if __name__ == "__main__":
    unittest.main()
