"""Function samples, TOON plot requests, and the DRAgoWing handoff."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path

import aoi  # noqa: F401 — activate sibling path layout
from aoi_paths import ssis_root
from funclib import evaluate_expression, figure_request, parse_formula, sample_named_function, sample_plot
from funclib.plot import plot_html, plot_markdown, read_plot_request
from triglib import angle_to_trig


ROOT = Path(__file__).resolve().parents[1]
SSIS = ssis_root()


def _ssis_ready():
    return (SSIS / "ssislib" / "closed_form_samples.py").is_file()


class FunclibTests(unittest.TestCase):
    def test_ssis_root_has_one_environment_key(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.dict(os.environ, {"AOI_SSIS_ROOT": tmp}, clear=True):
                self.assertEqual(ssis_root(), root)
                # A configured but missing checkout must not fall through to another checkout.
                with self.assertRaisesRegex(ValueError, "closed-form sampling requires SciSeqInfSuites"):
                    sample_plot({"closed-form": "first_order_relaxation",
                                 "from": 0.0, "to": 1.0, "steps": 2})
            with patch.dict(os.environ, {"AOI_C004_SSIS_ROOT": tmp}, clear=True):
                self.assertEqual(ssis_root(), ROOT.parent / "SciSeqInfSuites")

    def test_log1p_preserves_small_arguments_and_real_domain(self):
        x = 1e-16
        self.assertEqual(math.log(1 + x), 0.0)
        self.assertEqual(parse_formula("log1p(x)"), {"log1p": "x"})
        self.assertEqual(evaluate_expression(parse_formula("log1p(x)"), {"x": x}), math.log1p(x))
        self.assertEqual(evaluate_expression({"log1p": -0.5}), math.log(0.5))
        for invalid in (-1, -2, float("nan"), float("inf"), True):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                evaluate_expression({"log1p": invalid})
        sampled = sample_named_function("log1p", start=-2, stop=0, steps=2)
        self.assertEqual(sampled["y"], [None, None, 0.0])

    def test_greek_variable_names_are_accepted(self):
        row = sample_plot({
            "function": "sin",
            "variable": "θ",
            "from": 0.0,
            "to": math.pi / 2,
            "steps": 2,
            "trace": "series",
        })
        self.assertEqual(row["x_title"], "θ")
        self.assertEqual(row["y"][-1], angle_to_trig(theta=math.pi / 2)["sin"])
        self.assertEqual(
            evaluate_expression({"sin": "θ"}, {"θ": math.pi / 2}),
            angle_to_trig(theta=math.pi / 2)["sin"],
        )
        mixed = sample_named_function("cos", variable="α1", start=0.0, stop=1.0, steps=2)
        self.assertEqual(mixed["variable"], "α1")
        figure = figure_request({
            "function": "sin",
            "variable": "θ",
            "from": 0.0,
            "to": 1.0,
            "steps": 2,
            "trace": "series",
        })
        self.assertEqual(figure["args"]["x_title"], "θ")
        with self.assertRaises(ValueError):
            sample_named_function("sin", variable="µ", start=0.0, stop=1.0, steps=2)

    def test_short_formula_reads_greek_and_matches_the_tree(self):
        tree = parse_formula("sin(θ)")
        self.assertEqual(tree, {"sin": "θ"})
        row = sample_plot({
            "formula": "sin(θ)",
            "from": 0.0,
            "to": math.pi / 2,
            "steps": 2,
            "trace": "series",
        })
        self.assertEqual(row["x_title"], "θ")
        self.assertEqual(row["name"], "sin(θ)")
        self.assertEqual(row["y"][-1], angle_to_trig(theta=math.pi / 2)["sin"])
        squared = sample_plot({
            "formula": "2*x + 1",
            "from": 0.0,
            "to": 2.0,
            "steps": 2,
            "trace": "series",
        })
        self.assertEqual(squared["y"], [1.0, 3.0, 5.0])
        with self.assertRaises(ValueError):
            sample_plot({
                "formula": "sin(x) + cos(θ)",
                "from": 0.0,
                "to": 1.0,
                "steps": 2,
            })
        with self.assertRaises(ValueError):
            parse_formula("__import__('os')")
        with self.assertRaises(ValueError):
            sample_plot({
                "formula": "sin(θ)",
                "variable": "x",
                "from": 0.0,
                "to": 1.0,
                "steps": 2,
            })

    def test_formula_power_binds_before_unary_and_is_right_associative(self):
        for formula, expected in (
            ("-2^2", -4.0), ("(-2)^2", 4.0), ("2^-2", 0.25),
            ("2^3^2", 512.0), ("-2^2 * 3", -12.0), ("2^-2^2", 0.0625),
        ):
            with self.subTest(formula=formula):
                self.assertEqual(evaluate_expression(parse_formula(formula)), expected)
        row = sample_plot({"formula": "-x^2", "from": -1, "to": 1,
                           "steps": 2, "trace": "series"})
        self.assertEqual(row["y"], [-1.0, 0.0, -1.0])

    def test_overflowing_sum_stays_missing_at_only_undefined_points(self):
        for spec in ({"+": ["x", "x"]}, {"sum": ["x", "x", 0]}):
            with self.subTest(spec=spec):
                row = sample_plot({"expression": spec, "from": 0, "to": 1e308,
                                   "steps": 2, "trace": "series"})
                self.assertEqual(row["y"], [0.0, 1e308, None])
                with self.assertRaisesRegex(ValueError, "undefined"):
                    evaluate_expression(spec, {"x": 1e308})

    def test_named_sine_matches_triglib(self):
        row = sample_named_function("sin", start=0.0, stop=math.pi, steps=4)
        self.assertEqual(row["x"][0], 0.0)
        self.assertEqual(row["x"][-1], math.pi)
        self.assertEqual(len(row["y"]), 5)
        for abscissa, ordinate in zip(row["x"], row["y"], strict=True):
            self.assertEqual(ordinate, angle_to_trig(theta=abscissa)["sin"])

    def test_expression_keeps_undefined_points_missing(self):
        row = sample_plot({
            "expression": {"/": [1, "x"]},
            "from": -1.0,
            "to": 1.0,
            "steps": 2,
            "trace": "series",
        })
        self.assertEqual(row["owner"], "Aoi")
        self.assertEqual(row["y"][1], None)
        self.assertEqual(evaluate_expression({"+": [{"sin": 0}, 1]}), 1.0)
        figure = figure_request({
            "expression": {"frac": ["x", 2]},
            "from": 0.0,
            "to": 2.0,
            "steps": 2,
            "trace": "series",
        })
        self.assertEqual(figure["kind"], "series")
        self.assertEqual(figure["args"]["y"], [0.0, 0.5, 1.0])

    def test_gif_trace_hands_finite_points_to_dragowing(self):
        request = {
            "function": "cos",
            "from": 0.0,
            "to": 1.0,
            "steps": 4,
            "trace": "gif-series",
            "title": "cos",
        }
        figure = figure_request(request)
        self.assertEqual(figure["kind"], "gif-series")
        self.assertEqual(figure["args"]["frames"], 4)
        self.assertEqual(figure["args"]["series"], [{
            "name": "cos", "x": figure["samples"]["x"], "y": figure["samples"]["y"],
        }])
        self.assertEqual(figure_request({**request, "trace": "series"})["args"]["mode"], "lines+markers")
        markdown = plot_markdown(request)
        self.assertIn("```dragowing-figure", markdown)
        self.assertIn('"kind": "gif-series"', markdown)
        html = plot_html(request)
        self.assertIn("<img ", html)
        with self.assertRaises(ValueError):
            figure_request({
                "expression": {"/": [1, "x"]},
                "from": -1.0,
                "to": 1.0,
                "steps": 2,
                "trace": "gif-series",
            })

    def test_invalid_math_requests_are_rejected(self):
        with self.assertRaises(ValueError):
            sample_named_function("sinh", start=0.0, stop=1.0, steps=2)
        with self.assertRaises(ValueError):
            evaluate_expression("sin(x)")
        with self.assertRaises(ValueError):
            sample_plot({"function": "sin", "from": 0.0, "to": 1.0, "steps": 2, "colour": "red"})
        with self.assertRaises(ValueError):
            sample_plot({"function": "sin", "closed-form": "escape_speed", "from": 1.0, "to": 2.0, "steps": 2})

    @unittest.skipUnless(_ssis_ready(), "SciSeqInfSuites closed-form samples are not checked out")
    def test_closed_form_samples_come_from_ssis(self):
        row = sample_plot({
            "closed-form": "first_order_relaxation",
            "from": 0.0,
            "to": 1.0,
            "steps": 2,
            "parameters": {"y0": 1.0, "y_eq": 0.0, "rate": 1.0},
            "trace": "series",
        })
        self.assertEqual(row["owner"], "SciSeqInfSuites")
        self.assertEqual(row["x_title"], "t")
        sys.path.append(str(SSIS))
        from ssislib.math_primitives import first_order_relaxation
        self.assertEqual(row["y"], [first_order_relaxation(1.0, 0.0, 1.0, t) for t in row["x"]])

    def test_toon_request_round_trips_and_cli_samples(self):
        from aoi_paths import load_cli_args

        dump_toon = load_cli_args().load_vendored("aoi_json_structure", ROOT / "vendor/json_structure.py").dump_toon
        document = {
            "function-plot": {
                "function": "sin",
                "from": 0.0,
                "to": 1.0,
                "steps": 2,
                "trace": "series",
            }
        }
        text = dump_toon(document)
        self.assertEqual(read_plot_request(text)["function"], "sin")
        sampled = sample_plot(text)
        greek = dump_toon({
            "function-plot": {
                "function": "sin",
                "variable": "θ",
                "from": 0.0,
                "to": 1.0,
                "steps": 2,
                "trace": "series",
            }
        })
        self.assertEqual(sample_plot(greek)["x_title"], "θ")
        self.assertEqual(sampled["y"][0], 0.0)
        request = ROOT / "funclib" / "_trial.toon"
        request.write_text(text, encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, "-S", "-m", "funclib", str(request)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
                env={**os.environ, "PYTHONPATH": str(ROOT)},
            )
        finally:
            request.unlink(missing_ok=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["owner"], "Aoi")
        self.assertEqual(len(payload["x"]), 3)
