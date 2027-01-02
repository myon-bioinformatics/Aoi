"""Static script-element observation and 🧼 hygiene facts (CSS, HTML, inline modules). Counts only; no verdict."""
import json
import subprocess
import sys
from pathlib import Path

import blueprobe

ROOT = Path(__file__).resolve().parents[1]
HTML = """<!doctype html>
<script src="app.js"></script>
<script src="app.js" defer></script>
<script nomodule src="legacy.js"></script>
<script type="application/ld+json">{"@type":"WebPage"}</script>
<script>window.ready = 1;</script>
"""


def test_scripts_observe_counts_inline_bytes_and_duplicate_src():
    report = blueprobe.scripts.observe(HTML)
    assert report["schema"] == "blueprobe-dom-scripts/1"
    assert report["scripts"] == 5
    assert report["external"] == 3
    assert report["inline"] == 2
    assert report["inline_bytes"] == len('{"@type":"WebPage"}'.encode()) + len("window.ready = 1;".encode())
    assert report["duplicate_src_extra"] == 1
    assert report["duplicates"] == [{"src": "app.js", "count": 2, "extra": 1, "indexes": [0, 1]}]
    assert report["records"][1]["defer"] is True
    assert report["records"][2]["nomodule"] is True
    assert report["records"][3]["type"] == "application/ld+json"
    assert report["records"][4]["inline"] is True
    assert "unused" not in report


def test_scripts_observe_empty_and_rejects_bad_limits():
    empty = blueprobe.scripts.observe("<p>no script</p>")
    assert empty["status"] == "empty" and empty["scripts"] == 0
    try:
        blueprobe.scripts.observe(HTML, max_records=0)
    except ValueError:
        pass
    else:
        raise AssertionError("max_records 0 must fail")


def test_scripts_cli_json(tmp_path):
    page = tmp_path / "page.html"
    page.write_text(HTML, encoding="utf-8")
    ran = subprocess.run(
        [sys.executable, "-S", str(ROOT / "blueprobe.py"), "scripts", str(page), "--format", "json"],
        check=False, capture_output=True, text=True,
    )
    assert ran.returncode == 0, ran.stderr
    report = json.loads(ran.stdout)
    assert report["duplicate_src_extra"] == 1


def test_scripts_cli_capture_relocation_and_stale_digest(tmp_path):
    import hashlib

    html = HTML + '<script>const label = "日本語";</script>'
    digest = hashlib.sha256(html.encode("utf-8")).hexdigest()
    capture = {"schema": "btk-browser-dom/1", "source_kind": "dom",
               "url": "https://example.invalid/page", "html": html,
               "html_sha256": digest}
    plain = tmp_path / "baseline.html"
    plain.write_text(html, encoding="utf-8")
    moved = tmp_path / "移設"
    moved.mkdir()
    path = moved / "renamed.json"

    def run(target, cwd):
        return subprocess.run(
            [sys.executable, "-S", str(ROOT / "blueprobe.py"), "scripts",
             str(target), "--format", "json"],
            cwd=cwd, check=False, capture_output=True, text=True,
        )

    baseline = run(plain.name, tmp_path)
    assert baseline.returncode == 0, baseline.stderr
    expected = json.loads(baseline.stdout)
    assert expected["source_sha256"] == digest
    assert expected["scripts"] == 6
    assert expected["inline_bytes"] == (
        len('{"@type":"WebPage"}'.encode()) + len("window.ready = 1;".encode())
        + len('const label = "日本語";'.encode("utf-8"))
    )

    path.write_text(json.dumps(capture, ensure_ascii=False), encoding="utf-8")
    observed = run(path.name, moved)
    assert observed.returncode == 0, observed.stderr
    assert json.loads(observed.stdout) == expected

    # Removing a script is valid HTML, but not the recorded browser DOM.
    removed = html.replace('<script src="app.js"></script>\n', "", 1)
    assert removed != html
    for changed in ({**capture, "html": removed},
                    {key: value for key, value in capture.items() if key != "html_sha256"}):
        path.write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
        rejected = run(path.name, moved)
        assert rejected.returncode == 2, rejected.stderr
        assert rejected.stdout == ""
        assert "html_sha256" in rejected.stderr

    # A new observation with its own digest is a valid removal, not an unused-script verdict.
    fresh_digest = hashlib.sha256(removed.encode("utf-8")).hexdigest()
    path.write_text(json.dumps({**capture, "html": removed, "html_sha256": fresh_digest},
                               ensure_ascii=False), encoding="utf-8")
    fresh = run(path.name, moved)
    assert fresh.returncode == 0, fresh.stderr
    report = json.loads(fresh.stdout)
    assert report["source_sha256"] == fresh_digest
    assert report["scripts"] == 5 and report["duplicate_src_extra"] == 0
    assert "unused" not in report


def test_scripts_truncated_records_keep_observation_distinct_from_verdict():
    complete = blueprobe.scripts.observe(HTML)
    partial = blueprobe.scripts.observe(HTML, max_records=1)
    assert partial["status"] == "truncated"
    assert partial["complete"] is False
    assert partial["omitted_records"] == 4
    assert partial["records"] == complete["records"][:1]
    for key in ("source_sha256", "scripts", "inline", "external",
                "inline_bytes", "duplicates", "duplicate_src_extra"):
        assert partial[key] == complete[key]


# 🧼 hygiene (#737): CSS duplicates / @layer overlap, HTML title-landmark-image-head facts, inline module helpers.
HYGIENE = """<!doctype html><html><head><title> 🦊 </title>
<meta name="description" content="d"><meta property="og:title" content="t"><meta name="twitter:card" content="s">
<link rel="canonical" href="/"><meta name="theme-color" content="#000">
<style>.a{color:red}.b,:is(.c,.d){x:1 !important}@keyframes dw-0-x{from{left:0%}to{left:8%}}@layer base{.a{color:blue}}</style>
<style>/* .z{} */.a{color:green}@media (min-width:8px){.e{x:1}.e{y:2}}@keyframes dw-1-x{from{left:0%}to{left:8%}}
@keyframes dw-0-x{from{left:1%}}@layer x, y;.s{content:"{"}</style>
<template><style>.a{}</style><button>t</button></template></head>
<body><header></header><main></main><footer></footer><footer></footer>
<button>x</button><button type="button">y</button><a title="#">h</a><span title="https://x.test/a">u</span><b title="see #2">t</b>
<img src="a.png" alt=""><img src="b.png" width="8" height="8" loading="lazy" decoding="async" alt="b"><img src="c.png">
<script type="module">function fmt(x) { return x }
const clamp = (a) => a; el.style.setProperty('--gaze-x', x / 2); // http://not-a-comment-start
</script>
<script type="module">export function fmt(y) {}
el.style.setProperty("--gaze-y", (y).toFixed(3)); el.style.setProperty('--z', Math.round(z) + 'px');</script>
<script>function fmt() {}</script></body></html>"""


def test_css_hygiene_duplicates_keyframes_and_layer_overlap():
    report = blueprobe.observe_css_hygiene(HYGIENE)
    assert report["schema"] == "blueprobe-css-hygiene/1" and report["scope"] == "inline-style-elements"
    assert report["sheets"] == 2 and report["complete"] is True  # template <style> skipped
    assert report["duplicate_selectors"] == [
        {"selector": ".a", "context": [], "count": 2, "sheets": [0, 1]},
        {"selector": ".e", "context": ["@media (min-width:8px)"], "count": 2, "sheets": [1, 1]},
    ]
    assert report["duplicate_selector_extra"] == 2
    by_name = [row for row in report["duplicate_keyframes"] if row["by"] == "name"]
    by_content = [row for row in report["duplicate_keyframes"] if row["by"] == "content"]
    assert by_name == [{"by": "name", "key": "dw-0-x", "count": 2, "sheets": [0, 1], "distinct_bodies": 2}]
    assert by_content[0]["names"] == ["dw-0-x", "dw-1-x"] and len(by_content[0]["key"]) == 64
    assert report["layer_overlaps"] == [{"selector": ".a", "unlayered_sheets": [0, 1], "layers": ["base"]}]
    assert [row["important"] for row in report["records"]] == [1, 0]
    assert [row["rules"] for row in report["records"]] == [3, 4]
    assert "verdict" not in report and "ok" not in report


def test_css_hygiene_plain_stylesheet_and_unbalanced_input():
    sheet = blueprobe.observe_css_hygiene(".x{a:1}\n.x{b:2}")
    assert sheet["scope"] == "stylesheet-text" and sheet["duplicate_selectors"][0]["sheets"] == [0, 0]
    broken = blueprobe.observe_css_hygiene(".x{a:1")
    assert broken["unbalanced"] == 1 and broken["complete"] is False
    assert blueprobe.observe_css_hygiene("<p>none</p>")["status"] == "empty"

    for css in (
        "@media (min-width:8px){.x{a:1}}",
        "@layer a{@supports(display:grid){.x{display:grid}}}",
        '.x{content:"}"}',
    ):
        assert blueprobe.observe_css_hygiene(css)["complete"] is True, css
    for css in (
        "@media (min-width:8px){.x{a:1}",
        "@layer a{",
        "@layer a{@supports(display:grid){.x{display:grid}}",
        ".x{a:1}}",
        "}",
    ):
        report = blueprobe.observe_css_hygiene(css)
        assert report["unbalanced"] > 0 and report["complete"] is False, css



def test_css_hygiene_keyframe_identity_preserves_source():
    import hashlib

    for first, second in (
        ('from{content:"a  b"}', 'from{content:"a b"}'),
        ('from{content:"a/*literal*/b"}', 'from{content:"ab"}'),
        ('from{content:"a/*}*/b"}', 'from{content:"ab"}'),
        ('from{width:1/**/px}', 'from{width:1px}'),
        ('from{left:0% /* note */}', 'from{left:0% }'),
        ('from{left:0%}', 'from{ left:0%}'),
    ):
        css = f"@keyframes a{{{first}}}@keyframes b{{{second}}}@keyframes a{{{second}}}"
        report = blueprobe.observe_css_hygiene(css)
        assert report["complete"] is True, css
        by_name = [row for row in report["duplicate_keyframes"] if row["by"] == "name"]
        by_content = [row for row in report["duplicate_keyframes"] if row["by"] == "content"]
        assert by_name[0]["distinct_bodies"] == 2, css
        assert len(by_content) == 1 and by_content[0]["count"] == 2, css
        assert by_content[0]["names"] == ["a", "b"], css
        assert by_content[0]["key"] == hashlib.sha256(second.encode("utf-8")).hexdigest()


def test_html_hygiene_titles_landmarks_buttons_images_and_head():
    report = blueprobe.observe_html_hygiene(HYGIENE)
    assert report["schema"] == "blueprobe-html-hygiene/1"
    assert report["titles"] == [{"chars": 1, "whitespace_only": False, "emoji_only": True}]
    assert report["landmarks"] == {"header": 1, "nav": 0, "main": 1, "footer": 2}
    assert report["buttons"] == 2 and report["buttons_without_type"] == 1  # template button skipped
    assert report["url_titles"] == 2  # "#" and the absolute URL; prose with "#2" is not a URL
    assert [row["title"] for row in report["records"] if row["kind"] == "url-title"] == ["#", "https://x.test/a"]
    assert report["images"] == {"total": 3, "missing_width": 2, "missing_height": 2, "loading_lazy": 1,
                                "decoding_async": 1, "alt_empty": 1, "alt_missing": 1}
    assert report["head"] == {"canonical": 1, "description": 1, "og:title": 1, "theme-color": 1, "twitter:card": 1}
    blank = blueprobe.observe_html_hygiene("<title>  </title>")
    assert blank["titles"] == [{"chars": 0, "whitespace_only": True, "emoji_only": False}]


def test_inline_scripts_duplicate_module_helpers_and_unrounded_custom_properties():
    report = blueprobe.observe_inline_scripts(HYGIENE)
    assert report["module_scripts"] == 2
    assert report["duplicate_helpers"] == [{"name": "fmt", "count": 2, "scripts": [0, 1]}]  # classic script not counted
    assert report["set_property_calls"] == 3 and report["set_property_unrounded"] == 1
    assert [(row["property"], row["rounded"]) for row in report["records"]] == [
        ("--gaze-x", False), ("--gaze-y", True), ("--z", True)]
    assert report["records"][0]["value"] == "x / 2"


def test_hygiene_inline_event_handlers_and_device_access_references():
    # BlueProbe #208: a workshop page must not grow inline handlers or camera/mic references unnoticed.
    page = """<!doctype html><body>
    <button type="button" onclick="go()" onpointerdown="drag()">x</button>
    <div onload="boot()" data-onclick="not-a-handler" once="not-a-handler"></div>
    <template><button onclick="skip()">t</button></template>
    <script type="module">const s = await navigator.mediaDevices.getUserMedia({video: true});
    const rec = new MediaRecorder(s); // getDisplayMedia stays a comment
    </script>
    <script>const SR = window.SpeechRecognition || window.webkitSpeechRecognition;</script>
    <script src="app.js"></script>
    <script type="application/json">{"api": "getUserMedia"}</script>
    </body>"""
    html = blueprobe.observe_html_hygiene(page)
    assert html["inline_event_handlers"] == 3  # template handler skipped, data-onclick/once are not handlers
    assert [(row["tag"], row["attribute"]) for row in html["records"]
            if row["kind"] == "inline-event-handler"] == [
        ("button", "onclick"), ("button", "onpointerdown"), ("div", "onload")]
    scripts = blueprobe.observe_inline_scripts(page)
    assert scripts["device_access_references"] == {
        "getUserMedia": 1, "mediaDevices": 1, "MediaRecorder": 1,
        "SpeechRecognition": 1, "webkitSpeechRecognition": 1}
    assert [(row["script"], row["api"]) for row in scripts["records"]
            if row["kind"] == "device-access-reference"] == [
        (0, "getUserMedia"), (0, "mediaDevices"), (0, "MediaRecorder"),
        (1, "SpeechRecognition"), (1, "webkitSpeechRecognition")]
    clean = blueprobe.observe_html_hygiene(HYGIENE)
    assert clean["inline_event_handlers"] == 0
    assert blueprobe.observe_inline_scripts(HYGIENE)["device_access_references"] == {}


def test_hygiene_external_subresources_by_origin():
    # BlueProbe #208: a new CDN dependency (e.g. a tracking runtime) must be visible statically.
    page = """<head><link rel="stylesheet" href="https://CDN.example.test/lib.css">
    <link rel="canonical" href="https://example.test/page"></head><body>
    <script src="//cdn.example.test/runtime.js"></script>
    <script src="app.js"></script>
    <img src="data:image/png;base64,AAAA" srcset="local.png 1x, https://img.example.test/a.png 2x">
    <video poster="https://img.example.test/p.jpg"></video>
    <a href="https://elsewhere.example.test/">navigation is not a subresource</a>
    <template><script src="https://skip.example.test/x.js"></script></template></body>"""
    report = blueprobe.observe_html_hygiene(page)
    assert report["external_subresources"] == 4
    assert report["external_subresource_origins"] == {
        "//cdn.example.test": 1, "https://cdn.example.test": 1, "https://img.example.test": 2}
    assert [(row["tag"], row["attribute"], row["origin"]) for row in report["records"]
            if row["kind"] == "external-subresource"] == [
        ("link", "href", "https://cdn.example.test"),
        ("script", "src", "//cdn.example.test"),
        ("img", "srcset", "https://img.example.test"),
        ("video", "poster", "https://img.example.test")]
    assert report["complete"] is True and report["omitted_records"] == 0
    clean = blueprobe.observe_html_hygiene(HYGIENE)
    assert clean["external_subresources"] == 0 and clean["external_subresource_origins"] == {}


def test_hygiene_autoplay_media_is_observed_statically():
    # BlueProbe #208 / parent #907: camera use is explicit-only and raw video is not
    # displayed, so a live-preview-shaped autoplay element must be visible statically.
    page = """<body>
    <video autoplay muted playsinline></video>
    <video controls src="clip.mp4"></video>
    <audio AUTOPLAY="false"></audio>
    <template><video autoplay></video></template></body>"""
    report = blueprobe.observe_html_hygiene(page)
    assert report["autoplay_media"] == 2
    assert report["autoplay_media_by_tag"] == {"audio": 1, "video": 1}
    assert [(row["tag"], row["muted"], row["playsinline"]) for row in report["records"]
            if row["kind"] == "autoplay-media"] == [("video", True, True), ("audio", False, False)]
    assert report["complete"] is True and report["omitted_records"] == 0
    clean = blueprobe.observe_html_hygiene(HYGIENE)
    assert clean["autoplay_media"] == 0 and clean["autoplay_media_by_tag"] == {}


def test_hygiene_inline_styles_and_duplicate_style_elements():
    # BlueProbe #208: duplicated CSS in a generated page must be visible statically.
    page = """<head><style>.a{color:red}</style><style> .a{color:red} </style>
    <style>.b{margin:0}</style><style></style></head><body>
    <div style="color:red"></div><p style="  "></p><span STYLE="margin:0"></span>
    <template><div style="x:1"></div><style>.a{color:red}</style></template></body>"""
    report = blueprobe.observe_html_hygiene(page)
    assert report["inline_style_attributes"] == 2  # blank and template styles skipped
    assert report["style_elements"] == 4
    assert report["duplicate_style_elements"] == 1  # exact text repeat, template copy skipped
    assert [(row["kind"], row.get("tag"), row["chars"]) for row in report["records"]] == [
        ("duplicate-style-element", None, 13), ("inline-style", "div", 9),
        ("inline-style", "span", 8)]
    assert report["complete"] is True and report["omitted_records"] == 0
    clean = blueprobe.observe_html_hygiene(HYGIENE)
    assert clean["inline_style_attributes"] == 0 and clean["duplicate_style_elements"] == 0


def test_hygiene_rejects_bad_limits_and_cli_reports_parts(tmp_path):
    for observe in (blueprobe.observe_css_hygiene, blueprobe.observe_html_hygiene, blueprobe.observe_inline_scripts):
        try:
            observe(HYGIENE, max_records=0)
        except ValueError:
            pass
        else:
            raise AssertionError("max_records=0 accepted")
    truncated = blueprobe.observe_inline_scripts(HYGIENE, max_records=1)
    assert truncated["status"] == "truncated" and truncated["omitted_records"] == 2
    page = tmp_path / "page.html"
    page.write_text(HYGIENE, encoding="utf-8")
    result = subprocess.run([sys.executable, str(ROOT / "blueprobe.py"), "hygiene", str(page), "--part", "css",
                             "--part", "scripts"], capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    assert sorted(report) == ["css", "scripts"]
    assert report["css"]["duplicate_selector_extra"] == 2
    assert blueprobe.hygiene.observe_html is blueprobe.observe_html_hygiene


def test_hygiene_compare_reports_counter_deltas_and_increases():
    # BlueProbe #208: "violations must not increase" needs a mechanical before/after delta.
    before = '<head><style>.a{}</style></head><body><button type="button">x</button></body>'
    after = ('<head><style>.a{}</style><style>.a{}</style>'
             '<script src="https://cdn.example.test/x.js"></script></head><body>'
             '<button onclick="go()" style="left:1%">x</button>'
             '<script>navigator.mediaDevices.getUserMedia({})</script></body>')
    report = blueprobe.compare_hygiene(before, after)
    assert report["schema"] == "blueprobe-hygiene-compare/1"
    assert report["counters"]["inline_event_handlers"] == {"before": 0, "after": 1, "delta": 1}
    assert report["counters"]["duplicate_style_elements"]["delta"] == 1
    assert report["counters"]["device:getUserMedia"] == {"before": 0, "after": 1, "delta": 1}
    assert report["counters"]["origin:https://cdn.example.test"]["delta"] == 1
    assert report["counters"]["autoplay_media"] == {"before": 0, "after": 0, "delta": 0}
    assert set(report["increased"]) == {
        "buttons_without_type", "inline_event_handlers", "inline_style_attributes",
        "duplicate_style_elements", "external_subresources",
        "origin:https://cdn.example.test", "device:getUserMedia", "device:mediaDevices"}
    same = blueprobe.compare_hygiene(before, before)
    assert same["increased"] == [] and all(row["delta"] == 0 for row in same["counters"].values())
    assert blueprobe.hygiene.compare is blueprobe.compare_hygiene


def test_hygiene_cli_comparison_option_is_not_silently_ignored(tmp_path):
    before = tmp_path / "before.html"
    after = tmp_path / "after.html"
    before.write_text('<button type="button">x</button>', encoding="utf-8")
    after.write_text('<button onclick="go()">x</button>', encoding="utf-8")
    command = [sys.executable, "-S", str(ROOT / "blueprobe.py")]
    for args in (
        ["references", str(after)],
        ["structure", str(before), str(after)],
        ["assets", str(after), "--url", "https://example.test/"],
        ["scripts", str(after)],
        ["hygiene", str(after), "--part", "css"],
    ):
        result = subprocess.run(
            [*command, *args, "--against", str(before)],
            capture_output=True, text=True, timeout=15, check=False,
        )
        assert result.returncode == 2, (args, result.stdout, result.stderr)
        assert "--against" in result.stderr
        assert not result.stdout
    result = subprocess.run(
        [*command, "hygiene", str(after), "--against", str(before)],
        capture_output=True, text=True, timeout=15, check=True,
    )
    assert json.loads(result.stdout) == blueprobe.compare_hygiene(
        before.read_text(encoding="utf-8"), after.read_text(encoding="utf-8")
    )


def test_nano_harness_canonical_pytest_plugin_receipts(tmp_path):
    import os

    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    sample = tmp_path / "test_receipt.py"
    sample.write_text(
        "import os\ndef test_first(): pass\ndef test_second():\n"
        "    assert os.environ['SAMPLE_FAIL'] == '0'\n", encoding="utf-8"
    )
    for failure in (0, 1):
        receipt = tmp_path / f"receipt-{failure}.json"
        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                   RECEIPT_PATH=str(receipt), SAMPLE_FAIL=str(failure))
        ran = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p",
             "scripts.nano_observation.run", sample.name],
            cwd=tmp_path, env=env, capture_output=True, text=True, check=False,
        )
        assert ran.returncode == failure, ran.stdout + ran.stderr
        names = ["test_receipt.py::test_first", "test_receipt.py::test_second"]
        expected = {"nodeids": names, "plugins": [], "config": "pytest.ini",
                    "exitstatus": failure, "phases": [
                        [name, phase, "failed" if failure and name == names[1]
                         and phase == "call" else "passed"]
                        for name in names for phase in ("setup", "call", "teardown")]}
        assert receipt.read_bytes() == json.dumps(expected, sort_keys=True).encode()


def test_nano_harness_output_parity_command(tmp_path):
    import os

    page = tmp_path / "tests/cases/pages/sample.json"
    page.parent.mkdir(parents=True)
    html = "<h1>Example</h1><button aria-label='Save'>Save</button>"
    url = "https://example.invalid/"
    page.write_text(json.dumps({"html": html, "url": url}), encoding="utf-8")
    cmd = [sys.executable, str(ROOT / "scripts/nano_observation/run.py"), "--output-parity"]
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONUTF8="1")
    ran = subprocess.run(cmd, cwd=tmp_path, env=env, capture_output=True, check=False)
    assert ran.returncode == 0, ran.stderr
    expected = [
        {"input": str(Path("tests/cases/pages/sample.json")), "observer": label,
         "output": module.observe(html, url)}
        for label, module in (("accessible_names", blueprobe.names),
                              ("emoji_observations", blueprobe.emoji),
                              ("heading_observations", blueprobe.headings))
    ]
    assert ran.stdout.decode().splitlines() == [
        json.dumps(expected, sort_keys=True, ensure_ascii=False, allow_nan=False)]
    page.write_text("{}", encoding="utf-8")
    rejected = subprocess.run(cmd, cwd=tmp_path, env=env, capture_output=True, check=False)
    assert rejected.returncode == 1
    assert b"RuntimeError: missing html in " in rejected.stderr
