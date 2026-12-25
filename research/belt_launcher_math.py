#!/usr/bin/env python3
"""Judge belt-launcher counting and calculus propositions (stdlib).

Constant belt speed v, pitch p: period T=p/v, rate r=v/p.
Finite magazine M: N(t)=min(M, 1+floor((t-t0)/T)) while firing,
remaining R=M-N, empty at t_empty=t0+(M-1)T.
"Infinite" fire is false for finite M. Jam is a geometric boolean
gate on feed angle, not a probability.

Does not duplicate geared five-bar phase geometry, stationary-action
path variation, or symbolic-syntax catalog identities. Physics closed
forms belong in SciSeqInfSuites belt_launcher_reference when present;
discrete still sims belong in FluidFullSpeedSimulation.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any, Callable


# Showcase belt: binary-friendly pitch/speed. M=9 is the short's 9-level slope.
SHOWCASE_SPEED = 2.0
SHOWCASE_PITCH = 0.5
SHOWCASE_T0 = 0.0
SHOWCASE_MAGAZINE = 9
SHOWCASE_FEED_THRESHOLD = 0.40

# Preferred SSIS checkout for optional --ssis cross-check (PR #311 head).
# After #311 lands, the merge SHA on SciSeqInfSuites main is equivalent if
# ssislib/belt_launcher_reference.py is unchanged from this pin.
SSIS_BELT_LAUNCHER_SHA = "84971f497ffcc17c95dc4a72c5346911ea6c41f8"


def _require_finite_positive(name: str, value: float) -> float:
    x = float(value)
    if not math.isfinite(x) or x <= 0.0:
        raise ValueError(f"{name} must be finite and positive")
    return x


def _require_finite(name: str, value: float) -> float:
    x = float(value)
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite")
    return x


def _require_magazine(magazine: int) -> int:
    if type(magazine) is not int or magazine < 1:
        raise ValueError("magazine must be an integer >= 1")
    return magazine


def period(*, pitch: float, speed: float) -> float:
    """T = p / v."""
    return _require_finite_positive("pitch", pitch) / _require_finite_positive(
        "speed", speed
    )


def rate(*, pitch: float, speed: float) -> float:
    """r = v / p."""
    return _require_finite_positive("speed", speed) / _require_finite_positive(
        "pitch", pitch
    )


def shot_time(n: int, *, t0: float, period_s: float) -> float:
    """t_n = t0 + n T (n = 0 is the first shot)."""
    if type(n) is not int or n < 0:
        raise ValueError("shot index n must be an integer >= 0")
    return _require_finite("t0", t0) + n * _require_finite_positive("period", period_s)


def empty_time(*, t0: float, period_s: float, magazine: int) -> float:
    """Last shot / empty instant: t_empty = t0 + (M-1) T."""
    m = _require_magazine(magazine)
    return shot_time(m - 1, t0=t0, period_s=period_s)


def shot_count(
    t: float,
    *,
    t0: float,
    period_s: float,
    magazine: int,
) -> int:
    """N(t): 0 before t0; then min(M, 1+floor((t-t0)/T))."""
    m = _require_magazine(magazine)
    tau = _require_finite("t", t) - _require_finite("t0", t0)
    step = _require_finite_positive("period", period_s)
    if tau < 0.0:
        return 0
    fired = 1 + math.floor(tau / step)
    if fired > m:
        return m
    return fired


def remaining(
    t: float,
    *,
    t0: float,
    period_s: float,
    magazine: int,
) -> int:
    """R(t) = M - N(t)."""
    m = _require_magazine(magazine)
    return m - shot_count(t, t0=t0, period_s=period_s, magazine=m)


def firing_rate(
    t: float,
    *,
    t0: float,
    period_s: float,
    magazine: int,
    pitch: float,
    speed: float,
) -> float:
    """Constant r on the closed firing window [t0, t_empty]; 0 otherwise."""
    inst = _require_finite("t", t)
    start = _require_finite("t0", t0)
    stop = empty_time(t0=start, period_s=period_s, magazine=magazine)
    if start <= inst <= stop:
        return rate(pitch=pitch, speed=speed)
    return 0.0


def jammed(*, feed_angle: float, threshold: float) -> bool:
    """Geometric boolean: jam iff feed_angle > threshold. Not a probability."""
    angle = _require_finite("feed_angle", feed_angle)
    gate = _require_finite("threshold", threshold)
    return angle > gate


def simpson(fn: Callable[[float], float], a: float, b: float, n: int = 64) -> float:
    """Composite Simpson rule. n is raised to the next even integer if needed."""
    left = _require_finite("a", a)
    right = _require_finite("b", b)
    if type(n) is not int or n < 2:
        raise ValueError("Simpson panels must be an integer >= 2")
    panels = n if n % 2 == 0 else n + 1
    if right == left:
        return 0.0
    h = (right - left) / panels
    total = float(fn(left)) + float(fn(right))
    for i in range(1, panels):
        weight = 4.0 if i % 2 else 2.0
        total += weight * float(fn(left + i * h))
    return total * h / 3.0


def unit_row(
    *,
    speed: float = SHOWCASE_SPEED,
    pitch: float = SHOWCASE_PITCH,
    t0: float = SHOWCASE_T0,
    magazine: int = SHOWCASE_MAGAZINE,
    feed_threshold: float = SHOWCASE_FEED_THRESHOLD,
    samples: int = 64,
) -> dict[str, float]:
    """Return columns for pre-registered belt-launcher propositions."""
    if type(samples) is not int or samples < 8:
        raise ValueError("samples must be an integer >= 8")
    m = _require_magazine(magazine)
    v = _require_finite_positive("speed", speed)
    p = _require_finite_positive("pitch", pitch)
    start = _require_finite("t0", t0)
    step = period(pitch=p, speed=v)
    freq = rate(pitch=p, speed=v)
    stop = empty_time(t0=start, period_s=step, magazine=m)

    # B1: T * r = 1
    period_rate_error = abs(step * freq - 1.0)

    # B2: shot times are the arithmetic sequence t_n = t0 + n T
    shot_sequence_error = 0.0
    for n in range(m):
        tn = shot_time(n, t0=start, period_s=step)
        shot_sequence_error = max(shot_sequence_error, abs(tn - (start + n * step)))
        if n + 1 < m:
            nxt = shot_time(n + 1, t0=start, period_s=step)
            shot_sequence_error = max(shot_sequence_error, abs((nxt - tn) - step))
        counted = shot_count(tn, t0=start, period_s=step, magazine=m)
        shot_sequence_error = max(shot_sequence_error, abs(counted - (n + 1)))

    # B3: remaining + fired = magazine on a dense grid (before, during, after)
    conservation_error = 0.0
    horizon = stop + 4.0 * step
    t_begin = start - 2.0 * step
    for k in range(samples + 1):
        t = t_begin + (horizon - t_begin) * k / samples
        n_fired = shot_count(t, t0=start, period_s=step, magazine=m)
        n_left = remaining(t, t0=start, period_s=step, magazine=m)
        conservation_error = max(conservation_error, abs((n_left + n_fired) - m))
        if n_fired < 0 or n_fired > m or n_left < 0 or n_left > m:
            conservation_error = max(conservation_error, 1.0)

    # B4: finite magazine — after empty, R stays 0 and N stops increasing
    n_at_empty = shot_count(stop, t0=start, period_s=step, magazine=m)
    r_at_empty = remaining(stop, t0=start, period_s=step, magazine=m)
    empty_count_error = abs(n_at_empty - m) + abs(r_at_empty - 0)
    empty_time_error = abs(stop - (start + (m - 1) * step))
    post_empty_error = float(empty_count_error)
    for k in range(1, samples + 1):
        t = stop + (4.0 * step) * k / samples
        n_fired = shot_count(t, t0=start, period_s=step, magazine=m)
        n_left = remaining(t, t0=start, period_s=step, magazine=m)
        post_empty_error = max(
            post_empty_error,
            abs(n_fired - m),
            abs(n_left - 0.0),
            abs(n_fired - n_at_empty),
        )
    # Title claim 無限: remaining eventually 0 for finite M
    infinite_claim_error = abs(remaining(stop + step, t0=start, period_s=step, magazine=m))

    # B5: ∫ r dt on [t0, t_empty] = M-1; 1+∫ = M. Simpson matches exact (r constant).
    exact_window = freq * (stop - start)
    simpson_window = simpson(lambda _t: freq, start, stop, n=samples)
    window_integral_error = abs(exact_window - (m - 1))
    simpson_error = abs(simpson_window - exact_window)
    fencepost_error = abs((1.0 + exact_window) - m)

    # B6: jam is a geometric boolean gate, not a probability
    below = jammed(feed_angle=feed_threshold - 0.10, threshold=feed_threshold)
    at_gate = jammed(feed_angle=feed_threshold, threshold=feed_threshold)
    above = jammed(feed_angle=feed_threshold + 0.10, threshold=feed_threshold)
    again = jammed(feed_angle=feed_threshold + 0.10, threshold=feed_threshold)
    jam_gate_error = 0.0
    if below is not False or at_gate is not False or above is not True:
        jam_gate_error = 1.0
    if type(below) is not bool or type(above) is not bool:
        jam_gate_error = 1.0
    if again is not above:
        jam_gate_error = 1.0
    # A probability would live in (0,1); the gate is strictly boolean.
    if above not in (True, False):
        jam_gate_error = 1.0

    # B7: firing stops, so ∫ r_eff dt over a long horizon stays finite (= M-1).
    # r_eff is piecewise constant. Sample interiors so the jumps at t0 and
    # t_empty are not Simpson nodes.
    long_horizon = stop + 50.0 * step
    gap = 1.0e-9 * max(step, 1.0)

    def r_eff(t: float) -> float:
        return firing_rate(
            t,
            t0=start,
            period_s=step,
            magazine=m,
            pitch=p,
            speed=v,
        )

    pre_integral = simpson(r_eff, start - step, start - gap, n=max(samples, 16))
    fire_integral = simpson(r_eff, start, stop, n=max(samples, 16))
    post_integral = simpson(r_eff, stop + gap, long_horizon, n=max(samples, 16))
    long_integral = pre_integral + fire_integral + post_integral
    infinite_integral_error = abs(long_integral - exact_window)
    infinite_integral_error = max(infinite_integral_error, abs(fire_integral - exact_window))
    infinite_integral_error = max(infinite_integral_error, abs(pre_integral))
    infinite_integral_error = max(infinite_integral_error, abs(post_integral))
    if not math.isfinite(long_integral):
        infinite_integral_error = 1.0
    post_rate = r_eff(stop + 0.5 * step)
    pre_rate = r_eff(start - 0.5 * step)
    infinite_integral_error = max(infinite_integral_error, abs(post_rate), abs(pre_rate))

    return {
        "period_rate_error": period_rate_error,
        "shot_sequence_error": shot_sequence_error,
        "conservation_error": conservation_error,
        "empty_time_error": empty_time_error,
        "post_empty_error": post_empty_error,
        "infinite_claim_error": infinite_claim_error,
        "window_integral_error": window_integral_error,
        "simpson_error": simpson_error,
        "fencepost_error": fencepost_error,
        "jam_gate_error": jam_gate_error,
        "infinite_integral_error": infinite_integral_error,
    }


CHECKS = (
    ("B1", "period_rate_error", 1e-12, "<"),
    ("B2", "shot_sequence_error", 1e-12, "<"),
    ("B3", "conservation_error", 1e-12, "<"),
    ("B4a", "empty_time_error", 1e-12, "<"),
    ("B4b", "post_empty_error", 1e-12, "<"),
    ("B4c", "infinite_claim_error", 1e-12, "<"),
    ("B5a", "window_integral_error", 1e-12, "<"),
    ("B5b", "simpson_error", 1e-12, "<"),
    ("B5c", "fencepost_error", 1e-12, "<"),
    ("B6", "jam_gate_error", 1e-12, "<"),
    ("B7", "infinite_integral_error", 1e-9, "<"),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS belt_launcher_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "belt_launcher_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.belt_launcher_reference as ref  # noqa: WPS433 — sibling provider
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS belt_launcher_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Cross-check local identities against SSIS belt_launcher_reference."""
    errors: dict[str, float] = {}
    v = SHOWCASE_SPEED
    p = SHOWCASE_PITCH
    t0 = SHOWCASE_T0
    m = SHOWCASE_MAGAZINE
    local_t = period(pitch=p, speed=v)
    local_r = rate(pitch=p, speed=v)
    local_empty = empty_time(t0=t0, period_s=local_t, magazine=m)

    if callable(getattr(ref, "shot_period_s", None)):
        try:
            ssis_t = float(ref.shot_period_s(v, pitch_m=p))
            errors["ssis_period_error"] = abs(ssis_t - local_t)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_period_error"] = float("nan")
            print(f"warn SSIS shot_period_s: {exc}", file=sys.stderr)

    if callable(getattr(ref, "rate_of_fire_hz", None)):
        try:
            ssis_r = float(ref.rate_of_fire_hz(v, pitch_m=p))
            errors["ssis_rate_error"] = abs(ssis_r - local_r)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_rate_error"] = float("nan")
            print(f"warn SSIS rate_of_fire_hz: {exc}", file=sys.stderr)

    if callable(getattr(ref, "shot_period_s", None)) and callable(
        getattr(ref, "rate_of_fire_hz", None)
    ):
        try:
            ssis_t = float(ref.shot_period_s(v, pitch_m=p))
            ssis_r = float(ref.rate_of_fire_hz(v, pitch_m=p))
            errors["ssis_period_rate_error"] = abs(ssis_t * ssis_r - 1.0)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_period_rate_error"] = float("nan")
            print(f"warn SSIS T*r: {exc}", file=sys.stderr)

    if callable(getattr(ref, "empty_time_s", None)):
        try:
            ssis_empty = float(ref.empty_time_s(m, local_t, t0))
            errors["ssis_empty_time_error"] = abs(ssis_empty - local_empty)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_empty_time_error"] = float("nan")
            print(f"warn SSIS empty_time_s: {exc}", file=sys.stderr)

    if callable(getattr(ref, "shot_time_s", None)):
        try:
            seq_err = 0.0
            for n in range(m):
                ssis_tn = float(ref.shot_time_s(n, t0_s=t0, period_s=local_t))
                seq_err = max(
                    seq_err,
                    abs(ssis_tn - shot_time(n, t0=t0, period_s=local_t)),
                )
            errors["ssis_shot_time_error"] = seq_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_shot_time_error"] = float("nan")
            print(f"warn SSIS shot_time_s: {exc}", file=sys.stderr)

    if callable(getattr(ref, "remaining_loaded", None)):
        try:
            cons_err = 0.0
            for n_fired in range(m + 1):
                left = int(ref.remaining_loaded(n_fired, m))
                cons_err = max(cons_err, abs((left + n_fired) - m))
            errors["ssis_remaining_error"] = cons_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_remaining_error"] = float("nan")
            print(f"warn SSIS remaining_loaded: {exc}", file=sys.stderr)

    if callable(getattr(ref, "feed_jam", None)):
        try:
            gate = 25.0
            below = bool(ref.feed_jam(feed_angle_deg=gate, max_feed_angle_deg=gate))
            above = bool(ref.feed_jam(feed_angle_deg=gate + 5.0, max_feed_angle_deg=gate))
            local_below = jammed(feed_angle=gate, threshold=gate)
            local_above = jammed(feed_angle=gate + 5.0, threshold=gate)
            jam_err = 0.0
            if below is not False or local_below is not False:
                jam_err = 1.0
            if above is not True or local_above is not True:
                jam_err = 1.0
            errors["ssis_jam_gate_error"] = jam_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_jam_gate_error"] = float("nan")
            print(f"warn SSIS feed_jam: {exc}", file=sys.stderr)

    if callable(getattr(ref, "belt_cycle_state", None)) and callable(
        getattr(ref, "belt_speed_mps", None)
    ):
        try:
            radius = float(getattr(ref, "DEFAULT_SPROCKET_RADIUS_M", 0.016))
            omega = v / radius
            t_mid = t0 + 3.5 * local_t
            state = ref.belt_cycle_state(
                t_mid,
                omega_rad_s=omega,
                magazine=m,
                pitch_m=p,
                sprocket_radius_m=radius,
                t0_s=t0,
            )
            local_n = shot_count(t_mid, t0=t0, period_s=local_t, magazine=m)
            local_left = remaining(t_mid, t0=t0, period_s=local_t, magazine=m)
            cycle_err = abs(int(state["shots_fired"]) - local_n)
            cycle_err = max(cycle_err, abs(int(state["remaining"]) - local_left))
            after = ref.belt_cycle_state(
                local_empty + local_t,
                omega_rad_s=omega,
                magazine=m,
                pitch_m=p,
                sprocket_radius_m=radius,
                t0_s=t0,
            )
            cycle_err = max(cycle_err, abs(int(after["shots_fired"]) - m))
            cycle_err = max(cycle_err, abs(int(after["remaining"]) - 0))
            errors["ssis_cycle_state_error"] = float(cycle_err)
        except Exception as exc:  # noqa: BLE001
            errors["ssis_cycle_state_error"] = float("nan")
            print(f"warn SSIS belt_cycle_state: {exc}", file=sys.stderr)

    return errors


SSIS_CHECKS = (
    ("BX1", "ssis_period_error", 1e-12, "<"),
    ("BX2", "ssis_rate_error", 1e-12, "<"),
    ("BX3", "ssis_period_rate_error", 1e-12, "<"),
    ("BX4", "ssis_empty_time_error", 1e-12, "<"),
    ("BX5", "ssis_shot_time_error", 1e-12, "<"),
    ("BX6", "ssis_remaining_error", 1e-12, "<"),
    ("BX7", "ssis_jam_gate_error", 1e-12, "<"),
    ("BX8", "ssis_cycle_state_error", 1e-12, "<"),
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
            "SciSeqInfSuites root with ssislib/belt_launcher_reference.py "
            f"(optional; preferred SHA {SSIS_BELT_LAUNCHER_SHA[:8]})"
        ),
    )
    parser.add_argument("--speed", type=float, default=SHOWCASE_SPEED)
    parser.add_argument("--pitch", type=float, default=SHOWCASE_PITCH)
    parser.add_argument("--magazine", type=int, default=SHOWCASE_MAGAZINE)
    parser.add_argument("--samples", type=int, default=64)
    args = parser.parse_args(argv)

    row = unit_row(
        speed=args.speed,
        pitch=args.pitch,
        magazine=args.magazine,
        samples=args.samples,
    )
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
                print("skip/partial SSIS: belt_launcher_reference has no comparable names")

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
