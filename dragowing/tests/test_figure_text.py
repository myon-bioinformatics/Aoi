"""🖥️ The same dragowing-figure fence drawn as plain terminal text."""
import unittest

import json
import re
import tempfile
from pathlib import Path

from dragowing import (B_COND, FIGURE_KINDS, svg_from_data_uri, figure_fence_html, figure_fence_spec, figure_fence_text, figure_markdown,
                       figure_svg, load_overlap)


def body(kind, **args):
    return "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])


CASES = {
    "bar": dict(labels=["改善前", "改善後"], values=[12.8, 3.2], orientation="h",
                value_suffix=" 秒", title="処理時間"),
    "stacked-bar": dict(labels=["前回", "今回"], series=[
        {"name": "継承", "values": [100, 85]}, {"name": "直接", "values": [0, 5]}], value_suffix=" 件"),
    "pie": dict(labels=["赤", "青"], values=[3, 1], title="割合"),
    "series": dict(x=[0, 1, 2], y=[0, None, 2]),
    "multi-series": dict(series=[{"name": "上側", "x": [0, 1], "y": [0, 1]},
                                 {"name": "下側", "x": [0, 1], "y": [0, -1]}], title="2 曲線"),
    "gif-series": dict(series=[{"name": "a", "x": list(range(300)), "y": [i % 7 for i in range(300)]}]),
    "gif-chain": dict(frames=[{"nodes": [[0, 0], [1, 0]]}, {"nodes": [[1, 1], [0, 0]]}]),
    "needle": dict(value=3, lo=0, hi=10, unit="℃", title="温度"),
    "clock": dict(local_time="2026-12-16T00:05:59+05:45", timezone="Asia/Kathmandu"),
    "matrix": dict(x=["A", "B"], y=["X", "Y"], z=[[1, None], [3, 4]]),
    "graph": dict(nodes=["a", "b"], edges=[["a", "b"]], directed=True,
                  edge_labels=["承認"], node_labels={"a": "申請", "b": "確認"}),
    "grid-height": dict(matrix=[[1, 2], [3, 4]]),
    "spatial": dict(anchors={"A": [0, 0], "B": [4, 0], "C": [2, 3]},
                    elements=[{"type": "polygon", "points": ["A", "B", "C"], "name": "領域"}]),
}


def _recorded_cases():
    """📋 The kinds that draw another repository's record: small records in the shapes their producers write."""
    season = [dict(league="C", team=team, team_name=name, season=year, rank_rf=rf, rank_ra=ra, upper_half=upper,
                   wins_vs_pythag=delta, rank=rf)
              for team, name, year, rf, ra, upper, delta in (("d", "中日", 2023, 6, 2, False, -1.5), ("d", "中日", 2024, 5, 3, False, 0.5),
                                                             ("t", "阪神", 2023, 1, 1, True, 2.0), ("t", "阪神", 2024, 2, 1, True, -0.5))]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "season.jsonl"
        path.write_text("".join(json.dumps(dict(row, x1=row["rank_rf"] - 3), ensure_ascii=False) + "\n" for row in season), encoding="utf-8")
        overlap = load_overlap(path, [{"col": "x1", "op": ">", "value": 0}, dict(B_COND)])
    atom = dict(type="Atom", chain="A", residue="CYS", element="S", name="SG", altloc="", x=1, y=2)
    graph = dict(schema="structure-graph/1", unit="angstrom", model="1", contact_count=1,
                 nodes=[dict(atom, id="a0", z=3, residue_id="3"), dict(atom, id="a1", z=5, residue_id="40")],
                 edges=[dict(source="a0", target="a1", relation="nearAtom", labels=["disulfide-candidate"], distance_angstrom=2)])
    report = {"unit": "degC", "status": "ok", "facts": {}, "skipped": [{"id": "phase", "reason": "missing_assumptions"}],
              "active": [{"id": "lower", "kind": "hard", "unit": "degC", "source": "reference", "lower": -273.15, "upper": None,
                          "lower_closed": True, "upper_closed": True}],
              "hard_interval": {"lower": -273.15, "upper": None, "lower_closed": True, "upper_closed": True},
              "candidates": [{"value": -300, "status": "rejected", "violated_hard": ["lower"], "outside_typical": []},
                             {"value": 20, "status": "not_excluded", "violated_hard": [], "outside_typical": []}]}
    return {
        "xyz": dict(points=[{"x": 0, "y": 0, "z": 0, "name": "原点"}, {"x": 1, "y": 2, "z": 3, "name": "A"}], label="name"),
        "structure": dict(graph=graph),
        "contact-distance": dict(geometry={"schema": "structure-geometry/1", "contact_count": 3,
                                           "distance_histogram": {"bin_angstrom": 0.5, "counts": [0, 2, 1]}}),
        "region-grid": dict(overlap=overlap), "region-breakdown": dict(overlap=overlap, by="team", keep=["d"]),
        "rank-trajectory": dict(rows=season), "team-heatmap": dict(rows=season, column="wins_vs_pythag"),
        "range-screen": dict(report=report),
    }


RECORDED = _recorded_cases()
CASES.update(RECORDED)
FLOWS = {
    "sankey": dict(flows=[{"source": "燃料", "target": "ボイラ", "value": 100}, {"source": "ボイラ", "target": "蒸気", "value": 88},
                          {"source": "ボイラ", "target": "煙突", "value": 12}], title="燃料 100 の行き先（%）"),
    "waterfall": dict(labels=["売上", "原価", "販管費", "営業利益"], values=[100, -62, -23, 0],
                      measures=["absolute", "relative", "relative", "total"], title="売上から営業利益まで", y_title="億円"),
}
CASES.update(FLOWS)


class FigureTextTests(unittest.TestCase):
    def test_every_kind_has_a_text_form_within_the_width(self):
        self.assertEqual(set(CASES), set(FIGURE_KINDS))
        for kind, args in CASES.items():
            with self.subTest(kind=kind):
                text = figure_fence_text(body(kind, **args), width=40)
                self.assertTrue(text.startswith("📊 "))
                self.assertNotIn("\x1b", text)
                self.assertNotIn("<", text)
                if kind in ("series", "multi-series", "gif-series", "gif-chain", "needle", "clock"):
                    self.assertTrue(all(len(line) <= 40 for line in text.splitlines()), text)

    def test_every_kind_has_a_transparent_background_by_default(self):
        """🪟 Paper, plot area and 3D scene are clear in the spec, and the static SVG paints no opaque backdrop."""
        clear = "rgba(0,0,0,0)"
        for kind, args in CASES.items():
            with self.subTest(kind=kind):
                spec = figure_fence_spec(body(kind, **args))
                layout = spec["layout"]
                self.assertEqual((layout["paper_bgcolor"], layout["plot_bgcolor"]), (clear, clear))
                scenes = [value for key, value in layout.items() if key.startswith("scene")]
                self.assertEqual([scene["bgcolor"] for scene in scenes], [clear] * len(scenes))
                if scenes:
                    continue  # 3D needs the Plotly host; no static SVG
                rects = re.findall(r'<rect [^>]*fill="([^"]*)"', figure_svg(spec).decode("utf-8"))
                self.assertEqual(rects[0], clear)  # the paper
                if kind not in ("pie", "sankey"):  # neither has a plot area
                    self.assertEqual(rects[1], clear)  # the plot area, drawn before any mark
        spec = figure_fence_spec(body("bar", **CASES["bar"]))
        spec["layout"]["paper_bgcolor"] = "#123456"  # a caller's own background still wins
        self.assertIn('fill="#123456"', figure_svg(spec).decode("utf-8"))

    def test_every_kind_takes_one_ink_for_its_text(self):
        """🖋️ ``ink`` in any kind's args: unset, the fence adds nothing to what the constructor built; set, every font colour
        in the spec and every SVG word outside a heatmap cell or a pie slice is that colour, and no annotation keeps a box."""
        ink = "#e6edf3"
        for kind, args in CASES.items():
            with self.subTest(kind=kind):
                self.assertEqual(figure_fence_spec(body(kind, **args)), FIGURE_KINDS[kind](**args))
                spec = figure_fence_spec(body(kind, **args, ink=ink))
                if spec["layout"].get("meta", {}).get("gif"):
                    self.assertEqual(spec, FIGURE_KINDS[kind](**args))  # 🎞️ a GIF keeps its own dark canvas
                    continue
                layout = json.dumps(spec["layout"])
                self.assertEqual(spec["layout"]["font"]["color"], ink)
                self.assertEqual(set(re.findall(r'"font": \{[^{}]*"color": "([^"]*)"', layout)), {ink})
                self.assertNotIn("#ffffff", layout)
                if any(key.startswith("scene") for key in spec["layout"]):
                    continue
                svg = figure_svg(spec).decode("utf-8")
                fills = set(re.findall(r'<text [^>]*fill="([^"]*)"', svg))
                if kind in ("region-grid", "team-heatmap"):
                    fills -= {"white", "#2a3f5f", "#1a1a1a"}  # a cell's own contrast on its colour
                self.assertEqual(fills, {ink})
        with self.assertRaisesRegex(ValueError, "#RRGGBB"):
            figure_fence_spec(body("bar", **CASES["bar"], ink="white"))

    def test_dark_ink_adds_a_dark_drawing_to_the_same_image(self):
        """🌗 ``figure_fence_html(..., dark_ink=...)``: one <img> whose SVG holds the plain drawing (byte for byte, shown
        where the image's colour-scheme is light) and the inked one (shown where it is dark). Unset, the HTML is unchanged."""
        ink = "#e6edf3"
        for kind, args in CASES.items():
            with self.subTest(kind=kind):
                source = body(kind, **args)
                spec = figure_fence_spec(source)
                if any(key.startswith("scene") for key in spec["layout"]):
                    continue
                plain = figure_fence_html(source)
                both = figure_fence_html(source, dark_ink=ink)
                if spec["layout"].get("meta", {}).get("gif"):
                    self.assertEqual(both, plain)  # 🎞️ a GIF keeps its canvas
                    continue
                self.assertEqual(both.count("<img "), 1)
                image = svg_from_data_uri(re.search(r'src="(data:image/svg\+xml,[^"]+)"', both).group(1)).decode()
                light = figure_svg(spec).decode()
                self.assertTrue(image.startswith(light[:light.rindex("</svg>")]))  # the plain drawing, element for element
                self.assertIn("@media (prefers-color-scheme:dark){:root>:not(.dw-dark){display:none}}", image)
                dark = svg_from_data_uri(re.search(r'<image class="dw-dark" [^>]*href="(data:image/svg\+xml,[^"]+)"/></svg>$',
                                                   image).group(1)).decode()
                self.assertEqual(dark, figure_svg(figure_fence_spec(body(kind, **args, ink=ink))).decode())
                self.assertEqual(re.sub(r'src="[^"]*"', "", both), re.sub(r'src="[^"]*"', "", plain))
        with self.assertRaisesRegex(ValueError, "#RRGGBB"):
            figure_fence_html(body("bar", **CASES["bar"]), dark_ink="white")

    def test_recorded_kinds_keep_every_value_and_draw_without_a_browser(self):
        """📋 A record another repository produced goes through the same fence: its values are listed exactly as the
        constructor placed them (no sampling, a gap stays 欠測), the flat ones are an image, and the two 3D ones ask for
        the Plotly host as every 3D figure does."""
        text = {kind: figure_fence_text(body(kind, **args), width=60) for kind, args in RECORDED.items()}
        self.assertIn("1.0 | 2.0 | 3.0 | A", text["xyz"])
        self.assertIn("1 | 2 | 5 | disulfide-candidate · 2.000 Å", text["structure"])
        self.assertIn("欠測 | 欠測 | 欠測", text["structure"])
        self.assertIn("0.5 | 2", text["contact-distance"])
        self.assertIn("d | 2023 | -1.5", text["team-heatmap"])
        self.assertIn("C 中日 (d)", text["rank-trajectory"])
        self.assertIn("-273.15 | 0 | lower; closed; reference", text["range-screen"])
        self.assertIn("行 | 列 | 値", text["region-grid"])
        for kind, args in RECORDED.items():
            with self.subTest(kind=kind):
                if kind in ("xyz", "structure"):
                    with self.assertRaisesRegex(ValueError, "Plotly host"):
                        figure_fence_html(body(kind, **args))
                else:
                    self.assertIn('src="data:image/svg+xml,%3Csvg ', figure_fence_html(body(kind, **args)))
        for kind, bad in (("xyz", dict(points=[{"x": 0, "y": 0}])), ("xyz", dict(points="0,0,0")),
                          ("structure", dict(graph=[])), ("contact-distance", dict(geometry={"schema": "structure-geometry/1"})),
                          ("region-breakdown", dict(overlap=RECORDED["region-grid"]["overlap"], by="nobody")),
                          ("range-screen", dict(report={"status": "maybe"}))):
            with self.subTest(refused=kind), self.assertRaises(ValueError):
                figure_fence_text(json.dumps({"kind": kind, "args": bad}))

    def test_sankey_and_waterfall_keep_each_flow_and_step(self):
        """🔀🪜 A Sankey lists every flow by the names it was written with and a waterfall every step with its measure and
        the running total after it; both are an image without a browser, and a cycle or a mismatched step is refused."""
        from dragowing import figure_fence_spec, sankey_figure, waterfall_figure
        sankey = figure_fence_text(body("sankey", **FLOWS["sankey"]), width=60)
        self.assertIn("から | へ | 値", sankey)
        self.assertIn("ボイラ | 煙突 | 12", sankey)
        waterfall = figure_fence_text(body("waterfall", **FLOWS["waterfall"]), width=60)
        self.assertIn("原価 | relative | -62 | 38", waterfall)
        self.assertIn("営業利益 | total |  | 15", waterfall)
        for kind in FLOWS:
            self.assertIn('src="data:image/svg+xml,%3Csvg ', figure_fence_html(body(kind, **FLOWS[kind])))
        node = figure_fence_spec(body("sankey", **FLOWS["sankey"]))["data"][0]["node"]
        self.assertEqual(node["label"], ["燃料 100.0", "ボイラ 100.0", "蒸気 88.0", "煙突 12.0"])
        self.assertEqual(figure_fence_spec(body("waterfall", **FLOWS["waterfall"]))["data"][0]["text"], ["100", "-62", "-23", "15"])
        flow = {"source": "a", "target": "b", "value": 1}
        for bad in ([], [flow, {"source": "b", "target": "a", "value": 1}], [dict(flow, target="a")], [dict(flow, value=0)],
                    [dict(flow, note="x")]):
            with self.subTest(sankey=bad), self.assertRaises(ValueError):
                sankey_figure(bad)
        with self.assertRaises(ValueError):
            sankey_figure([flow], colors={"z": "#000000"})
        for bad in (dict(labels=["a"], values=[1, 2]), dict(labels=["a", "a"], values=[1, 2]),
                    dict(labels=["a"], values=[1], measures=["sum"]), dict(labels=["a"], values=[float("nan")])):
            with self.subTest(waterfall=bad), self.assertRaises(ValueError):
                waterfall_figure(**bad)

    def test_constructor_formatting_and_relations_are_kept(self):
        bar = figure_fence_text(body("bar", **CASES["bar"]))
        self.assertIn("📊 処理時間", bar)
        self.assertIn("█ 12.8 秒", bar)
        self.assertIn("改善後 │", bar)
        self.assertIn("申請 → 確認 (承認)", figure_fence_text(body("graph", **CASES["graph"])))
        self.assertIn("3℃", figure_fence_text(body("needle", **CASES["needle"])))
        matrix = figure_fence_text(body("matrix", **CASES["matrix"]))
        self.assertIn("X ░ ·", matrix)
        self.assertIn("Y ▓ █", matrix)

    def test_exact_observations_are_not_sparkline_samples(self):
        # Portfolio docs/nephron-filtration.md at 395e492: same three conditions
        # and observed values at t=0, 3, 10 (no invented MRI data).
        record = dict(title="観測槽に到達した累積量", x_title="モデル時刻", y_title="累積到達量",
                      series=[
                          dict(name="腎モデル・混合のみ", x=[0, 3, 10], y=[0, 63.212, 96.433]),
                          dict(name="腎モデル・半分が遅延", x=[0, 3, 10], y=[0, 31.606, 93.368]),
                          dict(name="腎モデル・すべて遅延", x=[0, 3, 10], y=[0, 0, 90.303]),
                      ])
        text = figure_fence_text(body("multi-series", **record), width=40)
        lines = text.splitlines()
        self.assertIn("① 腎モデル・混合のみ", lines)
        start = lines.index("モデル時刻 | ① | ② | ③")
        self.assertEqual(lines[start + 1:start + 4], ["0 | 0 | 0 | 0", "3 | 63.212 | 31.606 | 0",
                                                      "10 | 96.433 | 93.368 | 90.303"])
        self.assertEqual(text.count("63.212"), 1)   # one table, not a summary and a second copy
        xs = list(range(100))
        ys = [0] * len(xs)
        ys[97], ys[98], ys[99] = None, -1.23456789, 2
        text = figure_fence_text(body("series", x=xs, y=ys), width=24)
        self.assertIn("97 | 欠測", text)
        self.assertIn("98 | -1.23456789", text)
        self.assertIn("99 | 2", text)

    def test_shared_axis_unit_is_preserved_for_multiple_series(self):
        # Unlike a single-series table, multi-series headers are series names,
        # so the common y-axis quantity and unit need their own line.
        source = body("multi-series", x_title="時刻 (s)", y_title="累積到達量 (L)",
                      series=[{"name": "先", "x": [0, 3], "y": [0, 63.212]},
                              {"name": "後", "x": [0, 3], "y": [None, -1.25]}])
        text = figure_fence_text(source, width=40)
        self.assertIn("y軸: 累積到達量 (L)", text)
        self.assertIn("時刻 (s) | 先 | 後", text)
        self.assertIn("0 | 0 | 欠測", text)
        self.assertIn("3 | 63.212 | -1.25", text)
        self.assertNotIn("\x1b", text)

    def test_exact_matrix_bars_and_needle_format(self):
        matrix = figure_fence_text(body("matrix", x=["列A", "列B"], y=["行A"],
                                        z=[[None, -1.23456789]], color_range=[-2, 2]))
        self.assertIn("行A | 列A | 欠測", matrix)
        self.assertIn("行A | 列B | -1.23456789", matrix)
        self.assertIn("色範囲: -2 … 2", matrix)
        bars = figure_fence_text(body("stacked-bar", labels=["差分"], barmode="relative",
                                      series=[{"name": "減少", "values": [-2.125]},
                                              {"name": "増加", "values": [3]}],
                                      value_suffix=" L", value_format=".1f"))
        self.assertIn("差分 | -2.125 | 3", bars)
        self.assertIn("-2.1 L", bars)
        self.assertIn("増加", bars)
        needle = figure_fence_text(body("needle", lo=-10, hi=10, value=-1.25, unit="℃",
                                        value_format=".1f", ticks=[-10, -2, 0, 10], tick_format=".1f"))
        self.assertIn("-1.2℃", needle)
        self.assertIn("実数値: -1.25℃", needle)
        self.assertIn("目盛り: -10.0, -2.0, 0.0, 10.0", needle)

    def test_explicit_ascii_provider_owns_tables_and_wide_lines(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        table = Mock(return_value="既存の表")
        box = Mock(return_value="既存の幅調整")
        provider = SimpleNamespace(display_width=lambda text: len(text),
                                   render_table=table, generate_box=box)
        text = figure_fence_text(body("series", x=[1, 2], y=[None, -3]),
                                 width=40, ascii_artist=provider)
        table.assert_called_once_with([("1", "欠測"), ("2", "-3")], headers=("x", "y"), style="single")
        self.assertIn("既存の表", text)
        figure_fence_text(body("bar", labels=["長い名前" * 20], values=[1]),
                          width=24, ascii_artist=provider)
        box.assert_called()
        self.assertTrue(all(c.kwargs == {"width": 24, "padding": 0} for c in box.call_args_list))

    def test_fitting_provider_table_is_not_rewrapped_with_box_width(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        # The provider's single-style table measures a joined emoji as two
        # cells, while display_width counts its individual pictographs.
        # Exercise the provider boundary, not a second terminal renderer.
        for glyph, box_cells in (("👨‍👩‍👧", 54), ("👍🏽", 40), ("🇯🇵", 26)):
            label = glyph * 7
            row = f"│ {label} │ 1     │"
            drawn = "\n".join(("┌────────────────┬───────┐",
                               "│      項目      │ 系列1 │",
                               "├────────────────┼───────┤",
                               row, "└────────────────┴───────┘"))
            self.assertEqual(len(drawn.splitlines()[0]), 26)
            for width in (25, 26, 27):
                with self.subTest(glyph=glyph, width=width):
                    table = Mock(return_value=drawn)
                    box = Mock(side_effect=lambda line, **kwargs: "wrapped: " + line)
                    provider = SimpleNamespace(
                        display_width=lambda line: box_cells if line == row else len(line),
                        render_table=table, generate_box=box)
                    text = figure_fence_text(body("bar", labels=[label], values=[1]),
                                             width=width, ascii_artist=provider)
                    table.assert_called_once_with([(label, "1")], headers=("項目", "系列1"), style="single")
                    if width >= 26:
                        self.assertIn(drawn, text)
                        self.assertNotIn(row, [call.args[0] for call in box.call_args_list])
                    else:
                        self.assertNotIn(drawn, text)
                        self.assertIn(f"{label} | 1", text)

    def test_empty_series_and_bar_and_graph_record(self):
        self.assertIn("実数値", figure_fence_text(body("bar", labels=[], values=[])))
        self.assertIn("数値観測なし", figure_fence_text(body("series", x=[], y=[])))
        result = figure_fence_text(body("graph", nodes=["a", "b"], edges=[["a", "b"]],
                                        values=[-2, 3], node_labels={"a": "申請", "b": "確認"},
                                        directed=True))
        self.assertIn("a | 申請 | -2", result)
        self.assertIn("b | 確認 | 3", result)
        self.assertIn("申請 → 確認", result)

    def test_line_charts_read_each_x_as_a_row_like_the_page_strip(self):
        text = figure_fence_text(body("multi-series", x_title="モデル時刻", series=[
            {"name": "混合のみ", "x": [0, 3, 6], "y": [0, 63.212, 86.466]},
            {"name": "すべて遅延", "x": [0, 3, 6, 6], "y": [0, 0, None, 1]}]), width=40)
        lines = text.splitlines()
        start = lines.index("モデル時刻 | 混合のみ | すべて遅延")
        self.assertEqual(lines[start + 1:], ["0 | 0 | 0", "3 | 63.212 | 0", "6 | 86.466 | 欠測, 1"])
        self.assertEqual(sum(line.startswith("観測値") for line in lines), 1)
        single = figure_fence_text(body("series", x=[0, 1], y=[0.1, 0.30000000000000004], name="観測",
                                        point_labels=["a", "b"]))
        self.assertIn("1 | 0.30000000000000004 | b", single)
        self.assertNotIn("系列1", single)

    def test_the_same_checks_as_the_page(self):
        with self.assertRaises(ValueError):
            figure_fence_text('{"kind": "pie", "args": {}}')
        with self.assertRaises(ValueError):
            figure_fence_text(body("bar", labels=["a"], values=[1]), width=8)


if __name__ == "__main__":
    unittest.main()
