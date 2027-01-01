"""One native figure spacing policy: actual axes, labels and data stay intact."""
from copy import deepcopy
import json
import unittest
import xml.etree.ElementTree as ET

from dragowing import (figure_spacing_options, figure_spacing, figure_svg, figure_themed_svg,
                       figure_fence_spec, figure_fence_html, figure_markdown, figure_fence_text,
                       bar_figure, breakdown_figure, graph_figure, grid_figure, matrix_figure,
                       multi_series_figure, series_figure, spatial_figure, static_svg)


def body(kind, **args):
    return "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])


def plot_rect(spec):
    root = ET.fromstring(figure_svg(spec))
    return next(node for node in root.iter() if node.tag.endswith("clipPath"))[0]


def plot_area(spec):
    rectangle = plot_rect(spec)
    return float(rectangle.get("width")) * float(rectangle.get("height"))


def compact_chart_cases():
    """Small reference projections of existing Portfolio/Aoi TOON examples.

    Signed bars: Portfolio 942be6a vendor/estimate-transition-scrolls.md.
    Rank decompositions: same commit, vendor/math-replay.md.
    Observations are copied as supplied (no reconstruction/rounding).
    """
    labels = ["収束・実像", "収束・虚像", "発散・虚像"]
    yield "bar", dict(labels=labels, values=[0.15000000000000002, -0.2, -0.1],
                      title="符号付き像距離", x_title="像距離 b [m]", y_title="条件",
                      orientation="h", value_suffix=" m", value_format=".6g")
    yield "bar", dict(labels=labels, values=[-0.5000000000000001, 2, 0.5],
                      title="符号付き横倍率", x_title="横倍率 M [1]", y_title="条件",
                      orientation="h", value_suffix="", value_format=".6g")
    yield "bar", dict(labels=["加速", "別の加速", "一定速さ"], values=[1500, 6000, 0],
                      title="同じ高さでの静圧低下", x_title="p − q [Pa]", y_title="条件",
                      orientation="h", value_suffix=" Pa", value_format=".6g")
    z = [[4, 0, 0], [0, 2, 0], [0, 0, 1]]
    for rank in (0, 1, 2, 3):
        rows = [row if rank == 0 or i < rank else [0, 0, 0] for i, row in enumerate(z)]
        yield "matrix", dict(title="元の行列" if rank == 0 else f"ランク {rank}",
                             x=["1", "2", "3"], y=["1", "2", "3"], z=rows, color_range=[0, 4])


class FigureSpacingTests(unittest.TestCase):
    def test_equal_coordinate_scale_keeps_order_labels_gaps_and_repeated_x(self):
        # Gaussian unit roots from the caller (not a new rotation solver).
        series = [dict(name="C4", x=[1, 0, -1, 0, 1, None], y=[0, 1, 0, -1, 0, None],
                       mode="lines+markers", point_labels=["0", "1", "2", "3", "4", "欠測"])]
        args = dict(series=series, x_title="実部", y_title="虚部", equal_axes=True)
        source = body("multi-series", **args)
        normal = multi_series_figure(series, x_title="実部", y_title="虚部")
        for spacing in figure_spacing_options():
            with self.subTest(spacing=spacing):
                spec = figure_fence_spec(source, spacing=spacing)
                self.assertEqual(spec["data"], normal["data"])
                self.assertEqual(spec["layout"]["yaxis"]["scaleanchor"], "x")
                self.assertEqual(spec["layout"]["yaxis"]["scaleratio"], 1)
                root = ET.fromstring(figure_svg(spec))
                # Marker centres, not the aspect ratio of the enclosing SVG.
                centers = [(float(n.get("cx")), float(n.get("cy"))) for n in root.iter() if n.tag.endswith("circle")]
                self.assertEqual(len(centers), 5)
                self.assertEqual(centers[0], centers[4])
                self.assertAlmostEqual(abs(centers[0][0]-centers[2][0]), abs(centers[1][1]-centers[3][1]), places=2)
                rendered = figure_fence_html(source, spacing=spacing)
                self.assertNotIn('class="dw-scrub"', rendered)
                self.assertIn("実部", rendered)
                self.assertIn("虚部", rendered)
        self.assertIn("観測値（入力順・間引きなし）", figure_fence_text(source))
        self.assertIn("# | 実部 | 虚部 | 点ラベル", figure_fence_text(source))
        lines = figure_fence_text(source).splitlines()
        ordered = ["0 | 1 | 0 | 0", "1 | 0 | 1 | 1", "2 | -1 | 0 | 2",
                   "3 | 0 | -1 | 3", "4 | 1 | 0 | 4", "5 | 欠測 | 欠測 | 欠測"]
        self.assertEqual([line for line in lines if line in ordered], ordered)
        self.assertEqual(figure_fence_spec(source), figure_fence_spec(
            "\n".join(figure_markdown("multi-series", to="toon", **args).splitlines()[1:-1])))
        self.assertEqual(normal, multi_series_figure(series, x_title="実部", y_title="虚部", equal_axes=False))
        # Even a unique x sequence on a plane is not a time-series cursor.
        plane = body("series", x=[1, 0, -1], y=[0, 1, 0], equal_axes=True)
        self.assertNotIn('class="dw-scrub"', figure_fence_html(plane))
        self.assertIn('class="dw-scrub"', figure_fence_html(body("series", x=[1, 0, -1], y=[0, 1, 0])))

    def test_equal_coordinate_scale_rejects_categories_and_non_numeric_inputs(self):
        for x, y, flag in ((["a"], [0], True), ([True], [0], True), ([None], [0], True),
                           ([float("inf")], [0], True), ([0], [float("nan")], True),
                           ([0], [0], "true"), ([0], [0], 1), ([0], [0], None)):
            with self.subTest(x=x,y=y,flag=flag), self.assertRaises(ValueError):
                series_figure(x, y, equal_axes=flag)
        with self.assertRaises(ValueError):
            multi_series_figure([dict(x=[0], y=[1])], equal_axes=True,
                                axes={"x":{"label":"x","type":"category"},"y":{"label":"y","type":"continuous"}})

    def test_native_series_size_font_and_geometry(self):
        points = dict(x=[1, 0, -1, 0, 1], y=[0, 1, 0, -1, 0], mode="lines+markers")
        for kind, args, build in (
                ("series", points, series_figure),
                ("multi-series", {"series": [dict(name="z0", **points),
                                             dict(name="z1", **points)]}, multi_series_figure)):
            args = dict(args, title="座標平面", x_title="実部 Re", y_title="虚部 Im", equal_axes=True)
            ordinary = build(**args)
            self.assertEqual(ordinary, build(**args, width=None, height=None, font_size=None))
            for spacing in figure_spacing_options():
                with self.subTest(kind=kind, spacing=spacing):
                    compact = dict(args, width=384, height=420, font_size=22, spacing=spacing)
                    source = body(kind, **compact)
                    spec = figure_fence_spec(source)
                    self.assertEqual(spec, figure_fence_spec("\n".join(figure_markdown(kind, to="toon", **compact).splitlines()[1:-1])))
                    self.assertEqual(spec["data"], ordinary["data"])
                    self.assertEqual(spec["layout"]["yaxis"]["scaleanchor"], "x")
                    root = ET.fromstring(figure_svg(spec))
                    self.assertEqual(root.get("viewBox"), "0 0 384 420")
                    self.assertTrue(all(float(n.get("font-size")) == 22 for n in root.iter()
                                        if n.tag.endswith("text")))
                    rect = plot_rect(spec)
                    self.assertGreaterEqual(float(rect.get("width")), 64)
                    self.assertGreaterEqual(float(rect.get("height")), 64)
                    self.assertEqual(figure_fence_text(source), figure_fence_text(body(kind, **args)))
            for invalid in (dict(width=True), dict(width=0), dict(height=4097),
                            dict(font_size=float("nan")), dict(font_size=49), dict(height=240.5),
                            dict(width=240, height=240, font_size=48)):
                with self.subTest(kind=kind, invalid=invalid), self.assertRaises(ValueError):
                    build(**args, **invalid)

    def test_native_bar_matrix_size_preserves_data_and_fence(self):
        for kind, args in compact_chart_cases():
            build = bar_figure if kind == "bar" else matrix_figure
            ordinary = build(**args)
            source = body(kind, **args)
            self.assertEqual(ordinary, build(**args, width=None, height=None, font_size=None))
            self.assertEqual(ordinary, figure_fence_spec(source))
            original_svg = figure_svg(ordinary)
            for width in (300, 340, 500):
                with self.subTest(kind=kind, title=args["title"], width=width):
                    sized = dict(width=width, height=420, font_size=14)
                    spec = build(**args, **sized, spacing="narrow")
                    compact = body(kind, **args, **sized, spacing="narrow")
                    self.assertEqual(spec, figure_fence_spec(compact))
                    self.assertEqual(spec, figure_fence_spec(
                        json.dumps({"kind": kind, "args": {**args, **sized}}, ensure_ascii=False), spacing="narrow"))
                    self.assertEqual(spec, figure_fence_spec("\n".join(
                        figure_markdown(kind, to="toon", **args, **sized, spacing="narrow").splitlines()[1:-1])))
                    self.assertEqual(spec["data"], ordinary["data"])
                    self.assertEqual(figure_fence_text(source), figure_fence_text(compact))
                    root = ET.fromstring(figure_svg(spec))
                    self.assertEqual(root.get("viewBox"), f"0 0 {width} 420")
                    self.assertGreaterEqual(float(plot_rect(spec).get("width")), 64)
                    self.assertGreaterEqual(float(plot_rect(spec).get("height")), 64)
                    self.assertTrue(all(float(n.get("font-size")) >= 12 for n in root.iter()
                                        if n.tag.endswith("text")))
            self.assertEqual(original_svg, figure_svg(ordinary))
        for kind, args in (
                ("bar", dict(labels=["長い日本語軸ラベル"*10, "b"], values=[1, 2])),
                ("matrix", dict(x=["長い日本語軸ラベル"*10], y=["行"], z=[[1]]))):
            build = bar_figure if kind == "bar" else matrix_figure
            for invalid in (dict(width=True), dict(width=239), dict(height=4097),
                            dict(font_size=49), dict(height=240.5),
                            dict(width=240, height=240, font_size=48),
                            dict(width=300, height=420, font_size=14)):
                with self.subTest(kind=kind, invalid=invalid), self.assertRaises(ValueError):
                    build(**args, **invalid, spacing="narrow")

    def test_native_negative_bar_labels_reserve_numeric_axis(self):
        # Plotly places an outside negative value toward the category axis.
        # Keep its full text in view without moving the original observations.
        renderer = static_svg()
        for orientation in ("h", "v"):
            key = "xaxis" if orientation == "h" else "yaxis"
            for values in ([-2, -1], [-2, 1], [0, 0], [1, 2]):
                with self.subTest(orientation=orientation, values=values):
                    args = dict(labels=["条件A", "条件B"], values=values, orientation=orientation)
                    ordinary = bar_figure(**args)
                    spec = bar_figure(**args, width=300, height=420, font_size=14, spacing="narrow")
                    self.assertEqual(spec["data"], ordinary["data"])
                    self.assertNotIn("range", ordinary["layout"][key])
                    if min(values) >= 0:
                        self.assertNotIn("range", spec["layout"][key])
                        continue
                    low, high = spec["layout"][key]["range"]
                    rect = plot_rect(spec)
                    span = float(rect.get("width" if orientation == "h" else "height"))
                    for value, label in zip(values, spec["data"][0]["text"]):
                        if value < 0:
                            extent = (renderer._text_width(label, 14) if orientation == "h" else 21) + 12
                            self.assertGreaterEqual(span*(value-low)/(high-low)+1e-8, extent)
        # A too-small normal layout cannot be accepted just by stripping text;
        # the requested narrow preset remains valid via the raw fence path.
        for kind, args in compact_chart_cases():
            if kind == "bar" and min(args["values"]) < 0:
                with self.subTest(title=args["title"]), self.assertRaises(ValueError):
                    bar_figure(**args, width=300, height=420, font_size=14, spacing="normal")
        authored = bar_figure(["a", "b"], [-2, 1], orientation="h")
        authored["layout"].update(width=500, height=420)
        authored["layout"]["xaxis"]["range"] = [-5, 3]
        self.assertEqual(renderer.apply_spacing(authored, "narrow", preserve_margin=False,
                        require_plot_area=True)["layout"]["xaxis"]["range"], [-5, 3])

    def test_native_outside_text_rejects_clipping_instead_of_hiding_labels(self):
        with self.assertRaises(ValueError):
            bar_figure(["a", "b", "c"], [10, 5, 2], value_suffix="長"*10,
                       width=300, height=420, font_size=14, spacing="narrow")
        for build, args in (
                (bar_figure, dict(labels=["a", "b", "c"], values=[10, 5, 2])),
                (matrix_figure, dict(x=["a", "b"], y=["c", "d"], z=[[1, 2], [3, 4]]))):
            for x in (0, 1):
                with self.subTest(build=build.__name__, x=x), self.assertRaises(ValueError):
                    build(**args, width=300, height=420, font_size=14, spacing="narrow",
                          annotations=[dict(x=x, y=1, text="長い日本語の注釈"*3)])
            good = build(**args, width=500, height=420, font_size=14, spacing="narrow",
                         annotations=[dict(x=.5, y=.5, text="注釈")])
            self.assertIn("注釈", figure_svg(good).decode("utf-8"))
        for orientation in ("h", "v"):
            native = bar_figure(["a", "b"], [-2, 1], orientation=orientation,
                                width=300, height=420, font_size=14, spacing="narrow")
            root = ET.fromstring(figure_svg(native))
            top_labels = [node.text for node in root if node.tag.endswith("text")]
            self.assertTrue(all(label in top_labels for label in native["data"][0]["text"]))

    def test_spatial_title_font_is_local_to_each_figure(self):
        room = dict(anchors={"入口": [0, 0], "窓": [4, 3]},
                    elements=[dict(type="polygon", name="部屋",
                                   points=["入口", [4, 0], "窓", [0, 3]])],
                    title="部屋の配置", x_title="東西 (m)", y_title="南北 (m)",
                    margin=dict(l=64, r=16, t=48, b=64), legend_orientation="h")
        fence = "\n".join(figure_markdown("spatial", to="toon", **room).splitlines()[1:-1])
        def room_spec():
            return figure_fence_spec(fence, spacing="narrow")
        overlap = dict(conditions=[dict(label="A"), dict(label="B")],
                       regions=[dict(bits=[a, b], name=f"{a}{b}", count=int(a == b == 1),
                                     unit_index=[0] if a == b == 1 else [])
                                for a in (0, 1) for b in (0, 1)],
                       units=[dict(team="A")])
        build = (room_spec, lambda: grid_figure(overlap), lambda: breakdown_figure(overlap))
        ordinary = [make() for make in build]
        snapshots = deepcopy(ordinary)
        svgs = [figure_svg(spec) for spec in ordinary]
        self.assertTrue(all(spec["layout"]["title"]["font"]["size"] == 14 for spec in ordinary))
        # The exact compact phone/detail order must not alter a subsequent
        # ordinary TOON example, or another figure already returned to a caller.
        for size in (12, 13, 22, 14):
            with self.subTest(size=size):
                compact = spatial_figure(elements=[dict(type="line", name="線", points=[[0, 0], [1, 1]])],
                                         title="舞台", width=500, height=460, font_size=size, spacing="narrow")
                self.assertEqual(compact["layout"]["title"]["font"]["size"], size)
                self.assertEqual(ordinary, snapshots)
                self.assertEqual([make() for make in build], snapshots)
                self.assertEqual([figure_svg(make()) for make in build], svgs)
        # Each of the three constructors owns its returned nested font.
        for make in build:
            edited = make()
            edited["layout"]["title"]["font"]["size"] = 19
            self.assertEqual([make() for make in build], snapshots)

    def test_native_spatial_dimensions_use_the_same_cartesian_contract(self):
        args = dict(elements=[dict(type="line", name="演者の位置", points=[[0, 0], [1, 1]]),
                              dict(type="line", name="観客の向き", points=[[0, 1], [1, 0]])],
                    title="舞台の位置", x_title="横 [m]", y_title="奥行 [m]",
                    show_anchors=False, legend_orientation="h")
        ordinary = spatial_figure(**args)
        self.assertEqual(ordinary, spatial_figure(**args, width=None, height=None, font_size=None))
        self.assertEqual(ordinary, figure_fence_spec(body("spatial", **args)))
        authored_normal = spatial_figure(**args, spacing="normal")
        self.assertEqual(authored_normal, figure_spacing(ordinary, "normal"))
        self.assertEqual(authored_normal, figure_fence_spec(body("spatial", **args, spacing="normal")))
        self.assertEqual(authored_normal, figure_fence_spec("\n".join(
            figure_markdown("spatial", to="toon", **args, spacing="normal").splitlines()[1:-1])))
        self.assertEqual(figure_spacing(ordinary, "narrow"), spatial_figure(**args, spacing="narrow"))
        for width, height, size, spacing in ((280, 400, 14, "narrow"),
                                             (350, 420, 14, "narrow"),
                                             (520, 460, 16, "normal"),
                                             (520, 460, 16, "wide")):
            with self.subTest(width=width, spacing=spacing):
                native = dict(width=width, height=height, font_size=size, spacing=spacing)
                spec = spatial_figure(**args, **native)
                self.assertEqual(spec, figure_fence_spec(body("spatial", **args, **native)))
                self.assertEqual(spec, figure_fence_spec(body("spatial", **args,
                    width=width, height=height, font_size=size), spacing=spacing))
                self.assertEqual(spec, figure_fence_spec("\n".join(
                    figure_markdown("spatial", to="toon", **args, **native).splitlines()[1:-1])))
                self.assertEqual(spec["data"], ordinary["data"])
                self.assertEqual(spec["layout"]["yaxis"]["scaleanchor"], "x")
                self.assertEqual(spec["layout"]["yaxis"]["scaleratio"], 1)
                self.assertEqual(spec["layout"]["legend"]["yref"], "container")
                self.assertEqual(spec["layout"]["legend"]["y"], 0)
                self.assertEqual(spec["layout"]["legend"]["yanchor"], "bottom")
                root = ET.fromstring(figure_svg(spec))
                self.assertEqual(root.get("viewBox"), f"0 0 {width} {height}")
                self.assertTrue(all(float(n.get("font-size")) == size for n in root.iter()
                                    if n.tag.endswith("text")))
                self.assertGreaterEqual(float(plot_rect(spec).get("width")), 64)
                self.assertGreaterEqual(float(plot_rect(spec).get("height")), 64)
                for label in ("舞台の位置", "横 [m]", "奥行 [m]", "演者の位置", "観客の向き"):
                    self.assertIn(label, figure_themed_svg(spec))
        # The old 50px left margin placed the rotated title at x=1.64;
        # its fallback glyphs extend outside the canvas. Keep a valid authored
        # margin exact, and reject the previous clipped one below.
        margin = dict(l=70, r=40, t=48, b=80)
        explicit = spatial_figure(**args, width=320, height=420, font_size=14,
                                  margin=margin, spacing="narrow")
        self.assertEqual(explicit["layout"]["margin"], margin)
        self.assertEqual(explicit["layout"]["legend"], ordinary["layout"]["legend"])
        self.assertEqual(explicit["data"], ordinary["data"])
        for invalid in (dict(width=True), dict(width=239), dict(height=4097),
                        dict(font_size=7), dict(font_size=49), dict(spacing=None),
                        dict(width=240, height=240, font_size=48),
                        dict(width=240, margin=dict(l=100, r=100, t=48, b=48))):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                spatial_figure(**args, **invalid)
        for overflow in (dict(title="長い日本語のタイトル"*5),
                         dict(elements=[dict(type="line", name="非常に長い日本語の凡例の項目"*5,
                                             points=[[0,0],[1,1]]),
                                        dict(type="line", name="比較", points=[[1,0],[0,1]])])):
            with self.assertRaisesRegex(ValueError, "insufficient room for data and labels"):
                spatial_figure(**{**args, **overflow}, width=280, height=420,
                               font_size=14, spacing="narrow")
        for overflow in (dict(legend_orientation="v", elements=[
                            dict(type="line", name=f"観測{i}", points=[[0,i],[1,i]]) for i in range(20)]),
                         dict(y_title="長い日本語の軸題"*10)):
            with self.assertRaisesRegex(ValueError, "insufficient room for data and labels"):
                spatial_figure(**{**args, **overflow}, width=600, height=320,
                               font_size=12, spacing="narrow")
        for invalid_margin in (dict(l=50, r=40, t=48, b=48),
                               dict(l=70, r=40, t=48, b=20),
                               dict(l=40, r=32, t=48, b=20)):
            with self.assertRaisesRegex(ValueError, "insufficient room for data and labels"):
                spatial_figure(**args, width=320, height=420, font_size=14,
                               margin=invalid_margin, spacing="narrow")
        for top in (0, 8, 16):
            with self.assertRaisesRegex(ValueError, "insufficient room for data and labels"):
                spatial_figure(**args, width=320, height=420, font_size=14,
                               margin=dict(l=70, r=40, t=top, b=80), spacing="narrow")
        # HTML title markup is decoded to text by the existing native renderer.
        # Explicit margins must fit every title line, including fallback glyphs.
        multiline = deepcopy(explicit)
        multiline["layout"]["title"]["text"] = "舞台の位置<br><b>模式図</b>"
        from dragolib.static_svg import apply_spacing
        self.assertEqual(multiline, apply_spacing(multiline, "narrow", require_plot_area=True))
        multiline["layout"]["margin"]["t"] = 24
        with self.assertRaisesRegex(ValueError, "insufficient room for data and labels"):
            apply_spacing(multiline, "narrow", require_plot_area=True)
        anchor_args = dict(anchors={"左上":[0,3], "右下":[4,0]}, elements=[
            dict(type="line", name="比較", points=[[0,3],[4,0]])])
        visible = spatial_figure(**anchor_args, width=480, height=460, font_size=14, spacing="narrow")
        self.assertIn("左上", figure_themed_svg(visible))
        with self.assertRaisesRegex(ValueError, "insufficient room for data and labels"):
            spatial_figure(**{**anchor_args, "anchors":{"長い基準点の名前"*4:[0,3], "右下":[4,0]}},
                           width=280, height=420, font_size=14, spacing="narrow")
        points3d = dict(elements=[dict(type="line", points=[[0,0,0],[1,1,1]])], dims=3)
        self.assertEqual(spatial_figure(**points3d),
                         spatial_figure(**points3d, spacing="narrow"))
        with self.assertRaises(ValueError):
            spatial_figure(**points3d, width=320)

    def test_three_presets_measure_before_render_and_do_not_change_values(self):
        spec = multi_series_figure([
            dict(name="観測値", x=[0, 1, 2], y=[0, None, 2]),
            dict(name="比較値", x=[0, 1, 2], y=[2, 1, 0])],
            title="表示の余白", x_title="時間 t (s)", y_title="位置 x (m)")
        original = deepcopy(spec)
        self.assertEqual(figure_spacing_options(), ("narrow", "normal", "wide"))
        views = [figure_spacing(spec, option) for option in figure_spacing_options()]
        self.assertEqual(spec, original)
        # Unqualified rendering stays byte-stable; an explicitly selected
        # normal preset may add the necessary horizontal glyph-box guard.
        self.assertEqual(figure_svg(spec), figure_svg(original))
        self.assertEqual(views[1]["data"], original["data"])
        self.assertGreaterEqual(views[1]["layout"]["xaxis"]["title"]["standoff"], 0)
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

    def test_horizontal_presets_reserve_fallback_glyph_boxes(self):
        args = dict(labels=["東京都の長い日本語の申請名称", "短い比較対象"],
                    values=[101325, 448], orientation="h", title="行政申請の比較",
                    x_title="圧力 (Pa)", y_title="申請名称", value_suffix=" Pa")
        for spacing in figure_spacing_options():
            with self.subTest(spacing=spacing):
                spec = figure_fence_spec(body("bar", spacing=spacing, **args))
                if spacing == "narrow":
                    self.assertEqual(spec["layout"]["xaxis"]["title"]["standoff"], 4)
                root = ET.fromstring(figure_svg(spec))
                texts = [node for node in root.iter() if node.tag.endswith("text")]
                title = next(t for t in texts if t.text == "圧力 (Pa)")
                tick = next(t for t in texts if t.text == "60000")
                # Measure nominal coordinates against a 1.5em fallback-font glyph box
                # (formal Chromium produced 19px/20px at 13px/14px font sizes).
                tick_bottom = float(tick.get("y")) + 0.75 * float(tick.get("font-size"))
                title_top = float(title.get("y")) - 0.75 * float(title.get("font-size"))
                self.assertGreaterEqual(title_top - tick_bottom, 2)
                self.assertLessEqual(float(title.get("y")) + 0.75 * float(title.get("font-size")), 500)
                self.assertEqual([t["x"] for t in spec["data"] if t["type"] == "bar"], [[101325, 448]])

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
        self.assertEqual(figure_fence_spec(unqualified), series_figure(**args))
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
        explicit_normal = figure_fence_spec(body("series", spacing="normal", **args), spacing="narrow")
        self.assertEqual(explicit_normal, figure_fence_spec(body("series", spacing="normal", **args)))
        self.assertEqual(explicit_normal["data"], figure_fence_spec(unqualified)["data"])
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
