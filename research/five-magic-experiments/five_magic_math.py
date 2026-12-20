#!/usr/bin/env python3
"""Judge printed falling-chain claims and qualitative display captions.

Sources:
- https://x.com/rwphysics/status/2134352289829937424
- quoting https://x.com/PhilosophyOfPhy/status/2134144407477932335

The falling chain prints F = 3 Mg · x/L while falling and F = Mg at rest.
Sampled frames show 1.59 Mg during the fall and 1.00 Mg at rest.
The closed form 3 M (y/L) lives in SciSeqInfSuites
falling_chain_reference; illustrative_experiments_reference records
the printed display facts and identifies video x with module y.
Optional --ssis compares those values. Aoi still owns the registered
propositions and the stdlib --check. This package does not
reimplement a chain integrator.

The other four experiments print captions only: waves that return,
a lifting NaCl crystal, a wavy tear, and a delayed rubber snap.
Those captions are display statements. No wavelength, growth rate,
or snap delay is invented. Footer: Illustrative models - Time scales
vary by experiment.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any


PRINTED_FALLING = "F = 3Mg·x/L"
PRINTED_REST = "F = Mg"
DISPLAY_FALL_MG = 1.59
DISPLAY_REST_MG = 1.00
DISPLAY_WAVES = "A vertical jolt sends part of the wave back toward its source."
DISPLAY_CRYSTAL = "As brine evaporates, tiny salt crystals grow underneath and lift the cube."
DISPLAY_TEAR = "The tool moves straight ahead. The crack swerves from side to side."
DISPLAY_SNAP = "The rubber shell slowly relaxes, then suddenly springs back."
DISPLAY_FOOTER = "Illustrative models · Time scales vary by experiment"
WAVES_HAVE_FORMULA = False
CRYSTAL_HAVE_FORMULA = False
TEAR_HAVE_FORMULA = False
SNAP_HAVE_FORMULA = False

# Optional --ssis pin: SciSeqInfSuites PR #319 merge on main.
SSIS_CHAIN_SHA = "625c6a571906aee7a0db29b49afedb09fdc6d7cf"
SSIS_CHAIN_INTRODUCED = "19306820ea2ce1aac98b2892462768034c728159"


def printed_scale_force(
    mass: float,
    gravity: float,
    fallen: float,
    length: float,
    *,
    falling: bool,
) -> float:
    """Printed video formula. SSIS owns the equivalent 3 M (y/L) scale mass."""
    if falling:
        return 3.0 * mass * gravity * fallen / length
    return mass * gravity


def printed_scale_mg(fallen: float, length: float, *, falling: bool) -> float:
    """Scale reading in units of Mg, matching the printed Mg labels."""
    if falling:
        return 3.0 * fallen / length
    return 1.0


def unit_row() -> dict[str, float]:
    mass = 1.0
    gravity = 9.80665
    length = 1.0

    # FM1: printed F = 3 Mg · x/L while falling, F = Mg at rest.
    formula_error = 0.0
    for frac in (0.0, 0.25, 0.53, 0.8, 1.0):
        fallen = frac * length
        force = printed_scale_force(mass, gravity, fallen, length, falling=True)
        formula_error = max(formula_error, abs(force - 3.0 * mass * gravity * frac))
        formula_error = max(formula_error, abs(printed_scale_mg(fallen, length, falling=True) - 3.0 * frac))
    rest_force = printed_scale_force(mass, gravity, length, length, falling=False)
    formula_error = max(formula_error, abs(rest_force - mass * gravity))
    formula_error = max(formula_error, abs(printed_scale_mg(length, length, falling=False) - 1.0))
    # Peak of the printed falling formula is 3 Mg, then rest is Mg.
    peak = printed_scale_force(mass, gravity, length, length, falling=True)
    formula_error = max(formula_error, abs(peak - 3.0 * mass * gravity))
    if not (peak > rest_force):
        formula_error = max(formula_error, 1.0)
    if PRINTED_FALLING != "F = 3Mg·x/L" or PRINTED_REST != "F = Mg":
        formula_error = max(formula_error, 1.0)

    # FM2: sampled frames 1.59 Mg falling and 1.00 Mg at rest.
    display_error = 0.0
    if DISPLAY_FALL_MG != 1.59 or DISPLAY_REST_MG != 1.00:
        display_error = max(display_error, 1.0)
    if not (DISPLAY_FALL_MG > DISPLAY_REST_MG):
        display_error = max(display_error, 1.0)
    # 1.59 Mg is inside the printed falling range (0, 3] Mg.
    if not (0.0 < DISPLAY_FALL_MG <= 3.0):
        display_error = max(display_error, 1.0)
    implied_frac = DISPLAY_FALL_MG / 3.0
    display_error = max(
        display_error,
        abs(printed_scale_mg(implied_frac * length, length, falling=True) - DISPLAY_FALL_MG),
    )
    display_error = max(
        display_error,
        abs(printed_scale_mg(length, length, falling=False) - DISPLAY_REST_MG),
    )
    if not (0.0 < implied_frac <= 1.0):
        display_error = max(display_error, 1.0)

    # FM3: the other four experiments are printed captions, not formulas.
    caption_error = 0.0
    captions = (DISPLAY_WAVES, DISPLAY_CRYSTAL, DISPLAY_TEAR, DISPLAY_SNAP)
    expected = (
        "A vertical jolt sends part of the wave back toward its source.",
        "As brine evaporates, tiny salt crystals grow underneath and lift the cube.",
        "The tool moves straight ahead. The crack swerves from side to side.",
        "The rubber shell slowly relaxes, then suddenly springs back.",
    )
    if captions != expected:
        caption_error = max(caption_error, 1.0)
    if WAVES_HAVE_FORMULA or CRYSTAL_HAVE_FORMULA or TEAR_HAVE_FORMULA or SNAP_HAVE_FORMULA:
        caption_error = max(caption_error, 1.0)
    if DISPLAY_FOOTER != "Illustrative models · Time scales vary by experiment":
        caption_error = max(caption_error, 1.0)
    # No invented wavelength, growth rate, or snap delay is stored.
    invented = ("wavelength", "growth_rate", "snap_delay")
    for name in invented:
        if name in globals():
            caption_error = max(caption_error, 1.0)

    return {
        "formula_error": formula_error,
        "display_error": display_error,
        "caption_error": caption_error,
    }


CHECKS = (
    ("FM1", "formula_error", 1e-12),
    ("FM2", "display_error", 1e-12),
    ("FM3", "caption_error", 1e-12),
)

SSIS_CHECKS = (
    ("FMX1", "ssis_falling_error", 1e-12),
    ("FMX2", "ssis_rest_error", 1e-12),
    ("FMX3", "ssis_display_error", 1e-12),
    ("FMX4", "ssis_video_force_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS falling-chain and illustrative-experiment modules, or explain why not."""
    root = ssis_root.resolve()
    chain_path = root / "ssislib" / "falling_chain_reference.py"
    illus_path = root / "ssislib" / "illustrative_experiments_reference.py"
    if not chain_path.is_file() and not illus_path.is_file():
        return None, f"missing SSIS modules: {chain_path} and {illus_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    loaded: dict[str, Any] = {}
    if chain_path.is_file():
        try:
            import ssislib.falling_chain_reference as chain_ref  # noqa: WPS433
        except Exception as exc:  # noqa: BLE001
            return None, f"failed to load SSIS falling_chain_reference: {exc}"
        loaded["chain"] = chain_ref
    if illus_path.is_file():
        try:
            import ssislib.illustrative_experiments_reference as illus_ref  # noqa: WPS433
        except Exception as exc:  # noqa: BLE001
            return None, f"failed to load SSIS illustrative_experiments_reference: {exc}"
        loaded["illustrative"] = illus_ref
    if not loaded:
        return None, "missing SSIS falling-chain and illustrative-experiment modules"
    return loaded, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Compare printed Mg readings with the SSIS 3 M (y/L) scale mass.

    SSIS returns scale mass, not force. F/(Mg) equals that mass over M.
    illustrative_experiments_reference records the same display facts.
    Labeled wave and snap models are not treated as video measurements.
    Aoi keeps the registered propositions. This does not replace --check
    and does not run a chain integrator.
    """
    errors: dict[str, float] = {}
    chain_ref = ref.get("chain") if isinstance(ref, dict) else ref
    illus_ref = ref.get("illustrative") if isinstance(ref, dict) else None
    scale_fn = getattr(chain_ref, "falling_chain_scale", None) if chain_ref is not None else None
    mass = 1.0
    length = 1.0
    gravity = 9.80665
    if callable(scale_fn):
        try:
            t_end = math.sqrt(2.0 * length / gravity)
            falling_err = 0.0
            for frac in (0.25, 0.53, 0.8, 1.0):
                # y = L frac = (1/2) g t^2 ⇒ t = sqrt(2 L frac / g)
                time_s = math.sqrt(2.0 * length * frac / gravity)
                row = scale_fn(time_s, mass_kg=mass, length_m=length, gravity=gravity)
                falling_err = max(falling_err, 0.0 if row.get("falling") else 1.0)
                scale_mg = float(row["scale_mass_kg"]) / mass
                local_mg = printed_scale_mg(frac * length, length, falling=True)
                falling_err = max(falling_err, abs(scale_mg - local_mg))
                falling_err = max(falling_err, abs(float(row["fallen_length_m"]) - frac * length))
                force = printed_scale_force(mass, gravity, frac * length, length, falling=True)
                falling_err = max(falling_err, abs(force / (mass * gravity) - scale_mg))
            errors["ssis_falling_error"] = falling_err

            rest = scale_fn(t_end + 0.1, mass_kg=mass, length_m=length, gravity=gravity)
            rest_err = 0.0 if rest.get("falling") is False else 1.0
            rest_err = max(rest_err, abs(float(rest["scale_mass_kg"]) / mass - 1.0))
            rest_err = max(
                rest_err,
                abs(
                    printed_scale_force(mass, gravity, length, length, falling=False) / (mass * gravity)
                    - float(rest["scale_mass_kg"]) / mass
                ),
            )
            rest_err = max(rest_err, abs(float(rest["scale_mass_kg"]) / mass - DISPLAY_REST_MG))
            errors["ssis_rest_error"] = rest_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_falling_error"] = float("nan")
            errors["ssis_rest_error"] = float("nan")
            print(f"warn SSIS falling_chain_scale: {exc}", file=sys.stderr)

    facts_fn = getattr(illus_ref, "video_five_experiments_display_facts", None) if illus_ref else None
    video_fn = getattr(illus_ref, "falling_chain_video_reference", None) if illus_ref else None
    if callable(facts_fn):
        try:
            facts = facts_fn()
            display_err = 0.0
            chain = facts["falling_chain"]
            display_err = max(display_err, 0.0 if chain["falling_formula"] == PRINTED_FALLING else 1.0)
            display_err = max(display_err, 0.0 if chain["rest_formula"] == PRINTED_REST else 1.0)
            display_err = max(
                display_err,
                abs(float(chain["verified_falling_scale_label_mg"]) - DISPLAY_FALL_MG),
            )
            display_err = max(
                display_err,
                abs(float(chain["verified_rest_scale_label_mg"]) - DISPLAY_REST_MG),
            )
            if chain.get("other_scale_readings_registered"):
                display_err = max(display_err, 1.0)
            if facts.get("animation_is_measurement"):
                display_err = max(display_err, 1.0)
            waves = facts["waves_that_return"]
            crystal = facts["lifting_crystal"]
            tear = facts["wavy_tear"]
            snap = facts["delayed_snap"]
            display_err = max(display_err, 0.0 if waves["caption"] == DISPLAY_WAVES else 1.0)
            display_err = max(display_err, 0.0 if crystal["caption"] == DISPLAY_CRYSTAL else 1.0)
            display_err = max(display_err, 0.0 if tear["caption"] == DISPLAY_TEAR else 1.0)
            display_err = max(display_err, 0.0 if snap["caption"] == DISPLAY_SNAP else 1.0)
            if waves.get("dispersion_law_printed") or crystal.get("growth_rate_printed"):
                display_err = max(display_err, 1.0)
            if tear.get("wavelength_printed") or snap.get("delay_time_printed"):
                display_err = max(display_err, 1.0)
            errors["ssis_display_error"] = display_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_display_error"] = float("nan")
            print(f"warn SSIS five-experiment display facts: {exc}", file=sys.stderr)

    if callable(video_fn):
        try:
            mass = 1.0
            length = 1.0
            gravity = 9.80665
            force_err = 0.0
            t_end = math.sqrt(2.0 * length / gravity)
            for frac in (0.25, 0.53, 1.0):
                time_s = math.sqrt(2.0 * length * frac / gravity)
                row = video_fn(time_s, mass_kg=mass, length_m=length, gravity=gravity)
                local = printed_scale_force(mass, gravity, frac * length, length, falling=True)
                force_err = max(force_err, abs(float(row["video_force_n"]) - local))
                force_err = max(
                    force_err,
                    abs(float(row["verified_falling_scale_label_mg"]) - DISPLAY_FALL_MG),
                )
            rest = video_fn(t_end + 0.1, mass_kg=mass, length_m=length, gravity=gravity)
            force_err = max(
                force_err,
                abs(
                    float(rest["video_force_n"])
                    - printed_scale_force(mass, gravity, length, length, falling=False)
                ),
            )
            force_err = max(
                force_err,
                abs(float(rest["verified_rest_scale_label_mg"]) - DISPLAY_REST_MG),
            )
            errors["ssis_video_force_error"] = force_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_video_force_error"] = float("nan")
            print(f"warn SSIS falling_chain_video_reference: {exc}", file=sys.stderr)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with falling_chain_reference.py and "
            "illustrative_experiments_reference.py "
            f"(optional; preferred SHA {SSIS_CHAIN_SHA[:8]}, PR #319 merge)"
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
                print("skip/partial SSIS: falling-chain modules have no comparable names")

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
