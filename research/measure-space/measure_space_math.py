#!/usr/bin/env python3
"""Judge measure-space outer-measure pedagogy and a numeric covering check.

Canonical math owner is Aoi. Pedagogy text stays; numeric outer measure of a
finite union of intervals is the reusable calculus-adjacent piece (covering
length infimum on the line).
"""

from __future__ import annotations

import argparse
import math
import sys


# Hand-stepped lesson copy. STEP 06 uses 上から (author correction vs. 下から).
MEASURE_SPACE_STEPS = {
    "01 素朴な測度": (
        "μ(A) ≥ 0",
        "対象に 0 以上の数を割り当てれば、それはもう「測度」です。",
    ),
    "02 有限加法性": (
        "A ∩ B = ∅ のとき μ(A ∪ B) = μ(A) + μ(B)",
        "重ならない集合を合わせたとき、大きさが足し算になるルールを入れます。",
    ),
    "03 完全加法性": (
        "μ(⋃ A_n) = Σ μ(A_n)（交わらない可算個）",
        "可算無限個に分けても合計が一致する「完全加法性」を考えます。",
    ),
    "04 選択公理のパラドックス": (
        "すべての集合に完全加法性を押し付けると破綻しうる（1 = 2）",
        "そこで、測れる対象を制限します。",
    ),
    "05 σ-加法族": (
        "X ∈ F / A ∈ F ⇒ Aᶜ ∈ F / 可算和で閉じる",
        "測れる集合のリストが「σ-加法族」です。",
    ),
    "06 外測度": (
        "μ*(A) = inf { Σ |I_k| : A ⊆ ⋃ I_k }",
        "どんな図形も外から箱で覆い、被覆和の下限で上から評価します。",
        "被覆は常に集合を含むので上界側。inf は上からの最良評価です。",
        "足し算の「＝」を「≤」（劣加法性）に緩めます。",
    ),
    "07 カラテオドリ可測": (
        "μ*(E) = μ*(E ∩ A) + μ*(E ∩ Aᶜ)",
        "どんな集合も誤差なく真っ二つに切れる集合だけを選抜します。",
        "選ばれた集合は σ-加法族になり、完全加法性が復活します。",
    ),
    "完了 測度空間": (
        "(X, F, μ)",
        "現代の積分論と確率論を支える「測度空間」です。",
    ),
}

OUTER_MEASURE_STEP = "06 外測度"


def merge_intervals(intervals: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Merge overlapping/closed intervals; empty and inverted pairs are dropped."""
    cleaned: list[tuple[float, float]] = []
    for lo, hi in intervals:
        if type(lo) not in (int, float) or type(hi) not in (int, float):
            raise ValueError("interval endpoints must be finite reals")
        a, b = float(lo), float(hi)
        if not math.isfinite(a) or not math.isfinite(b):
            raise ValueError("interval endpoints must be finite reals")
        if a >= b:
            continue
        cleaned.append((a, b))
    if not cleaned:
        return []
    cleaned.sort()
    merged = [cleaned[0]]
    for lo, hi in cleaned[1:]:
        m_lo, m_hi = merged[-1]
        if lo <= m_hi:
            merged[-1] = (m_lo, max(m_hi, hi))
        else:
            merged.append((lo, hi))
    return merged


def outer_measure_intervals(intervals: list[tuple[float, float]]) -> float:
    """Return Lebesgue outer measure of a finite union of real intervals.

    On ℝ¹, covering by the intervals themselves and merging overlaps yields the
    infimum covering length (exact for finite unions of intervals).
    """
    return sum(hi - lo for lo, hi in merge_intervals(intervals))


def unit_row() -> dict[str, float]:
    lines = "\n".join(MEASURE_SPACE_STEPS[OUTER_MEASURE_STEP])
    from_above = ("上から" in lines) or ("上からの" in lines)
    # Ban 下から as the evaluation direction in the outer-measure step.
    from_below = "下から" in lines

    # Numeric covering: overlapping [0,2]∪[1,3] has outer measure 3, not 4.
    cover = outer_measure_intervals([(0.0, 2.0), (1.0, 3.0), (2.5, 2.5)])
    # Subadditivity witness: μ*(A∪B) ≤ μ*(A)+μ*(B)
    left = outer_measure_intervals([(0.0, 1.0)])
    right = outer_measure_intervals([(0.5, 1.5)])
    both = outer_measure_intervals([(0.0, 1.0), (0.5, 1.5)])
    return {
        "from_above_ok": 1.0 if from_above else 0.0,
        "from_below_absent": 0.0 if from_below else 1.0,
        "overlapping_cover_error": abs(cover - 3.0),
        "subadditive_slack": (left + right) - both,
    }


CHECKS = (
    ("M1", "from_above_ok", 1.0, "=="),
    ("M2", "from_below_absent", 1.0, "=="),
    ("M3", "overlapping_cover_error", 1e-15, "<"),
    ("M4", "subadditive_slack", 0.0, ">="),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit, op in CHECKS:
        value = row[col]
        if op == "==":
            ok = value == limit
        elif op == "<":
            ok = value < limit
        else:
            ok = value >= limit
        mark = "OK" if ok else "FAIL"
        print(f"{mark} {pid} {col}={value:g} (limit {limit:g}, op {op})")
        if not ok:
            failed.append(pid)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
