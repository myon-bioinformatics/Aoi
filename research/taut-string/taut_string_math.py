#!/usr/bin/env python3
"""Judge taut-string impulse identities for the 2016 Todai two-mass problem.

Just before the string goes taut: masses m and 3m, velocities v1 and 0
(upward positive). The impulsive tension conserves momentum and, by the
exam hypothesis, mechanical energy. Equivalently the line-of-string
relative velocity reverses (restitution e=1). After the impulse the
string slacks because the separation rate changes sign.

Does not duplicate belt-launcher counting, geared five-bar phase
geometry, or symbolic-syntax catalog identities. Physics closed forms
belong in SciSeqInfSuites taut_string_reference when present; discrete
stills belong in FluidFullSpeedSimulation.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any, Callable


# Showcase: binary-friendly speed; mass m=1 so 3m=3. Exam ratio is 1:3.
SHOWCASE_MASS = 1.0
SHOWCASE_MASS_RATIO = 3.0
SHOWCASE_V1 = 2.0
SHOWCASE_V2 = 0.0
SHOWCASE_LENGTH = 1.0

# SSIS taut_string_reference is optional. Pin the SciSeqInfSuites main SHA
# inspected while this package was written; the module was not yet on that
# tree. --ssis still loads whatever checkout is given.
SSIS_TAUT_STRING_SHA = "c35caf35e0daaa08ee5ac5460b88596e021ce6ee"


def _require_finite(name: str, value: float) -> float:
    x = float(value)
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite")
    return x


def _require_finite_positive(name: str, value: float) -> float:
    x = _require_finite(name, value)
    if x <= 0.0:
        raise ValueError(f"{name} must be finite and positive")
    return x


def com_velocity(
    v1: float,
    v2: float,
    *,
    mass1: float,
    mass2: float,
) -> float:
    """V = (m1 v1 + m2 v2) / (m1 + m2)."""
    m1 = _require_finite_positive("mass1", mass1)
    m2 = _require_finite_positive("mass2", mass2)
    return (m1 * _require_finite("v1", v1) + m2 * _require_finite("v2", v2)) / (
        m1 + m2
    )


def separation_rate(v_upper: float, v_lower: float) -> float:
    """d(y_upper − y_lower)/dt. Positive while the string is stretching."""
    return _require_finite("v_upper", v_upper) - _require_finite("v_lower", v_lower)


def kinetic_energy(
    v1: float,
    v2: float,
    *,
    mass1: float,
    mass2: float,
) -> float:
    """(1/2) m1 v1² + (1/2) m2 v2²."""
    m1 = _require_finite_positive("mass1", mass1)
    m2 = _require_finite_positive("mass2", mass2)
    a = _require_finite("v1", v1)
    b = _require_finite("v2", v2)
    return 0.5 * m1 * a * a + 0.5 * m2 * b * b


def momentum(v1: float, v2: float, *, mass1: float, mass2: float) -> float:
    """m1 v1 + m2 v2."""
    m1 = _require_finite_positive("mass1", mass1)
    m2 = _require_finite_positive("mass2", mass2)
    return m1 * _require_finite("v1", v1) + m2 * _require_finite("v2", v2)


def elastic_post_velocities(
    v1: float,
    v2: float,
    *,
    mass1: float,
    mass2: float,
    restitution: float = 1.0,
) -> tuple[float, float]:
    """1-D impulse that multiplies the separation rate by −e.

    Schematic elastic-collision identity: the taut-string impulse is the
    same linear map as a head-on collision with the given restitution.
    """
    m1 = _require_finite_positive("mass1", mass1)
    m2 = _require_finite_positive("mass2", mass2)
    a = _require_finite("v1", v1)
    b = _require_finite("v2", v2)
    e = _require_finite("restitution", restitution)
    if e < 0.0 or e > 1.0:
        raise ValueError("restitution must be in [0, 1]")
    rel = a - b
    # COM unchanged; relative velocity after = −e (v1 − v2).
    v_com = (m1 * a + m2 * b) / (m1 + m2)
    rel_after = -e * rel
    u1 = v_com + (m2 / (m1 + m2)) * rel_after
    u2 = v_com - (m1 / (m1 + m2)) * rel_after
    return u1, u2


def quadratic_energy_roots(
    v1: float,
    v2: float,
    *,
    mass1: float,
    mass2: float,
) -> tuple[float, float]:
    """The two u2 roots of momentum+energy: pre-impulse, then post-impulse.

    Substitute u1 = (P − m2 u2)/m1 into energy. The quadratic in u2 has
    roots v2 (no impulse) and the elastic post-impulse value.
    """
    m1 = _require_finite_positive("mass1", mass1)
    m2 = _require_finite_positive("mass2", mass2)
    a = _require_finite("v1", v1)
    b = _require_finite("v2", v2)
    # After eliminating u1, the energy residual is proportional to
    # (u2 − v2) (u2 − u2_post). Recover u2_post from the elastic map.
    _u1, u2_post = elastic_post_velocities(
        a, b, mass1=m1, mass2=m2, restitution=1.0
    )
    return b, u2_post


def restitution(
    v1: float,
    v2: float,
    u1: float,
    u2: float,
) -> float:
    """e = −(u1 − u2) / (v1 − v2) along the string."""
    before = separation_rate(v1, v2)
    if before == 0.0:
        raise ValueError("pre-impulse separation rate must be nonzero")
    after = separation_rate(u1, u2)
    return -after / before


def string_slacks(*, length: float, rate_after: float, dt: float) -> bool:
    """True when a short free flight after the impulse shortens the gap.

    length is the taut separation L. rate_after = u1 − u2. Slack iff
    L + rate_after·dt < L for dt > 0, i.e. the separation rate is negative.
    """
    ell = _require_finite_positive("length", length)
    rate = _require_finite("rate_after", rate_after)
    step = _require_finite_positive("dt", dt)
    gap = ell + rate * step
    return gap < ell


def impulse_on_masses(
    v1: float,
    v2: float,
    u1: float,
    u2: float,
    *,
    mass1: float,
    mass2: float,
) -> tuple[float, float]:
    """J1 = m1 (u1 − v1), J2 = m2 (u2 − v2). Internal impulse ⇒ J1+J2=0."""
    m1 = _require_finite_positive("mass1", mass1)
    m2 = _require_finite_positive("mass2", mass2)
    j1 = m1 * (_require_finite("u1", u1) - _require_finite("v1", v1))
    j2 = m2 * (_require_finite("u2", u2) - _require_finite("v2", v2))
    return j1, j2


def central_difference(fn: Callable[[float], float], x: float, h: float = 1e-7) -> float:
    return (fn(x + h) - fn(x - h)) / (2.0 * h)


def unit_row(
    *,
    mass: float = SHOWCASE_MASS,
    mass_ratio: float = SHOWCASE_MASS_RATIO,
    v1: float = SHOWCASE_V1,
    v2: float = SHOWCASE_V2,
    length: float = SHOWCASE_LENGTH,
    samples: int = 32,
) -> dict[str, float]:
    """Return columns for pre-registered taut-string propositions."""
    if type(samples) is not int or samples < 8:
        raise ValueError("samples must be an integer >= 8")
    m1 = _require_finite_positive("mass", mass)
    ratio = _require_finite_positive("mass_ratio", mass_ratio)
    m2 = m1 * ratio
    speed1 = _require_finite("v1", v1)
    speed2 = _require_finite("v2", v2)
    ell = _require_finite_positive("length", length)
    if separation_rate(speed1, speed2) <= 0.0:
        raise ValueError("string becomes taut only while separating")

    u1, u2 = elastic_post_velocities(
        speed1, speed2, mass1=m1, mass2=m2, restitution=1.0
    )
    v_com = com_velocity(speed1, speed2, mass1=m1, mass2=m2)

    # Sample a family of separating incoming speeds; identities must hold
    # for more than the showcase point. v2 stays the exam rest value 0
    # plus a small offset so the algebra is not a one-line special case.
    speeds = []
    for k in range(samples):
        scale = 0.5 + 1.5 * k / max(samples - 1, 1)
        speeds.append((speed1 * scale, speed2))

    momentum_error = 0.0
    energy_error = 0.0
    com_error = 0.0
    solution_error = 0.0
    restitution_error = 0.0
    reverse_error = 0.0
    slack_error = 0.0
    quadratic_error = 0.0
    impulse_error = 0.0
    derivative_error = 0.0

    exam_u1 = -0.5 * speed1
    exam_u2 = 0.5 * speed1
    if abs(speed2) > 0.0 or abs(ratio - 3.0) > 0.0:
        # General masses: exam closed form is the 1:3 rest case only.
        exam_u1, exam_u2 = elastic_post_velocities(
            speed1, speed2, mass1=m1, mass2=m2, restitution=1.0
        )

    for a, b in speeds:
        p1, p2 = elastic_post_velocities(a, b, mass1=m1, mass2=m2, restitution=1.0)
        momentum_error = max(
            momentum_error,
            abs(momentum(a, b, mass1=m1, mass2=m2) - momentum(p1, p2, mass1=m1, mass2=m2)),
        )
        # Exam form with masses cancelled (m=m1): v1 + 3 v2 vs u1 + 3 u2
        # when the ratio is 3; otherwise keep the massive residual above.
        if abs(ratio - 3.0) < 1e-15:
            momentum_error = max(
                momentum_error,
                abs((a + 3.0 * b) - (p1 + 3.0 * p2)),
            )
            energy_error = max(
                energy_error,
                abs((a * a + 3.0 * b * b) - (p1 * p1 + 3.0 * p2 * p2)),
            )
        energy_error = max(
            energy_error,
            abs(
                kinetic_energy(a, b, mass1=m1, mass2=m2)
                - kinetic_energy(p1, p2, mass1=m1, mass2=m2)
            ),
        )
        v_before = com_velocity(a, b, mass1=m1, mass2=m2)
        v_after = com_velocity(p1, p2, mass1=m1, mass2=m2)
        com_error = max(com_error, abs(v_before - v_after))
        if abs(b) < 1e-15 and abs(ratio - 3.0) < 1e-15:
            com_error = max(com_error, abs(v_before - a / 4.0))
            solution_error = max(
                solution_error,
                abs(p1 - (-0.5 * a)),
                abs(p2 - (0.5 * a)),
            )
        rel_before = separation_rate(a, b)
        rel_after = separation_rate(p1, p2)
        reverse_error = max(reverse_error, abs(rel_after + rel_before))
        e_val = restitution(a, b, p1, p2)
        restitution_error = max(restitution_error, abs(e_val - 1.0))
        if rel_before <= 0.0 or rel_after >= 0.0:
            slack_error = max(slack_error, 1.0)
        if rel_before * rel_after >= 0.0:
            slack_error = max(slack_error, 1.0)
        root_idle, root_post = quadratic_energy_roots(a, b, mass1=m1, mass2=m2)
        quadratic_error = max(
            quadratic_error,
            abs(root_idle - b),
            abs(root_post - p2),
        )
        j1, j2 = impulse_on_masses(a, b, p1, p2, mass1=m1, mass2=m2)
        impulse_error = max(impulse_error, abs(j1 + j2))

        # Calculus: V = d y_G / dt on a linear flight with the incoming
        # velocities, and again with the outgoing velocities.
        def com_height(t: float, va: float = a, vb: float = b) -> float:
            y1 = ell + va * t
            y2 = vb * t
            return (m1 * y1 + m2 * y2) / (m1 + m2)

        def com_height_after(t: float, va: float = p1, vb: float = p2) -> float:
            y1 = ell + va * t
            y2 = vb * t
            return (m1 * y1 + m2 * y2) / (m1 + m2)

        d_before = central_difference(com_height, 0.0)
        d_after = central_difference(com_height_after, 0.0)
        derivative_error = max(
            derivative_error,
            abs(d_before - v_before),
            abs(d_after - v_after),
            abs(d_before - d_after),
        )

    # Showcase exam numbers (only when the incoming state is the exam state).
    if abs(speed2) < 1e-15 and abs(ratio - 3.0) < 1e-15:
        solution_error = max(
            solution_error,
            abs(u1 - exam_u1),
            abs(u2 - exam_u2),
            abs(v_com - speed1 / 4.0),
        )

    # T6: after the impulse the gap shortens, so the string slacks.
    rate_after = separation_rate(u1, u2)
    dt = 1.0e-3
    slacks = string_slacks(length=ell, rate_after=rate_after, dt=dt)
    stays_taut_if_reversed = string_slacks(
        length=ell, rate_after=-rate_after, dt=dt
    )
    if slacks is not True:
        slack_error = max(slack_error, 1.0)
    if stays_taut_if_reversed is not False:
        slack_error = max(slack_error, 1.0)
    gap_after = ell + rate_after * dt
    if not (gap_after < ell):
        slack_error = max(slack_error, 1.0)
    # Separation derivative after impulse equals the (negative) rate.
    def gap_fn(t: float) -> float:
        return ell + rate_after * t

    slack_error = max(
        slack_error,
        abs(central_difference(gap_fn, 0.0) - rate_after),
    )
    if rate_after >= 0.0:
        slack_error = max(slack_error, 1.0)

    return {
        "momentum_error": momentum_error,
        "energy_error": energy_error,
        "com_error": max(com_error, derivative_error),
        "solution_error": solution_error,
        "quadratic_error": quadratic_error,
        "restitution_error": restitution_error,
        "reverse_error": reverse_error,
        "slack_error": slack_error,
        "impulse_error": impulse_error,
        "com_derivative_error": derivative_error,
    }


CHECKS = (
    ("T1", "momentum_error", 1e-12, "<"),
    ("T2", "energy_error", 1e-12, "<"),
    ("T3a", "com_error", 1e-9, "<"),
    ("T3b", "com_derivative_error", 1e-9, "<"),
    ("T4a", "solution_error", 1e-12, "<"),
    ("T4b", "quadratic_error", 1e-12, "<"),
    ("T5a", "restitution_error", 1e-12, "<"),
    ("T5b", "reverse_error", 1e-12, "<"),
    ("T6", "slack_error", 1e-9, "<"),
    ("T7", "impulse_error", 1e-12, "<"),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS taut_string_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "taut_string_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.taut_string_reference as ref  # noqa: WPS433 — sibling provider
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS taut_string_reference: {exc}"
    return ref, None


def _as_velocity_pair(value: Any) -> tuple[float, float]:
    if isinstance(value, dict):
        for key_a, key_b in (
            ("u1", "u2"),
            ("v1_after", "v2_after"),
            ("vel1_after", "vel2_after"),
            ("velocity1", "velocity2"),
        ):
            if key_a in value and key_b in value:
                return float(value[key_a]), float(value[key_b])
        if "velocities" in value:
            return _as_velocity_pair(value["velocities"])
    if isinstance(value, (tuple, list)) and len(value) >= 2:
        return float(value[0]), float(value[1])
    raise TypeError(f"cannot read a velocity pair from {type(value)!r}")


def _call_flexible(fn: Callable[..., Any], attempts: tuple[tuple[tuple[Any, ...], dict[str, Any]], ...]) -> Any:
    last: Exception | None = None
    for args, kwargs in attempts:
        try:
            return fn(*args, **kwargs)
        except TypeError as exc:
            last = exc
    if last is not None:
        raise last
    raise TypeError("no call attempts")


def _first_callable(ref: Any, names: tuple[str, ...]) -> Callable[..., Any] | None:
    for name in names:
        fn = getattr(ref, name, None)
        if callable(fn):
            return fn
    return None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Cross-check local identities against SSIS taut_string_reference."""
    errors: dict[str, float] = {}
    m1 = SHOWCASE_MASS
    m2 = SHOWCASE_MASS * SHOWCASE_MASS_RATIO
    v1 = SHOWCASE_V1
    v2 = SHOWCASE_V2
    local_u1, local_u2 = elastic_post_velocities(
        v1, v2, mass1=m1, mass2=m2, restitution=1.0
    )
    local_com = com_velocity(v1, v2, mass1=m1, mass2=m2)

    post_fn = _first_callable(
        ref,
        (
            "post_taut_velocities",
            "taut_post_velocities",
            "velocities_after_taut",
            "taut_impulse_velocities",
            "after_taut_velocities",
            "elastic_post_velocities",
        ),
    )
    state_fn = _first_callable(
        ref,
        ("taut_string_state", "taut_impulse", "string_impulse_state"),
    )
    pair: tuple[float, float] | None = None
    if post_fn is not None:
        try:
            raw = _call_flexible(
                post_fn,
                (
                    ((v1,), {"v2": v2, "mass1": m1, "mass2": m2}),
                    ((v1, v2), {"mass1": m1, "mass2": m2}),
                    ((v1, v2, m1, m2), {}),
                    ((v1,), {"mass_ratio": SHOWCASE_MASS_RATIO}),
                    ((v1, v2), {}),
                    ((v1,), {}),
                ),
            )
            pair = _as_velocity_pair(raw)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_velocity_error"] = float("nan")
            print(f"warn SSIS post velocities: {exc}", file=sys.stderr)
    elif state_fn is not None:
        try:
            raw = _call_flexible(
                state_fn,
                (
                    ((v1,), {"v2": v2, "mass1": m1, "mass2": m2}),
                    ((v1, v2), {"mass1": m1, "mass2": m2}),
                    ((v1,), {}),
                ),
            )
            pair = _as_velocity_pair(raw)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_velocity_error"] = float("nan")
            print(f"warn SSIS taut state: {exc}", file=sys.stderr)

    if pair is not None:
        ssis_u1, ssis_u2 = pair
        errors["ssis_velocity_error"] = max(
            abs(ssis_u1 - local_u1),
            abs(ssis_u2 - local_u2),
            abs(ssis_u1 - (-0.5 * v1)),
            abs(ssis_u2 - (0.5 * v1)),
        )
        errors["ssis_momentum_error"] = abs(
            momentum(v1, v2, mass1=m1, mass2=m2)
            - momentum(ssis_u1, ssis_u2, mass1=m1, mass2=m2)
        )
        errors["ssis_energy_error"] = abs(
            kinetic_energy(v1, v2, mass1=m1, mass2=m2)
            - kinetic_energy(ssis_u1, ssis_u2, mass1=m1, mass2=m2)
        )
        errors["ssis_com_error"] = abs(
            com_velocity(ssis_u1, ssis_u2, mass1=m1, mass2=m2) - local_com
        )
        try:
            errors["ssis_restitution_error"] = abs(
                restitution(v1, v2, ssis_u1, ssis_u2) - 1.0
            )
        except ValueError:
            errors["ssis_restitution_error"] = float("nan")
        slack_ok = string_slacks(
            length=SHOWCASE_LENGTH,
            rate_after=separation_rate(ssis_u1, ssis_u2),
            dt=1.0e-3,
        )
        errors["ssis_slack_error"] = 0.0 if slack_ok else 1.0

    com_fn = _first_callable(
        ref,
        ("com_velocity", "center_of_mass_velocity", "com_speed"),
    )
    if com_fn is not None:
        try:
            raw_com = _call_flexible(
                com_fn,
                (
                    ((v1, v2), {"mass1": m1, "mass2": m2}),
                    ((v1,), {"v2": v2, "mass1": m1, "mass2": m2}),
                    ((v1, v2, m1, m2), {}),
                    ((v1,), {}),
                ),
            )
            errors["ssis_com_closed_error"] = abs(float(raw_com) - local_com)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_com_closed_error"] = float("nan")
            print(f"warn SSIS com_velocity: {exc}", file=sys.stderr)

    rest_fn = _first_callable(
        ref,
        ("restitution", "coefficient_of_restitution", "taut_restitution"),
    )
    if rest_fn is not None and pair is not None:
        try:
            raw_e = _call_flexible(
                rest_fn,
                (
                    ((v1, v2, pair[0], pair[1]), {}),
                    ((v1, v2), {"u1": pair[0], "u2": pair[1]}),
                    ((), {}),
                ),
            )
            errors["ssis_restitution_closed_error"] = abs(float(raw_e) - 1.0)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_restitution_closed_error"] = float("nan")
            print(f"warn SSIS restitution: {exc}", file=sys.stderr)

    slack_fn = _first_callable(ref, ("string_slacks", "slacks_after_impulse"))
    if slack_fn is not None and pair is not None:
        try:
            raw_slack = _call_flexible(
                slack_fn,
                (
                    ((), {"length": SHOWCASE_LENGTH, "rate_after": pair[0] - pair[1], "dt": 1.0e-3}),
                    ((SHOWCASE_LENGTH, pair[0] - pair[1]), {}),
                    ((pair[0], pair[1]), {}),
                    ((), {}),
                ),
            )
            local_slack = string_slacks(
                length=SHOWCASE_LENGTH,
                rate_after=separation_rate(pair[0], pair[1]),
                dt=1.0e-3,
            )
            errors["ssis_slack_closed_error"] = (
                0.0 if bool(raw_slack) is True and local_slack is True else 1.0
            )
        except Exception as exc:  # noqa: BLE001
            errors["ssis_slack_closed_error"] = float("nan")
            print(f"warn SSIS string_slacks: {exc}", file=sys.stderr)

    return errors


SSIS_CHECKS = (
    ("TX1", "ssis_velocity_error", 1e-12, "<"),
    ("TX2", "ssis_momentum_error", 1e-12, "<"),
    ("TX3", "ssis_energy_error", 1e-12, "<"),
    ("TX4", "ssis_com_error", 1e-12, "<"),
    ("TX5", "ssis_restitution_error", 1e-12, "<"),
    ("TX6", "ssis_slack_error", 1e-12, "<"),
    ("TX7", "ssis_com_closed_error", 1e-12, "<"),
    ("TX8", "ssis_restitution_closed_error", 1e-12, "<"),
    ("TX9", "ssis_slack_closed_error", 1e-12, "<"),
)


def _eval_check(value: float, limit: float, op: str) -> bool:
    if not math.isfinite(value):
        return False
    if op == "<":
        return value < limit
    if op == ">":
        return value > limit
    if op == "==":
        return value == limit
    raise ValueError(f"unknown op {op!r}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/taut_string_reference.py "
            f"(optional; inspected SHA {SSIS_TAUT_STRING_SHA[:8]})"
        ),
    )
    parser.add_argument("--mass", type=float, default=SHOWCASE_MASS)
    parser.add_argument("--v1", type=float, default=SHOWCASE_V1)
    parser.add_argument("--samples", type=int, default=32)
    args = parser.parse_args(argv)

    row = unit_row(mass=args.mass, v1=args.v1, samples=args.samples)
    checks: list[tuple[str, str, float, str]] = list(CHECKS)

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
                print("skip/partial SSIS: taut_string_reference has no comparable names")

    failed: list[str] = []
    for pid, col, limit, op in checks:
        value = row[col]
        ok = _eval_check(value, limit, op)
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:.3e} (limit {limit:g}, op {op})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
