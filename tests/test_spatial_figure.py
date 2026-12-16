"""Anchor-based 2D and 3D spatial figures through existing Plotly/SVG/Markdown paths."""
import json
import unittest
from unittest.mock import patch

import dragowing as dw

from dragowing import (
    figure_fence_html,
    figure_fence_spec,
    figure_fence_text,
    figure_markdown,
    figure_svg,
    spatial_figure,
)


class SpatialFigureTests(unittest.TestCase):
    def test_2d_anchors_offsets_bezier_polygon_and_circle_svg(self):
        anchors = {"O": [0, 0], "A": [4, 0], "B": [4, 3]}
        elements = [
            {"type": "polygon", "points": ["O", "A", "B"], "name": "三角形", "color": "#2f81f7"},
            {"type": "bezier", "points": ["O", {"anchor": "O", "offset": [1, 3]}, "B"],
             "steps": 10, "name": "曲線", "dash": "dash", "color": "#d94f3d"},
            {"type": "circle", "center": {"anchor": "A", "offset": [-1, 1]},
             "rx": 0.5, "steps": 12, "name": "円", "fill": True, "fillcolor": "#2c9e6b"},
        ]
        spec = spatial_figure(anchors, elements, title="空間配置", x_title="X (m)", y_title="Y (m)")
        self.assertEqual(len(spec["data"]), 4)
        poly, bezier, circle, anchor_trace = spec["data"]
        self.assertEqual(poly["fill"], "toself")
        self.assertEqual((poly["x"][0], poly["y"][0]), (poly["x"][-1], poly["y"][-1]))
        self.assertEqual(len(bezier["x"]), 11)
        self.assertEqual((bezier["x"][0], bezier["y"][0]), (0.0, 0.0))
        self.assertEqual((bezier["x"][-1], bezier["y"][-1]), (4.0, 3.0))
        self.assertEqual(len(circle["x"]), 13)
        self.assertEqual(anchor_trace["ids"], ["O", "A", "B"])
        self.assertEqual(spec["layout"]["yaxis"]["scaleanchor"], "x")
        self.assertEqual(spec["layout"]["yaxis"]["scaleratio"], 1)

        svg = figure_svg(spec).decode("utf-8")
        self.assertIn("<svg", svg)
        self.assertIn("空間配置", svg)
        json.dumps(spec, allow_nan=False)

    def test_3d_spatial_figure_and_fence_round_trip(self):
        anchors = {"start": [0, 0, 0], "mid": [1, 2, 1], "end": [3, 1, 4]}
        elements = [
            {"type": "polyline", "points": ["start", "end"], "name": "直線"},
            {"type": "bezier", "points": ["start", "mid", "end"], "steps": 8, "name": "軌道"},
        ]
        spec = spatial_figure(anchors, elements, dims=3, title="3D空間")
        self.assertEqual(spec["data"][0]["type"], "scatter3d")
        self.assertEqual(spec["layout"]["scene"]["aspectmode"], "data")

        body_3d = "\n".join(figure_markdown("spatial", anchors=anchors, elements=elements, dims=3).splitlines()[1:-1])
        self.assertEqual(figure_fence_spec(body_3d), spatial_figure(anchors, elements, dims=3))
        with self.assertRaisesRegex(ValueError, "3D"):
            figure_fence_html(body_3d)

        body_2d = "\n".join(figure_markdown(
            "spatial",
            anchors={"P": [0, 0], "Q": [2, 1]},
            elements=[{"type": "line", "points": ["P", "Q"], "name": "線分"}],
        ).splitlines()[1:-1])
        html = figure_fence_html(body_2d)
        self.assertIn("<figure class=\"dragowing-figure\">", html)
        self.assertIn("image/svg+xml;base64,", html)
        text = figure_fence_text(body_2d)
        self.assertIn("P | 0, 0", text)
        self.assertIn("- 線分 (line)", text)

    def test_terminal_paths_keep_provider_coordinates_and_axes_in_order(self):
        anchors = {"入口": [4, 0, 2], "出口": [-1, 0, -1]}
        elements = [
            {"type": "polyline", "points": ["入口", "入口", "出口"], "name": "流路"},
            {"type": "bezier", "points": ["入口", {"anchor": "入口", "offset": [-2, 1, -1]},
                                           "出口"], "steps": 4, "name": "軌道"},
        ]
        args = dict(anchors=anchors, elements=elements, dims=3, show_anchors=False,
                    x_title="距離 (m)", y_title="幅 (m)", z_title="高さ (m)")
        source = "\n".join(figure_markdown("spatial", **args).splitlines()[1:-1])
        spec = figure_fence_spec(source)
        owner = dw._spatial_geometry()
        expected = owner.spatial_paths(anchors, [
            {k: v for k, v in el.items() if k != "name"} for el in elements], dims=3)["paths"]
        with patch.object(owner, "spatial_paths", wraps=owner.spatial_paths) as provider:
            lines = figure_fence_text(source).splitlines()
        self.assertEqual(provider.call_count, 1)
        for el, trace, points in zip(elements, spec["data"], expected, strict=True):
            self.assertEqual(list(zip(trace["x"], trace["y"], trace["z"])), points)
            start = lines.index(f"- {el['name']} ({el['type']})")
            self.assertEqual(lines[start + 1], "# | 距離 (m) | 幅 (m) | 高さ (m)")
            self.assertEqual(lines[start + 2:start + 2 + len(points)], [
                " | ".join(map(str, (i, *point))) for i, point in enumerate(points)])
        with self.assertRaisesRegex(ValueError, "3D"):
            figure_fence_html(source)

    def test_spatial_figure_delegates_compact_geometry_and_owns_only_render_style(self):
        anchors = {"O": [0, 0], "A": [4, 0], "B": [4, 3]}
        geometry = [
            {"type": "line", "points": ["O", "A"]},
            {"type": "bezier", "points": ["O", [1, 3], "B"], "steps": 16},
            {"type": "ellipse", "center": "A", "rx": 1, "ry": 2, "steps": 24},
        ]
        elements = [{**el, "name": "描画", "color": "#2f81f7", "width": 3} for el in geometry]
        owner = dw._spatial_geometry()
        self.assertTrue(owner.__file__.endswith("spatial_paths.py"))
        expected = owner.spatial_paths(anchors, geometry)["paths"]
        with patch.object(owner, "spatial_paths", wraps=owner.spatial_paths) as provider:
            figure = spatial_figure(anchors, elements, show_anchors=False)
        provider.assert_called_once_with(anchors, geometry, dims=2)
        for trace, path in zip(figure["data"], expected, strict=True):
            self.assertEqual(list(zip(trace["x"], trace["y"])), path)
            self.assertEqual(trace["line"]["width"], 3)
            self.assertEqual(trace["line"]["color"], "#2f81f7")
        self.assertEqual(expected[-1][0], expected[-1][-1])

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            spatial_figure({}, ())
        with self.assertRaises(ValueError):
            spatial_figure({"A": [0, 0]}, [], dims=4)
        with self.assertRaises(ValueError):
            spatial_figure({"A": [0, float("nan")]}, [])
        with self.assertRaises(ValueError):
            spatial_figure({"A": [True, 0]}, [])
        with self.assertRaises(ValueError):
            spatial_figure({"A": [0, 0]}, [{"type": "polyline", "points": ["A", "MISSING"]}])
        with self.assertRaises(ValueError):
            spatial_figure({"A": [0, 0, 0]}, [{"type": "circle", "center": "A", "rx": 1}], dims=3)
        with self.assertRaises(ValueError):
            spatial_figure({"A": [0, 0, 0]}, [{"type": "polygon", "points": ["A", [1, 0, 0], [0, 1, 0]], "fill": True}], dims=3)
        with self.assertRaises(ValueError):
            spatial_figure({"A": [0, 0]}, [{"type": "line", "points": ["A", [1, 0]], "unknown": 1}])
        with self.assertRaises(ValueError):
            spatial_figure({"A": [0, 0]}, [{"type": "bezier", "points": ["A", [1, 0]], "steps": 1}])
        with self.assertRaises(ValueError):
            spatial_figure({"A": [0, 0]}, [{"type": "ellipse", "center": "A", "rx": -1}])


if __name__ == "__main__":
    unittest.main()
