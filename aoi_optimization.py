"""Bounded, dependency-free gradient descent with Armijo backtracking.

This module owns numerical optimization only: no chemistry, force-field
constants, plotting, data acquisition or domain-level validity claims.
The objective returns (energy, gradient), both in caller-defined units.
"""
import math


def _scalar(value, name, *, positive=False, nonnegative=False):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if positive and value <= 0 or nonnegative and value < 0:
        raise ValueError(f"{name} must be {'positive' if positive else 'nonnegative'}")
    return float(value)


def _integer(value, name, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(f"{name} must be an integer in [{lower}, {upper}]")
    return value


def minimize_gradient(objective, initial, *, max_steps=100, step_size=0.01,
                      gradient_tolerance=1e-6, energy_tolerance=1e-12,
                      max_backtracks=30, armijo=1e-4):
    """Minimize a scalar objective with an analytic gradient.

    Each step is normalized by max(abs(gradient)) so step_size is measured
    in the caller's *coordinate units*, not inverse energy curvature units.
    The Armijo condition rejects non-decreasing trial energies. The returned
    trace includes accepted positions, never rejected candidates.
    A small energy change alone is classified as plateau, not convergence.
    """
    _integer(max_steps, "max_steps", 1, 1000)
    _integer(max_backtracks, "max_backtracks", 1, 60)
    _scalar(step_size, "step_size", positive=True)
    _scalar(gradient_tolerance, "gradient_tolerance", positive=True)
    _scalar(energy_tolerance, "energy_tolerance", nonnegative=True)
    _scalar(armijo, "armijo", positive=True)
    if armijo >= 1:
        raise ValueError("armijo must be less than one")
    if not callable(objective):
        raise TypeError("objective must be callable")
    try:
        x = [_scalar(value, "initial coordinate") for value in initial]
    except TypeError as error:
        raise ValueError("initial must be a sequence of finite coordinates") from error
    if not 1 <= len(x) <= 768:
        raise ValueError("coordinate count must be in [1, 768]")

    def evaluate(coordinates):
        value, gradient = objective(tuple(coordinates))
        energy = _scalar(value, "energy")
        if isinstance(gradient, (str, bytes)):
            raise ValueError("gradient must be a numeric vector")
        try:
            g = [_scalar(part, "gradient component") for part in gradient]
        except TypeError as error:
            raise ValueError("gradient must be iterable") from error
        if len(g) != len(x):
            raise ValueError("gradient length differs from coordinate count")
        return energy, g

    energy, gradient = evaluate(x)
    def observation(step, alpha):
        return {"step": step, "energy": energy,
                "max_abs_gradient": max(abs(g) for g in gradient),
                "step_length": alpha, "coordinates": list(x)}
    history = [observation(0, 0.0)]
    reason = "max-steps"
    for step in range(1, max_steps + 1):
        maximum = max(abs(g) for g in gradient)
        if maximum <= gradient_tolerance:
            reason = "gradient-converged"
            break
        direction = [-g / maximum for g in gradient]
        slope = math.fsum(g * d for g, d in zip(gradient, direction))
        alpha = float(step_size)
        accepted = False
        for _ in range(max_backtracks):
            proposed = [v + alpha * d for v, d in zip(x, direction)]
            if not all(math.isfinite(v) for v in proposed):
                alpha *= 0.5
                continue
            # Out-of-domain coordinates are rejected, not committed.
            try:
                trial_energy, trial_gradient = evaluate(proposed)
            except ValueError:
                alpha *= 0.5
                continue
            if trial_energy <= energy + armijo * alpha * slope:
                old_energy = energy
                x, energy, gradient = proposed, trial_energy, trial_gradient
                history.append(observation(step, alpha))
                accepted = True
                if max(abs(g) for g in gradient) <= gradient_tolerance:
                    reason = "gradient-converged"
                elif old_energy - energy <= energy_tolerance:
                    reason = "energy-plateau"
                break
            alpha *= 0.5
        if not accepted:
            reason = "line-search-stalled"
            break
        if reason in ("gradient-converged", "energy-plateau"):
            break
    else:
        if max(abs(g) for g in gradient) <= gradient_tolerance:
            reason = "gradient-converged"
    return {
        "schema": "aoi-gradient-minimization/1",
        "status": reason,
        "converged": reason == "gradient-converged",
        "accepted_steps": len(history) - 1,
        "initial_energy": history[0]["energy"],
        "final_energy": energy,
        "coordinates": list(x),
        "final_gradient": gradient,
        "trace": history,
        "method": "normalized-steepest-descent-armijo",
        "limits": {"max_steps": max_steps, "max_backtracks": max_backtracks,
                   "step_size": float(step_size), "gradient_tolerance": float(gradient_tolerance),
                   "energy_tolerance": float(energy_tolerance)},
    }
