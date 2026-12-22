#!/usr/bin/env python3
"""Judge identities from seven explainers (stdlib; SSIS holds the closed forms).

Checks flux multiples, robot-poster arithmetic, Schwarzschild thresholds,
the probability poster, vision-poster sums, the synapse step order, and
the mechanism counts. Optional --ssis compares the new closed forms.
No animation and no learned model.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path
from typing import Any


def robot_row() -> dict[str, float]:
    theta2 = 2.0 * math.degrees(math.acos(1.9556 / 2.0))
    height = 10.0 / (1.0 / math.tan(math.radians(30.28)) + 1.0 / math.tan(math.radians(14.71)))
    fused = 0.8 * 2.47 + 0.2 * 4.44
    quintic = 10 * 0.5 ** 3 - 15 * 0.5 ** 4 + 6 * 0.5 ** 5
    return {
        "ik_error": abs(round(theta2, 1) - 24.2),
        "height_error": abs(round(height, 2) - 1.81),
        "fusion_error": abs(round(fused, 2) - 2.86),
        "quintic_error": abs(quintic - 0.5),
    }


def probability_row() -> dict[str, float]:
    pmf = (0.1, 0.2, 0.3, 0.2, 0.2)
    joint = ((0.1, 0.2), (0.2, 0.5))
    expectation = sum(index * mass for index, mass in enumerate(pmf))
    px0 = sum(joint[0])
    py1 = joint[0][1] + joint[1][1]
    return {
        "pmf_error": abs(sum(pmf) - 1.0) + abs(expectation - 2.2),
        "joint_error": abs(sum(sum(row) for row in joint) - 1.0) + abs(px0 - 0.3) + abs(py1 - 0.7),
    }


def vision_row() -> dict[str, float]:
    softmax = 0.61 + 0.05 + 0.23 + 0.11
    attention = 0.02 + 0.04 + 0.03 + 0.55 + 0.12 + 0.02 + 0.15 + 0.04
    return {
        "softmax_error": abs(softmax - 1.0),
        "attention_label_error": 0.0 if abs(attention - 0.97) < 1e-12 and attention != 1.0 else 1.0,
        "patch_error": abs(14 * 14 - 196),
    }


def unit_rows() -> dict[str, float]:
    rows = {}
    rows.update(robot_row())
    rows.update(probability_row())
    rows.update(vision_row())
    rows["flux_error"] = 0.0 if 11 * 1 == 11 else 1.0
    rows["ray_error"] = abs(round(3.0 * math.sqrt(3.0), 1) - 5.2)
    rows["weak_error"] = 0.0 if math.degrees(4.0 / 10.0) < 34.0 else 1.0
    stages = ("action-potential", "calcium", "vesicle", "diffusion", "receptor")
    rows["synapse_error"] = 0.0 if stages.index("calcium") < stages.index("vesicle") < stages.index("diffusion") else 1.0
    rows["mechanism_error"] = abs((12 + 2 * 6) - 24) + abs((208 + 152) - 360)
    return rows


CHECKS = (
    ("R1", "ik_error", 1e-12),
    ("R2", "height_error", 1e-12),
    ("R3", "fusion_error", 1e-12),
    ("R4", "quintic_error", 1e-12),
    ("P1", "pmf_error", 1e-12),
    ("P2", "joint_error", 1e-12),
    ("V1", "softmax_error", 1e-12),
    ("V2", "attention_label_error", 1e-12),
    ("V3", "patch_error", 1e-12),
    ("F1", "flux_error", 1e-12),
    ("B1", "ray_error", 1e-12),
    ("B2", "weak_error", 1e-12),
    ("S1", "synapse_error", 1e-12),
    ("M1", "mechanism_error", 1e-12),
)


def try_load(ssis_root: Path, name: str) -> tuple[Any | None, str | None]:
    path = ssis_root.resolve() / "ssislib" / name
    if not path.is_file():
        return None, "missing SSIS module: " + str(path)
    parent = str(ssis_root.resolve())
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        module = __import__("ssislib." + name[:-3], fromlist=["*"])
    except Exception as exc:  # noqa: BLE001
        return None, f"failed to load {name}: {exc}"
    return module, None


def ssis_error(ssis_root: Path) -> float:
    flux, reason = try_load(ssis_root, "flux_quantum_reference.py")
    if flux is None:
        return math.inf
    ray, reason = try_load(ssis_root, "schwarzschild_ray_reference.py")
    if ray is None:
        return math.inf
    mech, reason = try_load(ssis_root, "mechanism_train_reference.py")
    if mech is None:
        return math.inf
    error = 0.0
    if not flux.flux_matches_printed_rounding():
        return math.inf
    error = max(error, abs(flux.pinned_flux_wb(11) - 11.0 * flux.flux_quantum_wb()))
    facts = ray.schwarzschild_ray_facts()
    if facts.get("printed_critical_impact") != 5.2 or facts.get("weak_field_is_not_the_printed_strong_bend") is not True:
        return math.inf
    mech_facts = mech.mechanism_train_facts()
    if mech_facts.get("ring_teeth") != 24 or mech_facts.get("chain_pistons") != 12:
        return math.inf
    return error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--ssis", type=Path, default=None)
    args = parser.parse_args(argv)
    rows = unit_rows()
    failed = []
    for pid, column, limit in CHECKS:
        value = rows[column]
        ok = math.isfinite(value) and value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {column}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.ssis is not None:
        value = ssis_error(args.ssis)
        ok = math.isfinite(value) and value < 1e-12
        print(f"{'OK' if ok else 'FAIL'} SX ssis_error={value:.3e} (limit 1e-12)")
        if not ok:
            failed.append("SX")
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
