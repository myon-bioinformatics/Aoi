#!/usr/bin/env python3
"""Judge Symbolic Syntax catalog identities (stdlib; optional SSIS cross-check).

Catalog spans L/H algebra, wavenumber↔wavelength, quark charge sums, and Higgs
Mexican-hat calculus. Does not duplicate stationary-action path variation
(``action-principle``) or quaternion / Cayley–Hamilton algebra
(``hamilton-algebra``). Physics closed forms belong in SciSeqInfSuites
``symbolic_syntax_reference`` when present; discrete stills belong in FFSS.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable


# Exact rational quark charges (do not float-approximate the sum identity).
QUARK_U = Fraction(2, 3)
QUARK_D = Fraction(-1, 3)
QUARK_CHARGE = {"u": QUARK_U, "d": QUARK_D}

# SI defining speed of light (exact by definition); used only for optional
# SSIS photon-speed relative error — do not re-own CODATA μ₀/ε₀ here.
C_SI_EXACT_MPS = 299792458.0


def nucleon_charge(quarks: str) -> Fraction:
    """Return exact rational charge for a quark composition string (e.g. 'uud')."""
    if not quarks or any(c not in QUARK_CHARGE for c in quarks):
        raise ValueError(f"expected quarks from {{u,d}}, got {quarks!r}")
    total = Fraction(0)
    for c in quarks:
        total += QUARK_CHARGE[c]
    return total


def lagrangian(kinetic: float, potential: float) -> float:
    """L = T − V."""
    return kinetic - potential


def hamiltonian(kinetic: float, potential: float) -> float:
    """H = T + V."""
    return kinetic + potential


def wavelength_m(wavenumber_per_m: float) -> float:
    """λ = 2π / k."""
    k = float(wavenumber_per_m)
    if not math.isfinite(k) or k == 0.0:
        raise ValueError("wavenumber must be finite and nonzero")
    return (2.0 * math.pi) / k


def wavenumber_per_m(wavelength_m_value: float) -> float:
    """k = 2π / λ."""
    lam = float(wavelength_m_value)
    if not math.isfinite(lam) or lam == 0.0:
        raise ValueError("wavelength must be finite and nonzero")
    return (2.0 * math.pi) / lam


def higgs_vev(*, mu2: float = 1.0, lam: float = 1.0) -> float:
    """VEV v = √(μ²/λ) for V = −(μ²/2)φ² + (λ/4)φ⁴."""
    if not math.isfinite(mu2) or not math.isfinite(lam) or mu2 <= 0.0 or lam <= 0.0:
        raise ValueError("mu2 and lam must be finite and positive")
    return math.sqrt(mu2 / lam)


def higgs_potential(phi: float, *, vev: float = 1.0, lam: float = 1.0) -> float:
    """Mexican-hat: V(φ) = (λ/4)(φ² − v²)² (minima at ±v)."""
    if not math.isfinite(lam) or lam <= 0.0:
        raise ValueError("lam must be finite and positive")
    if not math.isfinite(vev) or vev <= 0.0:
        raise ValueError("vev must be finite and positive")
    diff = phi * phi - vev * vev
    return 0.25 * lam * diff * diff


def central_difference(fn: Callable[[float], float], x: float, h: float = 1e-7) -> float:
    return (fn(x + h) - fn(x - h)) / (2.0 * h)


def central_second_difference(
    fn: Callable[[float], float], x: float, h: float = 1e-5
) -> float:
    return (fn(x + h) - 2.0 * fn(x) + fn(x - h)) / (h * h)


def unit_row(
    *,
    derivative_fn: Callable[..., float] | None = None,
    second_derivative_fn: Callable[..., float] | None = None,
) -> dict[str, float]:
    """Return columns for pre-registered Symbolic Syntax propositions."""
    # S1 / S2: exact rational quark charge sums.
    proton = nucleon_charge("uud")
    neutron = nucleon_charge("udd")
    proton_charge_error = float(abs(proton - 1))
    neutron_charge_error = float(abs(neutron - 0))

    # S3 / S4: L/H algebraic identities (not path variation / not quaternions).
    samples = (
        (1.0, 0.5),
        (0.0, 2.0),
        (3.25, -1.5),
        (math.pi, math.e),
    )
    hl_minus_2v_error = 0.0
    hl_plus_2t_error = 0.0
    for t_kin, v_pot in samples:
        ell = lagrangian(t_kin, v_pot)
        ham = hamiltonian(t_kin, v_pot)
        hl_minus_2v_error = max(hl_minus_2v_error, abs((ham - ell) - 2.0 * v_pot))
        hl_plus_2t_error = max(hl_plus_2t_error, abs((ham + ell) - 2.0 * t_kin))

    # S5: λk − 2π ≈ 0 round-trip.
    wave_error = 0.0
    for k in (0.25, 1.0, 2.0 * math.pi, 1.0e3):
        lam = wavelength_m(k)
        wave_error = max(wave_error, abs(lam * k - 2.0 * math.pi))
        wave_error = max(wave_error, abs(wavenumber_per_m(lam) - k))

    # S6 / S7: Higgs Mexican-hat critical points via calculus.
    vev = higgs_vev(mu2=4.0, lam=1.0)  # v = 2
    lam = 1.0

    def pot(phi: float, _v: float = vev, _lam: float = lam) -> float:
        return higgs_potential(phi, vev=_v, lam=_lam)

    first_fn = derivative_fn or central_difference
    second_fn = second_derivative_fn or central_second_difference

    # Prefer SSIS-style keyword h when available; local helpers use positional.
    def first_deriv(phi: float) -> float:
        try:
            return float(first_fn(pot, phi, h=1e-7))
        except TypeError:
            return float(first_fn(pot, phi, 1e-7))

    def second_deriv(phi: float) -> float:
        try:
            return float(second_fn(pot, phi, h=1e-5))
        except TypeError:
            return float(second_fn(pot, phi, 1e-5))

    d1_p = first_deriv(vev)
    d1_m = first_deriv(-vev)
    d2_p = second_deriv(vev)
    d2_m = second_deriv(-vev)
    # Analytic: V'(φ)=λφ(φ²−v²)=0 at ±v; V''(±v)=2λv²>0.
    analytic_curv = 2.0 * lam * vev * vev
    higgs_first_deriv_error = max(abs(d1_p), abs(d1_m))
    higgs_second_deriv_min = min(d2_p, d2_m)
    higgs_curvature_error = max(abs(d2_p - analytic_curv), abs(d2_m - analytic_curv))
    # Unstable maximum at φ=0 should have V''(0)<0.
    d2_0 = second_deriv(0.0)
    higgs_origin_curvature = d2_0  # expect negative

    return {
        "proton_charge_error": proton_charge_error,
        "neutron_charge_error": neutron_charge_error,
        "hl_minus_2v_error": hl_minus_2v_error,
        "hl_plus_2t_error": hl_plus_2t_error,
        "wavelength_roundtrip_error": wave_error,
        "higgs_first_deriv_error": higgs_first_deriv_error,
        "higgs_second_deriv_min": higgs_second_deriv_min,
        "higgs_curvature_error": higgs_curvature_error,
        "higgs_origin_curvature": higgs_origin_curvature,
    }


CHECKS = (
    ("S1", "proton_charge_error", 1e-15, "<"),
    ("S2", "neutron_charge_error", 1e-15, "<"),
    ("S3", "hl_minus_2v_error", 1e-12, "<"),
    ("S4", "hl_plus_2t_error", 1e-12, "<"),
    ("S5", "wavelength_roundtrip_error", 1e-12, "<"),
    ("S6", "higgs_first_deriv_error", 1e-6, "<"),
    ("S7", "higgs_second_deriv_min", 0.0, ">"),
    ("S8", "higgs_curvature_error", 1e-4, "<"),
    ("S9", "higgs_origin_curvature", 0.0, "<"),
)


def _load_module(path: Path, name: str):
    if not path.is_file():
        raise FileNotFoundError(path)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, Any | None, str | None]:
    """Load SSIS symbolic_syntax_reference + calculus, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "symbolic_syntax_reference.py"
    if not ref_path.is_file():
        return None, None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        ref = _load_module(ref_path, "aoi_ssis_symbolic_syntax")
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, None, f"failed to load SSIS symbolic_syntax_reference: {exc}"
    calculus = None
    try:
        import ssislib.calculus as calculus  # noqa: WPS433 — sibling provider
    except Exception as exc:  # noqa: BLE001
        return ref, None, f"SSIS calculus unavailable ({exc}); using local differences"
    return ref, calculus, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Cross-check local identities against SSIS closed forms when present."""
    errors: dict[str, float] = {}

    if hasattr(ref, "nucleon_charge"):
        try:
            p = ref.nucleon_charge("uud")
            n = ref.nucleon_charge("udd")
            errors["ssis_proton_charge_error"] = abs(float(p) - 1.0)
            errors["ssis_neutron_charge_error"] = abs(float(n) - 0.0)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_proton_charge_error"] = float("nan")
            errors["ssis_neutron_charge_error"] = float("nan")
            print(f"warn SSIS nucleon_charge: {exc}", file=sys.stderr)

    if hasattr(ref, "lagrangian") and hasattr(ref, "hamiltonian"):
        t_kin, v_pot = 1.25, -0.5
        try:
            ell = float(ref.lagrangian(t_kin, v_pot))
            ham = float(ref.hamiltonian(t_kin, v_pot))
            errors["ssis_lh_identity_error"] = max(
                abs((ham - ell) - 2.0 * v_pot),
                abs((ham + ell) - 2.0 * t_kin),
                abs(ell - lagrangian(t_kin, v_pot)),
                abs(ham - hamiltonian(t_kin, v_pot)),
            )
        except Exception as exc:  # noqa: BLE001
            errors["ssis_lh_identity_error"] = float("nan")
            print(f"warn SSIS L/H: {exc}", file=sys.stderr)

    if hasattr(ref, "wavelength_m") and hasattr(ref, "wavenumber_per_m"):
        try:
            k = 1.7
            lam = float(ref.wavelength_m(k))
            k2 = float(ref.wavenumber_per_m(lam))
            errors["ssis_wavelength_roundtrip_error"] = max(
                abs(lam * k - 2.0 * math.pi),
                abs(k2 - k),
            )
        except Exception as exc:  # noqa: BLE001
            errors["ssis_wavelength_roundtrip_error"] = float("nan")
            print(f"warn SSIS wavelength: {exc}", file=sys.stderr)

    if hasattr(ref, "higgs_potential") and hasattr(ref, "higgs_vev"):
        try:
            vev = float(ref.higgs_vev(mu2=4.0, lam=1.0))
            local_v = higgs_vev(mu2=4.0, lam=1.0)
            pot_err = abs(
                float(ref.higgs_potential(vev, vev=vev, lam=1.0))
                - higgs_potential(local_v, vev=local_v, lam=1.0)
            )
            errors["ssis_higgs_vev_error"] = abs(vev - local_v) + pot_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_higgs_vev_error"] = float("nan")
            print(f"warn SSIS higgs: {exc}", file=sys.stderr)

    # Optional photon speed: consume SSIS Maxwell vacuum constants / closed form.
    c_ssis = None
    if hasattr(ref, "photon_speed_mps"):
        try:
            c_ssis = float(ref.photon_speed_mps())
        except TypeError:
            try:
                c_ssis = float(ref.photon_speed_mps)
            except Exception as exc:  # noqa: BLE001
                print(f"warn SSIS photon_speed_mps: {exc}", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001
            print(f"warn SSIS photon_speed_mps: {exc}", file=sys.stderr)
    if c_ssis is None and hasattr(ref, "MU_0") and hasattr(ref, "EPSILON_0"):
        try:
            mu0 = float(ref.MU_0)
            eps0 = float(ref.EPSILON_0)
            c_ssis = 1.0 / math.sqrt(mu0 * eps0)
        except Exception as exc:  # noqa: BLE001
            print(f"warn SSIS Maxwell vacuum: {exc}", file=sys.stderr)
    if c_ssis is not None and math.isfinite(c_ssis) and c_ssis > 0.0:
        errors["ssis_photon_c_rel_error"] = abs(c_ssis - C_SI_EXACT_MPS) / C_SI_EXACT_MPS

    return errors


SSIS_CHECKS = (
    ("SX1", "ssis_proton_charge_error", 1e-12, "<"),
    ("SX2", "ssis_neutron_charge_error", 1e-12, "<"),
    ("SX3", "ssis_lh_identity_error", 1e-12, "<"),
    ("SX4", "ssis_wavelength_roundtrip_error", 1e-12, "<"),
    ("SX5", "ssis_higgs_vev_error", 1e-10, "<"),
    ("SX6", "ssis_photon_c_rel_error", 1e-9, "<"),
)


def _eval_check(value: float, limit: float, op: str) -> bool:
    if not math.isfinite(value):
        return False
    if op == "<":
        return value < limit
    if op == ">":
        return value > limit
    if op == "==":
        return value == limit
    raise ValueError(f"unknown op {op!r}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help="SciSeqInfSuites root with ssislib/symbolic_syntax_reference.py (optional)",
    )
    args = parser.parse_args(argv)

    derivative_fn: Callable[..., float] | None = None
    second_derivative_fn: Callable[..., float] | None = None
    ref = None
    if args.ssis is not None:
        ref, calculus, reason = try_load_ssis(args.ssis)
        if reason:
            print(f"skip/partial SSIS: {reason}")
        if calculus is not None:
            derivative_fn = calculus.derivative
            second_derivative_fn = getattr(calculus, "second_derivative", None)

    row = unit_row(
        derivative_fn=derivative_fn,
        second_derivative_fn=second_derivative_fn,
    )
    checks: list[tuple[str, str, float, str]] = list(CHECKS)

    if args.ssis is not None and ref is not None:
        cross = ssis_crosscheck_row(ref)
        row.update(cross)
        for item in SSIS_CHECKS:
            if item[1] in cross:
                checks.append(item)
        if "ssis_photon_c_rel_error" not in cross:
            print("skip SX6: SSIS photon_speed / Maxwell vacuum constants not available")
        catalog = getattr(ref, "SYMBOL_CATALOG", None)
        if catalog is not None:
            try:
                n = len(catalog)
            except TypeError:
                n = -1
            print(f"SSIS SYMBOL_CATALOG entries: {n}")

    failed: list[str] = []
    for pid, col, limit, op in checks:
        value = row[col]
        ok = _eval_check(value, limit, op)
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
