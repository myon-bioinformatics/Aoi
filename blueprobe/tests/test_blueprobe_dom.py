"""🧩 DOM pattern table, selector grammar and document classification (docs/dom-patterns.md). No network.

- patterns: the generic pattern registry, HtmlTree selectors and the explicit NPB presets (probelib.npb_patterns).
- classification: hand-written fixtures for structures the original presets did not cover.
"""

import hashlib
import json

import pytest

import blueprobe
from pathlib import Path
from probelib import load_cli_args
from blueprobe import HtmlSource, HtmlTree, classify_document, detect_pattern


# ──── patterns ────────────────────────────────────────────────────

def test_dom_patterns_shim_is_gone():
    import importlib.util

    assert importlib.util.find_spec("dom_patterns") is None
    assert blueprobe.SCHEMA == "blueprobe-dom-patterns/1"


@pytest.mark.parametrize("selector", ["li + li", "li ~ li", "li:nth-child(2)", "[class^='foo']", "li:not(.a)", "a, b"])
def test_html_tree_rejects_selectors_outside_the_supported_grammar(selector):
    with pytest.raises(ValueError, match="unsupported selector"):
        HtmlTree("<ul><li class='a'>1</li><li class='b'>2</li></ul>").css(selector)


@pytest.mark.parametrize("html,tag,attribute,values", [
    ('<input autocomplete="off" autocomplete="off">', "input", "autocomplete", ["off", "off"]),
    ('<INPUT AUTOCOMPLETE=on autocomplete=off>', "input", "autocomplete", ["on", "off"]),
    ('<button data-action="first" data-action="second">Send</button>', "button", "data-action", ["first", "second"]),
    ('<input disabled disabled="">', "input", "disabled", [None, ""]),
    ('<input disabled DISABLED="disabled"/>', "input", "disabled", [None, "disabled"]),
    ('<path stroke="red" STROKE="blue" />', "path", "stroke", ["red", "blue"]),
    ('<input value="a&amp;b" value="a&#38;b">', "input", "value", ["a&b", "a&b"]),
    ('<section class=one CLASS=two class=three></section>', "section", "class", ["one", "two", "three"]),
])
def test_html_tree_observes_duplicate_attributes(html, tag, attribute, values, no_network):
    tree = HtmlTree(html)
    assert tree.duplicate_attributes == [
        {"tag": tag, "attribute": attribute, "values": values, "line": 1, "column": 0},
    ]
    # Observation must not change existing selector/dictionary behavior.
    node = tree.css_first(f"{tag}[{attribute}]")
    assert node is not None and node.attributes[attribute] == values[-1]


def test_html_tree_duplicate_attributes_keep_source_positions_and_order(no_network):
    tree = HtmlTree(
        '\n<div data-z="one" class="a" CLASS="b" DATA-Z="two">\n'
        '  <input\n    disabled disabled/>\n'
        '</div>\n<div id="a" ID="b"></div>'
    )
    assert tree.duplicate_attributes == [
        {"tag": "div", "attribute": "data-z", "values": ["one", "two"], "line": 2, "column": 0},
        {"tag": "div", "attribute": "class", "values": ["a", "b"], "line": 2, "column": 0},
        {"tag": "input", "attribute": "disabled", "values": [None, None], "line": 3, "column": 2},
        {"tag": "div", "attribute": "id", "values": ["a", "b"], "line": 6, "column": 0},
    ]
    assert tree.css_first("div > input[disabled]") is not None
    assert tree.css_first("#b") is not None
    assert HtmlTree("<input disabled>").duplicate_attributes == []


@pytest.mark.parametrize("html", [
    "",
    '<input autocomplete="off"><input autocomplete="off"/>',
    '<input autocomplete="off" autocapitalize="off">',
    '<!-- <input autocomplete="off" autocomplete="off"> -->',
    '<script>const sample = \'<input a="x" a="y">\';</script>',
    '<style>p::after { content: \'<input a="x" a="y">\'; }</style>',
    '<div data-example=\'<input a="x" a="y">\'></div>',
    '&lt;input a="x" a="y"&gt;',
])
def test_html_tree_duplicate_attributes_ignore_text_and_separate_elements(html, no_network):
    assert HtmlTree(html).duplicate_attributes == []


def test_list_patterns_and_categories_structure():
    patterns = blueprobe.list_patterns()
    assert isinstance(patterns, list)
    assert len(patterns) >= 8
    keys = [p["key"] for p in patterns]
    assert "github_readme" in keys
    assert "article_body" in keys
    assert "documentation_main" in keys
    assert "portfolio_profile" in keys
    assert "reader_page" in keys
    assert "npb_calendar" not in keys
    assert "npb_linescore" not in keys
    assert "generic_main" in keys

    for p in patterns:
        assert set(p.keys()) >= {"key", "label", "category", "selector", "description", "example_sites"}

    categories = blueprobe.list_categories()
    cat_keys = [c["key"] for c in categories]
    assert "repository_readme" in cat_keys
    assert "portfolio_bio" in cat_keys


def test_get_pattern_valid_and_invalid():
    readme_pattern = blueprobe.get_pattern("github_readme")
    assert readme_pattern["key"] == "github_readme"
    assert readme_pattern["category"] == "repository_readme"
    assert readme_pattern["selector"] == "article.markdown-body, .markdown-body"

    portfolio_pattern = blueprobe.get_pattern("PORTFOLIO_PROFILE")
    assert portfolio_pattern["key"] == "portfolio_profile"

    with pytest.raises(ValueError, match="unknown pattern key"):
        blueprobe.get_pattern("invalid_pattern_xyz")

    with pytest.raises(ValueError, match="must be a non-empty string"):
        blueprobe.get_pattern("")


def test_html_source_initialization_with_pattern():
    source = HtmlSource(pattern="github_readme")
    assert source.pattern == "github_readme"
    assert source.selector == "article.markdown-body, .markdown-body"

    override_source = HtmlSource(pattern="github_readme", selector="main")
    assert override_source.pattern == "github_readme"
    assert override_source.selector == "main"


def test_detect_pattern_classifies_github_readme():
    html = """
    <html>
      <body>
        <header>Header</header>
        <article class="markdown-body">
          <h1>Project Title</h1>
          <p>Description text for repo</p>
        </article>
      </body>
    </html>
    """
    matches = blueprobe.detect_pattern(html)
    assert matches
    top_match = matches[0]
    assert top_match["pattern"]["key"] == "github_readme"
    assert top_match["matched_nodes"] >= 1


def test_detect_pattern_classifies_portfolio_profile():
    html = """
    <html>
      <body>
        <nav>Navigation</nav>
        <section id="about" class="profile">
          <h2>About Me</h2>
          <p>Software Engineer & Portfolio Bio</p>
        </section>
      </body>
    </html>
    """
    matches = blueprobe.detect_pattern(html)
    assert matches
    top_match = matches[0]
    assert top_match["pattern"]["key"] == "portfolio_profile"


def test_detect_pattern_classifies_documentation_main():
    html = """
    <html>
      <body>
        <aside>Sidebar</aside>
        <main class="docs-content">
          <h1>API Documentation</h1>
          <p>Endpoints and guide</p>
        </main>
      </body>
    </html>
    """
    matches = blueprobe.detect_pattern(html)
    assert matches
    top_match = matches[0]
    assert top_match["pattern"]["key"] == "documentation_main"


def test_detect_pattern_empty_or_no_match():
    assert blueprobe.detect_pattern("") == []
    assert blueprobe.detect_pattern("   ") == []

    no_match_html = "<div><span>Just a simple div</span></div>"
    matches = blueprobe.detect_pattern(no_match_html)
    # Simple div shouldn't match specialized selectors like github_readme or portfolio_profile
    keys = [m["pattern"]["key"] for m in matches]
    assert "github_readme" not in keys
    assert "portfolio_profile" not in keys


def test_optional_npb_presets_preserved():
    from probelib import npb_patterns
    assert set(npb_patterns.DOM_PATTERNS) == {"npb_calendar", "npb_linescore"}
    for pattern in npb_patterns.DOM_PATTERNS.values():
        source = HtmlSource(selector=pattern["selector"])
        assert source.selector == pattern["selector"]


def test_isolated_generic_cli_has_no_npb(tmp_path):
    import subprocess, sys
    from pathlib import Path
    source = Path(blueprobe.__file__).read_bytes()
    assert b'npb' not in source.lower()
    entry = tmp_path / "blueprobe.py"
    entry.write_bytes(source)
    for args in (["--help"], ["--list-patterns"]):
        result = subprocess.run([sys.executable, "-I", "-S", str(entry), *args], cwd=tmp_path, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        assert "npb" not in result.stdout.lower()


@pytest.mark.parametrize("args", [[], ["--classify", "page.html"], ["names", "page.html", "--json"], ["headings", "page.html", "--json"], ["emoji", "page.html", "--json"]])
def test_isolated_stdlib_default_and_local_html(args):
    import os
    import sys

    root = Path(blueprobe.__file__).resolve().parent
    cli = load_cli_args()
    xp = blueprobe._vendored()
    entry_names = ("probe.py", "nested/probe.py")
    trials = [
        {"files": {"blueprobe.py": entry_name,
                   "vendor/xprobe.py": (Path(entry_name).parent / "vendor/xprobe.py").as_posix()}}
        for entry_name in entry_names
    ]
    before = {name: (root / name).read_bytes() for name in trials[0]["files"]}
    observations = []

    def observe(workspace, placements):
        entry = placements["blueprobe.py"]
        cwd = workspace / "empty"
        cwd.mkdir()
        (cwd / "page.html").write_text(
            '<main><h1>Title</h1><button>Go</button><p>😀</p></main>', encoding="utf-8")
        # The intentionally undeclared optional component must not be imported.
        (entry.parent / "cache_core.py").write_text(
            "raise AssertionError('unexpected optional import')\n", encoding="utf-8")
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        env.update({key: str(cwd) for key in ("HOME", "USERPROFILE", "TMP", "TEMP", "TMPDIR")})
        env["PATH"] = ""
        result = cli.run_command_bytes(
            cli.Command((sys.executable, "-I", "-S", "-B", "-X", "utf8", str(entry), *args)),
            cwd=cwd, env=cli.build_env(env, inherit=False), stdin=b"",
            timeout=15, max_output_bytes=128 * 1024, allowed_codes=(0,) if args else (2,))
        observations.append(entry.relative_to(workspace).as_posix())
        if not args:
            assert b"--source and --cache are required" in result.stderr
            assert b"Traceback" not in result.stderr
            # The executable basename is intentionally changed, so compare the
            # stable diagnostic contract rather than the usage banner.
            return b"--source and --cache are required"
        data = json.loads(result.stdout)
        assert isinstance(data, (dict, list)) and data
        if args[0] == "emoji":
            assert data["records"] and data["summary"], data
        return result.stdout

    reports = xp.relocation_probe_batch(root, trials, observe=observe)
    assert [report["baseline_reused"] for report in reports] == [False, True]
    assert observations == ["blueprobe.py", *entry_names]
    for entry_name, report in zip(entry_names, reports, strict=True):
        assert report["status"] == "pass", report
        assert report["candidate_attempted"] is True, report
        assert report["baseline_sha256"] == report["relocated_sha256"], report
        assert report["mutation_plan"]["relative_paths_changed"] == (2 if "/" in entry_name else 1), report
    assert before == {name: (root / name).read_bytes() for name in before}


def test_research_lookup_does_not_mutate_generic_registry():
    from probelib import npb_patterns
    before = blueprobe.list_patterns()
    assert npb_patterns.get_pattern("npb_linescore")["selector"] == "table.score_table, .linescore, #linescore"
    metadata = npb_patterns.get_pattern("npb_linescore")
    metadata["example_sites"].clear()
    assert npb_patterns.get_pattern("npb_linescore")["example_sites"]
    npb_patterns.html_source("npb_linescore")
    assert blueprobe.list_patterns() == before
    with pytest.raises(ValueError, match="unknown pattern key"):
        blueprobe.get_pattern("npb_linescore")


# ──── classification ──────────────────────────────────────────────

NEW = ["social_timeline", "ecommerce_product", "forum_qa", "dashboard_grid"]

SOCIAL = """<main><div role="feed">
<article><p>first post body text</p></article><article><p>second post body text</p></article>
</div><ul class="comment-list"><li>nice comment here</li></ul></main>"""

PRODUCT = """<div itemscope itemtype="https://schema.org/Product">
<h1 itemprop="name">Blue Mug</h1><span itemprop="price" content="1200">¥1,200</span>
</div><ul class="product-grid"><li>Red Mug ¥900</li></ul>"""

FORUM = """<div itemscope itemtype="https://schema.org/QAPage"><div class="question" itemprop="mainEntity"
 itemscope itemtype="https://schema.org/Question"><h1 itemprop="name">How to parse HTML?</h1>
<div itemprop="acceptedAnswer" itemscope itemtype="https://schema.org/Answer" class="answer">Use html.parser.</div>
</div></div>"""

DASHBOARD = """<div class="dashboard"><div class="card-grid">
<div class="widget-card">Visitors 1,234</div><div class="widget-card">Sales 56</div></div></div>"""


def _top(html):
    return classify_document(html)["patterns"][0]["pattern"]["key"]


def test_new_presets_are_listed_and_resolvable(capsys):
    keys = [p["key"] for p in blueprobe.list_patterns()]
    cats = {c["key"] for c in blueprobe.list_categories()}
    for key in NEW:
        assert key in keys
        assert blueprobe.get_pattern(key)["category"] in cats
    assert blueprobe.main(["--list-patterns"]) == 0
    out = capsys.readouterr().out
    assert all(key in out for key in NEW)


def test_every_selector_part_stays_in_supported_grammar():
    tree = HtmlTree("<p>x</p>")
    for pattern in blueprobe.DOM_PATTERNS.values():
        for part in pattern["selector"].split(","):
            tree.css(part.strip())


@pytest.mark.parametrize("html,key", [(SOCIAL, "social_timeline"), (PRODUCT, "ecommerce_product"),
                                      (FORUM, "forum_qa"), (DASHBOARD, "dashboard_grid")])
def test_new_presets_classify_hand_written_fixtures(html, key):
    result = classify_document(html)
    assert result["status"] == "matched"
    assert _top(html) == key
    assert detect_pattern(html)[0]["pattern"]["key"] == key


@pytest.mark.parametrize("visible_only", [False, True])
def test_patterns_share_one_walk_and_preserve_overlapping_matches(visible_only):
    from unittest.mock import patch

    html = """<main id="main"><article class="markdown-body">
    Visible article body with enough text for classification.</article>
    <article class="markdown-body"><script>hidden text</script></article>
    <div role="main" class="docs-content">Other content</div></main>"""
    tree = HtmlTree(html)
    expected = []
    selectors = []
    for pattern in blueprobe.list_patterns():
        parts = [part.strip() for part in pattern["selector"].split(",") if part.strip()]
        selectors.extend(parts)
        matches = [(part, sum(not visible_only or bool(blueprobe._visible_text(node))
                              for node in tree.css(part))) for part in parts]
        total = sum(count for _, count in matches)
        if total:
            expected.append({"pattern": pattern, "score": total + (
                2 if pattern["key"] in ("generic_main", "reader_page") else 10),
                "matched_nodes": total,
                "selector_used": next(part for part, count in matches if count)})
    expected.sort(key=lambda item: (item["score"], item["matched_nodes"]), reverse=True)

    with patch.object(blueprobe, "_walk_elements", wraps=blueprobe._walk_elements) as walk, \
         patch.object(blueprobe, "_parse_selector", wraps=blueprobe._parse_selector) as parse, \
         patch.object(blueprobe, "_visible_text", wraps=blueprobe._visible_text) as visible:
        actual = classify_document(html)["patterns"] if visible_only else detect_pattern(html)
    assert actual == expected
    assert walk.call_count == 1
    assert [call.args[0] for call in parse.call_args_list] == list(dict.fromkeys(selectors))
    seen = [call.args[0] for call in visible.call_args_list]
    assert len(seen) == len(set(seen))
    assert bool(seen) == visible_only


def test_structured_data_signals_json_ld_microdata_opengraph():
    html = """<head><meta property="og:type" content="product"><meta property="og:title" content="Mug">
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"Product",
"offers":{"@type":"Offer","price":"1200"}}]}</script><script type="application/ld+json">{broken</script></head>
<body><div class="x"><p>A plain looking page with enough text to classify.</p></div></body>"""
    result = classify_document(html)
    sd = result["structured_data"]
    assert sd["json_ld_types"] == ["Product", "Offer"]
    assert sd["json_ld_invalid"] == 1
    assert sd["opengraph"] == {"og:type": "product", "og:title": "Mug"}
    assert {"json_ld", "json_ld_invalid", "opengraph"} <= set(result["signals"])
    # Structured data alone is a signal: ecommerce ranks, but no DOM node matched.
    top = result["patterns"][0]
    assert top["pattern"]["key"] == "ecommerce_product"
    assert top["matched_nodes"] == 0 and top["selector_used"] == "structured_data"
    assert result["status"] == "fallback"
    assert "microdata" in classify_document(FORUM)["signals"]
    assert classify_document(FORUM)["structured_data"]["microdata_types"][0] == "https://schema.org/QAPage"


def test_hashed_class_names_fall_back_to_semantic_tags_and_aria():
    html = """<div class="sc-1ab2cd3 css-9012af"><div class="Zx3k9q a8B7c6d"><nav class="css-77aa11">menu</nav>
<div role="main" class="sc-4ef5gh6"><p class="x3k9qz">Body text that matters for reading.</p></div></div></div>"""
    result = classify_document(html)
    assert "hashed_class_names" in result["signals"]
    assert result["hashed_class_ratio"] >= 0.5
    assert result["status"] == "fallback"
    assert "fallback:main_landmark" in result["signals"]
    assert result["patterns"][0]["selector_used"] == "[role='main']"
    # Ordinary utility classes are not counted as hashed.
    assert classify_document("<main class='col-md-6 mt-4 container'>enough text to read here ok</main>")[
        "hashed_class_ratio"] == 0.0


def test_declarative_shadow_dom_is_counted_and_its_text_is_seen():
    html = """<blog-post><template shadowrootmode="open"><article><p>Text inside a shadow root.</p></article>
</template></blog-post><x-card><template shadowrootmode="closed"><p>closed part</p></template></x-card>
<template><p>inert template must not count</p></template>"""
    result = classify_document(html)
    assert result["shadow_roots"] == {"open": 1, "closed": 1}
    assert "declarative_shadow_dom" in result["signals"]
    assert result["status"] == "matched"
    assert result["patterns"][0]["pattern"]["key"] == "article_body"
    assert "inert" not in json.dumps(result)


@pytest.mark.parametrize("html", [
    '<html><body><div id="app"></div><script type="module" src="/main.js"></script></body></html>',
    '<div id="root"></div><script src="/bundle.js"></script>',
    '<main id="__next"></main><script src="/_next/app.js"></script>',
])
def test_csr_empty_shell_is_client_rendered_not_a_false_match(html):
    result = classify_document(html)
    assert result["status"] == "client_rendered"
    assert result["patterns"] == []
    assert "empty_app_shell" in result["signals"]


def test_internal_urn_in_visible_text_is_signalled_but_code_is_exempt():
    leaked = classify_document(
        "<main><p>申請者 urn:portfolio:document-field:applicantName を入力してください。</p></main>")
    assert "internal_urn_in_visible_text" in leaked["signals"]
    in_code = classify_document(
        "<main><p>識別子の例です。</p><code>urn:portfolio:document-field:applicantName</code></main>")
    assert "internal_urn_in_visible_text" not in in_code["signals"]


def test_internal_function_signature_in_visible_text_is_signalled_but_code_is_exempt():
    leaked = classify_document(
        "<main><p>pswlib.pyramid_sort_wave.pyramid_sort_wave_html() で描画します。</p></main>")
    assert "internal_function_in_visible_text" in leaked["signals"]
    # ASCII identifier boundaries must not require spaces in Japanese prose.
    for markup, expected in (
        ("<p>実装はpyramid_sort_wave_ffss.run_experiment()である</p>", True),
        ("<p>実装はtetris_board_ffss.record_playback()です</p>", True),
        ("<p>実装はtetris_board_ffss.<strong>record_playback()</strong>です</p>", True),
        ("<p>実装はrecord_playback()です</p>", False),
        ("<p>実装はtetris_board_ffss.</p><p>record_playback()です</p>", False),
        ("<p><span hidden>tetris_board_ffss.record_playback()</span>です</p>", False),
    ):
        assert ("internal_function_in_visible_text" in classify_document(markup)["signals"]) is expected, markup
    in_code = classify_document(
        "<main><p>呼び出し例です。</p><code>tetris_board_ffss.record_playback()</code></main>")
    assert "internal_function_in_visible_text" not in in_code["signals"]


def test_internal_urn_static_text_boundaries_and_hidden_subtrees():
    signal = "internal_urn_in_visible_text"
    urn = "urn:portfolio:document-field:applicantName"
    cases = (
        # Only the identifier boundary is ASCII; Unicode whitespace still terminates a URN.
        (f"<p>申請者{urn}を入力してください。</p>", True),
        (f"<p>識別子{urn.upper()}です。</p>", True),
        ("<p>申請者u<span>rn:</span>portfolio:document-field:applicantName</p>", True),
        (f"<p>x{urn}</p>", False),
        (f"<p>_{urn}</p>", False),
        (f"<p>9{urn}</p>", False),
        ("<p>burn:portfolio:field:abc</p>", False),
        ("<p>urn:portfolio:</p>", False),
        ("<p>urn:portfolio:\u3000</p>", False),
        ("<p>urn:portfolio:\u00a0</p>", False),
        ("<p>u<span>rn:</span>portfolio:document-field:applicantName</p>", True),
        ("<p>urn:<strong>portfolio</strong>:document-field:applicantName</p>", True),
        (f"<div><template shadowrootmode='open'><p>{urn}</p></template></div>", True),
        (f"<details open><summary>例</summary><p>{urn}</p></details>", True),
        (f"<details><summary>{urn}</summary><p>例</p></details>", True),
        (f"<p><span aria-hidden='true'>{urn}</span></p>", True),
        (f"<p><span hidden>{urn}</span></p>", False),
        (f"<p><span style='display: none'>{urn}</span></p>", False),
        (f"<details><summary>例</summary><p>{urn}</p></details>", False),
        (f"<details><summary>例</summary>{urn}</details>", False),
        (f"<template><p>{urn}</p></template>", False),
        (f"<head><title>{urn}</title></head><main>例</main>", False),
        ("<p>urn:</p><p>portfolio:document-field:applicantName</p>", False),
        ("<p>urn:<code>example</code>portfolio:document-field:applicantName</p>", False),
    )
    for markup, expected in cases:
        result = classify_document(markup)
        assert (signal in result["signals"]) is expected, markup


def test_short_static_page_without_shell_is_insufficient_and_empty_is_empty():
    assert classify_document("<p>hi</p>")["status"] == "insufficient"
    assert classify_document("   ")["status"] == "empty"


def test_nested_and_multiple_articles_are_counted():
    html = """<main><article><h2>Post A body text</h2><article class="comment">reply one</article>
<article class="comment">reply two</article></article><article><h2>Post B body text</h2></article></main>"""
    result = classify_document(html)
    assert result["articles"] == {"total": 4, "top_level": 2, "nested": 2}
    assert {"multiple_articles", "nested_articles"} <= set(result["signals"])


def test_data_tables_and_layout_tables_are_distinguished():
    html = """<table role="presentation"><tr><td><div>sidebar</div></td><td>
<table><caption>Standings</caption><thead><tr><th scope="col">Team</th><th>W</th></tr></thead>
<tr><td>Dragons</td><td>70</td></tr></table></td></tr></table>
<table><tr><td><div><p>layout cell only</p></div></td></tr></table>"""
    tables = classify_document(html)["tables"]
    assert [t["kind"] for t in tables] == ["layout", "data", "layout"]
    assert "role=presentation" in tables[0]["reasons"] and "contains_table" in tables[0]["reasons"]
    assert tables[1]["nested"] is True and "caption" in tables[1]["reasons"]
    assert tables[1]["rows"] == 2


def test_classify_cli_prints_json(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text(PRODUCT, encoding="utf-8")
    assert blueprobe.main(["--classify", str(page)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["schema"] == "blueprobe-dom-classification/1"
    assert data["status"] == "matched"


@pytest.mark.parametrize("html", [SOCIAL, PRODUCT, FORUM, DASHBOARD])
def test_new_selectors_match_lexbor(html):
    lexbor = pytest.importorskip("selectolax.lexbor")
    lex = lexbor.LexborHTMLParser(html)
    tree = HtmlTree(html)
    for key in NEW:
        for part in blueprobe.DOM_PATTERNS[key]["selector"].split(","):
            part = part.strip()
            assert len(tree.css(part)) == len(lex.css(part)), (key, part)


def test_dom_reference_observations_distinguish_missing_ambiguous_and_invalid(no_network):
    html = """<span id="label">Name</span><div id="dup"></div><p id="dup"></p>
    <span id="日本語"></span><span id="a\u00a0b"></span><div id="bad id"></div>
    <label for="field">Field</label><input id="field" aria-labelledby="label\t日本語 a\u00a0b"
        aria-describedby="absent dup" aria-activedescendant="label dup" list="missing-list">
    <output for="field absent"></output><button aria-controls=""></button>
    <label for=" field ">Bad</label><div aria-owns="LABEL"></div>"""
    report = blueprobe.references.observe(html)
    assert report["schema"] == "blueprobe-dom-references/1"
    assert report["complete"] and report["references"] == 13
    assert report["counts"] == {"invalid_id": 1, "duplicate_id": 1, "resolved": 5,
                                 "missing": 4, "ambiguous": 1, "invalid_reference": 2,
                                 "empty_reference": 1}
    duplicate, = [row for row in report["records"] if row["status"] == "duplicate_id"]
    assert duplicate["target"] == "dup" and duplicate["target_count"] == 2
    ambiguous, = [row for row in report["records"] if row["status"] == "ambiguous"]
    assert ambiguous["target_node"] is None and ambiguous["target_count"] == 2
    assert any(row["target"] == "a\u00a0b" and row["status"] == "resolved" for row in report["records"])


def test_dom_reference_name_mutation_and_inert_scope(no_network):
    baseline = '<label for="field">Label</label><input id="field"><button aria-controls="panel">Go</button><div id="panel"></div>'
    renamed = baseline.replace('field', 'probe_field').replace('panel', 'probe_panel')
    assert blueprobe.references.observe(baseline)["counts"] == {"resolved": 2}
    assert blueprobe.references.observe(renamed)["counts"] == {"resolved": 2}
    stale = renamed.replace('aria-controls="probe_panel"', 'aria-controls="panel"')
    report = blueprobe.references.observe(stale + '<template shadowrootmode="open"><div id="panel"></div><input id="probe_field"></template>')
    assert report["counts"] == {"resolved": 1, "missing": 1}
    assert report["skipped_descendants"] == 2
    assert report["distinct_ids"] == 2
    assert report["records"][-1]["target"] == "panel"


def test_dom_reference_report_bounds_and_deep_tree():
    html = '<div>' * 1500 + '<span id="label"></span><button aria-labelledby="label missing label"></button>' + '</div>' * 1500
    report = blueprobe.references.observe(html, max_records=1)
    assert report["status"] == "truncated" and not report["complete"]
    assert report["omitted_records"] == 2 and len(report["records"]) == 1
    assert report["counts"] == {"resolved": 2, "missing": 1}
    assert report["references"] == 3
    assert blueprobe.references.observe("<div id='only'></div>")["status"] == "empty"
    for limit in (0, True, -1, 100001):
        with pytest.raises(ValueError, match="max_records"):
            blueprobe.references.observe(html, max_records=limit)
    with pytest.raises(ValueError, match="2 MiB"):
        blueprobe.references.observe("x" * (2 * 1024 * 1024 + 1))


def test_dom_reference_cli_strict_capture_and_empty(tmp_path, capsys, no_network):
    page = tmp_path / "page.html"
    capture = tmp_path / "page.json"
    html = '<input id="field"><label for="field">Name</label>'
    page.write_text(html, encoding="utf-8")
    capture.write_text(json.dumps({"schema": "btk-browser-dom/1", "html": html, "source_kind": "dom",
                                   "html_sha256": hashlib.sha256(html.encode()).hexdigest(),
                                   "url": "https://example.test/page"}), encoding="utf-8")
    assert blueprobe.main(["references", str(capture), "--format", "json", "--strict"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["url"] == "https://example.test/page" and result["counts"] == {"resolved": 1}
    assert blueprobe.main(["references", str(page), "--strict"]) == 0
    capsys.readouterr()
    for changed in ('<label for="missing">x</label>', '<div id="only"></div>',
                    html + '<div id="field"></div>'):
        page.write_text(changed, encoding="utf-8")
        assert blueprobe.main(["references", str(page), "--strict"]) == 1
        capsys.readouterr()
    page.write_text(html + '<button aria-controls="field"></button>', encoding="utf-8")
    assert blueprobe.main(["references", str(page), "--max-records", "1", "--strict"]) == 1
    capsys.readouterr()
    capture.write_text("[]", encoding="utf-8")
    assert blueprobe.main(["references", str(capture)]) == 2


def test_dom_reference_cli_runs_without_optional_packages(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    entry = tmp_path / "blueprobe.py"
    entry.write_bytes(Path(blueprobe.__file__).read_bytes())
    page = tmp_path / "page.html"
    page.write_text('<button aria-controls="panel"></button><div id="panel"></div>', encoding="utf-8")
    result = subprocess.run([sys.executable, "-I", "-S", str(entry), "references", str(page),
                             "--format", "json", "--strict"], cwd=tmp_path, capture_output=True,
                            text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["counts"] == {"resolved": 1}


def test_dom_reference_html_attribute_roles_and_reference_lists():
    html = """<form id="f"></form><datalist id="choices"></datalist><div id="popup"></div>
    <input list="choices" form="f"><button form="f" popovertarget="popup"></button>
    <table><tr><th id="h1">H1</th><th id="h2">H2</th></tr>
    <tr><td headers="h1 h2">Value</td></tr></table>
    <div for="ignored" list="ignored" form="ignored" headers="ignored"></div>
    <a href="#route">Router</a><script>document.getElementById('dynamic')</script>"""
    report = blueprobe.references.observe(html)
    assert report["counts"] == {"resolved": 6}
    assert report["references"] == 6
    assert all(row["target_node"] is not None for row in report["records"])
    assert {row["attribute"] for row in report["records"]} == {"list", "form", "popovertarget", "headers"}


def test_svg_fragment_reference_observation_and_coordinated_rename(no_network):
    html = """<svg xmlns="http://www.w3.org/2000/svg">
    <defs><clipPath id="clip"><rect width="2" height="2"/></clipPath>
      <mask id="mask"></mask><linearGradient id="paint"></linearGradient>
      <marker id="arrow"></marker><filter id="blur"></filter><path id="形"/>
    </defs>
    <g clip-path="url(#clip)" mask="url('#mask')" filter="URL( #blur )">
      <use href="#%E5%BD%A2" xlink:href="#ignored"/>
      <path fill="url(&quot;#paint&quot;)" marker-end="url(#arrow)" stroke="#fff"/>
      <text><textPath xlink:href="#形">sample</textPath></text>
    </g></svg>"""
    baseline = blueprobe.references.observe(html)
    assert baseline["counts"] == {"resolved": 7}
    assert baseline["references"] == 7 and baseline["complete"]
    assert {row["attribute"] for row in baseline["records"]} == {
        "clip-path", "mask", "filter", "href", "fill", "marker-end", "xlink:href"}
    assert all(row["target_count"] == 1 for row in baseline["records"])
    assert [row["target"] for row in baseline["records"]].count("形") == 2
    renamed = html.replace('id="clip"', 'id="probe_clip"').replace('url(#clip)', 'url(#probe_clip)')
    assert blueprobe.references.observe(renamed)["counts"] == baseline["counts"]
    stale = renamed.replace("url(#probe_clip)", "url(#clip)")
    report = blueprobe.references.observe(stale)
    assert report["counts"] == {"resolved": 6, "missing": 1}
    missing, = [row for row in report["records"] if row["status"] == "missing"]
    assert missing["attribute"] == "clip-path" and missing["target"] == "clip"
    duplicate = renamed.replace("</defs>", '<clipPath id="probe_clip"></clipPath></defs>')
    assert blueprobe.references.observe(duplicate)["counts"] == {
        "duplicate_id": 1, "ambiguous": 1, "resolved": 6}


def test_svg_reference_scope_and_unverified_forms(no_network):
    html = """<svg><defs><path id="p"/></defs>
      <use href="other.svg#p"/><use href="#"/><use href="#%ZZ"/>
      <use href="#%FF"/><path fill="url(#p) red"/><path filter="url(var(--f))"/>
      <path mask="url(#p)" stroke="#abc"/>
      <a href="#route">Navigation</a>
      <foreignObject><div fill="url(#ignored)"></div>
        <svg><use href="#p"/></svg></foreignObject>
      <g xml:base="other.svg"><use href="#p"/></g>
      <use xlink:href="#p"/>
    </svg><div fill="url(#not-svg)"></div>
    <template><svg><use href="#ignored"/></svg></template>"""
    report = blueprobe.references.observe(html)
    assert report["counts"] == {"external_reference": 1, "empty_reference": 1,
                                 "invalid_reference": 2, "unsupported_reference": 2,
                                 "resolved": 3, "unverified_base": 1}
    assert report["references"] == 10 and report["skipped_descendants"] == 2
    assert report["complete"]
    assert blueprobe.references.observe('<base href="/else/"><svg><path id="p"/><use href="#p"/></svg>')[
        "counts"] == {"unverified_base": 1}
    assert blueprobe.references.observe('<svg><use href="" xlink:href="#p"/><path id="p"/></svg>')[
        "counts"] == {"empty_reference": 1}


def test_svg_reference_cli_strict_and_bounds(tmp_path, capsys):
    page = tmp_path / "figure.svg"
    html = '<svg><path id="p"/><use href="#p"/><path clip-path="url(#p)"/></svg>'
    page.write_text(html, encoding="utf-8")
    assert blueprobe.main(["references", str(page), "--strict", "--format", "json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["counts"] == {"resolved": 2}
    assert report["scope"] == "static-light-tree-idrefs-svg-fragments"
    assert blueprobe.main(["references", str(page), "--strict", "--max-records", "1"]) == 1
    capsys.readouterr()
    page.write_text(html.replace('href="#p"', 'href="external.svg#p"'), encoding="utf-8")
    assert blueprobe.main(["references", str(page), "--strict", "--format", "json"]) == 1
    assert json.loads(capsys.readouterr().out)["counts"] == {"external_reference": 1, "resolved": 1}


def test_dom_structure_move_content_and_retained_equivalence(no_network):
    before = ('<main id="left"><article id="card"><b>日本語</b></article>'
              '<p id="old">Gone</p></main><aside id="right"><i id="existing">X</i></aside>')
    after = ('<main id="left"></main><aside id="right"><article id="card"><b>日本語</b></article>'
             '<i id="existing">Y</i><article id="copy"><b>日本語</b></article></aside>')
    report = blueprobe.structure.compare(before, after)
    rows = {row["id"]: row for row in report["records"]}
    assert report["schema"] == "blueprobe-dom-structure/1"
    assert report["complete"] and not report["structure_equal"]
    assert report["counts"] == {"paired_id": 4, "added": 1, "removed": 1}
    assert rows["card"]["parent_relation"] == "different"
    assert rows["card"]["content_changed"] is False
    assert rows["card"]["position_changed"] is None
    assert rows["existing"]["parent_relation"] == "same"
    assert rows["existing"]["position_changed"] is True
    assert rows["existing"]["content_changed"] is True
    assert rows["old"]["status"] == "removed"
    assert rows["copy"]["status"] == "added"
    assert rows["copy"]["equivalent_before_count"] == 1
    assert rows["copy"]["retained_equivalent_count"] == 1
    assert rows["copy"]["unique_retained_equivalent_id"] == "card"
    assert report["changes"] == {"parent_changed": 1, "position_changed": 1,
                                  "content_changed": 3, "retained_equivalent_candidate": 1}


def test_dom_structure_ambiguity_and_unidentified_parent():
    before = '<div><p id="a">T</p></div><section id="parent"><p id="b">T</p></section>'
    after = '<div><p id="a">T</p><p id="a">T</p></div><div><p id="b">T</p></div><p id="c">T</p>'
    report = blueprobe.structure.compare(before, after)
    rows = {row["id"]: row for row in report["records"]}
    assert rows["a"]["status"] == "ambiguous"
    assert rows["a"]["after_count"] == 2 and rows["a"]["after"] is None
    assert rows["a"]["parent_relation"] is None and rows["a"]["content_changed"] is None
    assert rows["b"]["parent_relation"] == "unknown"
    assert rows["b"]["content_changed"] is False
    assert rows["c"]["equivalent_before_count"] == 2
    assert rows["c"]["retained_equivalent_count"] == 1
    assert rows["c"]["unique_retained_equivalent_id"] == "b"
    # Equal text with changed descendants or no retained anchor is not a copy event.
    removed = blueprobe.structure.compare('<p id="a">T</p>', '<p id="c">T</p>')
    added = next(row for row in removed["records"] if row["status"] == "added")
    assert added["equivalent_before_count"] == 1 and added["retained_equivalent_count"] == 0
    assert added["unique_retained_equivalent_id"] is None


def test_dom_structure_hashes_lexical_and_deep_markup():
    old = '<div id="x" class="one">A&amp;B<!-- comment -->C<span id="child">D</span></div>'
    new = "<div class='one' id='x'>A&#38;BC<span id='child'>D</span></div>"
    report = blueprobe.structure.compare(old, new)
    assert not report["source_equal"] and report["structure_equal"]
    assert all(row["content_changed"] is False for row in report["records"])
    changed = blueprobe.structure.compare(old, new.replace(">D<", ">E<"))
    assert not changed["structure_equal"] and changed["changes"]["content_changed"] == 2
    deep = '<div>' * 1500 + '<p id="x">x</p>' + '</div>' * 1500
    result = blueprobe.structure.compare(deep, deep)
    assert result["complete"] and result["structure_equal"]
    assert result["records"][0]["parent_relation"] == "unknown"
    assert blueprobe.structure.compare("<p>A</p>", "<p>B</p>")["status"] == "no_anchors"
    inert = blueprobe.structure.compare('<template><b id="x">A</b></template>', '<template><b id="x">B</b></template>')
    assert inert["scope"] == "parsed-tree-including-inert-markup"
    assert inert["records"][0]["content_changed"] is True


def test_dom_structure_cli_capture_and_limits(tmp_path, capsys, no_network):
    before = tmp_path / "before.json"
    after = tmp_path / "after.html"
    html = '<div id="parent"><p id="child">A</p></div>'
    before.write_text(json.dumps({"schema": "btk-browser-dom/1", "html": html, "source_kind": "dom",
                                  "html_sha256": hashlib.sha256(html.encode()).hexdigest(),
                                  "url": "https://example.test/page"}), encoding="utf-8")
    after.write_text(html.replace(">A<", ">B<"), encoding="utf-8")
    args = ["structure", str(before), str(after), "--format", "json", "--strict"]
    assert blueprobe.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["before"]["url"] == "https://example.test/page"
    assert not report["structure_equal"] and report["complete"]
    assert blueprobe.main(args + ["--max-records", "1"]) == 1
    limited = json.loads(capsys.readouterr().out)
    assert limited["omitted_records"] == 1 and limited["counts"] == {"paired_id": 2}
    assert blueprobe.main(args + ["--max-records", "0"]) == 2
    capsys.readouterr()
    before.write_text("[]", encoding="utf-8")
    assert blueprobe.main(args) == 2
    before.write_text(json.dumps({"schema": "html-snapshot/1", "html": "<p>A</p>"}), encoding="utf-8")
    after.write_text("<p>B</p>", encoding="utf-8")
    assert blueprobe.main(args) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "no_anchors"


def test_asset_observation_declared_urls_and_stale_relocation(no_network):
    url = "https://example.test/deep/index.html"
    inventory = ["https://example.test/js/app.js?v=1&name=a%20b&literal=%26", "https://example.test/共有 data/p.png",
                 "https://example.test/deep/worker.mjs", "https://cdn.example.test/theme.css"]
    html = """<script src="../js/app.js?v=1&amp;name=a b&amp;literal=%26#fragment"></script>
    <img src="../共有 data/p.png"><script src="worker.mjs"></script>
    <link rel="stylesheet" href="https://cdn.example.test/theme.css">
    <a href="page.html">Navigate</a><link rel="canonical" href="/index.html">"""
    baseline = blueprobe.assets.observe(html, url, declared_urls=inventory)
    assert baseline["schema"] == "blueprobe-dom-assets/1"
    assert baseline["counts"] == {"declared": 4}
    assert baseline["unreferenced_declared_count"] == 0
    assert baseline["records"][0]["url"] == inventory[0]
    assert baseline["records"][1]["url"] == "https://example.test/%E5%85%B1%E6%9C%89%20data/p.png"
    moved = html.replace('src="worker.mjs"', 'src="../deep/worker.mjs"')
    assert blueprobe.assets.observe(moved, "https://example.test/preview/index.html",
                                   declared_urls=inventory)["counts"] == baseline["counts"]
    stale = blueprobe.assets.observe(html, "https://example.test/preview/index.html",
                                    declared_urls=inventory)
    assert stale["counts"] == {"declared": 3, "not_declared": 1}
    row, = [row for row in stale["records"] if row["status"] == "not_declared"]
    assert row["url"] == "https://example.test/preview/worker.mjs"
    assert stale["unreferenced_declared_count"] == 1


def test_asset_query_identity_survives_record_cutoff(no_network):
    # The browser evidence owner removes query values. Do not collapse the
    # static declaration identities to that projection, even after the prefix.
    base = "https://example.test/preview/"
    inventory = [base + "variant.svg?v=1", base + "variant.svg",
                 base + "variant.svg?v=3"]
    html = ('<img src="variant.svg?v=2">'
            '<img src="variant.svg?v=1#first">'
            '<img src="variant.svg?v=1#second">'
            '<img src="variant.svg">')
    full = blueprobe.assets.observe(html, base + "index.html", declared_urls=inventory)
    limited = blueprobe.assets.observe(html, base + "index.html",
                                      declared_urls=inventory, max_records=1)
    assert [(row["url"], row["status"]) for row in full["records"]] == [
        (base + "variant.svg?v=2", "not_declared"),
        (base + "variant.svg?v=1", "declared"),
        (base + "variant.svg?v=1", "declared"),
        (base + "variant.svg", "declared"),
    ]
    assert full["complete"] and not limited["complete"]
    assert limited["records"] == full["records"][:1]
    assert limited["omitted_records"] == 3
    assert limited["counts"] == full["counts"] == {"declared": 3, "not_declared": 1}
    assert limited["references"] == full["references"] == 4
    assert limited["declared_count"] == full["declared_count"] == 3
    assert limited["unreferenced_declared_count"] == full["unreferenced_declared_count"] == 1


def test_asset_observation_distinguishes_unknown_and_static_scope(no_network):
    html = """<img src="missing.png" srcset="x.png 1x, y.png 2x"><img src="">
    <video poster="/poster.png" src="movie.mp4"><source src="/movie.webm"></video>
    <script src="https://cdn.example.test/app.js"></script>
    <img src="data:image/png;base64,AA"><img src="bad%ZZ.png">
    <template><img src="inert.png"></template><iframe src="ignored.html" srcdoc="inline"></iframe>
    <svg><use href="#local"/><image href="ext.svg#icon" xlink:href="ignored.svg"/></svg>"""
    report = blueprobe.assets.observe(html, "https://example.test/a/index.html", declared_urls=[])
    assert report["counts"] == {"not_declared": 5, "unsupported_reference": 3,
                                 "empty_reference": 1, "external_unverified": 1}
    assert report["references"] == 10 and report["skipped_descendants"] == 1
    assert all(row["raw"] != "ignored.svg" for row in report["records"])
    assert blueprobe.assets.observe('<script src="a.js"></script>', "https://example.test/")[
        "counts"] == {"unverified_inventory": 1}
    assert blueprobe.assets.observe('<base href="/other/"><img src="x.png"><img src="https://example.test/x.png">',
                                   "https://example.test/", declared_urls=["https://example.test/x.png"])[
        "counts"] == {"unverified_base": 1, "declared": 1}



@pytest.mark.parametrize("directory", ["deep", "moved"])
def test_asset_observation_rejects_ambiguous_authority(directory, no_network):
    url = f"https://example.test/{directory}/index.html"
    bad = ("///assets/p.png", "////assets/p.png", "https:///assets/p.png",
           "https:////assets/p.png", "//", "//?q", "//#f")
    good = ("trim.svg", "/shared/trim.svg", "//cdn.example.test/trim.svg",
            "https://example.test/explicit/trim.svg")
    expected = [f"https://example.test/{directory}/trim.svg",
                "https://example.test/shared/trim.svg", "https://cdn.example.test/trim.svg",
                "https://example.test/explicit/trim.svg"]
    # The wrong same-origin targets are deliberately present in the inventory.
    # They must not count as referenced, even if urljoin would map to them.
    traps = ["https://example.test/assets/p.png", "https://example.test//assets/p.png",
             url, url + "?q"]
    html = "".join(f'<img src="{value}">' for value in (*bad, *good))
    report = blueprobe.assets.observe(html, url, declared_urls=[*traps, *expected])
    assert report["complete"] and report["references"] == len(bad) + len(good)
    assert report["counts"] == {"unsupported_reference": len(bad), "declared": len(good)}
    assert report["unreferenced_declared_count"] == len(traps)
    assert [(row["raw"], row["url"], row["status"]) for row in report["records"]] == [
        *((value, None, "unsupported_reference") for value in bad),
        *((value, target, "declared") for value, target in zip(good, expected)),
    ]


@pytest.mark.parametrize("directory", ["deep", "moved"])
def test_asset_observation_rejects_collapsed_relative_segments(directory, no_network):
    url = f"https://example.test/{directory}/index.html"
    bad = ("a//b.png", "./a//b.png", "../a//b.png", "a///b.png")
    good = ("c/d.png", "/root//trim.svg", "https://example.test/explicit//trim.svg",
            "a.png?q=x//y", "//cdn.example.test/a//b.png")
    expected = [f"https://example.test/{directory}/c/d.png",
                "https://example.test/root//trim.svg",
                "https://example.test/explicit//trim.svg",
                f"https://example.test/{directory}/a.png?q=x//y",
                "https://cdn.example.test/a//b.png"]
    traps = [f"https://example.test/{directory}/a/b.png", "https://example.test/a/b.png"]
    html = "".join(f'<img src="{value}">' for value in (*bad, *good))
    report = blueprobe.assets.observe(html, url, declared_urls=[*traps, *expected])
    assert report["complete"] and report["references"] == len(bad) + len(good)
    assert report["counts"] == {"unsupported_reference": len(bad), "declared": len(good)}
    assert report["unreferenced_declared_count"] == len(traps)
    assert [(row["raw"], row["url"], row["status"]) for row in report["records"]] == [
        *((value, None, "unsupported_reference") for value in bad),
        *((value, target, "declared") for value, target in zip(good, expected)),
    ]


@pytest.mark.parametrize("directory", ["deep", "moved"])
def test_asset_observation_rejects_collapsed_base_segments(directory, no_network):
    url = f"https://example.test/{directory}//dir/index.html"
    bad = ("p.png", "./p.png", "../p.png", "https:p.png", "https:/p.png")
    good = ("/root//trim.svg", "https://example.test/explicit//trim.svg",
            "//cdn.example.test/a//b.png", "?v=1", "#fragment")
    expected = ["https://example.test/root//trim.svg",
                "https://example.test/explicit//trim.svg",
                "https://cdn.example.test/a//b.png", url + "?v=1", url]
    traps = [f"https://example.test/{directory}/dir/p.png",
             f"https://example.test/{directory}/p.png", "https://example.test/p.png"]
    html = "".join(f'<img src="{value}">' for value in (*bad, *good))
    report = blueprobe.assets.observe(html, url, declared_urls=[*traps, *expected])
    assert report["complete"] and report["references"] == len(bad) + len(good)
    assert report["counts"] == {"unsupported_reference": len(bad), "declared": len(good)}
    assert report["unreferenced_declared_count"] == len(traps)
    assert [(row["raw"], row["url"], row["status"]) for row in report["records"]] == [
        *((value, None, "unsupported_reference") for value in bad),
        *((value, target, "declared") for value, target in zip(good, expected)),
    ]


def test_asset_observation_scheme_only_does_not_bypass_document_base(no_network):
    url = "https://example.test/deep/index.html"
    html = ('<base href="https://other.test/moved/">'
            '<img src="https:p.png"><img src="https:/p.png">'
            '<img src="p.png"><img src="https://example.test/explicit/p.png">')
    traps = ["https://example.test/deep/p.png", "https://example.test/p.png"]
    target = "https://example.test/explicit/p.png"
    report = blueprobe.assets.observe(html, url, declared_urls=[*traps, target])
    assert report["complete"] and report["references"] == 4
    assert report["counts"] == {"unsupported_reference": 2, "unverified_base": 1, "declared": 1}
    assert report["unreferenced_declared_count"] == 2
    assert [row["url"] for row in report["records"]] == [None, None, None, target]


@pytest.mark.parametrize("max_records", [1, 5000])
@pytest.mark.parametrize("declared_urls", [None, [], ["https://example.test/a.png"]])
@pytest.mark.parametrize("input_kind", ["capture", "html"])
def test_combined_resources_reuses_scope_and_preserves_reports(max_records, declared_urls, input_kind, monkeypatch, no_network):
    html = ('<main><h1 id="title">日本語</h1><button aria-labelledby="title missing">Go</button>'
            '<img src="a.png"><img src="b.png"><template><img src="inert.png"></template>'
            '<svg><use href="#title"/><image href="ext.svg"/></svg></main>')
    url = "https://example.test/"
    capture = {"schema": "btk-browser-dom/1", "source_kind": "dom", "html": html, "url": url,
               "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest()}
    expected = {
        "references": blueprobe.references.observe_capture(capture, max_records=max_records),
        "assets": blueprobe.assets.observe_capture(capture, declared_urls=declared_urls, max_records=max_records),
    }
    from unittest.mock import patch

    with patch.object(blueprobe, "_static_reference_scope", wraps=blueprobe._static_reference_scope) as scope:
        with patch.object(blueprobe.hashlib, "sha256", wraps=hashlib.sha256) as digest:
            args = (capture,) if input_kind == "capture" else (html, url)
            actual = blueprobe.observe_resources(*args, declared_urls=declared_urls, max_records=max_records)
    assert scope.call_count == digest.call_count == 1
    assert actual == expected
    assert actual["references"]["counts"] == {"resolved": 2, "missing": 1, "external_reference": 1}
    assert actual["assets"]["references"] == 3
    assert actual["assets"]["skipped_descendants"] == 1
    assert actual["references"]["complete"] is (max_records != 1)
    assert actual["assets"]["complete"] is (max_records != 1)

    # Rejected evidence or inventory must never reach the parser.
    def forbidden(*args, **kwargs):
        pytest.fail("invalid resource input reached DOM construction")

    monkeypatch.setattr(blueprobe, "_static_reference_scope", forbidden)
    with pytest.raises(ValueError, match="html_sha256"):
        blueprobe.observe_resources({**capture, "html": html + "<p>changed</p>"})
    with pytest.raises(ValueError, match="duplicate declared URL"):
        blueprobe.observe_resources(capture, declared_urls=[url + "a.png", url + "a.png"])
    with pytest.raises(ValueError, match="explicit URL"):
        blueprobe.observe_resources(capture, url)
    with pytest.raises(ValueError):
        blueprobe.observe_resources(html)
    with pytest.raises(ValueError):
        blueprobe.observe_resources(html, "file:///example.html")


def test_asset_observation_capture_bounds_and_invalid_manifest(tmp_path, capsys, no_network):
    snapshot = tmp_path / "page.json"
    manifest = tmp_path / "assets.json"
    html = '<img src="one.png"><img src="two.png">'
    snapshot.write_text(json.dumps({"schema": "btk-browser-dom/1", "url": "https://example.test/",
                                    "source_kind": "dom", "html": html,
                                    "html_sha256": hashlib.sha256(html.encode()).hexdigest()}), encoding="utf-8")
    manifest.write_text(json.dumps(["https://example.test/one.png", "https://example.test/two.png"]),
                        encoding="utf-8")
    args = ["assets", str(snapshot), "--manifest", str(manifest), "--strict", "--format", "json"]
    assert blueprobe.main(args) == 0
    assert json.loads(capsys.readouterr().out)["counts"] == {"declared": 2}
    assert blueprobe.main(args + ["--max-records", "1"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["omitted_records"] == 1 and not report["complete"]
    assert report["counts"] == {"declared": 2}
    assert blueprobe.main(args + ["--url", "https://other.test/"]) == 2
    capsys.readouterr()
    for invalid in ("null", '["https://example.test/a", "https://EXAMPLE.test:443/a"]',
                    '["file:///tmp/a"]'):
        manifest.write_text(invalid, encoding="utf-8")
        assert blueprobe.main(args) == 2
        capsys.readouterr()
    assert blueprobe.assets.observe("<p>No asset</p>", "https://example.test/")["status"] == "empty"


# ──── 📜 TOON: every report printed as TOON reads back as its JSON; captures and manifests read as TOON too ────

def _toon_inputs(tmp_path):
    """The saved capture as JSON and as TOON (Ironmate's vendored json_structure), and its HTML as a page."""
    js = blueprobe._vendored("ironlib/json_structure.py")
    source = Path(__file__).resolve().parent / "cases/pages/github-io-html-import.json"
    capture = js.parse_json(source.read_bytes())
    toon, page = tmp_path / "capture.toon", tmp_path / "page.html"
    toon.write_text(js.dump_toon(capture), encoding="utf-8")
    page.write_text(capture["html"], encoding="utf-8")
    (tmp_path / "observations").mkdir()
    return js, source, toon, page


@pytest.mark.parametrize("tool", ["names", "headings", "references", "structure", "assets", "marks", "content",
                                  "scripts", "hygiene", "emoji", "locale", "web", "--classify"])
def test_reports_print_as_toon_and_read_back_equal(tool, tmp_path, capsys, no_network):
    js, source, toon, page = _toon_inputs(tmp_path)

    def argv(capture):
        if tool in ("emoji", "locale", "--classify"):
            return [tool, str(page)]
        if tool == "web":
            return [tool, str(tmp_path / "observations")]
        return [tool, str(capture)] + ([str(capture)] if tool == "structure" else [])

    code = blueprobe.main(argv(source) + ["--format", "json"])
    as_json = json.loads(capsys.readouterr().out)
    assert blueprobe.main(argv(toon) + ["--format", "toon"]) == code  # 📥 TOON capture in, 📤 TOON report out
    out = capsys.readouterr().out
    assert out.endswith("\n") and not out.lstrip().startswith("{")
    assert js.parse_toon(out) == js.parse_json_or_toon(out) == as_json


def test_toon_manifest_and_malformed_toon_inputs(tmp_path, capsys, no_network):
    js, source, toon, _page = _toon_inputs(tmp_path)
    url = js.parse_json(source.read_bytes())["url"]
    manifest = tmp_path / "assets.toon"
    manifest.write_text(js.dump_toon([url.rsplit("/", 1)[0] + "/a.png", url.rsplit("/", 1)[0] + "/b.png"]), encoding="utf-8")
    assert manifest.read_text(encoding="utf-8").startswith("[2]: ")
    args = ["assets", str(toon), "--manifest", str(manifest), "--format", "json"]
    assert blueprobe.main(args) in (0, 1)
    assert json.loads(capsys.readouterr().out)["inventory_supplied"] is True
    manifest.write_text("first: https://example.test/a\n", encoding="utf-8")  # an object, not an array
    assert blueprobe.main(args) == 2
    assert "JSON or TOON array" in capsys.readouterr().err
    for broken in ("schema: html-snapshot/1\nschema: twice\n", "records[3]: a,b\n"):
        toon.write_text(broken, encoding="utf-8")
        for tool in ("names", "headings", "references", "hygiene"):
            assert blueprobe.main([tool, str(toon)]) == 2
            capsys.readouterr()


def test_structure_record_byte_budget_repeated_parent_id(tmp_path, capsys, no_network):
    # A small saved page can amplify a long parent ID into every anchor row.
    parent = "p" * 10000
    html = f'<section id="{parent}">' + "".join(
        f'<div id="child{i:03d}"></div>' for i in range(300)
    ) + "</section>"
    report = blueprobe.structure.compare(html, html)
    records = report["records"]
    size = len(json.dumps(records, ensure_ascii=True, separators=(",", ":")))
    assert 0 < len(records) < 301
    assert size <= 4 * 1024 * 1024
    assert report["counts"] == {"paired_id": 301}
    assert report["status"] == "truncated" and not report["complete"]
    assert report["omitted_records"] == 301 - len(records)
    assert report["structure_equal"]
    assert records == blueprobe.structure.compare(html, html, max_records=len(records))["records"]
    page = tmp_path / "page.html"
    page.write_text(html, encoding="utf-8")
    assert blueprobe.main(["structure", str(page), str(page), "--strict"]) == 1
    capsys.readouterr()


def test_static_observers_share_record_byte_budget(monkeypatch, no_network):
    monkeypatch.setattr(blueprobe, "_OBSERVATION_RECORD_BYTE_LIMIT", 500)
    html = '<div id="target"></div>' + '<label aria-labelledby="target"></label>' * 10
    references = blueprobe.references.observe(html)
    assets = blueprobe.assets.observe('<img src="a.png">' * 10, "https://example.test/",
                                      declared_urls=["https://example.test/a.png"])
    for report, status in ((references, "resolved"), (assets, "declared")):
        assert report["counts"] == {status: 10}
        assert 0 < len(report["records"]) < 10
        assert len(json.dumps(report["records"], ensure_ascii=True, separators=(",", ":"))) <= 500
        assert report["omitted_records"] == 10 - len(report["records"])
        assert report["status"] == "truncated" and not report["complete"]


@pytest.fixture(scope="module")
def resource_probe():
    source = Path(__file__).resolve().parents[1] / "vendor/xprobe.py"
    return load_cli_args().load_vendored("blueprobe_test_xprobe", source).resource_probe


@pytest.mark.parametrize("inventory_kind,max_records,retain_urls", [
    ("absent", 1, False), ("empty", 1, False), ("late_match", 5000, False),
    ("absent", 1, True),
])
def test_asset_observation_long_base_memory_budget(
    inventory_kind, max_records, retain_urls, no_network, monkeypatch, resource_probe
):
    import gc
    from urllib.parse import clear_cache

    # A small HTML source and long shared base amplify each resolved URL.
    # The last declared match lies beyond the output prefix.
    base = "https://example.test/" + "p" * 7900 + "/"
    html = "".join(f'<img src="{index:04d}.png">' for index in range(5000))
    assert len(html.encode("utf-8")) == 100_000
    inventory = {"absent": None, "empty": [],
                 "late_match": [base + "4999.png", base + "unused.png"]}[inventory_kind]

    retained = []
    if retain_urls:
        resolve = blueprobe._asset_url

        def retain_resolved(value, base=None):
            absolute = resolve(value, base)
            if base is not None:
                retained.append(absolute)
            return absolute

        monkeypatch.setattr(blueprobe, "_asset_url", retain_resolved)

    def check(report):
        expected = {"absent": {"unverified_inventory": 5000},
                    "empty": {"not_declared": 5000},
                    "late_match": {"not_declared": 4999, "declared": 1}}[inventory_kind]
        assert report["counts"] == expected
        assert report["references"] == 5000
        assert report["inventory_supplied"] == (inventory is not None)
        assert report["declared_count"] == (None if inventory is None else len(inventory))
        assert report["unreferenced_declared_count"] == {"absent": None, "empty": 0, "late_match": 1}[inventory_kind]
        assert report["status"] == "truncated" and not report["complete"]
        assert report["omitted_records"] == 5000 - len(report["records"])
        assert report["records"][0]["url"] == base + "0000.png"
        if max_records == 1:
            assert len(report["records"]) == 1
        else:
            assert 1 < len(report["records"]) < 5000
            assert len(json.dumps(report["records"], ensure_ascii=True, separators=(",", ":"))) <= 4 * 1024 * 1024

        return True

    gc.collect()
    clear_cache()
    try:
        receipt = resource_probe(
            lambda: blueprobe.assets.observe(html, base + "index.html",
                                             declared_urls=inventory, max_records=max_records),
            check=check,
            input_bytes=len(html.encode("utf-8")) + len((base + "index.html").encode("utf-8"))
            + sum(len(url.encode("utf-8")) for url in (inventory or ())),
            max_peak_bytes=24 * 1024 * 1024 - 1,
        )
    finally:
        clear_cache()
    assert receipt["semantic_passed"], receipt
    assert receipt["budget_passed"] is not retain_urls, receipt
    assert receipt["passed"] is not retain_urls, receipt
    if retain_urls:
        assert len(retained) == 5000

@pytest.mark.parametrize("cutoff", ["count", "bytes"])
def test_asset_observation_inventory_after_cutoff(cutoff, monkeypatch, no_network):
    html = ('<img src="unknown.png"><img src="late.png"><img src="late.png#repeat">'
            '<img src="https://cdn.example.test/late.png"><img src="bad%ZZ.png"><img src="">')
    url = "https://example.test/deep/index.html"
    inventory = ["https://EXAMPLE.test:443/deep/late.png", "https://cdn.example.test/late.png",
                 "https://example.test/unused.png"]
    full = blueprobe.assets.observe(html, url, declared_urls=inventory)
    if cutoff == "bytes":
        monkeypatch.setattr(blueprobe, "_OBSERVATION_RECORD_BYTE_LIMIT", 200)
    report = blueprobe.assets.observe(html, url, declared_urls=inventory,
                                      max_records=1 if cutoff == "count" else 5000)
    assert full["complete"] and full["references"] == 6
    assert report["records"] == full["records"][:1]
    assert report["counts"] == full["counts"] == {"not_declared": 1, "declared": 3,
                                                  "unsupported_reference": 1, "empty_reference": 1}
    assert report["declared_count"] == full["declared_count"] == 3
    assert report["unreferenced_declared_count"] == full["unreferenced_declared_count"] == 1
    assert report["references"] == 6 and report["omitted_records"] == 5
    assert report["status"] == "truncated" and not report["complete"]


def test_asset_record_limit_xprobe_boundaries(no_network):
    from pathlib import Path

    # Generated from xprobe.boundary_cases("number"), pinned source in 📜 TOON.
    fixture = blueprobe._vendored("ironlib/json_structure.py").parse_toon(
        (Path(__file__).parent / "cases" / "asset_record_limits.toon").read_text(encoding="utf-8"))
    cases = fixture["cases"] + [{"name": "upper", "value": 100_000},
                               {"name": "above_upper", "value": 100_001},
                               {"name": "bool", "value": True}]
    for case in cases:
        html = '<img src="a.png"><img src="b.png">'
        url = "https://example.test/"
        capture = {"schema": "btk-browser-dom/1", "source_kind": "dom", "html": html, "url": url,
                   "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest()}
        if case["name"] in ("positive", "upper"):
            report = blueprobe.assets.observe(html, url, max_records=case["value"])
            assert report["references"] == 2
            assert report["omitted_records"] == (1 if case["name"] == "positive" else 0)
            combined = blueprobe.observe_resources(capture, max_records=case["value"])
            assert combined["assets"] == report
            assert combined["references"] == blueprobe.references.observe(html, url, max_records=case["value"])
        else:
            with pytest.raises(ValueError, match="max_records"):
                blueprobe.assets.observe(html, url, max_records=case["value"])
            with pytest.raises(ValueError, match="max_records"):
                blueprobe.observe_resources(capture, max_records=case["value"])


def test_reference_token_stream_preserves_ascii_and_single_idref_semantics(no_network):
    html = ('<div id="a"></div><div id="b\u00a0c"></div>'
            '<div aria-labelledby=" a \t b\u00a0c a "></div>'
            '<div aria-activedescendant=" a "></div>'
            '<div aria-activedescendant="a b"></div>'
            '<div aria-activedescendant=" \t "></div>'
            '<label for=" a "></label><label for=""></label>'
            '<div aria-controls=" "></div>')
    full = blueprobe.references.observe(html)
    limited = blueprobe.references.observe(html, max_records=1)
    assert [(row["target"], row["status"]) for row in full["records"]] == [
        ("a", "resolved"), ("b\u00a0c", "resolved"), ("a", "resolved"),
        ("a", "resolved"), ("a b", "invalid_reference"),
        (" \t ", "empty_reference"), (" a ", "invalid_reference"),
        ("", "empty_reference"), (" ", "empty_reference"),
    ]
    assert full["counts"] == limited["counts"] == {
        "resolved": 4, "invalid_reference": 2, "empty_reference": 3,
    }
    assert full["references"] == limited["references"] == 9
    assert full["complete"] and not limited["complete"]
    assert limited["omitted_records"] == 8
    assert limited["records"] == full["records"][:1]


def test_reference_many_idrefs_memory_budget(no_network, resource_probe):
    import gc

    # Distinct seven-character tokens prevent single-character interning from
    # masking the old findall list's allocation cost.
    html = '<div aria-labelledby="' + " ".join(f"r{i:06d}" for i in range(200_000)) + '"></div>'
    assert len(html.encode("utf-8")) < 2 * 1024 * 1024
    def check(report):
        assert report["references"] == 200_000
        assert report["counts"] == {"missing": 200_000}
        assert report["omitted_records"] == 199_999
        assert report["status"] == "truncated" and not report["complete"]
        row, = report["records"]
        assert row["target"] == "r000000" and row["status"] == "missing"
        return True

    gc.collect()
    # Includes parsing, hashing, and the first retained row, not just tokens.
    receipt = resource_probe(
        lambda: blueprobe.references.observe(html, max_records=1),
        check=check,
        input_bytes=len(html.encode("utf-8")),
        max_peak_bytes=12 * 1024 * 1024 - 1,
    )
    assert receipt["passed"], receipt


def test_dom_wire_text_mutations_and_entity_equivalence(no_network):
    from html import escape

    original = ' {\r\n"かな":"がカ葛\U000e0100 👩\u200d💻 A1 & <>", "n":1.0}\r\n'
    html = '<div id="wire">' + escape(original) + '</div>'
    node = HtmlTree(html).css_first("#wire")
    assert node.text().encode("utf-8") == original.encode("utf-8")

    # Equivalent entity spelling is not exact HTML source recovery.
    equivalent = html.replace("&amp;", "&#38;")
    report = blueprobe.structure.compare(html, equivalent)
    assert not report["source_equal"] and report["structure_equal"]
    assert report["records"][0]["content_changed"] is False

    # The same parsed JSON can still be a corrupted transport payload.
    def accepted(candidate):
        report = blueprobe.structure.compare(html, candidate)
        return report["complete"] and report["structure_equal"]

    xp = blueprobe._vendored()
    report = xp.probe_reference_mutations(
        html, replacements=[
            ("が", "か\u3099"), ("カ", "ｶ"),
            ("葛\U000e0100", "葛"), ("👩\u200d💻", "👩💻"),
            ("1.0", "1e0"), ("\r\n", "\n"),
            ("&quot;かな&quot;", r"&quot;\u304b\u306a&quot;"),
        ], check=accepted,
    )
    assert report["passed"] and report["all_candidates_selected"], report
    assert report["detected"] == 8 and report["errors"] == 0


def _has(markup, signal):
    return signal in classify_document(markup)["signals"]


def test_internal_terms_and_repeated_warning_in_visible_text_are_signalled():
    term = "internal_term_in_visible_text"
    for markup, expected in (
        ("<p>設定は TOON で書きます。</p>", True),
        ("<p>ブラウザ内で Pyodide を動かします</p>", True),
        ("<p>MCP 経由で呼びます</p>", True),
        ("<p>llama.cpp で推論します</p>", True),
        ("<p>Jev と DRAgoWing の図</p>", True),
        ("<p>縦軸は zmin と zmax です</p>", True),
        ("<p>シーン JSON を読み込みます</p>", True),
        ("<p>seed 42 で実行します</p>", True),
        ("<p>cartoon と MCPS と seeds 420</p>", False),
        ("<p>例です。</p><pre>TOON MCP</pre>", False),
        ("<p><span hidden>Pyodide</span>表示</p>", False),
    ):
        assert _has(markup, term) is expected, markup
    warning = "repeated_warning_symbol"
    for markup, expected in (
        ("<p>⚠ ⚠ 保存されていません</p>", True),
        ("<p>⚠️⚠️ 注意</p>", True),
        ("<p>⚠ 注意</p><p>⚠ 別の注意</p>", False),
        ("<p>⚠ 一度だけ</p>", False),
    ):
        assert _has(markup, warning) is expected, markup


def test_document_language_mismatch_and_mixed_language_labels_are_signalled():
    mismatch = "document_language_mismatch"
    assert _has('<html lang="en"><body><h1>作品一覧</h1><p>GIF demos</p></body></html>', mismatch)
    assert not _has('<html lang="en"><body><h1>Portfolio</h1></body></html>', mismatch)
    assert not _has('<html lang="ja"><body><h1>作品一覧</h1></body></html>', mismatch)
    assert _has('<html lang="ja"><body><h1>Portfolio</h1></body></html>', mismatch)
    assert not _has('<html lang="en"><body><p><span hidden>日本語</span>English</p></body></html>', mismatch)
    assert not _has('<body><h1>作品一覧</h1></body>', mismatch)
    mixed = "mixed_language_label"
    assert _has('<html lang="ja"><p>I · fall · 占有 0 · 消去 0</p></html>', mixed)
    assert _has('<html lang="ja"><p>占有 fall</p></html>', mixed)
    assert not _has('<html lang="ja"><p>PDF工房の様式</p></html>', mixed)
    assert not _has('<html lang="ja"><p>GIF demos</p></html>', mixed)
    long_text = "ブラウザテストを実際の Chromium で動かした様子を、いろいろな道具について順番に並べて紹介する長い説明の文章です。"
    assert not _has(f'<html lang="ja"><p>{long_text}</p></html>', mixed)


def test_duplicate_descriptions_and_missing_ui_references_are_signalled():
    duplicate = "duplicate_visible_description"
    same = "ブラウザテストを実際の Chromium で動かした様子"
    assert _has(f'<ul><li><p>{same}</p></li><li><p>別の説明です、こちらは違います</p></li>'
                f'<li><p>{same}</p></li></ul>', duplicate)
    assert not _has(f'<ul><li><p>{same}</p></li><li><p>別の説明です、こちらは違います</p></li></ul>', duplicate)
    assert not _has('<ul><li>保存する</li><li>保存する</li></ul>', duplicate)
    assert not _has(f'<p>{same}</p><p hidden>{same}</p>', duplicate)
    missing = "missing_ui_reference"
    assert _has('<section id="unit-studio"><p>⚙ 画面デザイン で切り替えられます。</p><button>保存</button></section>', missing)
    assert not _has('<section><p>⚙ 画面デザイン で切り替えられます。</p>'
                    '<details><summary>⚙️ 画面デザイン</summary><p>標準</p></details></section>', missing)
    assert _has('<p>「書き出す」ボタンを押してください。</p><button>保存</button>', missing)
    assert not _has('<p>「書き出す」ボタンを押してください。</p><button>書き出す</button>', missing)
    assert not _has('<p>「吾輩は猫である」という小説です。</p>', missing)
    assert not _has('<p><button>⚙ 画面デザイン</button></p>', missing)
