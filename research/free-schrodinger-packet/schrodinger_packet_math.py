#!/usr/bin/env python3
"""Judge free Schrödinger packet identities from the anish2good video.

Source: https://x.com/anish2good/status/2134203152065081700

Registers the printed free-particle equation, ρ = |Ψ|² with ∫ρ dx = 1,
ħ = m = 1, the width formula σ(t) = σ0 √(1 + (t/(2 σ0²))²), display
widths 0.80 at the start and 1.38 near the end, and the caption that
phase rotates, probability spreads, and total probability stays one.
The 3:2 polyrhythm is a printed presentation ratio. No audio synthesis.
Klein-Gordon is a different equation. Dedicated ħ = m = 1 packet
closed forms live in SciSeqInfSuites schrodinger_free_packet_reference
at merge 625c6a57; optional --ssis compares those values. The SI
width helper gaussian_wavepacket_spread remains a Planck-unit sibling.
Aoi still owns the registered propositions and the stdlib --check.
"""

from __future__ import annotations

import argparse
import cmath
import math
import sys
from pathlib import Path
from typing import Any


HBAR = 1.0
MASS = 1.0
SIGMA0 = 0.80
DISPLAY_START = 0.80
DISPLAY_END = 1.38
PRINTED_RATIO_NUM = 3
PRINTED_RATIO_DEN = 2
CAPTION = "Phase rotates. Probability spreads. Total probability stays one."
FD_X = 1.0e-4
FD_T = 1.0e-5
X_MAX = 24.0
QUAD_STEPS = 8000


def packet(x: float, t: float, *, sigma0: float = SIGMA0, hbar: float = HBAR, mass: float = MASS) -> complex:
    """Free minimum-uncertainty Gaussian with ⟨x⟩=0 and ⟨p⟩=0.

    ψ(x,0) = (2 π σ0²)^{-1/4} exp(−x² / (4 σ0²)).
    """
    gamma0 = sigma0 * sigma0
    spread = gamma0 + 1j * hbar * t / (2.0 * mass)
    prefactor = (2.0 * math.pi) ** (-0.25) / cmath.sqrt(sigma0 + 1j * hbar * t / (2.0 * mass * sigma0))
    return prefactor * cmath.exp(-(x * x) / (4.0 * spread))


def density(x: float, t: float, **kwargs: float) -> float:
    psi = packet(x, t, **kwargs)
    return (psi.real * psi.real) + (psi.imag * psi.imag)


def printed_width(t: float, *, sigma0: float = SIGMA0, hbar: float = HBAR, mass: float = MASS) -> float:
    """Printed σ(t) under ħ = m = 1; the general factor is ħ t / (2 m σ0²)."""
    return sigma0 * math.sqrt(1.0 + (hbar * t / (2.0 * mass * sigma0 * sigma0)) ** 2)


def simpson_real(fn, a: float, b: float, steps: int) -> float:
    if type(steps) is not int or steps < 2 or steps % 2 != 0:
        raise ValueError("steps must be an even integer >= 2")
    h = (b - a) / steps
    total = fn(a) + fn(b)
    for i in range(1, steps):
        weight = 4.0 if i % 2 else 2.0
        total += weight * fn(a + i * h)
    return total * h / 3.0


def integrate_density(t: float, *, moment: int = 0) -> float:
    def integrand(x: float) -> float:
        rho = density(x, t)
        if moment == 0:
            return rho
        if moment == 1:
            return x * rho
        if moment == 2:
            return x * x * rho
        raise ValueError("moment must be 0, 1 or 2")

    return simpson_real(integrand, -X_MAX, X_MAX, QUAD_STEPS)


def measured_sigma(t: float) -> float:
    mass = integrate_density(t, moment=0)
    mean = integrate_density(t, moment=1) / mass
    second = integrate_density(t, moment=2) / mass
    var = max(0.0, second - mean * mean)
    return math.sqrt(var)


def schrodinger_residual(x: float, t: float) -> complex:
    """i ħ ∂Ψ/∂t + (ħ² / 2m) ∂²Ψ/∂x², which the printed equation sets to 0."""
    dpsi_dt = (packet(x, t + FD_T) - packet(x, t - FD_T)) / (2.0 * FD_T)
    d2psi_dx2 = (packet(x + FD_X, t) - 2.0 * packet(x, t) + packet(x - FD_X, t)) / (FD_X * FD_X)
    return 1j * HBAR * dpsi_dt + (HBAR * HBAR) / (2.0 * MASS) * d2psi_dx2


def unit_row() -> dict[str, float]:
    # SP1: printed free Schrödinger equation, checked as a residual.
    equation_error = 0.0
    for t in (0.0, 0.4, 1.2):
        for x in (-1.5, -0.4, 0.0, 0.7, 1.8):
            equation_error = max(equation_error, abs(schrodinger_residual(x, t)))

    # SP2: ρ = |Ψ|² and ∫ ρ dx = 1.
    norm_error = 0.0
    for t in (0.0, 0.5, 1.5, 2.5):
        sample_x = 0.3
        psi = packet(sample_x, t)
        rho = density(sample_x, t)
        norm_error = max(norm_error, abs(rho - abs(psi) ** 2))
        if rho < 0.0:
            norm_error = max(norm_error, 1.0)
        norm_error = max(norm_error, abs(integrate_density(t) - 1.0))

    # SP3: printed ħ = m = 1. The width formula then uses t / (2 σ0²).
    units_error = 0.0
    if HBAR != 1.0 or MASS != 1.0:
        units_error = max(units_error, 1.0)
    t_sample = 1.1
    general = SIGMA0 * math.sqrt(1.0 + (HBAR * t_sample / (2.0 * MASS * SIGMA0 * SIGMA0)) ** 2)
    printed = SIGMA0 * math.sqrt(1.0 + (t_sample / (2.0 * SIGMA0 * SIGMA0)) ** 2)
    units_error = max(units_error, abs(general - printed), abs(printed_width(t_sample) - printed))

    # SP4: printed width formula matches the free-packet second moment.
    width_error = abs(printed_width(0.0) - SIGMA0)
    for t in (0.0, 0.4, 0.9, 1.6, 2.2):
        width_error = max(width_error, abs(measured_sigma(t) - printed_width(t)))
        # Analytic ⟨x²⟩ for this packet is σ(t)².
        width_error = max(width_error, abs(measured_sigma(t) ** 2 - printed_width(t) ** 2))

    # SP5: display σ = 0.80 at the start and σ = 1.38 near the end.
    display_error = 0.0
    if DISPLAY_START != 0.80 or DISPLAY_END != 1.38 or SIGMA0 != 0.80:
        display_error = max(display_error, 1.0)
    display_error = max(display_error, abs(printed_width(0.0) - DISPLAY_START))
    display_error = max(display_error, abs(measured_sigma(0.0) - DISPLAY_START))
    if not (DISPLAY_END > DISPLAY_START):
        display_error = max(display_error, 1.0)
    # 1.38 is attainable from the printed formula starting at 0.80.
    ratio = DISPLAY_END / DISPLAY_START
    t_end = 2.0 * SIGMA0 * SIGMA0 * math.sqrt(ratio * ratio - 1.0)
    display_error = max(display_error, abs(printed_width(t_end) - DISPLAY_END))
    display_error = max(display_error, abs(measured_sigma(t_end) - DISPLAY_END))

    # SP6: phase rotates, probability spreads, total probability stays one.
    motion_error = 0.0
    phase0 = cmath.phase(packet(0.0, 0.0))
    phase1 = cmath.phase(packet(0.0, 0.8))
    phase2 = cmath.phase(packet(0.0, 1.6))
    if abs(phase1 - phase0) < 1e-3 or abs(phase2 - phase1) < 1e-3:
        motion_error = max(motion_error, 1.0)
    sigmas = [measured_sigma(t) for t in (0.0, 0.6, 1.2, 1.8)]
    if not (sigmas[0] < sigmas[1] < sigmas[2] < sigmas[3]):
        motion_error = max(motion_error, 1.0)
    for t in (0.0, 0.6, 1.2, 1.8):
        motion_error = max(motion_error, abs(integrate_density(t) - 1.0))
    if CAPTION != "Phase rotates. Probability spreads. Total probability stays one.":
        motion_error = max(motion_error, 1.0)

    # SP7: printed 3:2 polyrhythm, three harp notes against two piano chords.
    ratio_error = 0.0
    if PRINTED_RATIO_NUM != 3 or PRINTED_RATIO_DEN != 2:
        ratio_error = max(ratio_error, 1.0)
    if abs(PRINTED_RATIO_NUM / PRINTED_RATIO_DEN - 1.5) > 1e-15:
        ratio_error = max(ratio_error, 1.0)

    return {
        "equation_error": equation_error,
        "norm_error": norm_error,
        "units_error": units_error,
        "width_error": width_error,
        "display_error": display_error,
        "motion_error": motion_error,
        "ratio_error": ratio_error,
    }


CHECKS = (
    ("SP1", "equation_error", 5e-5),
    ("SP2", "norm_error", 1e-8),
    ("SP3", "units_error", 1e-15),
    ("SP4", "width_error", 5e-6),
    ("SP5", "display_error", 5e-6),
    ("SP6", "motion_error", 1e-8),
    ("SP7", "ratio_error", 1e-15),
)

SSIS_CHECKS = (
    ("SPX1", "ssis_width_error", 1e-12),
    ("SPX2", "ssis_packet_error", 1e-12),
    ("SPX3", "ssis_norm_error", 1e-8),
    ("SPX4", "ssis_display_error", 1e-12),
)

# Optional --ssis pin: SciSeqInfSuites PR #319 merge on main.
SSIS_PACKET_SHA = "625c6a571906aee7a0db29b49afedb09fdc6d7cf"


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS schrodinger_free_packet_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "schrodinger_free_packet_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.schrodinger_free_packet_reference as ref  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS schrodinger_free_packet_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Compare Aoi free-packet identities with the SSIS ħ=m=1 closed forms.

    Aoi keeps the registered propositions. This only checks that the sibling
    values agree. It does not replace the stdlib --check and does not treat
    Klein-Gordon as this packet.
    """
    errors: dict[str, float] = {}
    width_fn = getattr(ref, "free_gaussian_packet_width", None)
    printed_fn = getattr(ref, "printed_sigma_formula", None)
    if callable(width_fn) or callable(printed_fn):
        try:
            width_err = 0.0
            for t in (0.0, 0.4, 1.1, 1.8):
                if callable(printed_fn):
                    width_err = max(width_err, abs(float(printed_fn(t, SIGMA0)) - printed_width(t)))
                if callable(width_fn):
                    row = width_fn(t, sigma0=SIGMA0)
                    width_err = max(width_err, abs(float(row["sigma"]) - printed_width(t)))
                    width_err = max(width_err, abs(float(row["printed_sigma"]) - printed_width(t)))
                    if not row.get("printed_formula_matches_hbar_m_1"):
                        width_err = max(width_err, 1.0)
            errors["ssis_width_error"] = width_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_width_error"] = float("nan")
            print(f"warn SSIS free-packet width: {exc}", file=sys.stderr)

    packet_fn = getattr(ref, "free_gaussian_packet", None)
    if callable(packet_fn):
        try:
            packet_err = 0.0
            for t in (0.0, 0.7, 1.5):
                for x in (-1.2, 0.0, 0.8):
                    row = packet_fn(x, t, sigma0=SIGMA0)
                    local = packet(x, t)
                    packet_err = max(packet_err, abs(float(row["re"]) - local.real))
                    packet_err = max(packet_err, abs(float(row["im"]) - local.imag))
                    packet_err = max(packet_err, abs(float(row["rho"]) - density(x, t)))
            errors["ssis_packet_error"] = packet_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_packet_error"] = float("nan")
            print(f"warn SSIS free Gaussian packet: {exc}", file=sys.stderr)

    norm_fn = getattr(ref, "free_gaussian_packet_norm", None)
    if callable(norm_fn):
        try:
            norm_err = 0.0
            for t in (0.0, 1.2):
                row = norm_fn(t, sigma0=SIGMA0)
                norm_err = max(norm_err, abs(float(row["integral"]) - 1.0))
                norm_err = max(norm_err, abs(float(row["printed_total_probability"]) - 1.0))
            errors["ssis_norm_error"] = norm_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_norm_error"] = float("nan")
            print(f"warn SSIS free-packet norm: {exc}", file=sys.stderr)

    facts_fn = getattr(ref, "schrodinger_packet_display_facts", None)
    if callable(facts_fn):
        try:
            facts = facts_fn()
            display_err = abs(float(facts["hbar"]) - HBAR)
            display_err = max(display_err, abs(float(facts["mass"]) - MASS))
            display_err = max(display_err, abs(float(facts["sigma_start_label"]) - DISPLAY_START))
            display_err = max(display_err, abs(float(facts["sigma_end_label"]) - DISPLAY_END))
            display_err = max(display_err, 0.0 if facts.get("caption") == CAPTION else 1.0)
            if facts.get("klein_gordon_overloaded") or facts.get("audio_engine_added"):
                display_err = max(display_err, 1.0)
            if facts.get("sigma_labels_are_fitted_simulation"):
                display_err = max(display_err, 1.0)
            errors["ssis_display_error"] = display_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_display_error"] = float("nan")
            print(f"warn SSIS Schrödinger display facts: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/schrodinger_free_packet_reference.py "
            f"(optional; preferred SHA {SSIS_PACKET_SHA[:8]}, PR #319 merge)"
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
                print("skip/partial SSIS: schrodinger_free_packet_reference has no comparable names")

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
