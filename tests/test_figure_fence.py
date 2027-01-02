"""Reuse the existing DRAgoWing constructors and SVG path for Markdown fences."""
import hashlib
import html
import json
import re
import unittest
import urllib.parse
import xml.etree.ElementTree as ET

from dragowing import (bar_figure, svg_data_uri, figure_css_once, figure_illumination, spatial_figure, figure_themed_svg, static_svg, figure_fence_html, figure_fence_spec, figure_fence_text,
                       figure_markdown, figure_svg, graph_figure, figure_fence_alt,
                       matrix_figure, multi_series_figure, pie_figure, series_figure,
                       stacked_bar_figure, _mix, _rgba)


# Shared by the deterministic constructor checks and the existing BTK Chromium fixture.
# The old late-resize auto-outline view puts 必要条件 over the long Japanese node label.
GRAPH_RENDER_ARGS = dict(
    nodes=list("abcd"), edges=[["a", "b"], ["b", "a"], ["a", "a"], ["b", "c"], ["c", "d"], ["d", "b"]],
    directed=True, positions={"a": [0, 0], "b": [5.1, -.7], "c": [4.6, 2.3], "d": [.1, 3.0]},
    node_labels={"a": "申請状態ABC123長い日本語ラベル", "b": "審査結果", "c": "根拠", "d": "承認"},
    edge_labels=["必要条件", "反対関係", "再検査", "通知", "監査", "出典"],
    edge_widths=[6, 8, 5, 7, 3, 4], edge_colors=["#cc1111", "#11aacc"] * 3,
    legend=[{"color": "#cc1111", "label": "長い日本語の条件"}, {"color": "#11aacc", "label": "比較・通知"}],
    legend_orientation="h", margin=dict(l=128, r=48, t=96, b=80), title="申請状態")


def inline_svg(rendered):
    """The one inline drawing of a rendered fence, as a tree."""
    drawing, = re.findall(r"<svg .*?</svg>", rendered, re.S)
    return ET.fromstring(drawing)


def geometry(root):
    """What a drawing draws and where, without its colours: the same for ``figure_svg`` and the themed inline SVG (which clips
    the plot area without a ``clipPath``)."""
    clips = {id(node) for clip in root.iter() if clip.tag.endswith("clipPath") for node in clip.iter()}
    placed = ("x", "y", "width", "height", "x1", "y1", "x2", "y2", "cx", "cy", "r", "d", "transform", "opacity", "stroke-dasharray")
    rows = [(node.tag.rpartition("}")[2], {k: node.get(k) for k in placed if node.get(k)}, node.text) for node in root.iter()
            if id(node) not in clips and not (node.get("fill") == "rgba(0,0,0,0)" and not node.get("stroke"))      # the transparent paper
            and not (node.tag.endswith("text") and node.get("fill") == node.get("stroke"))]    # a halo's own copy
    return rows


class FigureFenceTests(unittest.TestCase):
    def test_svg_data_uri_is_readable_text_that_ends_nothing_around_it(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg" id="a"><text fill="#111">50% & \'月\'\n<b></text></svg>'.encode()
        address = svg_data_uri(svg)
        self.assertTrue(address.startswith("data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 id=%22a%22%3E"))
        for mark in ('"', "'", "<", ">", "&", "#", "\n"):                       # nothing that ends an attribute, a tag or the address
            self.assertNotIn(mark, address)
        self.assertNotIn('id="', address)                                       # a page read as text finds no id of the drawing
        self.assertIn("50%25", address)
        self.assertIn("月", address)                                             # text stays text
        self.assertEqual(urllib.parse.unquote_to_bytes(address.partition(',')[2]), svg)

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
                self.assertEqual(geometry(inline_svg(rendered)), geometry(ET.fromstring(figure_svg(spec))))
                self.assertIn('class="dragowing-figure"', rendered)
                title = " ".join(html.unescape(spec["layout"]["title"]["text"]).split())
                self.assertIn(f'role="img" aria-label="{html.escape(title or "DRAgoWing figure", quote=True)}"', rendered)
                self.assertNotIn("<script", rendered)

    def test_multi_series_point_labels_use_the_single_series_contract(self):
        series = [dict(name="A", x=[0, 1], y=[1, 2], point_labels=["開始", "終了"]),
                  dict(name="B", x=[0, 0], y=[None, 3], point_labels=["欠損", "再測"])]
        source = self.body("multi-series", dict(series=series))
        spec = figure_fence_spec(source)
        self.assertIn("開始", figure_svg(spec).decode())
        self.assertEqual(spec["data"][1]["text"], ["欠損", "再測"])
        from dragowing import figure_fence_text
        text = figure_fence_text(source)
        self.assertIn("x | A | A 点ラベル | B | B 点ラベル", text)
        self.assertIn("0 | 1 | 開始 | 欠測, 3 | 欠損, 再測", text)
        series[1]["point_labels"] = ["不足"]
        with self.assertRaises(ValueError):
            multi_series_figure(series)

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
                        [{"x": [0], "y": [1], "dash": "dotted"}],
                        [{"x": [0], "y": [1], "dash": ""}],
                        [{"x": [0], "y": [1], "color": "red"}],
                        [{"x": [0], "y": [1], "color": "#abc"}],
                        [{"x": [0], "y": [1], "name": 3}],
                        [{"x": [0], "y": [1], "width": 3}],
                        [{"x": [0], "y": [float("inf")]}]):
            with self.subTest(series=invalid), self.assertRaises(ValueError):
                multi_series_figure(invalid)

    def test_multi_series_shapes_are_the_three_drawn_marks_and_nothing_else(self):
        """🧱 shapes: rect / circle / line with the fields the static SVG draws; an unknown type or field is refused."""
        series = [{"x": [0, 1, 2], "y": [1, 3, 2]}]
        good = [{"type": "rect", "xref": "x", "x0": 0.5, "x1": 1.5, "yref": "y domain", "y0": 0, "y1": 1,
                 "fillcolor": "#DC2626", "opacity": 0.12, "layer": "below", "line": {"width": 0}},
                {"type": "circle", "x0": 0.8, "x1": 1.2, "y0": 2.5, "y1": 3.5, "line": {"color": "#2563eb", "dash": "dot"}},
                {"type": "line", "xref": "paper", "x0": 0, "x1": 1, "y0": 2, "y1": 2}]
        spec = multi_series_figure(series, shapes=good)
        drawn = spec["layout"]["shapes"]
        self.assertEqual([s["type"] for s in drawn], ["rect", "circle", "line"])
        self.assertEqual(drawn[0]["fillcolor"], "#dc2626")
        self.assertEqual([(s["xref"], s["yref"]) for s in drawn], [("x", "y domain"), ("x", "y"), ("paper", "y")])
        svg = figure_svg(spec).decode("utf-8")
        self.assertIn("<ellipse", svg)
        self.assertNotIn("shapes", multi_series_figure(series, shapes=[])["layout"])
        named = multi_series_figure([{"x": ["春", "夏", "秋"], "y": [1, 3, 2]}], shapes=[
            {"type": "rect", "x0": "春", "x1": "夏", "yref": "y domain", "y0": 0, "y1": 1, "fillcolor": "#dc2626"}])
        self.assertEqual(named["layout"]["shapes"][0]["x0"], "春")
        figure_svg(named)
        base = good[0]
        for bad in ({**base, "type": "path"}, {**base, "type": "triangle"}, {k: v for k, v in base.items() if k != "x1"},
                    {**base, "xref": "x2"}, {**base, "yref": "x"}, {**base, "x0": "left"}, {**base, "x0": None},
                    {**base, "y0": "top"},   # a name only where the series has it (a category), never on "y domain"
                    {**base, "fillcolor": "red"}, {**base, "opacity": 2}, {**base, "layer": "between"},
                    {**base, "line": {"dash": "wavy"}}, {**base, "line": {"color": "blue"}},
                    {**base, "line": {"width": -1}}, {**base, "line": {"shape": "spline"}}, {**base, "label": "帯"},
                    {**good[2], "fillcolor": "#000000"}, "rect"):
            with self.subTest(shape=bad), self.assertRaises(ValueError):
                multi_series_figure(series, shapes=[bad])
        with self.assertRaises(ValueError):
            multi_series_figure(series, shapes={"type": "rect"})
        with self.assertRaisesRegex(ValueError, "at most 64"):
            multi_series_figure(series, shapes=[good[2]] * 65)

    def test_stacked_bar_draws_each_formatted_value_where_it_fits(self):
        """🔢 value_prefix / value_suffix / value_format are drawn: inside a stacked part that holds the text (black or
        white by the part's colour), none on a part too small; side by side (group) past each bar's end, as bar's."""
        labels = ["前回", "今回"]
        series = [{"name": "大", "values": [1200, 1800], "color": "#111827"},
                  {"name": "小", "values": [900, 3], "color": "#fde68a"}]
        args = dict(labels=labels, series=series, value_prefix="約", value_suffix="件", value_format=",.0f")
        for orientation in ("h", "v"):
            with self.subTest(orientation=orientation):
                spec = stacked_bar_figure(**args, orientation=orientation)
                self.assertEqual([t["text"] for t in spec["data"]], [["約1,200件", "約1,800件"], ["約900件", "約3件"]])
                self.assertTrue(all(t["textposition"] == "inside" and "customdata" not in t for t in spec["data"]))
                self.assertEqual(spec["layout"]["uniformtext"], {"minsize": 12, "mode": "hide"})
                svg = ET.fromstring(figure_svg(spec))
                ns = "{http://www.w3.org/2000/svg}"
                rects = {r.get("fill"): r for r in svg.iter(ns + "rect") if r.get("class") == "point"}
                words = {t.text: t for t in svg.iter(ns + "text")}
                self.assertNotIn("約3件", words)   # a 3-of-1803 part cannot hold its label: left out, not overprinted
                for text, fill in (("約1,200件", "#ffffff"), ("約1,800件", "#ffffff"), ("約900件", "#000000")):
                    self.assertEqual(words[text].get("fill"), fill)
                    self.assertIn("Meiryo", words[text].get("font-family"))
                found = [r for r in svg.iter(ns + "rect") if r.get("class") == "point" and r.get("data-curve") == "1"
                         and r.get("data-point") == "0"][0]
                x, y = float(words["約900件"].get("x")), float(words["約900件"].get("y"))
                self.assertTrue(0 <= x - float(found.get("x")) <= float(found.get("width")))
                self.assertTrue(0 <= y - float(found.get("y")) <= float(found.get("height")))
                self.assertTrue(rects)
                text = figure_fence_text(self.body("stacked-bar", dict(args, orientation=orientation)))
                self.assertIn("約1,200件, 約900件", text)
        grouped = stacked_bar_figure(**args, barmode="group")
        self.assertTrue(all(t["textposition"] == "outside" for t in grouped["data"]))
        self.assertNotIn("uniformtext", grouped["layout"])
        shown = [t.text for t in ET.fromstring(figure_svg(grouped)).iter("{http://www.w3.org/2000/svg}text")]
        for text in ("約1,200件", "約1,800件", "約900件", "約3件"):
            self.assertIn(text, shown)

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
                self.assertEqual(geometry(inline_svg(rendered)), geometry(ET.fromstring(figure_svg(spec))))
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

    def test_graph_named_styles_match_explicit_graph_in_every_projection(self):
        args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["b", "c"], ["c", "a"]],
                    directed=True, node_labels={"a": "原稿", "b": "確認", "c": "公開"},
                    edge_labels=["進む", "確定", "戻す"],
                    legend=[{"color": "#16a34a", "label": "完了"}])
        named = dict(styles={"開始": {"color": "#16a34a"},
                             "処理": {"color": "#2563eb"},
                             "経路": {"color": "#16a34a", "width": 3},
                             "再確認": {"color": "#b87c2d", "dash": "dash", "width": 2}},
                     node_styles=["開始", "処理", "開始"],
                     edge_styles=["経路", "経路", "再確認"])
        explicit = dict(node_colors=["#16a34a", "#2563eb", "#16a34a"],
                        edge_colors=["#16a34a", "#16a34a", "#b87c2d"],
                        edge_dashes=["solid", "solid", "dash"], edge_widths=[3, 3, 2])
        named_source = "\n".join(figure_markdown("graph", to="toon", **args, **named).splitlines()[1:-1])
        direct_source = self.body("graph", dict(args, **explicit))
        expected = graph_figure(**args, **explicit)
        self.assertEqual(graph_figure(**args, **named), expected)
        self.assertEqual(figure_fence_spec(named_source), expected)
        self.assertEqual(figure_fence_spec(direct_source), expected)
        self.assertEqual(figure_fence_html(named_source), figure_fence_html(direct_source))
        self.assertEqual(figure_fence_text(named_source), figure_fence_text(direct_source))
        self.assertIn("凡例: #16a34a 完了", figure_fence_text(named_source))
        self.assertIn("node_styles[3]:", named_source)

    def test_graph_named_styles_invalid(self):
        args = dict(nodes=["a", "b"], edges=[["a", "b"], ["b", "a"]])
        styles = {"start": {"color": "#16a34a"}, "route": {"color": "#12abef", "width": 2}}
        good = dict(styles=styles, node_styles=["start", "start"], edge_styles=["route", "route"])
        cases = [
            {"styles": None},
            {"styles": {}},
            {"node_styles": ["start"]},
            {"node_styles": ["start", "unknown"]},
            {"edge_styles": ["route", []]},
            {"node_styles": ["route", "route"]},
            {"styles": dict(styles, unused={"color": "#000000"})},
            {"styles": dict(styles, start={"color": "red"})},
            {"styles": dict(styles, start={"color": '#000000";display:none'})},
            {"styles": dict(styles, start={"color": "#000000", "fill": "#ffffff"})},
            {"styles": dict(styles, route={"color": "#12abef", "dash": "dotted"})},
            {"styles": dict(styles, route={"color": "#12abef", "width": True})},
            {"styles": dict(styles, route={"color": "#12abef", "width": 17})},
            {"styles": dict(styles, next={"color": "#f0f0f0"}), "edge_styles": ["route", "next"]},
            {"node_colors": ["#000000", "#000000"]},
            {"edge_colors": ["#000000", "#000000"]},
            {"edge_widths": [2, 2]},
            {"styles": dict(styles, route={"color": "#12abef", "dash": "dot"}),
             "edge_dashes": ["solid", "solid"]},
        ]
        for change in cases:
            with self.subTest(change=change), self.assertRaises(ValueError):
                graph_figure(**args, **dict(good, **change))

    def test_graph_named_styles_preserve_asymmetric_order(self):
        args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["b", "c"], ["c", "a"]])
        colors = ["#dc2626", "#2563eb", "#16a34a"]
        styles = {"a-1": {"color": colors[0]}, "b_2": {"color": colors[1]}, "色": {"color": colors[2]}}
        refs = ["a-1", "b_2", "色"]
        for dims in (2, 3):
            with self.subTest(dims=dims):
                graph = dict(args, dims=dims)
                actual = graph_figure(**graph, styles=styles, node_styles=refs)
                self.assertEqual(actual, graph_figure(**graph, node_colors=colors))
                self.assertNotEqual(actual, graph_figure(**graph, node_colors=list(reversed(colors))))
        self.assertEqual(
            graph_figure(**args, styles=styles, node_styles=tuple(refs), edge_styles=tuple(reversed(refs))),
            graph_figure(**args, node_colors=colors, edge_colors=list(reversed(colors))))

    def test_graph_named_styles_allow_one_side_and_preserve_explicit_arrays(self):
        args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["b", "c"], ["c", "a"]])
        nodes = ["#dc2626", "#2563eb", "#16a34a"]
        edges = ["#b87c2d", "#7c3aed", "#0891b2"]
        node_only = dict(styles={f"n{i}": {"color": c} for i, c in enumerate(nodes)},
                         node_styles=["n0", "n1", "n2"])
        edge_only = dict(styles={f"e{i}": {"color": c} for i, c in enumerate(edges)},
                         edge_styles=["e0", "e1", "e2"])
        both = dict(styles=dict(node_only["styles"], **edge_only["styles"]),
                    node_styles=node_only["node_styles"], edge_styles=edge_only["edge_styles"])
        explicit = dict(node_colors=["#111111", "#222222", "#333333"],
                        edge_colors=["#444444", "#555555", "#666666"],
                        edge_dashes=["dash", "dot", "solid"], edge_widths=[1, 2, 4])
        cases = [
            ("node only", node_only, dict(node_colors=nodes),
             ["edge_colors", "edge_dashes", "edge_widths"]),
            ("edge only", edge_only, dict(edge_colors=edges),
             ["node_colors", "edge_dashes", "edge_widths"]),
            ("both", both, dict(node_colors=nodes, edge_colors=edges),
             ["edge_dashes", "edge_widths"]),
        ]
        for label, named, expected, keys in cases:
            combinations = [[]] + [[key] for key in keys] + [keys]
            for combination in combinations:
                with self.subTest(label=label, explicit=combination):
                    extra = {key: explicit[key] for key in combination}
                    actual = graph_figure(**args, **named, **extra)
                    self.assertEqual(actual, graph_figure(**args, **expected, **extra))
                    if extra:
                        self.assertNotEqual(actual, graph_figure(**args, **expected))

        # Explicit arrays are also preserved when only the other optional edge property is named.
        for extra_style, named_expected, extra_explicit in (
            ({"dash": "dash"}, dict(edge_dashes=["dash"] * 3), dict(edge_widths=explicit["edge_widths"])),
            ({"width": 3}, dict(edge_widths=[3] * 3), dict(edge_dashes=explicit["edge_dashes"])),
        ):
            with self.subTest(edge_style=extra_style):
                self.assertEqual(
                    graph_figure(**args, styles={"route": dict(color=edges[0], **extra_style)},
                                 edge_styles=["route"] * 3, node_colors=explicit["node_colors"], **extra_explicit),
                    graph_figure(**args, edge_colors=[edges[0]] * 3, node_colors=explicit["node_colors"],
                                 **named_expected, **extra_explicit))
        self.assertEqual(
            graph_figure(["a"], [], styles={"node": {"color": nodes[0]}}, node_styles=["node"], edge_styles=[]),
            graph_figure(["a"], [], node_colors=[nodes[0]], edge_colors=[]))
        self.assertEqual(
            graph_figure(["a"], [], styles={"node": {"color": nodes[0]}}, node_styles=["node"]),
            graph_figure(["a"], [], node_colors=[nodes[0]]))

    def test_graph_named_styles_reject_dash_and_width_on_used_node_styles(self):
        args = dict(nodes=["a", "b"], edges=[["a", "b"]])
        for extra in ({"dash": "dash"}, {"dash": "solid"}, {"width": 2}, {"dash": "dot", "width": 2}):
            shared = {"route": dict(color="#12abef", **extra)}
            with self.subTest(extra=extra, position="all"):
                with self.assertRaisesRegex(ValueError, r"^node styles only support color$"):
                    graph_figure(**args, styles=shared, node_styles=["route", "route"])
            with self.subTest(extra=extra, position="last"):
                with self.assertRaisesRegex(ValueError, r"^node styles only support color$"):
                    graph_figure(**args, styles=dict(shared, plain={"color": "#16a34a"}),
                                 node_styles=["plain", "route"])
            with self.subTest(extra=extra, position="shared with edge"):
                with self.assertRaisesRegex(ValueError, r"^node styles only support color$"):
                    graph_figure(**args, styles=shared, node_styles=["route", "route"], edge_styles=["route"])
            with self.subTest(extra=extra, position="edge only"):
                expected = dict(edge_colors=["#12abef"])
                if "dash" in extra:
                    expected["edge_dashes"] = [extra["dash"]]
                if "width" in extra:
                    expected["edge_widths"] = [extra["width"]]
                self.assertEqual(graph_figure(**args, styles=shared, edge_styles=["route"]),
                                 graph_figure(**args, **expected))

    def test_graph_named_styles_definition_count_boundaries(self):
        message = r"^graph styles needs 1\.\.64 definitions and node_styles or edge_styles$"
        for count in (0, 1, 64, 65):
            # At most 16 distinct edge colors are allowed by the renderer.
            colors = [f"#{(i % 16) + 1:06x}" for i in range(count)]
            refs = [f"s{i}" for i in range(count)]
            styles = {ref: {"color": color} for ref, color in zip(refs, colors)}
            graphs = {
                "node": dict(nodes=[f"n{i}" for i in range(max(count, 1))], edges=[]),
                "edge": dict(nodes=["a"], edges=[["a", "a"]] * count),
            }
            for side, graph in graphs.items():
                with self.subTest(count=count, side=side):
                    named = {f"{side}_styles": refs}
                    if count in (1, 64):
                        self.assertEqual(graph_figure(**graph, styles=styles, **named),
                                         graph_figure(**graph, **{f"{side}_colors": colors}))
                    else:
                        with self.assertRaisesRegex(ValueError, message):
                            graph_figure(**graph, styles=styles, **named)

        styles = {"s": {"color": "#16a34a"}}
        for kwargs in (dict(styles=styles), dict(styles=styles, node_styles=None, edge_styles=None),
                       dict(node_styles=["s"]), dict(edge_styles=["s"]),
                       dict(styles=None, node_styles=["s"]), dict(styles=None, edge_styles=["s"]),
                       dict(styles=[("s", {"color": "#16a34a"})], node_styles=["s"]),
                       dict(styles="s", node_styles=["s"])):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, message):
                graph_figure(["a"], [["a", "a"]], **kwargs)

    def test_graph_named_styles_validate_definitions(self):
        message = r"^graph style needs a name and color, with optional dash and width$"
        for name in ("a", "x" * 64, "a_B-9", "日本語"):
            with self.subTest(valid_name=name):
                self.assertEqual(
                    graph_figure(["a"], [["a", "a"]], styles={name: {"color": "#16a34a"}},
                                 node_styles=[name], edge_styles=[name]),
                    graph_figure(["a"], [["a", "a"]], node_colors=["#16a34a"], edge_colors=["#16a34a"]))
        for name in ("", "x" * 65, "bad name", "a.b", "a/b", "a\n", "a!", 1, None, ("a",)):
            for side in ("node_styles", "edge_styles"):
                with self.subTest(invalid_name=name, side=side), self.assertRaisesRegex(ValueError, message):
                    graph_figure(["a"], [["a", "a"]], styles={name: {"color": "#16a34a"}}, **{side: [name]})
        invalid = [
            None, "#16a34a", ["color"], ("color",), {"color"}, [],
            {}, {"dash": "dash"}, {"width": 2},
            {"color": "#16a34a", "fill": "#ffffff"},
            {"color": "#16a34a", "dash": "dash", "width": 2, "opacity": 1},
        ]
        for style in invalid:
            for side in ("node_styles", "edge_styles"):
                with self.subTest(invalid_style=style, side=side), self.assertRaisesRegex(ValueError, message):
                    graph_figure(["a"], [["a", "a"]], styles={"s": style}, **{side: ["s"]})

    def test_graph_named_styles_validate_references(self):
        args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["b", "c"], ["c", "a"]])
        styles = {"a": {"color": "#16a34a"}, "b": {"color": "#2563eb"}, "c": {"color": "#dc2626"}}
        refs = {
            "string": "abc", "dict": {"a": 1, "b": 2, "c": 3}, "set": {"a", "b", "c"},
            "number": 2, "false": False, "empty": [], "short": ["a", "b"],
            "long": ["a", "b", "c", "a"], "unknown": ["a", "b", "unknown"],
            "number item": ["a", "b", 1], "none item": ["a", "b", None],
            "list item": ["a", "b", []], "dict item": ["a", "b", {}],
        }
        for field in ("node_styles", "edge_styles"):
            for label, value in refs.items():
                with self.subTest(field=field, refs=label):
                    with self.assertRaisesRegex(ValueError, f"^{field} needs one defined style name per input item$"):
                        graph_figure(**args, styles=styles, **{field: value})
        with self.assertRaisesRegex(ValueError, r"^unused graph style definition$"):
            graph_figure(**args, styles=styles, node_styles=["a", "b", "a"])
        with self.assertRaisesRegex(ValueError, r"^edge style widths must be specified for every styled edge$"):
            graph_figure(**args, styles=dict(styles, c={"color": "#dc2626", "width": 2}),
                         edge_styles=["a", "b", "c"])

    def test_graph_named_styles_reject_conflicting_explicit_arrays(self):
        args = dict(nodes=["a", "b"], edges=[["a", "b"]])
        named = dict(styles={"node": {"color": "#dc2626"},
                             "edge": {"color": "#2563eb", "dash": "dash", "width": 2}},
                     node_styles=["node", "node"], edge_styles=["edge"])
        for key, value in (("node_colors", ["#dc2626", "#dc2626"]), ("edge_colors", ["#2563eb"]),
                           ("edge_dashes", ["dash"]), ("edge_widths", [2])):
            with self.subTest(key=key):
                with self.assertRaisesRegex(
                        ValueError, r"^graph styles conflict with explicit color, dash or width arrays$"):
                    graph_figure(**args, **named, **{key: value})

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
        root = ET.fromstring(svg)
        self.assertEqual(geometry(inline_svg(figure_fence_html(body))), geometry(root))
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

    def test_graph_edge_widths_from_toon_and_transparent_background(self):
        toon = ("kind: graph\nargs:\n  nodes[3]: a,b,c\n  edges[3]:\n    - [2]: a,a\n    - [2]: a,b\n"
                "    - [2]: b,c\n  directed: true\n  edge_labels[3]: 90%,6%,100%\n  edge_widths[3]: 7.2,0.5,8\n")
        spec = figure_fence_spec(toon)
        lines = [t for t in spec["data"] if t["name"] == "辺"]   # the drawn edges
        # 🎀 a ribbon is a closed shape its width wide (+ 1 px for its 1 px border): the loop's ring spans 2 × its radius
        # plus that; a thin line keeps its width
        self.assertEqual([t["line"]["width"] for t in lines], [1, .5, 1])
        self.assertEqual([t["meta"]["edge_indices"] for t in lines], [[0], [1], [2]])
        plain = graph_figure(["a", "b", "c"], [["a", "a"], ["a", "b"], ["b", "c"]], directed=True)
        self.assertEqual({k: v for k, v in spec["data"][-2].items() if k not in ("meta", "textfont")},
                         plain["data"][-1])  # nodes unchanged by edge styling (their text's legibility aside)
        layout = spec["layout"]
        self.assertEqual((layout["paper_bgcolor"], layout["plot_bgcolor"]), ("rgba(0,0,0,0)",) * 2)
        self.assertFalse(layout["xaxis"]["showgrid"] or layout["yaxis"]["zeroline"])
        root = ET.fromstring(figure_svg(spec))
        widths = {n.get("stroke-width") for n in root.iter() if n.get("stroke-width")}
        self.assertTrue({"1", "0.5"} <= widths)
        fills = {n.get("fill") for n in root.iter("{http://www.w3.org/2000/svg}rect")}
        self.assertNotIn("#E5ECF6", fills)
        self.assertNotIn("white", fills)
        self.assertIn("a → a (90%)", figure_fence_text(toon))
        sized = graph_figure(["a", "b"], [["a", "b"]], node_size=4, dims=3)
        self.assertEqual(sized["data"][-1]["marker"]["size"], 4)
        for bad in (1, 33, True, "4"):
            with self.subTest(node_size=bad), self.assertRaises(ValueError):
                graph_figure(["a", "b"], [["a", "b"]], node_size=bad)
        for bad in ([], [0], [1, 2], [True, 1, 1], [1, 1, 17], ["2", 1, 1]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                graph_figure(["a", "b"], [["a", "b"], ["b", "a"], ["a", "a"]], edge_widths=bad)

    def test_graph_edge_opacity_fades_lines_and_heads_once_under_opaque_labels(self):
        toon = ("kind: graph\nargs:\n  nodes[3]: a,b,c\n  edges[3]:\n    - [2]: a,a\n    - [2]: a,b\n"
                "    - [2]: b,c\n  directed: true\n  edge_labels[3]: 90%,6%,100%\n  edge_widths[3]: 7.2,1.2,8\n"
                "  edge_opacity: 0.5\n")
        spec = figure_fence_spec(toon)
        lines = [t for t in spec["data"] if t["mode"] == "lines"]
        self.assertEqual([t["opacity"] for t in lines], [.5, .8, .5])  # a thin line keeps ≥ .8
        self.assertTrue(all("opacity" not in t for t in spec["data"] if t["mode"] != "lines"))
        self.assertEqual([t["mode"] for t in spec["data"]][-2:], ["markers+text", "text"])  # labels above edges
        nodes, edges = ["a", "b"], [["a", "b"], ["b", "a"]]
        self.assertTrue(all("opacity" not in t for t in graph_figure(nodes, edges, directed=True)["data"]))
        labelled = graph_figure(nodes, edges, dims=3, directed=True, edge_labels=["3%", "97%"])
        # 🫥 the 3D default when there are labels to read: thick (3 px without edge_widths) and light (.45); 2D takes
        # edge_outline "auto" instead (test_graph_edge_outline_auto_…)
        self.assertEqual((labelled["data"][0]["opacity"], labelled["data"][0]["line"]["width"]), (.45, 3))
        self.assertNotIn("opacity", graph_figure(nodes, edges, edge_labels=["3%", "97%"], edge_opacity=1)["data"][0])
        self.assertEqual(graph_figure(nodes, edges, dims=3, edge_opacity=.3)["data"][0]["opacity"], .3)
        ns = {"s": "http://www.w3.org/2000/svg"}
        root = ET.fromstring(figure_svg(spec))
        faded = root.findall(".//s:g[@opacity]", ns)
        self.assertEqual([g.get("opacity") for g in faded], ["0.5", "0.8", "0.5"])
        self.assertTrue(all(g.findall("s:path", ns) and g.get("stroke-opacity") is None for g in faded))
        self.assertFalse([p for p in root.iter() if p.get("stroke-opacity") or p.get("opacity") and p.tag.endswith("path")])
        self.assertFalse([t for g in faded for t in g.iter("{http://www.w3.org/2000/svg}text")])  # labels outside
        order = [e.text or e.get("opacity") for e in root.iter() if e.tag.endswith("text") or e.get("opacity")]
        self.assertEqual(order[:3], ["0.5", "0.8", "0.5"])
        self.assertEqual(figure_fence_text(toon), figure_fence_text(toon.replace("  edge_opacity: 0.5\n", "")))
        for bad in (-.1, 1.5, True, "0.5"):
            with self.subTest(edge_opacity=bad), self.assertRaises(ValueError):
                graph_figure(nodes, edges, edge_opacity=bad)

    def test_graph_edge_outline_frames_lines_and_heads_without_show_through_or_seams(self):
        toon = ("kind: graph\nargs:\n  nodes[3]: a,b,c\n  edges[3]:\n    - [2]: a,a\n    - [2]: a,b\n"
                "    - [2]: b,c\n  directed: true\n  edge_labels[3]: 90%,6%,100%\n  edge_widths[3]: 11.1,1.5,12\n"
                "  edge_colors[3]: \"#1f77b4\",\"#1f77b4\",\"#d62728\"\n  edge_dashes[3]: solid,solid,dash\n"
                "  edge_opacity: 0.5\n  edge_outline: \"#FFFFFF\"\n")
        spec = figure_fence_spec(toon)
        lines = [t for t in spec["data"] if t["mode"] == "lines"]
        # 🖍️ each line trace right after its own opaque underlay: same path (heads and loops included), 2 px each side,
        # solid under a dash; the line itself opaque and pre-lightened by its fade, so nothing shows through
        self.assertEqual([t["name"] for t in lines], ["辺の縁", "辺"] * 3)
        self.assertTrue(all("opacity" not in t for t in spec["data"]))
        for under, line, (color, fade) in zip(lines[::2], lines[1::2], (("#1f77b4", .5), ("#1f77b4", .8), ("#d62728", .5))):
            self.assertEqual((under["x"], under["y"], under["meta"]), (line["x"], line["y"], {"role": "outline"}))
            self.assertEqual(under["line"], {"color": "#ffffff", "width": line["line"]["width"] + 4})
            mixed = "#" + "".join(f"{round(int(color[k:k + 2], 16) * fade + 255 * (1 - fade)):02x}" for k in (1, 3, 5))
            self.assertEqual(line["line"]["color"], mixed)
        self.assertEqual(lines[-1]["line"]["dash"], "dash")
        self.assertEqual([t["mode"] for t in spec["data"]][-2:], ["markers+text", "text"])  # labels above edges
        ns = {"s": "http://www.w3.org/2000/svg"}
        root = ET.fromstring(figure_svg(spec))
        self.assertFalse([e for e in root.iter() if e.get("opacity") or e.get("stroke-opacity")])
        strokes = [p.get("stroke") for p in root.iter("{http://www.w3.org/2000/svg}path") if p.get("fill") == "none"]
        self.assertEqual(strokes[:2], ["#ffffff", "#ffffff"])  # the loop and its head, underlay first
        self.assertEqual(strokes[2:4], [lines[1]["line"]["color"]] * 2)
        plain = toon.replace("  edge_outline: \"#FFFFFF\"\n", "")
        self.assertEqual(figure_fence_text(toon), figure_fence_text(plain))
        nodes, edges = ["a", "b"], [["a", "b"], ["b", "a"]]
        self.assertEqual(graph_figure(nodes, edges, directed=True, edge_outline=None), graph_figure(nodes, edges, directed=True))
        for bad in ("white", "#fff", 1, True, ["#ffffff"]):
            with self.subTest(edge_outline=bad), self.assertRaises(ValueError):
                graph_figure(nodes, edges, edge_outline=bad)

    def test_graph_edge_outline_auto_pale_lines_framed_in_their_own_hue(self):
        toon = ("kind: graph\nargs:\n  nodes[3]: a,b,c\n  edges[4]:\n    - [2]: a,a\n    - [2]: a,b\n    - [2]: b,c\n"
                "    - [2]: c,a\n  directed: true\n  edge_labels[4]: 90%,6%,100%,50%\n  edge_widths[4]: 11.1,1.5,12,6\n"
                "  node_colors[3]: \"#d62728\",\"#1f77b4\",\"#7f7f7f\"\n"
                "  edge_colors[4]: \"#d62728\",\"#d62728\",\"#1f77b4\",\"#7f7f7f\"\n"
                "  edge_dashes[4]: solid,solid,solid,dash\n  edge_outline: auto\n"
                "  legend[2]{color,label}:\n    \"#d62728\",赤\n    \"#1f77b4\",青\n")
        spec = figure_fence_spec(toon)
        args = dict(nodes=list("abc"), edges=[["a", "a"], ["a", "b"], ["b", "c"], ["c", "a"]], directed=True,
                    edge_labels=["90%", "6%", "100%", "50%"], edge_widths=[11.1, 1.5, 12, 6],
                    node_colors=["#d62728", "#1f77b4", "#7f7f7f"],
                    edge_colors=["#d62728", "#d62728", "#1f77b4", "#7f7f7f"], edge_dashes=["solid"] * 3 + ["dash"],
                    legend=[{"color": "#d62728", "label": "赤"}, {"color": "#1f77b4", "label": "青"}])
        self.assertEqual(spec, graph_figure(**args, edge_outline="auto"))   # 📜 TOON round trip
        self.assertEqual(spec, graph_figure(**args))   # 2D with labels: auto by default
        lines = [t for t in spec["data"] if t["mode"] == "lines"]
        # 🎀 each ribbon (solid, ≥ 4 px) one closed shape: a real alpha .25 of the hue inside, its border the hue 20 %
        # darker, 1 px; a narrower line keeps its own trace opacity (under 2 px ≥ .8); a dashed one the hue itself
        self.assertEqual([t["name"] for t in lines], ["辺"] * 4)
        ribbons = [t for t in lines if "fill" in t]
        for t, hue in zip(ribbons, ("#d62728", "#1f77b4")):
            self.assertEqual((t["fill"], t["fillcolor"], t["line"], t["meta"]["pale"], t["meta"]["framed"]),
                             ("toself", _rgba(hue, .25), {"color": _mix(hue, "#000000", .8), "width": 1}, .25, True))
            self.assertNotIn("opacity", t)
            rings = "".join("|" if x is None else "." for x in t["x"]).split("|")[:-1]
            self.assertEqual(len(rings), len(t["meta"]["edges"]))   # one closed ring per edge, its arrowhead in it
        self.assertEqual((lines[1]["line"]["color"], lines[1]["opacity"], lines[1]["meta"]["pale"]), ("#d62728", .8, .8))
        self.assertEqual((lines[-1]["line"]["color"], lines[-1]["line"]["dash"], lines[-1]["meta"]["pale"]),
                         ("#7f7f7f", "dash", 1))
        self.assertNotIn("opacity", lines[-1])
        # 🏷️ the legend keeps the hue itself, as the nodes do: a swatch names the colour, the outline draws it
        keys = [t for t in spec["data"] if t.get("meta", {}).get("role") == "legend"]
        self.assertEqual([(t["line"]["color"], t["marker"]["color"]) for t in keys], [("#d62728",) * 2, ("#1f77b4",) * 2])
        # 🪟 the SVG fills each ribbon's rings as one path (no seam, no doubled alpha where a head or loop overlaps)
        root = ET.fromstring(figure_svg(spec))
        fills = [p for p in root.iter("{http://www.w3.org/2000/svg}path") if p.get("fill", "").startswith("rgba")]
        self.assertEqual([p.get("fill") for p in fills], [_rgba("#d62728", .25), _rgba("#1f77b4", .25)])
        self.assertEqual(fills[0].get("d").count("M"), 1)
        self.assertEqual([g.get("opacity") for g in root.iter("{http://www.w3.org/2000/svg}g") if g.get("opacity")], ["0.8"])
        # 🌗 a light ink (a dark page): the outline 20 % lighter, the inside keeps its alpha (the page shows through)
        dark = figure_fence_spec(toon + "  ink: \"#e6edf3\"\n")
        ribbon = [t for t in dark["data"] if "fill" in t][0]
        self.assertEqual((ribbon["line"]["color"], ribbon["fillcolor"]), (_mix("#d62728", "#ffffff", .8), _rgba("#d62728", .25)))
        self.assertEqual([t for t in dark["data"] if t["mode"] == "lines"][-1]["line"]["color"], "#7f7f7f")
        narrow = figure_fence_spec(toon.replace("1.5,12", "3,12") + "  ink: \"#e6edf3\"\n")   # unframed: ≥ .8
        self.assertEqual([t.get("opacity") for t in narrow["data"] if t["name"] == "辺"][1], .8)
        inked = figure_fence_spec(toon + "  ink: \"#1a1a1a\"\n")   # a dark ink: lines as built
        self.assertEqual([t["line"] for t in inked["data"] if t["mode"] == "lines"], [t["line"] for t in lines])
        self.assertEqual(figure_fence_text(toon), figure_fence_text(toon.replace("  edge_outline: auto\n", "")))
        # an explicit edge_opacity is the alpha under auto, and without edge_outline keeps the old translucent lines
        self.assertEqual([t["meta"]["pale"] for t in graph_figure(**args, edge_outline="auto", edge_opacity=.4)["data"]
                          if t["name"] == "辺"], [.4, .8, .4, 1])
        self.assertEqual([t["meta"]["pale"] for t in graph_figure(**{**args, "edge_widths": [3.9, 4, 1, 6]})["data"]
                          if t["name"] == "辺"], [.45, .25, .8, 1])   # 4 px is a ribbon
        faded = graph_figure(**args, edge_opacity=.45)["data"]
        self.assertEqual([t.get("opacity") for t in faded if t["name"] == "辺"], [.45, .8, .45, .45])
        self.assertFalse([t for t in faded if t["name"] == "辺の縁" or "fill" in t])
        # unlabelled graphs keep their lines; auto on them is asked for; 3D keeps the opaque underlay and tint
        nodes, edges = ["a", "b"], [["a", "b"], ["b", "a"]]
        plain = graph_figure(nodes, edges, directed=True)
        self.assertFalse([t for t in plain["data"] if t["name"] == "辺の縁" or "hue" in t.get("meta", {})])
        self.assertEqual(graph_figure(nodes, edges, directed=True, edge_outline=None), plain)
        self.assertEqual(graph_figure(nodes, edges, dims=3, edge_labels=["x", "y"])["data"][0]["opacity"], .45)
        asked = graph_figure(nodes, edges, edge_outline="auto", edge_widths=[4, 2])["data"]
        self.assertEqual((asked[0]["fillcolor"], "opacity" in asked[1]), (_rgba("#7794a0", .25), False))
        solid = graph_figure(nodes, edges, dims=3, edge_outline="auto", edge_widths=[4, 2])["data"]
        self.assertEqual([t["name"] for t in solid[:3]], ["辺の縁", "辺", "辺"])
        self.assertEqual(solid[1]["line"]["color"], _mix("#7794a0", "#ffffff", .25))
        for bad in ("Auto", "none", "AUTO"):
            with self.subTest(edge_outline=bad), self.assertRaises(ValueError):
                graph_figure(nodes, edges, edge_outline=bad)

    def test_graph_ribbons_are_closed_shapes_and_text_kinds_escalate_to_legible(self):
        from dragowing import _contrast, _ribbon

        def area(ring):
            return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:])) / 2
        # 🎀 a ribbon: centreline ± half, closed (first point repeated), every ring turning the same way
        ring = _ribbon([(0, 0), (5, 0), (10, 0)], None, 1, .5, .3)
        self.assertEqual((ring[0], {round(abs(y), 9) for _, y in ring}), (ring[-1], {.5}))
        back = _ribbon([(10, 0), (5, 0), (0, 0)], None, 1, .5, .3)
        self.assertTrue(area(ring) < 0 and area(back) < 0)
        # its arrowhead in the same ring: half + barb at the base (2 before the tip), narrowing to half at the tip
        head = _ribbon([(float(x), 0.) for x in range(11)], 8, 2, .5, 1)
        top = dict(sorted((x, y) for x, y in head if y > 0))
        self.assertEqual((max(top.values()), top[8.0], top[10.0]), (1.5, .5, .5))
        self.assertEqual([x for x, y in head if y == 1.5], [6.0])
        self.assertEqual((_contrast("#000000", "#ffffff"), round(_contrast("#767676", "#ffffff"), 2)), (21, 4.54))
        # 🔤 the CIRF transition graph: edge numbers and node names each have an item over a ribbon's border, so the
        # whole kind turns #1a1a1a with the weakest halo that passes (weak: one ring of 8 shadows .75 px out), white
        # as the farther of white/black from that text; every item alike
        args = dict(nodes=list("abcde"), directed=True,
                    positions={"a": [0, 0], "b": [.7, 1.3], "c": [1.6, 1.1], "e": [1.6, 0], "d": [1.6, -1.5]},
                    edges=[list(e) for e in ("ab", "ad", "ac", "bc", "ca", "cc", "dd", "de", "da", "ea", "ee")],
                    edge_labels=["40% (2)", "40% (2)", "20% (1)", "100% (1)", "50% (2)", "50% (2)", "90% (28)",
                                 "6% (2)", "3% (1)", "67% (2)", "33% (1)"],
                    edge_widths=[6.6, 6.6, 4.8, 12, 7.5, 7.5, 11.1, 3.58, 3.29, 9, 6],
                    edge_colors=["#d62728"] * 3 + ["#ff7f0e"] + ["#7f7f7f"] * 2 + ["#1f77b4"] * 3 + ["#9467bd"] * 2,
                    node_colors=["#d62728", "#ff7f0e", "#7f7f7f", "#1f77b4", "#9467bd"])
        spec = graph_figure(**args)
        nodes, numbers = spec["data"][-2:]
        halo = ("0.75px 0px 0.5px #ffffff, 0px 0.75px 0.5px #ffffff, -0.75px 0px 0.5px #ffffff, 0px -0.75px 0.5px #ffffff, "
                "0.53px 0.53px 0.5px #ffffff, -0.53px 0.53px 0.5px #ffffff, -0.53px -0.53px 0.5px #ffffff, "
                "0.53px -0.53px 0.5px #ffffff")
        for kind in (nodes, numbers):
            self.assertEqual(kind["textfont"], {"color": "#1a1a1a", "shadow": halo})
        first = numbers["meta"]["under"][0]   # the top-left "40% (2)", on the red a→b / a→c ribbons
        self.assertTrue(all([j, "line"] in first for j in (0, 1)), first)
        self.assertFalse([u for n, under in enumerate(nodes["meta"]["under"]) for u in under
                          if u == [len(spec["data"]) - 2, n]])   # node names clear their own markers now
        root = ET.fromstring(figure_svg(spec))
        drawn = [e for e in root.iter("{http://www.w3.org/2000/svg}text") if e.text == "40% (2)"]
        self.assertEqual([(e.get("fill"), e.get("stroke"), e.get("stroke-width")) for e in drawn],
                         [("#ffffff", "#ffffff", "1.5"), ("#1a1a1a", None, None)] * 2)
        # 🌗 a light ink: judged again on a dark page: its own colour (the ink stays), the halo black (from the ink)
        dark = figure_fence_spec(json.dumps({"kind": "graph", "args": {**args, "ink": "#e6edf3"}}))
        self.assertEqual(dark["data"][-1]["textfont"], {"shadow": halo.replace("#ffffff", "#000000")})
        # ✍️ text_halo fixes the level (k rings, .75 px apart, blur .5 px per ring) on every page; static_svg strokes
        # 1.5 px per ring beneath; "none" leaves the colour step alone
        for level, rings in (("none", 0), ("weak", 1), ("medium", 2), ("strong", 3)):
            with self.subTest(text_halo=level):
                fixed = graph_figure(**args, text_halo=level)
                font = fixed["data"][-1]["textfont"]
                self.assertEqual((font["color"], font.get("shadow", "").count("#ffffff")), ("#1a1a1a", 8 * rings))
                self.assertEqual(fixed["data"][-1]["meta"]["halo"], level)
                widths = {e.get("stroke-width") for e in ET.fromstring(figure_svg(fixed)).iter(
                    "{http://www.w3.org/2000/svg}text") if e.text == "40% (2)"}
                self.assertEqual(widths, {None, *([str(1.5 * rings).rstrip("0").rstrip(".")] if rings else [])})
                dark = figure_fence_spec(json.dumps({"kind": "graph", "args": {**args, "ink": "#e6edf3",
                                                                                "text_halo": level}}))
                self.assertEqual(dark["data"][-1].get("textfont", {}).get("shadow", "").count("#000000"), 8 * rings)
        self.assertIn("2.25px 0px 1.5px #ffffff", graph_figure(**args, text_halo="strong")["data"][-1]["textfont"]["shadow"])
        self.assertEqual(graph_figure(**args, text_halo="auto"), spec)
        for bad in (dict(text_halo="Weak"), dict(text_halo=True), dict(text_halo="weak", edge_labels=None),
                    dict(text_halo="weak", dims=3, positions=None)):
            with self.subTest(**{k: v for k, v in bad.items() if k == "text_halo"}), self.assertRaises(ValueError):
                graph_figure(**{**args, **bad})
        # a graph whose text lands on nothing keeps its text as it was
        clear = graph_figure(["a", "b"], [["a", "b"]], positions={"a": [0, 0], "b": [10, 0]}, edge_labels=["x"])
        self.assertFalse([t for t in clear["data"] if "textfont" in t])
        # … unless a halo is asked for: then both kinds get it, the colour as it was
        asked = graph_figure(["a", "b"], [["a", "b"]], positions={"a": [0, 0], "b": [10, 0]}, edge_labels=["x"],
                             text_halo="medium")
        self.assertEqual([set(t["textfont"]) for t in asked["data"] if "textfont" in t], [{"shadow"}] * 2)
        self.assertEqual([t["meta"]["under"] for t in clear["data"][-2:]], [[[], []], [[]]])

    def test_graph_nudges_only_labels_that_land_on_something(self):
        from dragowing import static_svg
        args = dict(nodes=list("abcde"), directed=True,
                    positions={"a": [0, 0], "b": [.7, 1.3], "c": [1.6, 1.1], "e": [1.6, 0], "d": [1.6, -1.5]},
                    edges=[list(e) for e in ("ab", "ad", "ac", "bc", "ca", "cc", "dd", "de", "da", "ea", "ee")],
                    edge_labels=["40% (2)", "40% (2)", "20% (1)", "100% (1)", "50% (2)", "50% (2)", "90% (28)",
                                 "6% (2)", "3% (1)", "67% (2)", "33% (1)"],
                    edge_widths=[6.6, 6.6, 4.8, 12, 7.5, 7.5, 11.1, 3.58, 3.29, 9, 6],
                    margin=dict(l=32, r=32, t=64, b=32))

        def texts(spec):
            # 🏷️ every drawn label's box in SVG px (static_svg's own text metrics), titles and legend aside
            root = ET.fromstring(figure_svg(spec))
            return [(float(e.get("x")) - w / 2, float(e.get("y")) - 6, float(e.get("x")) + w / 2, float(e.get("y")) + 6)
                    for e in root.iter("{http://www.w3.org/2000/svg}text")
                    if e.get("text-anchor") == "middle" and not e.get("stroke")   # 🔤 a halo aside
                    for w in [static_svg()._text_width(e.text, 12)]]

        for outline in (None, "#ffffff"):
            with self.subTest(edge_outline=outline):
                spec = graph_figure(**args, edge_outline=outline)
                self.assertEqual(spec, graph_figure(**args, edge_outline=outline))   # deterministic
                labels = spec["data"][-1]
                plain = graph_figure(**{**args, "edge_labels": None})
                self.assertEqual(spec["data"][-2]["x"], plain["data"][-1]["x"])   # nodes stay where they are
                at = dict(zip(labels["text"], zip(labels["x"], labels["y"])))
                # homes: t = .35 of the straight b→c and d→e, the middle of the curved a→c, the top of the e loop
                for text, home in (("100% (1)", (1.015, 1.23)), ("6% (2)", (1.6, -.975)), ("20% (1)", (.558, .902))):
                    self.assertGreater(max(abs(u - v) for u, v in zip(at[text], home)), .01, text)
                self.assertEqual([round(v, 6) for v in at["33% (1)"]], [1.992, .392])   # it touched nothing
                boxes = texts(spec)
                self.assertEqual(len(boxes), 16)
                # no two labels (edge or node names) overlap once nudged; before, "b" and "100% (1)" did
                self.assertFalse([(i, j) for i, p in enumerate(boxes) for j, q in enumerate(boxes[:i])
                                  if p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]])
        # a label that touches nothing keeps its exact spot on its edge (t = .35 of a straight edge)
        clear = graph_figure(["a", "b"], [["a", "b"]], positions={"a": [0, 0], "b": [10, 0]}, edge_labels=["x"])
        self.assertEqual((clear["data"][-1]["x"], clear["data"][-1]["y"]), ([3.5], [0.0]))
        plain = graph_figure(["a", "b", "c"], [["a", "b"], ["b", "c"]], directed=True)
        self.assertEqual(plain, graph_figure(["a", "b", "c"], [["a", "b"], ["b", "c"]], directed=True, edge_labels=None))

    def test_graph_declared_size_controls_scale_label_nudges_and_legend(self):
        from dragowing import _json_structure, static_svg
        sv = static_svg()
        ns = {"s": "http://www.w3.org/2000/svg"}
        opts = GRAPH_RENDER_ARGS
        for orientation in ("h", "v"):
            for width, height in ((624, 512), (1024, 640)):
                for outline in ("auto", "#ffffff"):
                    with self.subTest(orientation=orientation, width=width, height=height, outline=outline):
                        args = dict(opts, legend_orientation=orientation, edge_outline=outline, width=width,
                                    height=height, font_size=16)
                        spec = graph_figure(**args)
                        self.assertEqual(spec, graph_figure(**args))
                        self.assertEqual(spec, figure_fence_spec(_json_structure().dump_toon({"kind": "graph", "args": args})))
                        lay = spec["layout"]
                        self.assertEqual((lay["width"], lay["height"], lay["font"]["size"]), (width, height, 16))
                        root = ET.fromstring(figure_svg(spec))
                        self.assertEqual((int(root.get("width")), int(root.get("height"))), (width, height))
                        # Read the existing SVG plot box and the exact ranges in the Plotly-format spec:
                        # both axes have one common scale, unchanged by the decorated ribbons and moved labels.
                        plot = root.findall("s:rect", ns)[1]
                        pw, ph = (float(plot.get(key)) for key in ("width", "height"))
                        x, y = (lay[key]["range"] for key in ("xaxis", "yaxis"))
                        self.assertAlmostEqual(pw / (x[1] - x[0]), ph / (y[1] - y[0]), delta=.01)
                        legend = [{"name": row["label"]} for row in opts["legend"]]
                        m = opts["margin"]
                        if orientation == "h":
                            self.assertAlmostEqual(ph, height - m["t"] - m["b"] -
                                                   sv._legend_bottom_margin(legend, width - m["l"] - m["r"], 16), delta=.01)
                        else:
                            self.assertAlmostEqual(pw, width - m["l"] - m["r"] -
                                                   sv._legend_right_margin(legend, 16), delta=.01)
                        self.assertEqual({row.text for row in root.iter("{http://www.w3.org/2000/svg}text")
                                          if not row.get("stroke") and row.get("font-size") == "16"},
                                         set(opts["node_labels"].values()) | set(opts["edge_labels"]) |
                                         {row["label"] for row in opts["legend"]})
                        nodes = next(t for t in spec["data"] if t["name"] == "節点")
                        edges = [t for t in spec["data"] if t["name"] == "辺"]
                        self.assertEqual(list(zip(nodes["x"], nodes["y"])), [tuple(opts["positions"][n]) for n in opts["nodes"]])
                        self.assertEqual(sorted((i, e) for t in edges for i, e in zip(t["meta"]["edge_indices"], t["meta"]["edges"])),
                                         list(enumerate(opts["edges"])))
        # Width actually binds in a wide graph: a different native width changes the px-to-data scale.
        wide = dict(nodes=["a", "b"], edges=[["a", "b"]], positions={"a": [0, 0], "b": [12, 1]},
                    edge_labels=["関係"], edge_widths=[6], height=512, font_size=16)
        narrow, large = [graph_figure(**wide, width=w) for w in (624, 1024)]
        self.assertNotEqual(narrow["data"][0]["x"], large["data"][0]["x"])  # ribbon regenerated, not just layout resize
        old = graph_figure(**opts)
        old["layout"].update(width=624, height=512)
        old["layout"]["font"]["size"] = 16
        native = graph_figure(**opts, width=624, height=512, font_size=16)
        relation = lambda spec: next(t for t in spec["data"] if t["name"] == "関係")
        self.assertNotEqual((relation(old)["x"], relation(old)["y"]), (relation(native)["x"], relation(native)["y"]))
        self.assertEqual(figure_fence_text(self.body("graph", opts)),
                         figure_fence_text(self.body("graph", dict(opts, width=624, height=512, font_size=16))))

    def test_graph_declared_render_dimensions_reject_invalid_geometry(self):
        for bad in ({"width": True}, {"height": 0}, {"width": 1.5}, {"height": float("inf")},
                    {"width": -1}, {"font_size": 0}, {"font_size": 129}, {"font_size": True},
                    {"dims": 3, "width": 624}, {"width": 160}, {"height": 180},
                    {"width": 624, "margin": {"l": 624}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                graph_figure(["a", "b"], [["a", "b"]], edge_labels=["関係"], **bad)
        with self.assertRaisesRegex(ValueError, "no plot area"):
            graph_figure(**dict(GRAPH_RENDER_ARGS, width=320, height=512, font_size=16, legend_orientation="v"))

    def test_graph_legend_says_what_each_color_means_in_plotly_svg_and_text(self):
        toon = ("kind: graph\nargs:\n  nodes[2]: a,b\n  edges[2]:\n    - [2]: a,b\n    - [2]: b,b\n  directed: true\n"
                "  node_colors[2]: \"#d62728\",\"#1f77b4\"\n  edge_colors[2]: \"#d62728\",\"#9467bd\"\n"
                "  legend[3]{color,label}:\n    \"#d62728\",mainのCIが赤\n    \"#1f77b4\",EoRR強化が未済\n"
                "    \"#9467bd\",自己遷移\n  legend_orientation: h\n  ink: \"#e6edf3\"\n")
        spec = figure_fence_spec(toon)
        plain = graph_figure(["a", "b"], [["a", "b"], ["b", "b"]], directed=True,
                             node_colors=["#d62728", "#1f77b4"], edge_colors=["#d62728", "#9467bd"])
        keys = [t for t in spec["data"] if t.get("meta", {}).get("role") == "legend"]
        self.assertEqual([(t["name"], t["mode"]) for t in keys],
                         [("mainのCIが赤", "lines+markers"), ("EoRR強化が未済", "markers"), ("自己遷移", "lines")])
        self.assertTrue(all(t["x"] == [None] and t["y"] == [None] for t in keys))  # nothing drawn in the plot
        drawn = spec["data"][:-3]
        self.assertTrue(all(t["showlegend"] is False for t in drawn))
        self.assertEqual([{k: v for k, v in t.items() if k != "showlegend"} for t in drawn], plain["data"])
        layout = spec["layout"]
        self.assertEqual((layout["showlegend"], layout["legend"], layout["font"]["color"]),
                         (True, {"orientation": "h"}, "#e6edf3"))
        self.assertEqual(layout["paper_bgcolor"], "rgba(0,0,0,0)")
        root = ET.fromstring(figure_svg(spec))
        texts = {n.text: n.get("fill") for n in root.iter("{http://www.w3.org/2000/svg}text")}
        self.assertEqual({texts[k] for k in ("mainのCIが赤", "EoRR強化が未済", "自己遷移")}, {"#e6edf3"})
        self.assertNotIn("white", {n.get("fill") for n in root.iter("{http://www.w3.org/2000/svg}rect")})
        text = figure_fence_text(toon)
        self.assertIn("凡例: #d62728 mainのCIが赤", text)
        self.assertIn("凡例: #9467bd 自己遷移", text)
        self.assertFalse(plain["layout"]["showlegend"])
        self.assertNotIn("legend", plain["layout"])
        ok = dict(nodes=["a", "b"], edges=[["a", "b"]], edge_colors=["#d62728"])
        for bad in ({"legend": []}, {"legend": [{"color": "#000000", "label": "x"}]},
                    {"legend": [{"color": "#d62728", "label": " "}]},
                    {"legend": [{"color": "#d62728", "label": "x", "extra": 1}]},
                    {"legend": [{"color": "#d62728", "label": "x"}, {"color": "#D62728", "label": "y"}]},
                    {"legend": [{"color": "red", "label": "x"}]},
                    {"legend_orientation": "h"},
                    {"legend": [{"color": "#d62728", "label": "x"}], "legend_orientation": "diag"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                graph_figure(**ok, **bad)

    def test_pie_and_grouped_bars_cover_the_basic_traces(self):
        toon = "kind: pie\nargs:\n  labels[3]: 赤,青,緑\n  values[3]: 5,3,2\n  hole: 0.4\n"
        spec = figure_fence_spec(toon)
        self.assertEqual(spec, pie_figure(["赤", "青", "緑"], [5, 3, 2], hole=.4))
        self.assertEqual(spec["data"][0]["type"], "pie")
        svg = figure_svg(spec)
        self.assertEqual(svg.count(b"<path"), 3)
        text = figure_fence_text(toon)
        self.assertIn("赤", text)
        self.assertIn("50.0%", text)
        for bad in (dict(labels=[], values=[]), dict(labels=["a", "a"], values=[1, 1]),
                    dict(labels=["a"], values=[0]), dict(labels=["a"], values=[-1]),
                    dict(labels=["a"], values=[1], hole=.95), dict(labels=["a"], values=[1], textinfo="x"),
                    dict(labels=["a"], values=[1], colors=["red"])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pie_figure(**bad)
        args = dict(labels=["x", "y"], orientation="v", barmode="group",
                    series=[{"name": "s1", "values": [3, -1]}, {"name": "s2", "values": [2, 4]}])
        bars = figure_fence_spec(self.body("stacked-bar", args))
        self.assertEqual(bars["layout"]["barmode"], "group")
        lines = figure_fence_text(self.body("stacked-bar", args)).splitlines()
        self.assertTrue(lines[1].startswith("x │█") and lines[2].startswith("  │▓"))
        self.assertTrue(lines[3].startswith("y │-█"))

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

    def test_toon_fence_is_the_same_record(self):
        """📜 a fence written as TOON (Ironmate's dump_toon) builds, draws and prints the same figure as its JSON."""
        import random
        import dragowing as dw
        rng = random.Random()
        value = lambda: rng.uniform(1, 10) * 10 ** -rng.randint(1, 12)
        cases = [("series", dict(x=[0, 1, 2], y=[value(), None, value()], title="観測")),
                 ("multi-series", dict(series=[{"name": "上", "x": [0, 1], "y": [value(), value()]},
                                               {"name": "下", "x": [0, 1], "y": [None, value()]}])),
                 ("matrix", dict(x=["A", "B"], y=["X"], z=[[value(), None]])),
                 ("bar", dict(labels=["前", "後"], values=[value(), value()], value_suffix=" 秒"))]
        for kind, args in cases:
            with self.subTest(kind=kind):
                body = self.body(kind, args)
                toon = dw._json_structure().dump_toon({"kind": kind, "args": args})
                self.assertFalse(toon.lstrip().startswith("{"))
                self.assertEqual(figure_fence_spec(toon), figure_fence_spec(body))
                self.assertEqual(figure_fence_html(toon), figure_fence_html(body))
                self.assertEqual(figure_fence_text(toon), figure_fence_text(body))
        for source in ("kind: bar\nkind: graph\nargs:\n  labels[1]: x\n  values[1]: 1\n",
                       "kind: bar\nargs:\n  labels[2]: x\n  values[1]: 1\n",
                       "kind: raw\nargs:\n  labels[1]: x\n",
                       "kind: bar\nargs:\n  labels[1]: x\n  values[1]: NaN\n",
                       '{"kind": "bar", "args": }'):
            with self.subTest(source=source), self.assertRaises(ValueError):
                figure_fence_spec(source)

    def test_line_charts_move_x_with_one_scroll_strip_and_no_script(self):
        """🎚️ series / multi-series: x moves by native scrolling (scroll-snap), not by buttons."""
        ys = [[0, 28.347, 48.658, 63.212, 73.640, 81.112, 86.466, 90.303, 93.052, 95.021, 96.433],
              [0, 14.173, 24.329, 31.606, 50.994, 64.885, 74.839, 81.972, 87.082, 90.744, 93.368],
              [0, 0, 0, 0, 28.347, 48.658, 63.212, 73.640, 81.112, 86.466, 90.303]]
        names = ["混合のみ", "半分が遅延", "すべて遅延"]
        args = dict(x_title="モデル時刻", title="観測槽", series=[
            {"name": n, "x": list(range(11)), "y": y} for n, y in zip(names, ys)])
        rendered = figure_fence_html(self.body("multi-series", args))
        self.assertEqual(rendered.count('<figure class="dragowing-figure">'), 1)
        self.assertNotIn("<script", rendered)
        self.assertNotIn("<button", rendered)
        self.assertNotIn('type="radio"', rendered)
        for rule in ("scroll-snap-type:x mandatory", "scroll-timeline:--dw-scrub x",
                     "timeline-scope:--dw-scrub", "animation-timeline:--dw-scrub"):
            self.assertIn(rule, rendered)
        self.assertNotIn("@supports", rendered)
        cards = re.findall(r"<li>(.*?)</li>", rendered)
        self.assertEqual(len(cards), 11)
        self.assertIn("<b>モデル時刻 6</b>", cards[6])
        self.assertEqual(re.findall(r"</i>[^<]* ([0-9.]+)</span>", cards[6]), ["86.466", "74.839", "63.212"])
        root = ET.fromstring(figure_svg(multi_series_figure(**args)))
        self.assertEqual(geometry(inline_svg(rendered)), geometry(root))  # the drawing itself is unchanged
        width, height = float(root.get("width")), float(root.get("height"))
        area = next(root.iter("{http://www.w3.org/2000/svg}clipPath"))[0]
        left, top, w, h = (float(area.get(k)) for k in ("x", "y", "width", "height"))
        pct = lambda v, whole: f"{round(v / whole * 100, 3)}%"
        cursor = re.search(r"@keyframes dw-[0-9a-f]{12}-x\{((?:[^{}]|\{[^}]*\})*)\}", rendered).group(1)
        self.assertTrue(cursor.startswith(f"0.0%{{left:{pct(left, width)}}}"), cursor)
        self.assertTrue(cursor.endswith(f"100.0%{{left:{pct(left + w, width)}}}"), cursor)
        # The lines run from 0 (the bottom) to 96.433 (the top), so the dots sit on them.
        frames = dict(re.findall(r"@keyframes dw-[0-9a-f]{12}-(\w+)\{((?:[^{}]|\{[^}]*\})*)\}", rendered))
        lowest = re.search(r"30.0%\{[^}]*top:([0-9.]+%)", frames["2"]).group(1)
        highest = re.search(r"100.0%\{[^}]*top:([0-9.]+%)", frames["0"]).group(1)
        self.assertEqual((lowest, highest), (pct(top + h, height), pct(top, height)))

    def test_scroll_strip_keeps_gaps_escapes_names_and_skips_what_is_not_numeric_x(self):
        gap = figure_fence_html(self.body("series", dict(x=[0, 1, 2], y=[1, None, 3], name="<b>観測</b>")))
        self.assertIn("&lt;b&gt;観測&lt;/b&gt; —</span>", gap)
        self.assertIn("50.0%{left:", gap)
        self.assertRegex(gap, r"50\.0%\{left:[0-9.]+%;top:[0-9.]+%;opacity:0\}")
        self.assertNotIn("<b>観測</b>", gap)
        for kind, args in (("series", dict(x=["a", "b"], y=[1, 2])), ("series", dict(x=[1], y=[1])),
                           ("graph", dict(nodes=["a", "b"], edges=[["a", "b"]]))):
            with self.subTest(kind=kind, args=args):
                plain = figure_fence_html(self.body(kind, args))
                self.assertNotIn("dw-scrub", plain)
                self.assertTrue(plain.startswith('<figure class="dragowing-figure"><svg '))

    def test_scroll_readout_uses_its_container_and_local_cursor_geometry(self):
        args = dict(x=[-0.5, 0, 0.5], y=[0.1, 1, 0.1],
                    name="反射率の長いラベル" + "A" * 80, x_title="離調（FSR比）")
        rendered = figure_fence_html(self.body("series", args))
        for rule in ("container-type:inline-size", "min-width:0;width:100%",
                     "overflow-wrap:anywhere", "@container (min-width:28rem)"):
            self.assertIn(rule, rendered)
        self.assertRegex(rendered, r'class="dw-cursor" aria-hidden="true" style="animation-name:dw-[0-9a-f]{12}-x;top:[0-9.]+%;height:[0-9.]+%"')
        self.assertNotRegex(rendered, r'\.dw-cursor\{[^}]*\btop:')
        self.assertIn("離調（FSR比） 0", rendered)
        self.assertNotIn("<script", rendered)

    def test_repeated_x_is_not_silently_reduced_to_one_readout(self):
        args = dict(x=[0, 1, 1, 2], y=[0, 1, 2, 3], name="往復")
        source = self.body("series", args)
        spec = figure_fence_spec(source)
        self.assertEqual(spec["data"][0]["y"], [0, 1, 2, 3])
        rendered = figure_fence_html(source)
        self.assertNotIn("dw-read", rendered)
        self.assertEqual(geometry(inline_svg(rendered)), geometry(ET.fromstring(figure_svg(spec))))

    def test_graph_steps_move_packets_along_input_edges_with_one_scroll_strip(self):
        """📨 graph steps: one scroll strip, a start card then one card per step; packets ride the edge curves."""
        args = dict(nodes=["a", "sw", "b", "c"], edges=[["a", "sw"], ["sw", "b"], ["sw", "c"], ["b", "sw"]],
                    positions={"a": [0, 1], "sw": [2, 1], "b": [4, 2], "c": [4, 0]}, directed=True,
                    node_labels={"a": "PC-A", "sw": "SW", "b": "PC-B", "c": "PC-C"},
                    steps=[{"from": "a", "to": "sw", "text": ".20 のMACは誰？", "color": "#f97316"},
                           {"from": "sw", "to": ["b", "c"], "text": "<全員へ>"},
                           {"from": "b", "to": "sw", "text": "返事は本人だけ", "color": "#16a34a"},
                           {"from": "sw", "to": "a", "text": "PC-Aに届く", "color": "#16a34a"}])
        rendered = figure_fence_html(self.body("graph", args))
        self.assertNotIn("<script", rendered)
        self.assertNotIn("<button", rendered)
        for rule in ("scroll-snap-type:x mandatory", "scroll-timeline:--dw-scrub x", "animation-timeline:--dw-scrub"):
            self.assertIn(rule, rendered)
        cards = re.findall(r"<li>(.*?)</li>", rendered)
        self.assertEqual(len(cards), 5)
        self.assertIn("出発前", cards[0])
        self.assertIn("<b>②</b><span>&lt;全員へ&gt;</span>", cards[2])
        self.assertEqual(rendered.count('class="dw-dot dw-packet"'), 2)   # the broadcast needs two points
        plain = dict(args)
        plain.pop("steps")
        root = ET.fromstring(figure_svg(graph_figure(**plain)))
        self.assertEqual(geometry(inline_svg(rendered)), geometry(root))   # the drawing itself is unchanged
        width, height = float(root.get("width")), float(root.get("height"))
        circles = [(float(c.get("cx")), float(c.get("cy"))) for c in root.iter("{http://www.w3.org/2000/svg}circle")][:4]
        node = {n: (round(x / width * 100, 3), round(y / height * 100, 3)) for n, (x, y) in zip(args["nodes"], circles)}
        frames = dict(re.findall(r"@keyframes dw-[0-9a-f]{12}-(p\d)\{((?:[^{}]|\{[^}]*\})*)\}", rendered))
        at = lambda frame, pct: tuple(float(v) for v in re.search(
            re.escape(pct) + r"%\{left:([0-9.]+)%;top:([0-9.]+)%", frame).groups())
        close = lambda p, q: all(abs(u - v) <= 0.01 for u, v in zip(p, q))
        p0, p1 = frames["p0"], frames["p1"]
        for pct, where in (("0", "a"), ("25.0", "sw"), ("50.0", "b"), ("75.0", "sw"), ("100.0", "a")):
            self.assertTrue(close(at(p0, pct), node[where]), (pct, where, p0))
        self.assertTrue(close(at(p1, "50.0"), node["c"]), p1)
        self.assertRegex(p1, r"^0%\{[^}]*opacity:0\}25\.0%\{opacity:0\}25\.001%")   # hidden until the broadcast
        self.assertIn("50.001%{opacity:0}", p1)            # and gone again after it
        self.assertIn("background-color:#16a34a", p0)
        text = figure_fence_text(self.body("graph", args))
        self.assertIn("2. SW → PC-B, PC-C: <全員へ>", text)

    def test_figures_embedded_twice_keep_each_shared_style_once(self):
        """🧹 #262: the strip's shared sheet and each chart's own frames appear once on a page; legend dots carry no style."""
        series = self.body("multi-series", dict(x_title="t", series=[
            {"name": n, "x": [0, 1, 2], "y": [k, k + 1, k]} for k, n in enumerate(("A", "B", "C"))]))
        other = self.body("series", dict(x=[0, 1, 2, 3], y=[3, 1, 2, 0], name="D"))
        graph = self.body("graph", dict(nodes=["a", "b"], edges=[["a", "b"]], positions={"a": [0, 0], "b": [1, 0]},
                                        steps=[{"from": "a", "to": "b", "text": "go"}]))
        page = "<style>p{margin:0}</style>" + "".join(figure_fence_html(b) for b in (series, other, graph)) * 2
        styles = re.findall(r"<style>(.*?)</style>", page, re.S)
        self.assertEqual(len(styles), 13)                                     # before: every figure repeats them
        once = figure_css_once(page)
        kept = re.findall(r"<style>(.*?)</style>", once, re.S)
        self.assertEqual(len(kept), len(set(kept)))                           # each block once …
        self.assertEqual(sorted(kept), sorted(set(styles)))                   # … and none lost
        self.assertEqual(once.count(".dw-scrub{"), 1)
        self.assertEqual(once.count("p{margin:0}"), 1)                        # another sheet is left as it is
        self.assertEqual(once.count('<figure class="dragowing-figure">'), 6)  # every figure stays
        self.assertEqual(figure_css_once(once), once)
        self.assertNotIn('<i style=', page)
        one = figure_fence_html(series)
        self.assertRegex(one, r'<ol class="dw-read" tabindex="0" style="--dw-c0:#1f77b4;--dw-c1:light-dark\(#[0-9a-f]{6},#ff7f0e\);--dw-c2:light-dark\(#[0-9a-f]{6},#2ca02c\)"')
        for n in range(3):
            self.assertIn(f".dw-read>li>span:nth-of-type({n + 1})>i{{color:var(--dw-c{n})}}", one)
        self.assertEqual(one.count("<i>●</i>"), 9)                            # 3 readings × 3 series

    def test_same_animation_in_different_figures_is_named_by_content_and_kept_once(self):
        """🎞️ #737/#689: keyframes are named by their content hash, so two figures with one cursor share it."""
        first = self.body("series", dict(x=[0, 1, 2], y=[0, 1, 0], name="A"))
        second = self.body("series", dict(x=[0, 1, 2], y=[1, 2, 3], name="B"))
        a, b = figure_fence_html(first), figure_fence_html(second)
        cursor = r"@keyframes (dw-[0-9a-f]{12}-x)\{((?:[^{}]|\{[^}]*\})*)\}"
        [(name_a, body_a)], [(name_b, body_b)] = re.findall(cursor, a), re.findall(cursor, b)
        self.assertEqual((name_a, body_a), (name_b, body_b))             # same movement, same name
        self.assertEqual(name_a[3:15], hashlib.sha256(body_a.encode()).hexdigest()[:12])
        self.assertIn(f"animation-name:{name_a};", b)
        dots = r"@keyframes (dw-[0-9a-f]{12}-0)\{"
        self.assertNotEqual(re.findall(dots, a), re.findall(dots, b))   # different dots stay distinct
        once = figure_css_once(a + b)
        self.assertEqual(once.count(f"@keyframes {name_a}{{"), 1)          # the shared cursor is written once
        self.assertEqual(len(re.findall(dots, once)), 2)                  # each dot still has its frames
        self.assertEqual(figure_css_once(once), once)

    def test_graph_steps_follow_only_input_edges_in_2d(self):
        base = dict(nodes=["a", "b", "c"], edges=[["a", "b"]])
        for steps, extra in (([{"from": "a", "to": "c", "text": "x"}], {}),
                             ([{"from": "a", "to": "b"}], {}),
                             ([{"from": "a", "to": "b", "text": "x", "via": "c"}], {}),
                             ([], {}),
                             ([{"from": "a", "to": "b", "text": "x"}], {"dims": 3})):
            with self.subTest(steps=steps, extra=extra), self.assertRaises(ValueError):
                figure_fence_spec(self.body("graph", dict(base, steps=steps, **extra)))
        back = figure_fence_spec(self.body("graph", dict(base, steps=[{"from": "b", "to": "a", "text": "戻り"}])))
        hop = back["layout"]["meta"]["steps"][0]["hops"][0]
        self.assertEqual(hop, list(reversed(figure_fence_spec(self.body("graph", dict(
            base, steps=[{"from": "a", "to": "b", "text": "行き"}])))["layout"]["meta"]["steps"][0]["hops"][0])))

    def test_hostile_text_remains_image_data(self):
        body = self.body("bar", dict(labels=["<script>"], values=[3],
                                    title='"><script>alert(1)</script>'))
        self.assertNotIn("<script", figure_fence_html(body))


class IlluminationTest(unittest.TestCase):
    """💡 One display-only rule for any figure: night page, tube-light colours, own-colour glow, optional hue cycle."""

    def specs(self):
        return {"bar": bar_figure(["a", "b"], [1, 2]), "pie": pie_figure(["a", "b"], [1, 2]),
                "series": series_figure([1, 2], [2, 1]),
                "spatial": spatial_figure(elements=[
                    {"type": "ellipse", "name": "人", "center": [1, 1], "rx": .3, "color": "#287bdb", "width": 3},
                    {"type": "polygon", "name": "視野", "points": [[0, 0], [2, 0], [1, 2]], "color": "#287bdb",
                     "fill": True, "fillcolor": "#287bdb", "opacity": .2},
                    {"type": "polyline", "name": "線", "points": [[0, 0], [2, 2]], "color": "#d94f3d", "width": 2}])}

    def test_any_kind_is_lit_without_changing_the_input_or_the_data(self):
        for kind, spec in self.specs().items():
            with self.subTest(kind=kind):
                before = json.dumps(spec, sort_keys=True)
                lit = figure_illumination(spec)
                self.assertEqual(json.dumps(spec, sort_keys=True), before)
                self.assertEqual(lit["layout"]["paper_bgcolor"], "#0b1030")
                self.assertEqual(lit["layout"]["meta"]["illumination"], {"glow": 3, "cycle_s": None})
                for was, now in zip(spec["data"], lit["data"]):
                    self.assertEqual({k: was.get(k) for k in ("x", "y", "values", "labels")},
                                     {k: now.get(k) for k in ("x", "y", "values", "labels")})
                drawn = figure_svg(lit).decode("utf-8")
                ET.fromstring(drawn)
                self.assertIn('<filter id="glow-3-', drawn)
                self.assertNotIn("@keyframes", drawn)

    def test_colours_take_turns_and_one_colour_stays_one(self):
        spec = self.specs()["spatial"]
        lit = figure_illumination(spec, colors=["#ffffff", "#ff9d2e"], glow=0, cycle_s=8)
        text = json.dumps(lit["data"])
        self.assertNotIn("#287bdb", text)
        self.assertNotIn("#d94f3d", text)
        self.assertIn("#ffffff", text)
        self.assertIn("#ff9d2e", text)
        area = lit["data"][1]   # the see-through area keeps its alpha, in its mark's colour
        self.assertEqual((area["fillcolor"], area["opacity"]), ("#ffffff", .2))
        written = {"data": [{"type": "scatter", "x": [0], "y": [0], "fillcolor": "rgba(40,123,219,0.2)"}], "layout": {}}
        self.assertEqual(figure_illumination(written)["data"][0]["fillcolor"], "rgba(51,146,255,0.2)")
        drawn = figure_themed_svg(lit, label="夜")
        self.assertNotIn("<filter", drawn)
        self.assertIn("hue-rotate(360deg)", drawn)
        self.assertIn("prefers-reduced-motion:reduce", drawn)
        hue = figure_illumination(spec)   # no palette: the hue stays, as a tube light
        self.assertIn("#3392ff", json.dumps(hue["data"]))

    def test_fence_option_and_refusals(self):
        toon = 'kind: bar\nargs:\n  labels[2]: a,b\n  values[2]: 1,2\n'
        self.assertEqual(figure_fence_spec(toon + "  illumination: true\n")["layout"]["meta"]["illumination"]["glow"], 3)
        lit = figure_fence_spec(toon + '  illumination:\n    colors[2]: "#ff5db1","#5de0ff"\n    glow: 5\n    cycle_s: 12\n')
        self.assertEqual(lit["layout"]["meta"]["illumination"], {"glow": 5, "cycle_s": 12})
        self.assertIn("filter", figure_fence_html(toon + "  illumination: true\n"))
        for bad in ("  illumination: false\n", "  illumination:\n    speed: 1\n", "  illumination:\n    glow: 99\n",
                    "  illumination:\n    cycle_s: 0\n", '  illumination:\n    colors[1]: red\n',
                    '  illumination:\n    night: "#123"\n'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                figure_fence_spec(toon + bad)


if __name__ == "__main__":
    unittest.main()


class FigureAltTests(unittest.TestCase):
    def render(self, kind, **args):
        body = "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])
        return figure_fence_html(body)

    def test_alt_is_the_visible_title_and_untitled_figures_keep_the_fixed_text(self):
        cases = [
            ("bar", dict(labels=["a"], values=[1], title="売上 & 利益"), 'aria-label="売上 &amp; 利益"'),
            ("series", dict(x=[0, 1], y=[0, 1], title="上<br>下"), 'aria-label="上 下"'),
            ("graph", dict(nodes=["a", "b"], edges=[["a", "b"]], title="A &amp; B"),
             'aria-label="A &amp;amp; B"'),
            ("graph", dict(nodes=["a", "b"], edges=[["a", "b"]], title='<i>G</i> "q"'),
             'aria-label="&lt;i&gt;G&lt;/i&gt; &quot;q&quot;"'),
            ("bar", dict(labels=["a"], values=[1], title="<b></b>"), 'aria-label="DRAgoWing figure"'),
            ("bar", dict(labels=["a"], values=[1]), 'aria-label="DRAgoWing figure"'),
        ]
        for kind, args, expected in cases:
            with self.subTest(kind=kind, title=args.get("title")):
                rendered = self.render(kind, **args)
                self.assertIn(expected, rendered)
                self.assertNotIn("<img src=x", rendered)

    def test_title_markup_is_escaped_in_the_attribute(self):
        rendered = self.render("bar", labels=["a"], values=[1],
                               title='<img src=x onerror=alert(1)> "q"')
        self.assertIn('aria-label="&lt;img src=x onerror=alert(1)&gt; &quot;q&quot;"', rendered)
        self.assertNotIn("<img", rendered)

    def test_alt_falls_back_when_the_title_is_not_text(self):
        self.assertEqual(figure_fence_alt({"layout": {"title": {"text": 3}}}), "DRAgoWing figure")
        self.assertEqual(figure_fence_alt({"layout": {"title": "文字列の題"}}), "文字列の題")
        self.assertEqual(figure_fence_alt({}, animated=True), "DRAgoWing animated figure")


class AxisContractTests(unittest.TestCase):
    axes = {"x": {"label": "ターン", "type": "category"},
            "y": {"label": "HP", "type": "discrete", "min": 0, "max": 100, "step": 20}}

    def test_turn_order_and_gaps(self):
        args = dict(x=[3, 1, 2], y=[80, None, 60], axes=self.axes)
        source = json.dumps(dict(kind="series", args=args))
        spec = figure_fence_spec(source)
        self.assertEqual(spec["layout"]["xaxis"]["categoryarray"], [3, 1, 2])
        self.assertEqual(spec["layout"]["yaxis"]["dtick"], 20)
        self.assertEqual(spec["data"][0]["y"], args["y"])
        self.assertIn("ターン", figure_svg(spec).decode())
        page = figure_fence_html(source)
        self.assertLess(page.index("ターン 3"), page.index("ターン 1"))
        text = figure_fence_text(source)
        self.assertIn("ターン", text)
        self.assertLess(text.index("3 | 80"), text.index("1 | 欠測"))
        self.assertNotIn("(s)", text)

    def test_non_square_matrix(self):
        axes = {"x": {"label": "位置", "unit": "m", "type": "continuous"},
                "y": {"label": "層", "type": "category", "reverse": True}}
        args = dict(x=[0, 1, 5], y=["上", "下"], z=[[1, 4], [2, None], [3, 6]],
                    axes=axes, matrix_order="xy")
        source = json.dumps(dict(kind="matrix", args=args))
        spec = figure_fence_spec(source)
        self.assertEqual(spec["data"][0]["z"], [[1, 2, 3], [4, None, 6]])
        self.assertEqual(spec["layout"]["yaxis"]["autorange"], "reversed")
        self.assertEqual(spec["layout"]["xaxis"]["type"], "linear")
        self.assertEqual(spec["layout"]["xaxis"]["range"], [-0.5, 7])
        # 🖍️ the declared unit stands out in the drawing (plotly's <b>, the same run bold in the static SVG) and reads plain in the text
        self.assertEqual(spec["layout"]["xaxis"]["title"]["text"], "位置 (<b>m</b>)")
        self.assertIn("位置 (m)", figure_fence_text(source))
        self.assertNotIn("<b>", figure_fence_text(source))
        self.assertIn('位置 (<tspan font-weight="bold">m</tspan>)</text>', figure_svg(spec).decode())
        with self.assertRaises(ValueError):
            matrix_figure(**dict(args, matrix_order="yx"))

    def test_invalid_axes(self):
        for change in ({"step": 0}, {"step": .001}, {"type": "log"}, {"label": ""},
                       {"reverse": 1}, {"unit": 1}, {"max": -1}, {"unknown": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                series_figure([1], [2], axes=dict(self.axes, y=dict(self.axes["y"], **change)))
        with self.assertRaises(ValueError):
            series_figure([1], [1.5], axes=self.axes)
        with self.assertRaises(ValueError):
            series_figure([1], [2], axes=self.axes, x_title="time")

    def test_axis_type_is_one_of_three_names(self):
        """🧭 axes.type is exactly category / discrete / continuous: the old synonym and any other word are refused."""
        for kind in ("ordinal", "linear", "", None):
            axes = {"x": {"label": "ターン", "type": kind}, "y": {"label": "HP", "type": "continuous"}}
            with self.subTest(type=kind), self.assertRaisesRegex(ValueError, "category, discrete or continuous"):
                figure_fence_spec(json.dumps(dict(kind="series", args=dict(x=[1, 2], y=[3, 4], axes=axes))))

    def test_multiple_series_share_order(self):
        spec = multi_series_figure([dict(x=[2, 1], y=[4, 2]), dict(x=[1, 3], y=[3, 1])],
                                   axes=self.axes)
        self.assertEqual(spec["layout"]["xaxis"]["categoryarray"], [2, 1, 3])

class IlluminateSvgTest(unittest.TestCase):
    """💡 The same rule on any finished SVG, however it was drawn."""

    SVG = ('<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 20">'
           '<mask id="m"><rect width="40" height="20" fill="white"/></mask>'
           '<rect width="40" height="20" fill="#ffffff"/>'
           '<line x1="1" y1="5" x2="39" y2="5" stroke="#287bdb"/>'
           '<circle cx="9" cy="9" r="3" style="fill:light-dark(#101010,#287bdb); stroke: currentColor"/>'
           '<path d="M0 0h4v4z" fill="rgba(217,79,61,0.2)"/><text x="2" y="18">#287bdb のまま</text></svg>\n')

    def lit(self, **options):
        return static_svg().illuminate_svg(self.SVG, **options)

    def test_tags_change_and_words_and_geometry_do_not(self):
        drawn = self.lit()
        root = ET.fromstring(drawn.split("\n", 1)[1])
        self.assertEqual(root.get("fill"), "#f4f7ff")   # what named no fill
        self.assertIn(">#287bdb のまま</text>", drawn)
        self.assertIn('<mask id="m"><rect width="40" height="20" fill="white"/></mask>', drawn)
        self.assertEqual(drawn.count('fill="#0b1030"'), 2)   # the night paper and the old white paper
        self.assertIn('stroke="#3392ff"', drawn)
        self.assertIn('style="fill:#3392ff; stroke: #f4f7ff"', drawn)
        self.assertRegex(drawn, r'fill="rgba\(255,\d+,\d+,0\.2\)"')
        self.assertIn('filterUnits="userSpaceOnUse"', drawn)   # a flat line has no box of its own to blur in
        for part in ('x1="1" y1="5" x2="39" y2="5"', 'd="M0 0h4v4z"'):
            self.assertIn(part, drawn)

    def test_palette_cycle_and_refusals(self):
        drawn = self.lit(colors=["#ff9d2e"], glow=0, cycle_s=6, id_prefix="face")
        self.assertNotIn("<filter", drawn)
        self.assertIn("face-hue-turn 6s", drawn)
        self.assertNotIn('stroke="#287bdb"', drawn)
        for bad in ("<p>no</p>", "<svg/>", "<svg><g/></svg>"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                static_svg().illuminate_svg(bad)
        with self.assertRaises(ValueError):
            self.lit(colors=["red"])

    def test_a_themed_drawing_is_lit_too(self):
        themed = figure_themed_svg(series_figure([1, 2], [2, 1]), label="図")
        drawn = static_svg().illuminate_svg(themed)
        self.assertNotIn("light-dark(", drawn)
        self.assertNotIn('="currentColor"', drawn)

