"""research/quarter-turn-tile: pre-registered quarter-turn checks."""

from __future__ import annotations

import copy, math, os, runpy, subprocess, sys, tempfile, unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/quarter_turn_tile_math.py"


class QuarterTurnTileTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK QT2", proc.stdout)
        self.assertIn("OK QT5", proc.stdout)


@unittest.skipUnless(os.environ.get("AOI_TYPEWRITER_REAL") == "1", "requires real typewriter provider checkouts")
class QuarterTurnRealIntegration(unittest.TestCase):
    """Use the supplied provider checkouts, never a stand-in or a simulated browser."""

    def test_closed_forms_discrete_state_and_portable_projections(self):
        from fluidlib.typewriter_guide import numeric_frames, numeric_timeline
        from fluidlib.typewriter_sim import type_text, validate_typewriter_result
        from ssislib.typewriter_feed_reference import typewriter_feed_reference
        from pswlib import render_market
        import ascii_artist, dragowing, markdown, toon_format
        from fluidlib import typewriter_sim
        from ssislib import typewriter_feed_reference as feed_module

        for module, key in ((typewriter_sim, "FFSS"), (feed_module, "SSIS")):
            root = os.getenv(f"AOI_TYPEWRITER_{key}_ROOT")
            if root:
                self.assertTrue(Path(module.__file__).resolve().is_relative_to(Path(root).resolve()), module.__file__)

        math_owner = runpy.run_path(str(SCRIPT))
        for tile in ((2, 2), (3, 1), (7, 2)):
            current = tile
            for turn in range(4):
                current = math_owner["quarter_turn"](current)
                self.assertEqual(current, tile[::-1] if turn % 2 == 0 else tile)
        physics = typewriter_feed_reference()
        self.assertAlmostEqual(physics["drop_time_s"], math.sqrt(2 * 0.08 / 9.80665), places=12)
        self.assertAlmostEqual(physics["landing_speed_mps"], math.sqrt(2 * 9.80665 * 0.08), places=12)
        self.assertAlmostEqual(physics["rubber_force_n"], -40.0 * 0.02, places=12)
        self.assertAlmostEqual(physics["rubber_energy_j"], 0.5 * 40.0 * 0.02**2, places=12)
        # Physical drop time is not a clock for a whole key stroke.
        for text in ("A", "TEAM", "文字タイル", "ABCDEFGH", "A" * 16):
            with self.subTest(text=text):
                stock = max(8, len(text))
                result = type_text(text, columns=stock, magazine=stock)
                validate_typewriter_result(result)
                for i, frame in enumerate(result["frames"]):
                    self.assertEqual(frame["column"], math_owner["advance_column"](0, i))
                    self.assertEqual(frame["magazine"] + frame["seated"], stock)
                    self.assertEqual(frame["typed"], i)
                    self.assertIs(frame["turned"], i > 0)
                    if i:
                        self.assertEqual(frame["letter"], text[i-1])
                records = numeric_frames(result) + numeric_timeline(result)
                panels = [panel for record in records if "frames" in record
                          for panel in record["frames"]["frames"]]
                self.assertEqual(len(panels), len(text) + 1)
                expected = [[f"残り  {stock-i}", f"装着  {i}", f"列  {i}"] for i in range(len(text)+1)]
                self.assertEqual([[item["label"] for item in panel["checklist"]["sections"][0]["items"]]
                                  for panel in panels], expected)
                chart = next(record["multi-series"] for record in records if "multi-series" in record)
                spec = dragowing.multi_series_figure(**chart)
                steps = list(range(len(text)+1))
                self.assertEqual([list(trace["x"]) for trace in spec["data"]], [steps] * 3)
                self.assertEqual([list(trace["y"]) for trace in spec["data"]],
                                 [[stock-i for i in steps], steps, steps])
                self.assertEqual([trace["mode"] for trace in spec["data"]], ["markers"] * 3)
                source = "\n\n".join("```toon\n" + toon_format.dumps(record) + "\n```" for record in records)
                for record in records:
                    self.assertEqual(toon_format.loads(toon_format.dumps(record)), record)
                options = dict(markdown=markdown, ascii_artist=ascii_artist, dragowing=dragowing, toon=toon_format)
                terminal = render_market.render_terminal(source, **options, color=False)
                for panel, row in zip(panels, expected, strict=True):
                    self.assertIn(panel["label"], terminal)
                    self.assertTrue(all(line in terminal for line in row))
                self.assertIn("class=\"dragowing-figure\"", render_market.render_document(source, **options))
                broken = copy.deepcopy(result)
                broken["frames"][1]["column"] += 1
                for project in (numeric_frames, numeric_timeline):
                    with self.assertRaises(ValueError):
                        project(broken)

    @unittest.skipUnless(os.environ.get("AOI_TYPEWRITER_BROWSER") == "1", "requires actual Chromium")
    def test_every_default_panel_can_be_selected_in_chromium(self):
        from fluidlib.typewriter_guide import numeric_frames, numeric_timeline
        from pswlib import render_market
        import ascii_artist, btk, dragowing, markdown, toon_format

        data = numeric_frames() + numeric_timeline()
        source = "\n\n".join("```toon\n" + toon_format.dumps(row) + "\n```" for row in data)
        options = dict(markdown=markdown, ascii_artist=ascii_artist, dragowing=dragowing, toon=toon_format)
        executable = os.environ.get("AOI_TYPEWRITER_CHROME")
        with tempfile.TemporaryDirectory() as temp:
            for theme in ("modern", "github-like"):
                page = Path(temp) / f"{theme}.html"
                page.write_text(render_market.render_document(source, **options, theme=theme), encoding="utf-8")
                for width in (320, 1280):
                    for i in range(5):
                        with self.subTest(theme=theme, width=width, step=i):
                            selector = ".aa-guide > label:has(input:checked) + section"
                            observation = btk.chrome_act(
                                str(page), width=width, height=900,
                                steps=[("click", f".aa-guide > label:nth-of-type({i+1})")],
                                expect_visible=[selector],
                                expression="""(()=>({
                                    observed:[...document.querySelectorAll('.aa-guide > label:has(input:checked) + section li strong')].map(x=>x.textContent),
                                    visible:[...document.querySelectorAll('.aa-guide > section')].filter(x=>getComputedStyle(x).display!=='none').length,
                                    chart:(e=>{const r=e?.getBoundingClientRect();return r?.width>0&&r.height>0
                                      &&(e.localName!=='img'||e.complete&&e.naturalWidth>0)})(document.querySelector('figure.dragowing-figure :is(img,svg)')),
                                    width:document.documentElement.scrollWidth,
                                    viewport:innerWidth
                                }))()""",
                                executable=Path(executable) if executable else None,
                                no_sandbox=os.environ.get("AOI_TYPEWRITER_NO_SANDBOX") == "1")
                            self.assertTrue(observation["ok"], observation)
                            self.assertEqual(observation["error_count"], 0, observation)
                            value = observation["value"]
                            self.assertEqual(value["observed"], [f"残り  {8-i}", f"装着  {i}", f"列  {i}"])
                            self.assertEqual(value["visible"], 1)
                            self.assertTrue(value["chart"])
                            self.assertLessEqual(value["width"], value["viewport"] + 1)


if __name__ == "__main__":
    unittest.main()
