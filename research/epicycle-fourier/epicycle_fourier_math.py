#!/usr/bin/env python3
"""Judge epicycle and Fourier identities for a closed plane orbit.

One term ``r exp(i (ω t + φ))`` is uniform circular motion. A finite sum
of such terms is a finite Fourier sum, and the same sum is the epicycle
chain that redraws a periodic orbit. A circle needs one harmonic. A
continuous piecewise-linear star is recovered in mean square as circles
are added. A smooth trigonometric orbit is recovered exactly by its own
harmonics. Parseval equates the mean square radius to the sum of the
squared coefficients. The geocentric two-circle path of Mars lives in
SciSeqInfSuites. Discrete reconstruction lives in
FluidFullSpeedSimulation. No animation.
"""

from __future__ import annotations

import argparse, cmath, math, sys


SAMPLE_COUNT = 256
STAR_POINTS = 5
SMOOTH_LIMIT = 1e-12


def uniform_circle(radius: float, omega: float, time: float, phase: float = 0.0) -> complex:
    if radius <= 0.0:
        raise ValueError("radius must be > 0")
    return radius * cmath.exp(1j * (omega * time + phase))


def star_vertices() -> tuple[complex, ...]:
    tips = []
    for index in range(STAR_POINTS):
        angle = -math.pi / 2.0 + index * 2.0 * math.pi / STAR_POINTS
        tips.append(cmath.exp(1j * angle))
    order = [(2 * index) % STAR_POINTS for index in range(STAR_POINTS)]
    return tuple(tips[index] for index in order)


def star_point(fraction: float) -> complex:
    vertices = star_vertices()
    scaled = (fraction % 1.0) * STAR_POINTS
    edge = min(int(scaled), STAR_POINTS - 1)
    local = scaled - edge
    start = vertices[edge]
    end = vertices[(edge + 1) % STAR_POINTS]
    return start * (1.0 - local) + end * local


def circle_samples(count: int) -> list[complex]:
    if count < 8:
        raise ValueError("count must be >= 8")
    return [cmath.exp(2j * math.pi * index / count) for index in range(count)]


def star_samples(count: int) -> list[complex]:
    if count < 8:
        raise ValueError("count must be >= 8")
    return [star_point(index / count) for index in range(count)]


def smooth_samples(count: int) -> list[complex]:
    if count < 8:
        raise ValueError("count must be >= 8")
    samples = []
    for index in range(count):
        theta = 2.0 * math.pi * index / count
        samples.append(cmath.exp(3j * theta) + 0.4 * cmath.exp(-5j * theta))
    return samples


def fourier_coefficients(samples: list[complex]) -> list[tuple[int, complex]]:
    count = len(samples)
    if count < 8:
        raise ValueError("count must be >= 8")
    coefficients = []
    half = count // 2
    # Exactly count distinct residues, including +half for odd count.
    for harmonic in range(-half, count - half):
        total = 0j
        for index, value in enumerate(samples):
            total += value * cmath.exp(-2j * math.pi * harmonic * index / count)
        coefficients.append((harmonic, total / count))
    return coefficients


def largest_harmonics(coefficients: list[tuple[int, complex]], circles: int) -> list[tuple[int, complex]]:
    if circles < 1 or circles > len(coefficients):
        raise ValueError("circles must be between 1 and the coefficient count")
    ranked = sorted(coefficients, key=lambda item: abs(item[1]), reverse=True)
    return ranked[:circles]


def epicycle_sum(harmonics: list[tuple[int, complex]], index: int, count: int) -> complex:
    total = 0j
    for harmonic, coefficient in harmonics:
        total += coefficient * cmath.exp(2j * math.pi * harmonic * index / count)
    return total


def rms_error(samples: list[complex], circles: int) -> float:
    coefficients = fourier_coefficients(samples)
    chosen = largest_harmonics(coefficients, circles)
    count = len(samples)
    total = 0.0
    for index, value in enumerate(samples):
        total += abs(epicycle_sum(chosen, index, count) - value) ** 2
    return math.sqrt(total / count)


def unit_row() -> dict[str, float]:
    radius = 1.7
    omega = 2.3
    phase = 0.4
    circle_error = 0.0
    previous = None
    for step in range(12):
        time = step * 0.05
        point = uniform_circle(radius, omega, time, phase)
        circle_error = max(circle_error, abs(abs(point) - radius))
        if previous is not None:
            delta = cmath.phase(point / previous)
            circle_error = max(circle_error, abs(delta - omega * 0.05))
        previous = point

    time = 0.3
    step = 1e-6
    point = uniform_circle(radius, omega, time, phase)
    ahead = uniform_circle(radius, omega, time + step, phase)
    behind = uniform_circle(radius, omega, time - step, phase)
    derivative = (ahead - behind) / (2.0 * step)
    euler_error = abs(point - radius * (math.cos(omega * time + phase) + 1j * math.sin(omega * time + phase)))
    derivative_error = abs(derivative - 1j * omega * point)

    samples = star_samples(SAMPLE_COUNT)
    coefficients = fourier_coefficients(samples)
    mean_square = sum(abs(value) ** 2 for value in samples) / SAMPLE_COUNT
    coefficient_square = sum(abs(coefficient) ** 2 for _, coefficient in coefficients)
    parseval_error = abs(mean_square - coefficient_square)

    circle_rms = rms_error(circle_samples(SAMPLE_COUNT), 1)
    smooth_rms = rms_error(smooth_samples(SAMPLE_COUNT), 2)
    star_two = rms_error(samples, 2)
    star_eight = rms_error(samples, 8)
    star_thirty_two = rms_error(samples, 32)
    decrease_error = 0.0
    if not star_two > star_eight > star_thirty_two:
        decrease_error = 1.0
    fine_error = max(star_thirty_two - 0.002, 0.0)

    period = 2.0 * math.pi
    first = uniform_circle(1.0, 1.0, 0.0) + uniform_circle(0.4, 3.0, 0.0)
    later = uniform_circle(1.0, 1.0, period) + uniform_circle(0.4, 3.0, period)
    close_error = abs(later - first)

    return {
        "circle_error": circle_error,
        "euler_error": euler_error,
        "derivative_error": derivative_error,
        "parseval_error": parseval_error,
        "circle_rms": circle_rms,
        "smooth_rms": smooth_rms,
        "decrease_error": decrease_error,
        "fine_error": fine_error,
        "close_error": close_error,
        "star_two": star_two,
        "star_eight": star_eight,
        "star_thirty_two": star_thirty_two,
    }


CHECKS = (
    ("EF1", "circle_error", 1e-12),
    ("EF2", "euler_error", 1e-12),
    ("EF3", "derivative_error", 1e-8),
    ("EF4", "parseval_error", 1e-12),
    ("EF5", "circle_rms", 1e-12),
    ("EF6", "smooth_rms", SMOOTH_LIMIT),
    ("EF7", "decrease_error", 1e-12),
    ("EF8", "fine_error", 1e-12),
    ("EF9", "close_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    print(
        "star rms"
        f" two={row['star_two']:.6g}"
        f" eight={row['star_eight']:.6g}"
        f" thirty_two={row['star_thirty_two']:.6g}"
    )
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    try:
        star_samples(4)
    except ValueError:
        print("OK EF10 short sample rejected")
    else:
        print("FAIL EF10 short sample accepted")
        failed.append("EF10")
    if args.check and failed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
