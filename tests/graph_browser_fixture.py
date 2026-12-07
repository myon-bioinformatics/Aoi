"""Temporary graph browser fixture: both existing SVG and Markdown-fence paths."""
import json
from pathlib import Path
import sys

from btk import find_browser
from btklib.platform_adapter import layout_checkpoint
from btklib.svg_text import evaluate_svg_text, observe_svg_text
from playwright.sync_api import sync_playwright
from dragowing import figure_markdown, figure_fence_html, figure_svg, graph_figure

args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["a", "b"], ["b", "a"],
            ["a", "a"], ["a", "a"], ["b", "c"]], positions={"a": [0, 0], "b": [3, 0], "c": [3, 2]},
            node_labels={"a": "申請状態ABC123長い日本語ラベル", "b": "審査", "c": "根拠"}, directed=True,
            edge_labels=["requires", "notifies", "refutes", "retry", "audit", "next"], title="申請状態ABC")
body = "\n".join(figure_markdown("graph", **args).splitlines()[1:-1])
fenced = figure_fence_html(body)

TITLE = args["title"]
LABELS = list(args["node_labels"].values()) + args["edge_labels"]
TITLE_SELECTOR = "#svg > svg > text:first-of-type"
LABEL_SELECTOR = "#svg > svg > g[clip-path] > text"
PAPER = ":scope > rect:first-of-type"
PLOT = ":scope > rect:nth-of-type(2)"


def fixture(dark, render_width):
    spec = graph_figure(**args)
    # Use the canonical renderer's layout width, rather than shrinking a desktop
    # image to fit a narrow panel. Text retains its native CSS pixel size.
    spec["layout"]["width"] = render_width
    if dark:
        spec["layout"].update(paper_bgcolor="#101820", plot_bgcolor="#182530")
        spec["layout"]["font"]["color"] = "#f6f8fa"
    svg = figure_svg(spec).decode("utf-8")
    # The fence is an unchanged light-mode image; only inline SVG is theme-tested.
    return """<!doctype html><html lang="ja"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <style>body{margin:8px;font-family:sans-serif}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:8px}section{min-width:0}svg,img{width:100%;height:auto;display:block}svg{overflow:hidden}</style>
    <body><main><section id="svg">""" + svg + """</section><section id="fence">""" + fenced + """</section></main>
    <script>
    window.addEventListener('load', () => {
      const paths = [...document.querySelectorAll('#svg path[stroke="#7794a0"]')];
      const labels = [...document.querySelectorAll('#svg text')].map(e => e.textContent);
      const img = document.querySelector('#fence img');
      const ok = paths.length === 12 && new Set(paths.map(p => p.getAttribute('d'))).size === 12
        && ['申請状態ABC123長い日本語ラベル','審査','根拠','requires','notifies','refutes','retry','audit','next'].every(l => labels.includes(l))
        && img && img.complete && img.naturalWidth > 0
        && document.documentElement.scrollWidth <= innerWidth;
      document.body.dataset.graphResult = ok ? 'pass' : 'fail';
    });
    </script></body></html>"""



def observe(page, report):
    svg = page.locator("#svg > svg")
    original = svg.evaluate("e => e.outerHTML")
    title = page.locator(TITLE_SELECTOR)
    labels = page.locator(LABEL_SELECTOR)
    assert title.text_content() == TITLE
    assert labels.all_text_contents() == LABELS

    def paint(locator, background):
        return observe_svg_text(locator, background_selector=background, background_kind="svg_rect",
                                minimum_css_px=12, minimum_contrast=4.5)

    report["title"] = paint(title, PAPER)
    report["labels"] = paint(labels, PLOT)
    item = report["title"]["items"][0]
    assert item["label"] == TITLE
    # Native viewport-sized rendering must preserve the title threshold.
    # Clipped graph labels remain separately unqualified below.
    assert report["title"]["status"] == "pass", report
    assert item["font_css_px"] >= 12, item
    assert report["labels"]["count"] == len(LABELS)
    assert all("complex_compositing" in row["unsupported"] and row["status"] != "pass"
               for row in report["labels"]["items"]), report
    # Reuse the same receipt; a new threshold does not read the browser again.
    report["title_stricter"] = evaluate_svg_text(item, minimum_css_px=100, minimum_contrast=4.5)
    assert report["title_stricter"]["status"] == "fail"
    assert report["title_stricter"]["label"] == item["label"]

    selectors = [TITLE_SELECTOR] + [f"{LABEL_SELECTOR}:nth-of-type({n})"
                                    for n in range(1, len(LABELS) + 1)]
    report["layout"] = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
    assert report["layout"]["complete"] and not report["layout"]["unmatched"], report
    assert len(report["layout"]["boxes"]) == len(selectors)
    # This is geometry evidence, not arbitrary SVG clip-path or glyph occlusion certification.

    report["faults"] = {}
    # Reproduce the original whole-image scaling failure without editing text,
    # coordinates or the canonical rendering. Restore the exact DOM afterward.
    previous_style = svg.get_attribute("style")
    svg.evaluate("e => e.style.width = '50%'")
    try:
        scaled = paint(title, PAPER)
        report["faults"]["whole_svg_shrink"] = scaled
        assert scaled["status"] == "fail" and "font_css_px" in scaled["items"][0]["failed"], scaled
        assert scaled["items"][0]["label"] == item["label"]
    finally:
        svg.evaluate("(e, s) => s === null ? e.removeAttribute('style') : e.setAttribute('style', s)",
                     previous_style)
    assert svg.evaluate("e => e.outerHTML") == original
    for attr, value, reason in (("font-size", "1", "font_css_px"),
                                ("fill", item["background"], "contrast_ratio")):
        previous = title.get_attribute(attr)
        title.evaluate("(e, a) => e.setAttribute(a[0], a[1])", [attr, value])
        try:
            fault = paint(title, PAPER)
            report["faults"][attr] = fault
            assert fault["status"] == "fail" and reason in fault["items"][0]["failed"], fault
        finally:
            title.evaluate("(e, a) => e.setAttribute(a[0], a[1])", [attr, previous])
        assert svg.evaluate("e => e.outerHTML") == original

    previous = title.get_attribute("x")
    title.evaluate("e => e.setAttribute('x', '-1000')")
    try:
        fault = layout_checkpoint(page, [TITLE_SELECTOR], duration_ms=100, targets=[])
        report["faults"]["outside"] = fault
        assert fault["complete"] and not fault["ok"], fault
        assert {"outside:" + TITLE_SELECTOR, "clipped:" + TITLE_SELECTOR} <= set(fault["failed"]), fault
    finally:
        title.evaluate("(e, x) => e.setAttribute('x', x)", previous)
    assert svg.evaluate("e => e.outerHTML") == original

    # Two actual node labels, moved to the same coordinates without changing their text.
    first, third = labels.nth(0), labels.nth(2)
    pair = [selectors[1], selectors[3]]
    before = layout_checkpoint(page, pair, duration_ms=100, targets=[])
    assert before["complete"] and not before["overlaps"], before
    report["separate_nodes"] = before
    previous = [third.get_attribute(a) for a in ("x", "y")]
    coords = [first.get_attribute(a) for a in ("x", "y")]
    set_xy = "(e, a) => {e.setAttribute('x', a[0]); e.setAttribute('y', a[1]);}"
    third.evaluate(set_xy, coords)
    try:
        fault = layout_checkpoint(page, pair, duration_ms=100, targets=[])
        report["faults"]["overlap"] = fault
        assert fault["complete"] and fault["overlaps"] and not fault["ok"], fault
    finally:
        third.evaluate(set_xy, previous)
    assert svg.evaluate("e => e.outerHTML") == original
    report["restored"] = True
    # A clipped/undersized baseline is a real limitation, not a pass.
    report["readability_qualified"] = (report["title"]["status"] == report["labels"]["status"] == "pass"
                                      and report["layout"]["ok"])


def capture(directory):
    with sync_playwright() as pw:
        found = find_browser("chromium", pw.chromium.executable_path)
        assert found["source"] != "missing", found
        browser = pw.chromium.launch(timeout=20000, **({"executable_path": found["path"]} if found["path"] else {}))
        try:
            for dark in (False, True):
                suffix = "-dark" if dark else ""
                for profile, width, height in (("desktop", 1280, 720), ("mobile", 320, 844)):
                    name = profile + suffix
                    # Existing grid has an 8px body margin and 8px column gap.
                    # At 320px there is one 304px panel; at 1280px two 628px panels.
                    render_width = width - 16 if profile == "mobile" else (width - 16 - 8) // 2
                    html = directory / (f"fixture{suffix}.html" if profile == "desktop"
                                        else f"fixture-mobile{suffix}.html")
                    html.write_text(fixture(dark, render_width), encoding="utf-8")
                    page = browser.new_page(viewport={"width": width, "height": height},
                                            color_scheme="dark" if dark else "light")
                    page.set_default_timeout(10000)
                    report = {"width": width, "height": height, "render_width": render_width,
                              "dark": dark, "browser": browser.version,
                              "browser_source": found["source"]}
                    try:
                        page.goto(html.resolve().as_uri(), wait_until="load")
                        assert page.locator("body").get_attribute("data-graph-result") == "pass"
                        (directory / f"{name}.html").write_text(page.content(), encoding="utf-8")
                        page.screenshot(path=str(directory / f"graph-{name}.png"))
                        observe(page, report)
                    finally:
                        (directory / f"{name}-observations.json").write_text(
                            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                        page.close()
        finally:
            browser.close()


if __name__ == "__main__":
    capture(Path(sys.argv[1]))
