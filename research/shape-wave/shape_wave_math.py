#!/usr/bin/env python3
"""Judge shape-to-wave identities and draw the samples (stdlib; DragoWing draws).

A periodic parametric curve hides a wave: sample (x(theta), y(theta)) over
whole turns, keep the shape, and unroll one coordinate. The circle's hidden
wave is its height sin(theta), not its constant radius. Drawing receives the
samples. It does not recompute the curve. No animation.
"""

from __future__ import annotations

import argparse, math, sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from triglib import periodic_trace, polar_trace  # noqa: E402


def unit_row() -> dict[str, float]:
    circle = polar_trace(radius=lambda theta: 1.0, samples=128, turns=3)
    circle_error = max(circle["closure_error"], circle["period_error"])
    for theta, x, y, radius, wave in zip(
        circle["theta"], circle["x"], circle["y"], circle["radius"], circle["wave_values"], strict=True
    ):
        circle_error = max(circle_error, abs(x - math.cos(theta)), abs(y - math.sin(theta)))
        circle_error = max(circle_error, abs(radius - 1.0), abs(wave - y))

    astroid = periodic_trace(
        x=lambda theta: math.cos(theta) ** 3,
        y=lambda theta: math.sin(theta) ** 3,
        samples=96,
        turns=2,
    )
    astroid_error = max(astroid["closure_error"], astroid["period_error"])
    for theta, wave in zip(astroid["theta"], astroid["wave_values"], strict=True):
        astroid_error = max(astroid_error, abs(wave - math.sin(theta) ** 3))

    radius_wave = polar_trace(radius=lambda theta: 1.0, samples=32, turns=1, wave="radius")
    radius_error = max(abs(value - 1.0) for value in radius_wave["wave_values"])
    height_span = max(circle["wave_values"]) - min(circle["wave_values"])
    return {
        "circle_error": circle_error,
        "astroid_error": astroid_error,
        "radius_error": radius_error,
        "height_span_error": abs(height_span - 2.0),
    }


CHECKS = (
    ("SW1", "circle_error", 1e-12),
    ("SW2", "astroid_error", 1e-12),
    ("SW3", "radius_error", 1e-12),
    ("SW4", "height_span_error", 1e-12),
)


def draw(directory: Path) -> None:
    """Hand the sampled shape and wave to DragoWing. Do not resample there."""
    dragowing_root = ROOT / "dragowing"
    if str(dragowing_root) not in sys.path:
        sys.path.insert(0, str(dragowing_root))
    import dragowing

    directory.mkdir(parents=True, exist_ok=True)
    circle = polar_trace(radius=lambda theta: 1.0, samples=128, turns=1)
    shape = dragowing.spatial_figure(
        elements=[{
            "type": "polyline",
            "name": "circle",
            "points": list(zip(circle["x"], circle["y"], strict=True)),
            "closed": True,
        }],
        title="circle",
        x_title="x",
        y_title="y",
        show_anchors=False,
    )
    wave = dragowing.series_figure(
        circle["theta"],
        circle["wave_values"],
        name="height",
        mode="lines",
        title="circle height",
        x_title="theta",
        y_title="y",
    )
    (directory / "circle-shape.svg").write_bytes(dragowing.figure_svg(shape))
    (directory / "circle-wave.svg").write_bytes(dragowing.figure_svg(wave))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if any proposition fails")
    parser.add_argument("--draw", type=Path, default=None, help="write circle shape and wave SVGs")
    args = parser.parse_args(argv)
    row = unit_row()
    failed = []
    for pid, col, limit in CHECKS:
        value = row[col]
        ok = math.isfinite(value) and value < limit
        print(f"{'OK' if ok else 'FAIL'} {pid} {col}={value:.3e} (limit {limit:g})")
        if not ok:
            failed.append(pid)
    if args.draw is not None:
        draw(args.draw)
    if args.check and failed:
        print("failed:", ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
