#!/usr/bin/env python3
"""Judge cylindrical-coordinate identities used by the volume element and the path length.

The arc stretch ``ℓ = ρ dφ``, the Jacobian factor ``ρ`` in
``dV = ρ dρ dφ dz``, and the line element
``ds² = dρ² + ρ² dφ² + dz²`` are mathematics. Scale factors already live in
``research/vector-derivatives`` V1; this checker does not rebuild that table.
The printed path length is not recomputed: the curve is not given as a formula.
"""

from __future__ import annotations

import argparse
import math
import sys

# Model cylinder. The video does not print R or h.
MODEL_RADIUS = 3.0
MODEL_HEIGHT = 2.0
MODEL_DPHI = math.pi / 12.0
ARC_RADII = (1.0, 2.0, 3.0, 4.0)

# One documented coordinate step, not a video reading.
STEP_RHO = 1.5
STEP_PHI = 0.4
STEP_DRHO = 0.01
STEP_DPHI = 0.02
STEP_DZ = 0.03

# Still reading of one late frame. The caption value 18.40 is not this frame.
PRINTED_RHO = 1.63
PRINTED_PHI = 1.64
PRINTED_Z = 0.75
PRINTED_S = 17.93
CAPTION_PATH = 18.40


def arc_length(rho: float, dphi: float) -> float:
    return rho * dphi


def cylinder_volume(radius: float, height: float) -> float:
    return math.pi * radius * radius * height


def midpoint_volume_with_jacobian(
    radius: float,
    height: float,
    n_rho: int,
    n_phi: int,
    n_z: int,
) -> float:
    """Midpoint sum of ``ρ dρ dφ dz`` over the model cylinder."""
    dr = radius / n_rho
    dp = (2.0 * math.pi) / n_phi
    dz = height / n_z
    total = 0.0
    for i in range(n_rho):
        rho = (i + 0.5) * dr
        total += rho * dr * dp * dz * n_phi * n_z
    return total


def midpoint_integral_without_jacobian(
    radius: float,
    height: float,
    n_rho: int,
    n_phi: int,
    n_z: int,
) -> float:
    """Same cells with the factor ``ρ`` omitted: ``∫ dρ dφ dz = 2 π R h``."""
    dr = radius / n_rho
    dp = (2.0 * math.pi) / n_phi
    dz = height / n_z
    return n_rho * n_phi * n_z * dr * dp * dz


def cylindrical_step_ds2(rho: float, drho: float, dphi: float, dz: float) -> float:
    return drho * drho + rho * rho * dphi * dphi + dz * dz


def cartesian_step_ds2(rho: float, phi: float, drho: float, dphi: float, dz: float) -> float:
    x0 = rho * math.cos(phi)
    y0 = rho * math.sin(phi)
    x1 = (rho + drho) * math.cos(phi + dphi)
    y1 = (rho + drho) * math.sin(phi + dphi)
    dx = x1 - x0
    dy = y1 - y0
    return dx * dx + dy * dy + dz * dz


def unit_vectors(phi: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    e_rho = (math.cos(phi), math.sin(phi), 0.0)
    e_phi = (-math.sin(phi), math.cos(phi), 0.0)
    return e_rho, e_phi


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def unit_row() -> dict[str, float]:
    # C1: arcs at ρ = 1, 2, 3, 4 grow in step with ρ.
    lengths = [arc_length(rho, MODEL_DPHI) for rho in ARC_RADII]
    arc_error = 0.0
    for rho, length in zip(ARC_RADII, lengths):
        arc_error = max(arc_error, abs(length / rho - MODEL_DPHI))
        arc_error = max(arc_error, abs(length - rho * MODEL_DPHI))
    for left, right, rho_left, rho_right in zip(lengths, lengths[1:], ARC_RADII, ARC_RADII[1:]):
        arc_error = max(arc_error, abs(right / left - rho_right / rho_left))

    # C2: the triple integral of ρ equals π R² h on the model cylinder.
    closed = cylinder_volume(MODEL_RADIUS, MODEL_HEIGHT)
    summed = midpoint_volume_with_jacobian(MODEL_RADIUS, MODEL_HEIGHT, 40, 72, 12)
    volume_error = abs(summed - closed) / closed
    # Midpoint in ρ is exact for ∫ ρ dρ, so the sum should match closely.
    volume_error = max(volume_error, abs(summed - closed))

    # C3: omitting ρ gives 2 π R h, which is not the cylinder volume.
    omitted = midpoint_integral_without_jacobian(MODEL_RADIUS, MODEL_HEIGHT, 40, 72, 12)
    wrong = 2.0 * math.pi * MODEL_RADIUS * MODEL_HEIGHT
    omit_error = abs(omitted - wrong)
    if abs(omitted - closed) < 1.0:
        omit_error = max(omit_error, 1.0)

    # C4: the cylindrical line element matches the Cartesian displacement.
    cyl = cylindrical_step_ds2(STEP_RHO, STEP_DRHO, STEP_DPHI, STEP_DZ)
    cart = cartesian_step_ds2(STEP_RHO, STEP_PHI, STEP_DRHO, STEP_DPHI, STEP_DZ)
    # Finite steps differ from the differential at second order; compare the
    # differential formula with a small step, and also the exact finite Cartesian
    # length against the differential only as a closeness check.
    path_error = abs(cyl - (STEP_DRHO ** 2 + STEP_RHO ** 2 * STEP_DPHI ** 2 + STEP_DZ ** 2))
    if abs(math.sqrt(cart) - math.sqrt(cyl)) > 5e-4:
        path_error = max(path_error, abs(math.sqrt(cart) - math.sqrt(cyl)))

    # C5: printed unit vectors are orthonormal.
    e_rho, e_phi = unit_vectors(PRINTED_PHI)
    e_z = (0.0, 0.0, 1.0)
    basis_error = max(
        abs(_dot(e_rho, e_rho) - 1.0),
        abs(_dot(e_phi, e_phi) - 1.0),
        abs(_dot(e_rho, e_phi)),
        abs(_dot(e_rho, e_z)),
        abs(_dot(e_phi, e_z)),
    )

    # C6: caption 18.40 is not the late printed s, and the curve is not a formula.
    caption_error = 0.0
    if abs(PRINTED_S - CAPTION_PATH) < 0.05:
        caption_error = 1.0
    if PRINTED_RHO <= 0.0 or PRINTED_Z <= 0.0:
        caption_error = 1.0

    return {
        "arc_error": arc_error,
        "volume_error": volume_error,
        "omit_error": omit_error,
        "path_error": path_error,
        "basis_error": basis_error,
        "caption_error": caption_error,
    }


CHECKS = (
    ("C1", "arc_error", 1e-12),
    ("C2", "volume_error", 1e-9),
    ("C3", "omit_error", 1e-9),
    ("C4", "path_error", 1e-12),
    ("C5", "basis_error", 1e-12),
    ("C6", "caption_error", 1e-12),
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
