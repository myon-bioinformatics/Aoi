"""Join existing Aoi ring/group, SSIS spectral reference and FFSS observations.

This fixture projects complex numbers to JSON-safe coordinate pairs only.
It neither integrates a new solver nor derives a second set of coordinates.
"""
from __future__ import annotations

import math

from fluidlib.cyclotomic_orbit_sim import (
    simulate_complex_monomial_orbit,
    simulate_cyclic_quantum_walk,
)
from grouplib.cyclotomic import (
    angle_to_cyclic_order,
    complex_monomial_order,
    cyclic_phase_group,
    eisenstein_rotate_60,
    eisenstein_rotate_120,
    eisenstein_to_complex,
    gaussian_rotate_90,
    gaussian_to_complex,
)
from ssislib.crystal_lattice_reference import (
    bloch_ring_spectrum,
    crystallographic_restriction_check,
)


def _pair(z: complex) -> list[float]:
    return [z.real, z.imag]


def cyclic_projection(order: int) -> dict[str, object]:
    """Project one validated C_n, retaining exact phase indices and ring coordinates."""
    phases = cyclic_phase_group(order)
    step_angle = float(phases["angle_step_deg"])
    group = angle_to_cyclic_order(step_angle)
    indices = [k % order for k in range(order + 1)]
    elements = phases["elements"]
    points = [_pair(elements[k]) for k in indices]
    row = {
        "angle_deg": group["angle_deg"], "angle_step_deg": step_angle,
        "order": order, "ring": group["ring"],
        "generator_symbol": group["generator_symbol"],
        "restriction": crystallographic_restriction_check(order),
        "phase_indices": indices,
        "points": points,
        "character_orthogonality_error": phases["orthogonality_error"],
    }
    if order in (1, 2):
        row["integer_points"] = [[int(p[0]), int(p[1])] for p in points]
    elif order in (3, 4, 6):
        rotate, project = {
            3: (eisenstein_rotate_120, eisenstein_to_complex),
            4: (gaussian_rotate_90, gaussian_to_complex),
            6: (eisenstein_rotate_60, eisenstein_to_complex),
        }[order]
        integer_points = [rotate((1, 0), k) for k in indices]
        row["integer_points"] = [list(p) for p in integer_points]
        row["points"] = [_pair(project(p)) for p in integer_points]
    return row


def build_record() -> dict[str, object]:
    angles = [cyclic_projection(order) for order in range(1, 17)]
    m = 4
    perm, phases = (0, 1), (1, 0)
    operator_order = complex_monomial_order(m, {"perm": perm, "phases": phases})
    cases = []
    for name, initial, expected in (
        ("generic", ((1, 0), (1, 0)), 4),
        ("fixed", ((0, 0), (1, 0)), 1),
        ("mixed_scale", ((1e-12, 0), (1, 0)), 4),
    ):
        walk = simulate_complex_monomial_orbit(
            m=m, dimension=2, steps=8, perm=perm, phases=phases, z0=initial,
        )
        if walk["return_step"] != expected or walk["max_norm_error"] > 1e-12:
            raise ValueError("FFSS monomial orbit disagrees with exact fixture")
        cases.append({
            "id": name, "initial": [list(p) for p in initial],
            "return_step": walk["return_step"],
            "max_norm_error": walk["max_norm_error"],
            "observations": walk["observations"],
        })
    bloch = []
    for sites in (4, 6):
        reference = bloch_ring_spectrum(sites, hopping_ev=-1.0)
        walk = simulate_cyclic_quantum_walk(
            sites=sites, duration_s=2.0, steps=400, hopping_rate=1.0, sample_count=9,
        )
        # Only compare numerical coefficients: SSIS eV and FFSS inverse
        # seconds describe different unit conventions (not a unit conversion).
        if not all(math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-14)
                   for a, b in zip(reference["levels_by_k"], walk["bloch_energies"], strict=True)):
            raise ValueError("SSIS and FFSS ring spectra disagree")
        if walk["max_norm_error"] > 1e-6 or walk["max_bloch_error"] > 1e-5:
            raise ValueError("FFSS quantum walk failed norm or Bloch acceptance")
        bloch.append({"sites": sites, "reference": reference, "walk": walk})
    return {
        "schema": "aoi-cyclotomic-replay/2",
        "scope": "finite_algebraic_and_numerical_examples_not_measured_motion",
        "angles": angles,
        "monomial": {
            "m": m, "dimension": 2, "perm": list(perm), "phases": list(phases),
            "operator_order": operator_order, "cases": cases,
        },
        "bloch": bloch,
    }


def manuscript(record: dict[str, object], *, dump_toon) -> str:
    """Write the one reviewed record; renderers only consume it."""
    return (
        "# 回転工房：円分整数と複素空間の回転\n\n"
        "C₁〜C₁₆ の全回転を、共通の整数位相番号 k mod n で保持する。位相0は常に恒等作用1、C₁は恒等作用のみ、n=0は群の位数として扱わない。60°は Eisenstein 整数の ζ₆=1+ω、120°は ω、90°は Gaussian 整数の i。"
        "整数環が使える場合は整数座標を厳密に保持し、それ以外は描画用の浮動小数点座標に投影する。通常の周期的二次元結晶格子の許容位数1,2,3,4,6は一般の回転群の制限ではない。\n\n"
        "複素2次元の U=diag(i,1) の作用の位数は4。"
        "初期ベクトル (1,1)、(0,1)、(10⁻¹²,1) の初回帰はそれぞれ4、1、4。"
        "FFSS の有限観測における座標相対許容差1e−9であり、作用の位数と各点の軌道を区別する。"
        "数値例であり実物測定・無損失機構を主張しない。\n\n"
        "C4/C6 の SSIS 固有値は eV、FFSS の Schrödinger 模型の数値係数は s⁻¹ の結合率。"
        "α=0、β=-1 と J=1 の数値係数だけを照合し、単位換算とはしない。\n\n"
        "- SSIS: [正規 lattice reference](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/6224fa7b3eba6b2affddeec9322abf7869525572/ssislib/crystal_lattice_reference.py)\n"
        "- FFSS: [正規 cyclotomic observations](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/c5cdea0903b68b1adb07fce0e7607ff971696de6/fluidlib/cyclotomic_orbit_sim.py)\n"
        "- Aoi: research.cyclotomic_replay.build_record()、既存の grouplib.cyclotomic、Ironmate TOON 往復。\n\n"
        "```toon\n" + dump_toon(record).strip() + "\n```\n"
    )
