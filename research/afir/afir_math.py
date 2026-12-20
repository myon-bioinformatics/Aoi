#!/usr/bin/env python3
"""Judge AFIR tilt calculus from the gijutsu_himitsu video.

Source: https://x.com/gijutsu_himitsu/status/2134487437699396013

The video prints no formula. It shows an artificial force tilting a
terrain, one-water 0/96 and pass 2.1 eV, two-water 67/96 and pass
1.2 eV, a hydrogen relay, and that after the force is removed the path
and pass are sought again. Registers the calculus of a linear bias on
the documented model V(x)=(x^2−1)^2. Display numbers stay display
values. Not a DFT reproduction.
"""

from __future__ import annotations

import argparse
import math
import sys


DISPLAY_ONE_WATER_HITS = 0
DISPLAY_TWO_WATER_HITS = 67
DISPLAY_TRIALS = 96
DISPLAY_ONE_WATER_EV = 2.1
DISPLAY_TWO_WATER_EV = 1.2
DISPLAY_HYDROGEN_RELAY = "水素のリレー"
DISPLAY_RESEEK = "力を外して道と峠を求め直す"
DISPLAY_UNDIRECTED = "だれも指示していない道"
FD_STEP = 1.0e-5
# max V' on the left well: V'(−1/√3) = 8/(3√3).
CRITICAL_ALPHA = 8.0 / (3.0 * math.sqrt(3.0))
TILT_ALPHA = 2.0


def model_potential(x: float) -> float:
    return (x * x - 1.0) ** 2


def model_gradient(x: float) -> float:
    return 4.0 * x ** 3 - 4.0 * x


def model_hessian(x: float) -> float:
    return 12.0 * x * x - 4.0


def biased_potential(x: float, alpha: float) -> float:
    """Linear artificial bias that tilts the model terrain: F = V − α x."""
    return model_potential(x) - alpha * x


def biased_gradient(x: float, alpha: float) -> float:
    return model_gradient(x) - alpha


def biased_hessian(x: float, alpha: float) -> float:
    del alpha
    return model_hessian(x)


def finite_gradient(fn, x: float, *, step: float = FD_STEP) -> float:
    return (fn(x + step) - fn(x - step)) / (2.0 * step)


def finite_hessian(fn, x: float, *, step: float = 1.0e-4) -> float:
    return (fn(x + step) - 2.0 * fn(x) + fn(x - step)) / (step * step)


def critical_points(grad, *, lo: float = -2.0, hi: float = 2.0, samples: int = 800) -> list[float]:
    """Sign-change scan of a scalar gradient, then bisection."""
    xs: list[float] = []
    prev_x = lo
    prev_g = grad(lo)
    for i in range(1, samples + 1):
        x = lo + (hi - lo) * i / samples
        g = grad(x)
        if prev_g == 0.0:
            xs.append(prev_x)
        elif prev_g * g < 0.0:
            a, b = prev_x, x
            fa = prev_g
            for _ in range(60):
                mid = 0.5 * (a + b)
                fm = grad(mid)
                if fa * fm <= 0.0:
                    b = mid
                else:
                    a = mid
                    fa = fm
            xs.append(0.5 * (a + b))
        prev_x, prev_g = x, g
    return xs


def descend(grad, x0: float, *, step: float = 0.02, iters: int = 400) -> float:
    x = x0
    for _ in range(iters):
        x -= step * grad(x)
    return x


def unit_row() -> dict[str, float]:
    samples = (-1.2, -0.7, -0.2, 0.0, 0.4, 1.1)

    # AF1: F = V − α x and ∇F = ∇V − α. Finite difference matches.
    tilt_error = 0.0
    for alpha in (0.0, 0.5, TILT_ALPHA):
        for x in samples:
            tilt_error = max(
                tilt_error,
                abs(biased_potential(x, alpha) - (model_potential(x) - alpha * x)),
                abs(biased_gradient(x, alpha) - (model_gradient(x) - alpha)),
                abs(finite_gradient(lambda y, a=alpha: biased_potential(y, a), x) - biased_gradient(x, alpha)),
            )
    # Video: 地形を傾けるのと同じ. A positive α lowers the right well.
    if not (biased_potential(1.0, TILT_ALPHA) < biased_potential(-1.0, TILT_ALPHA)):
        tilt_error = max(tilt_error, 1.0)

    # AF2: linear bias leaves the Hessian unchanged.
    curvature_error = 0.0
    for alpha in (0.0, 0.5, TILT_ALPHA):
        for x in samples:
            curvature_error = max(
                curvature_error,
                abs(biased_hessian(x, alpha) - model_hessian(x)),
                abs(finite_hessian(lambda y, a=alpha: biased_potential(y, a), x) - model_hessian(x)),
            )

    # AF3: sufficient α removes the barrier of F.
    barrier_error = 0.0
    v_crit = critical_points(model_gradient)
    if len(v_crit) != 3:
        barrier_error = max(barrier_error, 1.0)
    f_small = critical_points(lambda x: biased_gradient(x, 0.5))
    if len(f_small) != 3:
        barrier_error = max(barrier_error, 1.0)
    f_large = critical_points(lambda x: biased_gradient(x, TILT_ALPHA))
    if len(f_large) != 1:
        barrier_error = max(barrier_error, 1.0)
    # At the unbiased barrier x=0, V'=0 but F'=−α ≠ 0 once tilted.
    barrier_error = max(barrier_error, abs(model_gradient(0.0)))
    if abs(biased_gradient(0.0, TILT_ALPHA)) < 0.5:
        barrier_error = max(barrier_error, 1.0)
    # Downhill: F decreases from the left well toward the remaining minimum.
    left = -1.0
    right_min = f_large[0] if f_large else 1.2
    if not (biased_potential(right_min, TILT_ALPHA) < biased_potential(left, TILT_ALPHA)):
        barrier_error = max(barrier_error, 1.0)
    if not (TILT_ALPHA > CRITICAL_ALPHA):
        barrier_error = max(barrier_error, 1.0)
    # Mountain disappears into a descent: F' stays negative on a crossing sample.
    x = -1.0
    crossed = False
    while x < 1.0:
        if biased_gradient(x, TILT_ALPHA) >= 0.0 and x < 0.8:
            # A remaining left critical region would break the downhill claim.
            if x < 0.5:
                barrier_error = max(barrier_error, 1.0)
        if x > 0.0:
            crossed = True
        x += 0.05
    if not crossed:
        barrier_error = max(barrier_error, 1.0)

    # AF4: remove the force, recover V's path and pass. Pushed path ≠ true path.
    path_error = 0.0
    recovered = critical_points(lambda x: biased_gradient(x, 0.0))
    expected = (-1.0, 0.0, 1.0)
    if len(recovered) != 3:
        path_error = max(path_error, 1.0)
    else:
        for got, want in zip(sorted(recovered), expected):
            path_error = max(path_error, abs(got - want))
    # True pass of V is x=0, V''=−4 < 0.
    path_error = max(path_error, abs(model_gradient(0.0)))
    if not (model_hessian(0.0) < 0.0):
        path_error = max(path_error, 1.0)
    pushed = descend(lambda x: biased_gradient(x, TILT_ALPHA), -1.0)
    # After descent on F, the point is near F's remaining minimum, not V's pass.
    if f_large:
        path_error = max(path_error, abs(pushed - f_large[0]))
    if abs(pushed) < 0.2:
        path_error = max(path_error, 1.0)
    # The pushed trajectory crosses the original pass while F' ≠ V'.
    if abs(biased_gradient(0.0, TILT_ALPHA) - model_gradient(0.0)) < 0.5:
        path_error = max(path_error, 1.0)
    # After removing α, gradient descent on V from the left well stays in the left well.
    relaxed = descend(model_gradient, -1.0)
    path_error = max(path_error, abs(relaxed + 1.0))
    if DISPLAY_RESEEK != "力を外して道と峠を求め直す":
        path_error = max(path_error, 1.0)
    if DISPLAY_UNDIRECTED != "だれも指示していない道":
        path_error = max(path_error, 1.0)

    # AF5: display values, not a DFT reproduction and not the model height.
    display_error = 0.0
    if DISPLAY_ONE_WATER_HITS != 0 or DISPLAY_TRIALS != 96:
        display_error = max(display_error, 1.0)
    if DISPLAY_TWO_WATER_HITS != 67:
        display_error = max(display_error, 1.0)
    if DISPLAY_ONE_WATER_EV != 2.1 or DISPLAY_TWO_WATER_EV != 1.2:
        display_error = max(display_error, 1.0)
    if DISPLAY_HYDROGEN_RELAY != "水素のリレー":
        display_error = max(display_error, 1.0)
    # Model barrier height is 1, distinct from the printed 2.1 eV and 1.2 eV.
    if abs(model_potential(0.0) - 1.0) > 1e-15:
        display_error = max(display_error, 1.0)
    if abs(DISPLAY_ONE_WATER_EV - model_potential(0.0)) < 0.5:
        display_error = max(display_error, 1.0)
    # Two waters lower the printed pass: 1.2 < 2.1.
    if not (DISPLAY_TWO_WATER_EV < DISPLAY_ONE_WATER_EV):
        display_error = max(display_error, 1.0)

    return {
        "tilt_error": tilt_error,
        "curvature_error": curvature_error,
        "barrier_error": barrier_error,
        "path_error": path_error,
        "display_error": display_error,
    }


CHECKS = (
    ("AF1", "tilt_error", 1e-8),
    ("AF2", "curvature_error", 1e-6),
    ("AF3", "barrier_error", 1e-9),
    ("AF4", "path_error", 1e-8),
    ("AF5", "display_error", 1e-12),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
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
