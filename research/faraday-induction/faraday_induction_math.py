#!/usr/bin/env python3
"""Judge Faraday-induction calculus identities (stdlib only).

Source: https://x.com/cosmosarcive/status/2134148468969025800

Registers flux Φ = B A cos θ and the time derivatives used by a generator
flux, a motional bar, and a still magnet. Physics closed forms
ε = −N dΦ/dt, B L v as an emf, solenoid L, and generator emf belong to
SciSeqInfSuites faraday_induction_reference. This package checks the
derivative identities, with an optional --ssis cross-check.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any


# Documented model parameters. Not read from a named video overlay.
B_FIELD = 0.40
AREA = 0.050
THETA = math.pi / 3.0
OMEGA = 5.0
N_TURNS = 12.0
T0 = 0.30
BAR_L = 0.25
SPEED = 1.5
X0 = 0.80

# Optional --ssis pin: SciSeqInfSuites PR #316 head. After #316 lands, the
# merge SHA is also acceptable. --ssis still loads whatever checkout is given.
SSIS_FARADAY_SHA = "d0a314508ac5340dbad01f4f4c957db2a131b373"


def flux_uniform(*, b_field: float, area: float, theta: float) -> float:
    return b_field * area * math.cos(theta)


def generator_flux(t: float, *, b_field: float, area: float, omega: float) -> float:
    return b_field * area * math.cos(omega * t)


def generator_flux_rate(t: float, *, b_field: float, area: float, omega: float) -> float:
    return -b_field * area * omega * math.sin(omega * t)


def signed_n_flux_rate(t: float, *, n_turns: float, b_field: float, area: float, omega: float) -> float:
    """−N dΦ/dt for generator flux B A cos(ω t)."""
    return n_turns * b_field * area * omega * math.sin(omega * t)


def motional_flux(x: float, *, b_field: float, length: float) -> float:
    return b_field * length * x


def fd_rate(fn, t: float, h: float = 1e-6) -> float:
    return (fn(t + h) - fn(t - h)) / (2.0 * h)


def unit_row() -> dict[str, float]:
    # FI1: Φ = B A cos θ; face-on BA, edge-on 0.
    phi = flux_uniform(b_field=B_FIELD, area=AREA, theta=THETA)
    flux_error = abs(phi - B_FIELD * AREA * math.cos(THETA))
    flux_error = max(
        flux_error,
        abs(flux_uniform(b_field=B_FIELD, area=AREA, theta=0.0) - B_FIELD * AREA),
        abs(flux_uniform(b_field=B_FIELD, area=AREA, theta=0.5 * math.pi)),
    )

    # FI2: d/dt [B A cos(ω t)] = − B A ω sin(ω t)
    def gen(t: float) -> float:
        return generator_flux(t, b_field=B_FIELD, area=AREA, omega=OMEGA)

    gen_rate_exact = generator_flux_rate(T0, b_field=B_FIELD, area=AREA, omega=OMEGA)
    generator_error = abs(fd_rate(gen, T0) - gen_rate_exact)
    generator_error = max(
        generator_error,
        abs(gen_rate_exact + B_FIELD * AREA * OMEGA * math.sin(OMEGA * T0)),
    )

    # FI3: after the minus sign, −N dΦ/dt = N B A ω sin(ω t)
    signed = signed_n_flux_rate(
        T0, n_turns=N_TURNS, b_field=B_FIELD, area=AREA, omega=OMEGA
    )
    signed_from_fd = -N_TURNS * fd_rate(gen, T0)
    signed_error = abs(signed - N_TURNS * B_FIELD * AREA * OMEGA * math.sin(OMEGA * T0))
    signed_error = max(signed_error, abs(signed_from_fd - signed))

    # FI4: motional flux B L x, dx/dt = v ⇒ dΦ/dt = B L v
    def moving_x(t: float) -> float:
        return X0 + SPEED * t

    def moving_flux(t: float) -> float:
        return motional_flux(moving_x(t), b_field=B_FIELD, length=BAR_L)

    motional_error = abs(fd_rate(moving_flux, T0) - B_FIELD * BAR_L * SPEED)
    motional_error = max(
        motional_error,
        abs(moving_flux(T0) - B_FIELD * BAR_L * moving_x(T0)),
    )

    # FI5: still magnet / still loop — flux constant, dΦ/dt = 0
    still_phi = flux_uniform(b_field=B_FIELD, area=AREA, theta=THETA)

    def still(_t: float) -> float:
        return still_phi

    still_error = abs(fd_rate(still, T0))
    still_error = max(still_error, abs(still(T0) - still(T0 + 0.25)))

    return {
        "flux_error": flux_error,
        "generator_error": generator_error,
        "signed_error": signed_error,
        "motional_error": motional_error,
        "still_error": still_error,
    }


CHECKS = (
    ("FI1", "flux_error", 1e-12),
    ("FI2", "generator_error", 1e-8),
    ("FI3", "signed_error", 1e-8),
    ("FI4", "motional_error", 1e-8),
    ("FI5", "still_error", 1e-12),
)

SSIS_CHECKS = (
    ("FIX1", "ssis_flux_error", 1e-12),
    ("FIX2", "ssis_generator_flux_error", 1e-12),
    ("FIX3", "ssis_signed_rate_error", 1e-12),
    ("FIX4", "ssis_motional_rate_error", 1e-12),
    ("FIX5", "ssis_still_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS faraday_induction_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "faraday_induction_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.faraday_induction_reference as ref  # noqa: WPS433 — sibling provider
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS faraday_induction_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Compare local calculus identities with SSIS closed forms.

    Aoi does not own ε, BLv emf, or solenoid L. This only checks that the
    sibling values agree with the registered flux and derivative identities.
    """
    errors: dict[str, float] = {}
    local_phi = flux_uniform(b_field=B_FIELD, area=AREA, theta=THETA)
    local_gen = generator_flux(T0, b_field=B_FIELD, area=AREA, omega=OMEGA)
    local_rate = generator_flux_rate(T0, b_field=B_FIELD, area=AREA, omega=OMEGA)
    local_signed = signed_n_flux_rate(
        T0, n_turns=N_TURNS, b_field=B_FIELD, area=AREA, omega=OMEGA
    )
    local_dphi_motional = B_FIELD * BAR_L * SPEED

    flux_fn = getattr(ref, "uniform_flux", None)
    if callable(flux_fn):
        try:
            errors["ssis_flux_error"] = abs(
                float(flux_fn(B_FIELD, AREA, THETA)) - local_phi
            )
        except Exception as exc:  # noqa: BLE001
            errors["ssis_flux_error"] = float("nan")
            print(f"warn SSIS uniform_flux: {exc}", file=sys.stderr)

    gen_fn = getattr(ref, "generator_flux", None)
    if callable(gen_fn):
        try:
            errors["ssis_generator_flux_error"] = abs(
                float(gen_fn(B_FIELD, AREA, OMEGA, T0)) - local_gen
            )
        except Exception as exc:  # noqa: BLE001
            errors["ssis_generator_flux_error"] = float("nan")
            print(f"warn SSIS generator_flux: {exc}", file=sys.stderr)

    emf_fn = getattr(ref, "ac_generator_emf", None)
    faraday_fn = getattr(ref, "faraday_emf", None)
    if callable(emf_fn) or callable(faraday_fn):
        signed_err = 0.0
        saw = False
        try:
            if callable(emf_fn):
                saw = True
                signed_err = max(
                    signed_err,
                    abs(float(emf_fn(N_TURNS, B_FIELD, AREA, OMEGA, T0)) - local_signed),
                )
            if callable(faraday_fn):
                saw = True
                signed_err = max(
                    signed_err,
                    abs(float(faraday_fn(N_TURNS, local_rate)) - local_signed),
                )
            if saw:
                errors["ssis_signed_rate_error"] = signed_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_signed_rate_error"] = float("nan")
            print(f"warn SSIS generator/Faraday emf: {exc}", file=sys.stderr)

    motional_fn = getattr(ref, "motional_emf", None)
    if callable(motional_fn):
        try:
            # Cross-check the sibling closed form against the local flux rate
            # B L v. Aoi still does not export motional emf as its API.
            errors["ssis_motional_rate_error"] = abs(
                float(motional_fn(B_FIELD, BAR_L, SPEED)) - local_dphi_motional
            )
        except Exception as exc:  # noqa: BLE001
            errors["ssis_motional_rate_error"] = float("nan")
            print(f"warn SSIS motional_emf: {exc}", file=sys.stderr)

    if callable(faraday_fn):
        try:
            still_err = abs(float(faraday_fn(N_TURNS, 0.0)))
            lenz_fn = getattr(ref, "lenz_emf_sign", None)
            if callable(lenz_fn) and int(lenz_fn(0.0)) != 0:
                still_err = max(still_err, 1.0)
            errors["ssis_still_error"] = still_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_still_error"] = float("nan")
            print(f"warn SSIS still-magnet emf: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/faraday_induction_reference.py "
            f"(optional; preferred SHA {SSIS_FARADAY_SHA[:8]}, PR #316 head)"
        ),
    )
    args = parser.parse_args(argv)
    row = unit_row()
    checks: list[tuple[str, str, float]] = list(CHECKS)

    if args.ssis is not None:
        ref, reason = try_load_ssis(args.ssis)
        if reason:
            print(f"skip/partial SSIS: {reason}")
        elif ref is not None:
            cross = ssis_crosscheck_row(ref)
            row.update(cross)
            matched = 0
            for item in SSIS_CHECKS:
                if item[1] in cross:
                    checks.append(item)
                    matched += 1
            if matched == 0:
                print("skip/partial SSIS: faraday_induction_reference has no comparable names")

    failed = []
    for pid, col, limit in checks:
        value = row[col]
        ok = math.isfinite(value) and value < limit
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
