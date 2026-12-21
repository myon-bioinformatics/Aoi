"""Clock geometry and projections consume a supplied offset-aware timestamp."""
import base64
import json
import math
import re
import unittest
from xml.etree import ElementTree

import dragowing as dw


class ClockFigureTests(unittest.TestCase):
    def test_hands_at_quarter_and_midnight(self):
        for stamp, expected in (
            ("2026-12-15T03:15:00+09:00", (.53 * math.sin(math.pi * 3.25 / 6),
                                         .53 * math.cos(math.pi * 3.25 / 6), .76, 0, 0, .85)),
            ("2026-12-16T00:00:00+05:45", (0, .53, 0, .76, 0, .85)),
            ("2026-12-15T23:59:30-03:30", (.53 * math.sin(math.pi * (11 + 59.5 / 60) / 6),
                                           .53 * math.cos(math.pi * (11 + 59.5 / 60) / 6),
                                           .76 * math.sin(math.pi * 59.5 / 30),
                                           .76 * math.cos(math.pi * 59.5 / 30), 0, -.85)),
        ):
            with self.subTest(stamp=stamp):
                spec = dw.clock_figure(stamp)
                hands = spec["data"][1:4]
                self.assertEqual([h["name"] for h in hands], ["hour", "minute", "second"])
                points = [v for hand in hands for v in (hand["x"][-1], hand["y"][-1])]
                for actual, want in zip(points, expected, strict=True):
                    self.assertAlmostEqual(actual, want)
                self.assertEqual(spec["layout"]["meta"]["clock"]["local_time"], stamp)

    def test_svg_terminal_and_clock_description(self):
        stamp = "2026-12-16T00:05:59+05:45"
        source = json.dumps({"kind": "clock", "args": {"local_time": stamp, "timezone": "Asia/Kathmandu"}})
        spec = dw.figure_fence_spec(source)
        self.assertEqual(spec, dw.clock_figure(stamp, timezone="Asia/Kathmandu"))
        html = dw.figure_fence_html(source)
        self.assertIn(stamp + " Asia/Kathmandu", html)
        self.assertNotIn("<script", html)
        match = re.search(r'data:image/svg\+xml;base64,([^"]+)', html)
        svg = ElementTree.fromstring(base64.b64decode(match[1]))
        self.assertTrue(svg.tag.endswith("svg"))
        self.assertIn(f'width="{svg.get("width")}" height="{svg.get("height")}" style=', html)   # 📐 intrinsic size on the <img>
        text = dw.figure_fence_text(source, width=24)
        self.assertIn("2026-12-16\n00:05:59+05:45", text)
        self.assertIn("Asia/Kathmandu", text)
        self.assertNotIn("\x1b", text)

    def test_invalid_timestamp_and_zone(self):
        for stamp in (None, "12:30", "2026-12-15T12:30:00", "2026-02-30T00:00:00+09:00",
                      "2026-12-15T12:30:00+15:00", "2026-12-15T12:30:60Z"):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                dw.clock_figure(stamp)
        with self.assertRaises(ValueError):
            dw.clock_figure("2026-12-15T12:30:00Z", timezone="bad\nlabel")
