"""Tests for stdlib GIF89a rendering in dragolib.gif and dragowing."""

import base64
import json
import re
import unittest
from unittest.mock import patch

from dragolib.gif import _draw_dot, encode_gif, series_gif_bytes
from dragowing import figure_fence_html, figure_fence_spec, figure_fence_text, figure_gif, figure_svg, gif_series_figure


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
        with patch("dragolib.gif._draw_line", side_effect=AssertionError("unexpected rasterization")), \
             patch("dragolib.gif.encode_gif", side_effect=AssertionError("unexpected encoding")):
            spec = figure_fence_spec(body)
            self.assertEqual(spec, gif_series_figure(**args))
            self.assertTrue(figure_svg(spec).startswith(b"<svg"))

        with patch("dragolib.gif.encode_gif", wraps=encode_gif) as encoder:
            html = figure_fence_html(body)
            encoder.assert_called_once()
        self.assertIn('class="dragowing-figure"', html)
        self.assertIn('alt="2 周期アニメーション"', html)
        self.assertIn('style="max-width:100%;height:auto"', html)
        self.assertNotIn("<script", html)
        match = re.search(r'src="data:image/gif;base64,([^"]+)"', html)
        self.assertIsNotNone(match)
        decoded = base64.b64decode(match.group(1))
        self.assertTrue(decoded.startswith(b"GIF89a"))
        self.assertIn(b"NETSCAPE2.0", decoded)
        self.assertTrue(decoded.endswith(b"\x3B"))
        size = (int.from_bytes(decoded[6:8], "little"), int.from_bytes(decoded[8:10], "little"))
        self.assertIn(f'width="{size[0]}" height="{size[1]}"', html)   # 📐 the box is reserved before decoding
        self.assertEqual(decoded, series_gif_bytes(
            args["series"], width=args["width"], height=args["height"],
            frames=args["frames"], delay_cs=args["delay_cs"],
        ))

    def test_spec_rejects_invalid_gif_contract_without_rendering(self) -> None:
        series = [{"x": [0, 1], "y": [1, 0]}]
        cases = [
            ([], {}),
            ([{"x": [0], "y": [1]}], {}),
            ([{"x": [0, float("nan")], "y": [1, 0]}], {}),
            ([{"x": [-1e308, 1e308], "y": [1, 0]}], {}),
            (series, {"width": 79}),
            (series, {"height": 59}),
            (series, {"frames": 1}),
            (series, {"delay_cs": 0}),
            (series, {"delay_cs": True}),
        ]
        with patch("dragolib.gif._draw_line", side_effect=AssertionError("unexpected rasterization")), \
             patch("dragolib.gif.encode_gif", side_effect=AssertionError("unexpected encoding")):
            for data, options in cases:
                with self.subTest(data=data, options=options):
                    with self.assertRaises(ValueError):
                        gif_series_figure(data, **options)
                    with self.assertRaises(ValueError):
                        series_gif_bytes(data, **options)

    def test_series_gif_rejects_bad_inputs(self) -> None:
        with self.assertRaises(ValueError):
            series_gif_bytes([])
        with self.assertRaises(ValueError):
            series_gif_bytes([{"x": [0.0], "y": [0.0]}])
        with self.assertRaises(ValueError):
            series_gif_bytes([{"x": [0.0, 1.0], "y": [0.0, float("nan")]}])
        with self.assertRaises(ValueError):
            series_gif_bytes([{"x": [0.0, 1.0], "y": [0.0, 1.0]}], smear="yes")  # type: ignore[arg-type]

    def test_smear_follows_turns_returns_and_duplicate_vertices(self) -> None:
        # 160x120 with pad=16 projects the corner to (80, 16).
        cases = (
            ([0, 1, 2, 2, 2], [0, 1, 0, 0, 0],
             [(48, 60, 2, 9), (80, 16, 3, 4), (112, 60, 3, 4)], (144, 104)),
            ([0, 1, 0, 0, 0], [0, 1, 0, 0, 0],
             [(80, 60, 2, 9), (144, 16, 3, 4), (80, 60, 3, 4)], (16, 104)),
            ([0, 0, 1, 1, 2, 2, 2, 2, 2], [0, 0, 1, 1, 0, 0, 0, 0, 0],
             [(48, 60, 2, 9), (80, 16, 3, 4), (112, 60, 3, 4)], (144, 104)),
            ([0, 1, 3, 3, 3], [0, 0, 0, 0, 0],
             [(48, 104, 2, 9), (80, 104, 3, 4), (112, 104, 3, 4)], (144, 104)),
        )
        for xs, ys, trail, head in cases:
            with self.subTest(xs=xs, ys=ys):
                data = [{"x": xs, "y": ys, "color": "cyan"}]
                with patch("dragolib.gif._draw_dot", wraps=_draw_dot) as dots:
                    series_gif_bytes(data, width=160, height=120, frames=2, smear=True)
                self.assertEqual([call.args[3:] for call in dots.call_args_list],
                                 [*trail, (*head, 4, 4), (*head, 2, 10), (*head, 4, 4)])

    def test_smear_uses_previous_rendered_limit_and_stationary_frames(self) -> None:
        options = {"width": 160, "height": 120, "frames": 8, "delay_cs": 8}
        data = [{"x": [0, 1], "y": [0, 1], "color": "cyan"}]
        with patch("dragolib.gif._draw_dot", wraps=_draw_dot) as dots:
            series_gif_bytes(data, **options, smear=True)
        calls = [call.args[3:] for call in dots.call_args_list]
        self.assertEqual(calls[:5], [(48, 82, 2, 9), (80, 60, 3, 4), (112, 38, 3, 4),
                                    (144, 16, 4, 4), (144, 16, 2, 10)])
        self.assertEqual(calls[5:], [(144, 16, 4, 4)] * 7)
        stationary = [{"x": [1, 1, 1], "y": [2, 2, 2]}]
        self.assertEqual(series_gif_bytes(stationary, **options, smear=True),
                         series_gif_bytes(stationary, **options))

    def test_smear_preserves_multiseries_frames_delay_and_size(self) -> None:
        options = {"width": 160, "height": 120, "frames": 2, "delay_cs": 8}
        data = [
            {"x": [0, 1, 2, 2, 2], "y": [0, 1, 0, 0, 0], "color": "cyan"},
            {"x": [0, 1, 2, 2, 2], "y": [1, 0, 1, 1, 1], "color": "green"},
        ]
        with patch("dragolib.gif._draw_dot", wraps=_draw_dot) as dots, \
             patch("dragolib.gif.encode_gif", wraps=encode_gif) as encoder:
            smeared = series_gif_bytes(data, **options, smear=True)
        calls = [call.args[3:] for call in dots.call_args_list]
        self.assertEqual(calls[:10], [
            (48, 60, 2, 9), (80, 16, 3, 4), (112, 60, 3, 4), (144, 104, 4, 4), (144, 104, 2, 10),
            (48, 60, 2, 9), (80, 104, 3, 6), (112, 60, 3, 6), (144, 16, 4, 6), (144, 16, 2, 10),
        ])
        self.assertEqual(calls[10:], [(144, 104, 4, 4), (144, 16, 4, 6)])
        encoder.assert_called_once()
        frames = encoder.call_args.args[0]
        self.assertEqual(len(frames), options["frames"])
        self.assertEqual(encoder.call_args.kwargs["delay_cs"], options["delay_cs"])
        self.assertEqual(encoder.call_args.kwargs["loop"], 0)
        self.assertEqual(frames[0][60 * 160 + 48], 9)
        self.assertEqual(frames[0][104 * 160 + 144], 10)
        self.assertEqual(frames[0][16 * 160 + 144], 10)
        # A stationary interval is rendered exactly as the plain frame.
        with patch("dragolib.gif.encode_gif", wraps=encode_gif) as plain_encoder:
            plain = series_gif_bytes(data, **options)
        self.assertEqual(frames[1], plain_encoder.call_args.args[0][1])
        self.assertEqual(len(plain_encoder.call_args.args[0]), len(frames))
        self.assertEqual(plain_encoder.call_args.kwargs["delay_cs"] * len(frames),
                         encoder.call_args.kwargs["delay_cs"] * len(frames))
        self.assertNotEqual(smeared, plain)
        # Broad fixture-specific size guard, not a global compression promise.
        self.assertLess(len(smeared), 2 * len(plain))

    def test_highlights_follow_actual_vertices_without_changing_timing(self) -> None:
        data = [{"x": [0, 1, 2, 3, 4], "y": [0, 0, 1, 0, 0], "color": "cyan"}]
        options = dict(width=160, height=120, frames=4, delay_cs=8, smear=True)
        marks = [
            {"series": 0, "point": 2, "style": "ring", "label": "頂点"},
            {"series": 0, "point": 3, "style": "box", "label": "戻り"},
        ]
        with patch("dragolib.gif.encode_gif", wraps=encode_gif) as encoder:
            marked = series_gif_bytes(data, highlights=marks, **options)
        frames = encoder.call_args.args[0]
        with patch("dragolib.gif.encode_gif", wraps=encode_gif) as plain_encoder:
            plain = series_gif_bytes(data, **options)
        original = plain_encoder.call_args.args[0]
        self.assertEqual(len(frames), 4)
        self.assertEqual(encoder.call_args.kwargs, plain_encoder.call_args.kwargs)
        self.assertEqual(frames[0], original[0])
        # The ring appears on reaching the actual source point, then persists.
        self.assertNotEqual(original[1][8 * 160 + 80], 10)
        self.assertEqual([f[8 * 160 + 80] for f in frames[1:]], [10, 10, 10])
        # The box at (112, 104) is absent before point 3 is reached.
        self.assertNotEqual(frames[1][97 * 160 + 112], 10)
        self.assertEqual([f[97 * 160 + 112] for f in frames[2:]], [10, 10])
        self.assertEqual(frames[-1][16 * 160 + 80], original[-1][16 * 160 + 80])
        self.assertLess(len(marked), 2 * len(plain))
        self.assertEqual(series_gif_bytes(data, highlights=[], **options), plain)

    def test_highlight_fence_preserves_identity_and_escapes_label(self) -> None:
        data = [{"name": "往復", "x": [0, 1, 0], "y": [0, 1, 0]},
                {"name": "停止", "x": [0, 0, 0], "y": [2, 2, 2]}]
        marks = [{"series": 0, "point": 2, "style": "ring", "label": "帰着 <script>"},
                 {"series": 1, "point": 1, "style": "box", "label": "停止"}]
        args = dict(series=data, highlights=marks, width=160, height=120, frames=2)
        body = json.dumps({"kind": "gif-series", "args": args}, ensure_ascii=False)
        spec = figure_fence_spec(body)
        self.assertEqual(spec["layout"]["meta"]["gif"]["highlights"], marks)
        self.assertEqual(spec["data"][0]["x"], data[0]["x"])
        self.assertEqual(figure_gif(spec), series_gif_bytes(data, highlights=marks,
                                                           width=160, height=120, frames=2))
        html = figure_fence_html(body)
        self.assertIn("<figcaption><ul>", html)
        self.assertIn("○ 系列1 点3 (x=0, y=0): 帰着 &lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        terminal = figure_fence_text(body, width=40)
        self.assertIn("○ 系列1 点3 (x=0, y=0): 帰着 <script>", terminal)
        self.assertIn("□ 系列2 点2 (x=0, y=2): 停止", terminal)
        self.assertNotIn("\x1b", terminal)

    def test_invalid_highlights_rejected_before_rasterization(self) -> None:
        data = [{"x": [0, 1], "y": [1, 0]}]
        mark = {"series": 0, "point": 1, "style": "ring", "label": "重要"}
        bad = [
            {}, [dict(mark, series=True)], [dict(mark, series=1)],
            [dict(mark, point=-1)], [dict(mark, point=2)], [dict(mark, point=True)],
            [dict(mark, style="arrow")], [dict(mark, label="")],
            [dict(mark, label="\x1b[31m")], [dict(mark, label="x" * 121)],
            [mark, mark], [dict(mark, extra=1)], [mark] * 65,
        ]
        with patch("dragolib.gif._draw_line", side_effect=AssertionError("unexpected rasterization")):
            for marks in bad:
                with self.subTest(marks=marks):
                    with self.assertRaises(ValueError):
                        gif_series_figure(data, highlights=marks)
                    with self.assertRaises(ValueError):
                        series_gif_bytes(data, highlights=marks)

    def test_gif_series_smear_changes_fast_frames_and_validates_fence(self) -> None:
        base_args = {
            "series": [
                {"name": "step", "x": [0.0, 0.25, 0.5, 0.75, 1.0], "y": [0.0, 0.1, 1.0, 1.0, 1.0], "color": "#38bdf8"},
            ],
            "width": 200,
            "height": 120,
            "frames": 6,
            "delay_cs": 8,
        }
        plain_html = figure_fence_html(json.dumps({"kind": "gif-series", "args": base_args}))
        smear_args = {**base_args, "smear": True}
        smear_spec = figure_fence_spec(json.dumps({"kind": "gif-series", "args": smear_args}))
        self.assertTrue(smear_spec["layout"]["meta"]["gif"]["smear"])
        smear_html = figure_fence_html(json.dumps({"kind": "gif-series", "args": smear_args}))
        self.assertNotEqual(plain_html, smear_html)
        match = re.search(r'src="data:image/gif;base64,([^"]+)"', smear_html)
        self.assertIsNotNone(match)
        decoded = base64.b64decode(match.group(1))
        self.assertTrue(decoded.startswith(b"GIF89a"))
        self.assertTrue(decoded.endswith(b"\x3B"))


if __name__ == "__main__":
    unittest.main()



def test_figure_kinds_is_the_read_only_list_the_fence_accepts():
    import pytest
    from dragowing import FIGURE_KINDS
    assert tuple(FIGURE_KINDS) == ("bar", "stacked-bar", "pie", "series", "multi-series", "gif-series", "gif-chain",
                                   "needle", "clock", "matrix", "graph", "grid-height", "spatial", "sankey", "waterfall",
                                   "xyz", "structure", "contact-distance", "region-grid", "region-breakdown",
                                   "rank-trajectory", "team-heatmap", "range-screen")
    with pytest.raises(TypeError):
        FIGURE_KINDS["treemap"] = None
    assert figure_fence_spec(json.dumps({"kind": "bar", "args": {"labels": ["a"], "values": [1]}}))["data"]
    with pytest.raises(ValueError):
        figure_fence_spec(json.dumps({"kind": "treemap", "args": {}}))


def test_cli_finds_dragolib_beside_it_when_run_isolated():
    import subprocess
    import sys
    from pathlib import Path
    script = Path(__file__).resolve().parents[1] / "dragowing.py"
    heatmap = subprocess.run([sys.executable, "-I", "-S", str(script), "--heatmap", "-"],
                             input='{"z": [[1, 2], [3, 4]]}', capture_output=True, text=True, timeout=60)
    assert heatmap.returncode == 0, heatmap.stderr
    assert json.loads(heatmap.stdout)["layers"][0]["kind"] == "heatmap"
    code = ("import importlib.util, sys; spec = importlib.util.spec_from_file_location('dw', sys.argv[1]); "
            "dw = importlib.util.module_from_spec(spec); spec.loader.exec_module(dw); "
            "spec = dw.gif_series_figure([{'name': 'a', 'x': [0, 1], 'y': [0, 1]}], frames=2); "
            "print(dw.figure_gif(spec)[:6].decode())")
    gif = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(script)],
                         capture_output=True, text=True, timeout=60)
    assert gif.returncode == 0, gif.stderr
    assert gif.stdout.strip() == "GIF89a"


def test_gif_chain_figure_renders_animated_gif_and_rejects_bad_inputs():
    from dragolib.gif import chain_gif_bytes

    frames = [
        {"nodes": [[0.0, 0.0], [-1.0, 0.0], [-2.0, 0.0]]},
        {"nodes": [[0.5, 0.4], [-0.4, 0.1], [-1.3, 0.0]]},
        {"nodes": [[1.0, 0.8], [0.2, 0.4], [-0.7, 0.1]]},
    ]
    plain = figure_fence_html(json.dumps({"kind": "gif-chain", "args": {"frames": frames, "width": 200, "height": 120}}))
    smeared = figure_fence_html(json.dumps({"kind": "gif-chain", "args": {"frames": frames, "width": 200, "height": 120, "smear": True}}))
    assert plain != smeared
    match = re.search(r'src="data:image/gif;base64,([^"]+)"', smeared)
    assert match is not None
    decoded = base64.b64decode(match.group(1))
    assert decoded.startswith(b"GIF89a") and decoded.endswith(b"\x3B")
    case = unittest.TestCase()
    for bad in ([], [{"nodes": [[0, 0]]}], [{"nodes": [[0, 0], [1, float("nan")]]}]):
        with case.assertRaises(ValueError):
            chain_gif_bytes(bad)



def test_chain_gif_fits_small_horizontal_and_vertical_motion() -> None:
    from dragolib.gif import chain_gif_bytes

    for axis in (0, 1):
        def render(scale: float) -> bytes:
            frames = []
            for step in range(2):
                nodes = [[0.0, 0.0] for _ in range(3)]
                for k, node in enumerate(nodes):
                    node[axis] = (step - k) * scale
                frames.append({"step": step, "nodes": nodes})
            return chain_gif_bytes(frames, width=200, height=120, delay_cs=11)

        assert render(1e-5) == render(1.0)
        assert render(0.0) != render(1.0)


def test_chain_fence_reads_all_steps_in_order_and_keeps_equal_positions():
    frames = [{"step": step, "nodes": [[x, 1], [x, -0.125], [x - 1, 0]]}
              for step, x in zip((2, 5, 6, 9), (0, 1, 1, 0))]
    axes = {key: {"type": "continuous", "label": label, "unit": "cm"}
            for key, label in (("x", "横 & 奥"), ("y", "高さ"))}
    source = json.dumps({"kind": "gif-chain", "args": {
        "frames": frames, "axes": axes, "delay_cs": 11, "width": 160, "height": 90}})
    spec = figure_fence_spec(source)
    gif = spec["layout"]["meta"]["gif"]
    assert gif["frames"] == [f["nodes"] for f in frames]
    assert gif["steps"] == [2, 5, 6, 9]
    assert spec["data"][0]["x"] == [0, 0, -1]
    plain, shown = figure_fence_text(source), figure_fence_html(source)
    assert "横 &amp; 奥 (cm)" in shown and "横 & 奥 (cm)" in plain
    for output in (plain, shown):
        assert "高さ (cm)" in output and "再生間隔 110 ms" in output
        assert re.findall(r"step (\d+) · (\d+) ms", output) == [
            ("2", "0"), ("5", "110"), ("6", "220"), ("9", "330")]
    for n in range(3):
        assert plain.count(f"#{n} |") == shown.count(f"<span>#{n}　") == 4
    assert "#1 | 1.0 | -0.125" in plain
    assert "<script" not in shown and 'class="dw-read" tabindex="0"' in shown
    raw = base64.b64decode(re.search(r"base64,([^\"]+)", shown)[1])
    assert raw == figure_gif(spec)
    assert raw.count(b"\x21\xf9\x04\x04\x0b\0\0\0") == len(frames)


def test_chain_refuses_damaged_interior_observations_before_drawing():
    import pytest
    good = [[1, 2], [2, 3]]
    for invalid in ({"step": True}, {"step": 0}, {"step": 4}, {"nodes": good + [[2, 2]]},
                    {"nodes": [[0, False], [1, 2]]}, {"nodes": [["1", 0], [2, 0]]}):
        frames = [good, {"nodes": good, **invalid}, {"nodes": good, "step": 3}]
        source = json.dumps({"kind": "gif-chain", "args": {"frames": frames}})
        for render in (figure_fence_text, figure_fence_html):
            with pytest.raises(ValueError):
                render(source)
