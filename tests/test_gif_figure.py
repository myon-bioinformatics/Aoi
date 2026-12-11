"""Tests for stdlib GIF89a rendering in draglib.gif and dragowing."""

import base64
import json
import re
import unittest

from draglib.gif import encode_gif, series_gif_bytes
from dragowing import figure_fence_html, figure_fence_spec, figure_svg, gif_series_figure


class GifFigureTests(unittest.TestCase):
    def test_encode_gif_header_loop_and_trailer(self) -> None:
        frame0 = bytes([0] * 16)
        frame1 = bytes([4] * 16)
        raw = encode_gif([frame0, frame1], width=4, height=4, delay_cs=10, loop=0)
        self.assertTrue(raw.startswith(b"GIF89a"))
        self.assertIn(b"NETSCAPE2.0", raw)
        self.assertTrue(raw.endswith(b"\x3B"))

        with self.assertRaises(ValueError):
            encode_gif([], width=4, height=4)
        with self.assertRaises(ValueError):
            encode_gif([bytes([16] * 16)], width=4, height=4)
        with self.assertRaises(ValueError):
            encode_gif([bytes([0] * 15)], width=4, height=4)

    def test_gif_series_fence_html_and_svg_fallback(self) -> None:
        args = {
            "series": [
                {"name": "上側 x_U", "x": [0.0, 0.25, 0.5, 0.75, 1.0], "y": [0.0, 0.9, 1.2, 0.9, 0.0], "color": "#fbbf24"},
                {"name": "下側 x_L", "x": [0.0, 0.25, 0.5, 0.75, 1.0], "y": [0.0, 0.4, 0.0, -0.4, 0.0], "color": "#34d399"},
            ],
            "title": "2 周期アニメーション",
            "width": 240,
            "height": 140,
            "frames": 10,
            "delay_cs": 8,
        }
        body = json.dumps({"kind": "gif-series", "args": args}, ensure_ascii=False)
        spec = figure_fence_spec(body)
        self.assertEqual(spec, gif_series_figure(**args))
        self.assertTrue(figure_svg(spec).startswith(b"<svg"))

        html = figure_fence_html(body)
        match = re.search(r'src="data:image/gif;base64,([^"]+)"', html)
        self.assertIsNotNone(match)
        decoded = base64.b64decode(match.group(1))
        self.assertTrue(decoded.startswith(b"GIF89a"))
        self.assertIn(b"NETSCAPE2.0", decoded)
        self.assertTrue(decoded.endswith(b"\x3B"))

    def test_series_gif_rejects_bad_inputs(self) -> None:
        with self.assertRaises(ValueError):
            series_gif_bytes([])
        with self.assertRaises(ValueError):
            series_gif_bytes([{"x": [0.0], "y": [0.0]}])
        with self.assertRaises(ValueError):
            series_gif_bytes([{"x": [0.0, 1.0], "y": [0.0, float("nan")]}])


if __name__ == "__main__":
    unittest.main()
