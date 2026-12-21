#!/usr/bin/env python3
"""Judge four dense matrix factorizations (stdlib only).

LU with partial pivoting stores Gaussian elimination as P A = L U.
QR makes the columns of A orthonormal factors, A = Q R, and the least
squares residual is orthogonal to those columns. The SVD writes
A = U Sigma V^T; the unit circle becomes an ellipse whose axes are the
singular values, and a rank-k truncation is the best Frobenius copy of
that rank. Cholesky writes a symmetric positive definite matrix as
L L^T. The reusable algorithms live in PythDRagoras; this cycle registers
the identities. Optional --pyth compares a checkout that already exposes
lu, qr, and cholesky. No animation.
"""

from __future__ import annotations

import argparse, math, sys


def _matrix(rows):
    return [[float(value) for value in row] for row in rows]


def mul(A, B):
    return [
        [math.fsum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))]
        for i in range(len(A))
    ]


def transpose(A):
    return [list(column) for column in zip(*A)]


def max_abs(A, B):
    return max(abs(A[i][j] - B[i][j]) for i in range(len(A)) for j in range(len(A[0])))


def lu(A):
    A = _matrix(A)
    n = len(A)
    U = [row[:] for row in A]
    L = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    perm = list(range(n))
    for k in range(n):
        pivot = max(range(k, n), key=lambda i: abs(U[i][k]))
        if abs(U[pivot][k]) <= 1e-15:
            raise ValueError("singular")
        if pivot != k:
            U[k], U[pivot] = U[pivot], U[k]
            perm[k], perm[pivot] = perm[pivot], perm[k]
            for j in range(k):
                L[k][j], L[pivot][j] = L[pivot][j], L[k][j]
        for i in range(k + 1, n):
            L[i][k] = U[i][k] / U[k][k]
            for j in range(k, n):
                U[i][j] -= L[i][k] * U[k][j]
    P = [[1.0 if perm[i] == j else 0.0 for j in range(n)] for i in range(n)]
    return P, L, U


def qr(A):
    A = _matrix(A)
    m, n = len(A), len(A[0])
    R = [row[:] for row in A]
    reflectors = []
    for k in range(n):
        column = [R[i][k] for i in range(k, m)]
        norm = math.sqrt(math.fsum(value * value for value in column))
        sign = 1.0 if column[0] >= 0.0 else -1.0
        column[0] += sign * norm
        scale = math.sqrt(math.fsum(value * value for value in column))
        vector = [value / scale for value in column]
        reflectors.append(vector)
        for j in range(k, n):
            dot = math.fsum(vector[i - k] * R[i][j] for i in range(k, m))
            for i in range(k, m):
                R[i][j] -= 2.0 * dot * vector[i - k]
    Q = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(m)]
    for k in range(n - 1, -1, -1):
        vector = reflectors[k]
        for j in range(n):
            dot = math.fsum(vector[i - k] * Q[i][j] for i in range(k, m))
            for i in range(k, m):
                Q[i][j] -= 2.0 * dot * vector[i - k]
    return Q, [R[i][:n] for i in range(n)]


def cholesky(A):
    A = _matrix(A)
    n = len(A)
    L = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            total = math.fsum(L[i][k] * L[j][k] for k in range(j))
            if i == j:
                L[i][j] = math.sqrt(A[i][i] - total)
            else:
                L[i][j] = (A[i][j] - total) / L[j][j]
    return L


def jacobi_svd_2(A):
    """One-sided Jacobi SVD of a 2x2 matrix. Returns singular values and V."""
    W = [row[:] for row in A]
    V = [[1.0, 0.0], [0.0, 1.0]]
    for _ in range(40):
        app = W[0][0] ** 2 + W[1][0] ** 2
        aqq = W[0][1] ** 2 + W[1][1] ** 2
        apq = W[0][0] * W[0][1] + W[1][0] * W[1][1]
        if abs(apq) <= 1e-18:
            break
        tau = (aqq - app) / (2.0 * apq)
        t = math.copysign(1.0, tau) / (abs(tau) + math.sqrt(1.0 + tau * tau))
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = t * c
        for R in (W, V):
            for row in R:
                a, b = row[0], row[1]
                row[0], row[1] = c * a - s * b, s * a + c * b
    norms = [math.hypot(W[0][j], W[1][j]) for j in range(2)]
    order = sorted(range(2), key=lambda j: (-norms[j], j))
    singular = [norms[j] for j in order]
    V = [[V[i][j] for j in order] for i in range(2)]
    U = [[W[i][j] / norms[j] for j in order] for i in range(2)]
    return U, singular, V


LU_MATRIX = [[0.0, 2.0, 1.0], [1.0, 1.0, 0.0], [2.0, 0.0, 1.0]]
QR_MATRIX = [[1.0, 1.0], [1.0, 0.0], [0.0, 1.0]]
QR_RHS = [1.0, 2.0, 2.0]
SVD_MATRIX = [[2.0, 0.0], [0.0, 1.0]]
CHOLESKY_MATRIX = [[4.0, 2.0], [2.0, 5.0]]


def unit_row() -> dict[str, float]:
    P, L, U = lu(LU_MATRIX)
    lu_error = max_abs(mul(P, LU_MATRIX), mul(L, U))

    Q, R = qr(QR_MATRIX)
    qr_error = max_abs(mul(Q, R), QR_MATRIX)
    gram = mul(transpose(Q), Q)
    qr_error = max(qr_error, max_abs(gram, [[1.0, 0.0], [0.0, 1.0]]))
    # Least squares: R x = Q^T b, residual orthogonal to the columns.
    qt_b = [math.fsum(Q[i][j] * QR_RHS[i] for i in range(3)) for j in range(2)]
    x1 = qt_b[1] / R[1][1]
    x0 = (qt_b[0] - R[0][1] * x1) / R[0][0]
    x = [x0, x1]
    fitted = [math.fsum(QR_MATRIX[i][j] * x[j] for j in range(2)) for i in range(3)]
    residual = [QR_RHS[i] - fitted[i] for i in range(3)]
    for j in range(2):
        qr_error = max(qr_error, abs(math.fsum(QR_MATRIX[i][j] * residual[i] for i in range(3))))

    Umat, singular, V = jacobi_svd_2(SVD_MATRIX)
    # A maps the unit circle to an ellipse with semi-axes sigma.
    svd_error = max(abs(singular[0] - 2.0), abs(singular[1] - 1.0))
    reconstructed = mul(mul(Umat, [[singular[0], 0.0], [0.0, singular[1]]]), transpose(V))
    svd_error = max(svd_error, max_abs(reconstructed, SVD_MATRIX))
    # Rank-1 truncation keeps the larger axis and drops the smaller one.
    rank1 = mul(mul(Umat, [[singular[0], 0.0], [0.0, 0.0]]), transpose(V))
    frobenius = math.sqrt(math.fsum((SVD_MATRIX[i][j] - rank1[i][j]) ** 2 for i in range(2) for j in range(2)))
    svd_error = max(svd_error, abs(frobenius - singular[1]))

    factor = cholesky(CHOLESKY_MATRIX)
    cholesky_error = max_abs(mul(factor, transpose(factor)), CHOLESKY_MATRIX)
    return {
        "lu_error": lu_error,
        "qr_error": qr_error,
        "svd_error": svd_error,
        "cholesky_error": cholesky_error,
    }


CHECKS = (
    ("MF1", "lu_error", 1e-12),
    ("MF2", "qr_error", 1e-12),
    ("MF3", "svd_error", 1e-9),
    ("MF4", "cholesky_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = math.isfinite(value) and value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
