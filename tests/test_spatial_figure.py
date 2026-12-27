"""Anchor-based 2D and 3D spatial figures through existing Plotly/SVG/Markdown paths."""
import json
import unittest
from itertools import product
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
    def test_fixed_channel_and_synchronized_paths(self):
        channel = [[0, 0, 2], [4, 0, 0]]
        a, b = [[0, 0, 2], [1, 0, 1.5]], [[1, 0, 1.5], [2, 0.25, 1]]
        elements = [dict(type="polyline", name=n, points=p)
                    for n, p in [("樋", channel), ("水", a), ("麺", b)]]
        for unit, reverse_first, reverse_last in product(("s", "turn"), (False, True), (False, True)):
            with self.subTest(unit=unit, reverse_first=reverse_first, reverse_last=reverse_last):
                timeline = [
                    dict(label=f"0 {unit}", paths={"麺": b, "水": a} if reverse_first else {"水": a, "麺": b}),
                    dict(label=f"1 {unit}・流速 1 m/s・流量 2 L/s",
                         paths={"麺": a, "水": b} if reverse_last else {"水": b, "麺": a}),
                ]
                args = dict(dims=3, elements=elements, timeline=timeline)
                spec = spatial_figure(**args)
                steps = spec["layout"]["sliders"][0]["steps"]
                for step, frame in zip(steps, timeline, strict=True):
                    update, indices = step["args"]
                    self.assertEqual(indices, [2, 1] if reverse_first else [1, 2])
                    self.assertEqual(step["label"], frame["label"])
                    for k, axis in enumerate("xyz"):
                        expected = [[point[k] for point in frame["paths"][elements[j]["name"]]]
                                    for j in indices]
                        self.assertEqual(update[axis], expected)
                        self.assertEqual(spec["data"][0][axis], [point[k] for point in channel])
                self.assertLess(spec["layout"]["scene"]["zaxis"]["range"][0], 0)
                source = json.dumps(dict(kind="spatial", args=args))
                self.assertEqual(figure_fence_spec(source), spec)
                self.assertIn(timeline[1]["label"], figure_fence_text(source))

        initial = dict(label="0 s", paths={"水": a, "麺": b})
        for case, paths in (
            ("missing", {"水": a}),
            ("dimension", {"水": a, "麺": [[0, 0], [1, 1]]}),
            ("substitution", {"水": a, "樋": b}),
            ("extra", {"水": a, "麺": b, "樋": channel}),
            ("empty", {}),
        ):
            frames = [initial, dict(label="1 s", paths=paths)]
            with self.subTest(case=case), self.assertRaises(ValueError):
                spatial_figure(dims=3, elements=elements, timeline=frames)

    def test_timeline_terminal_uses_resolved_coordinates_not_raw_anchors(self):
        anchors = {"入口": [0, 0, 2], "出口": [4, 0, 0]}
        initial = ["入口", {"anchor": "入口", "offset": [1, 0, -0.5]}]
        moved = [{"anchor": "出口", "offset": [-1, 0, 0.5]}, "出口"]
        args = dict(dims=3, anchors=anchors, elements=[
            dict(type="polyline", name="樋", points=["入口", "出口"]),
            dict(type="polyline", name="水", points=initial)],
            x_title="距離 (m)", y_title="幅 (m)", z_title="高さ (m)",
            timeline=[dict(label="0 turn", paths={"水": initial}),
                      dict(label="1 turn", paths={"水": moved})])
        source = json.dumps(dict(kind="spatial", args=args))
        spec = figure_fence_spec(source)
        text = figure_fence_text(source)
        self.assertIn("観測 | 系列 | # | 距離 (m) | 幅 (m) | 高さ (m)", text)
        self.assertIn("1 turn | 水 | 0 | 3.0 | 0.0 | 0.5", text)
        self.assertIn("1 turn | 水 | 1 | 4.0 | 0.0 | 0.0", text)
        self.assertEqual(spec["layout"]["sliders"][0]["steps"][1]["args"][1], [1])
        self.assertEqual(spec["data"][0]["x"], [0.0, 4.0])
        self.assertNotIn("offset", text)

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

    def test_2d_anchor_names_are_not_cut_by_the_plot_area(self):
        """🏷️ The topmost anchor's name stands above the plot area's edge: its marker and text are outside the clip
        (plotly's cliponaxis false), the shapes stay clipped, and every name is inside the image."""
        import re
        spec = spatial_figure({"頂点A": [2, 3], "B": [0, 0], "C": [4, 0]},
                              [{"type": "polygon", "points": ["頂点A", "B", "C"]}], title="三角形")
        self.assertIs(spec["data"][-1]["cliponaxis"], False)
        svg = figure_svg(spec).decode("utf-8")
        top = float(re.search(r'<clipPath id="[^"]*"><rect x="[^"]*" y="([^"]*)"', svg)[1])
        inside, _, outside = svg.partition("頂点A</text>")
        self.assertTrue(outside)
        self.assertEqual(len(re.findall("<g[ >]", inside)), inside.count("</g>"))   # the name is in no clipped group
        y, size = map(float, re.findall(r'<text x="[^"]*" y="([^"]*)"[^>]*font-size="([^"]*)"[^>]*>$', inside)[0])
        self.assertLess(y, top + size)          # it would have been cut
        self.assertGreater(y - size / 2, 0)     # and it is whole inside the image
        self.assertNotIn("cliponaxis", spatial_figure({"A": [0, 0, 0], "B": [1, 1, 1]},
                                                      [{"type": "line", "points": ["A", "B"]}], dims=3)["data"][-1])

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
        self.assertIn('<figure class="dragowing-figure"><svg style="max-width:100%;height:auto" role="img" ', html)
        text = figure_fence_text(body_2d)
        self.assertIn("P | 0, 0", text)
        self.assertIn("- 線分 (line)", text)

    def test_3d_aspect_and_legend_orientation_flow_through_fence_and_terminal(self):
        import math
        turns = [i * 4 * math.pi / 8 for i in range(9)]
        helix = [[math.cos(t), math.sin(t), t] for t in turns]
        args = dict(dims=3, show_anchors=False, x_title="cos θ", y_title="sin θ", z_title="θ",
                    elements=[dict(type="polyline", name="螺旋", points=helix, color="#2f81f7", width=5)],
                    aspect={"x": 1, "y": 1, "z": 1.6}, legend_orientation="h")
        spec = spatial_figure(**args)
        scene = spec["layout"]["scene"]
        self.assertEqual(scene["aspectmode"], "manual")
        self.assertEqual(scene["aspectratio"], {"x": 1.0, "y": 1.0, "z": 1.6})
        self.assertEqual(spec["layout"]["legend"], {"orientation": "h"})
        self.assertEqual(spec["data"][0]["z"], [p[2] for p in helix])
        default = spatial_figure(**{k: v for k, v in args.items() if k not in ("aspect", "legend_orientation")})
        self.assertEqual(default["layout"]["scene"]["aspectmode"], "data")
        self.assertNotIn("aspectratio", default["layout"]["scene"])
        self.assertNotIn("legend", default["layout"])
        source = "\n".join(figure_markdown("spatial", **args).splitlines()[1:-1])
        self.assertEqual(figure_fence_spec(source), spec)
        text = figure_fence_text(source)
        self.assertIn("- 螺旋 (polyline)", text)
        self.assertIn("# | cos θ | sin θ | θ", text)
        with self.assertRaisesRegex(ValueError, "3D"):
            figure_fence_html(source)
        # 2D keeps its equal scale; a horizontal legend is a Plotly hint the static SVG may ignore
        flat = spatial_figure(elements=[dict(type="line", points=[[0, 0], [1, 1]], name="a"),
                                        dict(type="line", points=[[0, 1], [1, 0]], name="b")],
                              legend_orientation="h")
        self.assertIn("<svg", figure_svg(flat).decode("utf-8"))
        line3 = [dict(type="polyline", points=[[0, 0, 0], [1, 1, 1]])]
        for case, dims, extra in (
            ("2d-aspect", 2, dict(aspect={"x": 1, "y": 1, "z": 1})),
            ("missing-axis", 3, dict(aspect={"x": 1, "y": 1})),
            ("extra-axis", 3, dict(aspect={"x": 1, "y": 1, "z": 1, "w": 1})),
            ("zero", 3, dict(aspect={"x": 1, "y": 0, "z": 1})),
            ("negative", 3, dict(aspect={"x": 1, "y": 1, "z": -1.6})),
            ("nan", 3, dict(aspect={"x": 1, "y": 1, "z": float("nan")})),
            ("boolean", 3, dict(aspect={"x": True, "y": 1, "z": 1})),
            ("text", 3, dict(aspect={"x": "1", "y": 1, "z": 1})),
            ("list", 3, dict(aspect=[1, 1, 1.6])),
            ("legend", 3, dict(legend_orientation="horizontal")),
        ):
            elements = line3 if dims == 3 else [dict(type="line", points=[[0, 0], [1, 1]])]
            with self.subTest(case=case), self.assertRaises(ValueError):
                spatial_figure(elements=elements, dims=dims, **extra)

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

    def test_polygon_style_boundaries(self):
        for opacity, width in product((0, 1), (0.25, 2)):
            with self.subTest(opacity=opacity, width=width):
                polygon = dict(type="polygon", points=[[0, 0], [1, 0], [0, 1]],
                               opacity=opacity, width=width)
                trace = spatial_figure(elements=[polygon])["data"][0]
                self.assertEqual(trace["opacity"], opacity)
                self.assertEqual(trace["line"]["width"], width)

    def test_invalid_inputs_are_rejected(self):
        origin = {"A": [0, 0]}
        origin3 = {"A": [0, 0, 0]}
        line = dict(type="line", points=["A", [1, 0]])
        for case, anchors, elements, dims in (
            ("empty", {}, (), 2),
            ("dimension", origin, [], 4),
            ("nan", {"A": [0, float("nan")]}, [], 2),
            ("boolean", {"A": [True, 0]}, [], 2),
            ("unknown-anchor", origin, [dict(type="polyline", points=["A", "MISSING"])], 2),
            ("3d-circle", origin3, [dict(type="circle", center="A", rx=1)], 3),
            ("3d-fill", origin3, [dict(type="polygon", points=["A", [1, 0, 0], [0, 1, 0]], fill=True)], 3),
            ("unknown-key", origin, [dict(line, unknown=1)], 2),
            ("few-steps", origin, [dict(line, type="bezier", steps=1)], 2),
            ("negative-radius", origin, [dict(type="ellipse", center="A", rx=-1)], 2),
            ("zero-width", origin, [dict(line, width=0)], 2),
            ("negative-opacity", origin, [dict(line, opacity=-0.01)], 2),
            ("excess-opacity", origin, [dict(line, opacity=1.01)], 2),
        ):
            with self.subTest(case=case), self.assertRaises(ValueError):
                spatial_figure(anchors, elements, dims=dims)


if __name__ == "__main__":
    unittest.main()
