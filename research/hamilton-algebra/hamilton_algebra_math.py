#!/usr/bin/env python3
"""Judge Hamilton algebra (quaternions + Cayley–Hamilton) — math side only.

Quaternions: i²=j²=k²=ijk=−1, conjugation/norm multiplicative, rotation by
conjugation on a sample vector. Cayley–Hamilton: p(A)=0 for a fixed 2×2.
No Hamiltonian mechanics / Hamilton–Jacobi / optics (those → SciSeqInfSuites).
"""

from __future__ import annotations

import argparse
import math
import sys


Quaternion = tuple[float, float, float, float]  # (w, x, y, z)


def q_mul(a: Quaternion, b: Quaternion) -> Quaternion:
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return (
        w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
        w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
        w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
        w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
    )


def q_conj(q: Quaternion) -> Quaternion:
    w, x, y, z = q
    return (w, -x, -y, -z)


def q_norm(q: Quaternion) -> float:
    w, x, y, z = q
    return math.sqrt(w * w + x * x + y * y + z * z)


def q_err(a: Quaternion, b: Quaternion) -> float:
    return max(abs(a[i] - b[i]) for i in range(4))


def mat_mul2(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [
        [a[0][0] * b[0][0] + a[0][1] * b[1][0], a[0][0] * b[0][1] + a[0][1] * b[1][1]],
        [a[1][0] * b[0][0] + a[1][1] * b[1][0], a[1][0] * b[0][1] + a[1][1] * b[1][1]],
    ]


def unit_row() -> dict[str, float]:
    i = (0.0, 1.0, 0.0, 0.0)
    j = (0.0, 0.0, 1.0, 0.0)
    k = (0.0, 0.0, 0.0, 1.0)
    neg_one = (-1.0, 0.0, 0.0, 0.0)

    # H1: i² = j² = k² = ijk = −1
    i2 = q_mul(i, i)
    j2 = q_mul(j, j)
    k2 = q_mul(k, k)
    ijk = q_mul(q_mul(i, j), k)
    fund_error = max(q_err(i2, neg_one), q_err(j2, neg_one), q_err(k2, neg_one), q_err(ijk, neg_one))
    # Also ij=k, ji=-k as cross-check
    ij_error = q_err(q_mul(i, j), k)
    ji_error = q_err(q_mul(j, i), (-k[0], -k[1], -k[2], -k[3]))
    fund_error = max(fund_error, ij_error, ji_error)

    # H2: conjugation / norm multiplicative: |pq| = |p||q|, q q̄ = |q|²
    p = (1.0, 2.0, -1.0, 0.5)
    q = (0.5, -1.0, 2.0, 1.0)
    pq = q_mul(p, q)
    norm_mul_error = abs(q_norm(pq) - q_norm(p) * q_norm(q))
    qqbar = q_mul(q, q_conj(q))
    conj_norm_error = q_err(qqbar, (q_norm(q) ** 2, 0.0, 0.0, 0.0))
    conj_error = max(norm_mul_error, conj_norm_error)

    # H3: rotation by conjugation — 90° about z-axis: (1,0,0) → (0,1,0)
    # q = cos(θ/2) + sin(θ/2) k with θ=π/2 → (√2/2, 0, 0, √2/2)
    half = math.sqrt(0.5)
    qrot = (half, 0.0, 0.0, half)
    qrot_inv = q_conj(qrot)  # unit quaternion
    v = (0.0, 1.0, 0.0, 0.0)  # pure vector quaternion for (1,0,0)
    rotated = q_mul(q_mul(qrot, v), qrot_inv)
    # Expect (0, 0, 1, 0) ≈ pure (0,1,0)
    rot_error = q_err(rotated, (0.0, 0.0, 1.0, 0.0))

    # H4: Cayley–Hamilton for A = [[1, 2], [3, 4]]
    # χ(λ) = λ² - tr λ + det; tr=5, det=1*4-2*3=-2 → p(λ)=λ²-5λ-2? Wait det=-2
    # Actually char poly = λ² - (tr)λ + det = λ² - 5λ + (−2) = λ² - 5λ - 2? No: +det = -2
    # p(λ) = λ² - 5λ - 2, and p(A)=0: A² - 5A - 2I = 0
    a = [[1.0, 2.0], [3.0, 4.0]]
    tr = a[0][0] + a[1][1]
    det = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    a2 = mat_mul2(a, a)
    # p(A) = A² - tr A + det I
    pa = [
        [a2[0][0] - tr * a[0][0] + det * 1.0, a2[0][1] - tr * a[0][1]],
        [a2[1][0] - tr * a[1][0], a2[1][1] - tr * a[1][1] + det * 1.0],
    ]
    ch_error = max(abs(pa[0][0]), abs(pa[0][1]), abs(pa[1][0]), abs(pa[1][1]))

    return {
        "fund_error": fund_error,
        "conj_error": conj_error,
        "rot_error": rot_error,
        "cayley_hamilton_error": ch_error,
    }


CHECKS = (
    ("H1", "fund_error", 1e-12),
    ("H2", "conj_error", 1e-12),
    ("H3", "rot_error", 1e-12),
    ("H4", "cayley_hamilton_error", 1e-12),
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
