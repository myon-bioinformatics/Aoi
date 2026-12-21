"""LU, QR, and Cholesky on small dense matrices."""
import math
import unittest

import pythdragoras as generic


def _mul(A, B):
    return [[math.fsum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]


def _max_abs(A, B):
    return max(abs(A[i][j] - B[i][j]) for i in range(len(A)) for j in range(len(A[0])))


class DenseFactorizationTests(unittest.TestCase):
    def test_lu_reconstructs_a_pivoted_matrix(self):
        matrix = [[0.0, 2.0, 1.0], [1.0, 1.0, 0.0], [2.0, 0.0, 1.0]]
        P, L, U = generic.lu(matrix)
        self.assertLess(_max_abs(_mul(P, matrix), _mul(L, U)), 1e-12)
        self.assertEqual([L[i][i] for i in range(3)], [1.0, 1.0, 1.0])
        self.assertTrue(all(abs(L[i][j]) < 1e-15 for i in range(3) for j in range(i + 1, 3)))
        self.assertTrue(all(abs(U[i][j]) < 1e-15 for i in range(3) for j in range(i)))

    def test_qr_has_orthonormal_columns_and_reconstructs(self):
        matrix = [[1.0, 1.0], [1.0, 0.0], [0.0, 1.0]]
        Q, R = generic.qr(matrix)
        self.assertLess(_max_abs(_mul(Q, R), matrix), 1e-12)
        gram = _mul([[Q[i][j] for i in range(3)] for j in range(2)], Q)
        identity = [[1.0 if i == j else 0.0 for j in range(2)] for i in range(2)]
        self.assertLess(_max_abs(gram, identity), 1e-12)
        self.assertTrue(all(abs(R[i][j]) < 1e-15 for i in range(2) for j in range(i)))

    def test_cholesky_reconstructs_a_symmetric_positive_definite_matrix(self):
        matrix = [[4.0, 2.0, 0.0], [2.0, 5.0, 1.0], [0.0, 1.0, 3.0]]
        L = generic.cholesky(matrix)
        LT = [[L[j][i] for j in range(3)] for i in range(3)]
        self.assertLess(_max_abs(_mul(L, LT), matrix), 1e-12)
        self.assertTrue(all(abs(L[i][j]) < 1e-15 for i in range(3) for j in range(i + 1, 3)))

    def test_factorizations_reject_bad_shapes_and_singular_inputs(self):
        with self.assertRaises(ValueError):
            generic.lu([[1.0, 2.0]])
        with self.assertRaises(ValueError):
            generic.lu([[1.0, 2.0], [2.0, 4.0]])
        with self.assertRaises(ValueError):
            generic.qr([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
        with self.assertRaises(ValueError):
            generic.cholesky([[1.0, 2.0], [0.0, 1.0]])
        with self.assertRaises(ValueError):
            generic.cholesky([[1.0, 2.0], [2.0, 1.0]])


if __name__ == "__main__":
    unittest.main()
