"""Reuse the existing DRAgoWing constructors and SVG path for Markdown fences."""
import base64
import html
import json
import re
import unittest
import xml.etree.ElementTree as ET

from dragowing import (bar_figure, figure_fence_html, figure_fence_spec,
                       figure_markdown, figure_svg, graph_figure, figure_fence_alt,
                       matrix_figure, multi_series_figure, series_figure,
                       stacked_bar_figure)


class FigureFenceTests(unittest.TestCase):
    def body(self, kind, args):
        return "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])

    def test_existing_constructors_are_the_authority(self):
        cases = [
            ("bar", bar_figure, dict(labels=["改善前", "改善後"], values=[12.8, 3.2],
                                     orientation="h", value_suffix=" 秒")),
            ("stacked-bar", stacked_bar_figure, dict(labels=["前回", "今回"], series=[
                {"name": "継承", "values": [100, 85], "color": "#27865e"},
                {"name": "間接", "values": [0, 10], "color": "#b87c2d"},
                {"name": "直接", "values": [0, 5], "color": "#c44747"},
            ], value_suffix=" 件")),
            ("series", series_figure, dict(x=[0, 1, 2], y=[0, None, 2])),
            ("multi-series", multi_series_figure, dict(
                series=[
                    {"name": "上側 x_U", "x": [0.0, 0.5, 1.0], "y": [0.0, 1.2, 0.0], "color": "#fbbf24"},
                    {"name": "下側 x_L", "x": [0.0, 0.5, 1.0], "y": [0.0, -0.5, 0.0], "color": "#34d399"},
                ],
                title="2 曲線の重ね合わせ",
                x_title="時刻 t (s)",
                y_title="高さ x (m)",
            )),
            ("matrix", matrix_figure, dict(x=["A", "B"], y=["X"], z=[[1, 2]])),
            ("graph", graph_figure, dict(nodes=["A", "B", "C"], edges=[["A", "C"]],
                                         spine=["A", "B"], labels="spine", directed=True,
                                         node_labels={"A": "申請", "B": "承認", "C": "確認"},
                                         edge_labels=["requires"])),
            ("graph", graph_figure, dict(nodes=["a", "b"], edges=[["a", "b"], ["b", "a"]],
                                         node_colors=["#64748b", "#16a34a"],
                                         edge_colors=["#64748b", "#16a34a"], directed=True)),
            ("graph", graph_figure, dict(nodes=["a", "b"],
                                         edges=[["a", "b"], ["a", "b"], ["b", "a"], ["a", "a"]],
                                         directed=True, edge_labels=["requires", "notifies", "refutes", "retry"])),
        ]
        for kind, build, args in cases:
            with self.subTest(kind=kind):
                body = self.body(kind, args)
                spec = figure_fence_spec(body)
                self.assertEqual(spec, build(**args))
                rendered = figure_fence_html(body)
                data = re.search(r'data:image/svg\+xml;base64,([^"]+)"', rendered).group(1)
                svg = base64.b64decode(data, validate=True)
                self.assertEqual(svg, figure_svg(spec))
                self.assertTrue(ET.fromstring(svg).tag.endswith("svg"))
                self.assertIn('class="dragowing-figure"', rendered)
                title = " ".join(html.unescape(spec["layout"]["title"]["text"]).split())
                self.assertIn(f'alt="{html.escape(title or "DRAgoWing figure", quote=True)}"', rendered)
                self.assertNotIn("<script", rendered)

    def test_multi_series_keeps_gaps_order_styles_and_detached_inputs(self):
        series = [{"name": "観測", "x": [2, 0, 1], "y": [0, None, 2],
                   "color": "#16a34a", "dash": "dot"},
                  {"name": "比較", "x": [0, 2], "y": [1, 3], "mode": "markers"}]
        shapes = [{"type": "line", "x0": 1, "x1": 1, "y0": 0, "y1": 3,
                   "line": {"color": "#64748b"}}]
        args = dict(series=series, title="比較", x_title="時刻", y_title="値", shapes=shapes)
        spec = multi_series_figure(**args)
        self.assertEqual(spec, figure_fence_spec(self.body("multi-series", args)))
        first, second = spec["data"]
        self.assertEqual(first["x"], [2, 0, 1])
        self.assertEqual(first["y"], [0, None, 2])
        self.assertEqual(first["line"], {"color": "#16a34a", "dash": "dot"})
        self.assertEqual([t["mode"] for t in spec["data"]], ["lines", "markers"])
        self.assertTrue(all(t["connectgaps"] is False for t in spec["data"]))
        self.assertEqual(second["x"], [0, 2])
        self.assertEqual(spec["layout"]["xaxis"]["title"]["text"], "時刻")
        series[0]["x"][0] = 99
        series[0]["y"][1] = 99
        shapes[0]["line"]["color"] = "#ffffff"
        self.assertEqual(first["x"], [2, 0, 1])
        self.assertEqual(first["y"], [0, None, 2])
        self.assertEqual(spec["layout"]["shapes"][0]["line"]["color"], "#64748b")
        for invalid in ([], [None], [{}], [{"x": [1]}], [{"y": [1]}],
                        [{"x": [0, 1], "y": [1]}],
                        [{"x": [0], "y": [1], "mode": "text"}],
                        [{"x": [0], "y": [float("inf")]}]):
            with self.subTest(series=invalid), self.assertRaises(ValueError):
                multi_series_figure(invalid)

    def test_stacked_bar_preserves_values_and_svg_colors(self):
        series = [{"name": "継承", "values": [100, 85], "color": "#27865e"},
                  {"name": "間接", "values": [0, 10], "color": "#b87c2d"},
                  {"name": "直接", "values": [0, 5], "color": "#c44747"}]
        for orientation, axis in (("h", "x"), ("v", "y")):
            spec = stacked_bar_figure(["前回", "今回"], series, orientation=orientation)
            self.assertEqual(spec["layout"]["barmode"], "stack")
            self.assertEqual([t[axis] for t in spec["data"]], [s["values"] for s in series])
            self.assertEqual([sum(row) for row in zip(*(t[axis] for t in spec["data"]))], [100, 100])
            svg = ET.fromstring(figure_svg(spec))
            fills = {n.get("fill") for n in svg.iter("{http://www.w3.org/2000/svg}rect")}
            self.assertTrue({s["color"] for s in series} <= fills)
        for invalid in ([], [{"name": "x", "values": [-1, 2]}],
                        [{"name": "x", "values": [True, 2]}],
                        [{"name": "x", "values": [1]}],
                        [{"name": "x", "values": [1, 2], "color": "url(evil)"}],
                        [{"name": "x", "values": [1, 2]}] * 2,
                        [{"name": "x", "values": [float("inf"), 2]}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                stacked_bar_figure(["a", "b"], invalid)

    def test_relative_bar_preserves_sign_and_geometry(self):
        # Illustrative values; not a transcription of actual follow counts.
        series = [
            {"name": "positive A", "values": [12, 0], "color": "#198fe0"},
            {"name": "negative A", "values": [-8, 0], "color": "#fa1935"},
            {"name": "positive B", "values": [4, 0], "color": "#27865e"},
            {"name": "negative B", "values": [-3, 0], "color": "#b87c2d"},
        ]
        for orientation, axis, length in (("v", "y", "height"), ("h", "x", "width")):
            with self.subTest(orientation=orientation):
                args = dict(labels=["A", "B"], series=series,
                            orientation=orientation, barmode="relative")
                spec = stacked_bar_figure(**args)
                self.assertEqual(spec["layout"]["barmode"], "relative")
                self.assertTrue(spec["layout"][axis + "axis"]["zeroline"])
                self.assertEqual([t[axis] for t in spec["data"]],
                                 [s["values"] for s in series])
                body = self.body("stacked-bar", args)
                self.assertEqual(figure_fence_spec(body), spec)
                rendered = figure_fence_html(body)
                data = re.search(r'data:image/svg\+xml;base64,([^"]+)"', rendered).group(1)
                self.assertEqual(base64.b64decode(data, validate=True), figure_svg(spec))
                # Exclude legend swatches to check the actual bar geometry.
                spec["layout"]["showlegend"] = False
                svg = ET.fromstring(figure_svg(spec))
                bars = []
                for item in series:
                    rects = [n for n in svg.iter("{http://www.w3.org/2000/svg}rect")
                             if n.get("fill") == item["color"]]
                    self.assertEqual(len(rects), 1)  # zero values do not make rectangles
                    start = float(rects[0].get(axis))
                    bars.append((start, start + float(rects[0].get(length))))
                pos, neg, pos_outer, neg_outer = bars
                if orientation == "v":
                    self.assertAlmostEqual(pos[1], neg[0], delta=0.05)
                    self.assertAlmostEqual(pos_outer[1], pos[0], delta=0.05)
                    self.assertAlmostEqual(neg_outer[0], neg[1], delta=0.05)
                else:
                    self.assertAlmostEqual(pos[0], neg[1], delta=0.05)
                    self.assertAlmostEqual(pos_outer[0], pos[1], delta=0.05)
                    self.assertAlmostEqual(neg_outer[1], neg[0], delta=0.05)
                self.assertAlmostEqual((pos[1] - pos[0]) / (neg[1] - neg[0]),
                                       12 / 8, delta=0.01)

    def test_relative_bar_rejects_invalid_and_same_sign_overflow(self):
        for invalid in (True, float("nan"), float("inf"), -float("inf")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                stacked_bar_figure(["A"], [{"name": "a", "values": [invalid]}],
                                   barmode="relative")
        for sign in (1, -1):
            with self.subTest(sign=sign), self.assertRaises(ValueError):
                stacked_bar_figure(["A"], [
                    {"name": "a", "values": [sign * 1e308]},
                    {"name": "b", "values": [-sign * 1e308]},
                    {"name": "c", "values": [sign * 1e308]},
                ], barmode="relative")
        with self.assertRaises(ValueError):
            stacked_bar_figure(["A"], [{"name": "a", "values": [1]}], barmode="overlay")

    def test_graph_annotation_and_dash_fence_preserve_topology(self):
        args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["b", "c"], ["a", "c"]],
                    positions={"a": [0, 0], "b": [2, 0], "c": [4, 0]},
                    edge_colors=["#64748b", "#64748b", "#64748b"],
                    edge_dashes=["solid", "dash", "solid"],
                    annotations=[{"x": .2, "y": .8, "text": "区間1"},
                                 {"x": .8, "y": .8, "text": "区間2"}],
                    labels="none")
        body = self.body("graph", args)
        spec = figure_fence_spec(body)
        self.assertEqual(spec, graph_figure(**args))
        lines = [trace for trace in spec["data"] if trace["mode"] == "lines"]
        self.assertEqual([t["line"]["dash"] for t in lines], ["solid", "dash"])
        self.assertEqual([t["meta"]["edge_indices"] for t in lines], [[0, 2], [1]])
        self.assertEqual(spec["data"][-1]["ids"], args["nodes"])
        baseline = graph_figure(**{k: v for k, v in args.items()
                                   if k not in ("annotations", "edge_dashes")})
        self.assertEqual(spec["data"][-1], baseline["data"][-1])
        # Every straight path retains its original coordinates despite grouping.
        for axis in ("x", "y"):
            for trace in lines:
                expected = []
                for i in trace["meta"]["edge_indices"]:
                    expected.extend(baseline["data"][0][axis][3*i:3*i+3])
                self.assertEqual(trace[axis], expected)
        self.assertTrue(all(not note["showarrow"] for note in spec["layout"]["annotations"]))
        svg = figure_svg(spec)
        data = re.search(r'data:image/svg\+xml;base64,([^"]+)"', figure_fence_html(body)).group(1)
        self.assertEqual(svg, base64.b64decode(data, validate=True))
        root = ET.fromstring(svg)
        self.assertTrue(any(node.get("stroke-dasharray") for node in root.iter()))
        labels = {node.text for node in root.iter("{http://www.w3.org/2000/svg}text")}
        self.assertTrue({"区間1", "区間2"} <= labels)
        self.assertNotIn("annotations", baseline["layout"])

    def test_graph_annotation_and_dash_reject_invalid_input(self):
        args = dict(nodes=["a", "b"], edges=[["a", "b"]])
        for bad in ({"edge_dashes": []}, {"edge_dashes": ["url(evil)"]},
                    {"edge_dashes": [True]}, {"edge_dashes": [[1]]},
                    {"annotations": [{"x": True, "y": .5, "text": "x"}]},
                    {"annotations": [{"x": 1.1, "y": .5, "text": "x"}]},
                    {"annotations": [{"x": .5, "y": .5, "text": ""}]},
                    {"annotations": [{"x": .5, "y": .5, "text": "x", "showarrow": True}]},
                    {"dims": 3, "annotations": [{"x": .5, "y": .5, "text": "x"}]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                figure_fence_spec(json.dumps({"kind": "graph", "args": args | bad}))

    def test_3d_requires_explicit_host(self):
        args = dict(nodes=["A", "B"], edges=[["A", "B"]], spine=["A"], dims=3)
        body = self.body("graph", args)
        self.assertEqual(figure_fence_spec(body), graph_figure(**args))
        self.assertEqual(figure_fence_spec(body)["data"][0]["type"], "scatter3d")
        with self.assertRaisesRegex(ValueError, "3D"):
            figure_fence_html(body)

    def test_reject_invalid_json_and_unbounded_format(self):
        for source in ('{}', '{"kind":"raw","args":{}}',
                       '{"kind":"bar","kind":"graph","args":{}}',
                       '{"kind":"bar","args":{"labels":["x"],"values":[NaN]}}',
                       '{"kind":"bar","args":{"labels":["x"],"values":[1e999]}}',
                       '{"kind":"bar","args":{"labels":["x"],"values":[1],"value_format":"999999999f"}}',
                       '{"kind":"bar","args":{"labels":["x"],"values":[1],"unexpected":true}}',
                       " " * (256 * 1024 + 1)):
            with self.subTest(source=source[:120]), self.assertRaises(ValueError):
                figure_fence_spec(source)

    def test_hostile_text_remains_image_data(self):
        body = self.body("bar", dict(labels=["<script>"], values=[3],
                                    title='"><script>alert(1)</script>'))
        self.assertNotIn("<script", figure_fence_html(body))


if __name__ == "__main__":
    unittest.main()


class FigureAltTests(unittest.TestCase):
    def render(self, kind, **args):
        body = "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])
        return figure_fence_html(body)

    def test_alt_is_the_visible_title_and_untitled_figures_keep_the_fixed_text(self):
        cases = [
            ("bar", dict(labels=["a"], values=[1], title="売上 & 利益"), 'alt="売上 &amp; 利益"'),
            ("series", dict(x=[0, 1], y=[0, 1], title="上<br>下"), 'alt="上 下"'),
            ("graph", dict(nodes=["a", "b"], edges=[["a", "b"]], title="A &amp; B"),
             'alt="A &amp;amp; B"'),
            ("graph", dict(nodes=["a", "b"], edges=[["a", "b"]], title='<i>G</i> "q"'),
             'alt="&lt;i&gt;G&lt;/i&gt; &quot;q&quot;"'),
            ("bar", dict(labels=["a"], values=[1], title="<b></b>"), 'alt="DRAgoWing figure"'),
            ("bar", dict(labels=["a"], values=[1]), 'alt="DRAgoWing figure"'),
        ]
        for kind, args, expected in cases:
            with self.subTest(kind=kind, title=args.get("title")):
                rendered = self.render(kind, **args)
                self.assertIn(expected, rendered)
                self.assertNotIn("<img src=x", rendered)

    def test_title_markup_is_escaped_in_the_attribute(self):
        rendered = self.render("bar", labels=["a"], values=[1],
                               title='<img src=x onerror=alert(1)> "q"')
        self.assertIn('alt="&lt;img src=x onerror=alert(1)&gt; &quot;q&quot;"', rendered)
        self.assertEqual(rendered.count("<img "), 1)

    def test_alt_falls_back_when_the_title_is_not_text(self):
        self.assertEqual(figure_fence_alt({"layout": {"title": {"text": 3}}}), "DRAgoWing figure")
        self.assertEqual(figure_fence_alt({"layout": {"title": "文字列の題"}}), "文字列の題")
        self.assertEqual(figure_fence_alt({}, animated=True), "DRAgoWing animated figure")
