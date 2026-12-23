"""Saved inspector marks: hooks, section svg, strong and data-aioc neighbourhood."""

import json

import blueprobe

HTML = """<main><section jsname="n1" jscontroller="Ctrl" jsaction="click:go">
<svg width="24" height="24" role="graphics-symbol"><path d="M12 2 L14 10 L22 12 L14 14 L12 22 L10 14 L2 12 L10 10 Z"/></svg>
<strong class="WJFise">Microsoft Azure</strong>
<div data-aioc="overview">AI による概要</div>
</section>
<svg width="24" height="24"><path d="M2 2 H22 V22 H2 Z"/></svg>
<strong>outside</strong></main>"""


def test_marks_keep_hooks_section_svg_strong_and_aioc_neighbourhood():
    report = blueprobe.marks.observe(HTML, url="https://example.test/search")
    assert report["schema"] == "blueprobe-marks/1" and report["url"] == "https://example.test/search"
    kinds = [row["kind"] for row in report["records"]]
    assert kinds == ["hook", "section_svg", "strong", "aioc", "strong"]
    hook, svg, strong, aioc, outer = report["records"]
    assert hook["hooks"] == {"jsname": "n1", "jscontroller": "Ctrl", "jsaction": "click:go"}
    assert svg["width"] == "24" and svg["height"] == "24" and svg["role"] == "graphics-symbol"
    assert svg["diamond_like"] and svg["paths"]
    assert strong["text"] == "Microsoft Azure" and strong["class_name"] == "WJFise" and strong["in_section"]
    assert aioc["attributes"] == {"data-aioc": "overview"} and aioc["text"] == "AI による概要"
    assert aioc["previous"]["tag"] == "strong" and aioc["previous"]["text"] == "Microsoft Azure"
    assert outer["text"] == "outside" and not outer["in_section"]
    assert report["counts"] == {"hook": 1, "section_svg": 1, "strong": 2, "aioc": 1}
    assert report["complete"]


def test_a_square_section_mark_is_not_recorded_as_diamond_like():
    html = '<section><svg width="24" height="24"><path d="M2 2 L22 2 L22 22 L2 22 Z"/></svg></section>'
    svg = blueprobe.marks.observe(html)["records"][0]
    assert svg["kind"] == "section_svg" and not svg["diamond_like"]


def test_marks_cli_matches_the_saved_html_observer(tmp_path, capsys):
    page = tmp_path / "page.html"
    page.write_text(HTML, encoding="utf-8")
    assert blueprobe.marks.main([str(page), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out) == blueprobe.marks.observe(HTML)
