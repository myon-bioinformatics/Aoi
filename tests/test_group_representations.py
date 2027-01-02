"""Unit tests for Aoi grouplib.representations."""

from __future__ import annotations

import math
import unittest

from grouplib import (
    binary_cyclic_group,
    binary_dihedral_group,
    convolution_theorem_check,
    cyclic_dft,
    cyclic_idft,
    eisenstein_d6_orbit,
    gaussian_d4_orbit,
    reciprocal_basis_2d,
    su2_from_axis_angle,
    su2_mul,
    su2_to_so3,
    torus_dft,
    torus_idft,
    verify_projector_decomposition,
)


def _norm_sq_nested(obj) -> float:
    if isinstance(obj, list):
        return sum(_norm_sq_nested(x) for x in obj)
    return abs(complex(obj)) ** 2


def _max_diff_nested(a, b) -> float:
    if isinstance(a, list):
        return max(_max_diff_nested(x, y) for x, y in zip(a, b, strict=True))
    return abs(complex(a) - complex(b))


class GroupRepresentationsTests(unittest.TestCase):
    def test_dft_convolution_and_projectors(self) -> None:
        for n in (1, 3, 4, 6, 8):
            sig = [complex(k + 1, (-1) ** k * 0.5) for k in range(n)]
            spec = cyclic_dft(sig)
            back = cyclic_idft(spec)
            self.assertLess(max(abs(a - b) for a, b in zip(sig, back, strict=True)), 1e-11)
            self.assertAlmostEqual(sum(abs(x) ** 2 for x in sig), sum(abs(x) ** 2 for x in spec), places=10)

            b_sig = [complex(0.5 - k * 0.2, 0.3) for k in range(n)]
            conv_check = convolution_theorem_check(sig, b_sig)
            self.assertTrue(conv_check["ok"], conv_check)

        for n in (1, 3, 4, 6):
            proj = verify_projector_decomposition(n)
            self.assertTrue(proj["ok"], proj)

    def test_multidimensional_torus_dft_2d_and_3d(self) -> None:
        # 4 × 6 grid (90° × 60° torus)
        grid2 = [[complex(i + 0.25 * j, -0.5 * j) for j in range(6)] for i in range(4)]
        spec2 = torus_dft(grid2)
        back2 = torus_idft(spec2)
        self.assertLess(_max_diff_nested(grid2, back2), 1e-11)
        self.assertAlmostEqual(_norm_sq_nested(grid2), _norm_sq_nested(spec2), places=10)

        # 2 × 3 × 4 tensor
        grid3 = [[[complex(i + j - k, 0.1 * k) for k in range(4)] for j in range(3)] for i in range(2)]
        spec3 = torus_dft(grid3)
        back3 = torus_idft(spec3)
        self.assertLess(_max_diff_nested(grid3, back3), 1e-11)
        self.assertAlmostEqual(_norm_sq_nested(grid3), _norm_sq_nested(spec3), places=10)

    def test_d4_d6_lattice_orbits_and_reciprocal_basis(self) -> None:
        self.assertEqual(len(gaussian_d4_orbit((0, 0))), 1)
        self.assertEqual(len(gaussian_d4_orbit((1, 0))), 4)
        self.assertEqual(len(gaussian_d4_orbit((1, 1))), 4)
        self.assertEqual(len(gaussian_d4_orbit((2, 1))), 8)

        self.assertEqual(len(eisenstein_d6_orbit((0, 0))), 1)
        self.assertEqual(len(eisenstein_d6_orbit((1, 0))), 6)
        self.assertEqual(len(eisenstein_d6_orbit((2, 1))), 6)
        self.assertEqual(len(eisenstein_d6_orbit((3, 1))), 12)

        sq = reciprocal_basis_2d((1.0, 0.0), (0.0, 1.0))
        self.assertLess(sq["orthogonality_error"], 1e-12)
        self.assertAlmostEqual(sq["cell_area"], 1.0, places=12)

        hx = reciprocal_basis_2d((1.0, 0.0), (0.5, math.sqrt(3.0) * 0.5))
        self.assertLess(hx["orthogonality_error"], 1e-12)
        self.assertAlmostEqual(hx["cell_area"], math.sqrt(3.0) * 0.5, places=12)

    def test_su2_double_cover_and_binary_groups(self) -> None:
        u = su2_from_axis_angle((0.3, -0.4, 0.8), 1.2)
        neg_u = [[-c for c in r] for r in u]
        r1 = su2_to_so3(u)
        r2 = su2_to_so3(neg_u)
        self.assertLess(max(abs(r1[i][j] - r2[i][j]) for i in range(3) for j in range(3)), 1e-12)

        u_2pi = su2_from_axis_angle((0.0, 0.0, 1.0), math.tau)
        u_4pi = su2_mul(u_2pi, u_2pi)
        self.assertAlmostEqual(u_2pi[0][0].real, -1.0, places=12)
        self.assertAlmostEqual(u_4pi[0][0].real, 1.0, places=12)

        bc6 = binary_cyclic_group(6)
        self.assertEqual(bc6["order"], 12)
        self.assertTrue(bc6["half_turn_is_minus_identity"])
        self.assertEqual(binary_cyclic_group(4)["order"], 8)

        bd2 = binary_dihedral_group(2)  # Q_8
        self.assertEqual(bd2["order"], 8)
        self.assertEqual(binary_dihedral_group(6)["order"], 24)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            cyclic_dft([])
        with self.assertRaises(ValueError):
            convolution_theorem_check([1, 2], [1, 2, 3])
        with self.assertRaises(ValueError):
            reciprocal_basis_2d((1.0, 0.0), (2.0, 0.0))
        with self.assertRaises(ValueError):
            su2_from_axis_angle((0.0, 0.0, 0.0), 1.0)
        with self.assertRaises(ValueError):
            binary_dihedral_group(0)
        with self.assertRaises(ValueError):
            torus_dft([[1, 2], [3]])


if __name__ == "__main__":
    unittest.main()
