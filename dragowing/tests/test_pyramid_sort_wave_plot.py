"""dragolib/pyramid_sort_wave_plot.py: the pyramid-sort-wave/v1 operation-count bar SVG (#256, parent #684)."""
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

from dragolib import pyramid_sort_wave_plot as PSW

_NS = "{http://www.w3.org/2000/svg}"
# FFSS の pyramid-sort-wave/v1 を模した 9 アルゴリズム（Bogo だけ step_cap で capped）
TRACES = [
    {"algorithm": "Bubble Sort", "status": "sorted", "operations": 78_120},
    {"algorithm": "Selection Sort", "status": "sorted", "operations": 39_060},
    {"algorithm": "Insertion Sort", "status": "sorted", "operations": 19_530},
    {"algorithm": "Merge Sort", "status": "sorted", "operations": 2_216},
    {"algorithm": "Quick Sort", "status": "sorted", "operations": 2_904},
    {"algorithm": "Heap Sort", "status": "sorted", "operations": 4_380},
    {"algorithm": "Shell Sort", "status": "sorted", "operations": 3_100},
    {"algorithm": "Radix Sort", "status": "sorted", "operations": 840},
    {"algorithm": "Bogo Sort", "status": "capped", "operations": 100_000},
]


def _parse(svg: str) -> ET.Element:
    return ET.fromstring(svg)


def _bars(root: ET.Element) -> list[ET.Element]:
    # 背景の rect（x 属性なし）を除いた、1 行 1 本のバー
    return [r for r in root.iter(f"{_NS}rect") if "x" in r.attrib]


def _texts(root: ET.Element) -> list[str]:
    return [t.text or "" for t in root.iter(f"{_NS}text")]


class PyramidSortWavePlotTests(unittest.TestCase):
    def test_text_takes_the_shared_font_tokens(self):
        # 🔤 Meiryo via --ui-font, labels and counts via --ui-font-mono; no stack written on a text of its own
        root = _parse(PSW.render_ops_bar_svg(TRACES))
        style = root.find(f"{_NS}style").text
        self.assertIn("var(--ui-font,Meiryo", style)
        self.assertIn("var(--ui-font-mono,", style)
        texts = list(root.iter(f"{_NS}text"))
        self.assertFalse([t for t in texts if "font-family" in t.attrib])
        self.assertEqual(sum(t.get("class") == "mono" for t in texts), 2 * len(TRACES))

    def test_one_bar_and_label_per_algorithm_in_input_order(self):
        root = _parse(PSW.render_ops_bar_svg(TRACES))
        self.assertEqual(len(_bars(root)), len(TRACES))
        texts = _texts(root)
        names = [t for t in texts if t in {tr["algorithm"] for tr in TRACES}]
        self.assertEqual(names, [tr["algorithm"] for tr in TRACES])
        self.assertIn("Pyramid Sort Wave", texts[0])
        self.assertIn("pyramid-sort-wave/v1", texts[0])
        self.assertIn("Dashed amber = step-capped", texts[-1])
        self.assertEqual(root.attrib["role"], "img")
        self.assertEqual(root.attrib["aria-label"], "Pyramid Sort Wave Operations")

    def test_value_labels_match_given_operations(self):
        texts = _texts(_parse(PSW.render_ops_bar_svg(TRACES)))
        for tr in TRACES:
            label = f"{tr['operations']:,}" + (" (capped)" if tr["status"] == "capped" else "")
            self.assertIn(label, texts)
        self.assertEqual(sum("(capped)" in t for t in texts), 1)

    def test_bar_widths_are_proportional_to_operations(self):
        width = 760
        bars = _bars(_parse(PSW.render_ops_bar_svg(TRACES, width=width)))
        bar_max_w = width - 148 - 128
        top = max(tr["operations"] for tr in TRACES)
        for tr, bar in zip(TRACES, bars):
            expected = max(4, tr["operations"] / top * bar_max_w)
            self.assertAlmostEqual(float(bar.attrib["width"]), expected, places=1)
        self.assertAlmostEqual(float(bars[-1].attrib["width"]), bar_max_w, places=1)

    def test_capped_runs_are_dashed_and_completed_runs_solid(self):
        bars = _bars(_parse(PSW.render_ops_bar_svg(TRACES)))
        for tr, bar in zip(TRACES, bars):
            if tr["status"] == "capped":
                self.assertEqual(bar.attrib["fill"], "#d29922")
                self.assertIn("stroke-dasharray", bar.attrib)
            else:
                self.assertNotIn("stroke-dasharray", bar.attrib)
                self.assertEqual(bar.attrib["fill"], "#38bdf8" if tr["operations"] < 10_000 else "#818cf8")

    def test_height_and_viewbox_follow_row_count(self):
        for n in (1, 3, len(TRACES)):
            root = _parse(PSW.render_ops_bar_svg(TRACES[:n], width=640))
            height = 56 + 34 * n + 36
            self.assertEqual(root.attrib["width"], "640")
            self.assertEqual(root.attrib["height"], str(height))
            self.assertEqual(root.attrib["viewBox"], f"0 0 640 {height}")

    def test_deterministic_without_wall_clock(self):
        first = PSW.render_ops_bar_svg(TRACES)
        with mock.patch("time.time", return_value=0.0), mock.patch("time.monotonic", return_value=0.0):
            second = PSW.render_ops_bar_svg([dict(t) for t in TRACES])
        self.assertEqual(first, second)
        self.assertNotIn("time", vars(PSW))
        self.assertNotIn("datetime", vars(PSW))

    def test_algorithm_names_are_escaped(self):
        svg = PSW.render_ops_bar_svg([{"algorithm": "A<&>B", "status": "sorted", "operations": 5}])
        self.assertIn("A&lt;&amp;&gt;B", svg)
        self.assertIn("A<&>B", _texts(_parse(svg)))

    def test_zero_and_empty_inputs_still_render(self):
        zero = _parse(PSW.render_ops_bar_svg([{"algorithm": "Noop", "status": "sorted", "operations": 0}]))
        self.assertEqual(float(_bars(zero)[0].attrib["width"]), 4.0)
        empty = _parse(PSW.render_ops_bar_svg([]))
        self.assertEqual(_bars(empty), [])
        self.assertEqual(empty.attrib["height"], str(56 + 36))

    def test_cli_reads_jsonl_and_writes_same_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "traces.jsonl"
            out = Path(tmp) / "ops.svg"
            src.write_text("\n".join(json.dumps(t) for t in TRACES) + "\n\n", encoding="utf-8")
            with mock.patch.object(sys, "argv", ["pyramid_sort_wave_plot.py", str(src), "--out", str(out)]):
                PSW.main()
            self.assertEqual(out.read_text(encoding="utf-8"), PSW.render_ops_bar_svg(TRACES))


if __name__ == "__main__":
    unittest.main()
