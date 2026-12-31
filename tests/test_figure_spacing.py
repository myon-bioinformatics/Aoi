"""One native figure spacing policy: actual axes, labels and data stay intact."""
from copy import deepcopy
import json
import unittest
import xml.etree.ElementTree as ET

from dragowing import (figure_spacing_options, figure_spacing, figure_svg, figure_themed_svg,
                       figure_fence_spec, figure_fence_html, figure_markdown, figure_fence_text,
                       graph_figure, multi_series_figure, series_figure)


def body(kind, **args):
    return "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])


def plot_rect(spec):
    root = ET.fromstring(figure_svg(spec))
    return next(node for node in root.iter() if node.tag.endswith("clipPath"))[0]


def plot_area(spec):
    rectangle = plot_rect(spec)
    return float(rectangle.get("width")) * float(rectangle.get("height"))


class FigureSpacingTests(unittest.TestCase):
    def test_three_presets_measure_before_render_and_do_not_change_values(self):
        spec = multi_series_figure([
            dict(name="観測値", x=[0, 1, 2], y=[0, None, 2]),
            dict(name="比較値", x=[0, 1, 2], y=[2, 1, 0])],
            title="表示の余白", x_title="時間 t (s)", y_title="位置 x (m)")
        original = deepcopy(spec)
        self.assertEqual(figure_spacing_options(), ("narrow", "normal", "wide"))
        views = [figure_spacing(spec, option) for option in figure_spacing_options()]
        self.assertEqual(spec, original)
        self.assertEqual(views[1], original)
        self.assertGreater(plot_area(views[0]), plot_area(views[1]))
        self.assertGreater(plot_area(views[1]), plot_area(views[2]))
        for view in views:
            self.assertEqual(view["data"], original["data"])
            self.assertEqual(view["layout"]["xaxis"]["title"]["text"], "時間 t (s)")
            self.assertEqual(view["layout"]["yaxis"]["title"]["text"], "位置 x (m)")
            self.assertIn("比較値", figure_svg(view).decode())
            self.assertIn("時間 t (s)", figure_themed_svg(view))
        self.assertEqual(views[0]["layout"]["xaxis"]["title"]["font"]["size"], 12)
        self.assertLess(views[0]["layout"]["xaxis"]["title"]["standoff"],
                        views[2]["layout"]["xaxis"]["title"]["standoff"])

    def test_authored_margin_and_label_size_are_not_overwritten(self):
        spec = series_figure([0, 1], [1, 2], x_title="時間", y_title="量")
        spec["layout"]["margin"] = dict(l=144, r=32, t=64, b=96)
        for option in figure_spacing_options():
            self.assertEqual(figure_spacing(spec, option), spec)
        del spec["layout"]["margin"]
        spec["layout"]["xaxis"].update(tickfont={"size": 18}, title={"text": "時間", "font": {"size": 20}, "standoff": 11})
        narrow = figure_spacing(spec, "narrow")
        self.assertEqual(narrow["layout"]["xaxis"]["tickfont"]["size"], 18)
        self.assertEqual(narrow["layout"]["xaxis"]["title"], spec["layout"]["xaxis"]["title"])
        for invalid in (None, False, 1, "compact", "", {}, []):
            with self.assertRaises(ValueError):
                figure_spacing(spec, invalid)

    def test_native_toon_override_and_terminal_projections(self):
        args = dict(x=[0, 1], y=[2, 3], title="観測", x_title="時間", y_title="量")
        unqualified = body("series", **args)
        narrow = figure_fence_spec(unqualified, spacing="narrow")
        self.assertEqual(narrow, figure_fence_spec(body("series", spacing="narrow", **args), spacing="wide"))
        for option in figure_spacing_options():
            source = body("series", spacing=option, **args)
            toon_source = "\n".join(figure_markdown("series", to="toon", spacing=option, **args).splitlines()[1:-1])
            self.assertEqual(figure_fence_spec(source), figure_fence_spec(toon_source))
            self.assertEqual(figure_fence_text(source), figure_fence_text(unqualified))
            self.assertIn(f'data-figure-spacing="{option}" data-figure-spacing-explicit="true"', figure_fence_html(source))
        self.assertIn('data-figure-spacing="narrow"', figure_fence_html(unqualified, spacing="narrow"))
        self.assertNotIn("data-figure-spacing-explicit", figure_fence_html(unqualified, spacing="narrow"))
        self.assertEqual(figure_fence_spec(body("series", spacing="normal", **args), spacing="narrow"),
                         figure_fence_spec(unqualified))
        for invalid in ("red", 0, None, []):
            with self.assertRaises(ValueError):
                figure_fence_spec(json.dumps({"kind": "series", "args": {**args, "spacing": invalid}}))

    def test_graph_spacing_is_resolved_before_collision_and_authored_margin_stays(self):
        args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["b", "c"]],
                    positions={"a": [0, 0], "b": [3, 0], "c": [1, 2]},
                    node_labels={"a": "長い日本語の表示名", "b": "申請", "c": "確認"},
                    edge_labels=["入力", "承認"], title="関係図", directed=True)
        for option in ("narrow", "wide"):
            spec = graph_figure(**args, spacing=option)
            self.assertEqual(spec["layout"]["width"], 700)
            self.assertEqual(spec["layout"]["height"], 500)
            self.assertIn("長い日本語の表示名", figure_svg(spec).decode())
            self.assertEqual(figure_fence_spec(body("graph", spacing=option, **args)), spec)
            self.assertEqual(figure_spacing(spec, "narrow"), spec)
        margin = dict(l=128, r=48, t=96, b=80)
        self.assertEqual(graph_figure(**args, margin=margin, spacing="narrow"),
                         graph_figure(**args, margin=margin))
        for bad in ({"width": 0}, {"font_size": 0}, {"height": -1}):
            with self.assertRaises(ValueError):
                graph_figure(**args, spacing="narrow", **bad)


if __name__ == "__main__":
    unittest.main()
