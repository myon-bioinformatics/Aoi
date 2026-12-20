#!/usr/bin/env python3
"""Judge spherical surface-element identities from the mathemetica still.

Source: https://x.com/mathemetica/status/2133830257669246995

Registers the printed patch sides r dθ and r sin θ dφ,
dA = (r dθ)(r sin θ dφ) = r² sin θ dθ dφ, the surface integral
of f(θ,φ), and the f=1 check that recovers area 4 π r².
Stdlib calculus. Does not rewrite research/integral-types I5
(unit-sphere flux 4π) or research/vector-derivatives spherical
operators. Physics closed forms live in SciSeqInfSuites
sphere_surface_element_reference at merge 625c6a57; optional --ssis
compares those values. Aoi still owns the registered propositions
and the stdlib --check.
"""

from __future__ import annotations

import argparse
import math
import runpy
import sys
from pathlib import Path
from typing import Any


# Optional --ssis pin: SciSeqInfSuites PR #319 merge on main.
SSIS_SPHERE_SHA = "625c6a571906aee7a0db29b49afedb09fdc6d7cf"


FD_STEP = 1.0e-6
RADII = (1.0, 2.5)
SAMPLES = (
    (0.4, 0.3),
    (math.pi / 2.0, 1.1),
    (2.2, 4.0),
    (0.9, 5.5),
)
PANELS = 512


def sphere_point(radius: float, theta: float, phi: float) -> tuple[float, float, float]:
    sin_t = math.sin(theta)
    return (
        radius * sin_t * math.cos(phi),
        radius * sin_t * math.sin(phi),
        radius * math.cos(theta),
    )


def _sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _norm(v: tuple[float, float, float]) -> float:
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def meridian_speed(radius: float, theta: float, phi: float, *, step: float = FD_STEP) -> float:
    plus = sphere_point(radius, theta + step, phi)
    minus = sphere_point(radius, theta - step, phi)
    delta = _sub(plus, minus)
    return _norm(delta) / (2.0 * step)


def latitude_speed(radius: float, theta: float, phi: float, *, step: float = FD_STEP) -> float:
    plus = sphere_point(radius, theta, phi + step)
    minus = sphere_point(radius, theta, phi - step)
    delta = _sub(plus, minus)
    return _norm(delta) / (2.0 * step)


def area_density(radius: float, theta: float, phi: float, *, step: float = FD_STEP) -> float:
    d_theta = _sub(
        sphere_point(radius, theta + step, phi),
        sphere_point(radius, theta - step, phi),
    )
    d_phi = _sub(
        sphere_point(radius, theta, phi + step),
        sphere_point(radius, theta, phi - step),
    )
    d_theta = (d_theta[0] / (2.0 * step), d_theta[1] / (2.0 * step), d_theta[2] / (2.0 * step))
    d_phi = (d_phi[0] / (2.0 * step), d_phi[1] / (2.0 * step), d_phi[2] / (2.0 * step))
    return _norm(_cross(d_theta, d_phi))


def printed_area_element(radius: float, theta: float) -> float:
    """Printed dA / (dθ dφ) = r² sin θ."""
    return radius * radius * math.sin(theta)


def midpoint_surface_integral(fn, radius: float, *, panels: int = PANELS) -> float:
    n_theta = panels // 2
    n_phi = panels
    dtheta = math.pi / n_theta
    dphi = 2.0 * math.pi / n_phi
    total = 0.0
    r2 = radius * radius
    for i in range(n_theta):
        theta = (i + 0.5) * dtheta
        sin_t = math.sin(theta)
        for j in range(n_phi):
            phi = (j + 0.5) * dphi
            total += fn(theta, phi) * r2 * sin_t * dtheta * dphi
    return total


def integral_types_i5_flux_error() -> float:
    path = Path(__file__).resolve().parents[1] / "integral-types" / "integral_types_math.py"
    loaded = runpy.run_path(str(path))
    return float(loaded["unit_row"]()["flux_error"])


def unit_row() -> dict[str, float]:
    # SE1: meridian side r dθ, latitude side r sin θ dφ.
    side_error = 0.0
    for radius in RADII:
        for theta, phi in SAMPLES:
            side_error = max(side_error, abs(meridian_speed(radius, theta, phi) - radius))
            side_error = max(
                side_error,
                abs(latitude_speed(radius, theta, phi) - radius * math.sin(theta)),
            )
        # Poles: the latitude circle shrinks to a point.
        side_error = max(side_error, abs(latitude_speed(radius, 0.0, 0.7)))
        side_error = max(side_error, abs(latitude_speed(radius, math.pi, 1.4)))

    # SE2: dA = (r dθ)(r sin θ dφ) = r² sin θ dθ dφ.
    area_error = 0.0
    for radius in RADII:
        for theta, phi in SAMPLES:
            product = meridian_speed(radius, theta, phi) * latitude_speed(radius, theta, phi)
            printed = printed_area_element(radius, theta)
            area_error = max(area_error, abs(product - printed))
            area_error = max(area_error, abs(area_density(radius, theta, phi) - printed))
            area_error = max(
                area_error,
                abs(product - (radius * (radius * math.sin(theta)))),
            )

    # SE3: ∬_S f dA = ∫_0^{2π} ∫_0^π f r² sin θ dθ dφ.
    integral_error = 0.0
    for radius in RADII:
        ones = midpoint_surface_integral(lambda _t, _p: 1.0, radius)
        sine = midpoint_surface_integral(lambda theta, _p: math.sin(theta), radius)
        mixed = midpoint_surface_integral(lambda theta, phi: math.cos(phi) * math.sin(theta), radius)
        integral_error = max(integral_error, abs(ones - 4.0 * math.pi * radius * radius))
        integral_error = max(integral_error, abs(sine - math.pi * math.pi * radius * radius))
        integral_error = max(integral_error, abs(mixed))

    # SE4: f=1 recovers area 4 π r². Reuse integral-types I5 on the unit sphere.
    check_error = 0.0
    for radius in RADII:
        area = midpoint_surface_integral(lambda _t, _p: 1.0, radius)
        check_error = max(check_error, abs(area - 4.0 * math.pi * radius * radius))
        # Closed form: r² ∫_0^π sin θ dθ ∫_0^{2π} dφ = 4 π r².
        closed = radius * radius * 2.0 * 2.0 * math.pi
        check_error = max(check_error, abs(closed - 4.0 * math.pi * radius * radius))
    i5_error = integral_types_i5_flux_error()
    # I5 already owns the unit-sphere 4π identity; require it still holds.
    if not (math.isfinite(i5_error) and i5_error < 1e-3):
        check_error = max(check_error, 1.0)
    check_error = max(check_error, abs(midpoint_surface_integral(lambda _t, _p: 1.0, 1.0) - 4.0 * math.pi))

    return {
        "side_error": side_error,
        "area_error": area_error,
        "integral_error": integral_error,
        "check_error": check_error,
        "i5_flux_error": i5_error,
    }


CHECKS = (
    ("SE1", "side_error", 5e-8),
    ("SE2", "area_error", 5e-8),
    ("SE3", "integral_error", 2e-3),
    ("SE4", "check_error", 2e-3),
)

SSIS_CHECKS = (
    ("SEX1", "ssis_sides_error", 1e-12),
    ("SEX2", "ssis_area_error", 1e-12),
    ("SEX3", "ssis_surface_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS sphere_surface_element_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "sphere_surface_element_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.sphere_surface_element_reference as ref  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS sphere_surface_element_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Compare Aoi spherical identities with SSIS closed forms.

    Aoi keeps the registered propositions. This only checks that the sibling
    values agree. It does not replace the stdlib --check.
    """
    errors: dict[str, float] = {}
    sides_fn = getattr(ref, "spherical_patch_sides", None)
    if callable(sides_fn):
        try:
            sides_err = 0.0
            for radius in RADII:
                for theta, _phi in SAMPLES:
                    row = sides_fn(radius, theta)
                    sides_err = max(sides_err, abs(float(row["meridian_side_per_dtheta"]) - radius))
                    sides_err = max(
                        sides_err,
                        abs(float(row["parallel_side_per_dphi"]) - radius * math.sin(theta)),
                    )
            errors["ssis_sides_error"] = sides_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_sides_error"] = float("nan")
            print(f"warn SSIS spherical patch sides: {exc}", file=sys.stderr)

    area_fn = getattr(ref, "spherical_area_element", None)
    if callable(area_fn):
        try:
            area_err = 0.0
            d_theta = 1.0e-3
            d_phi = 2.0e-3
            for radius in RADII:
                for theta, _phi in SAMPLES:
                    row = area_fn(radius, theta, d_theta, d_phi)
                    printed = printed_area_element(radius, theta) * d_theta * d_phi
                    area_err = max(area_err, abs(float(row["area_element"]) - printed))
            errors["ssis_area_error"] = area_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_area_error"] = float("nan")
            print(f"warn SSIS spherical area element: {exc}", file=sys.stderr)

    surface_fn = getattr(ref, "sphere_surface_area", None)
    const_fn = getattr(ref, "sphere_constant_surface_integral", None)
    polar_fn = getattr(ref, "sphere_area_from_polar_integral", None)
    facts_fn = getattr(ref, "sphere_surface_element_display_facts", None)
    if callable(surface_fn) or callable(const_fn) or callable(polar_fn):
        try:
            surface_err = 0.0
            for radius in RADII:
                closed = 4.0 * math.pi * radius * radius
                if callable(surface_fn):
                    surface_err = max(surface_err, abs(float(surface_fn(radius)) - closed))
                if callable(const_fn):
                    surface_err = max(surface_err, abs(float(const_fn(radius, 1.0)) - closed))
                if callable(polar_fn):
                    polar = polar_fn(radius)
                    # Compare the closed form. Simpson reconstruction is SSIS-internal.
                    surface_err = max(surface_err, abs(float(polar["closed_form_area"]) - closed))
            if callable(facts_fn):
                facts = facts_fn()
                if facts.get("invents_second_integrator"):
                    surface_err = max(surface_err, 1.0)
            errors["ssis_surface_error"] = surface_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_surface_error"] = float("nan")
            print(f"warn SSIS sphere surface area: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/sphere_surface_element_reference.py "
            f"(optional; preferred SHA {SSIS_SPHERE_SHA[:8]}, PR #319 merge)"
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
                print("skip/partial SSIS: sphere_surface_element_reference has no comparable names")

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
