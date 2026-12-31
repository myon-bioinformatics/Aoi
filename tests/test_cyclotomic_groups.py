"""Unit tests for Aoi grouplib.cyclotomic (Z[i] 90°, Z[ω] 60°/120°, C_n, C_m ≀ S_d, G(m,p,d))."""

from __future__ import annotations

import cmath
import itertools
import math
import unittest

from grouplib import (
    angle_to_cyclic_order,
    complex_monomial_act,
    complex_monomial_compose,
    complex_monomial_det,
    complex_monomial_identity,
    complex_monomial_invert,
    complex_monomial_matrix,
    complex_monomial_order,
    complex_reflection_group,
    complex_torus_group,
    cyclic_phase_group,
    eisenstein_add,
    eisenstein_conj,
    eisenstein_mul,
    eisenstein_norm,
    eisenstein_rotate_60,
    eisenstein_rotate_120,
    eisenstein_to_complex,
    gaussian_add,
    gaussian_conj,
    gaussian_mul,
    gaussian_norm,
    gaussian_rotate_90,
    gaussian_to_complex,
    root_of_unity,
    unitary_residual,
)


def _mat_mul(a: list[list[complex]], b: list[list[complex]]) -> list[list[complex]]:
    d = len(a)
    return [[sum(a[i][k] * b[k][j] for k in range(d)) for j in range(d)] for i in range(d)]


class GaussianAndEisensteinTests(unittest.TestCase):
    def test_gaussian_90_degree_c4(self) -> None:
        z = (3, -2)
        self.assertEqual(gaussian_mul((0, 1), (0, 1)), (-1, 0))
        self.assertEqual(gaussian_rotate_90(z, 4), z)
        self.assertEqual(gaussian_rotate_90((1, 0), 1), (0, 1))
        self.assertEqual(gaussian_rotate_90((1, 0), 2), (-1, 0))
        self.assertEqual(gaussian_rotate_90((1, 0), 3), (0, -1))
        for k in range(-4, 5):
            rot = gaussian_rotate_90(z, k)
            self.assertEqual(gaussian_norm(rot), gaussian_norm(z))
            expected = gaussian_to_complex(z) * (1j**k)
            self.assertLess(abs(gaussian_to_complex(rot) - expected), 1e-12)
        self.assertEqual(gaussian_mul(z, gaussian_conj(z)), (gaussian_norm(z), 0))
        self.assertEqual(gaussian_add((1, 2), (3, -5)), (4, -3))

    def test_eisenstein_60_and_120_degree_c6_c3(self) -> None:
        # ω² + ω + 1 = 0
        omega = (0, 1)
        omega2 = eisenstein_mul(omega, omega)
        self.assertEqual(omega2, (-1, -1))
        self.assertEqual(eisenstein_add(eisenstein_add(omega2, omega), (1, 0)), (0, 0))

        # Exact 60° orbit of 1 under ζ_6 = 1 + ω
        orbit = [eisenstein_rotate_60((1, 0), k) for k in range(7)]
        self.assertEqual(orbit, [(1, 0), (1, 1), (0, 1), (-1, 0), (-1, -1), (0, -1), (1, 0)])

        z = (2, -3)
        self.assertEqual(eisenstein_rotate_60(z, 6), z)
        self.assertEqual(eisenstein_rotate_120(z, 3), z)
        self.assertEqual(eisenstein_rotate_120(z, 1), eisenstein_rotate_60(z, 2))
        self.assertEqual(eisenstein_mul(z, eisenstein_conj(z)), (eisenstein_norm(z), 0))
        zeta6 = cmath.rect(1.0, math.pi / 3.0)
        for k in range(-6, 7):
            rot = eisenstein_rotate_60(z, k)
            self.assertEqual(eisenstein_norm(rot), eisenstein_norm(z))
            self.assertLess(abs(eisenstein_to_complex(rot) - eisenstein_to_complex(z) * (zeta6**k)), 1e-12)

    def test_angles_and_cyclic_character_orthogonality(self) -> None:
        self.assertEqual((angle_to_cyclic_order(60)["order"], angle_to_cyclic_order(60)["ring"]), (6, "eisenstein"))
        self.assertEqual((angle_to_cyclic_order(120)["order"], angle_to_cyclic_order(120)["ring"]), (3, "eisenstein"))
        self.assertEqual((angle_to_cyclic_order(90)["order"], angle_to_cyclic_order(90)["ring"]), (4, "gaussian"))
        self.assertEqual((angle_to_cyclic_order(180)["order"], angle_to_cyclic_order(180)["ring"]), (2, "real"))
        self.assertEqual((angle_to_cyclic_order(45)["order"], angle_to_cyclic_order(45)["ring"]), (8, "cyclotomic"))

        self.assertEqual(root_of_unity(4, 1), 1j)
        self.assertEqual(root_of_unity(4, 3), -1j)
        self.assertEqual(root_of_unity(6, 3), -1.0 + 0.0j)

        for n in (1, 2, 3, 4, 6, 8, 12):
            grp = cyclic_phase_group(n)
            self.assertEqual(grp["order"], n)
            self.assertLess(grp["orthogonality_error"], 1e-12)


class ComplexDimensionGroupTests(unittest.TestCase):
    def test_monomial_matrix_composition_unitarity_and_norm(self) -> None:
        m = 6
        g1 = {"perm": (1, 2, 0), "phases": (1, 3, 5)}
        g2 = {"perm": (2, 1, 0), "phases": (2, 0, 4)}
        prod = complex_monomial_compose(m, g1, g2)
        u1 = complex_monomial_matrix(m, g1)
        u2 = complex_monomial_matrix(m, g2)
        u12 = complex_monomial_matrix(m, prod)
        mat_prod = _mat_mul(u1, u2)
        for i in range(3):
            for j in range(3):
                self.assertLess(abs(u12[i][j] - mat_prod[i][j]), 1e-12)

        inv = complex_monomial_invert(m, g1)
        self.assertEqual(complex_monomial_compose(m, g1, inv), complex_monomial_identity(m, 3))
        self.assertLess(unitary_residual(u1), 1e-12)

        # Determinant check for 2x2 monomial matrix
        h = {"perm": (1, 0), "phases": (1, 2)}
        uh = complex_monomial_matrix(6, h)
        det_direct = uh[0][0] * uh[1][1] - uh[0][1] * uh[1][0]
        self.assertLess(abs(complex_monomial_det(6, h) - det_direct), 1e-12)
        self.assertEqual(complex_monomial_order(6, h), 4)

        vec = (1.0 + 2.0j, -0.5 + 1.5j, 0.25 - 0.75j)
        out = complex_monomial_act(m, g1, vec)
        norm_in = sum(abs(v) ** 2 for v in vec)
        norm_out = sum(abs(v) ** 2 for v in out)
        self.assertAlmostEqual(norm_in, norm_out, places=12)

    def test_monomial_order_matches_iterated_composition(self) -> None:
        # Independent exact multiplication witness, including fixed points
        # and negative phase representatives, not another cycle formula.
        for m in range(1, 7):
            for d in range(1, 4):
                identity = complex_monomial_identity(m, d)
                for perm in itertools.permutations(range(d)):
                    for phases in itertools.product(range(m), repeat=d):
                        elem = {"perm": perm, "phases": tuple(k - m for k in phases)}
                        current = identity
                        for step in range(1, 129):
                            current = complex_monomial_compose(m, current, elem)
                            if current == identity:
                                break
                        else:
                            self.fail(f"small group orbit failed to close: {elem}")
                        self.assertEqual(complex_monomial_order(m, elem), step)
                        if step > 1:
                            with self.assertRaisesRegex(ValueError, "exceeds max_order"):
                                complex_monomial_order(m, elem, max_order=step - 1)

    def test_monomial_order_large_cycles_and_cap(self) -> None:
        # Cycle lengths 3, 5 and 8, each accumulating phase index 1.
        elem = {
            "perm": (1, 2, 0, 4, 5, 6, 7, 3, 9, 10, 11, 12, 13, 14, 15, 8),
            "phases": (1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0),
        }
        self.assertEqual(complex_monomial_order(16, elem), 1920)
        with self.assertRaisesRegex(ValueError, "exceeds max_order=4096"):
            complex_monomial_order(128, elem)
        with self.assertRaisesRegex(ValueError, "exceeds max_order=15359"):
            complex_monomial_order(128, elem, max_order=15359)
        self.assertEqual(complex_monomial_order(128, elem, max_order=15360), 15360)
        with self.assertRaises(ValueError):
            complex_monomial_order(4, {"perm": tuple(range(17)), "phases": (0,) * 17})
        with self.assertRaises(ValueError):
            complex_monomial_order(4, complex_monomial_identity(4, 1), max_order=True)

    def test_unitary_residual_rejects_nonfinite_entries(self) -> None:
        for matrix in (
            [[complex(math.nan, 0.0)]], [[complex(0.0, math.nan)]],
            [[complex(math.inf, 0.0)]], [[complex(0.0, -math.inf)]],
            [[1, 0], [0, complex(math.nan, 0.0)]],
            [], [[1, 0]], [[1], [0]],
        ):
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                unitary_residual(matrix)
        self.assertEqual(unitary_residual([[1j, 0], [0, -1j]]), 0.0)
        self.assertEqual(unitary_residual([[2.0]]), 3.0)
        self.assertEqual(unitary_residual([[complex(1e308, 1e308)]]), math.inf)

    def test_torus_and_shephard_todd_reflection_groups(self) -> None:
        torus = complex_torus_group((4, 6))
        self.assertEqual(torus["order"], 24)
        self.assertTrue(torus["is_abelian"])

        self.assertEqual(complex_reflection_group(4, 1, 1)["order"], 4)
        self.assertEqual(complex_reflection_group(6, 1, 1)["order"], 6)
        self.assertEqual(complex_reflection_group(4, 1, 2)["order"], 32)
        self.assertEqual(complex_reflection_group(6, 1, 2)["order"], 72)
        d3 = complex_reflection_group(3, 3, 2)
        self.assertEqual(d3["order"], 6)
        self.assertFalse(d3["is_abelian"])
        g422 = complex_reflection_group(4, 2, 2)
        self.assertEqual(g422["order"], 16)
        # Verify closure on G(4, 2, 2)
        elems = {(e["perm"], e["phases"]) for e in g422["elements"]}
        for a in g422["elements"]:
            for b in g422["elements"]:
                c = complex_monomial_compose(4, a, b)
                self.assertIn((c["perm"], c["phases"]), elems)
        self.assertEqual(complex_reflection_group(2, 1, 3)["order"], 48)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            gaussian_rotate_90((1, 0), True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            eisenstein_mul((1, 2), (1,))  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            angle_to_cyclic_order(math.sqrt(2.0), max_order=24)
        with self.assertRaises(ValueError):
            complex_reflection_group(4, 3, 2)
        with self.assertRaises(ValueError):
            complex_reflection_group(6, 1, 4, max_order=100)
        with self.assertRaises(ValueError):
            complex_monomial_act(4, complex_monomial_identity(4, 2), (1.0,))


if __name__ == "__main__":
    unittest.main()
