"""Temporary graph browser fixture: both existing SVG and Markdown-fence paths."""
from itertools import product
import json
from math import isfinite
import re
from pathlib import Path
import sys
from unittest import TestCase

from btk import find_browser
from btklib.element_overlay import render_svg_overlay
from btklib.platform_adapter import evaluate_layout_checkpoint, horizontal_scroll_checkpoint, layout_checkpoint, temporary_style
from btklib.svg_text import evaluate_svg_text, observe_svg_text
from playwright.sync_api import sync_playwright
from dragowing import (figure_markdown, figure_fence_html, figure_fence_spec, figure_spacing_options, figure_svg, figure_themed_svg, graph_figure, multi_series_figure, series_figure,
                       svg_data_uri, _ink)

args = dict(nodes=["a", "b", "c"], edges=[["a", "b"], ["a", "b"], ["b", "a"],
            ["a", "a"], ["a", "a"], ["b", "c"]], positions={"a": [0, 0], "b": [3, 0], "c": [3, 2]},
            node_labels={"a": "申請状態ABC123長い日本語ラベル", "b": "審査", "c": "根拠"}, directed=True,
            edge_labels=["requires", "notifies", "refutes", "retry", "audit", "next"], title="申請状態ABC")
body = "\n".join(figure_markdown("graph", **args).splitlines()[1:-1])
fenced = figure_fence_html(body)

TITLE = args["title"]
EDGE = graph_figure(**args)["data"][0]["line"]["color"]   # 🖍️ 3 px labelled lines: opaque, pale (edge_outline auto)
LABELS = list(args["node_labels"].values()) + args["edge_labels"]
TITLE_SELECTOR = "#svg svg > text:first-of-type"
LABEL_SELECTOR = "#svg svg > text:not(:first-of-type):not([stroke])"
PAPER = ":scope > rect:first-of-type"

# Align this consumer's declared dimensions with PSWB's default 8px grid.
# Actual browser measurements and data coordinates are not rounded.
GRID = 8
BODY_MARGIN = GRID
COLUMN_GAP = 2 * GRID
PANEL_MIN_WIDTH = 48 * GRID
MIN_RENDER_WIDTH = 78 * GRID
RENDER_HEIGHT = 64 * GRID
LABEL_SIZE = 2 * GRID
TITLE_SIZE = 3 * GRID
MARGIN = dict(l=128, r=48, t=96, b=80)


def graph_svg(dark, render_width, margin, *, clipped=False):
    spec = graph_figure(**args, margin=margin, width=render_width, height=RENDER_HEIGHT, font_size=LABEL_SIZE)
    # Use the canonical renderer's layout width, rather than shrinking a desktop
    # image to fit a narrow panel. Text retains its native CSS pixel size.
    assert render_width > 0 and render_width % GRID == 0
    spec["layout"]["title"]["font"] = dict(size=TITLE_SIZE)
    # A uniform opaque canvas makes one declared background valid even when
    # text crosses the axis boundary into the configured margin.
    background = "#101820" if dark else "#ffffff"
    spec["layout"].update(paper_bgcolor=background, plot_bgcolor=background)
    if dark:
        spec = _ink(spec, "#f6f8fa")
    if clipped:
        for trace in spec["data"]:
            if trace.get("cliponaxis") is False:
                trace["cliponaxis"] = True
    return figure_svg(spec)


def fixture(dark, render_width):
    from pswlib import parts as partslib, shared as sharedlib, sources as sourceslib, theme as themelib

    svg = graph_svg(dark, render_width, MARGIN).decode("utf-8")
    graph = partslib.scroll_html(svg, label="グラフ", kind="table", id="graph-scroll")
    return """<!doctype html><html lang="ja"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <style>""" + themelib.core_css("modern" if dark else "github-like") + sourceslib.css_source("scroll.css") + f"body{{margin:{BODY_MARGIN}px;font-family:sans-serif}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,{PANEL_MIN_WIDTH}px),1fr));gap:{COLUMN_GAP}px}}#svg svg{{width:{render_width}px;max-width:none}}" + """section{min-width:0}svg,img{height:auto;display:block}#fence svg{width:100%}svg{overflow:hidden}#graph-scroll{max-height:none;overflow-y:hidden;scrollbar-gutter:auto}</style>
    <body><main><section id="svg">""" + graph + """</section><section id="fence">""" + fenced + """</section></main>
    <script>
    window.addEventListener('load', () => {
      const paths = [...document.querySelectorAll('#svg path[stroke=""" + json.dumps(EDGE) + """]')];
      const labels = [...document.querySelectorAll('#svg text')].map(e => e.textContent);
      // The canonical PSWB focus handler reveals complete SVG client bounds.
      document.querySelectorAll('#svg text').forEach(e => e.setAttribute('tabindex', '0'));
      const fenced = document.querySelector('#fence svg[role=img]');
      const ok = paths.length === 12 && new Set(paths.map(p => p.getAttribute('d'))).size === 12
        && ['申請状態ABC123長い日本語ラベル','審査','根拠','requires','notifies','refutes','retry','audit','next'].every(l => labels.includes(l))
        && fenced && fenced.getBoundingClientRect().width > 0
        && document.documentElement.scrollWidth <= innerWidth;
      document.body.dataset.graphResult = ok ? 'pass' : 'fail';
    });
    </script>""" + sharedlib.module_script(sourceslib.js_source("scroll.js")) + "</body></html>"



def observe(page, report):
    svg = page.locator("#svg svg")
    original = svg.evaluate("e => e.outerHTML")
    # A native SVG size is a declared policy; observe its CSS box separately.
    assert int(svg.get_attribute("width")) == report["render_width"]
    assert int(svg.get_attribute("height")) == RENDER_HEIGHT
    report["svg_layout"] = layout_checkpoint(page, ["#svg svg"], duration_ms=100, targets=[])
    assert report["svg_layout"]["complete"] and not report["svg_layout"]["unmatched"], report
    box = report["svg_layout"]["boxes"][0]
    assert abs(box["width"] - report["render_width"]) <= 0.01, box
    assert abs(box["height"] - RENDER_HEIGHT) <= 0.01, box
    title = page.locator(TITLE_SELECTOR)
    labels = page.locator(LABEL_SELECTOR)

    def paint(locator, background):
        return observe_svg_text(locator, background_selector=background, background_kind="svg_rect",
                                minimum_css_px=LABEL_SIZE, minimum_contrast=4.5)

    report["title"] = paint(title, PAPER)
    report["labels"] = paint(labels, PAPER)
    assert report["title"]["count"] == 1, report["title"]
    item = report["title"]["items"][0]
    assert item["label"] == TITLE
    # Native viewport-sized rendering must preserve title and label thresholds.
    assert report["title"]["status"] == "pass", report
    assert abs(item["font_css_px"] - TITLE_SIZE) <= 0.01, item
    assert report["labels"]["count"] == len(LABELS)
    observed_labels = [row["label"] for row in report["labels"]["items"]]
    assert observed_labels == LABELS, (observed_labels, LABELS)
    assert all(abs(row["font_css_px"] - LABEL_SIZE) <= 0.01
               for row in report["labels"]["items"]), report
    assert report["labels"]["status"] == "pass", report
    assert all(row["status"] == "pass" for row in report["labels"]["items"]), report
    # Reuse the same receipt; a new threshold does not read the browser again.
    report["title_stricter"] = evaluate_svg_text(item, minimum_css_px=100, minimum_contrast=4.5)
    assert report["title_stricter"]["status"] == "fail"
    assert report["title_stricter"]["label"] == item["label"]

    selectors = [TITLE_SELECTOR] + [f"{LABEL_SELECTOR}:nth-child({n + 1} of text:not([stroke]))"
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
    # A native-size graph may extend beyond the viewport only inside PSWB's
    # local scroller. Preserve the raw verdict; waive no overlap or clipping.
    report["local_scroll"] = check_local_scroll(page, selectors, report["layout"])
    assert report["local_scroll"]["ok"], report
    if report["width"] == 320:
        assert report["local_scroll"]["missing_same_frame_rejected"] == [False, True], report
    # Change only a detached endpoint of a real receipt. The old first-box-only
    # containment check could not see this; no second browser read is needed.
    witness = report["local_scroll"]["reached"][0]
    checkpoint = witness["layout"]
    original_receipt = json.dumps(checkpoint, sort_keys=True)
    viewport = {"x": 0, "y": 0, **page.viewport_size}
    clip = witness["clip"]
    moved = dict(checkpoint, final_boxes=[dict(checkpoint["final_boxes"][0],
                                                x=clip["x"] + clip["width"])])
    assert not evaluate_layout_checkpoint(moved, within={"scroller": clip, "viewport": viewport})["ok"], moved
    assert json.dumps(checkpoint, sort_keys=True) == original_receipt

    # A complete, otherwise passing witness must not certify a malformed
    # endpoint. Reuse the measured single-label receipt, with no new browser
    # sampling, and let the canonical BTK evaluator reject the invalid geometry.
    assert evaluate_layout_checkpoint(checkpoint)["ok"]
    report["invalid_endpoint_receipts"] = []
    for endpoint in ("boxes", "final_boxes"):
        for field, value in (("width", 0), ("height", -1), ("x", float("nan")), ("y", float("inf"))):
            invalid = dict(checkpoint, **{endpoint: [dict(checkpoint[endpoint][0], **{field: value})]})
            for allow_overlap in (False, True):
                try:
                    evaluate_layout_checkpoint(invalid, allow_overlap=allow_overlap)
                except ValueError as exc:
                    assert "finite coordinates and positive dimensions" in str(exc), exc
                    report["invalid_endpoint_receipts"].append({
                        "endpoint": endpoint, "field": field, "value": str(value),
                        "allow_overlap": allow_overlap, "status": "rejected"})
                else:
                    raise AssertionError(("accepted invalid geometry", endpoint, field, allow_overlap))
    assert json.dumps(checkpoint, sort_keys=True) == original_receipt

    report["faults"] = {}
    # Declare paint faults once; the canonical BTK context restores the same
    # node even when a fault changes its selector. Each case has one receipt.
    shrink_target = page.locator('#svg svg:not([style*="width: 50%"])')
    for name, target, properties, reason in (
        ("whole_svg_shrink", shrink_target, {"width": "50%"}, "font_css_px"),
        ("font-size", title, {"font-size": "1px"}, "font_css_px"),
        ("fill", title, {"fill": item["background"]}, "contrast_ratio"),
    ):
        with temporary_style(target, properties):
            if name == "whole_svg_shrink":
                assert shrink_target.count() == 0
            fault = paint(title, PAPER)
            report["faults"][name] = fault
            assert fault["status"] == "fail" and reason in fault["items"][0]["failed"], fault
            assert fault["items"][0]["label"] == item["label"], fault
        assert svg.evaluate("e => e.outerHTML") == original

    # Blank labels still have advance; require the canonical content witness.
    previous_html = title.evaluate("e => e.innerHTML")
    for name, value in (
        ("blank_label", "\u00a0\u3000\u00a0"),
        ("zero_width_space_label", "\u00a0\u200b\u3000\u00a0"),
        ("word_joiner_label", "\u00a0\u2060\u3000\u00a0"),
    ):
        try:
            title.evaluate("(e, value) => e.textContent = value", value)
            fault = paint(title, PAPER)
            report["faults"][name] = fault
            assert fault["items"][0]["advance"] > 0, fault
            assert fault["status"] == "fail" and "blank_label" in fault["items"][0]["failed"], fault
        finally:
            title.evaluate("(e, html) => e.innerHTML = html", previous_html)
        assert svg.evaluate("e => e.outerHTML") == original
        assert paint(title, PAPER)["status"] == "pass"

    previous = title.get_attribute("x")
    title.evaluate("e => e.setAttribute('x', '-1000')")
    try:
        fault = layout_checkpoint(page, [TITLE_SELECTOR], duration_ms=100, targets=[])
        report["faults"]["outside"] = fault
        assert fault["complete"] and not fault["ok"], fault
        assert {"outside:" + TITLE_SELECTOR, "clipped:" + TITLE_SELECTOR} <= set(fault["failed"]), fault
        allowed = evaluate_layout_checkpoint(fault, allow_overlap=True)
        assert not allowed["ok"], fault
        # The actual local-scroll observation cannot waive clipping or a label
        # that escapes the SVG. Use the canonical policy rather than a Boolean waiver.
        scroll = horizontal_scroll_checkpoint(page.locator("#graph-scroll"), selectors=[TITLE_SELECTOR])
        report["faults"]["outside_local_scroll"] = evaluate_layout_checkpoint(
            fault, allow_overlap=True, within={"svg": svg.bounding_box()}, local_scroll=scroll)
        assert not report["faults"]["outside_local_scroll"]["ok"], fault
    finally:
        title.evaluate("(e, x) => e.setAttribute('x', x)", previous)
    assert svg.evaluate("e => e.outerHTML") == original

    # A separate hidden vertical child must not be waived by horizontal
    # reachability, even if every declared graph label remains reachable.
    scroller = page.locator("#graph-scroll")
    before_scroll = scroller.evaluate("e => [e.outerHTML, e.getAttribute(\"style\"), e.scrollLeft, e.scrollTop]")
    baseline_scroll = horizontal_scroll_checkpoint(scroller, selectors=selectors)
    assert baseline_scroll["ok"], baseline_scroll
    try:
        with temporary_style(scroller, {"position": "relative", "overflow-y": "hidden"}):
            scroller.evaluate("""e => {
                const marker = document.createElement("i");
                marker.setAttribute("data-vertical-clipping-probe", "");
                marker.style.cssText = "position:absolute;left:0;width:1px;height:20px;top:" +
                    (e.clientHeight + 32) + "px";
                e.append(marker);
            }""")
            # One layout and one scroll receipt for both policies on the mutated DOM.
            layout = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
            access = horizontal_scroll_checkpoint(scroller, selectors=selectors)
            assert layout["complete"] and not layout["unmatched"], layout
            assert access["failed"] == ["vertical_clipping"] and not access["ok"], access
            assert access["vertical_extent"] > access["height"], access
            assert access["extent"] == baseline_scroll["extent"], access
            assert access["height"] == baseline_scroll["height"], access
            assert [row["selector"] for row in access["targets"]] == selectors, access
            assert access["restored"] and all(row["failed"] == [] for row in access["targets"]), access
            within = {"svg": svg.bounding_box()}
            verdicts = [evaluate_layout_checkpoint(layout, within=within, local_scroll=access,
                                                  allow_overlap=policy) for policy in (False, True)]
            assert all(not verdict["ok"] and "local_scroll_unverified" in verdict["failed"]
                       for verdict in verdicts), verdicts
            report["faults"]["vertical_clipping"] = {"layout": layout, "scroll": access,
                                                      "policies": verdicts}
    finally:
        scroller.evaluate("""(e, state) => {
            e.querySelector("[data-vertical-clipping-probe]")?.remove();
            e.scrollTo({left:state[2],top:state[3],behavior:"instant"});
        }""", before_scroll)
    assert scroller.evaluate("e => [e.outerHTML, e.getAttribute(\"style\"), e.scrollLeft, e.scrollTop]") == before_scroll
    assert svg.evaluate("e => e.outerHTML") == original

    # Collapse only the client height of the real graph wrapper. A visible
    # border and usable horizontal extent do not establish a usable scrollport.
    baseline_port = horizontal_scroll_checkpoint(scroller)
    assert baseline_port["ok"] and baseline_port["height"] > 0, baseline_port
    try:
        with temporary_style(scroller, {
            "box-sizing": "border-box", "height": "0px", "min-height": "0px",
            "padding": "0px", "border": "1px solid", "overflow": "auto",
        }, priority="important"):
            port = horizontal_scroll_checkpoint(scroller)
            assert port["visible"] and port["restored"], port
            assert port["height"] == 0 and port["width"] > 0, port
            assert port["extent"] >= port["width"] and port["overflow_y"] == "auto", port
            assert "vertical_clipping" not in port["failed"], port
            assert not port["ok"] and "empty_scrollport" in port["failed"], port
            assert svg.evaluate("e => e.outerHTML") == original
            report["faults"]["empty_scrollport"] = port
    finally:
        scroller.evaluate("""(e, state) => {
            e.scrollTo({left:state[2],top:state[3],behavior:"instant"});
        }""", before_scroll)
    assert scroller.evaluate("e => [e.outerHTML, e.getAttribute(\"style\"), e.scrollLeft, e.scrollTop]") == before_scroll
    assert horizontal_scroll_checkpoint(scroller) == baseline_port

    # Two actual node labels, moved to the same coordinates without changing their text.
    first, third = labels.nth(0), labels.nth(2)
    pair = [selectors[1], selectors[3]]
    # A 16px long label may start partly off-screen on mobile. Bring it into the
    # local viewport first so the injected fault isolates overlap, not clipping/outside.
    first.focus()
    page.wait_for_function("""selector => {const r = document.querySelector(selector).getBoundingClientRect();
        return r.left >= -.5 && r.right <= innerWidth + .5}""", arg=pair[0])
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
        strict = evaluate_layout_checkpoint(fault)
        allowed = evaluate_layout_checkpoint(fault, allow_overlap=True)
        assert not strict["ok"] and allowed["ok"], fault
        # Reorder the measured event boxes, not the declared selectors or intersection.
        event = next(e for e in fault["events"] if e["reason"].startswith("overlap:"))
        reordered = {**fault, "events": [
            {**e, "boxes": list(reversed(e["boxes"]))} if e is event else e
            for e in fault["events"]]}
        for policy in (True, [tuple(pair)]):
            assert evaluate_layout_checkpoint(fault, allow_overlap=policy)["ok"], fault
            with TestCase().assertRaisesRegex(ValueError, "complete finite positive boxes in every event"):
                evaluate_layout_checkpoint(reordered, allow_overlap=policy)
        report["faults"]["same_frame_order"] = {"rejected": True, "policies": [True, [pair]]}
        # Native aggregate and event evidence must remain paired, even when empty.
        # Remove only one view of a declared field from the same observed receipt.
        for field in ("occlusions", "shifts", "unmatched"):
            assert field in fault and field in event, fault
            without_global = {k: v for k, v in fault.items() if k != field}
            without_event = {**fault, "events": [
                {k: v for k, v in e.items() if k != field} if e is event else e
                for e in fault["events"]]}
            for policy in (False, True, [tuple(pair)]):
                for altered in (without_global, without_event):
                    with TestCase().assertRaisesRegex(
                            ValueError, f"inconsistent layout checkpoint {field} evidence"):
                        evaluate_layout_checkpoint(altered, allow_overlap=policy)
        # Remove the same required projection from both views, including every
        # event. Equality alone must not turn absent evidence into empty evidence.
        fields = ("occlusions", "shifts", "unmatched")
        combined_checks = 0
        for removed in (*((field,) for field in fields), fields):
            erased = {k: v for k, v in fault.items() if k not in removed}
            erased["events"] = [{k: v for k, v in e.items() if k not in removed}
                                for e in fault["events"]]
            for policy in (False, True, [tuple(pair)]):
                with TestCase().assertRaisesRegex(
                        ValueError, f"inconsistent layout checkpoint {removed[0]} evidence"):
                    evaluate_layout_checkpoint(erased, allow_overlap=policy)
                combined_checks += 1
        assert combined_checks == 12
        report["faults"]["combined_auxiliary_removal"] = {"rejected": combined_checks}
        assert json.dumps(fault, sort_keys=True) == observed
        # The changed DOM needs one reachability observation, shared by both policies.
        scroll = check_local_scroll(page, pair, fault)
        report["fault_overlap_local_scroll"] = scroll
        assert not scroll["ok"] and scroll["allow_overlap_ok"], scroll
        # Reject an unverified scroll receipt even if overlap is permitted.
        failed_scroll = dict(scroll["scroll"], ok=False, failed=["unobserved"])
        within = {"svg": svg.bounding_box()}
        assert not evaluate_layout_checkpoint(
            fault, allow_overlap=True, within=within,
            local_scroll=failed_scroll)["ok"], scroll
        # Corrupt only the right boundary of the actual successful receipt.
        # Both policies must reject it without another browser observation.
        receipt = scroll["scroll"]
        assert receipt["ok"] and receipt["targets"], receipt
        bounds = {**receipt["bounds"],
                  "right": receipt["targets"][0]["wrapper"]["x"]
                  + receipt["targets"][0]["wrapper"]["width"] - 1}
        assert bounds["left"] < bounds["right"], bounds
        for policy in (False, True):
            try:
                evaluate_layout_checkpoint(
                    fault, allow_overlap=policy, within=within,
                    local_scroll={**receipt, "bounds": bounds})
            except ValueError as error:
                assert "inconsistent successful local scroll receipt" in str(error), error
            else:
                raise AssertionError("contradictory right boundary accepted")
        report["faults"]["scroll_right_boundary"] = {"bounds": bounds, "rejected": True}
        assert json.dumps(fault, sort_keys=True) == observed
    finally:
        third.evaluate(set_xy, previous)
    assert svg.evaluate("e => e.outerHTML") == original
    report["restored"] = True
    # Paint and geometry are separate: strict qualification is never
    # inferred from the overlap-permissive policy.
    paint_ok = report["title"]["status"] == report["labels"]["status"] == "pass"
    report["readability_qualified"] = paint_ok and report["local_scroll"]["ok"]
    report["readability_qualified_allow_overlap"] = paint_ok and report["local_scroll"]["allow_overlap_ok"]
    assert report["readability_qualified"], report
    assert report["readability_qualified_allow_overlap"], report


def check_local_scroll(page, selectors, layout):
    """Reuse BTK's geometry and policy; retain the independent keyboard contract."""
    svg = page.locator("#svg svg")
    scroller = page.locator("#graph-scroll")
    within = {"svg": svg.bounding_box()}
    scroll = horizontal_scroll_checkpoint(scroller, selectors=selectors)
    strict = evaluate_layout_checkpoint(layout, within=within, local_scroll=scroll)
    permissive = evaluate_layout_checkpoint(layout, allow_overlap=True, within=within, local_scroll=scroll)
    # Remove an unrelated selector from an accepted horizontal witness, keeping
    # its own measured box, endpoints and scroll receipt unchanged.
    missing_rejected = []
    if strict["ok"] and len(selectors) >= 3:
        event = next((e for e in layout["events"] if e["reason"].startswith("outside:")
                      and e["reason"] in strict["accepted"]), None)
        if event is not None:
            original = json.dumps([layout, scroll], sort_keys=True)
            target = event["reason"][len("outside:"):]
            unrelated = next(s for s in selectors if s != target)
            altered = {**layout, "events": [
                {**e, "boxes": [box for box in e["boxes"] if box["selector"] != unrelated]}
                if e is event else e for e in layout["events"]]}
            for policy in (False, True):
                # BTK #511/#512 validates stationary geometry in every retained frame.
                # A missing box now leaves the outside witness unverified, not a passing-layout exception.
                rejected = evaluate_layout_checkpoint(
                    altered, allow_overlap=policy, within=within, local_scroll=scroll)
                assert not rejected["ok"], rejected
                assert "local_scroll_unverified" in rejected["failed"], rejected
                assert event["reason"] in rejected["failed"], rejected
                assert event["reason"] not in rejected["accepted"], rejected
                missing_rejected.append(policy)
            assert json.dumps([layout, scroll], sort_keys=True) == original
    # Programmatic reachability alone does not verify the PSWB focus handler.
    reached = []
    viewport = {"x": 0, "y": 0, **page.viewport_size}
    for selector in selectors:
        page.locator(selector).focus()
        clip = scroller.evaluate("""e => {const r=e.getBoundingClientRect();return {
            x:r.x+e.clientLeft,y:r.y+e.clientTop,width:e.clientWidth,height:e.clientHeight};}""")
        checkpoint = layout_checkpoint(page, [selector], duration_ms=64, targets=[])
        policy = evaluate_layout_checkpoint(checkpoint, within={"scroller": clip, "viewport": viewport})
        reached.append({"selector": selector, "clip": clip, "in_view": policy["ok"],
                        "layout": checkpoint, "policy": policy})
    scroller.focus()
    scroller.press("End")
    at_end = scroller.evaluate("e => Math.abs(e.scrollLeft-(e.scrollWidth-e.clientWidth))<=1")
    # PSWB mirrors End into the top scrollbar one frame later. When that scroll event lands after
    # Home it moves the graph back to the end for good, so let the mirror catch up first (bounded).
    page.wait_for_function("""() => {const v=document.querySelector('#graph-scroll'),
        t=document.querySelector('.ui-scroll-top[aria-controls="graph-scroll"]');
        return Math.abs(t.scrollLeft-v.scrollLeft)<=1}""", timeout=5000)
    page.evaluate("() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
    scroller.press("Home")
    at_start = scroller.evaluate("e => e.scrollLeft===0")
    keyboard_ok = all(item["in_view"] for item in reached) and at_end and at_start
    return {"ok": strict["ok"] and keyboard_ok,
            "allow_overlap_ok": permissive["ok"] and keyboard_ok,
            "policy": "BTK stationary horizontal reachability plus actual PSWB focus and keyboard path",
            "strict": strict, "permissive": permissive, "scroll": scroll, "reached": reached,
            "missing_same_frame_rejected": missing_rejected,
            "keyboard": {"end": at_end, "home": at_start}, "raw_strict_ok": layout["ok"]}



def review_html(reports):
    """CI-only presentation; preview SVGs are not measured observations."""
    from pswlib import forms as formslib, page as pagelib, parts as partslib, shared as sharedlib, sources as sourceslib, theme as themelib

    def image(svg):
        return svg_data_uri(svg)

    # A bounded preview: each side has two adjacent 8px settings. Python renders
    # all 16 combinations through the same graph_figure/figure_svg, not JS geometry.
    variants = {",".join(map(str, values)): image(graph_svg(False, 304, dict(zip(MARGIN, values))))
                for values in product(*(tuple(v + n * GRID for n in range(2)) for v in MARGIN.values()))}
    initial = ",".join(map(str, MARGIN.values()))
    before = image(graph_svg(False, 304, MARGIN, clipped=True))
    after = variants[initial]
    controls = "".join(
        f'<label for="margin-{key}">{label} '
        f'<output id="value-{key}">{value}px</output></label>'
        f'<input id="margin-{key}" type="range" min="{value}" max="{value + GRID}" '
        f'step="{GRID}" value="{value}" data-margin="{key}">'
        for (key, value), label in zip(MARGIN.items(), ("左", "右", "上", "下")))
    payload = json.dumps(variants, separators=(",", ":")).replace("<", "\\u003c")
    preview = partslib.card(title="余白設定", trusted_html=(
        '<p>8px刻み・各辺2候補の生成プレビュー（未計測）。任意の余白はPython APIへ。</p>'
        f'<img id="margin-preview" src="{after}" alt="余白設定のグラフ">'
        f'<div class="review-ranges">{controls}</div>'
        '<pre id="margin-config"></pre><button class="ui-button" id="copy-config" type="button">設定をコピー</button>'
        '<span id="copy-status" role="status"></span>'
        f'<script id="margin-variants" type="application/json">{payload}</script>'))
    comparison = partslib.card(title="クリッピング比較（同一入力・生成SVG）", trusted_html=(
        '<div class="ui-grid">' +
        partslib.card(title="軸クリップあり", trusted_html=f'<img src="{before}" alt="ラベルの軸クリップあり">') +
        partslib.card(title="文字・マーカーのみ軸クリップなし", trusted_html=f'<img src="{after}" alt="ラベルを余白に描画">') +
        '</div><p>辺の軸クリップは両方とも維持。過去の実測画像ではありません。</p>'))
    cards, rows = [], []
    for name, report in reports.items():
        width, height = report["width"], report["height"]
        heading = f'{width} × {height} / {"ダーク" if report["dark"] else "ライト"}'
        overlaps = report["layout"]["overlaps"]
        strict = "合格" if report["readability_qualified"] else "不合格"
        allowed = ("合格" if strict == "合格" else "許容") if report["readability_qualified_allow_overlap"] else "不合格"
        # Use actual intersection witnesses, without recomputing their geometry.
        marks = [{**box, "name": f"重なり {i}"} for i, box in enumerate(overlaps, 1)]
        overlays = [image(render_svg_overlay(marks, {
            "viewport": {"width": width, "height": height}, "color": color,
            "fill_opacity": .18}).encode("utf-8")) for color in ("#c43c36", "#267a55")]
        cards.append(partslib.card(title=heading, trusted_html=(
            f'<div class="review-shot"><img src="graph-{name}.png" alt="実ブラウザ撮影">'
            f'<img class="review-mark" data-strict-src="{overlays[0]}" data-allow-src="{overlays[1]}" '
            f'src="{overlays[0]}" alt="観測された重なり領域"></div>'
            f'<p>重なり検出 <strong data-overlap-count>{len(overlaps)}</strong> 組</p>'
            f'<p>判定 <strong data-strict="{strict}" data-allow="{allowed}" '
            f'class="{"ui-pass" if strict == "合格" else "ui-fail"}">{strict}</strong></p>'
            f'<p><a href="{name}-observations.json">観測JSON</a> · <a href="graph-{name}.png">原画像</a></p>')))
        rows.append([heading, report["title"]["items"][0]["font_css_px"],
                     min(row["font_css_px"] for row in report["labels"]["items"]),
                     min(row["contrast_ratio"] for row in report["labels"]["items"]),
                     len(overlaps), strict, allowed])
    evidence = partslib.card(title="実ブラウザの検査結果", trusted_html=(
        formslib.checkbox("ラベルの重なりを許容する", id="review-policy") +
        '<p>設定切替は保存済み判定の表示だけを変更します。プレビューは別条件であり未計測です。</p>'
        '<div class="ui-grid">' + "".join(cards) + '</div>' +
        partslib.table(["画面・テーマ", "タイトルpx", "ラベル最小px", "最小コントラスト",
                  "重なり組数", "禁止", "許容"], rows)))
    script = sourceslib.js_source("ui.js") + r"""
(() => {
  const byId = id => document.getElementById(id);
  const sliders = [...document.querySelectorAll("[data-margin]")];
  const variants = JSON.parse(byId("margin-variants").textContent);
  const policy = byId("review-policy");
  function update() {
    const margin = Object.fromEntries(sliders.map(input => [input.dataset.margin, input.valueAsNumber]));
    sliders.forEach(input => byId("value-" + input.dataset.margin).textContent = input.value + "px");
    byId("margin-preview").src = variants[Object.values(margin).join(",")];
    byId("margin-config").textContent = JSON.stringify({margin, allow_overlap: policy.checked}, null, 2);
    document.querySelectorAll("[data-strict][data-allow]").forEach(node => {
      node.textContent = policy.checked ? node.dataset.allow : node.dataset.strict;
      node.className = node.textContent === "不合格" ? "ui-fail" : "ui-pass";
    });
    document.querySelectorAll(".review-mark").forEach(node => {
      node.src = policy.checked ? node.dataset.allowSrc : node.dataset.strictSrc;
    });
  }
  sliders.forEach(input => input.addEventListener("input", update));
  policy.addEventListener("change", update);
  byId("copy-config").addEventListener("click", async () => {
    try {
      await copyText(byId("margin-config").textContent);
      byId("copy-status").textContent = "コピーしました";
    } catch {
      byId("copy-status").textContent = "コピーできませんでした";
    }
  });
  update();
})();
"""
    css = themelib.core_css("github-like") + """
.review img{display:block;max-width:100%;height:auto}
.review .ui-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px}
.review-ranges{display:grid;gap:8px}
.review-ranges input{width:100%;min-width:0;margin:0}
.review-ranges output{float:right}
.review-shot{position:relative}
.review-shot .review-mark{position:absolute;inset:0;width:100%;pointer-events:none}
.review pre{white-space:pre-wrap;overflow-wrap:anywhere}
.review .ui-table{font-size:14px}
"""
    return pagelib.render_document(title="グラフ視認性の検証", theme="github-like", css=css,
                              trusted_html='<main class="ui-page ui-elements review">' +
                              comparison + preview + evidence + '</main>' + sharedlib.module_script(script)), variants


def check_review(browser, directory):
    """Exercise native controls and the existing clipboard helper in real Chrome."""
    names = ("mobile", "desktop", "mobile-dark", "desktop-dark")
    raw = {name: (directory / f"{name}-observations.json").read_bytes() for name in names}
    reports = {name: json.loads(data) for name, data in raw.items()}
    html, variants = review_html(reports)
    path = directory / "review.html"
    path.write_text(html, encoding="utf-8")
    checks = []
    for width, height in ((320, 848), (1280, 720)):
        page = browser.new_page(viewport={"width": width, "height": height})
        page.set_default_timeout(10000)
        # Only the host clipboard is substituted; the actual UI and PSWB copy
        # handler execute in the browser. No permission prompt or OS side effect.
        page.add_init_script("""Object.defineProperty(navigator,'clipboard',{configurable:true,
            value:{writeText:async text=>{window.reviewCopied=text}}})""")
        try:
            page.goto(path.resolve().as_uri(), wait_until="load")
            page.locator("#margin-config").wait_for()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            before = page.locator("[data-overlap-count]").all_text_contents()
            assert before == [str(len(report["layout"]["overlaps"])) for report in reports.values()]
            outcomes = page.locator("[data-strict][data-allow]")
            strict = outcomes.all_text_contents()
            assert strict == ["合格" if r["readability_qualified"] else "不合格" for r in reports.values()]
            page.locator("#review-policy").check()
            expected = [("合格" if r["readability_qualified"] else "許容")
                        if r["readability_qualified_allow_overlap"] else "不合格" for r in reports.values()]
            assert outcomes.all_text_contents() == expected
            assert page.locator("[data-overlap-count]").all_text_contents() == before
            assert all(x == y for x, y in page.locator(".review-mark").evaluate_all(
                "nodes => nodes.map(e => [e.getAttribute('src'), e.dataset.allowSrc])"))
            for values in product(*(tuple(v + n * GRID for n in range(2)) for v in MARGIN.values())):
                margin = dict(zip(MARGIN, values))
                for key, value in margin.items():
                    page.locator(f"#margin-{key}").press("Home" if value == MARGIN[key] else "End")
                    assert page.locator(f"#value-{key}").text_content() == f"{value}px"
                config = json.loads(page.locator("#margin-config").text_content())
                assert config == {"margin": margin, "allow_overlap": True}
                assert page.locator("#margin-preview").get_attribute("src") == variants[",".join(map(str, values))]
            page.locator("#copy-config").click()
            page.wait_for_function("typeof window.reviewCopied === 'string'")
            assert json.loads(page.evaluate("window.reviewCopied")) == config
            page.locator("#review-policy").uncheck()
            assert outcomes.all_text_contents() == strict
            assert page.locator("[data-overlap-count]").all_text_contents() == before
            assert all(x == y for x, y in page.locator(".review-mark").evaluate_all(
                "nodes => nodes.map(e => [e.getAttribute('src'), e.dataset.strictSrc])"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            checks.append({"width": width, "height": height, "margin_combinations": len(variants),
                           "policy_toggle": "pass", "copy_with_stubbed_host": "pass"})
        finally:
            page.close()
    assert all((directory / f"{name}-observations.json").read_bytes() == data for name, data in raw.items())
    (directory / "review-checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")


def check_scrub(browser, directory):
    """🎚️ A line chart's x moves by scrolling one strip: the cursor and the dots follow it on the lines, with no script."""
    from pswlib import render_market

    series = [{"name": "混合のみ", "x": list(range(11)),
               "y": [0, 28.347, 48.658, 63.212, 73.64, 81.112, 86.466, 90.303, 93.052, 95.021, 96.433]},
              {"name": "すべて遅延", "x": list(range(11)),
               "y": [0, 0, 0, 0, 28.347, 48.658, 63.212, 73.64, 81.112, 86.466, 90.303]}]
    fence = figure_fence_html("\n".join(figure_markdown("multi-series", series=series, x_title="モデル時刻",
                                                          title="観測槽").splitlines()[1:-1]))
    # Two independent plots, including a narrow containing region on desktop.
    # Irregularly spaced display-only samples are not scientific references.
    optical = [{"name": "反射率" + "R" * 100, "x": [-0.5, -0.2, 0, 0.05, 0.5],
                "y": [0.444444, 0.6984, 1, 0.9703, 0.444444]},
               {"name": "半値", "x": [-0.5, -0.2, 0, 0.05, 0.5], "y": [0.5] * 5}]
    other = figure_fence_html("\n".join(figure_markdown(
        "multi-series", series=optical, x_title="離調（FSR比）", title="分光の表示用観測例").splitlines()[1:-1]))
    page_html = directory / "scrub.html"
    page_html.write_text('<!doctype html><html lang="ja"><meta charset="utf-8">'
                         '<meta name="viewport" content="width=device-width,initial-scale=1">'
                         f"<style>body{{margin:{BODY_MARGIN}px;font-family:Meiryo,sans-serif}}"
                         + render_market.fragment_css(fence + other) + "</style><body>" + fence
                         + '<section id="narrow-chart" style="width:min(100%,320px);min-width:0">' + other
                         + "</section></body></html>",
                         encoding="utf-8")
    checks = []
    for profile, width, height in (("desktop", 1280, 720), ("mobile", 320, 848)):
        page = browser.new_page(viewport={"width": width, "height": height})
        page.set_default_timeout(10000)
        try:
            page.goto(page_html.resolve().as_uri(), wait_until="load")
            assert page.evaluate("CSS.supports('animation-timeline', 'scroll()')")
            assert page.evaluate("document.querySelector('.dw-plot svg').viewBox.baseVal.width") == 700
            for step in (0, 3, 6, 10):
                page.evaluate("n => { const s = document.querySelector('.dw-read'); s.scrollLeft = n * s.clientWidth }", step)
                page.wait_for_timeout(200)
                seen = page.evaluate("""() => {
                  const s = document.querySelector('.dw-read'), plot = document.querySelector('.dw-plot').getBoundingClientRect();
                  const at = e => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2 - plot.left, r.top + r.height / 2 - plot.top] };
                  return {index: Math.round(s.scrollLeft / s.clientWidth), plot: [plot.width, plot.height],
                          cursor: at(document.querySelector('.dw-cursor'))[0],
                          dots: [...document.querySelector('.dw-plot').querySelectorAll('.dw-dot')].map(at),
                          card: s.children[Math.round(s.scrollLeft / s.clientWidth)].textContent} }""")
                # The plot area of the 700×500 image: 80px on the left and the right margin the legend takes.
                svg = figure_svg(multi_series_figure(series=series, x_title="モデル時刻", title="観測槽")).decode()
                left, top, plot_w, plot_h = map(float, re.search(
                    r'<clipPath id="plot-area-0"><rect x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"', svg).groups())
                scale = seen["plot"][0] / 700
                assert seen["index"] == step, seen
                assert abs(seen["cursor"] - (left + step / 10 * plot_w) * scale) <= 1.5, seen
                for (x, y), trace in zip(seen["dots"], series):
                    value = trace["y"][step]
                    assert abs(x - (left + step / 10 * plot_w) * scale) <= 1.5, seen
                    assert abs(y - (top + (96.433 - value) / 96.433 * plot_h) * scale) <= 1.5, seen
                assert f"モデル時刻 {step}" in seen["card"] and str(series[0]["y"][step]) in seen["card"], seen
                page.screenshot(path=str(directory / f"scrub-{profile}-{step}.png"))
            narrow = page.locator("#narrow-chart .dw-read")
            narrow.scroll_into_view_if_needed()
            receipt = horizontal_scroll_checkpoint(narrow, require_scroll=True)
            assert receipt["ok"], receipt
            assert narrow.evaluate("""e => [...e.children].every(card =>
                card.clientWidth > 0 && card.clientHeight > 0 && card.scrollWidth <= card.clientWidth + 1)""")
            narrow.evaluate("e => e.scrollLeft = 3 * e.clientWidth")
            page.wait_for_timeout(200)
            assert narrow.evaluate("e => Math.round(e.scrollLeft/e.clientWidth)") == 3
            assert page.locator(".dw-read").first.evaluate("e => Math.round(e.scrollLeft/e.clientWidth)") == 10
            assert "0.05" in narrow.locator("li").nth(3).inner_text()
            checks.append({"profile": profile, "width": width, "steps": [0, 3, 6, 10],
                           "cursor_and_dots": "pass", "narrow_readout": receipt,
                           "independent_timelines": "pass"})
        finally:
            page.close()
    (directory / "scrub-checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")


def check_steps(browser, directory):
    """📨 A graph's steps move by scrolling one strip: each packet stops on its destination node, with no script."""
    from pswlib import render_market

    args = dict(nodes=["a", "sw", "b", "c"], edges=[["a", "sw"], ["sw", "b"], ["sw", "c"], ["b", "sw"]],
                positions={"a": [0, 1], "sw": [2, 1], "b": [4, 2], "c": [4, 0]}, directed=True,
                node_labels={"a": "PC-A", "sw": "SW", "b": "PC-B", "c": "PC-C"}, title="ARP",
                steps=[{"from": "a", "to": "sw", "text": ".20 のMACは誰？", "color": "#f97316"},
                       {"from": "sw", "to": ["b", "c"], "text": "全員へ"},
                       {"from": "b", "to": "sw", "text": "返事は本人だけ", "color": "#16a34a"},
                       {"from": "sw", "to": "a", "text": "PC-Aに届く", "color": "#16a34a"}])
    fence = figure_fence_html("\n".join(figure_markdown("graph", **args).splitlines()[1:-1]))
    plain = {k: v for k, v in args.items() if k != "steps"}
    svg = figure_svg(graph_figure(**plain)).decode()
    centers = dict(zip(args["nodes"], [(float(x), float(y)) for x, y in
                                       re.findall(r'<circle cx="([^"]+)" cy="([^"]+)"', svg)[:4]]))
    expected = {0: [("a", True), (None, False)], 1: [("sw", True), (None, False)], 2: [("b", True), ("c", True)],
                3: [("sw", True), ("c", False)], 4: [("a", True), ("c", False)]}
    def check_step(seen, step, packets):
        assert all(isfinite(v) and v > 0 for v in seen["plot"]), ("plot dimensions", seen)
        scale = seen["plot"][0] / 700
        assert seen["index"] == step, seen
        assert len(seen["packets"]) == len(packets), ("packet count", seen)
        for (x, y, opacity, w, h, visibility), (where, shown) in zip(seen["packets"], packets):
            assert (0.99 < opacity <= 1) if shown else (0 <= opacity < 0.01), seen
            if shown:
                assert all(isfinite(v) and v > 0 for v in (w, h)), ("packet dimensions", seen)
                assert visibility == "visible", ("packet visibility", seen)
                cx, cy = centers[where]
                assert abs(x - cx * scale) <= 1.5 and abs(y - cy * scale) <= 1.5, (step, where, seen)
        assert seen["card"] == ("出発前" if step == 0 else args["steps"][step - 1]["text"]), seen

    page_html = directory / "steps.html"
    page_html.write_text('<!doctype html><html lang="ja"><meta charset="utf-8">'
                         '<meta name="viewport" content="width=device-width,initial-scale=1">'
                         f"<style>body{{margin:{BODY_MARGIN}px;font-family:Meiryo,sans-serif}}"
                         + render_market.fragment_css(fence) + "</style><body>" + fence + "</body></html>",
                         encoding="utf-8")
    checks = []
    for profile, width, height in (("desktop", 1280, 720), ("mobile", 320, 848)):
        page = browser.new_page(viewport={"width": width, "height": height})
        page.set_default_timeout(10000)
        try:
            page.goto(page_html.resolve().as_uri(), wait_until="load")
            rejected, rejected_dom = [], []

            def observe():
                return page.evaluate("""() => {
                  const s = document.querySelector('.dw-read'), plot = document.querySelector('.dw-plot').getBoundingClientRect();
                  const at = e => { const r = e.getBoundingClientRect(), style = getComputedStyle(e);
                    return [r.left + r.width / 2 - plot.left, r.top + r.height / 2 - plot.top,
                            +style.opacity, r.width, r.height, style.visibility] };
                  return {index: Math.round(s.scrollLeft / s.clientWidth), plot: [plot.width, plot.height],
                          packets: [...document.querySelectorAll('.dw-packet')].map(at),
                          card: s.children[Math.round(s.scrollLeft / s.clientWidth)].querySelector("span").textContent} }""")

            for step, packets in expected.items():
                page.evaluate("n => { const s = document.querySelector('.dw-read'); s.scrollLeft = n * s.clientWidth }", step)
                page.wait_for_timeout(200)
                seen = observe()
                check_step(seen, step, packets)
                # Reuse the actual browser receipt; never observe again merely
                # to check an independently mutated projection of that receipt.
                faults = {}
                if step == 0:
                    faults = {
                        "wrong-start-card": dict(seen, card=args["steps"][-1]["text"]),
                        "partly-visible-hidden-packet": dict(seen, packets=[
                            seen["packets"][0], [*seen["packets"][1][:2], 0.5, *seen["packets"][1][3:]]]),
                    }
                elif step == 2:
                    faults = {
                        "empty-packets": dict(seen, packets=[]),
                        "missing-packet": dict(seen, packets=seen["packets"][:-1]),
                        "extra-packet": dict(seen, packets=seen["packets"] + seen["packets"][-1:]),
                        "swapped-packets": dict(seen, packets=seen["packets"][::-1]),
                    }
                for fault, altered in faults.items():
                    with TestCase().assertRaises(AssertionError, msg=fault):
                        check_step(altered, step, packets)
                    rejected.append(fault)
                check_step(seen, step, packets)
                if step == 2:
                    # Distinct real DOM mutations, not extra captures for the
                    # same proposition. Preserve and restore the inline style.
                    for fault, selector, prop, value, reason in (
                        ("collapsed-plot", ".dw-plot", "transform", "scale(0)", "plot dimensions"),
                        ("collapsed-packet", ".dw-packet", "transform", "scale(0)", "packet dimensions"),
                        ("hidden-packet", ".dw-packet", "visibility", "hidden", "packet visibility"),
                    ):
                        target = page.locator(selector).first
                        with temporary_style(target, {prop: value}):
                            altered = observe()
                            with TestCase().assertRaisesRegex(AssertionError, reason, msg=fault):
                                check_step(altered, step, packets)
                            rejected_dom.append(fault)
                    check_step(observe(), step, packets)
                page.screenshot(path=str(directory / f"steps-{profile}-{step}.png"))
            assert len(rejected) == 6, rejected
            assert len(rejected_dom) == 3, rejected_dom
            checks.append({"profile": profile, "width": width, "steps": list(expected), "packets": "pass",
                           "rejected_observation_mutations": rejected, "rejected_dom_mutations": rejected_dom})
        finally:
            page.close()
    (directory / "steps-checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")



def check_themes(browser, directory):
    """🌗 Every kind's fence on every theme's page, with the device set the other way: what Chrome resolved each word and line
    to reads against that page (a figure in an <img> would take the device's side, as Safari does)."""
    from pswlib import theme as themelib
    from dragowing import _contrast
    from pswlib import render_market
    from test_figure_text import CASES, body as fence_body

    fences = []
    for kind, given in CASES.items():
        try:
            fences.append(f'<section data-kind="{kind}">{figure_fence_html(fence_body(kind, **given))}</section>')
        except ValueError:
            continue   # 3D needs the Plotly host
    markup = "".join(fences)
    checks = []
    for theme in ("modern", "github-like", *themelib.CANDIDATE_THEMES):
        source = directory / f"themes-{theme}.html"
        source.write_text(f'<!doctype html><html lang="ja"><meta charset="utf-8"><style>{themelib.core_css(theme)}'
                          + render_market.fragment_css(markup) + f'</style><body data-ui-theme="{theme}">{markup}</body></html>',
                          encoding="utf-8")
        dark = theme in ("modern", "terminal")
        page = browser.new_page(viewport={"width": 390, "height": 848}, color_scheme="light" if dark else "dark")
        page.set_default_timeout(10000)
        try:
            page.goto(source.resolve().as_uri(), wait_until="load")
            seen = page.evaluate("""() => {
              // each painted colour as the sRGB bytes a canvas gives it, over the page's own background
              const pen = Object.assign(document.createElement('canvas'), {width: 1, height: 1}).getContext('2d', {willReadFrequently: true});
              const page = getComputedStyle(document.body).backgroundColor;
              const over = (color, fade) => { pen.globalAlpha = 1; pen.fillStyle = page; pen.fillRect(0, 0, 1, 1);
                pen.globalAlpha = fade; pen.fillStyle = color; pen.fillRect(0, 0, 1, 1);
                return '#' + [...pen.getImageData(0, 0, 1, 1).data].slice(0, 3).map(v => v.toString(16).padStart(2, '0')).join(''); };
              return {page: over(page, 1), marks: [...document.querySelectorAll('section[data-kind] svg')].flatMap(svg =>
                [...svg.querySelectorAll('text,path,line,circle')].filter(e => !e.closest('g[opacity]')).map(e => {
                  const css = getComputedStyle(e), word = e.localName === 'text', key = word ? 'fill' : 'stroke';
                  return {kind: svg.closest('section').dataset.kind, tag: e.localName, text: e.textContent, color: over(css[key], 1),
                          drawn: css[key] !== 'none', chosen: word && e.getAttribute('fill').startsWith('#') && !e.hasAttribute('style'),
                          grid: !!e.getAttribute('stroke-opacity')}; }))}; }""")
            marks = [m for m in seen["marks"] if m["drawn"] and not m["grid"] and not (m["tag"] == "text" and m["chosen"])]
            low = [m for m in marks if _contrast(m["color"], seen["page"]) < (4.5 if m["tag"] == "text" else 2.9)]
            assert len(marks) > 200 and {m["kind"] for m in marks} >= {"series", "graph", "clock", "matrix", "sankey"}, len(marks)
            assert not low, (theme, seen["page"], low[:8])
            page.screenshot(path=str(directory / f"themes-{theme}.png"), full_page=True)
            checks.append({"theme": theme, "device": "light" if dark else "dark", "page": seen["page"], "marks": len(marks),
                           "lowest": min(_contrast(m["color"], seen["page"]) for m in marks), "status": "pass"})
        finally:
            page.close()
    # ✂️ a line that leaves the declared range stops at the plot area's edge, though the drawing names no id
    steep = series_figure([0, .5, .5, 1], [0, 0, 10, 10])
    steep["layout"]["yaxis"]["range"] = [0, 1]
    page = browser.new_page(viewport={"width": 800, "height": 600})
    try:
        page.set_content(f'<body style="margin:0">{figure_themed_svg(steep)}{figure_themed_svg(steep)}')
        seen = page.evaluate("""() => {
          const line = document.querySelector('path'), group = line.closest('g'), box = line.getBBox();
          const at = y => document.elementFromPoint(box.x + box.width / 2, y)?.localName;
          const top = Math.min(...getComputedStyle(group).clipPath.match(/[\\d.]+px/g).filter((_, n) => n % 2).map(parseFloat));
          return {rule: getComputedStyle(group).clipPath, starts: box.y, top, inside: at(top + 8), outside: at(top - 8)}; }""")
        assert seen["starts"] < seen["top"] - 8 and seen["inside"] == "path" and seen["outside"] != "path", seen
    finally:
        page.close()
    print("🌗 themes", json.dumps(checks))
    (directory / "themes-checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")


def check_native_graph(browser, directory):
    """Check the constructor's actual declared geometry, on both existing rendering paths."""
    from pswlib import parts as partslib, shared as sharedlib, sources as sourceslib, theme as themelib
    from hashlib import sha256
    from dragowing import fetch_plotly_js, figure_block, figure_fence_spec, standalone, _json_structure
    from test_figure_fence import GRAPH_RENDER_ARGS

    labels = sorted([*GRAPH_RENDER_ARGS["node_labels"].values(), *GRAPH_RENDER_ARGS["edge_labels"],
                     *(row["label"] for row in GRAPH_RENDER_ARGS["legend"])])
    bundle_digest = sha256(fetch_plotly_js().encode("utf-8")).hexdigest()
    for (profile, viewport, width, height), dark, outline in product(
            (("mobile", 320, 624, 512), ("desktop", 1280, 1024, 640)), (False, True), ("auto", "#ffffff")):
        stem = f"native-{profile}-{'dark' if dark else 'light'}-{'auto' if outline == 'auto' else 'underlay'}"
        ink = "#f6f8fa" if dark else "#1a1a1a"
        bg = "#101820" if dark else "#ffffff"
        payload = dict(GRAPH_RENDER_ARGS, width=width, height=height, font_size=LABEL_SIZE, ink=ink, edge_outline=outline)
        spec = figure_fence_spec(_json_structure().dump_toon({"kind": "graph", "args": payload}))
        # Theme changes only colours; no resizing or font mutation after construction.
        spec["layout"].update(paper_bgcolor=bg, plot_bgcolor=bg)
        markup = (f"<style>{themelib.core_css('modern' if dark else 'github-like')}{sourceslib.css_source('scroll.css')}"
                  f"body{{margin:8px;max-width:none}}#collision-svg,#collision-plotly{{width:{width}px;max-width:none}}"
                  ".ui-shell-scroll{max-height:none!important;overflow-y:hidden;scrollbar-gutter:auto}"
                  "#collision-svg svg{display:block;max-width:none!important}</style>" +
                  partslib.scroll_html('<div id="collision-svg">' + figure_svg(spec).decode() + '</div>',
                                 label="静止 SVG", kind="table", id="native-svg-scroll") +
                  partslib.scroll_html(figure_block(spec, "collision-plotly"),
                                 label="Plotly", kind="table", id="native-plotly-scroll") +
                  sharedlib.module_script(sourceslib.js_source("scroll.js")))
        source = directory / f"{stem}.html"
        source.write_text(standalone("native graph", markup, plotly=True, embed=True), encoding="utf-8")
        report = {"viewport": viewport, "native_size": [width, height], "font_size": LABEL_SIZE,
                  "outline": outline, "dark": dark, "plotly_sha256": bundle_digest, "checks": {}}
        page = browser.new_page(viewport={"width": viewport, "height": 848},
                                color_scheme="dark" if dark else "light")
        try:
            page.goto(source.resolve().as_uri(), wait_until="load")
            page.wait_for_function("window.Plotly && document.querySelector('#collision-plotly')._fullLayout"
                                   " && document.querySelector('#collision-plotly .textpoint text')")
            report["plotly_version"] = page.evaluate("window.Plotly.version")
            actual = page.locator("#collision-plotly").evaluate(
                "e => [e._fullLayout.width,e._fullLayout.height,e._fullLayout.font.size,"
                "Math.abs(e._fullLayout.xaxis._m),Math.abs(e._fullLayout.yaxis._m)]")
            assert actual[:3] == [width, height, LABEL_SIZE] and abs(actual[3] - actual[4]) < 1e-6, actual
            report["plotly_layout"] = actual
            for mode, selector, canvas, scroll in (
                    ("svg", '#collision-svg text[font-size="16"]:not([stroke])',
                     "#collision-svg svg", "#native-svg-scroll"),
                    ("plotly", "#collision-plotly .textpoint text,#collision-plotly .legendtext",
                     "#collision-plotly svg.main-svg", "#native-plotly-scroll")):
                # Both diagrams scroll inside the existing local container; no document x overflow.
                page.locator(scroll).scroll_into_view_if_needed()
                drawn = page.locator(selector)
                observed = drawn.evaluate_all("""(elements,kind) => elements.map((e,i) => {
                    e.dataset.nativeLabel = kind + '-' + i; // test-only identity, no layout impact
                    return [e.textContent,parseFloat(getComputedStyle(e).fontSize)];
                })""", mode)
                assert sorted(text for text, size in observed) == labels, observed
                assert all(size == LABEL_SIZE for text, size in observed), observed
                selectors = [f'[data-native-label="{mode}-{i}"]' for i in range(len(observed))]
                layout = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
                local = horizontal_scroll_checkpoint(page.locator(scroll), selectors=selectors)
                rect = page.locator(canvas).first.bounding_box()
                result = evaluate_layout_checkpoint(layout, within={"figure": rect}, local_scroll=local)
                report["checks"][mode] = {"labels": observed, "layout": layout, "local_scroll": local, "policy": result}
                assert local["ok"] and result["ok"] and not layout["overlaps"], report["checks"][mode]
                assert abs(rect["width"] - width) < .02 and abs(rect["height"] - height) < .02, rect
                # Test the overlap gate itself on a real DOM mutation, rather than a synthetic pass/fail bit.
                if profile == "desktop" and not dark and outline == "auto" and mode == "svg":
                    first, second = page.locator(selectors[0]), page.locator(selectors[1])
                    a, b = first.bounding_box(), second.bounding_box()
                    with temporary_style(second, {"transform": f"translate({a['x']-b['x']}px,{a['y']-b['y']}px)"}):
                        fault = layout_checkpoint(page, selectors, duration_ms=100, targets=[])
                        assert fault["complete"] and fault["overlaps"] and not evaluate_layout_checkpoint(fault)["ok"], fault
                        report["negative_overlap"] = fault
                page.screenshot(path=str(directory / f"{stem}-{mode}.png"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            report["status"] = "pass"
        finally:
            (directory / f"{stem}-observations.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                                encoding="utf-8")
            page.close()
            source.unlink(missing_ok=True)

def check_spatial(browser, directory):
    """Observe native Plotly slider movement, not a synthetic DOM or JSON-only verdict."""
    from hashlib import sha256
    from dragowing import fetch_plotly_js, figure_block, spatial_figure, standalone

    fixed = [[0, 0, 2], [4, 0, 0]]
    a, b, c = [[0, 0, 2], [1, 0, 1.5]], [[1, 0, 1.5], [2, 0, 1]], [[2, 0, 1], [3, 0, .5]]
    pairs = [(a, b), (b, c), (b, c), (a, b)]
    labels = ["0 turn", "1 turn", "3 turn", "4 turn"]
    timeline = [dict(label=label, paths={"水": w, "麺": n})
                for label, (w, n) in zip(labels, pairs, strict=True)]
    elements = [dict(type="polyline", name=name, points=points)
                for name, points in (("樋", fixed), ("水", a), ("麺", b))]
    axes = dict(x_title="距離 (m)", y_title="幅 (m)", z_title="高さ (m)")
    bundle = fetch_plotly_js().encode("utf-8")
    bundle_digest = sha256(bundle).hexdigest()
    (directory / "spatial-plotly.js").write_bytes(bundle)
    for width, dark in product((320, 1280), (False, True)):
        spec = spatial_figure(dims=3, elements=elements, timeline=timeline, **axes)
        if dark:
            spec["layout"].update(paper_bgcolor="#101820", font=dict(color="#f6f8fa"))
        stem = f"spatial-{width}-{'dark' if dark else 'light'}"
        (directory / (stem + "-spec.json")).write_text(
            json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        source = directory / (stem + ".html")
        source.write_text(standalone("空間図", figure_block(spec, "spatial"), plotly=True, embed=True),
                          encoding="utf-8")
        page = browser.new_page(viewport={"width": width, "height": 848},
                                color_scheme="dark" if dark else "light")
        report = {"width": width, "dark": dark, "browser": browser.version,
                  "plotly_sha256": bundle_digest, "frames": [], "status": "unverified"}
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            page.goto(source.resolve().as_uri(), wait_until="load")
            page.wait_for_function("""() => {
                const chart = document.querySelector('#spatial');
                return chart._fullLayout?.sliders?.length && chart.querySelector('.slider-rail-rect');
            }""")
            # Slider steps use method=restyle; wait for that event so a later click
            # does not start before the previous restyle/redraw has finished.
            page.evaluate("""() => {
                const chart = document.querySelector('#spatial');
                chart.__dwRestyleGen = 0;
                chart.__dwSliderEvents = [];
                chart.on('plotly_restyle', () => { chart.__dwRestyleGen += 1; });
                for (const event of ['plotly_sliderstart', 'plotly_sliderchange', 'plotly_sliderend'])
                    chart.on(event, ({slider}) => chart.__dwSliderEvents.push([event, slider.active]));
            }""")
            report["plotly_version"] = page.evaluate("window.Plotly.version")
            report["webgl"] = page.evaluate("""() => {
                const canvas = document.createElement('canvas');
                const context = canvas.getContext('webgl2') || canvas.getContext('webgl');
                if (!context) return false;
                context.getExtension('WEBGL_lose_context')?.loseContext();
                return true;
            }""")
            assert report["webgl"], "WebGL unavailable: cannot certify real 3D operations"
            assert not page.locator("#spatial .no-webgl").count(), "Plotly WebGL fallback"
            ticks = page.locator("#spatial .slider-tick-rect")
            assert ticks.count() == len(pairs)
            paths_js = "chart.data.map(t => t.x.map((x,i) => [x,t.y[i],t.z[i]]))"
            read_js = f"""chart => ({{
                active:chart._fullLayout.sliders[0].active,
                paths:{paths_js},
                axes:Object.fromEntries(['x','y','z'].map(a=>[a, chart._fullLayout.scene[a+'axis'].title.text])),
                ranges:Object.fromEntries(['x','y','z'].map(a=>[a, chart._fullLayout.scene[a+'axis'].range])),
                label:chart._fullLayout.sliders[0].steps[chart._fullLayout.sliders[0].active].label,
                scroll_width:document.documentElement.scrollWidth,
                canvas_count:chart.querySelectorAll('canvas').length,
                restyle_gen:chart.__dwRestyleGen
            }})"""
            # All frames, repeated positions (pause), then backwards to the initial state.
            for index in (0, 1, 2, 3, 2, 1, 0):
                expected = [fixed, *pairs[index]]
                before = page.evaluate("document.querySelector('#spatial').__dwRestyleGen")
                current = page.locator("#spatial").evaluate(read_js)
                if current["active"] == index and current["paths"] == expected:
                    # Already on the target (initial load at step 0): do not click.
                    observed = current
                else:
                    target = page.locator("#spatial .slider-rail-touch-rect")
                    tick = ticks.nth(index).bounding_box()
                    rail = target.bounding_box()
                    assert tick and rail
                    position = {"x": tick["x"] + tick["width"] / 2 - rail["x"],
                                "y": rail["height"] / 2}
                    try:
                        # Use a real pointer action. Plotly can move the rail vertically during
                        # redraw; a locator waits for the rail to settle and resolves viewport
                        # coordinates at the time of the click rather than using an old y.
                        target.click(position=position)
                        page.wait_for_function("""([index, expected, before]) => {
                            const chart = document.querySelector('#spatial');
                            return chart.__dwRestyleGen > before &&
                                chart._fullLayout.sliders[0].active === index &&
                                JSON.stringify(chart.data.map(t => t.x.map((x,i) => [x,t.y[i],t.z[i]])))
                                    === JSON.stringify(expected);
                        }""", arg=[index, expected, before])
                    except Exception:
                        actual = page.locator("#spatial").evaluate(read_js)
                        fail = directory / f"{stem}-fail-index-{index}.png"
                        page.screenshot(path=str(fail))
                        report["failure"] = {
                            "expected_index": index,
                            "expected_paths": expected,
                            "actual_index": actual.get("active"),
                            "actual_paths": actual.get("paths"),
                            "restyle_gen_before": before,
                            "restyle_gen_after": actual.get("restyle_gen"),
                            "rail_before": rail,
                            "rail_after": target.bounding_box(),
                            "rail_click_position": position,
                            "slider_events": page.evaluate("document.querySelector('#spatial').__dwSliderEvents"),
                            "screenshot": fail.name,
                        }
                        raise
                    observed = page.locator("#spatial").evaluate(read_js)
                assert observed["paths"] == expected and observed["active"] == index
                assert observed["axes"] == {a: axes[a + "_title"] for a in "xyz"}
                assert observed["ranges"] == {a: spec["layout"]["scene"][a + "axis"]["range"] for a in "xyz"}
                assert observed["label"] == labels[index]
                assert observed["scroll_width"] <= width and observed["canvas_count"] > 0
                report["frames"].append(observed)
            assert not errors, errors
            page.screenshot(path=str(directory / (stem + ".png")))
            report["status"] = "pass"
        finally:
            report["page_errors"] = errors
            (directory / (stem + "-observations.json")).write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            page.close()
            source.unlink(missing_ok=True)


def check_compact_series(browser, directory):
    """Measure readable native series labels after responsive SVG scaling."""
    from pswlib import theme as themelib
    reports = []
    args = dict(series=[
        dict(name="z0", x=[1,0,-1,0,1], y=[0,1,0,-1,0], mode="lines+markers",
             point_labels=["0/4","1","2","3",""]),
        dict(name="z1", x=[0,0.5,0,-0.5,0], y=[0.5,0,-0.5,0,0.5], mode="lines+markers"),
    ], title="座標平面", x_title="実部 Re", y_title="虚部 Im",
       equal_axes=True, width=384, height=420, font_size=22)
    for width, dark in product((320, 1280), (False, True)):
        page = browser.new_page(viewport={"width": width, "height": 848},
                                color_scheme="dark" if dark else "light")
        try:
            for spacing in figure_spacing_options():
                spec = figure_fence_spec(json.dumps({"kind":"multi-series","args":{**args,"spacing":spacing}}))
                page.set_content("<!doctype html><html lang=ja><meta charset=utf-8><style>"
                                 + themelib.core_css("modern" if dark else "github-like")
                                 + "body{margin:8px;padding:44px}svg{display:block;max-width:100%;height:auto}</style>"
                                 + figure_themed_svg(spec,label=args["title"]))
                report = page.locator("svg").evaluate("""s => {
                    const q=s.getBoundingClientRect(), scale=q.width/s.viewBox.baseVal.width;
                    const labels=[...s.querySelectorAll('text')].map(t=>{
                        const r=t.getBoundingClientRect();
                        return {label:t.textContent,x:r.left-q.left,y:r.top-q.top,
                            right:r.right-q.left,bottom:r.bottom-q.top,
                            font:parseFloat(getComputedStyle(t).fontSize)*scale};
                    });
                    const centers=[...s.querySelectorAll('g[style*="clip-path"] circle')].map(n=>{
                        const r=n.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]});
                    return {width:q.width,height:q.height,labels,centers,
                            document_width:document.documentElement.scrollWidth};
                }""")
                assert report["document_width"]<=width, report
                assert all(row["font"]>=12 and row["x"]>=-1 and row["y"]>=-1
                           and row["right"]<=report["width"]+1 and row["bottom"]<=report["height"]+1
                           for row in report["labels"]),report
                for i, a in enumerate(report["labels"]):
                    assert not any(min(a["right"],b["right"])-max(a["x"],b["x"])>1 and
                                   min(a["bottom"],b["bottom"])-max(a["y"],b["y"])>1
                                   for b in report["labels"][i+1:]), report
                labels = [row["label"] for row in report["labels"]]
                assert all(label in labels for label in (args["title"],args["x_title"],args["y_title"],"z0","z1"))
                centers=report["centers"]
                assert len(centers)==10 and centers[0]==centers[4] and centers[5]==centers[9],report
                dx=abs(centers[0][0]-centers[2][0]);dy=abs(centers[1][1]-centers[3][1])
                assert dx>0 and abs(dx-dy)<0.1,report
                reports.append(dict(viewport_width=width,dark=dark,spacing=spacing,**report))
        finally:
            page.close()
    (directory / "compact-series-observations.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2)+"\n",
                                                               encoding="utf-8")


def check_compact_spatial(browser, directory):
    """Render native-sized spatial figures in the same SVG and Plotly engines."""
    from pswlib import theme as themelib
    from dragowing import fetch_plotly_js
    bundle = fetch_plotly_js()
    args = dict(elements=[
        dict(type="polygon", name="会場（模式）", points=[[0,0],[4,0],[4,3],[0,3]], fill=False),
        dict(type="line", name="演者の向き", points=[[1,1],[2,1]]),
        dict(type="line", name="観客の向き", points=[[3,2],[2,2]]),
        dict(type="circle", name="選択人物", center=[1,1], rx=.2)],
        title="舞台の位置", x_title="横 [m]", y_title="奥行 [m]",
        show_anchors=False, legend_orientation="h", spacing="narrow")
    expected = [args["title"], args["x_title"], args["y_title"]] + [el["name"] for el in args["elements"]]
    reports = []
    for viewport, dark in product((320, 390, 1280), (False, True)):
        width = {320:280, 390:350, 1280:500}[viewport]
        spec = figure_fence_spec(json.dumps({"kind":"spatial","args":{**args,
                                  "width":width,"height":420,"font_size":14}},ensure_ascii=False))
        page = browser.new_page(viewport={"width":viewport,"height":848},
                                color_scheme="dark" if dark else "light")
        try:
            page.set_content("<!doctype html><html lang=ja><meta charset=utf-8><style>"
                             + themelib.core_css("modern" if dark else "github-like")
                             + "body{margin:8px}svg{display:block;max-width:100%;height:auto}</style>"
                             + figure_themed_svg(spec,label=args["title"]))
            svg_labels = page.locator("svg").evaluate("""s => {
                const b=s.getBoundingClientRect();
                return {width:b.width,height:b.height,document_width:document.documentElement.scrollWidth,
                    labels:[...s.querySelectorAll('text')].map(t=>{
                        const r=t.getBoundingClientRect();
                        return {label:t.textContent,x:r.left-b.left,y:r.top-b.top,
                            right:r.right-b.left,bottom:r.bottom-b.top,font:parseFloat(getComputedStyle(t).fontSize)};
                    })};
            }""")
            assert svg_labels["width"] == width and svg_labels["height"] == 420,svg_labels
            page.set_content("<!doctype html><html lang=ja><meta charset=utf-8><style>"
                             + themelib.core_css("modern" if dark else "github-like")
                             + "body{margin:8px}</style><div id=spatial-plot></div>")
            page.add_script_tag(content=bundle)
            page.evaluate("(s)=>Plotly.newPlot('spatial-plot',s.data,s.layout,{displaylogo:false,responsive:false})",
                          spec)
            plotly_labels = page.locator("#spatial-plot .svg-container").evaluate("""e=>{
                const b=e.getBoundingClientRect();
                return {width:b.width,height:b.height,document_width:document.documentElement.scrollWidth,
                    labels:[...e.querySelectorAll('.gtitle,.xtick text,.ytick text,.xtitle,.ytitle,.legendtext')].map(t=>{
                        const r=t.getBoundingClientRect();
                        return {label:t.textContent,x:r.left-b.left,y:r.top-b.top,
                            right:r.right-b.left,bottom:r.bottom-b.top,font:parseFloat(getComputedStyle(t).fontSize)};
                    })};
            }""")
            for report in (svg_labels, plotly_labels):
                assert report["width"]==width and report["height"]==420,report
                assert report["document_width"]<=viewport,report
                assert all(t["font"]>=12 and min(t["x"],t["y"])>=-1
                           and t["right"]<=width+1 and t["bottom"]<=421 for t in report["labels"]),report
                shown = [t["label"] for t in report["labels"]]
                assert all(label in shown for label in expected),report
                for title in (args["x_title"], args["y_title"]):
                    label = next(t for t in report["labels"] if t["label"] == title)
                    assert not any(other is not label and
                                   min(label["right"],other["right"])-max(label["x"],other["x"])>1 and
                                   min(label["bottom"],other["bottom"])-max(label["y"],other["y"])>1
                                   for other in report["labels"]),report
            reports.append(dict(viewport_width=viewport,dark=dark,svg=svg_labels,plotly=plotly_labels))
        finally:
            page.close()
    (directory / "compact-spatial-observations.json").write_text(
        json.dumps(reports,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def check_compact_charts(browser, directory):
    """Use native bar/matrix geometry, not desktop SVG scaling."""
    from pswlib import theme as themelib
    from dragowing import fetch_plotly_js
    from test_figure_spacing import compact_chart_cases
    bundle = fetch_plotly_js()
    reports, failures = [], []
    for viewport, dark in product((320, 390, 1280), (False, True)):
        width = {320: 300, 390: 340, 1280: 500}[viewport]
        page = browser.new_page(viewport={"width": viewport, "height": 848},
                                color_scheme="dark" if dark else "light")
        try:
            prefix = ("<!doctype html><html lang=ja><meta charset=utf-8><style>"
                      + themelib.core_css("modern" if dark else "github-like")
                      + "body{margin:8px}svg{display:block;max-width:100%;height:auto}</style>")
            page.set_content(prefix + "<main><section id=compact-static></section><section id=compact-plot></section></main>")
            page.add_script_tag(content=bundle)
            cases = [*compact_chart_cases(), ("bar", dict(labels=["条件A", "条件B"], values=[-2, 1],
                      title="符号の縦棒", x_title="条件", y_title="値 [V]", value_suffix=" V"))]
            for kind, args in cases:
                spec = figure_fence_spec(json.dumps({"kind": kind, "args": {**args,
                    "width": width, "height": 420, "font_size": 14, "spacing": "narrow"}}, ensure_ascii=False))
                svg = figure_themed_svg(spec, label=args["title"])
                page.locator("#compact-static").evaluate("(e,s)=>{e.innerHTML=s}", svg)
                plotly_spec = _ink(json.loads(json.dumps(spec)), "#f6f8fa" if dark else "#1a1a1a")
                page.evaluate("(s)=>Plotly.newPlot('compact-plot',s.data,s.layout,{displaylogo:false,responsive:false})",
                              plotly_spec)
                selector = "text"
                observe = """(e,selector)=>{
                    const b=e.getBoundingClientRect();
                    return {width:b.width,height:b.height,document_width:document.documentElement.scrollWidth,
                        labels:[...e.querySelectorAll(selector)].filter(t=>t.textContent.trim()).map(t=>{
                            const r=t.getBoundingClientRect(), q=t.getBBox();
                            return {label:t.textContent,x:r.left-b.left,y:r.top-b.top,
                                right:r.right-b.left,bottom:r.bottom-b.top,font:parseFloat(getComputedStyle(t).fontSize),
                                glyph:[q.x,q.y,q.width,q.height]};
                        })};
                }"""
                static = page.locator("#compact-static svg").evaluate(observe, selector)
                plotted = page.locator("#compact-plot .svg-container").evaluate(observe,
                    ".gtitle,.xtitle,.ytitle,[class*=tick] text,.bartext,.cbtitle")
                trace = spec["data"][0]
                if kind == "bar":
                    # getBBox alone does not detect SVG clip-path hiding.
                    clipped = page.locator("#compact-static svg").evaluate("""(s, labels)=>
                        [...s.querySelectorAll('text')].filter(t=>labels.includes(t.textContent))
                            .filter(t=>t.closest('g[clip-path],g[style*="clip-path"]')).map(t=>t.textContent)
                    """, trace["text"])
                    assert not clipped, clipped
                expected = [args["title"]]
                if kind == "bar":
                    expected.extend([args["x_title"], args["y_title"], *args["labels"]])
                    expected.extend(trace["text"])
                else:
                    expected.extend(args["x"]); expected.extend(args["y"])
                    expected.extend(["0", "4"])
                for engine, report in (("static", static), ("plotly", plotted)):
                    labels = report["labels"]
                    names = [row["label"] for row in labels]
                    problems = []
                    if (report["width"], report["height"]) != (width, 420):
                        problems.append("native dimensions")
                    if report["document_width"] > viewport:
                        problems.append("document overflow")
                    invalid = [t for t in labels if t["font"] < 12 or min(t["x"], t["y"]) < -1
                               or t["right"] > width+1 or t["bottom"] > 421 or t["glyph"][2] <= 0]
                    if invalid: problems.append({"outside": invalid})
                    missing = [label for label in expected if label not in names]
                    if missing: problems.append({"missing": missing})
                    overlap = [(a["label"], b["label"]) for i, a in enumerate(labels)
                               for b in labels[i+1:] if min(a["right"], b["right"])-max(a["x"], b["x"]) > 1
                               and min(a["bottom"], b["bottom"])-max(a["y"], b["y"]) > 1]
                    if overlap: problems.append({"overlap": overlap})
                    if problems: failures.append(dict(viewport=viewport, dark=dark, title=args["title"],
                                                      engine=engine, problems=problems))
                assert page.locator("#compact-plot").evaluate("""(e,d)=>{
                    const actual=e.data[0];
                    return ["x","y","z","text","orientation","zmin","zmax","colorscale"].every(key=>
                        JSON.stringify(actual[key])===JSON.stringify(d[key]));
                }""", plotly_spec["data"][0]), args
                reports.append(dict(viewport_width=viewport, dark=dark, kind=kind, title=args["title"],
                                    svg=static, plotly=plotted))
        finally:
            page.close()
    (directory / "compact-chart-observations.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    assert not failures, failures


def check_spacing(browser, directory):
    """The native chart and its full text remain readable through the existing scroll surface."""
    from pswlib import parts as partslib, sources as sourceslib, theme as themelib
    from dragowing import fetch_plotly_js
    bundle = fetch_plotly_js()  # the existing verified pinned Plotly bytes
    cases = {
        "series": dict(series=[dict(name="観測値", x=[0, 1, 2], y=[0, None, 2]),
                                dict(name="比較値", x=[0, 1, 2], y=[2, 1, 0])],
                       title="表示の余白", x_title="時間 t (s)", y_title="位置 x (m)"),
        "plane": dict(series=[dict(name="C4", x=[1,0,-1,0,1], y=[0,1,0,-1,0],
                                  mode="lines+markers")], equal_axes=True,
                      title="複素平面", x_title="実部 Re", y_title="虚部 Im"),
        "bar": dict(labels=["東京都の長い日本語の申請名称", "短い比較対象"],
                    values=[101325, 448], orientation="h", title="行政申請の比較",
                    x_title="圧力 (Pa)", y_title="申請名称", value_suffix=" Pa"),
    }
    reports = []
    for width, dark in product((320, 1280), (False, True)):
        page = browser.new_page(viewport={"width": width, "height": 848},
                                color_scheme="dark" if dark else "light")
        plotly_page = browser.new_page(viewport={"width": width, "height": 848},
                                       color_scheme="dark" if dark else "light")
        try:
            plotly_page.set_content("<!doctype html><style>"+themelib.core_css("modern" if dark else "github-like")
                                    +"body{margin:8px}section{overflow:auto;max-width:100%}"
                                    "#spacing-plotly{width:700px;height:500px}</style>"
                                    "<section><div id=spacing-plotly></div></section>")
            plotly_page.add_script_tag(content=bundle)
            for name, args in cases.items():
                areas, plotly_areas = [], []
                for spacing in figure_spacing_options():
                    kind = "multi-series" if name in ("series", "plane") else name
                    record = json.dumps({"kind": kind, "args": {**args, "spacing": spacing}}, ensure_ascii=False)
                    spec = figure_fence_spec(record)
                    svg = figure_themed_svg(spec, label=args["title"])
                    fragment = partslib.scroll_html(svg, label=args["title"], kind="table", id="spacing-scroll")
                    page.set_content("<!doctype html><html lang=ja><meta charset=utf-8><style>"
                                     + themelib.core_css("modern" if dark else "github-like")
                                     + sourceslib.css_source("scroll.css")
                                     + "body{margin:8px}#spacing-scroll{max-height:none;overflow-y:hidden;scrollbar-gutter:auto}"
                                       "#spacing-scroll svg{display:block;max-width:none;height:auto}</style>"
                                     + fragment)
                    report = page.locator("#spacing-scroll svg").evaluate("""svg => {
                      const s = svg.getBoundingClientRect(), scroll = svg.closest('[data-ui-scroll]');
                      const labels = [...svg.querySelectorAll('text')].map(t => {
                        const r = t.getBoundingClientRect();
                        return {label:t.textContent, x:r.left-s.left, y:r.top-s.top,
                                right:r.right-s.left,bottom:r.bottom-s.top,font:parseFloat(getComputedStyle(t).fontSize)};
                      });
                      const initial = scroll.scrollLeft, maximum = scroll.scrollWidth - scroll.clientWidth;
                      scroll.scrollLeft = scroll.scrollWidth;
                      const reached = scroll.scrollLeft;
                      scroll.scrollLeft = initial;
                      return {width:s.width,height:s.height,labels,maximum,reached,
                              document_width:document.documentElement.scrollWidth};
                    }""")
                    # All text remains within the actual native canvas, at a readable size.
                    assert report["document_width"] <= width, report
                    assert abs(report["reached"] - report["maximum"]) < 2, report
                    assert all(row["font"] >= 12 and row["x"] >= -1 and row["y"] >= -1
                               and row["right"] <= report["width"]+1 and row["bottom"] <= report["height"]+1
                               for row in report["labels"]), report
                    texts = [row["label"] for row in report["labels"]]
                    for label in (args["title"], args["x_title"], args["y_title"]):
                        assert label in texts, (label, report)
                    if name == "series":
                        assert all(label in texts for label in ("観測値", "比較値"))
                    elif name == "plane":
                        # Compare actual marker centres; the enclosing chart need
                        # not be square. A repeated starting point is retained.
                        centers = page.locator("#spacing-scroll svg circle").evaluate_all(
                            """nodes=>nodes.map(n=>{const r=n.getBoundingClientRect();
                                return [r.x+r.width/2,r.y+r.height/2]})""")
                        assert len(centers) == 5 and centers[0] == centers[4], centers
                        dx=abs(centers[0][0]-centers[2][0]);dy=abs(centers[1][1]-centers[3][1])
                        assert dx>0 and abs(dx-dy)<0.1, centers
                        report["coordinate_scale"] = [dx,dy]
                    else:
                        assert all(label in texts for label in args["labels"]), report
                    # No axis title may overlap the visible tick or another label.
                    by_text = {row["label"]:row for row in report["labels"]}
                    for title in (args["x_title"], args["y_title"]):
                        label = by_text[title]
                        assert not any(other is not label and
                                       min(label["right"], other["right"])-max(label["x"], other["x"]) > 1 and
                                       min(label["bottom"], other["bottom"])-max(label["y"], other["y"]) > 1
                                       for other in report["labels"]), report
                    # Plotly and static share the native numerical input; measure actual rect from SVG.
                    native = figure_svg(spec).decode()
                    rect = re.search(r'<clipPath[^>]*><rect x="[^"]+" y="[^"]+" width="([^"]+)" height="([^"]+)"', native)
                    area = float(rect[1]) * float(rect[2])
                    areas.append(area)
                    # Project the exact same numerical layout via Plotly. Force
                    # native size in the test, then check its actual text boxes.
                    plotly_spec = _ink(json.loads(json.dumps(spec)), "#f6f8fa" if dark else "#1a1a1a")
                    plotly_spec["layout"].update(width=700, height=500)
                    plotly_page.evaluate("(s)=>Plotly.newPlot('spacing-plotly',s.data,s.layout,{displaylogo:false,responsive:false})",
                                         plotly_spec)
                    plotly_report = plotly_page.locator("#spacing-plotly").evaluate("""e=>{
                      const b=e.getBoundingClientRect();
                      return {area:e._fullLayout._size.w*e._fullLayout._size.h,
                              labels:[...e.querySelectorAll('.xtick text,.ytick text,.xtitle,.ytitle,.legendtext,.bartext')].map(t=>{
                                const r=t.getBoundingClientRect();
                                return {label:t.textContent,x:r.left-b.left,y:r.top-b.top,right:r.right-b.left,
                                        bottom:r.bottom-b.top,font:parseFloat(getComputedStyle(t).fontSize)};
                              })};
                    }""")
                    assert all(row["font"] >= 12 and row["x"] >= -1 and row["y"] >= -1
                               and row["right"] <= 701 and row["bottom"] <= 501
                               for row in plotly_report["labels"]), plotly_report
                    shown = [row["label"] for row in plotly_report["labels"]]
                    assert args["x_title"] in shown and args["y_title"] in shown, plotly_report
                    expected = ("観測値", "比較値") if name == "series" else (
                        () if name == "plane" else (*args["labels"], "101325 Pa", "448 Pa"))
                    assert all(value in shown for value in expected), plotly_report
                    if name == "plane":
                        centers = plotly_page.locator("#spacing-plotly .scatterlayer .point").evaluate_all(
                            """nodes=>nodes.map(n=>{const r=n.getBoundingClientRect();
                                return [r.x+r.width/2,r.y+r.height/2]})""")
                        assert len(centers) == 5 and centers[0] == centers[4], centers
                        dx=abs(centers[0][0]-centers[2][0]);dy=abs(centers[1][1]-centers[3][1])
                        assert dx>0 and abs(dx-dy)<0.1, centers
                        assert plotly_page.locator("#spacing-plotly").evaluate(
                            "e=>e.data[0].x.length===5 && e.data[0].x[4]===1 && e.data[0].y[4]===0")
                        plotly_report["coordinate_scale"] = [dx,dy]
                    plotly_areas.append(plotly_report["area"])
                    reports.append(dict(viewport_width=width,dark=dark,kind=name,spacing=spacing,plot_area=area,
                                        plotly=plotly_report,**report))
                assert areas[0] > areas[1] > areas[2], (name, areas)
                assert plotly_areas[0] > plotly_areas[1] > plotly_areas[2], (name, plotly_areas)
        finally:
            page.close()
            plotly_page.close()
    (directory / "figure-spacing-observations.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2)+"\n",
                                                              encoding="utf-8")



def capture(directory):
    with sync_playwright() as pw:
        found = find_browser("chromium", pw.chromium.executable_path)
        assert found["source"] != "missing", found
        browser = pw.chromium.launch(timeout=20000, args=["--enable-unsafe-swiftshader"],
                                     **({"executable_path": found["path"]} if found["path"] else {}))
        try:
            fixture_sources = {}
            for dark in (False, True):
                suffix = "-dark" if dark else ""
                for profile, width, height in (("desktop", 1280, 720), ("mobile", 320, 848)):
                    name = profile + suffix
                    columns = 1 if profile == "mobile" else 2
                    render_width = max(MIN_RENDER_WIDTH,
                        (width - 2 * BODY_MARGIN - (columns - 1) * COLUMN_GAP) // columns)
                    assert all(n > 0 and n % GRID == 0 for n in (width, height, render_width, RENDER_HEIGHT))
                    # Same theme and native render width define the same source.
                    # Keep separate browser pages and observations per viewport.
                    fixture_key = dark, render_width
                    if fixture_key not in fixture_sources:
                        html = directory / (f"fixture{suffix}.html" if profile == "desktop"
                                            else f"fixture-mobile{suffix}.html")
                        html.write_text(fixture(dark, render_width), encoding="utf-8")
                        fixture_sources[fixture_key] = html
                    html = fixture_sources[fixture_key]
                    page = browser.new_page(viewport={"width": width, "height": height},
                                            color_scheme="dark" if dark else "light")
                    page.set_default_timeout(10000)
                    report = {"width": width, "height": height, "render_width": render_width,
                              "design_grid": GRID, "render_height": RENDER_HEIGHT,
                              "label_size": LABEL_SIZE, "title_size": TITLE_SIZE,
                              "dark": dark, "browser": browser.version,
                              "fixture_source": html.name,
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
            check_review(browser, directory)
            check_scrub(browser, directory)
            check_steps(browser, directory)
            check_themes(browser, directory)
            check_native_graph(browser, directory)
            check_spacing(browser, directory)
            check_compact_series(browser, directory)
            check_compact_spatial(browser, directory)
            check_compact_charts(browser, directory)
            check_spatial(browser, directory)
        finally:
            browser.close()


if __name__ == "__main__":
    capture(Path(sys.argv[1]))
