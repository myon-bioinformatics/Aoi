#!/usr/bin/env python3
"""Judge four dense matrix factorizations (stdlib; PythDRagoras factors).

LU with partial pivoting stores Gaussian elimination as P A = L U.
QR makes the columns of A orthonormal factors, A = Q R, and the least
squares residual is orthogonal to those columns. The SVD writes
A = U Sigma V^T; the unit circle becomes an ellipse whose axes are the
singular values, and a rank-k truncation is the best Frobenius copy of
that rank. Cholesky writes a symmetric positive definite matrix as
L L^T. The factors come from PythDRagoras. This cycle only checks the
identities. No animation.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pythdragoras"))

from pythdragoras import cholesky, lu, qr, svd  # noqa: E402


def mul(A, B):
    return [
        [math.fsum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))]
        for i in range(len(A))
    ]


def transpose(A):
    return [list(column) for column in zip(*A)]


def max_abs(A, B):
    return max(abs(A[i][j] - B[i][j]) for i in range(len(A)) for j in range(len(A[0])))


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
    qt_b = [math.fsum(Q[i][j] * QR_RHS[i] for i in range(3)) for j in range(2)]
    x1 = qt_b[1] / R[1][1]
    x0 = (qt_b[0] - R[0][1] * x1) / R[0][0]
    x = [x0, x1]
    fitted = [math.fsum(QR_MATRIX[i][j] * x[j] for j in range(2)) for i in range(3)]
    residual = [QR_RHS[i] - fitted[i] for i in range(3)]
    for j in range(2):
        qr_error = max(qr_error, abs(math.fsum(QR_MATRIX[i][j] * residual[i] for i in range(3))))

    Umat, singular, Vt = svd(SVD_MATRIX)
    svd_error = max(abs(singular[0] - 2.0), abs(singular[1] - 1.0))
    reconstructed = mul(mul(Umat, [[singular[0], 0.0], [0.0, singular[1]]]), Vt)
    svd_error = max(svd_error, max_abs(reconstructed, SVD_MATRIX))
    rank1 = mul(mul(Umat, [[singular[0], 0.0], [0.0, 0.0]]), Vt)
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
