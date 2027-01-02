"""Tests for grouplib.polyhedral (stdlib unittest only)."""

from __future__ import annotations

import math
import unittest

from grouplib import (
    ade_mckay_summary,
    binary_icosahedral_group,
    binary_octahedral_group,
    binary_tetrahedral_group,
    character_table,
    decompose_representation,
    polyhedral_rotation_group,
    so3_irrep_character,
    su2_irrep_character,
)


class PolyhedralGroupsTests(unittest.TestCase):
    def test_binary_polyhedral_groups_and_histograms(self) -> None:
        t2 = binary_tetrahedral_group()
        self.assertEqual(t2["schema"], "aoi-group-su2-polyhedral/1")
        self.assertEqual(t2["ade_type"], "E6")
        self.assertEqual(t2["order"], 24)
        self.assertEqual(t2["so3_order"], 12)
        self.assertIs(t2["contains_minus_identity"], True)
        self.assertEqual(t2["order_histogram"], {1: 1, 2: 1, 3: 8, 4: 6, 6: 8})

        o2 = binary_octahedral_group()
        self.assertEqual(o2["ade_type"], "E7")
        self.assertEqual(o2["order"], 48)
        self.assertEqual(o2["so3_order"], 24)
        self.assertIs(o2["contains_minus_identity"], True)
        self.assertEqual(o2["order_histogram"], {1: 1, 2: 1, 3: 8, 4: 18, 6: 8, 8: 12})

        i2 = binary_icosahedral_group()
        self.assertEqual(i2["ade_type"], "E8")
        self.assertEqual(i2["order"], 120)
        self.assertEqual(i2["so3_order"], 60)
        self.assertIs(i2["contains_minus_identity"], True)
        self.assertEqual(i2["order_histogram"], {1: 1, 2: 1, 3: 20, 4: 30, 5: 24, 6: 20, 10: 24})

    def test_so3_polyhedral_double_cover(self) -> None:
        expected = (
            ("T", 12, 24, "A4", {1: 1, 2: 3, 3: 8}),
            ("O", 24, 48, "S4", {1: 1, 2: 9, 3: 8, 4: 6}),
            ("I", 60, 120, "A5", {1: 1, 2: 15, 3: 20, 5: 24}),
        )
        for name, order, dorder, iso, hist in expected:
            with self.subTest(group=name):
                grp = polyhedral_rotation_group(name)
                self.assertEqual(grp["schema"], "aoi-group-so3-polyhedral/1")
                self.assertEqual(grp["order"], order)
                self.assertEqual(grp["double_cover_order"], dorder)
                self.assertEqual(grp["isomorphic_to"], iso)
                self.assertEqual(grp["order_histogram"], hist)
                self.assertLess(float(grp["max_orthogonality_error"]), 1e-12)
                self.assertLess(float(grp["max_det_error"]), 1e-12)

    def test_ade_mckay_summary(self) -> None:
        self.assertEqual(ade_mckay_summary("2C", n=6)["ade_type"], "A5")
        self.assertEqual(ade_mckay_summary("2D", n=2)["ade_type"], "D4")
        self.assertEqual(ade_mckay_summary("2T")["ade_type"], "E6")
        self.assertEqual(ade_mckay_summary("2O")["ade_type"], "E7")
        self.assertEqual(ade_mckay_summary("2I")["ade_type"], "E8")

    def test_so3_and_su2_irrep_characters_and_s4_decomposition(self) -> None:
        # O ≅ S4 conjugacy-class rotation angles: E, 6C2'(edge), 8C3, 6C4, 3C2(face)
        angles = (0.0, math.pi, 2.0 * math.pi / 3.0, math.pi / 2.0, math.pi)
        s4 = character_table("S4")
        expected_decomp = {
            0: {"A1": 1},
            1: {"T1": 1},
            2: {"E": 1, "T2": 1},
            3: {"A2": 1, "T1": 1, "T2": 1},
        }
        for l_val, exp in expected_decomp.items():
            with self.subTest(l=l_val):
                chi = [so3_irrep_character(l_val, ang) for ang in angles]
                res = decompose_representation(s4, chi)
                self.assertEqual(res["multiplicities"], exp)

        # Spin-1/2 double-cover sign flip at 2pi and revival at 4pi.
        self.assertAlmostEqual(su2_irrep_character(1, 0.0), 2.0, places=12)
        self.assertAlmostEqual(su2_irrep_character(1, math.tau), -2.0, places=12)
        self.assertAlmostEqual(su2_irrep_character(1, 2.0 * math.tau), 2.0, places=12)

    def test_negative_inputs(self) -> None:
        with self.assertRaises(ValueError):
            polyhedral_rotation_group("X")
        with self.assertRaises(ValueError):
            ade_mckay_summary("2Z")
        with self.assertRaises(ValueError):
            ade_mckay_summary("2C", n=1)
        with self.assertRaises(ValueError):
            so3_irrep_character(-1, 0.0)
        with self.assertRaises(ValueError):
            so3_irrep_character(True, 0.0)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            su2_irrep_character(1, float("nan"))


if __name__ == "__main__":
    unittest.main()
