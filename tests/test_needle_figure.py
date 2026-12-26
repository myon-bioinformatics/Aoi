"""静止した針メーター: 既存の図の道（figure JSON → figure_svg）に乗り、入力を丸めず検証する。"""
import inspect
import json
import math
import re
import unittest
import xml.etree.ElementTree as ET

import dragowing
from dragowing import figure_fence_html, figure_fence_spec, figure_markdown, figure_svg, needle_figure


def needle_trace(spec):
    return next(t for t in spec["data"] if t.get("name") == "needle")


def texts(spec):
    return [a["text"] for a in spec["layout"]["annotations"]]


class NeedleFigureTests(unittest.TestCase):
    def test_value_is_kept_exactly_and_shown_unrounded(self):
        value = 0.1 + 0.2
        spec = needle_figure(value, 0, 1)
        self.assertEqual(needle_trace(spec)["meta"], {"value": value, "min": 0, "max": 1})
        self.assertEqual(texts(spec)[-1], "<b>0.30000000000000004</b>")
        self.assertIn("0.30000000000000004", " ".join(ET.fromstring(figure_svg(spec)).itertext()))
        self.assertIs(type(needle_trace(spec)["meta"]["value"]), float)

    def test_needle_angle_follows_the_value(self):
        for value, expected in ((0, math.pi), (50, math.pi / 2), (100, 0), (25, math.pi * 3 / 4)):
            with self.subTest(value=value):
                trace = needle_trace(needle_figure(value, 0, 100))
                self.assertEqual((trace["x"][0], trace["y"][0]), (0.0, 0.0))
                self.assertAlmostEqual(math.atan2(trace["y"][1], trace["x"][1]), expected)
                self.assertAlmostEqual(math.hypot(trace["x"][1], trace["y"][1]), 0.8)

    def test_semicircle_scale_and_tick_labels(self):
        spec = needle_figure(72.5, 0, 100, title="CPU", unit=" %")
        self.assertEqual(texts(spec), ["0", "25", "50", "75", "100", "<b>72.5 %</b>"])
        self.assertEqual(len(spec["layout"]["shapes"]), 5)
        arc = spec["data"][0]
        self.assertAlmostEqual(arc["x"][0], -1.0)
        self.assertAlmostEqual(arc["x"][-1], 1.0)
        self.assertTrue(all(y >= -1e-12 for y in arc["y"]))
        self.assertEqual(spec["layout"]["title"], {"text": "CPU"})
        words = " ".join(ET.fromstring(figure_svg(spec)).itertext())
        for label in ("CPU", "0", "25", "50", "75", "100", "72.5 %"):
            self.assertIn(label, words)

    def test_default_ticks_are_ints_when_exact_else_nearest_float(self):
        self.assertEqual(texts(needle_figure(0, -10, 10))[:5], ["-10", "-5", "0", "5", "10"])
        self.assertEqual(texts(needle_figure(0, 0, 1))[:5], ["0", "0.25", "0.5", "0.75", "1"])
        self.assertEqual(texts(needle_figure(0, 0.0, 1.0))[:5], ["0", "0.25", "0.5", "0.75", "1"])   # 割り切れる float は int で出す
        self.assertEqual(texts(needle_figure(0, 0, 1 / 3))[:5],
                         [str(float(f)) if f else "0" for f in [0, 1 / 12, 1 / 6, 1 / 4]] + [str(1 / 3)])

    def test_custom_ticks_and_formats(self):
        spec = needle_figure(1234.5, 0, 2000, ticks=[0, 500, 2000], tick_format=",d",
                             value_format=",.2f", unit=" rpm")
        self.assertEqual(texts(spec), ["0", "500", "2,000", "<b>1,234.50 rpm</b>"])
        self.assertEqual(needle_trace(spec)["meta"]["value"], 1234.5)

    def test_ends_are_inside_the_range(self):
        for value in (-1, 1):
            with self.subTest(value=value):
                self.assertEqual(needle_trace(needle_figure(value, -1, 1))["meta"]["value"], value)

    def test_rejects_invalid_input(self):
        bad = [
            dict(value=float("nan"), lo=0, hi=1), dict(value=0, lo=float("-inf"), hi=1),
            dict(value=0, lo=0, hi=float("inf")), dict(value=True, lo=0, hi=1),
            dict(value="1", lo=0, hi=2), dict(value=None, lo=0, hi=1),
            dict(value=0, lo=1, hi=1), dict(value=0, lo=2, hi=1),
            dict(value=-0.001, lo=0, hi=1), dict(value=1.001, lo=0, hi=1),
            dict(value=0.5, lo=0, hi=1, ticks=[0.5]), dict(value=0.5, lo=0, hi=1, ticks=list(range(51))),
            dict(value=0.5, lo=0, hi=1, ticks=[0, 2]), dict(value=0.5, lo=0, hi=1, ticks=[-1, 1]),
            dict(value=0.5, lo=0, hi=1, ticks=[1, 0]), dict(value=0.5, lo=0, hi=1, ticks=[0, 0]),
            dict(value=0.5, lo=0, hi=1, ticks=[0, float("nan")]),
            dict(value=0.5, lo=0, hi=1, ticks=[0, False]),
        ]
        for args in bad:
            with self.subTest(args=args), self.assertRaises(ValueError):
                needle_figure(args.pop("value"), args.pop("lo"), args.pop("hi"), **args)
        for kwargs in (dict(title=1), dict(unit=None), dict(value_format=1), dict(tick_format=b"d")):
            with self.subTest(kwargs=kwargs), self.assertRaises(TypeError):
                needle_figure(0.5, 0, 1, **kwargs)
        with self.assertRaises(ValueError):
            needle_figure(0.5, 0, 1, value_format="not-a-format")

    def test_json_and_svg_hold_finite_numbers_only(self):
        spec = needle_figure(3, 0, 10, title="温度", unit="℃")
        json.dumps(spec, allow_nan=False)
        svg = figure_svg(spec).decode("utf-8")
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertNotRegex(svg, r"(?i)\b(?:nan|inf|infinity)\b")
        numbers = re.findall(r'(?:x|y|x1|y1|x2|y2|cx|cy|r)="(-?[0-9.]+)"', svg)
        self.assertTrue(numbers and all(math.isfinite(float(n)) for n in numbers))

    def test_static_and_not_hover_only(self):
        spec = needle_figure(3, 0, 10)
        self.assertTrue(all(t["hoverinfo"] == "skip" and t["showlegend"] is False for t in spec["data"]))
        for text in (json.dumps(spec), figure_svg(spec).decode("utf-8")):
            self.assertNotRegex(text, r"(?i)animat|transition|frames|<set\b|hovertemplate|:hover")
        self.assertEqual(spec["layout"]["xaxis"]["fixedrange"], True)

    def test_does_not_use_the_studio_clock(self):
        source = inspect.getsource(needle_figure)
        self.assertNotRegex(source, r"layerSVG|studio_layer_svg|studio")
        self.assertFalse(hasattr(dragowing, "studio_layer_svg"))

    def test_text_is_escaped(self):
        spec = needle_figure(1, 0, 2, unit="<img src=x onerror=alert(1)>", ticks=[0, 2], tick_format="")
        self.assertIn("&lt;img", texts(spec)[-1])
        svg = figure_svg(spec).decode("utf-8")
        self.assertNotIn("<img", svg)
        ET.fromstring(svg)

    def test_markdown_fence_uses_the_same_constructor(self):
        args = dict(value=72.5, lo=0, hi=100, title="負荷", unit=" %", ticks=[0, 50, 100],
                    value_format=".1f", tick_format="d")
        source = "\n".join(figure_markdown("needle", **args).splitlines()[1:-1])
        self.assertEqual(figure_fence_spec(source), needle_figure(**args))
        html = figure_fence_html(source)
        drawn = ET.fromstring(re.search(r"<svg .*?</svg>", html, re.S)[0])
        plain = ET.fromstring(figure_svg(needle_figure(**args)))
        self.assertEqual([t.text for t in drawn.iter("text")], [t.text for t in plain.iter("{http://www.w3.org/2000/svg}text")])
        self.assertNotIn("<script", html)

    def test_fence_rejects_unbounded_tick_format_and_bad_values(self):
        base = '{"kind":"needle","args":{"value":1,"lo":0,"hi":2%s}}'
        for extra in (',"tick_format":"999999999f"', ',"value_format":"999999999f"', ',"tick_format":5',
                      ',"extra":1'):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                figure_fence_spec(base % extra)
        with self.assertRaises(ValueError):
            figure_fence_spec('{"kind":"needle","args":{"value":9,"lo":0,"hi":2}}')


if __name__ == "__main__":
    unittest.main()
