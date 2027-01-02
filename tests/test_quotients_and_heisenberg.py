"""Tests for grouplib.quotients and grouplib.heisenberg (stdlib unittest only)."""

from __future__ import annotations

import math
import unittest

from grouplib import (
    abelianization,
    alternating_group,
    center,
    clock_matrix,
    commutator_subgroup,
    dihedral_group,
    generate_subgroup,
    is_normal_subgroup,
    left_cosets,
    quotient_group,
    right_cosets,
    shift_matrix,
    symmetric_group,
    verify_weyl_commutation,
    weyl_characteristic_function,
    weyl_heisenberg_group,
    weyl_heisenberg_inv,
    weyl_heisenberg_mul,
    weyl_operator,
)


def _mat_mul(a: list[list[complex]], b: list[list[complex]]) -> list[list[complex]]:
    n = len(a)
    return [[sum(a[i][m] * b[m][j] for m in range(n)) for j in range(n)] for i in range(n)]


def _mat_diff(a: list[list[complex]], b: list[list[complex]]) -> float:
    n = len(a)
    return max(abs(a[i][j] - b[i][j]) for i in range(n) for j in range(n))


class QuotientsAndHeisenbergTests(unittest.TestCase):
    def test_s4_mod_a4_is_c2(self) -> None:
        s4 = symmetric_group(4)
        a4 = alternating_group(4)
        self.assertTrue(is_normal_subgroup(s4, a4))
        self.assertEqual(left_cosets(s4, a4), right_cosets(s4, a4))
        q = quotient_group(s4, a4)
        self.assertEqual(q["schema"], "aoi-quotient-group/1")
        self.assertEqual(q["group_order"], 24)
        self.assertEqual(q["subgroup_order"], 12)
        self.assertEqual(q["quotient_order"], 2)
        self.assertEqual(q["element_orders"], [1, 2])
        self.assertIs(q["is_abelian"], True)
        self.assertEqual(q["cayley_table"], [[0, 1], [1, 0]])

    def test_a4_mod_v4_is_c3(self) -> None:
        a4 = alternating_group(4)
        v4 = generate_subgroup([(1, 0, 3, 2), (2, 3, 0, 1)])["elements"]
        self.assertEqual(len(v4), 4)
        self.assertTrue(is_normal_subgroup(a4, v4))
        q = quotient_group(a4, v4)
        self.assertEqual(q["quotient_order"], 3)
        self.assertEqual(sorted(q["element_orders"]), [1, 3, 3])
        self.assertIs(q["is_abelian"], True)

    def test_d4_mod_center_is_klein_four(self) -> None:
        d4 = dihedral_group(4)
        z = center(d4)
        self.assertEqual(len(z), 2)
        q = quotient_group(d4, z)
        self.assertEqual(q["quotient_order"], 4)
        self.assertEqual(q["element_orders"], [1, 2, 2, 2])
        self.assertIs(q["is_abelian"], True)

    def test_commutator_and_abelianization_of_s3_and_s4(self) -> None:
        s3 = symmetric_group(3)
        a3 = alternating_group(3)
        self.assertEqual(commutator_subgroup(s3), a3)
        ab_s3 = abelianization(s3)
        self.assertEqual(ab_s3["quotient_order"], 2)
        self.assertIs(ab_s3["is_abelian"], True)

        s4 = symmetric_group(4)
        ab_s4 = abelianization(s4)
        self.assertEqual(ab_s4["quotient_order"], 2)
        self.assertIs(ab_s4["is_abelian"], True)

    def test_quotient_negative_cases(self) -> None:
        s3 = symmetric_group(3)
        c2 = generate_subgroup([(1, 0, 2)])["elements"]
        self.assertFalse(is_normal_subgroup(s3, c2))
        self.assertNotEqual(left_cosets(s3, c2), right_cosets(s3, c2))
        with self.assertRaisesRegex(ValueError, "not normal"):
            quotient_group(s3, c2)

        s2_wrong_deg = symmetric_group(2)
        with self.assertRaisesRegex(ValueError, "degree"):
            left_cosets(s3, s2_wrong_deg)

        a3 = alternating_group(3)
        with self.assertRaisesRegex(ValueError, "subset"):
            quotient_group(a3, c2)

    def test_weyl_heisenberg_group_axioms_and_homomorphism(self) -> None:
        for d, expected_ring in ((2, "real"), (3, "eisenstein"), (4, "gaussian"), (6, "eisenstein")):
            with self.subTest(d=d):
                grp = weyl_heisenberg_group(d)
                self.assertEqual(grp["schema"], "aoi-weyl-heisenberg/1")
                self.assertEqual(grp["order"], d**3)
                self.assertEqual(grp["center_order"], d)
                self.assertEqual(grp["quotient_phase_space_order"], d**2)
                self.assertEqual(grp["ring"], expected_ring)
                self.assertEqual(grp["commutator_phase_index"], 1)

                elems = grp["elements"]
                ident = (0, 0, 0)
                check_elems = elems if d <= 4 else elems[::9]
                for g in check_elems:
                    g_inv = weyl_heisenberg_inv(d, g)
                    self.assertEqual(weyl_heisenberg_mul(d, g, g_inv), ident)
                    self.assertEqual(weyl_heisenberg_mul(d, g_inv, g), ident)

                samples = [(0, 1, 0), (0, 0, 1), (1, 1, 1), (d - 1, 1 % d, (d - 1) % d)]
                for g1 in samples:
                    m1 = weyl_operator(d, g1[1], g1[2], phase_index=g1[0])
                    for g2 in samples:
                        m2 = weyl_operator(d, g2[1], g2[2], phase_index=g2[0])
                        prod = weyl_heisenberg_mul(d, g1, g2)
                        m_prod = weyl_operator(d, prod[1], prod[2], phase_index=prod[0])
                        self.assertLess(_mat_diff(_mat_mul(m1, m2), m_prod), 1e-12)

    def test_verify_weyl_commutation(self) -> None:
        for d in (2, 3, 4, 6, 8):
            with self.subTest(d=d):
                report = verify_weyl_commutation(d)
                self.assertEqual(report["schema"], "aoi-weyl-commutation/1")
                self.assertIs(report["ok"], True)
                for key in (
                    "commutation_error",
                    "holonomy_error",
                    "x_order_error",
                    "z_order_error",
                    "fourier_z_to_x_error",
                    "fourier_x_to_z_dag_error",
                    "x_unitary_error",
                    "z_unitary_error",
                ):
                    self.assertLess(float(report[key]), 1e-12)

    def test_weyl_characteristic_function_parseval(self) -> None:
        for d in (3, 4, 6):
            with self.subTest(d=d):
                raw = [complex(math.cos(0.7 * k), math.sin(1.1 * k)) for k in range(d)]
                norm = math.sqrt(sum(abs(z) ** 2 for z in raw))
                state = [z / norm for z in raw]
                res = weyl_characteristic_function(state)
                self.assertEqual(res["schema"], "aoi-weyl-characteristic/1")
                self.assertEqual(res["dim"], d)
                self.assertLess(abs(float(res["norm_sq"]) - 1.0), 1e-12)
                self.assertLess(float(res["parseval_error"]), 1e-12)
                self.assertLess(abs(res["table"][0][0] - 1.0), 1e-12)

    def test_heisenberg_negative_inputs(self) -> None:
        for bad in (0, -1, True, 65):
            with self.assertRaises(ValueError):
                clock_matrix(bad)  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                shift_matrix(bad)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            weyl_heisenberg_group(13)
        with self.assertRaises(ValueError):
            weyl_characteristic_function([])
        with self.assertRaises(ValueError):
            weyl_characteristic_function([complex("nan"), 1.0])


if __name__ == "__main__":
    unittest.main()
