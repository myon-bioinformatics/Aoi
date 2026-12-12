"""Saved-content evidence: text is distinct from metadata and unread media."""

import hashlib, json

import pytest

import blueprobe

pytestmark = pytest.mark.usefixtures("no_network")


def test_readable_blocks_preserve_negation_numbers_unicode_and_source_order():
    html = ('<body><nav>menu</nav><main>outside'
            '<article><h1>注意</h1><div>before<p>利益は<b>ありません</b>。１２３円、x²。🙂</p>'
            'after<p>one<br>two</p><pre>  a\n\tb  </pre></div></article>'
            '</main><footer>footer</footer></body>')
    report = blueprobe.content.observe(html, url="https://example.test/post")
    assert report["schema"] == "blueprobe-content/1"
    assert report["source_sha256"] == hashlib.sha256(html.encode()).hexdigest()
    assert report["url"] == "https://example.test/post"
    assert report["scope_strategy"] == "article"
    assert report["scope_count"] == 1
    assert [row["text"] for row in report["records"]] == [
        "注意", "before", "利益はありません。１２３円、x²。🙂", "after", "one", "two", "  a\n\tb  ",
    ]
    assert report["complete"] and report["omitted_records"] == 0
    tree = blueprobe.HtmlTree(html)
    nodes = list(blueprobe._walk_elements(tree.root))
    assert {nodes[row["scope"]].tag for row in report["records"]} == {"article"}
    assert all(nodes[row["node"]].tag == row["tag"] for row in report["records"])


def test_hidden_inert_and_default_ui_do_not_become_body_evidence():
    html = ('<head><title>Title</title><meta property="og:description" content="Meta"></head>'
            '<main><p>Visible<span hidden>hidden</span><span aria-hidden="TRUE">aria</span>'
            '<span style="display: none">style</span> body.</p>'
            '<script>bad()</script><style>.x{}</style><template><article>template</article></template>'
            '<noscript>fallback</noscript><aside>aside</aside><footer>footer</footer>'
            '<div role="navigation">navigation</div><button>follow</button></main>')
    report = blueprobe.content.observe(html)
    assert [(row["kind"], row["text"]) for row in report["records"]] == [
        ("metadata", "Title"), ("metadata", "Meta"), ("text", "Visible body."),
    ]
    assert all(row["scope"] is None for row in report["records"][:2])
    assert report["complete"] and report["excluded_elements"] >= 10
    explicit = blueprobe.content.observe(html, selector="button")
    assert [row["text"] for row in explicit["records"] if row["kind"] == "text"] == ["follow"]


def test_media_declarations_alt_and_metadata_are_separate_from_observed_text():
    html = ('<meta name="description" content="not a transcript"><article><p>Caption</p>'
            '<img src="photo.png" alt="An author-provided claim"><img src="unknown.png">'
            '<video><source src="clip.mp4"><track kind="captions" src="clip.vtt" srclang="ja">'
            'unsupported player</video><audio src="a.wav">audio fallback</audio></article>')
    report = blueprobe.content.observe(html)
    assert [row["text"] for row in report["records"] if row["kind"] == "text"] == ["Caption"]
    assert [row["text"] for row in report["records"] if row["kind"] == "image_alt"] == ["An author-provided claim"]
    media = [row for row in report["records"] if row["kind"] == "media"]
    assert [row["tag"] for row in media] == ["img", "img", "video", "source", "track", "audio"]
    assert all(row["status"] == "declared" and row["text"] == "" for row in media)
    assert media[4]["media_kind"] == "captions" and media[4]["src"] == "clip.vtt"
    # Complete retention of static body evidence does not certify decoded media.
    assert report["complete"]
    assert not blueprobe.content.observe('<img alt="Only an attribute">')["complete"]


@pytest.mark.parametrize("html,strategy", [
    ("<main><p>body</p></main>", "main"),
    ('<div role="main"><p>body</p></div>', "main"),
    ("<body><p>body</p></body>", "body"),
    ("<p>body</p>", "document"),
])
def test_fallback_scopes_are_explicit(html, strategy):
    report = blueprobe.content.observe(html)
    assert report["scope_strategy"] == strategy
    assert report["complete"]
    assert report["records"][0]["text"] == "body"


def test_nested_and_multiple_scopes_keep_identity_without_duplicate_text():
    html = '<article id="a">A<article>B</article>C</article><article id="b">D</article>'
    report = blueprobe.content.observe(html)
    assert report["scope_count"] == 2
    assert [row["text"] for row in report["records"]] == ["A", "B", "C", "D"]
    assert [row["scope"] for row in report["records"]] == [0, 0, 0, 2]
    assert blueprobe.content.observe(html, selector="article")["records"] == report["records"]
    partial = blueprobe.content.observe(html + "<article></article>")
    assert partial["empty_scopes"] == 1 and partial["status"] == "partial"
    assert not partial["complete"]


@pytest.mark.parametrize("html", ["", "   ", "\u3000", "<article></article>", "<p hidden>hidden</p>",
                                      '<meta name="description" content="Only metadata">'])
def test_empty_or_metadata_only_content_is_not_complete(html):
    assert not blueprobe.content.observe(html)["complete"]


def test_missing_or_unsupported_selectors_do_not_fall_back_to_other_text():
    report = blueprobe.content.observe("<main>available</main>", selector="#missing")
    assert report["status"] == "selector_missing" and report["scope_count"] == 0
    assert report["records"] == [] and not report["complete"]
    with pytest.raises(ValueError, match="unsupported selector"):
        blueprobe.content.observe("<p>A</p>", selector="p:hover")


def test_omitted_block_ui_does_not_join_unrelated_words():
    report = blueprobe.content.observe("<article>before<nav>menu</nav>after</article>")
    assert [row["text"] for row in report["records"]] == ["before", "after"]


def test_record_count_and_byte_limits_count_all_omitted_evidence(monkeypatch):
    html = "<article>" + "".join(f"<p>row {i}</p>" for i in range(8)) + "</article>"
    full = blueprobe.content.observe(html)
    limited = blueprobe.content.observe(html, max_records=2)
    assert limited["records"] == full["records"][:2]
    assert limited["counts"] == {"text": 8}
    assert limited["omitted_records"] == 6 and not limited["complete"]
    monkeypatch.setattr(blueprobe, "_OBSERVATION_RECORD_BYTE_LIMIT", 250)
    bounded = blueprobe.content.observe(html)
    assert 0 < len(bounded["records"]) < 8
    assert len(json.dumps(bounded["records"], ensure_ascii=True, separators=(",", ":"))) <= 250
    assert bounded["counts"] == full["counts"]
    assert bounded["status"] == "truncated" and not bounded["complete"]


def test_deep_markup_is_iterative_and_invalid_inputs_are_rejected():
    html = "<div>" * 2000 + "not 0, ０" + "</div>" * 2000
    assert blueprobe.content.observe(html)["records"][0]["text"] == "not 0, ０"
    for limit in (0, True, 1.5, 100001):
        with pytest.raises(ValueError, match="max_records"):
            blueprobe.content.observe("<p>body</p>", max_records=limit)
    for invalid in (b"html", "x" * (2 * 1024 * 1024 + 1)):
        with pytest.raises(ValueError, match="HTML"):
            blueprobe.content.observe(invalid)


def test_deep_title_preserves_literal_rcdata_without_recursive_walk():
    title = "<div>" * 2000 + "１２３ is not 0" + "</div>" * 2000
    html = "<head><title>" + title + "</title></head><article>body</article>"
    report = blueprobe.content.observe(html)
    # The supported HTMLParser treats title markup as RCDATA, not child divs.
    assert [(row["kind"], row["text"]) for row in report["records"]] == [
        ("metadata", title), ("text", "body"),
    ]
    assert report["complete"]


def test_content_cli_outputs_same_observation_and_visible_failure(tmp_path, capsys):
    page = tmp_path / "page.html"
    html = "<article><p>否定ではない。</p></article>"
    page.write_text(html, encoding="utf-8")
    assert blueprobe.main(["content", str(page), "--format", "json", "--strict"]) == 0
    assert json.loads(capsys.readouterr().out) == blueprobe.content.observe(html)
    assert blueprobe.main(["content", str(page), "--selector", "#missing", "--strict"]) == 1
    assert "selector_missing" in capsys.readouterr().out
    assert blueprobe.main(["content", str(page), "--selector", "p:hover"]) == 2
    assert "unsupported selector" in capsys.readouterr().err


def test_content_cli_reuses_browser_capture_hash_and_url_validation(tmp_path, capsys):
    html, url = "<article>saved body</article>", "https://example.test/post"
    capture = {"schema": "btk-browser-dom/1", "source_kind": "dom", "html": html, "url": url,
               "html_sha256": hashlib.sha256(html.encode()).hexdigest()}
    path = tmp_path / "capture.json"
    path.write_text(json.dumps(capture), encoding="utf-8")
    assert blueprobe.main(["content", str(path), "--format", "json", "--strict"]) == 0
    assert json.loads(capsys.readouterr().out) == blueprobe.content.observe(html, url=url)
    assert blueprobe.main(["content", str(path), "--url", "https://example.test/other"]) == 2
    assert "conflicts" in capsys.readouterr().err
    capture["html"] = "<article>changed body</article>"
    path.write_text(json.dumps(capture), encoding="utf-8")
    assert blueprobe.main(["content", str(path), "--strict"]) == 2
    assert "html_sha256 mismatch" in capsys.readouterr().err
