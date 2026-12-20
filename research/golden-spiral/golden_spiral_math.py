#!/usr/bin/env python3
"""Judge golden-spiral self-similarity identities (stdlib only).

Source note: the request came from a discussion of golden rotation,
not from a measured experiment. JoJo's "golden rotation" is only the
motivation. This package registers mathematics:

φ = (1+√5)/2, the logarithmic spiral r(θ) = a exp(k θ),
k = ln(φ)/(π/2) = 2 ln(φ)/π so the radius multiplies by φ every
quarter turn, and the self-similarity r(θ+π/2) = φ r(θ).

This curve is not the Euler spiral in research/fresnel-spiral, where
κ = π t. That package is not rewritten. Closed forms live in
SciSeqInfSuites golden_spiral_geometry_reference at merge 150f9a99;
optional --ssis compares those values. Aoi still owns the registered
propositions and the stdlib --check. No animation. No FFSS.
"""

from __future__ import annotations

import argparse, math, runpy, sys
from pathlib import Path
from typing import Any


PHI = (1.0 + math.sqrt(5.0)) / 2.0
PRINTED_PHI = 1.6180339887
QUARTER_TURN = math.pi / 2.0
GOLDEN_K = math.log(PHI) / QUARTER_TURN
FD_STEP = 1.0e-6
FD_STEP_CURVATURE = 1.0e-4
SAMPLES = (-1.2, -0.3, 0.0, 0.4, 1.0, 2.5)
SCALES = (0.5, 1.0, 2.0)

# Optional --ssis pin: SciSeqInfSuites PR #320 merge on main.
SSIS_GOLDEN_SHA = "150f9a99b869350e08ce93e37301a242d812e8d4"


def _finite_real(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def logarithmic_radius(theta: float, *, a: float = 1.0, k: float = GOLDEN_K) -> float:
    """r(θ) = a exp(k θ)."""
    angle = _finite_real(theta, "theta")
    scale = _finite_real(a, "a")
    growth = _finite_real(k, "k")
    if scale <= 0.0:
        raise ValueError("a must be positive")
    return scale * math.exp(growth * angle)


def golden_k() -> float:
    """k = ln(φ)/(π/2) = 2 ln(φ)/π."""
    return math.log(PHI) / QUARTER_TURN


def cartesian(theta: float, *, a: float = 1.0, k: float = GOLDEN_K) -> tuple[float, float]:
    radius = logarithmic_radius(theta, a=a, k=k)
    angle = _finite_real(theta, "theta")
    return radius * math.cos(angle), radius * math.sin(angle)


def rotate_quarter(x: float, y: float) -> tuple[float, float]:
    """Rotate a plane point by +π/2."""
    return -y, x


def logarithmic_curvature(theta: float, *, a: float = 1.0, k: float = GOLDEN_K) -> float:
    """Plane curvature of r = a exp(k θ): κ = 1 / (r √(1+k²))."""
    radius = logarithmic_radius(theta, a=a, k=k)
    growth = _finite_real(k, "k")
    return 1.0 / (radius * math.sqrt(1.0 + growth * growth))


def fresnel_fs3_curvature_error() -> float:
    """Reuse research/fresnel-spiral FS3; do not rewrite that package."""
    path = Path(__file__).resolve().parents[1] / "fresnel-spiral" / "fresnel_spiral_math.py"
    loaded = runpy.run_path(str(path))
    return float(loaded["unit_row"]()["curvature_error"])


def unit_row() -> dict[str, float]:
    # GS1: φ = (1+√5)/2 ≈ 1.6180339887, and φ² = φ+1.
    phi_error = abs(PHI - PRINTED_PHI)
    phi_error = max(phi_error, abs(PHI * PHI - (PHI + 1.0)))
    phi_error = max(phi_error, abs((1.0 + math.sqrt(5.0)) / 2.0 - PHI))

    # GS2: logarithmic spiral r(θ) = a exp(k θ); r' = k r.
    spiral_error = 0.0
    k = golden_k()
    for a in SCALES:
        for theta in SAMPLES:
            radius = logarithmic_radius(theta, a=a, k=k)
            closed = a * math.exp(k * theta)
            spiral_error = max(spiral_error, abs(radius - closed))
            plus = logarithmic_radius(theta + FD_STEP, a=a, k=k)
            minus = logarithmic_radius(theta - FD_STEP, a=a, k=k)
            derivative = (plus - minus) / (2.0 * FD_STEP)
            spiral_error = max(spiral_error, abs(derivative - k * radius))
            x, y = cartesian(theta, a=a, k=k)
            spiral_error = max(spiral_error, abs(math.hypot(x, y) - radius))

    # GS3: radius multiplies by φ every quarter turn, so
    # k = ln(φ)/(π/2) = 2 ln(φ)/π.
    growth_error = abs(k - math.log(PHI) / QUARTER_TURN)
    growth_error = max(growth_error, abs(k - 2.0 * math.log(PHI) / math.pi))
    growth_error = max(growth_error, abs(GOLDEN_K - k))
    for a in SCALES:
        for theta in SAMPLES:
            ratio = logarithmic_radius(theta + QUARTER_TURN, a=a, k=k) / logarithmic_radius(
                theta, a=a, k=k
            )
            growth_error = max(growth_error, abs(ratio - PHI))
            growth_error = max(
                growth_error,
                abs(logarithmic_radius(theta + math.pi, a=a, k=k) / logarithmic_radius(theta, a=a, k=k) - PHI * PHI),
            )

    # GS4: scaling the radius by φ is the same shape as rotating by π/2,
    # because r(θ+π/2) = φ r(θ) for that k.
    similarity_error = 0.0
    for a in SCALES:
        for theta in SAMPLES:
            radius = logarithmic_radius(theta, a=a, k=k)
            later = logarithmic_radius(theta + QUARTER_TURN, a=a, k=k)
            similarity_error = max(similarity_error, abs(later - PHI * radius))
            x, y = cartesian(theta, a=a, k=k)
            scaled = (PHI * x, PHI * y)
            rotated = rotate_quarter(*scaled)
            target = cartesian(theta + QUARTER_TURN, a=a, k=k)
            similarity_error = max(
                similarity_error,
                abs(rotated[0] - target[0]),
                abs(rotated[1] - target[1]),
            )

    # GS5: this curve is not the Euler spiral. For the golden k,
    # κ = 1/(r √(1+k²)) falls as r grows, while FS3 owns κ = π t.
    euler_error = 0.0
    fs3 = fresnel_fs3_curvature_error()
    if not (math.isfinite(fs3) and fs3 < 5e-8):
        euler_error = max(euler_error, 1.0)
    distinct = 0.0
    for theta in (0.5, 1.0, 2.0):
        kappa = logarithmic_curvature(theta)
        closed = 1.0 / (
            logarithmic_radius(theta) * math.sqrt(1.0 + k * k)
        )
        euler_error = max(euler_error, abs(kappa - closed))
        # Finite-difference curvature of the cartesian curve.
        h = FD_STEP_CURVATURE
        x_m, y_m = cartesian(theta - h)
        x_0, y_0 = cartesian(theta)
        x_p, y_p = cartesian(theta + h)
        dx = (x_p - x_m) / (2.0 * h)
        dy = (y_p - y_m) / (2.0 * h)
        ddx = (x_p - 2.0 * x_0 + x_m) / (h * h)
        ddy = (y_p - 2.0 * y_0 + y_m) / (h * h)
        speed_sq = dx * dx + dy * dy
        fd_kappa = abs(dx * ddy - dy * ddx) / (speed_sq ** 1.5)
        euler_error = max(euler_error, abs(fd_kappa - kappa))
        distinct = max(distinct, abs(kappa - math.pi * theta))
        # Euler κ grows with the parameter; logarithmic κ falls with θ>0.
        if not (logarithmic_curvature(theta + 0.4) < kappa):
            euler_error = max(euler_error, 1.0)
    if distinct < 0.5:
        euler_error = max(euler_error, 1.0)

    return {
        "phi_error": phi_error,
        "spiral_error": spiral_error,
        "growth_error": growth_error,
        "similarity_error": similarity_error,
        "euler_error": euler_error,
    }


CHECKS = (
    ("GS1", "phi_error", 5e-11),
    ("GS2", "spiral_error", 5e-8),
    ("GS3", "growth_error", 1e-12),
    ("GS4", "similarity_error", 1e-12),
    ("GS5", "euler_error", 5e-6),
)

SSIS_CHECKS = (
    ("GSX1", "ssis_phi_error", 1e-15),
    ("GSX2", "ssis_growth_error", 1e-15),
    ("GSX3", "ssis_radius_error", 1e-12),
    ("GSX4", "ssis_quarter_error", 1e-12),
    ("GSX5", "ssis_facts_error", 1e-15),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS golden_spiral_geometry_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "golden_spiral_geometry_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.golden_spiral_geometry_reference as ref  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS golden_spiral_geometry_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Compare Aoi golden-spiral identities with SSIS closed forms.

    Aoi keeps the registered propositions. This only checks that the sibling
    values agree. It does not replace the stdlib --check.
    """
    errors: dict[str, float] = {}
    phi_fn = getattr(ref, "golden_ratio", None)
    if callable(phi_fn):
        try:
            errors["ssis_phi_error"] = abs(float(phi_fn()) - PHI)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_phi_error"] = float("nan")
            print(f"warn SSIS golden ratio: {exc}", file=sys.stderr)

    growth_fn = getattr(ref, "golden_spiral_growth_rate", None)
    if callable(growth_fn):
        try:
            errors["ssis_growth_error"] = abs(float(growth_fn()) - GOLDEN_K)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_growth_error"] = float("nan")
            print(f"warn SSIS golden-spiral growth rate: {exc}", file=sys.stderr)

    radius_fn = getattr(ref, "golden_spiral_radius", None)
    point_fn = getattr(ref, "golden_spiral_point", None)
    if callable(radius_fn) or callable(point_fn):
        try:
            radius_err = 0.0
            for a in SCALES:
                for theta in SAMPLES:
                    local = logarithmic_radius(theta, a=a)
                    if callable(radius_fn):
                        radius_err = max(radius_err, abs(float(radius_fn(theta, a=a)) - local))
                    if callable(point_fn):
                        point = point_fn(theta, a=a)
                        radius_err = max(radius_err, abs(float(point["radius"]) - local))
                        x, y = cartesian(theta, a=a)
                        radius_err = max(radius_err, abs(float(point["x"]) - x), abs(float(point["y"]) - y))
            errors["ssis_radius_error"] = radius_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_radius_error"] = float("nan")
            print(f"warn SSIS golden-spiral radius: {exc}", file=sys.stderr)

    state_fn = getattr(ref, "golden_spiral_state", None)
    if callable(radius_fn) or callable(state_fn):
        try:
            quarter_err = 0.0
            for a in SCALES:
                for theta in (0.0, 0.4, 1.0):
                    if callable(radius_fn):
                        ratio = float(radius_fn(theta + QUARTER_TURN, a=a)) / float(radius_fn(theta, a=a))
                        quarter_err = max(quarter_err, abs(ratio - PHI))
                    if callable(state_fn):
                        state = state_fn(theta, a=a)
                        quarter_err = max(
                            quarter_err,
                            abs(float(state["quarter_turn_radius_ratio"]) - PHI),
                        )
                        if state.get("is_dissipation_law") or state.get("golden_spin_conserves_energy"):
                            quarter_err = max(quarter_err, 1.0)
            errors["ssis_quarter_error"] = quarter_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_quarter_error"] = float("nan")
            print(f"warn SSIS quarter-turn multiplier: {exc}", file=sys.stderr)

    facts_fn = getattr(ref, "golden_spiral_geometry_facts", None)
    if callable(facts_fn):
        try:
            facts = facts_fn()
            facts_err = abs(float(facts["golden_ratio"]) - PHI)
            facts_err = max(facts_err, abs(float(facts["growth_rate"]) - GOLDEN_K))
            facts_err = max(facts_err, abs(float(facts["quarter_turn_radius_multiplier"]) - PHI))
            if not facts.get("is_geometry") or facts.get("is_dissipation_law"):
                facts_err = max(facts_err, 1.0)
            if facts.get("golden_ratio_self_similarity_is_dissipation"):
                facts_err = max(facts_err, 1.0)
            if not facts.get("aoi_owns_identity_checks"):
                facts_err = max(facts_err, 1.0)
            errors["ssis_facts_error"] = facts_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_facts_error"] = float("nan")
            print(f"warn SSIS golden-spiral facts: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/golden_spiral_geometry_reference.py "
            f"(optional; preferred SHA {SSIS_GOLDEN_SHA[:8]}, PR #320 merge)"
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
                print("skip/partial SSIS: golden_spiral_geometry_reference has no comparable names")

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
