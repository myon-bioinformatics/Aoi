"""Unit tests for dragolib.etch_sketch_figure."""

import unittest
import xml.etree.ElementTree as ET

from dragolib.etch_sketch_figure import etch_sketch_layers, etch_sketch_svg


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

    def test_ffss_events_erase_prior_strokes_only(self) -> None:
        def frame(x, y, visibility=1.0, erase=0.0):
            return {"x": x, "y": y, "trace_visibility": visibility, "erase_amount": erase}

        samples = [
            frame(10, 10), frame(20, 10), frame(20, 10, .88, .12),
            frame(20, 20), frame(20, 20, .75, .25), frame(30, 20),
        ]
        root = ET.fromstring(etch_sketch_svg(samples))
        paths = root.findall("{http://www.w3.org/2000/svg}path")
        self.assertEqual([p.attrib["stroke-opacity"] for p in paths],
                         ["0.6600", "0.7500", "1.0000"])
        self.assertEqual(paths[0].attrib["d"], "M 10.000 10.000 L 20.000 10.000")
        self.assertEqual(paths[-1].attrib["d"], "M 20.000 20.000 L 30.000 20.000")
        wiped = samples[:2] + [frame(20, 10, 0, 1)]
        self.assertFalse(ET.fromstring(etch_sketch_svg(wiped)).findall(
            "{http://www.w3.org/2000/svg}path"))
        with self.assertRaises(ValueError):
            etch_sketch_svg([frame(20, 10, 1, 1.1)])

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

    def test_layers_store_strokes_once_and_replay_progressive_erase(self) -> None:
        def frame(x, y, visibility=1.0, erase=0.0):
            return {"x": x, "y": y, "trace_visibility": visibility, "erase_amount": erase}

        samples = [frame(8, 8), frame(24, 8), frame(24, 8, .8, .2),
                   frame(24, 24), frame(24, 24, .5, .5), frame(40, 24)]
        layers = etch_sketch_layers(samples, width=48, height=32)
        self.assertEqual((layers["schema"], layers["columns"], layers["rows"], layers["frame"]),
                         ("etch-sketch-layers/1", 6, 4, 5))
        self.assertEqual([(s["from"], s["to"], s["frame"]) for s in layers["strokes"]],
                         [([8.0, 8.0], [24.0, 8.0], 1), ([24.0, 8.0], [24.0, 24.0], 3),
                          ([24.0, 24.0], [40.0, 24.0], 5)])
        self.assertEqual(layers["erase"], [0.0, 0.0, 0.2, 0.0, 0.5, 0.0])
        self.assertEqual(layers["opacity"], [0.8 * 0.5, 0.5, 1.0])
        # 🎞️ each frame replays from the same strokes; later strokes are not there yet
        self.assertEqual([etch_sketch_layers(samples, width=48, height=32, frame=f)["opacity"]
                          for f in (0, 1, 2, 3, 4)],
                         [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.8, 0.0, 0.0], [0.8, 1.0, 0.0],
                          [0.4, 0.5, 0.0]])
        # 🗺️ the last frame's svg and stroke layer agree
        paths = ET.fromstring(etch_sketch_svg(samples, width=48, height=32)).findall(
            "{http://www.w3.org/2000/svg}path")
        self.assertEqual([float(p.attrib["stroke-opacity"]) for p in paths], layers["opacity"])

    def test_density_layer_marks_carved_cells_and_walls(self) -> None:
        samples = [{"x": 0, "y": 4, "trace_visibility": 0.0, "erase_amount": 0.0},
                   {"x": 999, "y": 4, "trace_visibility": 1.0, "erase_amount": 0.0},
                   {"x": 999, "y": 4, "trace_visibility": 0.64, "erase_amount": 0.36}]
        layers = etch_sketch_layers(samples, width=32, height=16, columns=4, rows=2)
        self.assertEqual(layers["strokes"][0]["to"], [32.0, 4.0])  # 🧱 clamped to the wall
        self.assertEqual([round(v, 6) for v in layers["density"][0]], [0.36] * 4)  # wall column included
        self.assertEqual(layers["density"][1], [1.0] * 4)
        before = etch_sketch_layers(samples, width=32, height=16, columns=4, rows=2, frame=1)
        self.assertEqual(before["density"][0], [0.0] * 4)
        empty = etch_sketch_layers([], width=16, height=16)
        self.assertEqual((empty["frame"], empty["strokes"], empty["density"]), (None, [], [[1.0, 1.0], [1.0, 1.0]]))
        import dragowing
        fig = dragowing.matrix_figure(range(4), range(2), layers["density"], title="powder")
        self.assertEqual(fig["data"][0]["type"], "heatmap")

    def test_layers_reject_invalid_grid_and_frame(self) -> None:
        sample = [{"x": 1.0, "y": 1.0, "trace_visibility": 1.0}]
        for kwargs in ({"columns": 0}, {"rows": True}, {"frame": 1}, {"frame": -1}, {"width": 0}):
            with self.assertRaises(ValueError):
                etch_sketch_layers(sample, **kwargs)


if __name__ == "__main__":
    unittest.main()
