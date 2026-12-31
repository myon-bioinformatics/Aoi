"""Unit tests for probelib.simulation_hygiene (BlueProbe#185)."""

from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from blueprobe import observe_inline_scripts
from probelib.simulation_hygiene import SIMULATION_HYGIENE_SCHEMA, audit_simulation_hygiene, main

CLEAN_HTML = """<!doctype html>
<html lang="ja">
<head>
  <style>.magsafe-stage { touch-action: none; }</style>
</head>
<body>
  <h2 id="stage-heading">MagSafe 整列モデル</h2>
  <div class="magsafe-stage" data-sim-stage>
    <svg class="magsafe-svg" role="img" aria-label="MagSafe 磁気リングと整列状態" viewBox="0 0 120 120">
      <circle class="magsafe-ring" cx="60" cy="60" r="26" stroke="#38bdf8" fill="none"></circle>
      <path class="magsafe-arc" d="M 30 60 A 30 30 0 0 1 90 60" stroke="#f59e0b" fill="none"></path>
      <circle cx="60" cy="60" r="4" fill="#0ea5e9"></circle>
    </svg>
  </div>
</body>
</html>
"""

CLEAN_SCRIPT = """
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
let rafId = 0;
function tick() {
  if (!reduced) {
    rafId = requestAnimationFrame(tick);
  }
}
export function unmount() {
  cancelAnimationFrame(rafId);
}
"""


class SimulationHygieneTests(unittest.TestCase):
    def test_inline_script_declaration_scope(self) -> None:
        # Same declared source, mutated type/src only; both consumers must agree.
        source = 'requestAnimationFrame(loop); node.style.setProperty("--x", 1);'
        for attrs, expected in (
            ("", True), (' type=""', True), (' type="module"', True),
            (' type="MODULE"', True), (' type="text/javascript"', True),
            (' type=" TEXT/JAVASCRIPT "', True),
            (' type="application/ecmascript"', True), (' type="text/javascript1.5"', True),
            (' language="javascript"', True),
            (' type="" language="vbscript"', True),
            (' type="application/json"', False), (' type="application/ld+json"', False),
            (' type="importmap"', False), (' type="speculationrules"', False),
            (' type="text/x-template"', False), (' type="text/javascript; charset=utf-8"', False),
            (' type=" module "', False), (' language="vbscript"', False),
            (' src="external.js"', False), (' type="module" src="external.js"', False),
        ):
            with self.subTest(attrs=attrs):
                html = f"<script{attrs}>{source}</script>"
                result = audit_simulation_hygiene(html)
                self.assertEqual(result["counts"]["raf_detected"], expected, result)
                self.assertEqual(observe_inline_scripts(html)["set_property_calls"], int(expected))
                self.assertEqual(result["signals"], (
                    ["missing_raf_cancel_on_unmount", "missing_reduced_motion_guard"] if expected else []
                ))

    def test_inline_script_inert_scope_and_source_indexes(self) -> None:
        source = (
            'requestAnimationFrame(loop);\n'
            'function helper() {}\n'
            'node.style.setProperty("--x", 1);'
        )
        script = f'<script type="module">{source}</script>'
        for container in (
            "template", "noscript", "iframe", "noembed", "noframes",
            "textarea", "title", "xmp", "plaintext",
        ):
            with self.subTest(container=container):
                # Saved light-tree approximation, not a claim of browser execution.
                html = f"<{container}>{script}</{container}>"
                report = observe_inline_scripts(html)
                self.assertEqual(report["module_scripts"], 0)
                self.assertEqual(report["set_property_calls"], 0)
                self.assertEqual(report["records"], [])
                self.assertFalse(audit_simulation_hygiene(html)["counts"]["raf_detected"])

        html = f"<template><div><template>{script}</template></div></template>{script}"
        report = observe_inline_scripts(html)
        self.assertEqual(report["module_scripts"], 1)
        self.assertEqual(report["set_property_calls"], 1)
        self.assertEqual(report["duplicate_helpers"], [])
        self.assertEqual(report["records"][0]["script"], 1)
        self.assertTrue(audit_simulation_hygiene(html)["counts"]["raf_detected"])

        report = observe_inline_scripts(script + html)
        self.assertEqual(report["module_scripts"], 2)
        self.assertEqual(report["set_property_calls"], 2)
        self.assertEqual([row["script"] for row in report["records"]], [0, 2])
        self.assertEqual(report["duplicate_helpers"], [
            {"name": "helper", "count": 2, "scripts": [0, 2]},
        ])

    def test_data_block_cannot_supply_raf_guards(self) -> None:
        loop = "<script>requestAnimationFrame(loop);</script>"
        guards = 'matchMedia("prefers-reduced-motion"); function cleanup(){cancelAnimationFrame(id);}'
        for attrs in (' type="application/json"', ' type="text/x-template"', ' src="external.js"'):
            with self.subTest(attrs=attrs):
                result = audit_simulation_hygiene(loop + f"<script{attrs}>{guards}</script>")
                self.assertEqual(result["signals"], [
                    "missing_raf_cancel_on_unmount", "missing_reduced_motion_guard",
                ])
        self.assertTrue(audit_simulation_hygiene(loop, scripts=[guards])["ok"])

    def test_clean_magsafe_fixture_passes(self) -> None:
        result = audit_simulation_hygiene(CLEAN_HTML, scripts=[CLEAN_SCRIPT], layer="ui")
        self.assertEqual(result["schema"], SIMULATION_HYGIENE_SCHEMA)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["signals"], [])
        self.assertEqual(result["counts"], {"stages": 1, "stage_svgs": 1, "raf_detected": True, "findings": 0})

    def test_inline_touch_action_and_aria_labelledby_pass(self) -> None:
        html = """
        <h3 id="sim-title">磁気リング</h3>
        <div data-drag style="touch-action: pan-y">
          <svg role="img" aria-labelledby="sim-title">
            <circle data-ring stroke="#333" style="fill: none"></circle>
          </svg>
        </div>
        """
        result = audit_simulation_hygiene(html, layer="portfolio")
        self.assertTrue(result["ok"], result)

    def test_svg_labelledby_reuses_control_label_associations(self) -> None:
        html = ('<label for="x">First</label><input id="x"><label for="x">Second</label>'
                '<div data-drag style="touch-action: pan-y"><svg role="img" aria-labelledby="x"></svg></div>')
        result = audit_simulation_hygiene(html)
        self.assertTrue(result["ok"], result)


    def test_label_first_id_and_strict_svg_reference_scopes_remain_distinct(self) -> None:
        from unittest.mock import patch
        from probelib import simulation_hygiene as hygiene

        for identifier, duplicates, accepted in (
            ("x", 0, True),
            ("x", 2, False),  # a third duplicate must not become unique again
            ("x y", 0, False),  # ASCII space disallows an SVG IDREF
            ("x\u00a0y", 0, True),  # NBSP is not an ASCII space
        ):
            with self.subTest(identifier=identifier, duplicates=duplicates):
                html = (f'<template><input id="{identifier}"></template>'
                        f'<label for="{identifier}">First</label><input id="{identifier}">'
                        + f'<span id="{identifier}">Other</span>' * duplicates
                        + f'<label for="{identifier}">Second</label>'
                        + '<div data-drag style="touch-action: pan-y">'
                        + f'<svg role="img" aria-labelledby="{identifier}"></svg></div>')
                associate = hygiene._associated_labels
                with patch.object(hygiene, "_associated_labels", wraps=associate) as observed:
                    result = audit_simulation_hygiene(html)
                observed.assert_called_once()
                elements, first_ids = observed.call_args.args
                first = first_ids[identifier]
                self.assertEqual(first.tag, "input")
                self.assertIn(first, elements)
                self.assertEqual(len(associate(elements, first_ids)[first]), 2)
                self.assertEqual(result["ok"], accepted, result)
                self.assertEqual("missing_stage_svg_a11y" in result["signals"], not accepted)

    def test_missing_or_auto_touch_action_flagged(self) -> None:
        missing = '<div class="magsafe-stage"><svg role="img" aria-label="ok"></svg></div>'
        res_missing = audit_simulation_hygiene(missing)
        self.assertEqual(res_missing["signals"], ["missing_stage_touch_action"])

        auto = '<div data-sim-stage style="touch-action: auto"><svg role="img" aria-label="ok"></svg></div>'
        res_auto = audit_simulation_hygiene(auto)
        self.assertEqual(res_auto["signals"], ["missing_stage_touch_action"])

    def test_inline_style_requires_direct_declarations(self) -> None:
        from html import escape

        for style, expected in (
            ("touch-action: none", True),
            ('content: ";touch-action: none;";', False),
            ('--payload: ";touch-action: none;";', False),
            ('background: url("data:a;touch-action: none;");', False),
            ("--touch-action: none;", False),
            ("touch-action: none !important;", True),
            ("touch-action: none !important; touch-action: auto;", True),
            ("touch-action: none; touch-action: auto !important;", False),
            ('content: "/*"; touch-action: none; content: "*/";', True),
            ("touch-action: /* comment */ pan-y;", True),
            ('content: ";touch-action: auto;"; touch-action: none;', True),
            ('touch-action: none; content: ";touch-action: auto;";', True),
        ):
            with self.subTest(style=style):
                html = (
                    f'<div data-sim-stage style="{escape(style, quote=True)}">'
                    '<svg role="img" aria-label="ok"></svg></div>'
                )
                result = audit_simulation_hygiene(html)
                self.assertEqual(result["counts"]["stages"], 1)
                self.assertEqual(result["ok"], expected, result)
                self.assertEqual(result["signals"], [] if expected else ["missing_stage_touch_action"])

        for style, expected in (
            ("fill: none !important;", True),
            ('content: ";fill: none;";', False),
        ):
            with self.subTest(style=style):
                html = (
                    '<div data-sim-stage style="touch-action: none">'
                    '<svg role="img" aria-label="ok">'
                    f'<circle data-ring stroke="black" style="{escape(style, quote=True)}"/>'
                    '</svg></div>'
                )
                result = audit_simulation_hygiene(html)
                self.assertEqual(result["ok"], expected, result)
                self.assertEqual(result["signals"], [] if expected else ["missing_hollow_shape_fill_none"])

    def test_stage_touch_action_requires_matching_selector(self) -> None:
        html = (
            '<section class="wrapper"><div id="stage" class="magsafe-stage" data-sim-stage>'
            '<span class="child"></span><svg role="img" aria-label="ok"></svg>'
            '</div></section>'
        )
        for selector, expected in (
            ("#stage > .child", False),
            (".magsafe-stage.missing", False),
            (".missing .magsafe-stage", False),
            ("[data-sim-stage] .child", False),
            (".magsafe-stage:hover", False),
            ("div[data-sim-stage]", True),
            (".wrapper > div.magsafe-stage", True),
            (".missing, #stage", True),
            ("div", True),
        ):
            with self.subTest(selector=selector):
                result = audit_simulation_hygiene(
                    html, styles=[selector + " { touch-action: none; }"],
                )
                self.assertEqual(result["counts"]["stages"], 1)
                self.assertEqual(result["ok"], expected, result)
                self.assertEqual(
                    result["signals"], [] if expected else ["missing_stage_touch_action"],
                )

    def test_stage_touch_action_requires_unconditional_css_context(self) -> None:
        html = '<div id="stage" data-sim-stage><svg role="img" aria-label="ok"></svg></div>'
        rule = "#stage { touch-action: none; }"
        for css, expected in (
            (rule, True),
            ("@layer interaction { " + rule + " }", True),
            ("@media print { " + rule + " }", False),
            ("@supports (unknown: value) { " + rule + " }", False),
            ("@container (width > 100px) { " + rule + " }", False),
            ("@scope (.missing) { " + rule + " }", False),
            ("@starting-style { " + rule + " }", False),
            ("@media print { @layer interaction { " + rule + " } }", False),
            ('#stage { content: "{"; touch-action: none; }', True),
            ("@layer interaction { " + rule, False),
        ):
            with self.subTest(css=css):
                result = audit_simulation_hygiene(html, styles=[css])
                self.assertEqual(result["counts"]["stages"], 1)
                self.assertEqual(result["ok"], expected, result)
                self.assertEqual(
                    result["signals"], [] if expected else ["missing_stage_touch_action"],
                )
        # Malformed sheets cannot be completed by braces in unrelated sheets.
        self.assertFalse(audit_simulation_hygiene(
            html, styles=["@layer interaction { " + rule, "}"],
        )["ok"])
        self.assertTrue(audit_simulation_hygiene(
            html, styles=["@media print {", rule],
        )["ok"])

    def test_stage_touch_action_requires_direct_declaration(self) -> None:
        html = '<div id="stage" data-sim-stage><svg role="img" aria-label="ok"></svg></div>'
        for body, expected in (
            ("@media print { touch-action: none; }", False),
            ("@supports (unknown: value) { touch-action: none; }", False),
            ("@container (width > 100px) { touch-action: none; }", False),
            ("@layer nested { touch-action: none; }", False),
            ("& .child { touch-action: none; }", False),
            ("@media print { @supports (display: grid) { touch-action: none; } }", False),
            ('content: "touch-action: none;";', False),
            ("--touch-action: none;", False),
            ("--nested: { touch-action: none; };", False),
            ("touch-action: auto; @media print { touch-action: none; }", False),
            ("touch-action: none; @media print { touch-action: auto; }", True),
            ("@media print { touch-action: auto; } touch-action: pan-y", True),
            ('content: "{;touch-action: auto;}"; touch-action: none !important;', True),
            ('background: url("data:a;{b}"); touch-action: none;', True),
            ("touch-action: /* intentional */ pan-x pan-y;", True),
        ):
            for wrapped in (False, True):
                with self.subTest(body=body, wrapped=wrapped):
                    css = "#stage { " + body + " }"
                    if wrapped:
                        css = "@layer interaction { " + css + " }"
                    result = audit_simulation_hygiene(html, styles=[css])
                    self.assertEqual(result["ok"], expected, result)
                    self.assertEqual(result["signals"], [] if expected else ["missing_stage_touch_action"])

    def test_stage_touch_action_respects_direct_declaration_priority(self) -> None:
        html = '<div id="stage" data-sim-stage><svg role="img" aria-label="ok"></svg></div>'
        for body, expected in (
            ("touch-action: none; touch-action: auto", False),
            ("touch-action: auto; touch-action: none", True),
            ("touch-action: none !important; touch-action: auto", True),
            ("touch-action: none; touch-action: auto !important", False),
            ("touch-action: auto !important; touch-action: pan-y", False),
            ("touch-action: auto !important; touch-action: pan-y !important", True),
            ("touch-action: none !important; touch-action: auto !important", False),
            ("touch-action: auto; @media print { touch-action: none; }", False),
        ):
            with self.subTest(body=body):
                result = audit_simulation_hygiene(html, styles=["#stage { " + body + " }"])
                self.assertEqual(result["counts"]["stages"], 1)
                self.assertEqual(result["ok"], expected, result)
                self.assertEqual(result["signals"], [] if expected else ["missing_stage_touch_action"])

    def test_stage_touch_action_requires_live_unconditional_style(self) -> None:
        stage = '<div id="stage" data-sim-stage><svg role="img" aria-label="ok"></svg></div>'
        rule = "#stage { touch-action: none; }"
        for sheet, expected in (
            (f"<style>{rule}</style>", True),
            (f'<style media="">{rule}</style>', True),
            (f'<style media=" ALL ">{rule}</style>', True),
            (f'<style media="print">{rule}</style>', False),
            (f'<style media="(min-width: 1000px)">{rule}</style>', False),
            (f"<template><style>{rule}</style></template>", False),
            (f'<template><style>{rule}</style></template><style>{rule}</style>', True),
        ):
            with self.subTest(sheet=sheet):
                result = audit_simulation_hygiene(sheet + stage)
                self.assertEqual(result["counts"]["stages"], 1)
                self.assertEqual(result["counts"]["stage_svgs"], 1)
                self.assertEqual(result["ok"], expected, result)
                self.assertEqual(result["signals"], [] if expected else ["missing_stage_touch_action"])

    def test_inert_template_is_not_live_simulation_evidence(self) -> None:
        template = (
            '<template><div data-sim-stage><svg role="img"></svg></div>'
            '<span id="label">Template only</span>'
            '<script>requestAnimationFrame(loop);</script></template>'
        )
        stage = (
            '<div data-sim-stage style="touch-action: none">'
            '<svg role="img" aria-labelledby="label"></svg></div>'
        )
        result = audit_simulation_hygiene(template + stage)
        self.assertEqual(result["counts"], {
            "stages": 1, "stage_svgs": 1, "raf_detected": False, "findings": 1,
        })
        self.assertEqual(result["signals"], ["missing_stage_svg_a11y"])
        result = audit_simulation_hygiene(template + '<span id="label">Live label</span>' + stage)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["counts"], {
            "stages": 1, "stage_svgs": 1, "raf_detected": False, "findings": 0,
        })

    def test_inert_svg_hollow_shapes_are_ignored(self) -> None:
        live = '<circle id="live-ring" data-ring stroke="black"></circle>'
        inert = '<circle id="inert-ring" data-ring stroke="black"></circle>'
        safe = '<circle id="safe-ring" data-ring stroke="black" fill="none"></circle>'
        nested_inert = f"<template><g><template>{inert}</template></g></template>"
        missing = [("missing_hollow_shape_fill_none", "<circle#live-ring>")]
        for children, expected in (
            (f"<template>{inert}</template>" + safe, []),
            (f"<template>{inert}</template>" + live + safe, missing),
            (live + f"<template>{inert}</template>" + safe, missing),
            (f"<g>{nested_inert}{live}</g>", missing),
        ):
            with self.subTest(children=children):
                html = f'<svg class="simulation-svg" role="img" aria-label="ok">{children}</svg>'
                result = audit_simulation_hygiene(html)
                self.assertEqual(result["counts"]["stage_svgs"], 1)
                self.assertEqual(result["counts"]["findings"], len(expected))
                self.assertEqual(result["ok"], not expected, result)
                self.assertEqual(
                    result["signals"], ["missing_hollow_shape_fill_none"] if expected else [],
                )
                self.assertEqual(
                    [(item["signal"], item["target"]) for item in result["findings"]], expected,
                )

    def test_conditional_live_style_remains_reduced_motion_hint(self) -> None:
        stage = (
            '<div id="stage" data-sim-stage style="touch-action: none">'
            '<svg role="img" aria-label="ok"></svg></div>'
        )
        script = (
            '<script>let id = requestAnimationFrame(loop);'
            ' window.addEventListener("pagehide", () => cancelAnimationFrame(id));</script>'
        )
        css = "@media (prefers-reduced-motion: reduce) { div { animation: none; } }"
        for attributes in (
            "",
            ' media="screen"',
            ' media="print"',
            ' media="(prefers-reduced-motion: reduce)"',
        ):
            sheet = f"<style{attributes}>{css}</style>"
            for content, expected in (
                (sheet, True),
                (f"<template>{sheet}</template>", False),
            ):
                with self.subTest(content=content):
                    result = audit_simulation_hygiene(stage + script + content)
                    self.assertTrue(result["counts"]["raf_detected"])
                    self.assertEqual(result["ok"], expected, result)
                    self.assertEqual(
                        result["signals"], [] if expected else ["missing_reduced_motion_guard"],
                    )

    def test_findings_follow_document_order(self) -> None:
        # Use non-alphabetical IDs so sorting by target is also detected.
        stages = [
            '<div id="z-stage" data-drag></div>',
            '<div id="a-stage" data-drag></div>',
            '<div id="m-stage" data-drag></div>',
        ]
        svgs = [
            '<svg id="z-svg" class="simulation-svg" role="img" aria-label="ok">'
            '<circle id="z-ring" data-ring stroke="black"></circle></svg>',
            '<svg id="a-svg" class="simulation-svg"></svg>',
        ]
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                stage_html = list(reversed(stages)) if reverse else stages
                svg_html = list(reversed(svgs)) if reverse else svgs
                result = audit_simulation_hygiene("".join(stage_html + svg_html))
                stage_ids = ["z-stage", "a-stage", "m-stage"]
                if reverse:
                    stage_ids.reverse()
                svg_findings = [
                    ("missing_hollow_shape_fill_none", "<circle#z-ring>"),
                    ("missing_stage_svg_a11y", "<svg#a-svg>"),
                ]
                if reverse:
                    svg_findings.reverse()
                expected = [
                    ("missing_stage_touch_action", f"<div#{stage_id}>")
                    for stage_id in stage_ids
                ] + svg_findings
                self.assertFalse(result["ok"], result)
                self.assertEqual(
                    [(item["signal"], item["target"]) for item in result["findings"]], expected,
                )

    def test_non_style_text_is_not_css_evidence(self) -> None:
        html = (
            '<div id="stage" data-sim-stage><svg role="img" aria-label="ok"></svg></div>'
            '<script>let id = requestAnimationFrame(loop);'
            ' window.addEventListener("pagehide", () => cancelAnimationFrame(id));</script>'
        )
        css = (
            "#stage { touch-action: none; }"
            " @media (prefers-reduced-motion: reduce) { div { animation: none; } }"
        )
        for tag in ("div", "p", "span", "pre"):
            with self.subTest(tag=tag):
                result = audit_simulation_hygiene(html + f"<{tag}>{css}</{tag}>")
                self.assertFalse(result["ok"], result)
                self.assertEqual(
                    result["signals"],
                    ["missing_reduced_motion_guard", "missing_stage_touch_action"],
                )
        result = audit_simulation_hygiene(html + f"<style>{css}</style>")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["signals"], [])

    def test_stage_touch_action_requires_exact_unconditional_media(self) -> None:
        stage = '<div id="stage" data-sim-stage><svg role="img" aria-label="ok"></svg></div>'
        rule = "#stage { touch-action: none; }"
        for media in (
            "screen",
            " SCREEN ",
            "all and (min-width: 1px)",
            "ALL AND (min-width: 1px)",
            "all, print",
            "allx",
        ):
            with self.subTest(media=media):
                result = audit_simulation_hygiene(f'<style media="{media}">{rule}</style>' + stage)
                self.assertFalse(result["ok"], result)
                self.assertEqual(result["signals"], ["missing_stage_touch_action"])
                # A separate unconditional sheet still applies.
                combined = audit_simulation_hygiene(
                    f'<style media="{media}">{rule}</style><style media="all">{rule}</style>' + stage
                )
                self.assertTrue(combined["ok"], combined)
                self.assertEqual(combined["signals"], [])

    def test_raf_reduced_motion_and_unmount_cancel(self) -> None:
        html = '<div data-sim-stage style="touch-action: none"><svg role="img" aria-label="ok"></svg></div>'
        res_both = audit_simulation_hygiene(html, scripts=["function loop(){ requestAnimationFrame(loop); }"])
        self.assertEqual(
            res_both["signals"],
            ["missing_raf_cancel_on_unmount", "missing_reduced_motion_guard"],
        )

        # Commented-out requestAnimationFrame must not trigger false positives.
        res_comment = audit_simulation_hygiene(
            html,
            scripts=["// requestAnimationFrame(loop)\n/* requestAnimationFrame(x) */"],
        )
        self.assertTrue(res_comment["ok"], res_comment)

        # CSS prefers-reduced-motion satisfies the reduced-motion guard.
        res_css_guard = audit_simulation_hygiene(
            html,
            styles=["@media (prefers-reduced-motion: reduce) { .magsafe-stage { animation: none; } }"],
            scripts=["let id = requestAnimationFrame(f); function cleanup(){ cancelAnimationFrame(id); }"],
        )
        self.assertTrue(res_css_guard["ok"], res_css_guard)

    def test_stage_svg_a11y_and_dangling_labelledby(self) -> None:
        no_role = '<div data-sim-stage style="touch-action: none"><svg aria-label="ok"></svg></div>'
        self.assertEqual(audit_simulation_hygiene(no_role)["signals"], ["missing_stage_svg_a11y"])

        no_name = '<div data-sim-stage style="touch-action: none"><svg role="img"></svg></div>'
        self.assertEqual(audit_simulation_hygiene(no_name)["signals"], ["missing_stage_svg_a11y"])

        dangling = '<div data-sim-stage style="touch-action: none"><svg role="img" aria-labelledby="missing"></svg></div>'
        self.assertEqual(audit_simulation_hygiene(dangling)["signals"], ["missing_stage_svg_a11y"])

    def test_stage_svg_name_requires_nonempty_reference_evidence(self) -> None:
        from blueprobe import names

        for labels, attrs, expected, observed_name in (
            ('<span id="label"></span>', 'aria-labelledby="label"', False, ""),
            ('<span id="label"> \t\n </span>', 'aria-labelledby="label"', False, ""),
            ('<span id="label">磁気 Ring</span>', 'aria-labelledby="label"', True, "磁気 Ring"),
            ('<span id="label"><b>MagSafe</b></span>', 'aria-labelledby="label"', True, "MagSafe"),
            ('<span id="label"><script type="application/json">"fake"</script></span>', 'aria-labelledby="label"', False, ""),
            ('<span id="label"><template>fake</template></span>', 'aria-labelledby="label"', False, ""),
            ('<img id="label" alt="Ring">', 'aria-labelledby="label"', True, "Ring"),
            ('<span id="label" aria-label="Ring"></span>', 'aria-labelledby="label"', True, "Ring"),
            ('<span id="label"></span><span id="b">Ring</span>', 'aria-labelledby="label b"', True, "Ring"),
            ('<span id="label"></span>', 'aria-labelledby="label" aria-label="Fallback"', True, "Fallback"),
            ('<span id="label"></span><span id="label">Ring</span>', 'aria-labelledby="label"', False, None),
            ('<span id="label">Ring</span><span id="label">Other</span>', 'aria-labelledby="label"', False, None),
            ('<span id="label" hidden>Ring</span>', 'aria-labelledby="label"', True, "Ring"),
            ('<span id="label" aria-label><b aria-label>Ring</b></span>', 'aria-labelledby="label"', True, "Ring"),
            ('<span id="a\u00a0b">Ring</span>', 'aria-labelledby="a\u00a0b"', True, "Ring"),
            ('<span id=" label ">Ring</span>', 'aria-labelledby="label"', False, None),
            ('<span id="label">Ring</span>', 'aria-labelledby="label missing"', False, None),
            ('<span id="label">Ring</span>', 'aria-labelledby="label label"', True, "Ring"),
        ):
            with self.subTest(labels=labels, attrs=attrs):
                html = (
                    labels + '<div data-sim-stage style="touch-action: none">'
                    f'<svg role="img" {attrs}></svg></div>'
                )
                result = audit_simulation_hygiene(html)
                self.assertEqual(result["ok"], expected, result)
                self.assertEqual(result["signals"], [] if expected else ["missing_stage_svg_a11y"])
                self.assertEqual(result["counts"]["stage_svgs"], 1)
                if observed_name is not None:
                    records = names.observe(html)["records"]
                    self.assertEqual(records[-1]["role"], "img")
                    self.assertEqual(records[-1]["name"], observed_name)

    def test_hollow_shape_requires_explicit_fill_none(self) -> None:
        html = """
        <div data-sim-stage style="touch-action: none">
          <svg role="img" aria-label="MagSafe">
            <circle class="magsafe-ring" cx="10" cy="10" r="8" stroke="#38bdf8"></circle>
            <path d="M 0 0 L 10 10" stroke="#f59e0b"></path>
          </svg>
        </div>
        """
        result = audit_simulation_hygiene(html)
        self.assertEqual(result["signals"], ["missing_hollow_shape_fill_none"])
        self.assertEqual(result["counts"]["findings"], 2)

    def test_hollow_shape_inline_paint_precedes_presentation_attributes(self) -> None:
        for stroke, fill, style, missing in (
            ("black", "none", "fill: red", True),
            ("black", "red", "fill: none", False),
            ("none", "red", "stroke: black", True),
            ("black", "red", "stroke: none", False),
            ("black", "none", "fill: red; fill: none !important; fill: red", False),
            ("black", "red", "fill: none; fill: red !important", True),
            ("black", "none", "", False),
            ("black", "red", "", True),
        ):
            with self.subTest(stroke=stroke, fill=fill, style=style):
                html = (
                    '<div data-sim-stage style="touch-action: none">'
                    '<svg role="img" aria-label="ok">'
                    f'<circle data-ring stroke="{stroke}" fill="{fill}" style="{style}"/>'
                    '</svg></div>'
                )
                result = audit_simulation_hygiene(html)
                self.assertEqual(result["counts"]["stage_svgs"], 1)
                self.assertEqual(result["ok"], not missing, result)
                self.assertEqual(
                    result["signals"],
                    ["missing_hollow_shape_fill_none"] if missing else [],
                )

    def test_math_boundary_enforced_only_on_portfolio_and_ui_layers(self) -> None:
        potential_js = "function compute_effective_potential(r, theta) { return -Math.exp(-r*r) * Math.cos(theta); }"
        integrator_js = "function rk4(y, dt) { return y + dt; }"
        euler_js = "vx += ax * dt;"
        for script in (potential_js, integrator_js, euler_js):
            for layer in ("portfolio", "ui"):
                with self.subTest(layer=layer, script=script):
                    res = audit_simulation_hygiene(CLEAN_HTML, scripts=[script], layer=layer)
                    self.assertEqual(res["signals"], ["simulation_math_boundary_violation"])
            self.assertTrue(audit_simulation_hygiene(CLEAN_HTML, scripts=[script], layer="provider")["ok"])
            self.assertTrue(audit_simulation_hygiene(CLEAN_HTML, scripts=[script], layer=None)["ok"])

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            audit_simulation_hygiene(123)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            audit_simulation_hygiene(CLEAN_HTML, scripts="not-a-sequence")
        with self.assertRaises(ValueError):
            audit_simulation_hygiene(CLEAN_HTML, styles=[1])  # type: ignore[list-item]
        with self.assertRaises(ValueError):
            audit_simulation_hygiene(CLEAN_HTML, layer="unknown")

    def test_cli_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ok_html = Path(tmp) / "ok.html"
            ok_js = Path(tmp) / "ok.js"
            bad_html = Path(tmp) / "bad.html"
            ok_html.write_text(CLEAN_HTML, encoding="utf-8")
            ok_js.write_text(CLEAN_SCRIPT, encoding="utf-8")
            bad_html.write_text('<div class="magsafe-stage"><svg></svg></div>', encoding="utf-8")

            buf = StringIO()
            with redirect_stdout(buf):
                rc_ok = main([str(ok_html), "--script", str(ok_js), "--layer", "ui"])
            self.assertEqual(rc_ok, 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

            buf_bad = StringIO()
            with redirect_stdout(buf_bad):
                rc_bad = main([str(bad_html), "--layer", "portfolio"])
            self.assertEqual(rc_bad, 1)
            self.assertFalse(json.loads(buf_bad.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
