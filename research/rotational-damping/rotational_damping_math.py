#!/usr/bin/env python3
"""Judge rigid-rotor linear-drag identities (stdlib calculus).

Source note: the request came from a discussion of golden rotation,
not from a measured experiment.

Registers the calculus of a rigid rotor with linear drag torque:

I dω/dt = -b ω
ω(t) = ω0 exp(-(b/I) t)
E(t) = (1/2) I ω(t)^2 = E0 exp(-2 (b/I) t)

If b = 0, ω and E stay constant. If b > 0, both decay.
The golden-spiral shape does not appear in this ODE. Self-similarity
does not set b = 0.

Does not duplicate research/kirchhoff-linear K4, which owns the RC
charging identity V(t) = V∞(1-exp(-t/τ)), or research/calculus-topics
generic derivative checks. Closed forms live in SciSeqInfSuites
rigid_rotor_linear_drag_reference at merge 150f9a99; optional --ssis
compares those values. Aoi still owns the registered propositions and
the stdlib --check. No animation. No FFSS.
"""

from __future__ import annotations

import argparse, math, runpy, sys
from pathlib import Path
from typing import Any


FD_STEP = 1.0e-6
SAMPLES = (
    # I, b, omega0, t
    (2.0, 0.5, 3.0, 0.0),
    (2.0, 0.5, 3.0, 0.4),
    (1.5, 0.2, -2.5, 1.1),
    (0.8, 1.2, 4.0, 2.0),
    (3.0, 0.0, 1.7, 5.0),
)

# Optional --ssis pin: SciSeqInfSuites PR #320 merge on main.
SSIS_ROTOR_SHA = "150f9a99b869350e08ce93e37301a242d812e8d4"


def _finite_real(value: float, name: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _positive_inertia(inertia: float) -> float:
    value = _finite_real(inertia, "I")
    if value <= 0.0:
        raise ValueError("I must be positive")
    return value


def decay_rate(b: float, inertia: float) -> float:
    """b / I."""
    return _finite_real(b, "b") / _positive_inertia(inertia)


def omega(t: float, *, omega0: float, b: float, inertia: float) -> float:
    """ω(t) = ω0 exp(-(b/I) t)."""
    time = _finite_real(t, "t")
    initial = _finite_real(omega0, "omega0")
    return initial * math.exp(-decay_rate(b, inertia) * time)


def kinetic_energy(t: float, *, omega0: float, b: float, inertia: float) -> float:
    """E(t) = (1/2) I ω(t)^2."""
    moment = _positive_inertia(inertia)
    speed = omega(t, omega0=omega0, b=b, inertia=moment)
    return 0.5 * moment * speed * speed


def omega_dot_closed(t: float, *, omega0: float, b: float, inertia: float) -> float:
    """dω/dt = -(b/I) ω(t)."""
    return -decay_rate(b, inertia) * omega(t, omega0=omega0, b=b, inertia=inertia)


def kirchhoff_k4_ode_error() -> float:
    """Reuse research/kirchhoff-linear K4; do not duplicate the RC identity."""
    path = Path(__file__).resolve().parents[1] / "kirchhoff-linear" / "kirchhoff_math.py"
    loaded = runpy.run_path(str(path))
    return float(loaded["unit_row"]()["rc_ode_error"])


def golden_self_similarity_error() -> float:
    """Reuse research/golden-spiral GS4. Self-similarity is independent of b."""
    path = Path(__file__).resolve().parents[1] / "golden-spiral" / "golden_spiral_math.py"
    loaded = runpy.run_path(str(path))
    return float(loaded["unit_row"]()["similarity_error"])


def unit_row() -> dict[str, float]:
    # RD1: I dω/dt = -b ω.
    ode_error = 0.0
    for inertia, b, omega0, time in SAMPLES:
        speed = omega(time, omega0=omega0, b=b, inertia=inertia)
        plus = omega(time + FD_STEP, omega0=omega0, b=b, inertia=inertia)
        minus = omega(time - FD_STEP, omega0=omega0, b=b, inertia=inertia)
        derivative = (plus - minus) / (2.0 * FD_STEP)
        ode_error = max(ode_error, abs(inertia * derivative + b * speed))
        ode_error = max(
            ode_error,
            abs(derivative - omega_dot_closed(time, omega0=omega0, b=b, inertia=inertia)),
        )

    # RD2: ω(t) = ω0 exp(-(b/I) t), with ω(0) = ω0.
    omega_error = 0.0
    for inertia, b, omega0, time in SAMPLES:
        closed = omega0 * math.exp(-(b / inertia) * time)
        omega_error = max(
            omega_error,
            abs(omega(time, omega0=omega0, b=b, inertia=inertia) - closed),
        )
        omega_error = max(
            omega_error,
            abs(omega(0.0, omega0=omega0, b=b, inertia=inertia) - omega0),
        )

    # RD3: E(t) = (1/2) I ω(t)^2 = E0 exp(-2 (b/I) t).
    energy_error = 0.0
    for inertia, b, omega0, time in SAMPLES:
        energy = kinetic_energy(time, omega0=omega0, b=b, inertia=inertia)
        speed = omega(time, omega0=omega0, b=b, inertia=inertia)
        energy0 = 0.5 * inertia * omega0 * omega0
        closed = energy0 * math.exp(-2.0 * (b / inertia) * time)
        energy_error = max(energy_error, abs(energy - 0.5 * inertia * speed * speed))
        energy_error = max(energy_error, abs(energy - closed))
        plus = kinetic_energy(time + FD_STEP, omega0=omega0, b=b, inertia=inertia)
        minus = kinetic_energy(time - FD_STEP, omega0=omega0, b=b, inertia=inertia)
        energy_dot = (plus - minus) / (2.0 * FD_STEP)
        # E' = I ω ω' = -b ω^2 = -2 (b/I) E.
        energy_error = max(energy_error, abs(energy_dot + b * speed * speed))
        energy_error = max(energy_error, abs(energy_dot + 2.0 * (b / inertia) * energy))

    # RD4: if b = 0, ω and E stay constant.
    zero_error = 0.0
    for inertia, _b, omega0, _time in SAMPLES:
        energy0 = 0.5 * inertia * omega0 * omega0
        for time in (0.0, 0.7, 3.0, 12.0):
            zero_error = max(
                zero_error,
                abs(omega(time, omega0=omega0, b=0.0, inertia=inertia) - omega0),
            )
            zero_error = max(
                zero_error,
                abs(kinetic_energy(time, omega0=omega0, b=0.0, inertia=inertia) - energy0),
            )

    # RD5: b > 0 implies both decay, for ω0 ≠ 0 and t > 0.
    decay_error = 0.0
    for inertia, b, omega0, _time in SAMPLES:
        if b <= 0.0 or omega0 == 0.0:
            continue
        previous_speed = abs(omega0)
        previous_energy = 0.5 * inertia * omega0 * omega0
        for time in (0.25, 0.8, 1.6, 3.2):
            speed = abs(omega(time, omega0=omega0, b=b, inertia=inertia))
            energy = kinetic_energy(time, omega0=omega0, b=b, inertia=inertia)
            if not (speed < previous_speed and energy < previous_energy):
                decay_error = max(decay_error, 1.0)
            previous_speed = speed
            previous_energy = energy
        # Remaining fraction is exp(-(b/I)t) < 1.
        fraction = abs(omega(1.0, omega0=omega0, b=b, inertia=inertia) / omega0)
        if not (0.0 < fraction < 1.0):
            decay_error = max(decay_error, 1.0)

    # RD6: the golden-spiral shape does not appear in this ODE.
    # Self-similarity does not set b = 0. K4 remains the RC identity.
    shape_error = 0.0
    gs4 = golden_self_similarity_error()
    k4 = kirchhoff_k4_ode_error()
    if not (math.isfinite(gs4) and gs4 < 1e-12):
        shape_error = max(shape_error, 1.0)
    if not (math.isfinite(k4) and k4 < 1e-6):
        shape_error = max(shape_error, 1.0)
    # Positive drag still decays while the spiral identity holds.
    inertia, b, omega0 = 2.0, 0.5, 3.0
    later = abs(omega(1.5, omega0=omega0, b=b, inertia=inertia))
    if not (later < abs(omega0)):
        shape_error = max(shape_error, 1.0)
    # ω(t) is a real exponential in t. It is not a polar radius r(θ)
    # that grows by φ each quarter turn: the rotor solution has no φ,
    # and a damped |ω| falls rather than multiplying by φ > 1.
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    ratio = abs(omega(0.4, omega0=omega0, b=b, inertia=inertia) / omega0)
    shape_error = max(shape_error, 0.0 if abs(ratio - phi) > 0.1 else 1.0)
    # The ODE residual is independent of the golden growth k.
    golden_k = 2.0 * math.log(phi) / math.pi
    speed = omega(0.4, omega0=omega0, b=b, inertia=inertia)
    plus = omega(0.4 + FD_STEP, omega0=omega0, b=b, inertia=inertia)
    minus = omega(0.4 - FD_STEP, omega0=omega0, b=b, inertia=inertia)
    derivative = (plus - minus) / (2.0 * FD_STEP)
    shape_error = max(shape_error, abs(inertia * derivative + b * speed))
    # Inserting the spiral growth k into the drag coefficient would
    # change the ODE; the registered b is not that k, and GS4 does not
    # force b = 0.
    fake_b = golden_k
    fake_speed = omega(0.4, omega0=omega0, b=fake_b, inertia=inertia)
    if abs(fake_speed - speed) < 1e-6:
        shape_error = max(shape_error, 1.0)
    if abs(omega(1.0, omega0=omega0, b=0.0, inertia=inertia) - omega0) > 1e-15:
        shape_error = max(shape_error, 1.0)

    return {
        "ode_error": ode_error,
        "omega_error": omega_error,
        "energy_error": energy_error,
        "zero_error": zero_error,
        "decay_error": decay_error,
        "shape_error": shape_error,
    }


CHECKS = (
    ("RD1", "ode_error", 5e-8),
    ("RD2", "omega_error", 1e-15),
    ("RD3", "energy_error", 5e-8),
    ("RD4", "zero_error", 1e-15),
    ("RD5", "decay_error", 1e-12),
    ("RD6", "shape_error", 5e-8),
)

SSIS_CHECKS = (
    ("RDX1", "ssis_omega_error", 1e-12),
    ("RDX2", "ssis_energy_error", 1e-12),
    ("RDX3", "ssis_vacuum_error", 1e-15),
    ("RDX4", "ssis_decay_error", 1e-15),
    ("RDX5", "ssis_shape_error", 1e-15),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS rigid_rotor_linear_drag_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "rigid_rotor_linear_drag_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.rigid_rotor_linear_drag_reference as ref  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS rigid_rotor_linear_drag_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Compare Aoi rotor-drag identities with SSIS closed forms.

    Aoi keeps the registered propositions. This only checks that the sibling
    values agree. It does not replace the stdlib --check.
    """
    errors: dict[str, float] = {}
    state_fn = getattr(ref, "rigid_rotor_linear_drag_state", None)
    vacuum_fn = getattr(ref, "rigid_rotor_vacuum_limit", None)
    facts_fn = getattr(ref, "rigid_rotor_linear_drag_facts", None)

    if callable(state_fn):
        try:
            omega_err = 0.0
            energy_err = 0.0
            decay_err = 0.0
            for inertia, b, omega0, time in SAMPLES:
                if time < 0.0 or b < 0.0:
                    continue
                state = state_fn(
                    time,
                    inertia_kg_m2=inertia,
                    drag_b=b,
                    omega0_rad_s=omega0,
                )
                local_omega = omega(time, omega0=omega0, b=b, inertia=inertia)
                local_energy = kinetic_energy(time, omega0=omega0, b=b, inertia=inertia)
                omega_err = max(omega_err, abs(float(state["omega_rad_s"]) - local_omega))
                energy_err = max(energy_err, abs(float(state["kinetic_energy_j"]) - local_energy))
                if b > 0.0 and time > 0.0:
                    if not state.get("decays"):
                        decay_err = max(decay_err, 1.0)
                    if abs(float(state["omega_rad_s"])) >= abs(omega0):
                        decay_err = max(decay_err, 1.0)
                if state.get("golden_ratio_in_drag_law") or state.get("golden_spin_conserves_energy"):
                    decay_err = max(decay_err, 1.0)
            errors["ssis_omega_error"] = omega_err
            errors["ssis_energy_error"] = energy_err
            errors["ssis_decay_error"] = decay_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_omega_error"] = float("nan")
            errors["ssis_energy_error"] = float("nan")
            errors["ssis_decay_error"] = float("nan")
            print(f"warn SSIS rigid-rotor linear drag: {exc}", file=sys.stderr)

    if callable(vacuum_fn) or callable(state_fn):
        try:
            vacuum_err = 0.0
            for inertia, _b, omega0, time in SAMPLES:
                if time < 0.0:
                    continue
                if callable(vacuum_fn):
                    vacuum = vacuum_fn(time, inertia_kg_m2=inertia, omega0_rad_s=omega0)
                else:
                    vacuum = state_fn(
                        time,
                        inertia_kg_m2=inertia,
                        drag_b=0.0,
                        omega0_rad_s=omega0,
                    )
                vacuum_err = max(vacuum_err, abs(float(vacuum["omega_rad_s"]) - omega0))
                energy0 = 0.5 * inertia * omega0 * omega0
                vacuum_err = max(vacuum_err, abs(float(vacuum["kinetic_energy_j"]) - energy0))
                if not vacuum.get("vacuum_limit"):
                    vacuum_err = max(vacuum_err, 1.0)
            errors["ssis_vacuum_error"] = vacuum_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_vacuum_error"] = float("nan")
            print(f"warn SSIS rigid-rotor vacuum limit: {exc}", file=sys.stderr)

    if callable(facts_fn):
        try:
            facts = facts_fn()
            shape_err = 0.0
            if facts.get("golden_ratio_in_drag_law") or facts.get("golden_spin_conserves_energy"):
                shape_err = 1.0
            if facts.get("is_geometry") or facts.get("animation"):
                shape_err = 1.0
            if not facts.get("is_dissipation_law"):
                shape_err = 1.0
            errors["ssis_shape_error"] = shape_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_shape_error"] = float("nan")
            print(f"warn SSIS rigid-rotor facts: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/rigid_rotor_linear_drag_reference.py "
            f"(optional; preferred SHA {SSIS_ROTOR_SHA[:8]}, PR #320 merge)"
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
                print("skip/partial SSIS: rigid_rotor_linear_drag_reference has no comparable names")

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
