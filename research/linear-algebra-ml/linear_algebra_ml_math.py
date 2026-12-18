#!/usr/bin/env python3
"""Judge linear-algebra-for-ML identity checks (stdlib only).

Dims, Ax, AB, transpose, 2×2 inverse/det, eigenvalues, thin SVD reconstruction,
and least-squares normal equations. Does not re-check sigmoid/ReLU (see
research/sigmoid-neuron and research/deep-learning-formulas). No numpy.
"""

from __future__ import annotations

import argparse
import math
import sys


def mat_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    n, k = len(a), len(a[0])
    m = len(b[0])
    if len(b) != k:
        raise ValueError("incompatible shapes")
    out = [[0.0] * m for _ in range(n)]
    for i in range(n):
        for j in range(m):
            s = 0.0
            for t in range(k):
                s += a[i][t] * b[t][j]
            out[i][j] = s
    return out


def mat_vec(a: list[list[float]], v: list[float]) -> list[float]:
    return [sum(a[i][j] * v[j] for j in range(len(v))) for i in range(len(a))]


def transpose(a: list[list[float]]) -> list[list[float]]:
    return [[a[i][j] for i in range(len(a))] for j in range(len(a[0]))]


def det2(a: list[list[float]]) -> float:
    return a[0][0] * a[1][1] - a[0][1] * a[1][0]


def inv2(a: list[list[float]]) -> list[list[float]]:
    d = det2(a)
    if abs(d) < 1e-15:
        raise ValueError("singular")
    return [[a[1][1] / d, -a[0][1] / d], [-a[1][0] / d, a[0][0] / d]]


def svd2(a: list[list[float]]) -> tuple[list[list[float]], list[float], list[list[float]]]:
    """Thin SVD for a real 2×2 matrix via AᵀA eigendecomposition.

    Returns U (2×2), singular values (σ1≥σ2≥0), Vᵀ (2×2) with A = U Σ Vᵀ.
    """
    at = transpose(a)
    ata = mat_mul(at, a)
    # Eigenvalues of AᵀA: roots of λ² - tr λ + det = 0
    tr = ata[0][0] + ata[1][1]
    det = det2(ata)
    disc = max(0.0, tr * tr - 4.0 * det)
    root = math.sqrt(disc)
    l1 = 0.5 * (tr + root)
    l2 = 0.5 * (tr - root)
    s1 = math.sqrt(max(0.0, l1))
    s2 = math.sqrt(max(0.0, l2))

    def eigvec(lam: float) -> list[float]:
        # (AᵀA - λI) v = 0
        m00 = ata[0][0] - lam
        m01 = ata[0][1]
        m10 = ata[1][0]
        m11 = ata[1][1] - lam
        # Prefer the row with larger norm
        if abs(m00) + abs(m01) >= abs(m10) + abs(m11):
            # m00 v0 + m01 v1 = 0
            if abs(m01) >= abs(m00) and abs(m01) > 1e-15:
                v = [1.0, -m00 / m01]
            elif abs(m00) > 1e-15:
                v = [-m01 / m00, 1.0]
            else:
                v = [1.0, 0.0]
        else:
            if abs(m11) >= abs(m10) and abs(m11) > 1e-15:
                v = [1.0, -m10 / m11]
            elif abs(m10) > 1e-15:
                v = [-m11 / m10, 1.0]
            else:
                v = [0.0, 1.0]
        nrm = math.hypot(v[0], v[1])
        return [v[0] / nrm, v[1] / nrm]

    v1 = eigvec(l1)
    # Orthonormal partner for 2D
    v2 = [-v1[1], v1[0]]
    # Ensure v2 is eigenvector for l2 (flip if needed)
    ata_v2 = mat_vec(ata, v2)
    if sum(ata_v2[i] * v2[i] for i in range(2)) < 0 and l2 > 1e-15:
        v2 = [-v2[0], -v2[1]]
    vt = [v1, v2]  # rows of Vᵀ
    # U columns: u_i = A v_i / σ_i (or orthonormal completion if σ≈0)
    u_cols: list[list[float]] = []
    for sigma, v in ((s1, v1), (s2, v2)):
        av = mat_vec(a, v)
        if sigma > 1e-12:
            u_cols.append([av[0] / sigma, av[1] / sigma])
        else:
            # Any unit vector orthogonal to previous
            if u_cols:
                prev = u_cols[0]
                u_cols.append([-prev[1], prev[0]])
            else:
                u_cols.append([1.0, 0.0])
    # Fix orientation so det(U) and reconstruction stay consistent
    u = [[u_cols[0][0], u_cols[1][0]], [u_cols[0][1], u_cols[1][1]]]
    return u, [s1, s2], vt


def frobenius(a: list[list[float]], b: list[list[float]]) -> float:
    err = 0.0
    for i in range(len(a)):
        for j in range(len(a[0])):
            err += (a[i][j] - b[i][j]) ** 2
    return math.sqrt(err)


def unit_row() -> dict[str, float]:
    # L1: vector/matrix dims — 3-vector, 2×3 matrix
    v = [1.0, 2.0, 3.0]
    a23 = [[1.0, 0.0, -1.0], [2.0, 1.0, 0.0]]
    dims_ok = 1.0 if (len(v) == 3 and len(a23) == 2 and len(a23[0]) == 3) else 0.0
    dims_error = abs(dims_ok - 1.0)

    # L2: Ax dims and value
    ax = mat_vec(a23, v)  # 2-vector: [1-3, 2+2] = [-2, 4]
    ax_error = max(abs(ax[0] - (-2.0)), abs(ax[1] - 4.0), abs(len(ax) - 2))

    # L3: AB dims — (2×3)(3×2) → 2×2
    b32 = [[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]]
    ab = mat_mul(a23, b32)
    ab_dims_error = 0.0 if (len(ab) == 2 and len(ab[0]) == 2) else 1.0
    # ab = [[1-1, 0-1], [2+0, 0+1]] wait:
    # row0: [1*1+0*0+(-1)*1, 1*0+0*1+(-1)*1] = [0, -1]
    # row1: [2*1+1*0+0*1, 2*0+1*1+0*1] = [2, 1]
    ab_val_error = max(
        abs(ab[0][0] - 0.0),
        abs(ab[0][1] - (-1.0)),
        abs(ab[1][0] - 2.0),
        abs(ab[1][1] - 1.0),
    )
    ab_error = max(ab_dims_error, ab_val_error)

    # L4: transpose — (Aᵀ)ᵀ = A; (AB)ᵀ = Bᵀ Aᵀ
    at = transpose(a23)
    att_error = frobenius(transpose(at), a23)
    bt = transpose(b32)
    ab_t = transpose(ab)
    bt_at = mat_mul(bt, at)
    transpose_prod_error = frobenius(ab_t, bt_at)
    transpose_error = max(att_error, transpose_prod_error)

    # L5: inverse / det on 2×2
    m = [[4.0, 7.0], [2.0, 6.0]]
    d = det2(m)  # 24-14=10
    det_error = abs(d - 10.0)
    mi = inv2(m)
    ident = mat_mul(m, mi)
    inv_error = max(
        abs(ident[0][0] - 1.0),
        abs(ident[0][1] - 0.0),
        abs(ident[1][0] - 0.0),
        abs(ident[1][1] - 1.0),
    )
    inv_det_error = max(det_error, inv_error)

    # L6: eigenvalues — diagonalizable A = [[2,0],[0,5]]; Av=λv
    a_eig = [[2.0, 1.0], [0.0, 5.0]]  # eigenvalues 2,5; eigenvectors e1, ...
    # For λ=2: (A-2I)v=0 → [[0,1],[0,3]] v=0 → v=[1,0]
    # For λ=5: (A-5I)v=0 → [[-3,1],[0,0]] → v=[1,3]
    v2 = [1.0, 0.0]
    v5 = [1.0, 3.0]
    av2 = mat_vec(a_eig, v2)
    av5 = mat_vec(a_eig, v5)
    eig_error = max(
        abs(av2[0] - 2.0 * v2[0]),
        abs(av2[1] - 2.0 * v2[1]),
        abs(av5[0] - 5.0 * v5[0]),
        abs(av5[1] - 5.0 * v5[1]),
    )

    # L7: SVD reconstruction A ≈ U Σ Vᵀ
    a_svd = [[3.0, 1.0], [1.0, 2.0]]
    u, sigmas, vt = svd2(a_svd)
    sigma_mat = [[sigmas[0], 0.0], [0.0, sigmas[1]]]
    recon = mat_mul(mat_mul(u, sigma_mat), vt)
    svd_error = frobenius(recon, a_svd)

    # L8: least squares — normal equations Aᵀ A x̂ = Aᵀ b
    # Overdetermined: fit y ≈ c0 + c1 x for points (0,1),(1,2),(2,2)
    # A = [[1,0],[1,1],[1,2]], b=[1,2,2]
    a_ls = [[1.0, 0.0], [1.0, 1.0], [1.0, 2.0]]
    b_ls = [1.0, 2.0, 2.0]
    ata = mat_mul(transpose(a_ls), a_ls)
    atb = mat_vec(transpose(a_ls), b_ls)
    # Solve 2×2: ata x = atb
    x_hat = mat_vec(inv2(ata), atb)
    # Residual of normal equations
    lhs = mat_vec(ata, x_hat)
    normal_error = max(abs(lhs[0] - atb[0]), abs(lhs[1] - atb[1]))
    # Known closed form for this toy: x̂ = (7/6, 1/2)
    closed_error = max(abs(x_hat[0] - 7.0 / 6.0), abs(x_hat[1] - 0.5))
    ls_error = max(normal_error, closed_error)

    return {
        "dims_error": dims_error,
        "ax_error": ax_error,
        "ab_error": ab_error,
        "transpose_error": transpose_error,
        "inv_det_error": inv_det_error,
        "eig_error": eig_error,
        "svd_error": svd_error,
        "ls_error": ls_error,
    }


CHECKS = (
    ("L1", "dims_error", 1e-12),
    ("L2", "ax_error", 1e-12),
    ("L3", "ab_error", 1e-12),
    ("L4", "transpose_error", 1e-12),
    ("L5", "inv_det_error", 1e-12),
    ("L6", "eig_error", 1e-12),
    ("L7", "svd_error", 1e-9),
    ("L8", "ls_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = value < limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
