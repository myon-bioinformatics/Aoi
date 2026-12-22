#!/usr/bin/env python3
"""Judge square-wave Fourier identities and the heat-mode decay they share.

The anniversary clip builds a square wave from odd harmonics
(4/pi) sin((2k+1) theta) / (2k+1). The same sine modes solve the rod
heat equation: mode n decays as exp(-alpha (n pi / L)^2 t), so mode 2
decays four times faster in the exponent than mode 1. Optional --ssis
compares the existing heat-series closed form. No animation.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


def square_partial(theta: float, terms: int) -> float:
    total = 0.0
    for k in range(terms):
        odd = 2 * k + 1
        total += math.sin(odd * theta) / odd
    return 4.0 * total / math.pi


def unit_row() -> dict[str, float]:
    coeff_error = abs(square_partial(math.pi / 2.0, 1) - 4.0 / math.pi)
    odd_error = 0.0
    for k in range(6):
        harmonic = 2 * k + 1
        odd_error = max(odd_error, 0.0 if harmonic % 2 == 1 else 1.0)
    # Even harmonics are absent: the two-term sum equals the explicit odd sum.
    explicit = 4.0 / math.pi * (math.sin(0.7) + math.sin(2.1) / 3.0)
    odd_error = max(odd_error, abs(square_partial(0.7, 2) - explicit))
    limit_error = abs(square_partial(math.pi / 2.0, 40) - 1.0)
    # Leibniz: 1 - 1/3 + 1/5 - ... = pi/4, so the square partial sum at pi/2 tends to 1.
    alpha = 1.0e-4
    length = 1.0
    time_s = 20.0
    mode1 = math.exp(-alpha * (math.pi / length) ** 2 * time_s)
    mode2 = math.exp(-alpha * (2.0 * math.pi / length) ** 2 * time_s)
    heat_error = abs(math.log(mode2) / math.log(mode1) - 4.0)
    return {
        "coeff_error": coeff_error,
        "odd_error": odd_error,
        "limit_error": limit_error,
        "heat_error": heat_error,
    }


CHECKS = (
    ("FS1", "coeff_error", 1e-12),
    ("FS2", "odd_error", 1e-12),
    ("FS3", "limit_error", 2e-2),
    ("FS4", "heat_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    path = ssis_root.resolve() / "ssislib" / "heat_diffusion_1d_reference.py"
    if not path.is_file():
        return None, "missing SSIS module: " + str(path)
    parent = str(ssis_root.resolve())
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.heat_diffusion_1d_reference as heat  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load SSIS heat diffusion module: {exc}"
    if not hasattr(heat, "heat_diffusion_1d_series"):
        return None, "SSIS heat module has no sine series"
    return heat, None


def ssis_error(heat: Any) -> float:
    alpha = 1.0e-4
    time_s = 20.0
    expected1 = math.exp(-alpha * math.pi ** 2 * time_s)
    expected2 = math.exp(-alpha * (2.0 * math.pi) ** 2 * time_s)
    actual1 = heat.heat_diffusion_1d_series(time_s, 0.5, ((1, 1.0),))
    actual2 = heat.heat_diffusion_1d_series(time_s, 0.25, ((2, 1.0),))
    error = 0.0
    for actual, expected in ((actual1, expected1), (actual2, expected2)):
        if type(actual) not in (int, float) or not math.isfinite(actual):
            return math.inf
        error = max(error, abs(actual - expected))
    peak = heat.heat_diffusion_1d_mode(time_s, t_amp_k=1.0, mode_n=1)
    if not isinstance(peak, dict) or type(peak.get("peak_temperature_k")) not in (int, float):
        return math.inf
    error = max(error, abs(peak["peak_temperature_k"] - expected1))
    return error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--ssis", type=Path, default=None)
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, column, limit in CHECKS:
        value = row[column]
        ok = math.isfinite(value) and value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.ssis is not None:
        heat, reason = try_load_ssis(args.ssis)
        if heat is None:
            print("FAIL FSX " + (reason or "SSIS unavailable"), file=sys.stderr)
            failed.append("FSX")
        else:
            value = ssis_error(heat)
            ok = math.isfinite(value) and value < 1e-9
            print(f"{'OK' if ok else 'FAIL'} FSX ssis_error={value:.3e} (limit 1e-9)")
            if not ok:
                failed.append("FSX")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
