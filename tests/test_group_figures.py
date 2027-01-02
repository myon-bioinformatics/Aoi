"""Unit tests for DRAgoWing dragolib.group_figures."""

from __future__ import annotations

import json
import math
import pytest

from dragolib.group_figures import (
    RENDER_CURVE_SCHEMA,
    complex_orbit_curves,
    nattrans_prism_curves,
    render_group_svg,
    roots_of_unity_curves,
)


def test_roots_of_unity_curves_and_determinism():
    hex_pts = [(math.cos(math.tau * k / 6), math.sin(math.tau * k / 6)) for k in range(6)]
    b1 = roots_of_unity_curves(hex_pts, order=6)
    b2 = roots_of_unity_curves(hex_pts, order=6)
    assert json.dumps(b1, sort_keys=True) == json.dumps(b2, sort_keys=True)
    assert b1["schema"] == RENDER_CURVE_SCHEMA
    by_id = {c["id"]: c for c in b1["curves"]}
    assert by_id["unit_circle"]["closed"] is True
    assert by_id["orbit_polygon"]["closed"] is True
    assert len(by_id["orbit_polygon"]["points"]) == 7

    empty = roots_of_unity_curves([])
    assert empty["schema"] == RENDER_CURVE_SCHEMA
    assert len(empty["curves"]) == 1


def test_complex_orbit_curves_and_empty_safety():
    obs = [
        {"step": 0, "z": [[1.0, 0.0], [0.0, 0.5]]},
        {"step": 1, "z": [[0.0, 0.5], [0.5, 0.866]]},
        {"step": 2, "z": [[-1.0, 0.0], [0.0, -0.5]]},
    ]
    bundle = complex_orbit_curves(obs, axis_index=0)
    assert bundle["schema"] == RENDER_CURVE_SCHEMA
    traj = next(c for c in bundle["curves"] if c["kind"] == "trajectory")
    assert traj["active"] is True and len(traj["points"]) == 3

    empty = complex_orbit_curves([])
    empty_traj = next(c for c in empty["curves"] if c["kind"] == "trajectory")
    assert empty_traj["active"] is False and empty_traj["points"] == []


def test_nattrans_prism_curves_and_svg_hygiene():
    prism = {
        "nodes": [
            {"id": "F:X", "xyz": [0.0, 0.0, 0.0]},
            {"id": "G:X", "xyz": [0.0, 0.0, 1.0]},
        ],
        "edges": [
            {"kind": "component", "from": "F:X", "to": "G:X", "label": "h"},
            {"kind": "F", "from": "F:X", "to": "F:X", "label": "g"},
            {"kind": "G", "from": "G:X", "to": "G:X", "label": "hgh-1"},
        ],
        "squares": [{"commutes": True}],
    }
    bundle = nattrans_prism_curves(prism)
    assert bundle["schema"] == RENDER_CURVE_SCHEMA
    assert bundle["meta"]["square_count"] == 1
    svg = render_group_svg(bundle, title='Natural <Transform> "η"')
    assert 'role="img"' in svg
    assert 'aria-label="Natural &lt;Transform&gt; &quot;η&quot;"' in svg
    assert 'fill="none"' in svg
    assert svg.count("<polyline") == 3
    assert svg.count('fill="none"') == 3


def test_invalid_inputs_rejected():
    with pytest.raises(ValueError):
        roots_of_unity_curves([(1.0, math.nan)])
    with pytest.raises(ValueError):
        complex_orbit_curves([{"step": 0, "z": [[1.0, 0.0]]}], axis_index=2)
    with pytest.raises(ValueError):
        render_group_svg({"schema": "wrong/1", "curves": []})
    with pytest.raises(ValueError):
        render_group_svg({"schema": RENDER_CURVE_SCHEMA, "curves": []}, width=10)
