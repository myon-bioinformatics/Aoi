"""SVG trajectory and progressive aluminum-powder visibility composer for a virtual Etch A Sketch."""

from __future__ import annotations

from html import escape
import math
import re

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _validate_positive(name: str, value: float) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a real number, got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0, got {value!r}")
    return val


def _validate_finite(name: str, value: float) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a real number, got {value!r}")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return val


def _validate_color(name: str, value: str) -> str:
    if not isinstance(value, str) or not _HEX_COLOR_RE.match(value):
        raise ValueError(f"{name} must be a #RRGGBB hex color, got {value!r}")
    return value


def _build_segment_paths(
    samples: list[dict[str, float]],
    width: float,
    height: float,
) -> list[tuple[str, float]]:
    """Group consecutive sample coordinates into SVG polyline path strings by visibility."""
    if not samples:
        return []

    parsed: list[tuple[float, float, float]] = []
    for item in samples:
        if not isinstance(item, dict):
            raise ValueError(f"each sample must be a dict, got {type(item).__name__}")
        px = _validate_finite("x", item.get("x", 0.0))
        py = _validate_finite("y", item.get("y", 0.0))
        vis = _validate_finite("trace_visibility", item.get("trace_visibility", 1.0))
        if vis < 0.0 or vis > 1.0:
            raise ValueError(f"trace_visibility must be in [0.0, 1.0], got {vis!r}")
        cx = min(width, max(0.0, px))
        cy = min(height, max(0.0, py))
        parsed.append((cx, cy, vis))

    segments: list[tuple[str, float]] = []
    if len(parsed) == 1:
        x0, y0, v0 = parsed[0]
        if v0 > 0.0:
            segments.append((f"M {x0:.3f} {y0:.3f} L {x0:.3f} {y0:.3f}", v0))
        return segments

    current_vis = parsed[0][2]
    current_pts = [(parsed[0][0], parsed[0][1])]
    for px, py, vis in parsed[1:]:
        if abs(vis - current_vis) > 1e-6:
            if len(current_pts) >= 2 and current_vis > 0.0:
                d = "M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in current_pts)
                segments.append((d, current_vis))
            current_pts = [current_pts[-1], (px, py)]
            current_vis = vis
        else:
            current_pts.append((px, py))

    if len(current_pts) >= 2 and current_vis > 0.0:
        d = "M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in current_pts)
        segments.append((d, current_vis))

    return segments


def etch_sketch_svg(
    samples: list[dict[str, float]],
    *,
    width: float = 400.0,
    height: float = 300.0,
    line_width: float = 2.2,
    powder_color: str = "#c4c4c8",
    trace_color: str = "#26262a",
    title: str = "Etch A Sketch Trace",
) -> str:
    """Render FFSS etch-a-sketch trajectory samples over a powder background as standalone SVG."""
    w = _validate_positive("width", width)
    h = _validate_positive("height", height)
    lw = _validate_positive("line_width", line_width)
    bg = _validate_color("powder_color", powder_color)
    fg = _validate_color("trace_color", trace_color)
    safe_title = escape(str(title), quote=True)

    segments = _build_segment_paths(samples, w, h)
    path_tags = "".join(
        f'<path d="{d}" fill="none" stroke="{fg}" stroke-width="{lw:.2f}" '
        f'stroke-linecap="round" stroke-linejoin="round" stroke-opacity="{vis:.4f}"/>'
        for d, vis in segments
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" '
        f'width="{w:g}" height="{h:g}" role="img" aria-label="{safe_title}">'
        f"<title>{safe_title}</title>"
        f'<rect width="{w:g}" height="{h:g}" fill="{bg}"/>'
        f"{path_tags}"
        "</svg>"
    )
