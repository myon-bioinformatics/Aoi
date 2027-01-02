"""Regression tests for SVG XML well-formedness and safe escaping (#1256).

Covers ``figure_svg`` and ``figure_themed_svg`` with Japanese/Unicode text, XML
metacharacters, and injection-like strings across transparent and opaque backgrounds.
"""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from dragowing import figure_svg, figure_themed_svg, multi_series_figure

ALLOWED_TAGS = frozenset({"circle", "clipPath", "g", "line", "path", "rect", "svg", "text"})


def _assert_safe_svg(testcase: unittest.TestCase, svg_text: str) -> ET.Element:
    root = ET.fromstring(svg_text)
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        testcase.assertIn(tag, ALLOWED_TAGS, msg=f"unexpected SVG tag: {tag}")
        for attr in elem.attrib:
            low = attr.lower()
            testcase.assertFalse(low.startswith("on"), msg=f"event handler attribute emitted: {attr}")
            testcase.assertNotIn("href", low, msg=f"href attribute emitted: {attr}")
    return root


class FigureSvgSafetyTests(unittest.TestCase):
    def test_special_chars_and_unicode_produce_safe_xml(self) -> None:
        spec = multi_series_figure(
            [{"x": [1, 2], "y": [3, 4], "name": 'A & B <"quoted"> \'x\' 日本語'}],
            axes={
                "x": {"label": 'x <1> & "2"', "type": "continuous"},
                "y": {"label": "日本語 <script>alert(1)</script>", "type": "continuous"},
            },
        )
        _assert_safe_svg(self, figure_svg(spec).decode("utf-8"))
        themed = figure_themed_svg(spec, label='L & "Q" <tag>')
        root = _assert_safe_svg(self, themed)
        self.assertEqual(root.attrib.get("aria-label"), 'L & "Q" <tag>')

    def test_angle_brackets_and_event_like_strings_stay_escaped(self) -> None:
        spec = multi_series_figure(
            [{"x": [1, 2], "y": [3, 4], "name": 'x > 1 & y < 2 "onload=alert(1)"'}],
            axes={
                "x": {"label": "a>b", "type": "continuous"},
                "y": {"label": "c<d", "type": "continuous"},
            },
        )
        _assert_safe_svg(self, figure_svg(spec).decode("utf-8"))
        root = _assert_safe_svg(self, figure_themed_svg(spec, label="a>b"))
        self.assertEqual(root.attrib.get("aria-label"), "a>b")

    def test_opaque_background_escapes_aria_label(self) -> None:
        spec = multi_series_figure(
            [{"x": [1, 2], "y": [3, 4], "name": "opaque"}],
            axes={
                "x": {"label": "x", "type": "continuous"},
                "y": {"label": "y", "type": "continuous"},
            },
        )
        spec["layout"]["paper_bgcolor"] = "#ffffff"
        root = _assert_safe_svg(self, figure_themed_svg(spec, label="<svg onload=alert(1)>"))
        self.assertEqual(root.attrib.get("aria-label"), "<svg onload=alert(1)>")

    def test_raw_plotly_dict_with_html_title_stays_safe_xml(self) -> None:
        spec = {
            "data": [{"type": "scatter", "x": [1, 2], "y": [3, 4]}],
            "layout": {
                "title": {"text": "<img src=x onerror=alert(1)>"},
                "paper_bgcolor": "rgba(0,0,0,0)",
                "plot_bgcolor": "rgba(0,0,0,0)",
            },
        }
        _assert_safe_svg(self, figure_svg(spec).decode("utf-8"))
        _assert_safe_svg(self, figure_themed_svg(spec, label="raw-title"))


if __name__ == "__main__":
    unittest.main()
