#!/usr/bin/env python3
"""Judge printed Poisson-ratio claims from the gijutsu_himitsu video.

Source: https://x.com/gijutsu_himitsu/status/2134481749577249249

The video prints ポアソン比 = 横の変化 ÷ 縦の変化, dataset 965,736,
designed −2.711, and best example −1.897. It does not name the paper.
Matching paper: Nat Commun 2023 DOI 10.1038/s41467-023-42068-x.
Caption 3D-print claim is not in the video. Video says fabrication was
not measured in the paper. Registers display numbers; does not
recompute a lattice or implement a generative model.
Physics conventions and the recorded paper numbers live in
SciSeqInfSuites poisson_ratio_reference at merge 1052e927; optional
--ssis compares those values. Aoi still owns the registered
propositions and the stdlib --check. Paper lattice geometry is not invented.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any


PRINTED_DEFINITION = "ポアソン比 = 横の変化 ÷ 縦の変化"
PRINTED_SIGN = "マイナス＝押すと細くなる"
PRINTED_DATASET = 965736
PRINTED_DATASET_TEXT = "965,736"
PRINTED_DESIGNED = -2.711
PRINTED_BEST = -1.897
PAPER_DATASET = 965736
PAPER_NU21 = -2.711
PAPER_NU21_MIN = -1.897
PAPER_IMPROVEMENT_PERCENT = 42.9
PAPER_DOI = "10.1038/s41467-023-42068-x"
VIDEO_NAMES_PAPER = False
VIDEO_SAYS_FABRICATION_MEASURED = False
CAPTION_3D_PRINT_IN_VIDEO = False
VIDEO_FABRICATION_LINE = "実物を作って測った結果はこの論文に出てこない"

# Optional --ssis pin: SciSeqInfSuites PR #318 merge on main.
SSIS_POISSON_SHA = "1052e927e05673267926009ef0f9a5c4d8c62f3a"


def printed_ratio(lateral_change: float, axial_change: float) -> float:
    """Video overlay: 横の変化 ÷ 縦の変化."""
    if axial_change == 0.0:
        raise ValueError("axial change must be nonzero")
    if not (math.isfinite(lateral_change) and math.isfinite(axial_change)):
        raise ValueError("changes must be finite")
    return lateral_change / axial_change


def conventional_poisson(lateral_strain: float, axial_strain: float) -> float:
    """Mechanics convention ν = −ε_lateral / ε_axial."""
    return -printed_ratio(lateral_strain, axial_strain)


def improvement_percent(designed: float, baseline: float) -> float:
    """More-negative designed ratio versus the training minimum, in percent."""
    if baseline == 0.0:
        raise ValueError("baseline must be nonzero")
    return (abs(designed) - abs(baseline)) / abs(baseline) * 100.0


def unit_row() -> dict[str, float]:
    # PR1: printed ratio on model signed strains; conventional minus;
    # negative display means press and thin.
    definition_error = 0.0
    if PRINTED_DEFINITION != "ポアソン比 = 横の変化 ÷ 縦の変化":
        definition_error = max(definition_error, 1.0)
    if PRINTED_SIGN != "マイナス＝押すと細くなる":
        definition_error = max(definition_error, 1.0)
    # Ordinary compression: axial −0.02, lateral +0.006 → ν = +0.3.
    ordinary = conventional_poisson(0.006, -0.02)
    definition_error = max(definition_error, abs(ordinary - 0.3))
    definition_error = max(definition_error, abs(printed_ratio(0.006, -0.02) + 0.3))
    # Auxetic compression with the printed designed value:
    # ν = −2.711 ⇒ ε_lat / ε_ax = 2.711. Both strains negative.
    axial = -0.01
    lateral = 2.711 * axial
    definition_error = max(definition_error, abs(conventional_poisson(lateral, axial) - PRINTED_DESIGNED))
    definition_error = max(definition_error, abs(printed_ratio(lateral, axial) - 2.711))
    # Best example −1.897.
    lateral_best = 1.897 * axial
    definition_error = max(
        definition_error,
        abs(conventional_poisson(lateral_best, axial) - PRINTED_BEST),
    )
    # Same-sign lateral and axial strains under compression ⇒ thins ⇒ ν < 0.
    if not (conventional_poisson(-0.02711, -0.01) < 0.0):
        definition_error = max(definition_error, 1.0)
    try:
        printed_ratio(0.1, 0.0)
        definition_error = max(definition_error, 1.0)
    except ValueError:
        pass

    # PR2: printed dataset count.
    dataset_error = abs(PRINTED_DATASET - PAPER_DATASET)
    if PRINTED_DATASET_TEXT != "965,736":
        dataset_error = max(dataset_error, 1.0)
    if PRINTED_DATASET != 965736:
        dataset_error = max(dataset_error, 1.0)

    # PR3: printed −2.711 and −1.897 match the paper; 42.9% improvement.
    printed_error = abs(PRINTED_DESIGNED - PAPER_NU21)
    printed_error = max(printed_error, abs(PRINTED_BEST - PAPER_NU21_MIN))
    # (2.711 − 1.897) / 1.897 = 0.429098… which the paper writes as 42.9%.
    raw_percent = improvement_percent(PAPER_NU21, PAPER_NU21_MIN)
    printed_error = max(printed_error, abs(round(raw_percent, 1) - PAPER_IMPROVEMENT_PERCENT))
    if abs(raw_percent - PAPER_IMPROVEMENT_PERCENT) > 0.05:
        printed_error = max(printed_error, 1.0)
    if not (PRINTED_DESIGNED < PRINTED_BEST < 0.0):
        printed_error = max(printed_error, 1.0)

    # PR4: provenance. Video does not name the paper; fabrication not measured;
    # caption 3D-print claim is not a video fact.
    provenance_error = 0.0
    if VIDEO_NAMES_PAPER:
        provenance_error = max(provenance_error, 1.0)
    if VIDEO_SAYS_FABRICATION_MEASURED:
        provenance_error = max(provenance_error, 1.0)
    if CAPTION_3D_PRINT_IN_VIDEO:
        provenance_error = max(provenance_error, 1.0)
    if PAPER_DOI != "10.1038/s41467-023-42068-x":
        provenance_error = max(provenance_error, 1.0)
    if VIDEO_FABRICATION_LINE != "実物を作って測った結果はこの論文に出てこない":
        provenance_error = max(provenance_error, 1.0)

    return {
        "definition_error": definition_error,
        "dataset_error": float(dataset_error),
        "printed_error": printed_error,
        "provenance_error": provenance_error,
    }


CHECKS = (
    ("PR1", "definition_error", 1e-12),
    ("PR2", "dataset_error", 1e-12),
    ("PR3", "printed_error", 1e-12),
    ("PR4", "provenance_error", 1e-12),
)

SSIS_CHECKS = (
    ("PRX1", "ssis_definition_error", 1e-12),
    ("PRX2", "ssis_printed_error", 1e-12),
    ("PRX3", "ssis_provenance_error", 1e-12),
)


def try_load_ssis(ssis_root: Path) -> tuple[Any | None, str | None]:
    """Load SSIS poisson_ratio_reference, or explain why not."""
    root = ssis_root.resolve()
    ref_path = root / "ssislib" / "poisson_ratio_reference.py"
    if not ref_path.is_file():
        return None, f"missing SSIS module: {ref_path}"
    parent = str(root)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    try:
        import ssislib.poisson_ratio_reference as ref  # noqa: WPS433 — sibling provider
    except Exception as exc:  # noqa: BLE001 — surface load failure as skip reason
        return None, f"failed to load SSIS poisson_ratio_reference: {exc}"
    return ref, None


def ssis_crosscheck_row(ref: Any) -> dict[str, float]:
    """Compare Aoi printed Poisson claims with SSIS conventions.

    Does not call a lattice homogenization and does not treat the labeled
    re-entrant honeycomb as the paper geometry.
    """
    errors: dict[str, float] = {}
    literal_fn = getattr(ref, "video_horizontal_over_vertical", None)
    eng_fn = getattr(ref, "engineering_poisson_ratio", None)
    if callable(literal_fn) and callable(eng_fn):
        try:
            axial = -0.01
            lateral = 2.711 * axial
            definition_err = abs(float(literal_fn(lateral, axial)) - printed_ratio(lateral, axial))
            definition_err = max(
                definition_err,
                abs(float(eng_fn(lateral, axial)) - conventional_poisson(lateral, axial)),
            )
            definition_err = max(
                definition_err,
                abs(float(eng_fn(0.006, -0.02)) - conventional_poisson(0.006, -0.02)),
            )
            errors["ssis_definition_error"] = definition_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_definition_error"] = float("nan")
            print(f"warn SSIS Poisson definition: {exc}", file=sys.stderr)

    facts_fn = getattr(ref, "video_poisson_display_facts", None)
    if callable(facts_fn):
        try:
            facts = facts_fn()
            printed_err = abs(float(facts["matching_paper_dataset_size"]) - PRINTED_DATASET)
            printed_err = max(
                printed_err,
                abs(float(facts["matching_paper_optimized_nu21"]) - PRINTED_DESIGNED),
            )
            printed_err = max(
                printed_err,
                abs(float(facts["matching_paper_training_minimum_nu21"]) - PRINTED_BEST),
            )
            if facts.get("paper_values_recomputed"):
                printed_err = max(printed_err, 1.0)
            if facts.get("optimized_truss_geometry_invented"):
                printed_err = max(printed_err, 1.0)
            errors["ssis_printed_error"] = printed_err

            provenance_err = 0.0
            if str(facts.get("matching_paper_doi")) != PAPER_DOI:
                provenance_err = max(provenance_err, 1.0)
            if facts.get("video_reports_fabricated_measurement"):
                provenance_err = max(provenance_err, 1.0)
            if facts.get("video_itself_says_3d_printed"):
                provenance_err = max(provenance_err, 1.0)
            if str(facts.get("video_wording")) != "横の変化 ÷ 縦の変化":
                provenance_err = max(provenance_err, 1.0)
            honeycomb = getattr(ref, "reentrant_honeycomb_poisson_ratio_model", None)
            if callable(honeycomb):
                model = honeycomb(2.0, -math.pi / 6.0)
                if model.get("is_paper_lattice"):
                    provenance_err = max(provenance_err, 1.0)
            errors["ssis_provenance_error"] = provenance_err
        except Exception as exc:  # noqa: BLE001
            errors["ssis_printed_error"] = float("nan")
            errors["ssis_provenance_error"] = float("nan")
            print(f"warn SSIS Poisson display facts: {exc}", file=sys.stderr)

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument(
        "--ssis",
        type=Path,
        default=None,
        help=(
            "SciSeqInfSuites root with ssislib/poisson_ratio_reference.py "
            f"(optional; preferred SHA {SSIS_POISSON_SHA[:8]}, PR #318 merge)"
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
                print("skip/partial SSIS: poisson_ratio_reference has no comparable names")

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
