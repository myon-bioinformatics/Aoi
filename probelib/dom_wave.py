"""Static DOM depth-profile wave extractor for BlueProbe (stdlib only).

Walks ``blueprobe.HtmlTree`` including offscreen/collapsed elements and emits
a 1D depth histogram wave for lightweight structural regression checks.
"""

from __future__ import annotations

from typing import Dict, List

from blueprobe import HtmlTree, _Element


def dom_depth_wave(html: str, *, max_depth: int = 16) -> Dict[str, object]:
    """Return element counts and normalized density wave across DOM depths ``0..max_depth-1``."""
    if not isinstance(html, str):
        raise ValueError("html must be a string")
    if type(max_depth) is not int or not 1 <= max_depth <= 128:
        raise ValueError("max_depth must be an integer in 1..128")

    tree = HtmlTree(html)
    counts = [0] * max_depth
    total = 0
    observed_max = 0

    stack: List[tuple[_Element, int]] = [(child, 0) for child in tree.root.children if isinstance(child, _Element)]
    while stack:
        node, depth = stack.pop()
        total += 1
        if depth > observed_max:
            observed_max = depth
        bucket = depth if depth < max_depth else max_depth - 1
        counts[bucket] += 1
        for child in node.children:
            if isinstance(child, _Element):
                stack.append((child, depth + 1))

    normalized = [round(c / total, 9) if total else 0.0 for c in counts]
    return {
        "total_elements": total,
        "observed_max_depth": observed_max,
        "counts": counts,
        "normalized": normalized,
    }
