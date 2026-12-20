#!/usr/bin/env python3
"""Judge printed Poisson-ratio claims from the gijutsu_himitsu video.

Source: https://x.com/gijutsu_himitsu/status/2134481749577249249

The video prints ポアソン比 = 横の変化 ÷ 縦の変化, dataset 965,736,
designed −2.711, and best example −1.897. It does not name the paper.
Matching paper: Nat Commun 2023 DOI 10.1038/s41467-023-42068-x.
Caption 3D-print claim is not in the video. Video says fabrication was
not measured in the paper. Registers display numbers; does not
recompute a lattice or implement a generative model.
"""

from __future__ import annotations

import argparse
import math
import sys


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
