#!/usr/bin/env python3
"""Judge stationary-action identity on a toy 1-DOF path (calculus of variations).

S[q]=∫ L dt with L=T-V; a bent path q+εη (η ends=0) increases S to second
order, while energy T+V is conserved along the EL trajectory. Pure math —
no physical disk/bowl closed-form (SSIS) and no discrete Verlet (FFSS).
"""

from __future__ import annotations

import argparse
import math
import sys


def trapz(ys: list[float], h: float) -> float:
    total = 0.5 * (ys[0] + ys[-1])
    for y in ys[1:-1]:
        total += y
    return total * h


def unit_row(*, panels: int = 512) -> dict[str, float]:
    n = panels
    if type(n) is not int or n < 64:
        raise SystemExit("panels must be an integer >= 64")

    # Toy: harmonic oscillator L = (1/2) q̇² − (1/2) ω² q², ω=1
    # Use [0, π/2] so the interval is short of the first conjugate point at π;
    # classical path q(t)=sin(t) with q(0)=0, q(π/2)=1 is a local minimizer.
    t0, t1 = 0.0, 0.5 * math.pi
    omega = 1.0
    h = (t1 - t0) / n
    ts = [t0 + k * h for k in range(n + 1)]

    def path_sin(t: float) -> float:
        return math.sin(omega * t)

    def path_dot_sin(t: float) -> float:
        return omega * math.cos(omega * t)

    def action(q, qdot) -> float:
        ls = []
        for t in ts:
            qq = q(t)
            qd = qdot(t)
            kinetic = 0.5 * qd * qd
            potential = 0.5 * omega * omega * qq * qq
            ls.append(kinetic - potential)
        return trapz(ls, h)

    s0 = action(path_sin, path_dot_sin)

    # η(t)=t*(t1-t) vanishes at both endpoints.
    def eta(t: float) -> float:
        return t * (t1 - t)

    def eta_dot(t: float) -> float:
        return t1 - 2.0 * t

    # Bent path q_ε = q + ε η; compare S(ε) − S(0)
    # For a true minimizer, dS/dε|_{0}=0 and d²S/dε² > 0.
    epsilons = (1e-3, 2e-3, 4e-3)
    deltas = []
    for eps in epsilons:
        def q_eps(t, e=eps):
            return path_sin(t) + e * eta(t)

        def qd_eps(t, e=eps):
            return path_dot_sin(t) + e * eta_dot(t)

        deltas.append(action(q_eps, qd_eps) - s0)

    # Second-order: ΔS ≈ (1/2) S''(0) ε² with S''>0 ⇒ ΔS/ε² ≈ const > 0
    curvatures = [d / (e * e) for d, e in zip(deltas, epsilons)]
    # All positive and mutually close
    curv_min = min(curvatures)
    curv_spread = max(curvatures) - min(curvatures)
    stationary_second_order_ok = (
        1.0 if (curv_min > 0.0 and curv_spread < 0.1 * abs(curv_min) + 1e-6) else 0.0
    )
    # Also first-order should be tiny: (S(ε)-S(-ε))/(2ε) ≈ 0
    eps = 1e-3

    def q_p(t):
        return path_sin(t) + eps * eta(t)

    def qd_p(t):
        return path_dot_sin(t) + eps * eta_dot(t)

    def q_m(t):
        return path_sin(t) - eps * eta(t)

    def qd_m(t):
        return path_dot_sin(t) - eps * eta_dot(t)

    first_var = (action(q_p, qd_p) - action(q_m, qd_m)) / (2.0 * eps)
    first_var_error = abs(first_var)

    # Energy conservation along EL trajectory: E = T+V = 1/2 (should be const)
    energies = []
    for t in ts:
        qd = path_dot_sin(t)
        qq = path_sin(t)
        energies.append(0.5 * qd * qd + 0.5 * omega * omega * qq * qq)
    e_mean = sum(energies) / len(energies)
    energy_drift = max(abs(e - e_mean) for e in energies)
    energy_level_error = abs(e_mean - 0.5)

    # Bent path energy fluctuates more than the EL path.
    bent_energies = []
    for t in ts:
        qq = path_sin(t) + 0.05 * eta(t)
        qd = path_dot_sin(t) + 0.05 * eta_dot(t)
        bent_energies.append(0.5 * qd * qd + 0.5 * omega * omega * qq * qq)
    bent_mean = sum(bent_energies) / len(bent_energies)
    bent_drift = max(abs(e - bent_mean) for e in bent_energies)
    energy_contrast = bent_drift - 10.0 * energy_drift  # expect > 0

    return {
        "first_var_error": first_var_error,
        "second_order_ok": stationary_second_order_ok,
        "energy_drift": energy_drift,
        "energy_level_error": energy_level_error,
        "energy_contrast": energy_contrast,
        "curvature": curv_min,
    }


CHECKS = (
    ("A1", "first_var_error", 5e-3, "<"),
    ("A2", "second_order_ok", 1.0, "=="),
    ("A3", "energy_drift", 1e-10, "<"),
    ("A4", "energy_level_error", 1e-10, "<"),
    ("A5", "energy_contrast", 0.0, ">"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--panels", type=int, default=512)
    args = parser.parse_args(argv)
    row = unit_row(panels=args.panels)
    failed = []
    for pid, col, limit, op in CHECKS:
        value = row[col]
        if op == "<":
            ok = value < limit
        elif op == "==":
            ok = value == limit
        else:
            ok = value > limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g}, op {op})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
