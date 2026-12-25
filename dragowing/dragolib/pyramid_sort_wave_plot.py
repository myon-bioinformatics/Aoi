#!/usr/bin/env python3
"""DRAgoWing module for Pyramid Sort Wave operation-count comparison SVG (#256).

Responsibility (RFP):
- Consume `pyramid-sort-wave/v1` trace records emitted by FFSS.
- Render static SVG bar figure comparing operations across the 9 algorithms.
- Visually distinguish `status="capped"` (e.g. Bogo Sort) from completed runs.
- Zero sorting logic duplicated; stdlib-only SVG generation.
"""

from __future__ import annotations

import argparse
import html
import json


def render_ops_bar_svg(traces: list[dict[str, object]], width: int = 760) -> str:
    row_h = 34
    pad_top = 56
    pad_bottom = 36
    pad_left = 148
    pad_right = 128
    height = pad_top + row_h * len(traces) + pad_bottom
    bar_max_w = max(120, width - pad_left - pad_right)

    max_ops = max((int(t["operations"]) for t in traces), default=0) or 1

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="Pyramid Sort Wave Operations">',
        # 🔤 The shared tokens where the SVG sits in a page (--ui-font is Meiryo, --ui-font-mono the fleet's monospace); alone, the fallbacks.
        '<style>text{font-family:var(--ui-font,Meiryo,メイリオ,sans-serif)}.mono{font-family:var(--ui-font-mono,ui-monospace,monospace)}</style>',
        f'<rect width="{width}" height="{height}" rx="12" fill="#0d1117"/>',
        '<text x="20" y="32" fill="#f0f6fc" '
        'font-size="16" font-weight="600">Pyramid Sort Wave — Operations Comparison (pyramid-sort-wave/v1)</text>',
    ]

    for i, t in enumerate(traces):
        algo = html.escape(str(t["algorithm"]))
        status = str(t["status"])
        ops = int(t["operations"])
        y = pad_top + i * row_h
        bw = max(4, (ops / max_ops) * bar_max_w)

        if status == "capped":
            fill = "#d29922"
            dash = ' stroke="#f2cc60" stroke-width="1.5" stroke-dasharray="4 3"'
            label = f"{ops:,} (capped)"
        else:
            fill = "#38bdf8" if ops < 10_000 else "#818cf8"
            dash = ""
            label = f"{ops:,}"

        parts.append(
            f'<text x="{pad_left - 12}" y="{y + 19}" text-anchor="end" fill="#c9d1d9" '
            f'class="mono" font-size="12">{algo}</text>'
        )
        parts.append(
            f'<rect x="{pad_left}" y="{y + 5}" width="{bw:.1f}" height="20" rx="4" '
            f'fill="{fill}"{dash}/>'
        )
        parts.append(
            f'<text x="{pad_left + bw + 8:.1f}" y="{y + 19}" fill="#e6edf3" '
            f'class="mono" font-size="12">{label}</text>'
        )

    parts.append(
        f'<text x="20" y="{height - 14}" fill="#8b949e" '
        'font-size="11">Solid blue/indigo = sorted invariant verified · Dashed amber = step-capped (incomplete)</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description="DRAgoWing SVG bar figure generator")
    p.add_argument("input_jsonl", help="FFSS pyramid-sort-wave/v1 JSONL file")
    p.add_argument("--out", required=True, help="Output SVG path")
    args = p.parse_args()

    with open(args.input_jsonl, "r", encoding="utf-8") as f:
        traces = [json.loads(line) for line in f if line.strip()]

    svg = render_ops_bar_svg(traces)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    main()
