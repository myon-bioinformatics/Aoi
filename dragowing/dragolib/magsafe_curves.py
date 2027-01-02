"""Deterministic MagSafe curve-data conversion compatible with render.curve/1 (stdlib only).

Pure presentation/data conversion layer: consumes caller-supplied observations
(from FluidFullSpeedSimulation) and scalar fields / force states (from Aoi) and
emits deterministic ``render.curve/1`` polyline dictionaries. Duplicates zero
physics or potential equations.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

RENDER_CURVE_SCHEMA = "render.curve/1"
DEFAULT_CAPTURE_RADIUS_MM = 18.0
DEFAULT_OUTER_RADIUS_MM = 27.5
DEFAULT_INNER_RADIUS_MM = 22.5

__all__ = (
    "RENDER_CURVE_SCHEMA",
    "magsafe_trajectory_curve",
    "magsafe_force_and_torque_curves",
    "extract_scalar_contours",
    "magsafe_contour_rings",
    "magsafe_snap_ripple_curve",
    "build_magsafe_render_curves",
)


def _zero_clean(value: float) -> float:
    return 0.0 if value == 0.0 else value


def _finite(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite real number, got {value!r}")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be finite, got {value!r}") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return _zero_clean(result)


def _positive(value: object, name: str) -> float:
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be > 0, got {value!r}")
    return result


def _non_negative(value: object, name: str) -> float:
    result = _finite(value, name)
    if result < 0.0:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
    return result


def _int_min(value: object, name: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}, got {value!r}")
    return value


def _round(value: float, precision: int) -> float:
    _int_min(precision, "precision", 0)
    return _zero_clean(round(_zero_clean(value), precision))


def _pt(x: float, y: float, precision: int) -> list[float]:
    return [_round(x, precision), _round(y, precision)]


def _circle_points(
    center_x_mm: float,
    center_y_mm: float,
    radius_mm: float,
    segments: int,
    precision: int,
) -> list[list[float]]:
    points: list[list[float]] = []
    for i in range(segments):
        angle = math.tau * i / segments
        points.append(_pt(center_x_mm + radius_mm * math.cos(angle), center_y_mm + radius_mm * math.sin(angle), precision))
    points.append(list(points[0]))
    return points


def magsafe_trajectory_curve(
    observations: Iterable[dict[str, object]],
    *,
    curve_id: str = "snap_trajectory",
    precision: int = 4,
) -> dict[str, object]:
    """Convert ordered MagSafe position observations into a render.curve/1 trajectory entry."""
    _int_min(precision, "precision", 0)
    points: list[list[float]] = []
    times: list[float | None] = []
    thetas: list[float | None] = []
    potentials: list[float | None] = []
    states: list[str | None] = []
    arc_length = 0.0
    prev_raw: tuple[float, float] | None = None

    for idx, obs in enumerate(observations):
        if not isinstance(obs, dict):
            raise ValueError(f"observations[{idx}] must be a dict, got {type(obs).__name__}")
        x = _finite(obs.get("x_mm"), f"observations[{idx}].x_mm")
        y = _finite(obs.get("y_mm"), f"observations[{idx}].y_mm")
        points.append(_pt(x, y, precision))
        if prev_raw is not None:
            arc_length += math.hypot(x - prev_raw[0], y - prev_raw[1])
        prev_raw = (x, y)

        t_val = obs.get("t")
        times.append(None if t_val is None else _round(_finite(t_val, f"observations[{idx}].t"), precision))
        th_val = obs.get("theta_deg")
        thetas.append(None if th_val is None else _round(_finite(th_val, f"observations[{idx}].theta_deg"), precision))
        u_val = obs.get("potential")
        potentials.append(None if u_val is None else _round(_finite(u_val, f"observations[{idx}].potential"), precision))
        st_val = obs.get("state")
        states.append(None if st_val is None else str(st_val))

    has_times = any(t is not None for t in times)
    return {
        "schema": RENDER_CURVE_SCHEMA,
        "id": str(curve_id),
        "kind": "trajectory",
        "closed": False,
        "active": len(points) >= 2,
        "points": points,
        "meta": {
            "point_count": len(points),
            "degenerate": len(points) < 2,
            "arc_length_mm": _round(arc_length, precision),
            "times": times if has_times else [],
            "theta_deg": thetas if any(v is not None for v in thetas) else [],
            "potentials": potentials if any(v is not None for v in potentials) else [],
            "states": states if any(v is not None for v in states) else [],
        },
    }


def magsafe_force_and_torque_curves(
    *,
    x_mm: float,
    y_mm: float,
    fx: float,
    fy: float,
    theta_deg: float,
    torque: float,
    force_scale: float = 1.0,
    arc_radius_mm: float = 20.0,
    arc_segments: int = 24,
    eps: float = 1e-9,
    precision: int = 4,
) -> list[dict[str, object]]:
    """Build resultant force vector and rotational alignment arc curves (safe when snapped)."""
    x = _finite(x_mm, "x_mm")
    y = _finite(y_mm, "y_mm")
    vx = _finite(fx, "fx")
    vy = _finite(fy, "fy")
    theta = _finite(theta_deg, "theta_deg")
    tau = _finite(torque, "torque")
    scale = _positive(force_scale, "force_scale")
    radius = _positive(arc_radius_mm, "arc_radius_mm")
    segments = _int_min(arc_segments, "arc_segments", 2)
    tol = _non_negative(eps, "eps")
    _int_min(precision, "precision", 0)

    mag = math.hypot(vx, vy)
    if mag <= tol:
        force_curve: dict[str, object] = {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "force_vector",
            "kind": "vector",
            "closed": False,
            "active": False,
            "points": [],
            "meta": {
                "magnitude": 0.0,
                "degenerate": True,
                "arrow_wings": [],
            },
        }
    else:
        dx = vx * scale
        dy = vy * scale
        x2 = x + dx
        y2 = y + dy
        length = math.hypot(dx, dy)
        ux = dx / length
        uy = dy / length
        head_len = min(4.0, max(1.0, 0.25 * length))
        spread = 0.5
        wing_left = [
            _pt(x2, y2, precision),
            _pt(x2 - head_len * (ux - spread * uy), y2 - head_len * (uy + spread * ux), precision),
        ]
        wing_right = [
            _pt(x2, y2, precision),
            _pt(x2 - head_len * (ux + spread * uy), y2 - head_len * (uy - spread * ux), precision),
        ]
        force_curve = {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "force_vector",
            "kind": "vector",
            "closed": False,
            "active": True,
            "points": [_pt(x, y, precision), _pt(x2, y2, precision)],
            "meta": {
                "magnitude": _round(mag, precision),
                "degenerate": False,
                "arrow_wings": [wing_left, wing_right],
            },
        }

    if abs(tau) <= tol and abs(theta) <= tol:
        arc_curve: dict[str, object] = {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "rotation_arc",
            "kind": "arc",
            "closed": False,
            "active": False,
            "points": [],
            "meta": {
                "theta_deg": _round(theta, precision),
                "torque": 0.0,
                "direction": "none",
                "degenerate": True,
            },
        }
    else:
        span_rad = math.radians(theta)
        steps = max(2, min(segments, max(2, int(math.ceil(abs(theta) / 7.5)))))
        arc_points = [
            _pt(x + radius * math.cos(span_rad * i / steps), y + radius * math.sin(span_rad * i / steps), precision)
            for i in range(steps + 1)
        ]
        direction = "ccw" if tau > tol else ("cw" if tau < -tol else "none")
        arc_curve = {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "rotation_arc",
            "kind": "arc",
            "closed": False,
            "active": True,
            "points": arc_points,
            "meta": {
                "theta_deg": _round(theta, precision),
                "torque": _round(tau, precision),
                "direction": direction,
                "radius_mm": _round(radius, precision),
                "degenerate": False,
            },
        }

    return [force_curve, arc_curve]


def _interp_edge(
    x0: float,
    y0: float,
    v0: float,
    x1: float,
    y1: float,
    v1: float,
    level: float,
) -> tuple[float, float]:
    dv = v1 - v0
    if dv == 0.0:
        t = 0.5
    else:
        t = (level - v0) / dv
        t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return (x0 + t * (x1 - x0), y0 + t * (y1 - y0))


def _chain_segments(
    segments: list[tuple[tuple[float, float], tuple[float, float]]],
    *,
    key_digits: int = 8,
) -> list[tuple[list[tuple[float, float]], bool]]:
    """Deterministically chain undirected line segments into ordered polylines."""
    if not segments:
        return []

    def pkey(pt: tuple[float, float]) -> tuple[float, float]:
        return (_zero_clean(round(pt[0], key_digits)), _zero_clean(round(pt[1], key_digits)))

    # Deduplicate zero-length segments and sort deterministically.
    cleaned: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for a, b in segments:
        if pkey(a) == pkey(b):
            continue
        ka, kb = pkey(a), pkey(b)
        cleaned.append((a, b) if ka <= kb else (b, a))
    cleaned.sort(key=lambda seg: (pkey(seg[0]), pkey(seg[1])))

    used = [False] * len(cleaned)
    adjacency: dict[tuple[float, float], list[int]] = {}
    for idx, (a, b) in enumerate(cleaned):
        adjacency.setdefault(pkey(a), []).append(idx)
        adjacency.setdefault(pkey(b), []).append(idx)

    def next_unused(key: tuple[float, float]) -> int | None:
        for idx in adjacency.get(key, ()):
            if not used[idx]:
                return idx
        return None

    chains: list[tuple[list[tuple[float, float]], bool]] = []
    for start_idx in range(len(cleaned)):
        if used[start_idx]:
            continue
        used[start_idx] = True
        a, b = cleaned[start_idx]
        chain = [a, b]

        # Extend forward.
        while True:
            nxt = next_unused(pkey(chain[-1]))
            if nxt is None:
                break
            used[nxt] = True
            s0, s1 = cleaned[nxt]
            if pkey(s0) == pkey(chain[-1]):
                chain.append(s1)
            else:
                chain.append(s0)

        # Extend backward.
        while True:
            nxt = next_unused(pkey(chain[0]))
            if nxt is None:
                break
            used[nxt] = True
            s0, s1 = cleaned[nxt]
            if pkey(s0) == pkey(chain[0]):
                chain.insert(0, s1)
            else:
                chain.insert(0, s0)

        closed = len(chain) >= 3 and pkey(chain[0]) == pkey(chain[-1])
        if closed:
            chain[-1] = chain[0]
        chains.append((chain, closed))

    return chains


# Marching squares lookup keyed by 4-bit mask (bit0=BL, bit1=BR, bit2=TR, bit3=TL).
# Edges: 0=bottom(BL-BR), 1=right(BR-TR), 2=top(TL-TR), 3=left(BL-TL).
_MS_TABLE: dict[int, tuple[tuple[int, int], ...]] = {
    0: (),
    1: ((3, 0),),
    2: ((0, 1),),
    3: ((3, 1),),
    4: ((1, 2),),
    5: ((3, 2), (0, 1)),
    6: ((0, 2),),
    7: ((3, 2),),
    8: ((2, 3),),
    9: ((2, 0),),
    10: ((0, 3), (1, 2)),
    11: ((2, 1),),
    12: ((1, 3),),
    13: ((1, 0),),
    14: ((0, 3),),
    15: (),
}


def extract_scalar_contours(
    grid_x: Sequence[float],
    grid_y: Sequence[float],
    values: Sequence[Sequence[float]],
    levels: Sequence[float],
    *,
    id_prefix: str = "potential_contour",
    precision: int = 4,
) -> list[dict[str, object]]:
    """Extract deterministic iso-contour polylines from a caller-supplied 2D scalar field."""
    _int_min(precision, "precision", 0)
    xs = [_finite(v, f"grid_x[{i}]") for i, v in enumerate(grid_x)]
    ys = [_finite(v, f"grid_y[{i}]") for i, v in enumerate(grid_y)]
    if len(xs) < 2 or len(ys) < 2:
        raise ValueError("grid_x and grid_y must each have at least 2 points")
    if any(xs[i] >= xs[i + 1] for i in range(len(xs) - 1)):
        raise ValueError("grid_x must be strictly increasing")
    if any(ys[i] >= ys[i + 1] for i in range(len(ys) - 1)):
        raise ValueError("grid_y must be strictly increasing")

    if len(values) != len(ys):
        raise ValueError(f"values must have {len(ys)} rows matching grid_y, got {len(values)}")
    grid_vals: list[list[float]] = []
    for iy, row in enumerate(values):
        if len(row) != len(xs):
            raise ValueError(f"values[{iy}] must have {len(xs)} columns matching grid_x, got {len(row)}")
        grid_vals.append([_finite(v, f"values[{iy}][{ix}]") for ix, v in enumerate(row)])

    level_vals = [_finite(lv, f"levels[{i}]") for i, lv in enumerate(levels)]
    if not level_vals:
        return []

    curves: list[dict[str, object]] = []
    for lv_idx, level in enumerate(level_vals):
        raw_segments: list[tuple[tuple[float, float], tuple[float, float]]] = []
        for iy in range(len(ys) - 1):
            y0, y1 = ys[iy], ys[iy + 1]
            row0, row1 = grid_vals[iy], grid_vals[iy + 1]
            for ix in range(len(xs) - 1):
                x0, x1 = xs[ix], xs[ix + 1]
                bl, br = row0[ix], row0[ix + 1]
                tl, tr = row1[ix], row1[ix + 1]
                mask = (
                    (1 if bl >= level else 0)
                    | (2 if br >= level else 0)
                    | (4 if tr >= level else 0)
                    | (8 if tl >= level else 0)
                )
                edges = _MS_TABLE[mask]
                if not edges:
                    continue
                edge_pts = {
                    0: _interp_edge(x0, y0, bl, x1, y0, br, level),
                    1: _interp_edge(x1, y0, br, x1, y1, tr, level),
                    2: _interp_edge(x0, y1, tl, x1, y1, tr, level),
                    3: _interp_edge(x0, y0, bl, x0, y1, tl, level),
                }
                for e_a, e_b in edges:
                    raw_segments.append((edge_pts[e_a], edge_pts[e_b]))

        chains = _chain_segments(raw_segments)
        if not chains:
            curves.append(
                {
                    "schema": RENDER_CURVE_SCHEMA,
                    "id": f"{id_prefix}_{lv_idx}",
                    "kind": "contour",
                    "closed": False,
                    "active": False,
                    "points": [],
                    "meta": {"level": _round(level, precision), "degenerate": True},
                }
            )
            continue

        for ch_idx, (chain, closed) in enumerate(chains):
            suffix = f"{lv_idx}" if len(chains) == 1 else f"{lv_idx}_{ch_idx}"
            curves.append(
                {
                    "schema": RENDER_CURVE_SCHEMA,
                    "id": f"{id_prefix}_{suffix}",
                    "kind": "contour",
                    "closed": closed,
                    "active": True,
                    "points": [_pt(px, py, precision) for px, py in chain],
                    "meta": {"level": _round(level, precision), "point_count": len(chain)},
                }
            )

    return curves


def magsafe_contour_rings(
    *,
    capture_radius_mm: float = DEFAULT_CAPTURE_RADIUS_MM,
    outer_radius_mm: float = DEFAULT_OUTER_RADIUS_MM,
    inner_radius_mm: float = DEFAULT_INNER_RADIUS_MM,
    contour_radii_mm: Sequence[float] = (),
    segments: int = 64,
    alignment_bar: bool = True,
    precision: int = 4,
) -> list[dict[str, object]]:
    """Build closed MagSafe ring, capture-zone, optional radial iso-ring, and alignment-bar polylines."""
    capture_r = _positive(capture_radius_mm, "capture_radius_mm")
    outer_r = _positive(outer_radius_mm, "outer_radius_mm")
    inner_r = _positive(inner_radius_mm, "inner_radius_mm")
    if inner_r >= outer_r:
        raise ValueError("inner_radius_mm must be < outer_radius_mm")
    seg_count = _int_min(segments, "segments", 8)
    _int_min(precision, "precision", 0)

    curves: list[dict[str, object]] = [
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "magnet_ring_outer",
            "kind": "ring",
            "closed": True,
            "active": True,
            "points": _circle_points(0.0, 0.0, outer_r, seg_count, precision),
            "meta": {"radius_mm": _round(outer_r, precision)},
        },
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "magnet_ring_inner",
            "kind": "ring",
            "closed": True,
            "active": True,
            "points": _circle_points(0.0, 0.0, inner_r, seg_count, precision),
            "meta": {"radius_mm": _round(inner_r, precision)},
        },
        {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "capture_zone_ring",
            "kind": "capture_zone",
            "closed": True,
            "active": True,
            "points": _circle_points(0.0, 0.0, capture_r, seg_count, precision),
            "meta": {"radius_mm": _round(capture_r, precision)},
        },
    ]

    for idx, radius in enumerate(contour_radii_mm):
        cr = _positive(radius, f"contour_radii_mm[{idx}]")
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": f"potential_contour_ring_{idx}",
                "kind": "contour",
                "closed": True,
                "active": True,
                "points": _circle_points(0.0, 0.0, cr, seg_count, precision),
                "meta": {"radius_mm": _round(cr, precision)},
            }
        )

    if alignment_bar:
        half_w = _round((outer_r - inner_r) * 0.5, precision)
        y_top = -(outer_r + 3.0)
        y_bottom = y_top - 10.0
        bar_pts = [
            _pt(-half_w, y_top, precision),
            _pt(half_w, y_top, precision),
            _pt(half_w, y_bottom, precision),
            _pt(-half_w, y_bottom, precision),
            _pt(-half_w, y_top, precision),
        ]
        curves.append(
            {
                "schema": RENDER_CURVE_SCHEMA,
                "id": "alignment_bar",
                "kind": "alignment_bar",
                "closed": True,
                "active": True,
                "points": bar_pts,
                "meta": {"center_y_mm": _round(0.5 * (y_top + y_bottom), precision)},
            }
        )

    return curves


def magsafe_snap_ripple_curve(
    *,
    center_x_mm: float = 0.0,
    center_y_mm: float = 0.0,
    base_radius_mm: float = 25.0,
    progress: float = 0.0,
    amplitude_mm: float = 3.0,
    wave_cycles: int = 3,
    samples: int = 72,
    active: bool = True,
    precision: int = 4,
) -> dict[str, object]:
    """Generate a closed radial snap-ripple waveform path (empty inactive curve when finished)."""
    cx = _finite(center_x_mm, "center_x_mm")
    cy = _finite(center_y_mm, "center_y_mm")
    base_r = _positive(base_radius_mm, "base_radius_mm")
    prog = _finite(progress, "progress")
    if prog < 0.0 or prog > 1.0:
        raise ValueError(f"progress must be in [0.0, 1.0], got {progress!r}")
    amp = _non_negative(amplitude_mm, "amplitude_mm")
    cycles = _int_min(wave_cycles, "wave_cycles", 1)
    sample_count = _int_min(samples, "samples", 12)
    _int_min(precision, "precision", 0)

    if not active or prog >= 1.0 or amp == 0.0:
        return {
            "schema": RENDER_CURVE_SCHEMA,
            "id": "snap_ripple",
            "kind": "ripple",
            "closed": False,
            "active": False,
            "points": [],
            "meta": {"progress": _round(prog, precision), "degenerate": True},
        }

    decay = 1.0 - prog
    expansion = base_r + prog * (base_r * 0.45)
    points: list[list[float]] = []
    for i in range(sample_count):
        angle = math.tau * i / sample_count
        radius = expansion + amp * decay * math.sin(cycles * angle - prog * math.tau)
        points.append(_pt(cx + radius * math.cos(angle), cy + radius * math.sin(angle), precision))
    points.append(list(points[0]))

    return {
        "schema": RENDER_CURVE_SCHEMA,
        "id": "snap_ripple",
        "kind": "ripple",
        "closed": True,
        "active": True,
        "points": points,
        "meta": {
            "progress": _round(prog, precision),
            "wave_cycles": cycles,
            "amplitude_mm": _round(amp * decay, precision),
            "degenerate": False,
        },
    }


def build_magsafe_render_curves(
    *,
    observations: Iterable[dict[str, object]] = (),
    current_state: dict[str, object] | None = None,
    scalar_field: dict[str, object] | None = None,
    capture_radius_mm: float = DEFAULT_CAPTURE_RADIUS_MM,
    outer_radius_mm: float = DEFAULT_OUTER_RADIUS_MM,
    inner_radius_mm: float = DEFAULT_INNER_RADIUS_MM,
    contour_radii_mm: Sequence[float] = (),
    ripple: dict[str, object] | None = None,
    precision: int = 4,
) -> dict[str, object]:
    """Assemble the unified render.curve/1 payload for the MagSafe simulation view."""
    curves: list[dict[str, object]] = []
    curves.extend(
        magsafe_contour_rings(
            capture_radius_mm=capture_radius_mm,
            outer_radius_mm=outer_radius_mm,
            inner_radius_mm=inner_radius_mm,
            contour_radii_mm=contour_radii_mm,
            precision=precision,
        )
    )

    if scalar_field is not None:
        if not isinstance(scalar_field, dict):
            raise ValueError("scalar_field must be a dict")
        curves.extend(
            extract_scalar_contours(
                scalar_field["grid_x"],  # type: ignore[arg-type]
                scalar_field["grid_y"],  # type: ignore[arg-type]
                scalar_field["values"],  # type: ignore[arg-type]
                scalar_field["levels"],  # type: ignore[arg-type]
                precision=precision,
            )
        )

    curves.append(magsafe_trajectory_curve(observations, precision=precision))

    if current_state is not None:
        if not isinstance(current_state, dict):
            raise ValueError("current_state must be a dict")
        curves.extend(
            magsafe_force_and_torque_curves(
                x_mm=current_state.get("x_mm", 0.0),  # type: ignore[arg-type]
                y_mm=current_state.get("y_mm", 0.0),  # type: ignore[arg-type]
                fx=current_state.get("fx", 0.0),  # type: ignore[arg-type]
                fy=current_state.get("fy", 0.0),  # type: ignore[arg-type]
                theta_deg=current_state.get("theta_deg", 0.0),  # type: ignore[arg-type]
                torque=current_state.get("torque", 0.0),  # type: ignore[arg-type]
                precision=precision,
            )
        )

    if ripple is not None:
        if not isinstance(ripple, dict):
            raise ValueError("ripple must be a dict")
        curves.append(magsafe_snap_ripple_curve(**ripple, precision=precision))  # type: ignore[arg-type]

    return {
        "schema": RENDER_CURVE_SCHEMA,
        "model": "magsafe",
        "units": {"length": "mm", "angle": "deg", "time": "s"},
        "curves": curves,
    }
