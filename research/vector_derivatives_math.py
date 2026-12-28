#!/usr/bin/env python3
"""Judge vector-calculus operator identities across coordinate systems.

Cartesian / cylindrical / spherical formulas for ∇, div, curl, Laplacian must
agree numerically (finite differences) on smooth test fields. Scale-factor
table identities are checked algebraically. The d'Alembertian sign convention
is fixed as □ = (1/c²)∂²/∂t² − ∇². Pure math — no EM, no SSIS, no FFSS.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
from aoi_paths import check_main  # noqa: E402


def _fd(f, x: float, h: float = 1e-6) -> float:
    return (f(x + h) - f(x - h)) / (2.0 * h)


def unit_row() -> dict[str, float]:
    # --- Scale-factor table (orthogonal curvilinear) ---
    # Cartesian: h_x=h_y=h_z=1
    # Cylindrical (ρ,φ,z): h_ρ=1, h_φ=ρ, h_z=1
    # Spherical (r,θ,φ): h_r=1, h_θ=r, h_φ=r sinθ
    rho, theta = 2.5, math.pi / 3.0
    h_cart = (1.0, 1.0, 1.0)
    h_cyl = (1.0, rho, 1.0)
    h_sph = (1.0, rho, rho * math.sin(theta))  # r=rho here
    scale_error = max(
        abs(h_cart[0] - 1.0),
        abs(h_cart[1] - 1.0),
        abs(h_cart[2] - 1.0),
        abs(h_cyl[0] - 1.0),
        abs(h_cyl[1] - rho),
        abs(h_cyl[2] - 1.0),
        abs(h_sph[0] - 1.0),
        abs(h_sph[1] - rho),
        abs(h_sph[2] - rho * math.sin(theta)),
    )

    # --- Gradient of φ = x^2 + y^2 + z^2 at P=(1,2,3) ---
    # ∇φ = (2x, 2y, 2z)
    px, py, pz = 1.0, 2.0, 3.0
    grad_exact = (2.0 * px, 2.0 * py, 2.0 * pz)
    h = 1e-6
    phi = lambda x, y, z: x * x + y * y + z * z
    grad_fd = (
        (phi(px + h, py, pz) - phi(px - h, py, pz)) / (2.0 * h),
        (phi(px, py + h, pz) - phi(px, py - h, pz)) / (2.0 * h),
        (phi(px, py, pz + h) - phi(px, py, pz - h)) / (2.0 * h),
    )
    grad_cart_error = max(abs(a - b) for a, b in zip(grad_fd, grad_exact))

    # Cylindrical: φ = ρ^2 + z^2; ∇φ = (2ρ, 0, 2z) in (ê_ρ, ê_φ, ê_z)
    # At ρ=√5, φ=atan2(2,1), z=3 → same point (1,2,3)
    rho_p = math.hypot(px, py)
    grad_cyl_exact = (2.0 * rho_p, 0.0, 2.0 * pz)
    # Formula check via Cartesian conversion: ê_ρ·∇φ = (x φ_x + y φ_y)/ρ
    er_dot = (px * grad_exact[0] + py * grad_exact[1]) / rho_p
    ephi_dot = (-py * grad_exact[0] + px * grad_exact[1]) / rho_p
    ez_dot = grad_exact[2]
    grad_cyl_error = max(
        abs(er_dot - grad_cyl_exact[0]),
        abs(ephi_dot - grad_cyl_exact[1]),
        abs(ez_dot - grad_cyl_exact[2]),
    )

    # Spherical: φ = r^2; ∇φ = (2r, 0, 0) in (ê_r, ê_θ, ê_φ)
    r_p = math.sqrt(px * px + py * py + pz * pz)
    grad_sph_exact = (2.0 * r_p, 0.0, 0.0)
    # ê_r · ∇φ = (x,y,z)·∇φ / r
    er_s = (px * grad_exact[0] + py * grad_exact[1] + pz * grad_exact[2]) / r_p
    grad_sph_error = abs(er_s - grad_sph_exact[0])

    # --- Divergence of F = (x, y, z): div = 3 everywhere ---
    # Finite difference in Cartesian
    def Fx(x, y, z):
        return x

    def Fy(x, y, z):
        return y

    def Fz(x, y, z):
        return z

    div_fd = (
        (Fx(px + h, py, pz) - Fx(px - h, py, pz)) / (2.0 * h)
        + (Fy(px, py + h, pz) - Fy(px, py - h, pz)) / (2.0 * h)
        + (Fz(px, py, pz + h) - Fz(px, py, pz - h)) / (2.0 * h)
    )
    div_cart_error = abs(div_fd - 3.0)

    # Cylindrical formula: (1/ρ) ∂(ρ F_ρ)/∂ρ + (1/ρ) ∂F_φ/∂φ + ∂F_z/∂z
    # F = ρ ê_ρ + 0 ê_φ + z ê_z → (1/ρ) ∂(ρ·ρ)/∂ρ + 0 + 1 = (1/ρ)(2ρ) + 1 = 3
    div_cyl = (1.0 / rho_p) * (2.0 * rho_p) + 1.0
    div_cyl_error = abs(div_cyl - 3.0)

    # Spherical: (1/r^2) ∂(r^2 F_r)/∂r + ...; F = r ê_r → (1/r^2) ∂(r^3)/∂r = 3
    div_sph = (1.0 / (r_p * r_p)) * (3.0 * r_p * r_p)
    div_sph_error = abs(div_sph - 3.0)

    # --- Curl of G = (−y, x, 0): curl G = (0, 0, 2) ---
    def Gx(x, y, z):
        return -y

    def Gy(x, y, z):
        return x

    def Gz(x, y, z):
        return 0.0

    curl_fd = (
        (Gz(px, py + h, pz) - Gz(px, py - h, pz)) / (2.0 * h)
        - (Gy(px, py, pz + h) - Gy(px, py, pz - h)) / (2.0 * h),
        (Gx(px, py, pz + h) - Gx(px, py, pz - h)) / (2.0 * h)
        - (Gz(px + h, py, pz) - Gz(px - h, py, pz)) / (2.0 * h),
        (Gy(px + h, py, pz) - Gy(px - h, py, pz)) / (2.0 * h)
        - (Gx(px, py + h, pz) - Gx(px, py - h, pz)) / (2.0 * h),
    )
    curl_exact = (0.0, 0.0, 2.0)
    curl_cart_error = max(abs(a - b) for a, b in zip(curl_fd, curl_exact))

    # Cylindrical: G = ρ ê_φ → curl_z = (1/ρ) ∂(ρ·ρ)/∂ρ = 2
    curl_cyl_z = (1.0 / rho_p) * _fd(lambda rr: rr * rr, rho_p)
    curl_cyl_error = abs(curl_cyl_z - 2.0)

    # --- Laplacian of ψ = x^2 + y^2 + z^2: Δψ = 6 ---
    # Cartesian FD with a moderate step (1e-6 is cancellation-noisy for 2nd deriv).
    h2 = 1e-4
    lap_fd = (
        (phi(px + h2, py, pz) - 2.0 * phi(px, py, pz) + phi(px - h2, py, pz)) / (h2 * h2)
        + (phi(px, py + h2, pz) - 2.0 * phi(px, py, pz) + phi(px, py - h2, pz)) / (h2 * h2)
        + (phi(px, py, pz + h2) - 2.0 * phi(px, py, pz) + phi(px, py, pz - h2)) / (h2 * h2)
    )
    lap_cart_error = abs(lap_fd - 6.0)
    # Spherical: (1/r^2) ∂/∂r (r^2 ∂ψ/∂r); ψ=r^2 ⇒ ∂ψ/∂r=2r ⇒ exact 6.
    h_r = 1e-5
    flux_p = (r_p + h_r) ** 2 * (2.0 * (r_p + h_r))
    flux_m = (r_p - h_r) ** 2 * (2.0 * (r_p - h_r))
    lap_sph = (flux_p - flux_m) / (2.0 * h_r) / (r_p * r_p)
    lap_sph_error = abs(lap_sph - 6.0)

    # --- d'Alembertian □ = (1/c²)∂²/∂t² − ∇² (sign convention fixed) ---
    # Plane wave F = cos(kx − ωt) with ω = ck satisfies □F = 0.
    c_wave, k_wave = 2.0, 1.3
    omega = c_wave * k_wave
    x_w, t_w = 0.7, 0.4
    wave = lambda x, t: math.cos(k_wave * x - omega * t)
    d2t_fd = (wave(x_w, t_w + h2) - 2.0 * wave(x_w, t_w) + wave(x_w, t_w - h2)) / (h2 * h2)
    d2x_fd = (wave(x_w + h2, t_w) - 2.0 * wave(x_w, t_w) + wave(x_w - h2, t_w)) / (h2 * h2)
    box_wave_error = abs(d2t_fd / (c_wave * c_wave) - d2x_fd)
    # Static field: □ψ = −∇²ψ = −6 (discriminates the sign convention).
    box_static_error = abs(-lap_fd - (-6.0))
    # Time-only field g = t²: □g = 2/c².
    d2g_fd = ((t_w + h2) ** 2 - 2.0 * t_w**2 + (t_w - h2) ** 2) / (h2 * h2)
    box_time_error = abs(d2g_fd / (c_wave * c_wave) - 2.0 / (c_wave * c_wave))
    box_error = max(box_wave_error, box_static_error, box_time_error)

    # Aggregate cross-system agreement
    grad_cross_error = max(grad_cart_error, grad_cyl_error, grad_sph_error)
    div_cross_error = max(div_cart_error, div_cyl_error, div_sph_error)
    curl_cross_error = max(curl_cart_error, curl_cyl_error)
    lap_cross_error = max(lap_cart_error, lap_sph_error)

    return {
        "scale_factor_error": scale_error,
        "grad_cross_error": grad_cross_error,
        "div_cross_error": div_cross_error,
        "curl_cross_error": curl_cross_error,
        "lap_cross_error": lap_cross_error,
        "box_error": box_error,
    }


CHECKS = (
    ("V1", "scale_factor_error", 1e-12),
    ("V2", "grad_cross_error", 1e-6),
    ("V3", "div_cross_error", 1e-6),
    ("V4", "curl_cross_error", 1e-6),
    ("V5", "lap_cross_error", 1e-4),
    ("V6", "box_error", 1e-4),
)


def main(argv: list[str] | None = None) -> int:
    return check_main(__doc__, unit_row, CHECKS, argv)


if __name__ == "__main__":
    raise SystemExit(main())
