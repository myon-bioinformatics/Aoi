"""Reuse the existing DRAgoWing constructors and SVG path for Markdown fences."""
import base64
import json
import re
import unittest
import xml.etree.ElementTree as ET

from dragowing import (bar_figure, figure_fence_html, figure_fence_spec,
                       figure_markdown, figure_svg, graph_figure,
                       matrix_figure, series_figure)


class FigureFenceTests(unittest.TestCase):
    def body(self, kind, args):
        return "\n".join(figure_markdown(kind, **args).splitlines()[1:-1])

    def test_existing_constructors_are_the_authority(self):
        cases = [
            ("bar", bar_figure, dict(labels=["改善前", "改善後"], values=[12.8, 3.2],
                                     orientation="h", value_suffix=" 秒")),
            ("series", series_figure, dict(x=[0, 1, 2], y=[0, None, 2])),
            ("matrix", matrix_figure, dict(x=["A", "B"], y=["X"], z=[[1, 2]])),
            ("graph", graph_figure, dict(nodes=["A", "B", "C"], edges=[["A", "C"]],
                                         spine=["A", "B"], labels="spine", directed=True,
                                         node_labels={"A": "申請", "B": "承認", "C": "確認"},
                                         edge_labels=["requires"])),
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
                self.assertNotIn("<script", rendered)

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
