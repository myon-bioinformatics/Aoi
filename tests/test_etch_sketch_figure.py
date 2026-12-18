"""Unit tests for draglib.etch_sketch_figure."""

import unittest
import xml.etree.ElementTree as ET

from draglib.etch_sketch_figure import etch_sketch_svg


class EtchSketchFigureTests(unittest.TestCase):
    def test_renders_valid_svg_with_opacity_segments(self) -> None:
        samples = [
            {"x": 10.0, "y": 10.0, "trace_visibility": 1.0},
            {"x": 50.0, "y": 40.0, "trace_visibility": 1.0},
            {"x": 90.0, "y": 40.0, "trace_visibility": 0.5},
            {"x": 90.0, "y": 80.0, "trace_visibility": 0.5},
        ]
        svg = etch_sketch_svg(samples, width=200, height=150, title="Sample & Trace")
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        paths = [el for el in root if el.tag.endswith("path")]
        self.assertEqual(len(paths), 2)
        self.assertEqual(paths[0].attrib["stroke-opacity"], "1.0000")
        self.assertEqual(paths[1].attrib["stroke-opacity"], "0.5000")
        self.assertIn("Sample &amp; Trace", svg)

    def test_empty_samples_renders_clean_powder_background(self) -> None:
        svg = etch_sketch_svg([], width=120, height=90)
        root = ET.fromstring(svg)
        paths = [el for el in root if el.tag.endswith("path")]
        self.assertEqual(len(paths), 0)
        rects = [el for el in root if el.tag.endswith("rect")]
        self.assertEqual(len(rects), 1)

    def test_rejects_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            etch_sketch_svg([], width=0)
        with self.assertRaises(ValueError):
            etch_sketch_svg([], powder_color="red")
        with self.assertRaises(ValueError):
            etch_sketch_svg([{"x": 1.0, "y": 2.0, "trace_visibility": 1.5}])
        with self.assertRaises(ValueError):
            etch_sketch_svg([{"x": float("nan"), "y": 2.0, "trace_visibility": 1.0}])


if __name__ == "__main__":
    unittest.main()
