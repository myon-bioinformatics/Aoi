"""Display-only numeric affixes in both Plotly specs and the pinned SVG renderer."""
import unittest
import xml.etree.ElementTree as ET

from dragowing.dragowing import bar_figure, figure_svg


class BarAffixTests(unittest.TestCase):
    def test_suffix_values_unchanged_html_and_svg(self):
        values = [35, 40, 35, 42]
        spec = bar_figure(["UTF-8", "o200k", "cl100k", "Qwen3"], values,
                          value_suffix="/90", title="Compression comparison")
        trace = spec["data"][0]
        self.assertEqual(trace["y"], values)
        self.assertEqual(trace["text"], ["35/90", "40/90", "35/90", "42/90"])
        self.assertEqual(trace["hovertemplate"], "%{text}<extra></extra>")
        values[0] = 99
        self.assertEqual(trace["y"][0], 35)
        svg = ET.fromstring(figure_svg(spec))
        text = " ".join(svg.itertext())
        for label in ("35/90", "40/90", "42/90"):
            self.assertIn(label, text)

    def test_horizontal_prefix_suffix_and_precision(self):
        spec = bar_figure(["before", "after"], [1.234, 0],
                          orientation="h", value_prefix="¥", value_suffix=" / item",
                          value_format=",.2f")
        trace = spec["data"][0]
        self.assertEqual(trace["x"], [1.234, 0])
        self.assertEqual(trace["text"], ["¥1.23 / item", "¥0.00 / item"])
        self.assertIn("¥1.23 / item", " ".join(ET.fromstring(figure_svg(spec)).itertext()))

    def test_invalid_or_non_numeric_values(self):
        for labels, values in [(["x"], [float("nan")]), (["x"], [True]),
                               (["x"], ["35/90"]), (["x"], [None]), ([], [1]),
                               (["x", "x"], [1, 2])]:
            with self.assertRaises((ValueError, TypeError)):
                bar_figure(labels, values)
        with self.assertRaises(ValueError):
            bar_figure(["x"], [1], orientation="diagonal")

    def test_default_negative_and_zero(self):
        spec = bar_figure(["a", "b", "c"], [-2, 0, 1.5])
        self.assertEqual(spec["data"][0]["text"], ["-2", "0", "1.5"])


if __name__ == "__main__":
    unittest.main()
