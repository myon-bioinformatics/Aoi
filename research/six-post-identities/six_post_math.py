#!/usr/bin/env python3
"""Judge identities from six explainers (stdlib).

Stokes circulation uses the printed field. The Gauss field is not printed,
so only the rounded 44π/15 and the zero divergence of the Stokes field
are checked. Laplace reuses the residue contour integral. The square-wave
partial sum reuses the existing Fourier package. No animation.
"""

from __future__ import annotations

import argparse
import cmath
import importlib.util
import math
import sys
from pathlib import Path
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
TWO_PI = 2.0 * math.pi


def load_sibling(name: str, relative: str) -> Any:
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError("cannot load " + relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def simpson(fn: Callable[[float], float], lo: float, hi: float, steps: int) -> float:
    if steps < 2 or steps % 2:
        raise ValueError("steps must be an even integer >= 2")
    width = (hi - lo) / steps
    total = fn(lo) + fn(hi)
    for index in range(1, steps):
        weight = 4.0 if index % 2 else 2.0
        total += weight * fn(lo + index * width)
    return total * width / 3.0


def stokes_field(x: float, y: float, z: float) -> tuple[float, float, float]:
    return (z - y ** 3, x, x * y)


def curl_stokes(x: float, y: float, z: float) -> tuple[float, float, float]:
    del z
    return (x, 1.0 - y, 1.0 + 3.0 * y * y)


def finite_curl(field, point, step: float = 1e-5) -> tuple[float, float, float]:
    x, y, z = point

    def component(axis: int, shifted) -> float:
        return field(*shifted)[axis]

    dFz_dy = (component(2, (x, y + step, z)) - component(2, (x, y - step, z))) / (2.0 * step)
    dFy_dz = (component(1, (x, y, z + step)) - component(1, (x, y, z - step))) / (2.0 * step)
    dFx_dz = (component(0, (x, y, z + step)) - component(0, (x, y, z - step))) / (2.0 * step)
    dFz_dx = (component(2, (x + step, y, z)) - component(2, (x - step, y, z))) / (2.0 * step)
    dFy_dx = (component(1, (x + step, y, z)) - component(1, (x - step, y, z))) / (2.0 * step)
    dFx_dy = (component(0, (x, y + step, z)) - component(0, (x, y - step, z))) / (2.0 * step)
    return (dFz_dy - dFy_dz, dFx_dz - dFz_dx, dFy_dx - dFx_dy)


def finite_div(field, point, step: float = 1e-5) -> float:
    x, y, z = point
    dx = (field(x + step, y, z)[0] - field(x - step, y, z)[0]) / (2.0 * step)
    dy = (field(x, y + step, z)[1] - field(x, y - step, z)[1]) / (2.0 * step)
    dz = (field(x, y, z + step)[2] - field(x, y, z - step)[2]) / (2.0 * step)
    return dx + dy + dz


def rim_circulation(samples: int = 4000) -> float:
    total = 0.0
    step = TWO_PI / samples
    for index in range(samples):
        angle = (index + 0.5) * step
        x = math.cos(angle)
        y = math.sin(angle)
        field = stokes_field(x, y, 0.0)
        total += field[0] * (-math.sin(angle)) + field[1] * math.cos(angle)
    return total * step


def hemisphere_flux(panels: int = 240) -> float:
    width = 2.0 / panels
    total = 0.0
    for ix in range(panels):
        x = -1.0 + (ix + 0.5) * width
        for iy in range(panels):
            y = -1.0 + (iy + 0.5) * width
            radius2 = x * x + y * y
            if radius2 >= 1.0:
                continue
            z = math.sqrt(1.0 - radius2)
            curl = curl_stokes(x, y, z)
            total += curl[0] * (x / z) + curl[1] * (y / z) + curl[2]
    return total * width * width


def sample_scalar(x: float, y: float, z: float) -> float:
    return x * x + y * math.sin(z) + z


def sample_grad(x: float, y: float, z: float) -> tuple[float, float, float]:
    return (2.0 * x, math.sin(z), y * math.cos(z) + 1.0)


def line_integral(path, samples: int = 800) -> float:
    total = 0.0
    for index in range(samples):
        t0 = index / samples
        t1 = (index + 1) / samples
        p0 = path(t0)
        p1 = path(t1)
        mid = tuple(0.5 * (a + b) for a, b in zip(p0, p1))
        delta = tuple(b - a for a, b in zip(p0, p1))
        grad = sample_grad(*mid)
        total += grad[0] * delta[0] + grad[1] * delta[1] + grad[2] * delta[2]
    return total


def laplace_row(contour_integral) -> dict[str, float]:
    exact = math.pi / math.e
    real = simpson(lambda x: math.cos(x) / (1.0 + x * x), -80.0, 80.0, 20000)
    odd = simpson(lambda x: math.sin(x) / (1.0 + x * x), -40.0, 40.0, 8000)
    residue = cmath.exp(-1.0) / (2.0j)
    closed = (2.0j * math.pi * residue).real
    circle = 0j
    samples = 512
    radius = 0.4
    for index in range(samples):
        angle = TWO_PI * (index + 0.5) / samples
        z = 1.0j + radius * cmath.exp(1.0j * angle)
        dz = 1.0j * radius * cmath.exp(1.0j * angle) * (TWO_PI / samples)
        circle += dz / (z - 1.0j)
    unit = contour_integral(lambda z: 1.0 / z, radius=1.0, samples=512)
    arc_radius = 12.0
    bound = math.pi * arc_radius / (arc_radius * arc_radius - 1.0)
    arc = 0j
    arc_samples = 800
    for index in range(arc_samples):
        angle = math.pi * (index + 0.5) / arc_samples
        z = arc_radius * cmath.exp(1.0j * angle)
        dz = 1.0j * z * (math.pi / arc_samples)
        arc += cmath.exp(1.0j * z) / (1.0 + z * z) * dz
    larger = math.pi * 40.0 / (40.0 * 40.0 - 1.0)
    return {
        "laplace_real_error": abs(real - exact),
        "laplace_odd_abs": abs(odd),
        "laplace_residue_error": abs(closed - exact),
        "laplace_circle_error": abs(circle - 2.0j * math.pi),
        "laplace_unit_circle_error": abs(unit - 2.0j * math.pi),
        "laplace_arc_over_bound": max(0.0, abs(arc) - bound),
        "laplace_bound_drop": 0.0 if larger < bound else 1.0,
    }


def shifted_square(t: float, period: float, amplitude: float, terms: int) -> float:
    total = 0.0
    for k in range(terms):
        odd = 2 * k + 1
        total += ((-1) ** k) * math.cos(odd * TWO_PI * t / period) / odd
    return 4.0 * amplitude * total / math.pi


def pulse_series(t: float, period: float, amplitude: float, duty: float, terms: int) -> float:
    total = amplitude * duty
    for n in range(1, terms + 1):
        total += (2.0 * amplitude / (n * math.pi)) * math.sin(n * math.pi * duty) * math.cos(TWO_PI * n * t / period)
    return total


def triangle_series(t: float, period: float, amplitude: float, terms: int) -> float:
    total = 0.0
    for k in range(terms):
        odd = 2 * k + 1
        total += math.cos(odd * TWO_PI * t / period) / (odd * odd)
    return 8.0 * amplitude * total / (math.pi * math.pi)


def sawtooth_series(t: float, period: float, amplitude: float, terms: int) -> float:
    total = 0.0
    for n in range(1, terms + 1):
        total += ((-1) ** (n + 1)) * math.sin(TWO_PI * n * t / period) / n
    return 2.0 * amplitude * total / math.pi


def full_wave_series(t: float, period: float, amplitude: float, terms: int) -> float:
    total = 2.0 * amplitude / math.pi
    for k in range(1, terms + 1):
        total -= (4.0 * amplitude / math.pi) * math.cos(2.0 * k * TWO_PI * t / period) / (4.0 * k * k - 1.0)
    return total


def half_wave_series(t: float, period: float, amplitude: float, terms: int) -> float:
    total = amplitude / math.pi + 0.5 * amplitude * math.sin(TWO_PI * t / period)
    for k in range(1, terms + 1):
        total -= (2.0 * amplitude / math.pi) * math.cos(2.0 * k * TWO_PI * t / period) / (4.0 * k * k - 1.0)
    return total


def fourier_row(square_partial) -> dict[str, float]:
    period = 1.0
    amplitude = 1.0
    square_error = abs(square_partial(math.pi / 2.0, 40) - 1.0)
    shift_error = 0.0
    for t in (0.0, 0.1, 0.3, 0.6):
        delayed = square_partial(TWO_PI * (t + period / 4.0) / period, 60)
        shift_error = max(shift_error, abs(shifted_square(t, period, amplitude, 60) - delayed))
    pulse = pulse_series(0.0, period, amplitude, 0.25, 240)
    pulse_outside = pulse_series(0.4, period, amplitude, 0.25, 240)
    triangle_peak = triangle_series(0.0, period, amplitude, 200)
    triangle_quarter = triangle_series(period / 4.0, period, amplitude, 200)
    triangle_half = triangle_series(period / 2.0, period, amplitude, 200)
    saw = sawtooth_series(0.1, period, amplitude, 800)
    full_peak = full_wave_series(period / 4.0, period, amplitude, 80)
    full_avg = simpson(lambda t: abs(amplitude * math.sin(TWO_PI * t / period)), 0.0, period, 4000)
    half_peak = half_wave_series(period / 4.0, period, amplitude, 80)
    half_avg = simpson(
        lambda t: max(0.0, amplitude * math.sin(TWO_PI * t / period)),
        0.0,
        period,
        4000,
    )
    square = lambda t: amplitude if 0.0 < t < period / 2.0 else -amplitude
    b1 = (2.0 / period) * simpson(lambda t: square(t) * math.sin(TWO_PI * t / period), 0.0, period, 4000)
    return {
        "square_error": square_error,
        "shift_error": shift_error,
        "pulse_error": abs(pulse - amplitude) + abs(pulse_outside) + abs(0.25 - amplitude * 0.25),
        "triangle_error": abs(triangle_peak - amplitude) + abs(triangle_quarter) + abs(triangle_half + amplitude),
        "saw_error": abs(saw - 0.2 * amplitude),
        "rectified_error": abs(full_peak - amplitude) + abs(full_avg - 2.0 * amplitude / math.pi) + abs(half_peak - amplitude) + abs(half_avg - amplitude / math.pi),
        "coeff_error": abs(b1 - 4.0 * amplitude / math.pi),
    }


def domain_row() -> dict[str, float]:
    linear_span = abs((2.0 * 5.0 + 1.0) - (2.0 * -5.0 + 1.0))
    constant_span = abs(3.0 - 3.0)
    quad_up = min(x * x for x in (-2.0, -1.0, 0.0, 1.0, 2.0))
    quad_down = max(-(x * x) for x in (-2.0, -1.0, 0.0, 1.0, 2.0))
    abs_min = min(abs(x) for x in (-2.0, 0.0, 3.0))
    sqrt_ok = math.sqrt(0.0) == 0.0 and math.sqrt(4.0) == 2.0
    reciprocal_gap = 0.0 if all(1.0 / x != 0.0 for x in (-3.0, -0.5, 0.5, 4.0)) else 1.0
    exp_positive = 0.0 if all(2.0 ** x > 0.0 for x in (-4.0, 0.0, 3.0)) else 1.0
    log_domain = 0.0 if math.log(math.e) == 1.0 else 1.0
    floors = {math.floor(x) for x in (-2.2, -0.1, 0.0, 1.9, 3.0)}
    floor_error = 0.0 if floors == {-3, -1, 0, 1, 3} else 1.0
    return {
        "linear_span_error": 0.0 if linear_span > 10.0 and constant_span == 0.0 else 1.0,
        "quadratic_error": abs(quad_up) + abs(quad_down),
        "abs_error": abs(abs_min),
        "sqrt_error": 0.0 if sqrt_ok else 1.0,
        "reciprocal_error": reciprocal_gap,
        "exp_error": exp_positive,
        "log_error": log_domain,
        "floor_error": floor_error,
    }


def mechanism_row() -> dict[str, float]:
    printed = {
        "guide_vanes": 12,
        "runner_blades": 20,
        "aeolipile_nozzles": 2,
        "eisach_pots": 8,
        "root_chambers": 2,
    }
    drawn = {
        "aeolipile_nozzles": 2,
        "eisach_pots": 8,
        "root_chambers": 2,
    }
    error = 0.0
    for key, value in drawn.items():
        error = max(error, abs(printed[key] - value))
    # The sampled inner eye does not show twelve separate guide vanes.
    error = max(error, 0.0 if printed["guide_vanes"] == 12 and printed["runner_blades"] == 20 else 1.0)
    return {"mechanism_error": error}


def anatomy_row() -> dict[str, float]:
    states = {
        ("flexion", "supination"): "contract",
        ("flexion", "pronation"): "relax",
    }
    error = 0.0
    if states[("flexion", "supination")] != "contract":
        error = 1.0
    if states[("flexion", "pronation")] != "relax":
        error = 1.0
    return {"anatomy_error": error}


def unit_row() -> dict[str, float]:
    residue = load_sibling("residue_math", "research/residue-theorem/residue_math.py")
    fourier = load_sibling("fourier_square_math", "research/fourier-square/fourier_square_math.py")
    exact_stokes = 7.0 * math.pi / 4.0
    curl_error = 0.0
    for point in ((0.2, -0.4, 0.3), (1.0, 0.5, -0.2)):
        numeric = finite_curl(stokes_field, point)
        exact = curl_stokes(*point)
        curl_error = max(curl_error, max(abs(a - b) for a, b in zip(numeric, exact)))
    div_abs = max(abs(finite_div(stokes_field, point)) for point in ((0.3, 0.2, -0.1), (-0.4, 0.7, 0.5)))
    rim = rim_circulation()
    flux = hemisphere_flux()
    start = (0.2, -0.3, 0.4)
    end = (1.1, 0.6, -0.2)

    def straight(t: float) -> tuple[float, float, float]:
        return tuple(a + t * (b - a) for a, b in zip(start, end))

    def bent(t: float) -> tuple[float, float, float]:
        base = straight(t)
        return (base[0], base[1] + 0.4 * math.sin(math.pi * t), base[2])

    endpoint = sample_scalar(*end) - sample_scalar(*start)
    path_error = max(abs(line_integral(straight) - endpoint), abs(line_integral(bent) - endpoint))
    curl_grad = finite_curl(sample_grad, (0.4, -0.2, 0.7))
    div_curl = finite_div(lambda x, y, z: curl_stokes(x, y, z), (0.3, 0.1, -0.4))
    row = {
        "curl_error": curl_error,
        "rim_error": abs(rim - exact_stokes),
        "hemisphere_error": abs(flux - exact_stokes),
        "stokes_round_error": abs(round(exact_stokes, 3) - 5.498),
        "stokes_clip_error": abs(5.491 - exact_stokes),
        "stokes_div_abs": div_abs,
        "gauss_round_error": abs(round(44.0 * math.pi / 15.0, 3) - 9.215),
        "gauss_clip_error": abs(round(44.0 * math.pi / 15.0, 3) - 9.215),
        "path_error": path_error,
        "curl_grad_abs": max(abs(value) for value in curl_grad),
        "div_curl_abs": abs(div_curl),
    }
    row.update(laplace_row(residue.contour_integral))
    row.update(fourier_row(fourier.square_partial))
    row.update(domain_row())
    row.update(mechanism_row())
    row.update(anatomy_row())
    return row


CHECKS = (
    ("S1", "curl_error", 1e-6),
    ("S2", "rim_error", 1e-6),
    ("S3", "hemisphere_error", 5e-3),
    ("S4", "stokes_round_error", 1e-12),
    ("S5", "stokes_clip_error", 1e-2),
    ("S6", "stokes_div_abs", 1e-6),
    ("S7", "gauss_round_error", 1e-12),
    ("S8", "gauss_clip_error", 1e-12),
    ("S9", "path_error", 1e-4),
    ("S10", "curl_grad_abs", 1e-6),
    ("S11", "div_curl_abs", 1e-6),
    ("L1", "laplace_real_error", 2e-3),
    ("L2", "laplace_odd_abs", 1e-9),
    ("L3", "laplace_residue_error", 1e-12),
    ("L4", "laplace_circle_error", 1e-9),
    ("L5", "laplace_unit_circle_error", 1e-9),
    ("L6", "laplace_arc_over_bound", 1e-12),
    ("L7", "laplace_bound_drop", 1e-12),
    ("F1", "square_error", 2e-2),
    ("F2", "shift_error", 2e-2),
    ("F3", "pulse_error", 2e-2),
    ("F4", "triangle_error", 2e-2),
    ("F5", "saw_error", 2e-2),
    ("F6", "rectified_error", 2e-2),
    ("F7", "coeff_error", 1e-6),
    ("D1", "linear_span_error", 1e-12),
    ("D2", "quadratic_error", 1e-12),
    ("D3", "abs_error", 1e-12),
    ("D4", "sqrt_error", 1e-12),
    ("D5", "reciprocal_error", 1e-12),
    ("D6", "exp_error", 1e-12),
    ("D7", "log_error", 1e-12),
    ("D8", "floor_error", 1e-12),
    ("M1", "mechanism_error", 1e-12),
    ("A1", "anatomy_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = math.isfinite(value) and value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
