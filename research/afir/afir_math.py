#!/usr/bin/env python3
"""Judge AFIR tilt calculus from the gijutsu_himitsu video.

Source: https://x.com/gijutsu_himitsu/status/2134487437699396013

The video prints no formula. It shows an artificial force tilting a
terrain, one-water 0/96 and pass 2.1 eV, two-water 67/96 and pass
1.2 eV, a hydrogen relay, and that after the force is removed the path
and pass are sought again. Registers the calculus of a linear bias on
the documented model V(x)=(x^2−1)^2. Display numbers stay display
values. Not a DFT reproduction.
The 1D linear-bias model closed forms live in SciSeqInfSuites
afir_linear_bias_reference at merge 1052e927; optional --ssis compares
those values. Aoi still owns the registered propositions and the
stdlib --check.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any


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

# Optional --ssis pin: SciSeqInfSuites PR #318 merge on main.
SSIS_AFIR_SHA = "1052e927e05673267926009ef0f9a5c4d8c62f3a"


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

SSIS_CHECKS = (
    ("AFX1", "ssis_model_error", 1e-9),
    ("AFX2", "ssis_bias_error", 1e-8),
    ("AFX3", "ssis_display_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS afir_linear_bias_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "afir_linear_bias_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.afir_linear_bias_reference as ref  # noqa: WPS433 — sibling provider
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS afir_linear_bias_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Compare Aoi tilt calculus with the SSIS 1D linear-bias model.

    SSIS writes F = E + α x and walks from +1 to −1. Aoi writes F = V − α x
    and tilts toward +x. The even double well makes those the same model
    after x → −x. Display values stay display values, not DFT.
    """
    errors: dict[str, float] = {}
    energy_fn = getattr(ref, "double_well_model_energy", None)
    barrier_fn = getattr(ref, "unbiased_model_barrier", None)
    if callable(energy_fn):
        try:
            model_err = 0.0
            for x in (-1.0, -0.4, 0.0, 0.7, 1.0):
                model_err = max(model_err, abs(float(energy_fn(x)) - model_potential(x)))
            if callable(barrier_fn):
                model_err = max(model_err, abs(float(barrier_fn()) - model_potential(0.0)))
            errors["ssis_model_error"] = model_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_model_error"] = float("nan")
            print(f"warn SSIS AFIR model energy: {exc}", file=sys.stderr)

    bias_fn = getattr(ref, "linear_bias_model_potential", None)
    slope_fn = getattr(ref, "linear_bias_model_slope", None)
    crit_fn = getattr(ref, "critical_linear_bias", None)
    walk_fn = getattr(ref, "apply_then_remove_linear_bias", None)
    if callable(bias_fn) or callable(crit_fn) or callable(walk_fn):
        try:
            bias_err = 0.0
            alpha = TILT_ALPHA
            if callable(bias_fn):
                for x in (-1.0, -0.3, 0.0, 0.8, 1.0):
                    # Aoi F = V − α x equals SSIS F(x, −α) = E + (−α) x.
                    bias_err = max(
                        bias_err,
                        abs(float(bias_fn(x, -alpha)) - biased_potential(x, alpha)),
                    )
                    # Sign-flipped coordinate: SSIS +α walk matches Aoi −α tilt.
                    bias_err = max(
                        bias_err,
                        abs(float(bias_fn(-x, alpha)) - biased_potential(x, alpha)),
                    )
            if callable(slope_fn):
                bias_err = max(
                    bias_err,
                    abs(float(slope_fn(0.0, -alpha)) - biased_gradient(0.0, alpha)),
                )
            if callable(crit_fn):
                bias_err = max(bias_err, abs(float(crit_fn()) - CRITICAL_ALPHA))
            if callable(walk_fn) and callable(crit_fn):
                row = walk_fn(float(crit_fn()) + 0.1)
                if not row.get("bias_exceeds_critical"):
                    bias_err = max(bias_err, 1.0)
                if not row.get("crossed_to_product"):
                    bias_err = max(bias_err, 1.0)
                if not row.get("pushed_path_is_approximate"):
                    bias_err = max(bias_err, 1.0)
                if row.get("video_dft_reproduced"):
                    bias_err = max(bias_err, 1.0)
                bias_err = max(
                    bias_err,
                    abs(float(row["unbiased_barrier_on_approximate_path"]) - 1.0),
                )
            errors["ssis_bias_error"] = bias_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_bias_error"] = float("nan")
            print(f"warn SSIS AFIR linear bias: {exc}", file=sys.stderr)

    facts_fn = getattr(ref, "video_afir_display_facts", None)
    if callable(facts_fn):
        try:
            facts = facts_fn()
            display_err = abs(float(facts["one_water_orientations_reacted"]) - DISPLAY_ONE_WATER_HITS)
            display_err = max(
                display_err,
                abs(float(facts["orientation_count"]) - DISPLAY_TRIALS),
            )
            display_err = max(
                display_err,
                abs(float(facts["two_water_orientations_reacted"]) - DISPLAY_TWO_WATER_HITS),
            )
            display_err = max(
                display_err,
                abs(float(facts["one_water_pass_height_ev"]) - DISPLAY_ONE_WATER_EV),
            )
            display_err = max(
                display_err,
                abs(float(facts["two_water_pass_height_ev"]) - DISPLAY_TWO_WATER_EV),
            )
            if facts.get("model_reproduces_video_dft"):
                display_err = max(display_err, 1.0)
            if facts.get("afir_formula_printed"):
                display_err = max(display_err, 1.0)
            errors["ssis_display_error"] = display_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_display_error"] = float("nan")
            print(f"warn SSIS AFIR display facts: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/afir_linear_bias_reference.py "
            f"(optional; preferred SHA {SSIS_AFIR_SHA[:8]}, PR #318 merge)"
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
                print("skip/partial SSIS: afir_linear_bias_reference has no comparable names")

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
