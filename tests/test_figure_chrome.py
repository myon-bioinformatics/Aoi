"""Display-only figure chrome: axis titles, legends, colorbar titles, annotations."""
from __future__ import annotations

import re
import unittest
import xml.etree.ElementTree as ET

from dragowing import (
    bar_figure,
    figure_fence_text,
    figure_markdown,
    figure_svg,
    matrix_figure,
    multi_series_figure,
    series_figure,
    stacked_bar_figure,
)


def body(kind, **args):
    return "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])


class FigureChromeTests(unittest.TestCase):
    def test_series_and_bar_keep_paper_annotations(self):
        notes = [{"x": 0.1, "y": 0.9, "text": "step 0"},
                 {"x": 0.8, "y": 0.2, "text": "loss 0.053"}]
        series = series_figure([0, 1], [1, 2], name="memory", x_title="t", y_title="c_t",
                               annotations=notes)
        self.assertEqual([n["text"] for n in series["layout"]["annotations"]],
                         ["step 0", "loss 0.053"])
        self.assertTrue(all(n["xref"] == "paper" and not n["showarrow"]
                            for n in series["layout"]["annotations"]))
        bar = bar_figure(["a", "b"], [1, 2], x_title="項目", y_title="件数",
                         annotations=[{"x": 0.5, "y": 0.95, "text": "query: it"}])
        self.assertEqual(bar["layout"]["annotations"][0]["text"], "query: it")
        stacked = stacked_bar_figure(
            ["前回", "今回"],
            [{"name": "実データ", "values": [1, 2]}, {"name": "生成", "values": [0, 1]}],
            x_title="時点", y_title="件数",
            annotations=[{"x": 0.05, "y": 0.9, "text": "fakes vs real"}],
        )
        self.assertEqual(stacked["layout"]["annotations"][0]["text"], "fakes vs real")
        svg = figure_svg(series)
        labels = {node.text for node in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")}
        self.assertTrue({"step 0", "loss 0.053", "t", "c_t"} <= labels)

    def test_matrix_colorbar_title_reaches_svg_and_terminal(self):
        spec = matrix_figure(
            ["a", "b"], ["行"], [[1, 2]], title="比較",
            x_title="列", y_title="行", color_range=[0, 3],
            colorbar_title="件数",
            annotations=[{"x": 0.05, "y": 0.95, "text": "S = +1"}],
        )
        self.assertEqual(spec["data"][0]["colorbar"]["title"]["text"], "件数")
        self.assertEqual(spec["layout"]["meta"]["colorbar_title"], "件数")
        labels = {node.text for node in ET.fromstring(figure_svg(spec)).iter(
            "{http://www.w3.org/2000/svg}text")}
        self.assertIn("件数", labels)
        self.assertIn("S = +1", labels)
        text = figure_fence_text(body(
            "matrix", x=["a", "b"], y=["行"], z=[[1, 2]], x_title="列", y_title="行",
            color_range=[0, 3], colorbar_title="件数",
            annotations=[{"x": 0.05, "y": 0.95, "text": "S = +1"}],
        ))
        self.assertIn("x軸: 列", text)
        self.assertIn("y軸: 行", text)
        self.assertIn("色凡例: 件数", text)
        self.assertIn("注記: S = +1 (0.05, 0.95)", text)

    def test_terminal_surfaces_axis_titles_and_legends(self):
        multi = figure_fence_text(body(
            "multi-series", x_title="時刻", y_title="値",
            series=[{"name": "実測", "x": [0, 1], "y": [1, 2]},
                    {"name": "予測", "x": [0, 1], "y": [1.1, 1.8]}],
            annotations=[{"x": 0.1, "y": 0.9, "text": "memory c_t"}],
        ), width=40)
        self.assertIn("x軸: 時刻", multi)
        self.assertIn("y軸: 値", multi)
        self.assertIn("凡例: 実測 / 予測", multi)
        self.assertIn("注記: memory c_t (0.1, 0.9)", multi)
        single = figure_fence_text(body(
            "series", x=[0, 1], y=[1, 2], name="観測", x_title="時刻", y_title="高さ",
        ), width=40)
        self.assertIn("x軸: 時刻", single)
        self.assertIn("y軸: 高さ", single)
        self.assertIn("凡例: 観測", single)
        bars = figure_fence_text(body(
            "stacked-bar", labels=["前回"], x_title="件数", y_title="時点",
            orientation="h",
            series=[{"name": "継承", "values": [10]}, {"name": "直接", "values": [2]}],
        ), width=40)
        self.assertIn("凡例:", bars)
        self.assertIn("継承", bars)
        self.assertIn("x軸: 件数", bars)
        self.assertIn("y軸: 時点", bars)
        self.assertIn("時点 | 継承 | 直接", bars)
        vertical = figure_fence_text(body(
            "bar", labels=["A"], values=[3], orientation="v",
            x_title="項目", y_title="件数", name="観測",
        ), width=40)
        self.assertIn("項目 | 観測", vertical)
        self.assertIn("凡例: 観測", vertical)

    def test_chrome_rejects_invalid_labels(self):
        for call in (
            lambda: series_figure([0], [1], annotations=[{"x": 1.5, "y": 0.5, "text": "x"}]),
            lambda: bar_figure(["a"], [1], annotations=[{"x": 0.5, "y": 0.5, "text": ""}]),
            lambda: matrix_figure(["a"], ["b"], [[1]], colorbar_title=" "),
            lambda: matrix_figure(["a"], ["b"], [[1]], colorbar_title="a\nb"),
            lambda: multi_series_figure([{"x": [0], "y": [1]}], annotations=[{"x": 0, "y": 0, "text": "x", "showarrow": True}]),
        ):
            with self.subTest(call=call), self.assertRaises((ValueError, TypeError)):
                call()

    def test_fence_roundtrip_keeps_chrome_args(self):
        source = body(
            "matrix", x=["a"], y=["b"], z=[[2]], colorbar_title="強度",
            x_title="列", y_title="行",
            annotations=[{"x": 0.2, "y": 0.8, "text": "high"}],
        )
        self.assertIn('"colorbar_title": "強度"', source)
        self.assertEqual(
            re.search(r'"text": "high"', source).group(0),
            '"text": "high"',
        )
        self.assertEqual(
            matrix_figure(x=["a"], y=["b"], z=[[2]], colorbar_title="強度",
                          x_title="列", y_title="行",
                          annotations=[{"x": 0.2, "y": 0.8, "text": "high"}]),
            __import__("dragowing", fromlist=["figure_fence_spec"]).figure_fence_spec(source),
        )


if __name__ == "__main__":
    unittest.main()
