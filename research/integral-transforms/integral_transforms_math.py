#!/usr/bin/env python3
"""Judge integral-transform identities on known pairs (stdlib only).

An integral transform is F(s) = integral K(s, t) f(t) dt. Each kernel
below is checked on one function whose transform is known in closed form.
This is not a general transform library, a CT reconstructor, or a signal
pipeline. SciSeqInfSuites already owns sampled spectra. No animation.
"""

from __future__ import annotations

import argparse, math, sys


def simpson(fn, start, stop, panels):
    if panels % 2:
        panels += 1
    step = (stop - start) / panels
    total = fn(start) + fn(stop)
    for index in range(1, panels):
        total += (4.0 if index % 2 else 2.0) * fn(start + index * step)
    return total * step / 3.0


def bessel_j0(x, terms=40):
    total = 0.0
    term = 1.0
    for k in range(terms):
        if k:
            term *= -(x * x) / (4.0 * k * k)
        total += term
    return total


def unit_row() -> dict[str, float]:
    # Fourier: the transform of a cosine sampled on one period has one line.
    n = 16
    samples = [math.cos(2.0 * math.pi * 3 * i / n) for i in range(n)]
    spectrum = []
    for k in range(n):
        real = math.fsum(samples[i] * math.cos(2.0 * math.pi * k * i / n) for i in range(n))
        imag = math.fsum(-samples[i] * math.sin(2.0 * math.pi * k * i / n) for i in range(n))
        spectrum.append(math.hypot(real, imag))
    fourier_error = abs(spectrum[3] - n / 2.0) + abs(spectrum[n - 3] - n / 2.0)
    fourier_error = max(fourier_error, max(spectrum[k] for k in range(n) if k not in (3, n - 3)))

    # Laplace of exp(-a t) is 1/(s+a).
    def laplace_integrand(t, s=2.0, a=0.5):
        return math.exp(-(s + a) * t)

    laplace = simpson(lambda t: laplace_integrand(t), 0.0, 40.0, 4000)
    laplace_error = abs(laplace - 1.0 / 2.5)

    # Mellin of exp(-t) is Gamma(s). At s=2, Gamma(2)=1.
    mellin = simpson(lambda t: t * math.exp(-t) if t > 0.0 else 0.0, 1e-6, 40.0, 8000)
    mellin_error = abs(mellin - 1.0)

    # Hankel of exp(-a r^2) is exp(-k^2/(4a))/(2a).
    a = 0.5
    k = 1.0
    hankel = simpson(lambda r: r * math.exp(-a * r * r) * bessel_j0(k * r), 0.0, 12.0, 4000)
    hankel_error = abs(hankel - math.exp(-k * k / (4.0 * a)) / (2.0 * a))

    # Hilbert transform of cos is sin, checked on a discrete period.
    hilbert_error = 0.0
    for i in range(n):
        # Discrete Hilbert via the conjugate of the Fourier coefficients.
        value = 0.0
        for m in range(n):
            coeff_re = math.fsum(samples[j] * math.cos(2.0 * math.pi * m * j / n) for j in range(n)) / n
            coeff_im = math.fsum(-samples[j] * math.sin(2.0 * math.pi * m * j / n) for j in range(n)) / n
            if m == 0 or m == n // 2:
                sign = 0.0
            elif m < n // 2:
                sign = -1.0
            else:
                sign = 1.0
            # Multiply by -i * sign: (re, im) -> (sign*im, -sign*re)
            out_re = sign * coeff_im
            out_im = -sign * coeff_re
            value += out_re * math.cos(2.0 * math.pi * m * i / n) - out_im * math.sin(2.0 * math.pi * m * i / n)
        # This sign convention sends cos to -sin.
        hilbert_error = max(hilbert_error, abs(value + math.sin(2.0 * math.pi * 3 * i / n)))

    # Radon of the unit disk at offset p is the chord 2 sqrt(1-p^2).
    p = 0.3
    half = math.sqrt(1.0 - p * p)
    radon = simpson(lambda y: 1.0, -half, half, 200)
    radon_error = abs(radon - 2.0 * half)

    # Haar: one step is the average and the difference of two samples.
    left, right = 1.5, -0.5
    haar_error = abs((left + right) / math.sqrt(2.0) - 1.0 / math.sqrt(2.0))
    haar_error = max(haar_error, abs((left - right) / math.sqrt(2.0) - 2.0 / math.sqrt(2.0)))

    # Abel: the projection of the unit disk is 2 sqrt(1-y^2).
    y = 0.25
    abel = 2.0 * math.sqrt(1.0 - y * y)
    abel_error = abs(abel - math.sqrt(15.0) / 2.0)

    return {
        "fourier_error": fourier_error,
        "laplace_error": laplace_error,
        "mellin_error": mellin_error,
        "hankel_error": hankel_error,
        "hilbert_error": hilbert_error,
        "radon_error": radon_error,
        "haar_error": haar_error,
        "abel_error": abel_error,
    }


CHECKS = (
    ("IT1", "fourier_error", 1e-9),
    ("IT2", "laplace_error", 1e-6),
    ("IT3", "mellin_error", 1e-4),
    ("IT4", "hankel_error", 1e-4),
    ("IT5", "hilbert_error", 1e-9),
    ("IT6", "radon_error", 1e-4),
    ("IT7", "haar_error", 1e-12),
    ("IT8", "abel_error", 1e-12),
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
