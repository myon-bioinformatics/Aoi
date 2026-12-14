"""🖥️ The same dragowing-figure fence drawn as plain terminal text."""
import unittest

from dragowing import FIGURE_KINDS, figure_fence_text, figure_markdown


def body(kind, **args):
    return "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])


CASES = {
    "bar": dict(labels=["改善前", "改善後"], values=[12.8, 3.2], orientation="h",
                value_suffix=" 秒", title="処理時間"),
    "stacked-bar": dict(labels=["前回", "今回"], series=[
        {"name": "継承", "values": [100, 85]}, {"name": "直接", "values": [0, 5]}], value_suffix=" 件"),
    "series": dict(x=[0, 1, 2], y=[0, None, 2]),
    "multi-series": dict(series=[{"name": "上側", "x": [0, 1], "y": [0, 1]},
                                 {"name": "下側", "x": [0, 1], "y": [0, -1]}], title="2 曲線"),
    "gif-series": dict(series=[{"name": "a", "x": list(range(300)), "y": [i % 7 for i in range(300)]}]),
    "needle": dict(value=3, lo=0, hi=10, unit="℃", title="温度"),
    "matrix": dict(x=["A", "B"], y=["X", "Y"], z=[[1, None], [3, 4]]),
    "graph": dict(nodes=["a", "b"], edges=[["a", "b"]], directed=True,
                  edge_labels=["承認"], node_labels={"a": "申請", "b": "確認"}),
    "grid-height": dict(matrix=[[1, 2], [3, 4]]),
}


class FigureTextTests(unittest.TestCase):
    def test_every_kind_has_a_text_form_within_the_width(self):
        self.assertEqual(set(CASES), set(FIGURE_KINDS))
        for kind, args in CASES.items():
            with self.subTest(kind=kind):
                text = figure_fence_text(body(kind, **args), width=40)
                self.assertTrue(text.startswith("📊 "))
                self.assertNotIn("\x1b", text)
                self.assertNotIn("<", text)
                if kind in ("series", "multi-series", "gif-series", "needle"):
                    self.assertTrue(all(len(line) <= 40 for line in text.splitlines()), text)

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

    def test_line_charts_read_each_x_as_a_row_like_the_page_strip(self):
        text = figure_fence_text(body("multi-series", x_title="モデル時刻", series=[
            {"name": "混合のみ", "x": [0, 3, 6], "y": [0, 63.212, 86.466]},
            {"name": "すべて遅延", "x": [0, 3, 6], "y": [0, 0, None]}]), width=40)
        lines = text.splitlines()
        self.assertIn("① 混合のみ  ② すべて遅延", lines)
        start = lines.index("モデル時刻 │      ①  ②")
        self.assertEqual(lines[start + 2:start + 5], ["0          │      0  0", "3          │ 63.212  0",
                                                      "6          │ 86.466  ·"])
        single = figure_fence_text(body("series", x=[0, 1], y=[0.1, 0.30000000000000004], name="観測"))
        self.assertIn("1 │  0.3", single)

    def test_the_same_checks_as_the_page(self):
        with self.assertRaises(ValueError):
            figure_fence_text('{"kind": "pie", "args": {}}')
        with self.assertRaises(ValueError):
            figure_fence_text(body("bar", labels=["a"], values=[1]), width=8)


if __name__ == "__main__":
    unittest.main()
