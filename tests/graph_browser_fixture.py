"""Temporary graph browser fixture: both existing SVG and Markdown-fence paths."""
import json
from pathlib import Path
import sys

from btk import find_browser
from btklib.platform_adapter import evaluate_layout_checkpoint, layout_checkpoint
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
LABEL_SELECTOR = "#svg > svg > text:not(:first-of-type)"
PAPER = ":scope > rect:first-of-type"

# Align this consumer's declared dimensions with PSWB's default 8px grid.
# Actual browser measurements and data coordinates are not rounded.
GRID = 8
BODY_MARGIN = GRID
COLUMN_GAP = 2 * GRID
PANEL_MIN_WIDTH = 48 * GRID
RENDER_HEIGHT = 64 * GRID
LABEL_SIZE = 2 * GRID
TITLE_SIZE = 3 * GRID


def fixture(dark, render_width):
    spec = graph_figure(**args, margin=dict(l=128, r=48, t=96, b=80))
    # Use the canonical renderer's layout width, rather than shrinking a desktop
    # image to fit a narrow panel. Text retains its native CSS pixel size.
    assert render_width > 0 and render_width % GRID == 0
    spec["layout"].update(width=render_width, height=RENDER_HEIGHT)
    spec["layout"]["font"]["size"] = LABEL_SIZE
    spec["layout"]["title"]["font"] = dict(size=TITLE_SIZE)
    # A uniform opaque canvas makes one declared background valid even when
    # text crosses the axis boundary into the configured margin.
    background = "#101820" if dark else "#ffffff"
    spec["layout"].update(paper_bgcolor=background, plot_bgcolor=background)
    if dark:
        spec["layout"]["font"]["color"] = "#f6f8fa"
    svg = figure_svg(spec).decode("utf-8")
    # The fence is an unchanged light-mode image; only inline SVG is theme-tested.
    return """<!doctype html><html lang="ja"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <style>""" + f"body{{margin:{BODY_MARGIN}px;font-family:sans-serif}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,{PANEL_MIN_WIDTH}px),1fr));gap:{COLUMN_GAP}px}}" + """section{min-width:0}svg,img{width:100%;height:auto;display:block}svg{overflow:hidden}</style>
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
    # A native SVG size is a declared policy; observe its CSS box separately.
    assert int(svg.get_attribute("width")) == report["render_width"]
    assert int(svg.get_attribute("height")) == RENDER_HEIGHT
    report["svg_layout"] = layout_checkpoint(page, ["#svg > svg"], duration_ms=100, targets=[])
    assert report["svg_layout"]["complete"] and not report["svg_layout"]["unmatched"], report
    box = report["svg_layout"]["boxes"][0]
    assert abs(box["width"] - report["render_width"]) <= 0.01, box
    assert abs(box["height"] - RENDER_HEIGHT) <= 0.01, box
    title = page.locator(TITLE_SELECTOR)
    labels = page.locator(LABEL_SELECTOR)
    assert title.text_content() == TITLE
    observed_labels = labels.all_text_contents()
    assert observed_labels == LABELS, (observed_labels, LABELS)

    def paint(locator, background):
        return observe_svg_text(locator, background_selector=background, background_kind="svg_rect",
                                minimum_css_px=LABEL_SIZE, minimum_contrast=4.5)

    report["title"] = paint(title, PAPER)
    report["labels"] = paint(labels, PAPER)
    item = report["title"]["items"][0]
    assert item["label"] == TITLE
    # Native viewport-sized rendering must preserve title and label thresholds.
    assert report["title"]["status"] == "pass", report
    assert abs(item["font_css_px"] - TITLE_SIZE) <= 0.01, item
    assert report["labels"]["count"] == len(LABELS)
    assert all(abs(row["font_css_px"] - LABEL_SIZE) <= 0.01
               for row in report["labels"]["items"]), report
    assert report["labels"]["status"] == "pass", report
    assert all(row["status"] == "pass" for row in report["labels"]["items"]), report
    # Reuse the same receipt; a new threshold does not read the browser again.
    report["title_stricter"] = evaluate_svg_text(item, minimum_css_px=100, minimum_contrast=4.5)
    assert report["title_stricter"]["status"] == "fail"
    assert report["title_stricter"]["label"] == item["label"]

    selectors = [TITLE_SELECTOR] + [f"{LABEL_SELECTOR}:nth-of-type({n + 1})"
                                    for n in range(1, len(LABELS) + 1)]
    report["layout"] = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
    assert report["layout"]["complete"] and not report["layout"]["unmatched"], report
    assert len(report["layout"]["boxes"]) == len(selectors)
    # Reuse one geometry receipt for strict and overlap-permissive policies.
    # These are bounding boxes, not glyph-level occlusion certification.
    before_policy = json.dumps(report["layout"], sort_keys=True)
    report["layout_strict"] = evaluate_layout_checkpoint(report["layout"])
    report["layout_permissive"] = evaluate_layout_checkpoint(report["layout"], allow_overlap=True)
    assert json.dumps(report["layout"], sort_keys=True) == before_policy
    assert report["layout_permissive"]["ok"], report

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
        assert not evaluate_layout_checkpoint(fault, allow_overlap=True)["ok"], fault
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
        observed = json.dumps(fault, sort_keys=True)
        assert not evaluate_layout_checkpoint(fault)["ok"], fault
        assert evaluate_layout_checkpoint(fault, allow_overlap=True)["ok"], fault
        assert json.dumps(fault, sort_keys=True) == observed
    finally:
        third.evaluate(set_xy, previous)
    assert svg.evaluate("e => e.outerHTML") == original
    report["restored"] = True
    # Paint and geometry are separate: strict qualification is never
    # inferred from the overlap-permissive policy.
    report["readability_qualified"] = (report["title"]["status"] == report["labels"]["status"] == "pass"
                                      and report["layout_strict"]["ok"])
    report["readability_qualified_allow_overlap"] = (
        report["title"]["status"] == report["labels"]["status"] == "pass"
        and report["layout_permissive"]["ok"])


def capture(directory):
    with sync_playwright() as pw:
        found = find_browser("chromium", pw.chromium.executable_path)
        assert found["source"] != "missing", found
        browser = pw.chromium.launch(timeout=20000, **({"executable_path": found["path"]} if found["path"] else {}))
        try:
            for dark in (False, True):
                suffix = "-dark" if dark else ""
                for profile, width, height in (("desktop", 1280, 720), ("mobile", 320, 848)):
                    name = profile + suffix
                    columns = 1 if profile == "mobile" else 2
                    render_width = (width - 2 * BODY_MARGIN - (columns - 1) * COLUMN_GAP) // columns
                    assert all(n > 0 and n % GRID == 0 for n in (width, height, render_width, RENDER_HEIGHT))
                    html = directory / (f"fixture{suffix}.html" if profile == "desktop"
                                        else f"fixture-mobile{suffix}.html")
                    html.write_text(fixture(dark, render_width), encoding="utf-8")
                    page = browser.new_page(viewport={"width": width, "height": height},
                                            color_scheme="dark" if dark else "light")
                    page.set_default_timeout(10000)
                    report = {"width": width, "height": height, "render_width": render_width,
                              "design_grid": GRID, "render_height": RENDER_HEIGHT,
                              "label_size": LABEL_SIZE, "title_size": TITLE_SIZE,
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
