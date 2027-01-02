"""Unit tests for DRAgoWing dragolib.magsafe_curves (#353)."""

from __future__ import annotations

import json
import math
import pytest

from dragolib.magsafe_curves import (
    RENDER_CURVE_SCHEMA,
    build_magsafe_render_curves,
    extract_scalar_contours,
    magsafe_contour_rings,
    magsafe_force_and_torque_curves,
    magsafe_snap_ripple_curve,
    magsafe_trajectory_curve,
)


def _radial_grid(size: int = 15, span: float = 10.0):
    coords = [-span + (2.0 * span * i) / (size - 1) for i in range(size)]
    values = [[x * x + y * y for x in coords] for y in coords]
    return coords, coords, values


def test_deterministic_json_output():
    obs = [
        {"t": 0.0, "x_mm": 10.0, "y_mm": 2.0, "theta_deg": 35.0, "potential": -0.4, "state": "capturing"},
        {"t": 0.1, "x_mm": 4.0, "y_mm": 0.8, "theta_deg": 12.0, "potential": -0.9, "state": "capturing"},
        {"t": 0.25, "x_mm": 0.0, "y_mm": 0.0, "theta_deg": 0.0, "potential": -1.35, "state": "snapped"},
    ]
    gx, gy, vals = _radial_grid()
    kwargs = dict(
        observations=obs,
        current_state={"x_mm": 4.0, "y_mm": 0.8, "fx": -1.2, "fy": -0.24, "theta_deg": 12.0, "torque": -0.07},
        scalar_field={"grid_x": gx, "grid_y": gy, "values": vals, "levels": [9.0, 36.0]},
        contour_radii_mm=(9.0, 14.0),
        ripple={"progress": 0.2, "active": True},
    )
    first = json.dumps(build_magsafe_render_curves(**kwargs), sort_keys=True)
    second = json.dumps(build_magsafe_render_curves(**kwargs), sort_keys=True)
    assert first == second

    parsed = json.loads(first)
    assert parsed["schema"] == RENDER_CURVE_SCHEMA
    assert parsed["model"] == "magsafe"
    assert all(curve["schema"] == RENDER_CURVE_SCHEMA for curve in parsed["curves"])


def test_empty_and_snapped_stationary_states_are_safe():
    empty_traj = magsafe_trajectory_curve([])
    assert empty_traj["schema"] == RENDER_CURVE_SCHEMA
    assert empty_traj["active"] is False
    assert empty_traj["points"] == []
    assert empty_traj["meta"]["degenerate"] is True

    single_traj = magsafe_trajectory_curve([{"x_mm": 0.0, "y_mm": 0.0, "state": "snapped"}])
    assert single_traj["active"] is False
    assert single_traj["meta"]["arc_length_mm"] == 0.0

    force, arc = magsafe_force_and_torque_curves(x_mm=0.0, y_mm=0.0, fx=0.0, fy=0.0, theta_deg=0.0, torque=0.0)
    assert force["active"] is False and force["points"] == [] and force["meta"]["degenerate"] is True
    assert arc["active"] is False and arc["points"] == [] and arc["meta"]["degenerate"] is True

    payload = build_magsafe_render_curves(
        observations=[],
        current_state={"x_mm": 0.0, "y_mm": 0.0, "fx": 0.0, "fy": 0.0, "theta_deg": 0.0, "torque": 0.0},
        ripple={"progress": 1.0, "active": True},
    )
    assert payload["schema"] == RENDER_CURVE_SCHEMA
    by_id = {c["id"]: c for c in payload["curves"]}
    assert by_id["force_vector"]["active"] is False
    assert by_id["rotation_arc"]["active"] is False
    assert by_id["snap_ripple"]["active"] is False
    assert by_id["snap_trajectory"]["active"] is False


def test_active_force_vector_and_rotation_arc_geometry():
    force, arc = magsafe_force_and_torque_curves(
        x_mm=3.0,
        y_mm=4.0,
        fx=-3.0,
        fy=-4.0,
        theta_deg=30.0,
        torque=-0.15,
        force_scale=2.0,
        arc_radius_mm=10.0,
    )
    assert force["active"] is True
    assert force["points"] == [[3.0, 4.0], [-3.0, -4.0]]
    assert force["meta"]["magnitude"] == 5.0
    assert len(force["meta"]["arrow_wings"]) == 2

    assert arc["active"] is True
    assert arc["meta"]["direction"] == "cw"
    assert arc["points"][0] == [13.0, 4.0]
    assert math.isclose(arc["points"][-1][0], 3.0 + 10.0 * math.cos(math.radians(30.0)), abs_tol=1e-3)
    assert math.isclose(arc["points"][-1][1], 4.0 + 10.0 * math.sin(math.radians(30.0)), abs_tol=1e-3)


def test_scalar_contours_extract_closed_rings_and_handle_out_of_range():
    gx, gy, vals = _radial_grid(size=21, span=10.0)
    curves = extract_scalar_contours(gx, gy, vals, [25.0, 500.0])
    active_c = [c for c in curves if c["meta"]["level"] == 25.0]
    assert len(active_c) == 1
    assert active_c[0]["active"] is True
    assert active_c[0]["closed"] is True
    assert active_c[0]["points"][0] == active_c[0]["points"][-1]
    for px, py in active_c[0]["points"]:
        assert 4.5 <= math.hypot(px, py) <= 5.5

    inactive_c = [c for c in curves if c["meta"]["level"] == 500.0]
    assert len(inactive_c) == 1
    assert inactive_c[0]["active"] is False
    assert inactive_c[0]["points"] == []


def test_contour_rings_and_ripple_closure():
    rings = magsafe_contour_rings(contour_radii_mm=(10.0, 15.0))
    ids = {c["id"] for c in rings}
    assert {"magnet_ring_outer", "magnet_ring_inner", "capture_zone_ring", "alignment_bar"}.issubset(ids)
    for curve in rings:
        assert curve["schema"] == RENDER_CURVE_SCHEMA
        assert curve["closed"] is True
        assert curve["points"][0] == curve["points"][-1]

    ripple_on = magsafe_snap_ripple_curve(progress=0.3, active=True)
    assert ripple_on["active"] is True and ripple_on["closed"] is True
    assert ripple_on["points"][0] == ripple_on["points"][-1]

    ripple_done = magsafe_snap_ripple_curve(progress=1.0, active=True)
    assert ripple_done["active"] is False and ripple_done["points"] == []

    ripple_off = magsafe_snap_ripple_curve(progress=0.2, active=False)
    assert ripple_off["active"] is False and ripple_off["points"] == []


def test_alignment_bar_clears_outer_ring():
    for outer_r, inner_r in ((27.5, 22.5), (30.0, 20.0)):
        rings = magsafe_contour_rings(outer_radius_mm=outer_r, inner_radius_mm=inner_r)
        bar = next(curve for curve in rings if curve["id"] == "alignment_bar")
        ys = [point[1] for point in bar["points"]]
        assert max(ys) == -(outer_r + 3.0)
        assert min(ys) == -(outer_r + 13.0)
        assert all(y < -outer_r for y in ys)


def test_invalid_inputs_rejected():
    with pytest.raises(ValueError):
        magsafe_trajectory_curve([{"x_mm": math.nan, "y_mm": 0.0}])
    with pytest.raises(ValueError):
        magsafe_trajectory_curve([{"x_mm": True, "y_mm": 0.0}])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        magsafe_contour_rings(outer_radius_mm=20.0, inner_radius_mm=20.0)
    with pytest.raises(ValueError):
        magsafe_contour_rings(segments=4)
    with pytest.raises(ValueError):
        magsafe_snap_ripple_curve(progress=1.1)
    with pytest.raises(ValueError):
        extract_scalar_contours([0.0, 0.0], [0.0, 1.0], [[0.0, 0.0], [1.0, 1.0]], [0.5])
    with pytest.raises(ValueError):
        extract_scalar_contours([0.0, 1.0], [0.0, 1.0], [[0.0, math.inf], [1.0, 1.0]], [0.5])
