#!/usr/bin/env python3
"""Judge pre-registered Kirchhoff / circuit-algebra math propositions (stdlib only).

No SPICE. No SSIS. No FFSS. Linear-algebra identities on a tiny resistive
network, Wheatstone balance, ideal op-amp limit, and RC exponential ODE solution.
"""

from __future__ import annotations

import argparse
import math
import sys


def unit_row(*, samples: int = 32) -> dict[str, float]:
    n = samples
    if type(n) is not int or n < 8:
        raise SystemExit("samples must be an integer >= 8")

    # --- Tiny resistive ladder: Vs -- R1 -- n1 -- R2 -- gnd, with load R3 at n1.
    # Node voltages via conductance stamp (KCL linear system).
    vs = 12.0
    r1, r2, r3 = 1000.0, 2000.0, 2000.0
    # Nodes: v1 (mid after R1), v2 (after R2 toward gnd through R2? simplify:
    # Series R1-R2 across Vs, tap at midpoint node v1; R3 from v1 to gnd.
    # KCL at v1: (v1-vs)/R1 + v1/R2 + v1/R3 = 0
    # => v1*(1/R1+1/R2+1/R3) = vs/R1
    g = 1.0 / r1 + 1.0 / r2 + 1.0 / r3
    v1 = (vs / r1) / g
    i1 = (vs - v1) / r1
    i2 = v1 / r2
    i3 = v1 / r3
    kcl_error = abs(i1 - i2 - i3)
    # KVL around Vs-R1-R2 loop (R2 to gnd): vs = i1*R1 + i2*R2, and i2=v1/R2
    # Actually current through R2 is i2; voltage drop R1 + R2 path:
    # Path Vs -> R1 -> v1 -> R2 -> gnd -> Vs: vs - i1*R1 - i2*R2 = 0
    kvl_error = abs(vs - i1 * r1 - i2 * r2)

    # --- Wheatstone bridge: R1/R2 = R3/R4 ⇒ bridge mid voltage difference 0.
    # Top Vs, left divider R1-R2, right divider R3-R4, both to gnd.
    # Balance when R1/R2 = R3/R4.
    rb1, rb2, rb3, rb4 = 100.0, 200.0, 150.0, 300.0  # 100/200 = 150/300 = 0.5
    va = vs * rb2 / (rb1 + rb2)
    vb = vs * rb4 / (rb3 + rb4)
    wheatstone_ratio_error = abs(rb1 / rb2 - rb3 / rb4)
    wheatstone_bridge_error = abs(va - vb)

    # --- Ideal op-amp limit: inverting amp Vout = -Rf/Rin * Vin in the A→∞ limit.
    # Finite A model: Vout = A (0 - Vn), Vn from divider with Vin and Vout.
    # Vn = (Vin*Rf + Vout*Rin)/(Rin+Rf); Vout = -A Vn
    # Solve for Vout(A), compare to ideal -Rf/Rin*Vin as A→∞.
    vin = 1.0
    rin, rf = 1000.0, 10000.0
    ideal = -(rf / rin) * vin
    # Closed form: Vout = -A * Rf/(Rin + Rf + A*Rin) * (wait derive):
    # Vout = -A * (Vin*Rf + Vout*Rin)/(Rin+Rf)
    # Vout*(Rin+Rf) = -A Vin Rf - A Vout Rin
    # Vout*(Rin+Rf + A*Rin) = -A Vin Rf
    # Vout = -A * Rf * Vin / (Rin + Rf + A*Rin)
    gains = (1.0, 10.0, 1e3, 1e6, 1e9, 1e12)
    limit_errors = []
    for a_ol in gains:
        vout = -a_ol * rf * vin / (rin + rf + a_ol * rin)
        limit_errors.append(abs(vout - ideal))
    # Monotone approach: last error must be tiny; first much larger.
    opamp_limit_error = limit_errors[-1]
    opamp_monotone_ok = 1.0 if all(
        limit_errors[i] > limit_errors[i + 1] for i in range(len(limit_errors) - 1)
    ) else 0.0
    opamp_monotone_error = 0.0 if opamp_monotone_ok else 1.0

    # Virtual short at large A: Vn → 0 (= V+).
    a_large = 1e12
    vout_large = -a_large * rf * vin / (rin + rf + a_large * rin)
    vn = (vin * rf + vout_large * rin) / (rin + rf)
    virtual_short_error = abs(vn - 0.0)

    # --- RC step: V(t)=V∞(1-e^{-t/τ}) solves V' + V/τ = V∞/τ, V(0)=0.
    v_inf = 5.0
    tau = 0.002
    ode_error = 0.0
    ic_error = abs(v_inf * (1.0 - math.exp(0.0)) - 0.0)
    for k in range(n + 1):
        t = 5.0 * tau * k / n
        v = v_inf * (1.0 - math.exp(-t / tau))
        # Central difference for V' vs closed form V' = (V∞/τ) e^{-t/τ}
        h = 1e-8
        vp = v_inf * (1.0 - math.exp(-(t + h) / tau))
        vm = v_inf * (1.0 - math.exp(-(t - h) / tau))
        v_dot_num = (vp - vm) / (2.0 * h)
        v_dot_closed = (v_inf / tau) * math.exp(-t / tau)
        ode_residual = abs(v_dot_num + v / tau - v_inf / tau)
        ode_error = max(ode_error, ode_residual, abs(v_dot_num - v_dot_closed))

    return {
        "kcl_error": kcl_error,
        "kvl_error": kvl_error,
        "wheatstone_ratio_error": wheatstone_ratio_error,
        "wheatstone_bridge_error": wheatstone_bridge_error,
        "opamp_limit_error": opamp_limit_error,
        "opamp_monotone_error": opamp_monotone_error,
        "virtual_short_error": virtual_short_error,
        "rc_ic_error": ic_error,
        "rc_ode_error": ode_error,
    }


CHECKS = (
    ("K1a", "kcl_error", 1e-12),
    ("K1b", "kvl_error", 1e-12),
    ("K2a", "wheatstone_ratio_error", 1e-12),
    ("K2b", "wheatstone_bridge_error", 1e-12),
    ("K3a", "opamp_limit_error", 1e-8),
    ("K3b", "opamp_monotone_error", 1e-12),
    ("K3c", "virtual_short_error", 1e-8),
    ("K4a", "rc_ic_error", 1e-12),
    ("K4b", "rc_ode_error", 1e-6),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--samples", type=int, default=32)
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
