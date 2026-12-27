"""Tests for stdlib GIF89a rendering in dragolib.gif and dragowing."""

import base64
import json
import re
import struct
import unittest
from unittest.mock import patch

from dragolib.gif import _draw_dot, _lzw_decode, encode_gif, read_gif, series_gif_bytes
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

    def test_caller_palette_scale_diff_and_delays_read_back(self) -> None:
        # 🎨 FFSS pixel water: its own palette, pixel-art scale, only the changed rectangle, >240 frames
        palette = [(10, 20, 30), (200, 100, 50), (0, 255, 0)]
        grids = [bytes([(i + t) % 3 if 2 <= i % 6 <= 4 and t % 3 else 0 for i in range(24)]) for t in range(300)]
        raw = encode_gif(grids, width=6, height=4, palette=palette, scale=3, diff=True,
                         delay_cs=[4 + t % 2 for t in range(300)])
        self.assertEqual(raw[6:11], bytes([18, 0, 12, 0, 0x91]))  # 18x12 screen, 4-colour table (bits 2)
        self.assertEqual(raw[13:25], bytes([10, 20, 30, 200, 100, 50, 0, 255, 0, 0, 0, 0]))
        back = read_gif(raw)
        self.assertEqual((back["width"], back["height"], len(back["frames"])), (18, 12, 300))
        for grid, frame in zip(grids, back["frames"]):
            self.assertEqual(frame, bytes(grid[(y // 3) * 6 + x // 3] for y in range(12) for x in range(18)))
        self.assertLess(len(raw), len(encode_gif(grids, width=6, height=4, palette=palette, scale=3, delay_cs=4)))
        noisy = bytes((i * 7919 >> 3) % 251 for i in range(256 * 256))  # fills the LZW table: clear codes
        self.assertEqual(read_gif(encode_gif([noisy], width=256, height=256, palette=[(c, c, c) for c in range(256)]))
                         ["frames"], [noisy])
        with self.assertRaises(ValueError):
            encode_gif(grids[:2], width=6, height=4, palette=palette, delay_cs=[4])
        with self.assertRaises(ValueError):
            encode_gif([bytes([3] * 24)], width=6, height=4, palette=palette)
        with self.assertRaises(ValueError):
            encode_gif(grids[:1], width=6, height=4, palette=[(0, 0, 0)])

    def test_read_gif_rejects_malformed_and_unsupported_streams(self) -> None:
        raw = encode_gif([bytes([1] * 4)], width=2, height=2)
        gce = raw.index(b"\x21\xf9")
        image = gce + 8

        def replace(offset, value):
            return raw[:offset] + value + raw[offset + len(value):]

        cases = {
            "zero width": replace(6, b"\x00\x00"),
            "oversize width": replace(6, struct.pack("<H", 4097)),
            "no global palette": replace(10, b"\x33"),
            "bad background": replace(11, b"\xff"),
            "trailing bytes": raw + b"junk",
            "no frames": raw[:gce] + b";",
            "unsupported disposal": replace(gce + 3, b"\x08"),
            "transparent": replace(gce + 3, b"\x05"),
            "bad control size": replace(gce + 2, b"\x05"),
            "bad control terminator": replace(gce + 7, b"\x01"),
            "unknown rendering extension": replace(gce + 1, b"\x01"),
            "rectangle outside screen": replace(image + 1, b"\x02\x00"),
            "empty rectangle": replace(image + 5, b"\x00\x00"),
            "local palette": replace(image + 9, b"\x80"),
            "interlaced": replace(image + 9, b"\x40"),
            "invalid minimum code size": replace(image + 10, b"\xff"),
        }
        for name, data in cases.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                read_gif(data)
        for end in range(len(raw)):
            with self.subTest(truncation=end), self.assertRaises(ValueError):
                read_gif(raw[:end])

        # The decoded budget counts full composited frames, not tiny diff patches.
        two = encode_gif([bytes([1] * 4)] * 2, width=2, height=2, diff=True)
        self.assertEqual(read_gif(two, max_decoded_bytes=8)["frames"], [bytes([1] * 4)] * 2)
        for budget in (0, 3, 7, True):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                read_gif(two, max_decoded_bytes=budget)

        # Tiny streams, little-endian 3-bit codes, with omitted clear or EOI,
        # surplus pixels, or EOI before the declared frame is complete.
        for codes, count in (([1, 5], 1), ([4, 1], 1), ([4, 1, 2, 5], 1), ([4, 5], 1)):
            bits = sum(code << (3 * i) for i, code in enumerate(codes))
            body = bits.to_bytes((3 * len(codes) + 7) // 8, "little")
            with self.subTest(codes=codes), self.assertRaises(ValueError):
                _lzw_decode(body, 2, count)

    def test_read_gif_retains_encoder_width_transition_bytes(self) -> None:
        import random

        # Existing encoder's final code can land exactly on a code-width
        # transition; the checker accepts its historical byte representation.
        for colors in (2, 3, 4, 7, 16, 32, 128, 256):
            rand = random.Random(17)
            palette = [(i, i, i) for i in range(colors)]
            for n in (1, 2, 3, 4, 7, 8, 16, 31, 32, 63, 64, 127, 128, 255, 256, 511, 512):
                with self.subTest(colors=colors, n=n):
                    frame = bytes(rand.randrange(colors) for _ in range(n))
                    raw = encode_gif([frame], width=n, height=1, palette=palette, comment=b"test")
                    self.assertEqual(read_gif(raw)["frames"], [frame])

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

    def test_gif_colors_are_drawn_as_written_or_refused(self) -> None:
        """🎨 #RGB, #RRGGBB and the palette names are the colours drawn (a new one joins the GIF's colour table);
        anything else is refused, never replaced by a default. A field the GIF cannot draw is refused too."""
        from dragolib.gif import chain_gif_bytes, color_hex
        from dragowing import gif_chain_figure
        self.assertEqual([color_hex(c) for c in ("#F97316", "#0f0", "Cyan", "yellow", "purple")],
                         ["#f97316", "#00ff00", "#38bdf8", "#fbbf24", "#a78bfa"])
        points = {"x": [0, 1, 2], "y": [0, 1, 0]}
        series = [{**points, "color": "#f97316"}, {"x": [0, 1, 2], "y": [1, 0, 1], "color": "#0f0"},
                  {"x": [0, 2], "y": [.5, .5], "color": "violet"}]
        spec = gif_series_figure(series, width=96, height=64, frames=3)
        self.assertEqual([t["line"]["color"] for t in spec["data"]], ["#f97316", "#00ff00", "#a78bfa"])
        raw = figure_gif(spec)
        self.assertEqual(raw, figure_gif(figure_fence_spec(json.dumps({"kind": "gif-series", "args": {
            "series": series, "width": 96, "height": 64, "frames": 3}}))))
        table = [tuple(raw[13 + 3 * k:16 + 3 * k]) for k in range(2 << (raw[10] & 7))]
        self.assertEqual(table[16:18], [(0xF9, 0x73, 0x16), (0, 255, 0)])   # after the 16 base colours, in order
        self.assertTrue({16, 17, 8} <= set(read_gif(raw)["frames"][-1]))
        chain = gif_chain_figure([[[0, 0], [1, 0]], [[0, 0], [1, 1]]], width=96, height=64, color="#F97316")
        self.assertEqual(chain["layout"]["meta"]["gif"]["color"], "#f97316")
        self.assertEqual(max(read_gif(figure_gif(chain))["frames"][-1]), 16)
        self.assertEqual(max(read_gif(chain_gif_bytes([[[0, 0], [1, 0]], [[0, 0], [1, 1]]], width=96, height=64))["frames"][-1]), 10)
        for bad in ("orange", "#f9731", "#gggggg", "rgb(1,2,3)", "", None, 3):
            with self.subTest(color=bad):
                with self.assertRaisesRegex(ValueError, "GIF color must be #RGB, #RRGGBB or one of amber, cyan"):
                    gif_series_figure([{**points, "color": bad}])
                with self.assertRaisesRegex(ValueError, "GIF color must be"):
                    series_gif_bytes([{**points, "color": bad}])
                with self.assertRaisesRegex(ValueError, "GIF color must be"):
                    gif_chain_figure([[[0, 0], [1, 0]], [[0, 0], [1, 1]]], color=bad)
        for field, value in (("mode", "markers"), ("dash", "dot"), ("point_labels", ["a", "b", "c"])):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "no mode, dash or point_labels"):
                gif_series_figure([{**points, field: value}])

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
