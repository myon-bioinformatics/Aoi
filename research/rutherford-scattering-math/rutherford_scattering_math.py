#!/usr/bin/env python3
"""Judge Rutherford scattering trigonometric identities (stdlib only).

Algebraic checks for tan(θ/2)=κ/(2 b KE) rearranged, and
N∝1/sin⁴(θ/2) positivity / monotonicity on (0,π). No Monte Carlo.
"""

from __future__ import annotations

import argparse
import math
import sys


def tan_half_from_impact(*, kappa: float, b: float, ke: float) -> float:
    """tan(θ/2) = κ / (2 b KE)."""
    return kappa / (2.0 * b * ke)


def impact_from_angle(*, kappa: float, ke: float, theta: float) -> float:
    """Rearrangement: b = κ / (2 KE tan(θ/2))."""
    return kappa / (2.0 * ke * math.tan(theta / 2.0))


def differential_weight(theta: float) -> float:
    """Angular factor 1/sin⁴(θ/2) (unnormalized Rutherford dσ/dΩ toy)."""
    s = math.sin(theta / 2.0)
    return 1.0 / (s**4)


def unit_row(*, samples: int = 64) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    # R1: forward tan(θ/2) formula on a fixed sample, then invert θ via atan
    kappa, b, ke = 2.0, 0.5, 4.0
    tan_half = tan_half_from_impact(kappa=kappa, b=b, ke=ke)
    # Exact: 2/(2·0.5·4) = 2/4 = 0.5
    tan_value_error = abs(tan_half - 0.5)
    theta = 2.0 * math.atan(tan_half)
    # Round-trip: tan(θ/2) recovers
    roundtrip_error = abs(math.tan(theta / 2.0) - tan_half)

    # R2: algebraic rearrangement b = κ/(2 KE tan(θ/2)) recovers the impact
    b_back = impact_from_angle(kappa=kappa, ke=ke, theta=theta)
    rearrange_error = abs(b_back - b)

    # R3: for several (κ,b,KE), rearrangement is an involution
    rearrange_batch_error = 0.0
    for kappa_i, b_i, ke_i in (
        (1.0, 1.0, 1.0),
        (3.0, 0.25, 2.0),
        (0.5, 2.0, 5.0),
    ):
        th = 2.0 * math.atan(tan_half_from_impact(kappa=kappa_i, b=b_i, ke=ke_i))
        bb = impact_from_angle(kappa=kappa_i, ke=ke_i, theta=th)
        rearrange_batch_error = max(rearrange_batch_error, abs(bb - b_i))

    # R4: N∝1/sin⁴(θ/2) is positive on (0,π)
    pos_error = 0.0
    # Avoid endpoints: θ ∈ (ε, π−ε)
    eps = math.pi / (n + 1)
    weights = []
    thetas = []
    for k in range(1, n):
        th = eps + (math.pi - 2.0 * eps) * k / n
        w = differential_weight(th)
        thetas.append(th)
        weights.append(w)
        if w <= 0.0:
            pos_error = max(pos_error, 1.0 - w)

    # R5: strictly decreasing on (0,π) — larger θ ⇒ smaller weight
    mono_error = 0.0
    for i in range(1, len(weights)):
        if weights[i] >= weights[i - 1]:
            mono_error = max(mono_error, weights[i] - weights[i - 1] + 1.0)

    # R6: closed comparison at two fixed angles
    # θ=π/3 vs θ=2π/3: sin(π/6)=1/2 → weight=16; sin(π/3)=√3/2 → weight=16/9
    w_small = differential_weight(math.pi / 3.0)
    w_large = differential_weight(2.0 * math.pi / 3.0)
    fixed_small_error = abs(w_small - 16.0)
    fixed_large_error = abs(w_large - (16.0 / 9.0))
    fixed_order_error = 0.0 if w_small > w_large else 1.0

    return {
        "tan_value_error": tan_value_error,
        "roundtrip_error": roundtrip_error,
        "rearrange_error": rearrange_error,
        "rearrange_batch_error": rearrange_batch_error,
        "pos_error": pos_error,
        "mono_error": mono_error,
        "fixed_small_error": fixed_small_error,
        "fixed_large_error": fixed_large_error,
        "fixed_order_error": fixed_order_error,
    }


CHECKS = (
    ("R1a", "tan_value_error", 1e-12),
    ("R1b", "roundtrip_error", 1e-12),
    ("R2", "rearrange_error", 1e-12),
    ("R3", "rearrange_batch_error", 1e-12),
    ("R4", "pos_error", 1e-12),
    ("R5", "mono_error", 1e-12),
    ("R6a", "fixed_small_error", 1e-12),
    ("R6b", "fixed_large_error", 1e-12),
    ("R6c", "fixed_order_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--samples", type=int, default=64)
    args = parser.parse_args(argv)
    row = unit_row(samples=args.samples)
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
