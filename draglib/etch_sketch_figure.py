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


def _parse_samples(
    samples: list[dict[str, float]],
    width: float,
    height: float,
) -> tuple[list[tuple[float, float, float]], list[float] | None]:
    """Validated (x, y, visibility) per sample, clamped to the glass, and FFSS erase amounts (None if absent)."""
    parsed: list[tuple[float, float, float]] = []
    erases: list[float] = []
    canonical = any(isinstance(item, dict) and "erase_amount" in item for item in samples)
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
        if canonical:
            erase = _validate_finite("erase_amount", item.get("erase_amount", 0.0))
            if not 0.0 <= erase <= 1.0:
                raise ValueError(f"erase_amount must be in [0.0, 1.0], got {erase!r}")
            erases.append(erase)
    return parsed, erases if canonical else None


def _strokes(parsed: list[tuple[float, float, float]]) -> list[tuple[tuple[float, float], tuple[float, float], int, float]]:
    """✏️ (start, end, frame drawn, visibility when drawn) for each move, in draw order."""
    return [(parsed[i - 1][:2], parsed[i][:2], i, parsed[i][2])
            for i in range(1, len(parsed)) if parsed[i - 1][:2] != parsed[i][:2]]


def _survival(erases: list[float], frame: int) -> list[float]:
    """🫨 survival[k]: the share of a stroke drawn at frame k left at ``frame``; a shake erases strokes drawn
    before it, not its own frame's or later ones. One backward pass."""
    after = [0.0] * len(erases)
    left = 1.0
    for k in range(frame, -1, -1):
        after[k] = left
        left *= 1.0 - erases[k]
    return after


def _build_segment_paths(
    samples: list[dict[str, float]],
    width: float,
    height: float,
) -> list[tuple[str, float]]:
    """Group consecutive sample coordinates into SVG polyline path strings by visibility."""
    if not samples:
        return []

    parsed, erases = _parse_samples(samples, width, height)
    if erases is not None:
        # FFSS reports a shake as a stationary event after drawing. Apply it
        # to prior strokes, not future strokes.
        after = _survival(erases, len(erases) - 1)
        runs: list[tuple[list[tuple[float, float]], float]] = []
        for start, end, drawn, vis in _strokes(parsed):
            opacity = vis * after[drawn]
            if opacity <= 0.0:
                continue
            if runs and runs[-1][0][-1] == start and runs[-1][1] == opacity:
                runs[-1][0].append(end)
            else:
                runs.append(([start, end], opacity))
        return [("M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in points), opacity)
                for points, opacity in runs]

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


def etch_sketch_layers(
    samples: list[dict[str, float]],
    *,
    width: float = 400.0,
    height: float = 300.0,
    columns: int | None = None,
    rows: int | None = None,
    frame: int | None = None,
) -> dict:
    """🗂️ Composition contract of an FFSS trace: stroke layer + 2D powder density layer at one frame.

    ✏️ ``strokes`` keep each move's geometry once, with the frame it was drawn at and its visibility then;
    🫨 ``erase`` keeps each frame's shake. Together they are the progressive-erase frames: any frame's
    ``opacity`` comes from one pass over ``erase``, so a replay stores O(strokes + frames), not an image per
    frame. 🗺️ ``density`` is the powder coverage per glass cell (1 = powder, 0 = bare glass) at ``frame``
    (the last by default): a cell takes its most visible stroke, ``column = floor(x / width * columns)``
    and a stroke on the wall (x = width) lands in the last column, the same cells as SSIS's
    ``etch_powder_field_state``. Strokes drawn after ``frame`` have opacity 0. 📏 Cells are about 8 px unless
    ``columns`` / ``rows`` are given.
    """
    w = _validate_positive("width", width)
    h = _validate_positive("height", height)
    columns = max(1, round(w / 8)) if columns is None else columns
    rows = max(1, round(h / 8)) if rows is None else rows
    for name, value in (("columns", columns), ("rows", rows)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be an int >= 1, got {value!r}")
    parsed, erases = _parse_samples(samples, w, h)
    erases = erases or [0.0] * len(parsed)
    last = len(parsed) - 1
    if frame is None:
        frame = last
    elif isinstance(frame, bool) or not isinstance(frame, int) or not 0 <= frame <= last:
        raise ValueError(f"frame must be an int in [0, {last}], got {frame!r}")

    strokes = _strokes(parsed)
    after = _survival(erases, frame) if frame >= 0 else []
    opacity = [vis * after[drawn] if drawn <= frame else 0.0 for _, _, drawn, vis in strokes]

    visible = [[0.0] * columns for _ in range(rows)]
    cell = min(w / columns, h / rows) / 2.0
    for ((x0, y0), (x1, y1), _, _), op in zip(strokes, opacity):
        if op <= 0.0:
            continue
        steps = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / cell))
        for i in range(steps + 1):
            t = i / steps
            col = min(columns - 1, int((x0 + (x1 - x0) * t) / w * columns))
            row = min(rows - 1, int((y0 + (y1 - y0) * t) / h * rows))
            visible[row][col] = max(visible[row][col], op)

    return {
        "schema": "etch-sketch-layers/1",
        "width": w,
        "height": h,
        "columns": columns,
        "rows": rows,
        "frame": frame if frame >= 0 else None,
        "strokes": [{"from": list(a), "to": list(b), "frame": drawn, "visibility": vis}
                    for a, b, drawn, vis in strokes],
        "erase": erases,
        "opacity": opacity,
        "density": [[1.0 - v for v in line] for line in visible],
    }
