"""BlueProbe — 観測する。解釈はあとで。

取得元（source）に依存しない部分だけを置く。
  - normalize(): 表記揺れの吸収。何をしたかは記録単位で残す
  - Report: 1ページを読んだ結果の契約。採用したもの以外も必ず数える
  - inspect(): 取得済みのページを再解析して集計する。ネットワークには出ない

取得元ごとの読み方は別モジュールに置き、次の2つを持たせる:
  pages(scope)        -> [(key, url, group)]   取得すべきページの一覧
  parse(html, url)    -> Report               1ページの観測結果
汎用の取得元 html_source（HtmlSource）と、保存済みページの供給元の契約（SnapshotSupplier）はここにある。

標準ライブラリだけで動く観測ツールも同じファイルにある（Python からは blueprobe.<tool>.observe(...)）:
  \U0001f50e python blueprobe.py URL | --classify HTML | --source NAME --cache DIR   ページの構造
  \U0001f3f7️ python blueprobe.py names PAGE      操作要素・画像の名前（accname の近似）
  \U0001f9ed python blueprobe.py headings PAGE   見出し階層とランドマーク
  python blueprobe.py references PAGE   明示的な DOM ID 参照の観測
  python blueprobe.py structure BEFORE AFTER   保存済み DOM の構造差分
  python blueprobe.py assets PAGE --url URL   明示的な資産 URL の観測
  python blueprobe.py scripts PAGE   script 要素の本数・inline バイト・同じ src の重複
  python blueprobe.py content PAGE   保存済み本文・代替テキスト・メディア宣言の観測
  python blueprobe.py marks PAGE     jsname・jscontroller・jsaction、section 内の svg、strong、data-aioc 付近の DOM
  \U0001f600 python blueprobe.py emoji PAGE      絵文字の位置と表記
  \U0001f310 python blueprobe.py web DIR         保存済み Web 観測とソース一覧
  \U0001f9fc python blueprobe.py hygiene PAGE   CSS 重複・@layer 競合・title/landmark/img/head・inline module の重複と丸め

DOM パターン表と、その判定に使う HTML 木もここにある。木は html.parser で組み立てる。

Aoi の原則との対応:
  Observe Before Explaining  … 原文(raw)と読み取った値(derived)を同じ記録に並べる
  Never Hide Unknowns        … unknown は件数と原文を残す
  Separate Facts From Explanations … ここでは勝敗も点差も計算しない
"""

from __future__ import annotations

import argparse, hashlib, importlib, json, math, re, sys, unicodedata
from collections import Counter; from collections.abc import Iterable, Iterator; from html.parser import HTMLParser; from pathlib import Path
from types import SimpleNamespace; from typing import Protocol, TypedDict, runtime_checkable

NORMALIZATION = "nul->U+FFFD, NFKC, collapse-whitespace"


def normalize(text: str) -> str:
    """NUL は U+FFFD に置き換え（黙って消さない）、NFKC、連続空白を1つに。"""
    text = unicodedata.normalize("NFKC", text.replace("\x00", "�"))
    return " ".join(text.split())


def new_report() -> dict:
    """1ページ（または複数ページの合計）の観測結果。

    records : 採用した観測。key で一意
    counts  : 採用しなかったものの区分ごとの件数（例: cancelled, non_regular）
    unknown : どの区分にも当たらなかったもの。原文を残す
    """
    return {"records": [], "counts": Counter(), "unknown": []}


def merge(total: dict, part: dict, key: str = "key") -> dict:
    """結果を足し合わせる。同じ key の記録は最初のものを残す。"""
    seen = {r[key] for r in total["records"]}
    total["records"] += [r for r in part["records"] if r[key] not in seen]
    total["counts"].update(part["counts"])
    total["unknown"] += part["unknown"]
    return total


def load_source(name: str):
    """取得元を名前で読み込む。html_source はこのファイルの HtmlSource、ほかはモジュール名（例: probelib.<name>）。"""
    if not re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*", name):
        raise ValueError(f"invalid source name: {name!r}")
    return HtmlSource() if name == "html_source" else importlib.import_module(name)


def mask_digits(text: str) -> str:
    """docs に未知表記の「形」だけ残すため、数字を # に伏せる。"""
    return re.sub(r"[0-9０-９]", "#", text)


def inspect(source, pages: Iterable[tuple[str, str, str, str]], records_out: list | None = None) -> list[dict]:
    """取得済みページ (key, url, group, html) を再解析し、group ごとに集計する。

    ネットワークには出ない。解析ルールを直したら、これだけを何度でも回す。
    """
    return _inspect(source.parse, pages, records_out)


def inspect_snapshots(source, supplier, entries=None, records_out=None) -> list[dict]:
    """供給元（SnapshotSupplier）の保存済み本文を、オフラインで再解析する。

    entries を省くと supplier.entries()（既定の行）を読む。指定すれば、その取得時点の行を読む。
    parse_snapshot を持つ source には html-snapshot/1 の記録を、それ以外には本文を渡す。
    照合の失敗は parser を呼ぶ前に止まり、再取得で置き換えない。
    """
    snapshot_parser = getattr(source, 'parse_snapshot', None)
    if entries is None:
        entries = list(supplier.entries())

    def pages():
        for entry in entries:
            if snapshot_parser is not None:
                snapshot = supplier.snapshot(entry)
                payload = snapshot if snapshot['html'] else ''
            else:
                payload = supplier.body(entry)
            yield entry['key'], entry['url'], entry['group'], payload

    parser = (lambda snapshot, url: snapshot_parser(snapshot)) if snapshot_parser is not None else source.parse
    return _inspect(parser, pages(), records_out)


def inspect_queryu_cache(source, cache, entries=None, records_out=None) -> list[dict]:
    """QueRyu の Cache を供給元として再解析する（QueRyuCacheSource 経由）。"""
    return inspect_snapshots(source, QueRyuCacheSource(cache), entries, records_out)


def _inspect(parser, pages, records_out):
    groups: dict[str, dict] = {}
    for key, url, group, html in pages:
        g = groups.setdefault(group, {"pages": 0, "empty": 0, "report": new_report()})
        if not html:
            g["empty"] += 1
            continue
        g["pages"] += 1
        merge(g["report"], parser(html, url))
    rows = []
    for group, g in sorted(groups.items()):
        r = g["report"]
        if records_out is not None:
            records_out += r["records"]
        rows.append({
            "group": group, "pages": g["pages"], "empty_pages": g["empty"],
            "records": len(r["records"]), **{f"n_{k}": v for k, v in sorted(r["counts"].items())},
            "unknown": len(r["unknown"]),
            "unknown_shapes": sorted({mask_digits(u["raw"]) for u in r["unknown"]})[:5],
        })
    return rows


def to_markdown(rows: list[dict], title: str, checks: list[dict] | None = None) -> str:
    """checks は source.check() の返り値（{"group", "ok", "text"} の並び）。"""
    cols = sorted({k for r in rows for k in r if k != "unknown_shapes"}, key=lambda k: (k != "group", k))
    lines = [f"# {title}", "", "取得済みページの再解析結果（自動生成）。ネットワークには出ていない。", "",
             "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r.get(c, 0)) for c in cols) + " |" for r in rows]
    if checks:
        lines += ["", "## 取りこぼしの確認（既知値との照合）", "", *[f"- {c['text']}" for c in checks]]
    shapes = [(r["group"], r["unknown_shapes"]) for r in rows if r["unknown_shapes"]]
    if shapes:
        lines += ["", "## 未知の表記（数字は # に伏せた形）", ""]
        lines += [f"- {g}: " + ", ".join(f"`{s!r}`" for s in ss) for g, ss in shapes]
    return "\n".join(lines) + "\n"


_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class DomCategory(TypedDict):
    key: str
    label: str


class DomPattern(TypedDict):
    key: str
    label: str
    category: str
    selector: str
    description: str
    example_sites: list[str]


class PatternMatch(TypedDict):
    pattern: DomPattern
    score: int
    matched_nodes: int
    selector_used: str


class TableObservation(TypedDict):
    index: int
    kind: str  # "data" | "layout"
    reasons: list[str]
    rows: int
    nested: bool


class StructuredData(TypedDict):
    json_ld_types: list[str]
    json_ld_invalid: int
    microdata_types: list[str]
    itemprops: list[str]
    opengraph: dict[str, str]


class DocumentClassification(TypedDict):
    schema: str
    status: str  # "matched" | "fallback" | "client_rendered" | "insufficient" | "empty"
    patterns: list[PatternMatch]
    signals: list[str]
    landmarks: dict[str, int]
    articles: dict[str, int]
    structured_data: StructuredData
    shadow_roots: dict[str, int]
    tables: list[TableObservation]
    text_chars: int
    hashed_class_ratio: float


class DuplicateAttribute(TypedDict):
    tag: str
    attribute: str
    values: list[str | None]
    line: int
    column: int


class _TextNode:
    __slots__ = ("tag", "attributes", "parent", "prev", "data")

    def __init__(self, data: str, parent: "_Element") -> None:
        self.tag = "-text"
        self.attributes: dict[str, str | None] = {}
        self.parent = parent
        self.prev: _Element | _TextNode | None = None
        self.data = data

    def text(self, deep: bool = True) -> str:
        return self.data


class _Element:
    __slots__ = ("tag", "attributes", "parent", "prev", "children")

    def __init__(self, tag: str, attrs: dict[str, str | None], parent: "_Element | None") -> None:
        self.tag = tag
        self.attributes = attrs
        self.parent = parent
        self.prev: _Element | _TextNode | None = None
        self.children: list[_Element | _TextNode] = []

    def iter(self) -> Iterator["_Element"]:
        """Direct element children. Text nodes stay on .prev for sibling walks."""
        for child in self.children:
            if isinstance(child, _Element):
                yield child

    def text(self, deep: bool = True) -> str:
        parts: list[str] = []

        def walk(node: _Element) -> None:
            for child in node.children:
                if isinstance(child, _TextNode):
                    parts.append(child.data)
                elif deep:
                    walk(child)

        walk(self)
        return "".join(parts)


class _HtmlBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Element("#document", {}, None)
        self._current = self.root
        self.duplicate_attributes: list[DuplicateAttribute] = []

    def _element(self, tag: str, attrs: list[tuple[str, str | None]]) -> _Element:
        attributes: dict[str, str | None] = {}
        duplicates: dict[str, list[str | None]] = {}
        for key, value in attrs:
            if key in attributes:
                duplicates.setdefault(key, [attributes[key]]).append(value)
            attributes[key] = value
        if duplicates:
            line, column = self.getpos()
            for key in attributes:
                if key in duplicates:
                    self.duplicate_attributes.append({
                        "tag": tag, "attribute": key, "values": duplicates[key],
                        "line": line, "column": column,
                    })
        return _Element(tag, attributes, self._current)

    def _append(self, node: _Element | _TextNode) -> None:
        if self._current.children:
            node.prev = self._current.children[-1]
        self._current.children.append(node)

    def _close_through(self, tags: set[str], stop: set[str]) -> None:
        """Close an open table cell or row. Do not invent a missing ``tr``."""
        node: _Element | None = self._current
        while node is not None and node is not self.root:
            if node.tag in tags:
                if node.parent is not None:
                    self._current = node.parent
                return
            if node.tag in stop:
                return
            node = node.parent

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"td", "th"}:
            self._close_through({"td", "th"}, {"table", "template"})
        elif tag == "tr":
            self._close_through({"td", "th"}, {"table", "template"})
            self._close_through({"tr"}, {"table", "template"})
        node = self._element(tag, attrs)
        self._append(node)
        if tag not in _VOID:
            self._current = node

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._append(self._element(tag, attrs))

    def handle_endtag(self, tag: str) -> None:
        node: _Element | None = self._current
        while node is not None and node is not self.root and node.tag != tag:
            node = node.parent
        if node is not None and node is not self.root and node.parent is not None:
            self._current = node.parent

    def handle_data(self, data: str) -> None:
        self._append(_TextNode(data, self._current))


class HtmlTree:
    """html.parser tree with the CSS subset the pattern table and source readers use.

    Supported: a tag, ``#id``, ``.class``, ``[attr]``, ``[attr=value]``,
    descendant whitespace, and the child combinator ``>``. Anything else raises
    ValueError, including selector lists (``a, b``), ``+``, ``~``, and pseudos.

    An open ``td``/``th``/``tr`` closes when the next cell or row starts, which
    is the markup variant the calendar reader already accepts. A missing ``tr``
    is not invented.

    ``duplicate_attributes`` records each repeated name within a start tag,
    in element order then first attribute occurrence order. Names and values
    come from HTMLParser (lowercase names, decoded values, None for valueless
    attributes); line is 1-based and column is the 0-based start-tag offset.
    The existing node ``attributes`` dictionary still keeps the last value.
    """

    def __init__(self, html: str) -> None:
        builder = _HtmlBuilder()
        builder.feed(html)
        builder.close()
        self.root = builder.root
        self.duplicate_attributes = builder.duplicate_attributes

    def css(self, selector: str) -> list[_Element]:
        compounds, combinators = _parse_selector(selector)
        return [node for node in _walk_elements(self.root) if _selector_matches(node, compounds, combinators)]

    def css_first(self, selector: str) -> _Element | None:
        found = self.css(selector)
        return found[0] if found else None


def _walk_elements(node: _Element) -> Iterator[_Element]:
    # Preserve preorder without a Python recursion frame per DOM ancestor.
    stack = [iter(node.children)]
    while stack:
        try:
            child = next(stack[-1])
        except StopIteration:
            stack.pop()
            continue
        if isinstance(child, _Element):
            yield child
            stack.append(iter(child.children))


def _parse_selector(selector: str) -> tuple[list[tuple], list[str]]:
    if not isinstance(selector, str) or not selector.strip():
        raise ValueError(f"unsupported selector: {selector!r}")
    _reject_unsupported(selector)
    compounds: list[tuple] = []
    combinators: list[str] = []
    expect = "compound"
    for part in _selector_parts(selector):
        if part in {" ", ">"}:
            if expect != "combinator":
                raise ValueError(f"unsupported selector: {selector!r}")
            combinators.append(part)
            expect = "compound"
        else:
            if expect != "compound":
                raise ValueError(f"unsupported selector: {selector!r}")
            compounds.append(_compound(part, selector))
            expect = "combinator"
    if expect != "combinator" or not compounds:
        raise ValueError(f"unsupported selector: {selector!r}")
    return compounds, combinators


def _reject_unsupported(selector: str) -> None:
    quote = ""
    i = 0
    while i < len(selector):
        ch = selector[i]
        if quote:
            if ch == quote:
                quote = ""
            i += 1
            continue
        if ch in "'\"":
            quote = ch
            i += 1
            continue
        if ch == "[":
            end = selector.find("]", i)
            if end < 0:
                raise ValueError(f"unsupported selector: {selector!r}")
            _attribute(selector[i + 1:end], selector)
            i = end + 1
            continue
        if ch in ":+~*,":
            raise ValueError(f"unsupported selector: {selector!r}")
        i += 1


def _attribute(body: str, selector: str) -> None:
    for operator in ("*=", "^=", "$=", "~=", "|="):
        if operator in body:
            raise ValueError(f"unsupported selector: {selector!r}")
    if body.count("=") > 1 or not body.strip():
        raise ValueError(f"unsupported selector: {selector!r}")
    name = body.split("=", 1)[0].strip()
    if not name:
        raise ValueError(f"unsupported selector: {selector!r}")


def _selector_parts(selector: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    i = 0
    while i < len(selector):
        ch = selector[i]
        if ch in " \t\r\n":
            if buf:
                parts.append("".join(buf))
                buf = []
            i += 1
            while i < len(selector) and selector[i] in " \t\r\n":
                i += 1
            if i < len(selector) and selector[i] == ">":
                parts.append(">")
                i += 1
                while i < len(selector) and selector[i] in " \t\r\n":
                    i += 1
                continue
            if not parts or parts[-1] not in {" ", ">"}:
                parts.append(" ")
            continue
        if ch == ">":
            if buf:
                parts.append("".join(buf))
                buf = []
            parts.append(">")
            i += 1
            while i < len(selector) and selector[i] in " \t\r\n":
                i += 1
            continue
        if ch == "[":
            end = selector.find("]", i)
            buf.append(selector[i:end + 1])
            i = end + 1
            continue
        buf.append(ch)
        i += 1
    if buf:
        parts.append("".join(buf))
    return parts


def _compound(text: str, selector: str) -> tuple:
    tag: str | None = None
    ident: str | None = None
    classes: list[str] = []
    attrs: list[tuple[str, str | None]] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "#":
            j = i + 1
            while j < len(text) and text[j] not in ".#[":
                j += 1
            ident = text[i + 1:j]
            if not ident:
                raise ValueError(f"unsupported selector: {selector!r}")
            i = j
        elif ch == ".":
            j = i + 1
            while j < len(text) and text[j] not in ".#[":
                j += 1
            name = text[i + 1:j]
            if not name:
                raise ValueError(f"unsupported selector: {selector!r}")
            classes.append(name)
            i = j
        elif ch == "[":
            body = text[i + 1:text.find("]", i)].strip()
            if "=" in body:
                raw_name, value = body.split("=", 1)
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                    value = value[1:-1]
                attrs.append((raw_name.strip(), value))
            else:
                attrs.append((body, None))
            i = text.find("]", i) + 1
        else:
            if tag is not None or ident is not None or classes or attrs:
                raise ValueError(f"unsupported selector: {selector!r}")
            j = i
            while j < len(text) and text[j] not in ".#[":
                j += 1
            tag = text[i:j].lower()
            if not tag or not tag.replace("-", "").isalnum():
                raise ValueError(f"unsupported selector: {selector!r}")
            i = j
    if tag is None and ident is None and not classes and not attrs:
        raise ValueError(f"unsupported selector: {selector!r}")
    return tag, ident, tuple(classes), tuple(attrs)


def _compound_match(node: _Element, compound: tuple) -> bool:
    tag, ident, classes, attrs = compound
    if tag is not None and node.tag != tag:
        return False
    have = node.attributes
    if ident is not None and have.get("id") != ident:
        return False
    if classes:
        got = set((have.get("class") or "").split())
        if any(name not in got for name in classes):
            return False
    for name, value in attrs:
        if name not in have:
            return False
        if value is not None and have.get(name) != value:
            return False
    return True


def _selector_matches(node: _Element, compounds: list[tuple], combinators: list[str]) -> bool:
    current: _Element | None = node
    if not _compound_match(current, compounds[-1]):
        return False
    for index in range(len(compounds) - 2, -1, -1):
        assert current is not None
        current = current.parent
        if combinators[index] == ">":
            if current is None or current.tag == "#document" or not _compound_match(current, compounds[index]):
                return False
        else:
            while current is not None and current.tag != "#document" and not _compound_match(current, compounds[index]):
                current = current.parent
            if current is None or current.tag == "#document":
                return False
    return True


SCHEMA = "blueprobe-dom-patterns/1"

CATEGORIES: list[DomCategory] = [
    {"key": "repository_readme", "label": "リポジトリ README / Markdown プレビュー"},
    {"key": "article_reader", "label": "記事・ブログ・ニュース本文 (Article / Reader)"},
    {"key": "documentation", "label": "技術ドキュメント・解説ページ (Documentation)"},
    {"key": "portfolio_bio", "label": "ポートフォリオ・自己紹介・Profile 領域"},
    {"key": "reader_view", "label": "テキスト重視リーダービュー (Reader View)"},
    {"key": "social", "label": "SNS・タイムライン・コメントスレッド (Feed / Thread)"},
    {"key": "ecommerce", "label": "EC 商品詳細・商品一覧 (Product)"},
    {"key": "forum", "label": "Q&A・フォーラム (Question / Answer)"},
    {"key": "dashboard", "label": "ダッシュボード・カード／ウィジェット格子 (Dashboard Grid)"},
    {"key": "generic", "label": "汎用メインコンテンツ領域 (Generic Main)"},
]

DOM_PATTERNS: dict[str, DomPattern] = {
    "github_readme": {
        "key": "github_readme",
        "label": "GitHub README / Markdown Body",
        "category": "repository_readme",
        "selector": "article.markdown-body, .markdown-body",
        "description": "GitHub や Git ホスティングサービスの README プレビュー・Markdown 描画領域",
        "example_sites": ["GitHub", "Forgejo / Gitea", "npm / PyPI README"],
    },
    "article_body": {
        "key": "article_body",
        "label": "Article / Blog Main Body",
        "category": "article_reader",
        "selector": "article, [role='main'] article, .article-body, .entry-content, .post-content",
        "description": "ニュース記事・技術ブログ・メディアサイトの主要記事本文領域",
        "example_sites": ["Tech Blogs", "News Articles", "WordPress Posts"],
    },
    "documentation_main": {
        "key": "documentation_main",
        "label": "Documentation Main Section",
        "category": "documentation",
        "selector": "main, [role='main'], article.doc-content, .docs-content, .md-content",
        "description": "技術ドキュメントやライブラリ解説ページのメインコンテンツ領域",
        "example_sites": ["Read the Docs", "Docusaurus", "MkDocs", "Sphinx"],
    },
    "portfolio_profile": {
        "key": "portfolio_profile",
        "label": "Portfolio / Profile Section",
        "category": "portfolio_bio",
        "selector": "section#about, #about, .profile, .portfolio, section.bio, #portfolio",
        "description": "ポートフォリオサイトや開発者・著者の自己紹介 (About/Profile) 領域",
        "example_sites": ["Personal Portfolio", "GitHub Pages Portfolio", "Resume Sites"],
    },
    "reader_page": {
        "key": "reader_page",
        "label": "Distraction-free Reader View",
        "category": "reader_view",
        "selector": "#reader-content, .reader-view, article, main",
        "description": "リーダーモードやノイズを除去したテキスト閲覧領域",
        "example_sites": ["Reader View", "Web Clipper", "Simplified Article"],
    },
    "generic_main": {
        "key": "generic_main",
        "label": "Generic Main Region",
        "category": "generic",
        "selector": "main, #main, #content, .main-content",
        "description": "HTML5 標準の main タグおよび一般的な主要コンテンツ領域",
        "example_sites": ["Generic Web Pages"],
    },
    "social_timeline": {
        "key": "social_timeline",
        "label": "Social Timeline / Comment Thread",
        "category": "social",
        "selector": "[role='feed'], [role='feed'] > article, .timeline, .thread-comments, .comment-list",
        "description": "投稿カードが繰り返すタイムライン（ARIA feed）やコメントスレッド",
        "example_sites": ["SNS Timeline", "Mastodon", "Blog Comments"],
    },
    "ecommerce_product": {
        "key": "ecommerce_product",
        "label": "E-commerce Product Detail / Grid",
        "category": "ecommerce",
        "selector": "[itemtype='https://schema.org/Product'], [itemtype='http://schema.org/Product'], "
                    "[itemprop='price'], .product-detail, .product-grid",
        "description": "商品名・価格を持つ商品詳細（microdata Product）や商品一覧グリッド",
        "example_sites": ["EC Product Page", "Shop Category Grid"],
    },
    "forum_qa": {
        "key": "forum_qa",
        "label": "Q&A / Forum Question and Answers",
        "category": "forum",
        "selector": "[itemtype='https://schema.org/Question'], [itemtype='https://schema.org/Answer'], "
                    "[itemprop='acceptedAnswer'], [itemprop='suggestedAnswer'], .question, .answer",
        "description": "質問と回答の組（microdata Question/Answer、.question/.answer）",
        "example_sites": ["Stack Overflow", "Q&A Forums"],
    },
    "dashboard_grid": {
        "key": "dashboard_grid",
        "label": "Dashboard Card / Widget Grid",
        "category": "dashboard",
        "selector": ".dashboard, .widget-card, .grid-item, .card-grid",
        "description": "分析ツールや管理画面のカード・ウィジェットが並ぶ格子",
        "example_sites": ["Analytics Dashboard", "Admin Console"],
    },
}


def _pattern_copy(pattern: DomPattern) -> DomPattern:
    return {
        "key": pattern["key"],
        "label": pattern["label"],
        "category": pattern["category"],
        "selector": pattern["selector"],
        "description": pattern["description"],
        "example_sites": list(pattern["example_sites"]),
    }


def list_patterns() -> list[DomPattern]:
    """Return all pattern metadata dicts for dropdown UI choices or CLI selection."""
    return [_pattern_copy(pattern) for pattern in DOM_PATTERNS.values()]


def list_categories() -> list[DomCategory]:
    """Return category options."""
    return [DomCategory(key=category["key"], label=category["label"]) for category in CATEGORIES]


def get_pattern(pattern_key: str) -> DomPattern:
    """Retrieve pattern metadata dict by key or alias.

    Raises ValueError if pattern_key is unknown.
    """
    if not isinstance(pattern_key, str) or not pattern_key.strip():
        raise ValueError("pattern_key must be a non-empty string")
    key = pattern_key.strip().lower()
    if key not in DOM_PATTERNS:
        valid_keys = ", ".join(sorted(DOM_PATTERNS.keys()))
        raise ValueError(f"unknown pattern key {pattern_key!r}. Valid keys: {valid_keys}")
    return _pattern_copy(DOM_PATTERNS[key])


def get_selector_for_pattern(pattern_key: str) -> str:
    """Get the CSS selector corresponding to a pattern key."""
    return get_pattern(pattern_key)["selector"]


def _pattern_counts(elements: Iterable[_Element], *, visible_only: bool = False) -> dict[str, int]:
    """Count each distinct preset selector from a shared element traversal."""
    counts = {part.strip(): 0 for pattern in DOM_PATTERNS.values()
              for part in pattern["selector"].split(",") if part.strip()}
    compiled = [(sub, *_parse_selector(sub)) for sub in counts]
    for node in elements:
        visible = not visible_only
        for sub, compounds, combinators in compiled:
            if not _selector_matches(node, compounds, combinators):
                continue
            if not visible:
                if not _visible_text(node):
                    break  # This element cannot contribute to any visible-text match.
                visible = True
            counts[sub] += 1
    return counts


def detect_pattern(html: str) -> list[PatternMatch]:
    """Analyze DOM HTML and return candidate pattern matches ranked by match score.

    Score is based on selector presence and node matching count.
    Returns list of dicts:
      [{"pattern": pattern_dict, "score": int, "matched_nodes": int, "selector_used": str}, ...]
    """
    if not isinstance(html, str) or not html.strip():
        return []
    counts = _pattern_counts(_walk_elements(HtmlTree(html).root))
    results: list[PatternMatch] = []
    for pattern in DOM_PATTERNS.values():
        selector = pattern["selector"]
        sub_selectors = [part.strip() for part in selector.split(",") if part.strip()]
        total_matched = 0
        best_sub_selector = None
        for sub in sub_selectors:
            if counts[sub]:
                total_matched += counts[sub]
                if best_sub_selector is None:
                    best_sub_selector = sub
        if total_matched > 0:
            # Specific presets outrank broad ones (generic_main, reader_page).
            specificity_bonus = 10 if pattern["key"] not in ("generic_main", "reader_page") else 2
            results.append({
                "pattern": _pattern_copy(pattern),
                "score": total_matched + specificity_bonus,
                "matched_nodes": total_matched,
                "selector_used": best_sub_selector or selector,
            })
    results.sort(key=lambda item: (item["score"], item["matched_nodes"]), reverse=True)
    return results


CLASSIFICATION_SCHEMA = "blueprobe-dom-classification/1"
_BROAD = ("generic_main", "reader_page")
_SKIP_TEXT = {"script", "style", "noscript", "template"}
_MOUNT_IDS = {"app", "root", "__next", "__nuxt", "svelte", "main-app"}
_HASHED = (
    re.compile(r"^(?:css|sc|jsx|emotion|tw|svelte)-[A-Za-z0-9_-]{4,}$"),
    re.compile(r"^[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9]+__[A-Za-z0-9_-]{5,}$"),  # CSS Modules
    re.compile(r"^(?=(?:[^0-9]*[0-9]){2})[A-Za-z_][A-Za-z0-9_]{5,9}$"),  # e.g. "x3k9qz"
)
# schema.org / OpenGraph type -> pattern key. Only a classification signal.
_TYPE_HINTS = {
    "product": "ecommerce_product", "offer": "ecommerce_product", "productgroup": "ecommerce_product",
    "qapage": "forum_qa", "question": "forum_qa", "answer": "forum_qa",
    "article": "article_body", "newsarticle": "article_body", "blogposting": "article_body",
    "techarticle": "documentation_main",
    "socialmediaposting": "social_timeline", "discussionforumposting": "social_timeline", "comment": "social_timeline",
    "profilepage": "portfolio_profile", "person": "portfolio_profile",
}
_MIN_TEXT = 20
# Internal URN leaked into visible text (BlueProbe #175); code/pre are exempt.
_URN_IN_TEXT = re.compile(r"(?a:\b)urn:[A-Za-z0-9][A-Za-z0-9-]*:[^\s<>\"']+", re.IGNORECASE)
# Internal dotted function signature leaked into visible text (#175 item 2).
_FUNC_SIG_IN_TEXT = re.compile(r"\b[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){1,3}\(\)", re.ASCII)
# Bare landmarks shared by several presets; a match through them alone is a fallback.
_LANDMARK_PARTS = {"main", "[role='main']", "#main", "#content"}


def _visible_text(node: _Element, *, prose_parts: list[str] | None = None) -> str:
    parts: list[str] = []

    def walk(current: _Element, prose: list[str] | None) -> None:
        closed_details = current.tag == "details" and "open" not in current.attributes
        for child in current.children:
            if isinstance(child, _TextNode):
                parts.append(child.data)
                if prose is not None and not closed_details:
                    prose.append(child.data)
            elif child.tag not in _SKIP_TEXT or (child.tag == "template" and _shadow_mode(child)):
                if prose is None:
                    walk(child, None)
                    continue
                hidden = (child.tag in _CONTENT_NONBODY or _is_hidden_element(child)
                          or (closed_details and child.tag != "summary"))
                exempt = child.tag in {"code", "pre"}
                boundary = not hidden and (exempt or child.tag in _CONTENT_BLOCKS
                                           or child.tag in {"br", "details", "summary"})
                if boundary:
                    prose.append(" ")
                walk(child, None if hidden or exempt else prose)
                if boundary:
                    prose.append(" ")

    walk(node, prose_parts)
    return normalize("".join(parts))


def _shadow_mode(node: _Element) -> str | None:
    if node.tag != "template":
        return None
    mode = node.attributes.get("shadowrootmode") or node.attributes.get("shadowroot")
    return mode.strip().lower() if mode else None


def _type_name(value: str) -> str:
    return value.rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1].strip().lower()


def _json_ld_types(data, out: list[str]) -> None:
    if isinstance(data, list):
        for item in data:
            _json_ld_types(item, out)
    elif isinstance(data, dict):
        kind = data.get("@type")
        for name in kind if isinstance(kind, list) else [kind]:
            if isinstance(name, str) and name not in out:
                out.append(name)
        for key, value in data.items():
            if key != "@type" and isinstance(value, (dict, list)):
                _json_ld_types(value, out)


def _structured_data(elements: Iterable[_Element]) -> StructuredData:
    found: StructuredData = {"json_ld_types": [], "json_ld_invalid": 0, "microdata_types": [],
                             "itemprops": [], "opengraph": {}}
    for node in elements:
        attrs = node.attributes
        if node.tag == "script" and (attrs.get("type") or "").strip().lower() == "application/ld+json":
            try:
                _json_ld_types(json.loads(node.text()), found["json_ld_types"])
            except ValueError:
                found["json_ld_invalid"] += 1
        if "itemscope" in attrs and attrs.get("itemtype"):
            for name in (attrs.get("itemtype") or "").split():
                if name not in found["microdata_types"]:
                    found["microdata_types"].append(name)
        if attrs.get("itemprop"):
            for name in (attrs.get("itemprop") or "").split():
                if name not in found["itemprops"]:
                    found["itemprops"].append(name)
        if node.tag == "meta":
            prop = (attrs.get("property") or "").strip().lower()
            if prop.startswith("og:") and attrs.get("content") is not None:
                found["opengraph"].setdefault(prop, attrs.get("content") or "")
    return found


def _table_observation(index: int, table: _Element) -> TableObservation:
    reasons: list[str] = []
    nested = False
    node = table.parent
    while node is not None:
        if node.tag == "table":
            nested = True
            break
        node = node.parent
    cells = [n for n in _walk_elements(table) if n.tag in {"td", "th"} and _nearest(n, "table") is table]
    rows = [n for n in _walk_elements(table) if n.tag == "tr" and _nearest(n, "table") is table]
    role = (table.attributes.get("role") or "").strip().lower()
    if role in {"presentation", "none"}:
        reasons.append(f"role={role}")
    contains_table = any(n.tag == "table" for n in _walk_elements(table))
    if contains_table:
        reasons.append("contains_table")
    data_hints = [hint for hint, ok in (
        ("th", any(c.tag == "th" for c in cells)),
        ("caption", any(n.tag == "caption" for n in table.iter())),
        ("thead", any(n.tag == "thead" for n in table.iter())),
        ("scope", any("scope" in c.attributes for c in cells)),
    ) if ok]
    blocky = any(n.tag in {"div", "section", "article", "nav", "form", "ul"} for c in cells for n in _walk_elements(c))
    if blocky and not data_hints:
        reasons.append("block_content_in_cells")
    if len(rows) <= 1 and not data_hints:
        reasons.append("single_row")
    if reasons and not (data_hints and not role):
        kind = "layout"
    elif data_hints:
        kind, reasons = "data", data_hints
    else:
        kind, reasons = "data", ["grid_without_headers"]
    return {"index": index, "kind": kind, "reasons": reasons, "rows": len(rows), "nested": nested}


def _is_hashed_class(name: str) -> bool:
    return any(rx.match(name) for rx in _HASHED)


# Remaining BlueProbe #175 checks on general-user visible prose (code/pre and hidden subtrees exempt).
_INTERNAL_TERM_IN_TEXT = re.compile(
    r"(?<![A-Za-z0-9_])(?:TOON|Pyodide|MCP|llama\.cpp|Jev|DRAgoWing|zmin|zmax)(?![A-Za-z0-9_])"
    r"|シーン\s*JSON|(?<![A-Za-z0-9_])seed\s+42(?![0-9])")
_REPEATED_WARNING = re.compile(r"⚠\ufe0f?(?:[\s\u3000]*⚠\ufe0f?)+")
_JAPANESE_CHAR = re.compile(r"[\u3041-\u309f\u30a1-\u30fa\u30fc-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
_LATIN_WORD = re.compile(r"[A-Za-z]{2,}")
_SEPARATOR_CHARS = frozenset(" \t\r\n\u3000\u00a0·・:：/／|｜,，、;；()（）[]［］")
_UI_CONTROL_TAGS = frozenset(("button", "summary", "a", "option", "label", "legend", "input", "select", "textarea"))
_UI_CONTROL_ROLES = frozenset(("button", "link", "tab", "menuitem", "menuitemcheckbox", "menuitemradio", "option",
                               "checkbox", "radio", "switch", "combobox", "treeitem"))
_UI_REFERENCE = re.compile(
    r"[「『\"“]([^」』\"”\n]{1,30})[」』\"”]\s*(?:ボタン|メニュー|タブ|リンク|欄)"
    r"|(⚙\ufe0f?[\s\u3000]*[^\s\u3000。、，,「」『』（）()]{1,20})")
_DESCRIPTION_BLOCKS = frozenset(("p", "li", "figcaption", "dd", "blockquote", "td", "div"))
_PROSE_BLOCK_TAGS = frozenset(("address", "article", "aside", "blockquote", "dd", "dialog", "div", "dl", "dt",
                               "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5",
                               "h6", "header", "li", "main", "menu", "nav", "ol", "p", "section", "table", "tbody",
                               "td", "th", "thead", "tr", "ul", "details", "summary", "label", "button"))
_MIN_DUPLICATE_CHARS = 12
_MAX_LABEL_CHARS = 60


def _prose_exempt(node: _Element, closed_details: bool) -> tuple[bool, bool]:
    hidden = (node.tag in _CONTENT_NONBODY or _is_hidden_element(node)
              or (closed_details and node.tag != "summary"))
    skipped = node.tag in _SKIP_TEXT and not (node.tag == "template" and _shadow_mode(node))
    return hidden or skipped, node.tag in {"code", "pre"}


def _prose_blocks(root: _Element) -> list[tuple[_Element, str]]:
    """Visible prose of each leaf block (a block holding no nested block), exemptions as in #175."""
    blocks: list[tuple[_Element, str]] = []

    def walk(current: _Element) -> tuple[list[str], bool]:
        parts: list[str] = []
        nested = False
        closed_details = current.tag == "details" and "open" not in current.attributes
        for child in current.children:
            if isinstance(child, _TextNode):
                if not closed_details:
                    parts.append(child.data)
                continue
            hidden, exempt = _prose_exempt(child, closed_details)
            if hidden or exempt:
                parts.append(" ")
                continue
            inner, inner_nested = walk(child)
            is_block = child.tag in _PROSE_BLOCK_TAGS
            if is_block:
                if not inner_nested and normalize("".join(inner)):
                    blocks.append((child, normalize("".join(inner))))
                nested = True
                parts.append(" ")
            else:
                nested = nested or inner_nested
            parts.extend(inner)
            if is_block:
                parts.append(" ")
        return parts, nested

    parts, nested = walk(root)
    if not nested and normalize("".join(parts)):
        blocks.append((root, normalize("".join(parts))))
    return blocks


def _document_lang(elements: list[_Element]) -> str:
    for node in elements:
        if node.tag == "html":
            return (node.attributes.get("lang") or "").strip().lower().split("-", 1)[0]
    return ""


def _mixed_language_label(text: str) -> bool:
    """Short label mixing Japanese with a Latin word set off by a separator or the label edge."""
    if len(text) > _MAX_LABEL_CHARS or not _JAPANESE_CHAR.search(text):
        return False
    for match in _LATIN_WORD.finditer(text):
        before = text[match.start() - 1] if match.start() else ""
        after = text[match.end()] if match.end() < len(text) else ""
        if before in _SEPARATOR_CHARS or after in _SEPARATOR_CHARS:
            return True
    return False


def _inside_control(node: _Element) -> bool:
    current: _Element | None = node
    while current is not None:
        if current.tag in _UI_CONTROL_TAGS or (current.attributes.get("role") or "") in _UI_CONTROL_ROLES:
            return True
        current = current.parent
    return False


def _control_names(elements: list[_Element]) -> list[str]:
    names: list[str] = []
    for node in elements:
        if node.tag in _UI_CONTROL_TAGS or (node.attributes.get("role") or "") in _UI_CONTROL_ROLES:
            pieces = [_visible_text(node)]
            pieces += [node.attributes.get(attr) or "" for attr in ("aria-label", "title", "value", "alt", "placeholder")]
            names.extend(normalize(piece).replace("\ufe0f", "") for piece in pieces if piece.strip())
    return names


def _missing_ui_reference(blocks: list[tuple[_Element, str]], names: list[str]) -> bool:
    for node, text in blocks:
        if _inside_control(node):
            continue
        for match in _UI_REFERENCE.finditer(text):
            label = normalize(match.group(1) or match.group(2) or "").replace("\ufe0f", "")
            core = label.lstrip("⚙").strip()
            if core and not any(core in name for name in names):
                return True
    return False


def _duplicate_description(blocks: list[tuple[_Element, str]]) -> bool:
    seen: set[str] = set()
    for node, text in blocks:
        if node.tag not in _DESCRIPTION_BLOCKS or len(text) < _MIN_DUPLICATE_CHARS:
            continue
        if text in seen:
            return True
        seen.add(text)
    return False


def classify_document(html: str) -> DocumentClassification:
    """Classify a saved HTML document without converting it.

    Only observes: candidate patterns (nodes with visible text only), landmarks,
    structured-data signals, declarative shadow roots, and table kinds.
    Downstream converters consume this dict (see docs/dom-patterns.md).
    """
    empty_sd: StructuredData = {"json_ld_types": [], "json_ld_invalid": 0, "microdata_types": [],
                                "itemprops": [], "opengraph": {}}
    result: DocumentClassification = {
        "schema": CLASSIFICATION_SCHEMA, "status": "empty", "patterns": [], "signals": [],
        "landmarks": {}, "articles": {"total": 0, "top_level": 0, "nested": 0},
        "structured_data": empty_sd, "shadow_roots": {"open": 0, "closed": 0}, "tables": [],
        "text_chars": 0, "hashed_class_ratio": 0.0,
    }
    if not isinstance(html, str) or not html.strip():
        return result
    tree = HtmlTree(html)
    elements = list(_walk_elements(tree.root))
    prose_parts: list[str] = []
    body_text = _visible_text(tree.root, prose_parts=prose_parts)
    result["text_chars"] = len(body_text)
    if _URN_IN_TEXT.search("".join(prose_parts)):
        result["signals"].append("internal_urn_in_visible_text")
    if _FUNC_SIG_IN_TEXT.search("".join(prose_parts)):
        result["signals"].append("internal_function_in_visible_text")
    prose = "".join(prose_parts)
    if _INTERNAL_TERM_IN_TEXT.search(prose):
        result["signals"].append("internal_term_in_visible_text")
    if _REPEATED_WARNING.search(prose):
        result["signals"].append("repeated_warning_symbol")
    blocks = _prose_blocks(tree.root)
    lang = _document_lang(elements)
    if (lang == "en" and _JAPANESE_CHAR.search(prose)) or (lang == "ja" and prose.strip()
                                                          and not _JAPANESE_CHAR.search(prose)
                                                          and _LATIN_WORD.search(prose)):
        result["signals"].append("document_language_mismatch")
    if any(_mixed_language_label(text) for _, text in blocks):
        result["signals"].append("mixed_language_label")
    if _duplicate_description(blocks):
        result["signals"].append("duplicate_visible_description")
    if _missing_ui_reference(blocks, _control_names(elements)):
        result["signals"].append("missing_ui_reference")

    classes = [name for node in elements for name in (node.attributes.get("class") or "").split()]
    hashed = sum(1 for name in classes if _is_hashed_class(name))
    result["hashed_class_ratio"] = round(hashed / len(classes), 3) if classes else 0.0
    if classes and hashed / len(classes) >= 0.5:
        result["signals"].append("hashed_class_names")

    for node in elements:
        mode = _shadow_mode(node)
        if mode in {"open", "closed"}:
            result["shadow_roots"][mode] += 1
    if any(result["shadow_roots"].values()):
        result["signals"].append("declarative_shadow_dom")

    landmarks: Counter = Counter()
    for node in elements:
        if node.tag in {"main", "article", "nav", "aside", "header", "footer", "section"}:
            landmarks[node.tag] += 1
        role = (node.attributes.get("role") or "").strip().lower()
        if role:
            landmarks[f"role={role}"] += 1
    result["landmarks"] = dict(sorted(landmarks.items()))

    articles = [node for node in elements if node.tag == "article"]
    nested = sum(1 for node in articles if _nearest(node, "article") is not None)
    result["articles"] = {"total": len(articles), "top_level": len(articles) - nested, "nested": nested}
    if len(articles) - nested > 1:
        result["signals"].append("multiple_articles")
    if nested:
        result["signals"].append("nested_articles")

    tables = [node for node in elements if node.tag == "table"]
    result["tables"] = [_table_observation(i, node) for i, node in enumerate(tables)]
    if any(t["kind"] == "layout" for t in result["tables"]):
        result["signals"].append("layout_tables")

    sd = _structured_data(elements)
    result["structured_data"] = sd
    if sd["json_ld_types"]:
        result["signals"].append("json_ld")
    if sd["json_ld_invalid"]:
        result["signals"].append("json_ld_invalid")
    if sd["microdata_types"] or sd["itemprops"]:
        result["signals"].append("microdata")
    if sd["opengraph"]:
        result["signals"].append("opengraph")

    mounts = [node for node in elements
              if (node.attributes.get("id") or "") in _MOUNT_IDS or "data-reactroot" in node.attributes]
    scripts = [node for node in elements if node.tag == "script" and
               (node.attributes.get("src") or (node.attributes.get("type") or "").lower() == "module")]
    if result["text_chars"] < _MIN_TEXT:
        result["status"] = "client_rendered" if (mounts or scripts) and all(
            not _visible_text(node) for node in mounts) else "insufficient"
        if result["status"] == "client_rendered":
            result["signals"].append("empty_app_shell")
        return result

    hinted: dict[str, list[str]] = {}
    for name in sd["json_ld_types"] + sd["microdata_types"] + [sd["opengraph"].get("og:type", "")]:
        key = _TYPE_HINTS.get(_type_name(name)) if name else None
        if key:
            hinted.setdefault(key, []).append(name)

    counts = _pattern_counts(elements, visible_only=True)
    matches: list[PatternMatch] = []
    distinctive: set[str] = set()
    for pattern in DOM_PATTERNS.values():
        total = 0
        best = None
        for sub in [part.strip() for part in pattern["selector"].split(",") if part.strip()]:
            if counts[sub]:
                total += counts[sub]
                best = best or sub
                if sub not in _LANDMARK_PARTS:
                    distinctive.add(pattern["key"])
        hint = hinted.get(pattern["key"])
        if total or hint:
            bonus = 2 if pattern["key"] in _BROAD else 10
            matches.append({
                "pattern": _pattern_copy(pattern),
                "score": total + (bonus if total else 0) + (5 if hint else 0),
                "matched_nodes": total,
                "selector_used": best or "structured_data",
            })
    matches.sort(key=lambda item: (item["score"], item["matched_nodes"]), reverse=True)
    result["patterns"] = matches
    specific = [m for m in matches if m["pattern"]["key"] not in _BROAD and m["pattern"]["key"] in distinctive]
    if specific:
        result["status"] = "matched"
    else:
        # Obfuscated classes: fall back to semantic tags / ARIA landmarks.
        result["status"] = "fallback"
        if landmarks.get("main") or landmarks.get("role=main"):
            result["signals"].append("fallback:main_landmark")
        elif articles:
            result["signals"].append("fallback:article")
        else:
            result["signals"].append("fallback:body")
    return result


def _nearest(node: _Element, tag: str) -> _Element | None:
    current = node.parent
    while current is not None and current.tag != tag:
        current = current.parent
    return current


def _observe_url(url: str, cache: Path | None = None, out: Path | None = None, fmt: str = "json") -> int:
    """Fetch one HTTP(S) page with curl and classify its saved HTML."""
    import shutil
    import subprocess
    import tempfile
    from urllib.parse import urlsplit

    try:
        parsed = urlsplit(url)
    except ValueError:
        print("invalid URL", file=sys.stderr)
        return 2
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None:
        print("URL must be HTTP(S) without embedded credentials", file=sys.stderr)
        return 2
    if not shutil.which("curl"):
        print("curl is required to fetch a URL", file=sys.stderr)
        return 127
    if cache is not None:
        try:
            from queryu import Cache
        except ModuleNotFoundError as error:
            if error.name != "queryu":
                raise
            print("--cache requires QueRyu queryu.py: run from Aoi (python aoi.py blueprobe …; aoi.py puts queryu/ "
                  "on the path) or put the QueRyu checkout on PYTHONPATH", file=sys.stderr)
            return 2
    with tempfile.TemporaryDirectory(prefix="blueprobe-") as tmp:
        body = Path(tmp) / "body"
        try:
            result = subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                                     "--proto", "=http,https", "--proto-redir", "=http,https",
                                     "--max-time", "30", "--max-filesize", "10485760", "--output", str(body),
                                     "--write-out", "%{http_code}", "--", url], capture_output=True, text=True, timeout=35)
        except (OSError, subprocess.TimeoutExpired) as error:
            print(f"curl failed: {error}", file=sys.stderr)
            return 1
        if result.returncode:
            print(f"curl failed (exit {result.returncode}): {result.stderr.strip()}", file=sys.stderr)
            return result.returncode
        if result.stdout.strip() != "200":
            print(f"expected HTTP 200, got {result.stdout.strip() or 'unknown'}", file=sys.stderr)
            return 1
        raw = body.read_bytes()
        if len(raw) > 10485760:
            print("response exceeds 10 MiB", file=sys.stderr)
            return 1
        try:
            html = raw.decode("utf-8")
        except UnicodeDecodeError:
            print("response is not UTF-8 HTML", file=sys.stderr)
            return 1
        report = {"url": url, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                  "classification": classify_document(html)}
        rendered = _report_text(report, fmt, ensure_ascii=False, indent=2)
        try:
            if cache is not None:
                # Cache integrity and provenance are owned by QueRyu's canonical queryu.py.
                Cache(cache).put(url, url, "url", 200, raw, {})
            if out is not None:
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(rendered, encoding="utf-8")
        except (OSError, ValueError) as error:
            print(f"failed to save observation: {error}", file=sys.stderr)
            return 1
        print(rendered, end="")
    return 0

# ──── snapshot supplier ───────────────────────────────────────────────────────────────────────────────────
# 保存済みページの供給元（snapshot supplier）の契約と、QueRyu 用アダプタ。
#
# この snapshot 供給元の経路では取得もキャッシュもしない。保存済みの本文を受け取り、
# 読むだけにする。QueRyu はその供給元の一つ。契約は docs/contract/v1/snapshot.md。
#
# 供給元（SnapshotSupplier）が持つもの:
#   entries()        -> [entry]  既定で読む行。各 entry は少なくとも key / url / group を持つ
#   body(entry)      -> str      照合済みの本文（HTML）。照合できなければ例外で止める
#   snapshot(entry)  -> dict     html-snapshot/1 の記録（下の SNAPSHOT_FIELDS）
#
# 供給元は再取得で失敗を隠してはならない。ネットワークにも出ない。

SNAPSHOT_SCHEMA = "html-snapshot/1"
# 必須: schema, html, url, encoding。任意だが値を推測で埋めない: fetched_at, response_sha256, content_sha256, cache_entry
SNAPSHOT_FIELDS = ("schema", "html", "url", "fetched_at", "response_sha256",
                   "content_sha256", "encoding", "cache_entry")
ENTRY_FIELDS = ("key", "url", "group")


@runtime_checkable
class SnapshotSupplier(Protocol):
    def entries(self) -> Iterable[dict]: ...
    def body(self, entry: dict) -> str: ...
    def snapshot(self, entry: dict) -> dict: ...


class QueRyuCacheSource:
    """QueRyu の `Cache`（Aoi/queryu）を供給元として包む。

    既定の entries() は key ごとの最新行（key の昇順）。照合は Cache 側が行う
    （sha256 と bytes の照合、失敗は CacheIntegrityError）。
    """

    def __init__(self, cache):
        self.cache = cache

    def entries(self) -> list[dict]:
        return [entry for _, entry in sorted(self.cache.latest().items())]

    def body(self, entry: dict) -> str:
        return self.cache.body(entry)

    def snapshot(self, entry: dict) -> dict:
        return self.cache.snapshot(entry)


# ──── HTML source ─────────────────────────────────────────────────────────────────────────────────────────
# Bridge saved HTML observations to a trusted, offline extractor.
#
# The extractor is supplied by application code, never loaded from request data.
# The optional default is MAKIMONO's stdlib HTML extraction module.
# No acquisition, asset loading, or network operation is owned here.

class HtmlSource:
    def __init__(self, *, selector=None, pattern=None, extractor=None, include_css=False, stylesheets=None,
                 snapshot_extractor=None):
        if pattern is not None and selector is None:
            selector = get_selector_for_pattern(pattern)
        self.pattern = pattern
        self.selector = selector
        self.extractor = extractor
        self.include_css = include_css
        self.stylesheets = stylesheets
        self.snapshot_extractor = snapshot_extractor

    def parse(self, html, url):
        extractor = self.extractor
        if extractor is None:
            try:
                from makimono import extract
            except ImportError as exc:
                raise RuntimeError(
                    'provide an offline extractor or install the source-access version of MAKIMONO'
                ) from exc
            extractor = extract
        report = new_report()
        try:
            options = {'selector': self.selector}
            if self.include_css or self.stylesheets is not None:
                options.update(include_css=self.include_css, stylesheets=self.stylesheets)
            result = extractor(html, url, **options)
        except ValueError as exc:
            report['counts']['extraction_failed'] += 1
            report['unknown'].append({'raw': html, 'url': url, 'reason': str(exc)})
            return report
        report['records'].append({'key': url, 'url': url, 'raw': html, 'derived': result})
        return report

    def parse_snapshot(self, snapshot):
        """Use lab's existing snapshot validation, preserving acquisition provenance.

        Cache.snapshot verifies persisted bytes first. The lab validator checks
        the snapshot envelope and decoded content, not response authenticity or
        the truth of its URL/acquisition time. A raw extractor is not a substitute
        for this separate snapshot-extractor contract.
        """
        extractor = self.snapshot_extractor
        if extractor is None:
            try:
                from makimono import extract_snapshot
            except ImportError as exc:
                raise RuntimeError(
                    'provide an offline snapshot extractor or install the source-access version of MAKIMONO'
                ) from exc
            extractor = extract_snapshot
        report = new_report()
        options = {'selector': self.selector}
        if self.include_css or self.stylesheets is not None:
            options.update(include_css=self.include_css, stylesheets=self.stylesheets)
        try:
            result = extractor(snapshot, **options)
        except ValueError as exc:
            report['counts']['extraction_failed'] += 1
            saved = snapshot if isinstance(snapshot, dict) else {}
            raw = saved.get('html', '')
            report['unknown'].append({'raw': raw if isinstance(raw, str) else '',
                                      'url': saved.get('url'), 'reason': str(exc),
                                      'snapshot': snapshot})
            return report
        report['records'].append({
            'key': snapshot['url'], 'url': snapshot['url'], 'raw': snapshot['html'],
            'derived': result['extraction'], 'snapshot': result['snapshot'],
            'cache_entry': snapshot.get('cache_entry'),
        })
        return report


# ──── emoji ───────────────────────────────────────────────────────────────────────────────────────────────
# 保存済み HTML に出てくる絵文字を観測する。意味づけ・良し悪しの判断はしない。
#
# どこに（本文・属性・要素）、どの表記で（U+FE0F の有無）、どの文脈で（ボタン・リンク・
# aria-hidden・ラベルの有無）出ているかを、原文の抜粋とともに記録する。ネットワークにも
# キャッシュにも触れない。保存本文は QueRyu などの供給元から受け取る（docs/contract/v1/snapshot.md）。
#
# 判定の文法は UTS #51 の形（ZWJ・肌の色・国旗・キーキャップ・タグ）と Extended_Pictographic
# （Unicode 16.0）。文法は同梱の xprobe（vendor/xprobe.py）の emoji_sequences をそのまま使い、
# tests/cases/emoji_corpus の期待値で確かめる。identity は U+FE0F を除いた形。
#
#     python emoji_observations.py page.html [--url URL] [--json]

def _vendored(relative: str = "xprobe.py"):
    """A vendored copy beside this file (vendor/<relative>), loaded once by path under a BlueProbe-only name.

    xprobe.py owns the emoji grammar; Ironmate's ironlib/json_structure.py owns 📜 TOON (its pinned codec sits at
    vendor/toon_format/, which json_structure finds on its own)."""
    name = "blueprobe_vendor_" + Path(relative).stem
    module = sys.modules.get(name)
    if module is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().with_name("vendor") / relative)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(name, None)
            raise
    return module


def emoji_sequences(text: str) -> list[str]:
    """Emoji sequences in text, as written, from xprobe's UTS #51 grammar."""
    return [row["emoji"] for row in _vendored().emoji_sequences(text)]


# 📜 Reports and hand-fed inputs as JSON or TOON: Ironmate's json_structure is the only reader and writer.
_FORMATS = ("text", "json", "toon")
_DATA_SUFFIXES = (".json", ".toon")


def _read_data(source):
    """📥 One hand-fed JSON or TOON value (str or UTF-8 bytes); errors are ValueError."""
    return _vendored("ironlib/json_structure.py").parse_json_or_toon(source)


def _report_text(report, fmt: str = "json", **json_options) -> str:
    """📤 One report as JSON (each tool keeps its own json.dumps options) or as TOON, ending with a newline.

    TOON gets the very value the JSON spelling carries (Counter → object, tuple → array), so both read back equal."""
    if fmt == "toon":
        return _vendored("ironlib/json_structure.py").dump_toon(json.loads(json.dumps(report)))
    return json.dumps(report, **json_options) + "\n"


def _print_report(report, fmt: str = "json", **json_options) -> None:
    sys.stdout.write(_report_text(report, fmt, **json_options))


_EMOJI_TEXT_ATTRIBUTES = ("aria-label", "title", "alt", "placeholder", "aria-description", "data-tooltip")
_EMOJI_META = ("description", "og:title", "og:description", "twitter:title", "twitter:description")
_EMOJI_SKIP = {"script", "style", "template", "noscript", "svg", "math"}
_EMOJI_CONTROLS = {"a", "button", "summary", "label", "option"}


class _EmojiObserver(HTMLParser):
    def __init__(self, limit):
        super().__init__(convert_charrefs=True)
        self.stack, self.rows, self.limit, self.truncated, self.skip = [], [], limit, False, 0

    def _path(self):
        return " > ".join(_css_step(tag, attrs) for tag, attrs in self.stack[-4:])

    def _context(self):
        control = next(((t, a) for t, a in reversed(self.stack)
                        if t in _EMOJI_CONTROLS or a.get("role") in ("button", "link", "tab", "menuitem")), None)
        return {"aria_hidden": any(a.get("aria-hidden") == "true" for _, a in self.stack),
                "in_control": control[0] if control else None,
                "control_label": (control[1].get("aria-label") or control[1].get("title")) if control else None}

    def _add(self, where, text):
        cursor = 0
        for seq in emoji_sequences(text):
            if len(self.rows) >= self.limit:
                self.truncated = True
                return
            start = text.find(seq, cursor)  # sequences come in text order; anchor each one to its own place
            cursor = start + len(seq)
            snippet = " ".join(text[max(0, start - 30):start + len(seq) + 30].split())
            self.rows.append({"emoji": seq, "identity": seq.replace("\ufe0f", ""), "where": where,
                              "element": self._path(), "raw_text": snippet, **self._context()})

    def handle_starttag(self, tag, attrs):
        attrs = {k: (v or "") for k, v in attrs}
        if tag in _EMOJI_SKIP:
            self.skip += tag not in _VOID
        if not self.skip or tag in _EMOJI_SKIP:
            if tag == "meta" and (attrs.get("name") or attrs.get("property")) in _EMOJI_META:
                self.stack.append((tag, attrs))
                self._add("meta:" + (attrs.get("name") or attrs.get("property")), attrs.get("content", ""))
                self.stack.pop()
            elif not self.skip:
                self.stack.append((tag, attrs))
                for name in _EMOJI_TEXT_ATTRIBUTES:
                    if attrs.get(name):
                        self._add("attr:" + name, attrs[name])
                if tag in _VOID:
                    self.stack.pop()

    def handle_endtag(self, tag):
        if tag in _EMOJI_SKIP and self.skip:
            self.skip -= 1
            return
        if self.skip:
            return
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if not self.skip and data.strip():
            title = self.stack and self.stack[-1][0] == "title"
            self._add("title" if title else "text", data)


def _emoji_observe(html: str, url: str | None = None, *, max_records: int = 5000) -> dict:
    """1ページの絵文字観測。records は 1 出現 1 行、counts は identity ごとの出現数。

    raw_text は前後30文字の抜粋（空白は詰める）。script・style・template・noscript・svg の
    中身は読まない（表示される文字ではないため）が、読まなかったことは数えない。
    max_records を超えたら unknown に truncated を1件残す（黙って捨てない）。
    """
    if not isinstance(html, str):
        raise TypeError("html must be str")
    parser = _EmojiObserver(max_records)
    parser.feed(html)
    parser.close()
    report = new_report()
    for index, row in enumerate(parser.rows):
        report["records"].append({"key": f"{url or ''}#{index}", "url": url, **row})
        report["counts"][row["identity"]] += 1
    if parser.truncated:
        report["unknown"].append({"url": url, "reason": f"truncated after {max_records} emoji"})
    return report


def _emoji_observe_snapshot(snapshot: dict, **kwargs) -> dict:
    """html-snapshot/1（QueRyu Cache.snapshot など）を観測する。来歴は records に引き継ぐ。"""
    if snapshot.get("schema") != "html-snapshot/1" or not isinstance(snapshot.get("html"), str):
        raise ValueError("expected an html-snapshot/1 record")
    report = _emoji_observe(snapshot["html"], snapshot.get("url"), **kwargs)
    for row in report["records"]:
        row["response_sha256"] = snapshot.get("response_sha256")
        row["fetched_at"] = snapshot.get("fetched_at")
    return report


def _emoji_summarize(report: dict) -> list[dict]:
    """identity ごとの要約: 件数、表記（U+FE0F 有無）、場所、ラベルなしの操作要素の中かどうか。"""
    rows = {}
    for record in report["records"]:
        row = rows.setdefault(record["identity"], {"identity": record["identity"], "count": 0,
                                                    "forms": Counter(), "where": Counter(),
                                                    "unlabelled_control": 0, "aria_hidden": 0})
        row["count"] += 1
        row["forms"][record["emoji"]] += 1
        row["where"][record["where"]] += 1
        row["unlabelled_control"] += bool(record["in_control"] and not record["control_label"]
                                          and not record["aria_hidden"])
        row["aria_hidden"] += record["aria_hidden"]
    return [dict(r, forms=dict(r["forms"]), where=dict(r["where"]))
            for r in sorted(rows.values(), key=lambda r: (-r["count"], r["identity"]))]


def _emoji_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py emoji", description="\U0001f600 保存済み HTML の絵文字を観測する（ネットワークに出ない）")
    ap.add_argument("html", type=Path, help="保存済みの HTML ファイル")
    ap.add_argument("--url", help="記録に残すページの URL（key と url に入る）")
    ap.add_argument("--format", choices=_FORMATS, default="text", help="📤 出力の形式（既定: text）")
    ap.add_argument("--json", action="store_const", const="json", dest="format", help="--format json の短い書き方。records と summary を JSON で出す")
    args = ap.parse_args(argv)
    try:
        report = _emoji_observe(args.html.read_text(encoding="utf-8"), args.url)
    except (OSError, UnicodeDecodeError) as error:
        print(f"emoji_observations: {error}", file=sys.stderr)
        return 2
    summary = _emoji_summarize(report)
    if args.format != "text":
        _print_report({"records": report["records"], "summary": summary, "unknown": report["unknown"]},
                      args.format, ensure_ascii=False, indent=1)
    else:
        for row in summary:
            forms = " ".join(f"{k}x{v}" for k, v in row["forms"].items())
            where = " ".join(f"{k}x{v}" for k, v in row["where"].items())
            extra = f" unlabelled_control={row['unlabelled_control']}" if row["unlabelled_control"] else ""
            print(f"{row['identity']}\t{row['count']}\t{forms}\t{where}{extra}")
        print(f"emoji: {len(summary)} distinct, {len(report['records'])} occurrence(s)"
              + (f"; {report['unknown'][0]['reason']}" if report["unknown"] else ""))
    return 0


# ──── names ───────────────────────────────────────────────────────────────────────────────────────────────
# 保存済み HTML の操作要素・画像に付く「名前」（アクセシブルネーム）を観測する。
#
# ボタン・リンク・入力・タブ・画像などについて、名前とその出どころ（aria-labelledby /
# aria-label / label / alt / title / 本文 / placeholder）、役割、絵文字だけの名前かどうか、
# aria-hidden の中にあるかを記録する。判断はしない。数えるだけ。
#
# 名前の計算は W3C accname の**近似**で、ブラウザの計算と同じではない（ACCNAME_APPROXIMATION）。
# CSS（::before / ::after の content、display:none）を評価しないため、CSS で付く装飾は名前に入らない。
# ブラウザで採った aria スナップショットとの突き合わせは compare_aria_snapshot() で行い、
# 一致・CSS 由来の差・不一致を分けて数える。ネットワークには出ない。
#
#     python blueprobe.py names page.html [--json]
#     python blueprobe.py names capture.json     # btk-browser-dom/1（aria_snapshot があれば突き合わせる）

_NAMES_SKIP = {"script", "style", "template", "noscript"}
_ROLES = {"button", "link", "tab", "menuitem", "checkbox", "radio", "switch", "option", "combobox",
          "textbox", "img", "searchbox", "slider", "spinbutton", "treeitem"}
# type=file is a button in Chromium's accessibility tree (its name comes from the label).
_INPUT_ROLES = {"button": "button", "submit": "button", "reset": "button", "image": "button", "file": "button",
                "checkbox": "checkbox", "radio": "radio", "range": "slider", "number": "spinbutton",
                "search": "searchbox"}
_NAME_FROM_CONTENT = {"disclosure", "button", "link", "tab", "menuitem", "checkbox", "radio", "switch", "option", "treeitem"}


class _Tree(_HtmlBuilder):
    """The HtmlTree builder without script/style/template/noscript content; valueless attributes read as ""."""

    def __init__(self):
        super().__init__()
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if self.skip or tag in _NAMES_SKIP:
            self.skip += tag in _NAMES_SKIP
            return
        super().handle_starttag(tag, [(k, v or "") for k, v in attrs])

    def handle_startendtag(self, tag, attrs):
        if not self.skip:
            super().handle_startendtag(tag, [(k, v or "") for k, v in attrs])

    def handle_endtag(self, tag):
        if self.skip:
            self.skip -= tag in _NAMES_SKIP
            return
        super().handle_endtag(tag)

    def handle_data(self, data):
        if not self.skip:
            super().handle_data(data)


def _flat(text):
    return " ".join(text.split())


def _hidden(node):
    return "hidden" in node.attributes or node.attributes.get("aria-hidden") == "true"


def _svg_title_text(node, ids, depth=0, *, exclude=None):
    """Return the first direct SVG title, distinguishing absent from empty."""
    for child in node.children:
        if not isinstance(child, _TextNode) and child.tag == "title":
            return _text(child, ids, depth, exclude=exclude)
    return None


def _text(node, ids, depth=0, *, exclude=None):
    """Name from content, skipping hidden subtrees and an optional labelled control."""
    parts = []
    for child in node.children:
        if child is exclude:
            continue
        if isinstance(child, _TextNode):
            parts.append(child.data)
        elif (not _hidden(child) and child.tag not in _NAMES_SKIP
              and (child.tag not in _REFERENCE_INERT or child.tag in ("title", "textarea"))
              and depth < 30):
            label = (child.attributes.get("aria-label") or "").strip()
            if label:
                parts.append(" " + label + " ")
            elif child.tag == "img":
                parts.append(" " + (child.attributes.get("alt") or "") + " ")
            elif (child.tag == "svg"
                  and child.attributes.get("role", "").split()[:1] in ([], ["img"])
                  and not child.attributes.get("aria-labelledby")
                  and (svg_title := _svg_title_text(
                      child, ids, depth + 1, exclude=exclude)) is not None):
                # The native title is the embedded graphic's alternative,
                # not an additional string alongside its drawing contents.
                parts.append(" " + svg_title + " ")
            elif child.tag in ("br",):
                parts.append(" ")
            else:
                parts.append(" " + _text(child, ids, depth + 1, exclude=exclude) + " ")
    return _flat("".join(parts))


def _role(node):
    explicit = node.attributes.get("role", "").split()
    if explicit and explicit[0] in _ROLES:
        return explicit[0]
    tag = node.tag
    if tag == "a" and "href" in node.attributes:
        return "link"
    if tag == "button":
        return "button"
    if tag == "summary":
        return "disclosure"  # Chromium: DisclosureTriangle; not a "button" in aria snapshots
    if tag == "img":
        return "img" if node.attributes.get("alt", None) != "" else None
    if tag == "select":
        return "listbox" if "multiple" in node.attributes or node.attributes.get("size", "1") not in ("", "0", "1") else "combobox"
    if tag == "option":
        return "option"
    if tag == "textarea":
        return "textbox"
    if tag == "input":
        kind = node.attributes.get("type", "text").lower()
        if kind == "hidden":
            return None
        return _INPUT_ROLES.get(kind, "textbox")
    return None


def _associated_labels(elements, ids):
    """Index live HTML label associations using the shared document ID index."""
    labelable = set()
    label_nodes = []
    for node in elements:
        if node.tag == "label":
            label_nodes.append(node)
        if node.tag in ("button", "input", "select", "textarea", "meter", "output", "progress"):
            if node.tag != "input" or (node.attributes.get("type") or "").lower() != "hidden":
                labelable.add(node)
    result = {}
    for label in label_nodes:
        if "for" in label.attributes:
            control = ids.get(label.attributes["for"])
        else:
            control = next((node for node in _walk_elements(label) if node in labelable), None)
        if control in labelable:
            result.setdefault(control, []).append(label)
    return result


def _name(node, role, ids, labels, *, referenced=False):
    attrs = node.attributes
    if referenced and (node.tag in _NAMES_SKIP or (
        node.tag in _REFERENCE_INERT and node.tag not in ("title", "textarea")
    )):
        return "", None
    if not referenced and attrs.get("aria-labelledby"):
        refs = _ASCII_ID_SPACE.split(attrs["aria-labelledby"].strip(_ASCII_SPACE))
        # A reference contributes its own text alternative, but labelledby
        # does not chain. Ignore repeated tokens while retaining their order.
        parts = [_name(ids[i], None, ids, labels, referenced=True)[0]
                 for i in dict.fromkeys(refs) if i in ids]
        if any(parts):
            return _flat(" ".join(parts)), "aria-labelledby"
    if (attrs.get("aria-label") or "").strip():
        return _flat(attrs["aria-label"]), "aria-label"
    if node.tag in ("button", "input", "select", "textarea"):
        if node.tag == "input" and (attrs.get("type") or "").lower() in ("button", "submit", "reset") and attrs.get("value"):
            return _flat(attrs["value"]), "value"
        text = _flat(" ".join(_text(label, ids, exclude=node)
                              for label in labels.get(node, ())))
        if text:
            return text, "label"
    if (node.tag == "img" or (node.tag == "input" and (attrs.get("type") or "").lower() == "image")) and (attrs.get("alt") or "").strip():
        return _flat(attrs["alt"]), "alt"
    if node.tag == "svg":
        # SVG-AAM: a direct title is a host-language name, not the
        # text of nested graphics or the HTML title attribute.
        text = _svg_title_text(node, ids)
        if text is not None:
            return text, "title" if text else None
    if referenced or role in _NAME_FROM_CONTENT or node.tag == "button":
        text = _text(node, ids)
        if text:
            return text, "content"
    if (attrs.get("title") or "").strip():
        return _flat(attrs["title"]), "title"
    if (attrs.get("placeholder") or "").strip():
        return _flat(attrs["placeholder"]), "placeholder"
    return "", None


def _css_step(tag, attrs):
    """One path step: ``tag#id``, else ``tag.first-class``, else ``tag``."""
    if attrs.get("id"):
        return tag + "#" + attrs["id"]
    classes = attrs.get("class", "").split()
    return tag + ("." + classes[0] if classes else "")


def _path(node, depth=4):
    """``a > b#id > c.cls``: the node and its nearest ancestors, ``depth`` steps at most."""
    parts = []
    while node is not None and node.tag != "#document" and len(parts) < depth:
        parts.append(_css_step(node.tag, node.attributes))
        node = node.parent
    return " > ".join(reversed(parts))


def _emoji_only(name):
    if not name:
        return False
    rest = name
    for seq in emoji_sequences(name):
        rest = rest.replace(seq, "")
    return bool(emoji_sequences(name)) and not re.sub(r"[\s\W_]", "", rest)


def _accessibility_nodes(html: str):
    """Share the tree, ID index and static visibility in one preorder pass."""
    if not isinstance(html, str):
        raise TypeError("html must be str")
    tree = _Tree()
    tree.feed(html)
    tree.close()
    nodes, ids = [], {}
    visibility = bytearray()
    # Inherited explicit hidden, ARIA-hidden and closed-details ancestry are
    # distinct. A direct summary bypasses only its immediate closed details,
    # not an outer closed details or an explicit hidden attribute.
    # Keep preorder indices, but exclude parsed descendants of inert/raw-text
    # elements from live names, labels and headings (same scope as IDREFs).
    ancestors = [(tree.root, False, False, False, False)]
    for node in _walk_elements(tree.root):
        while ancestors[-1][0] is not node.parent:
            ancestors.pop()
        parent, hidden, aria_hidden, closed_above_parent, inert = ancestors[-1]
        inert = inert or parent.tag in _REFERENCE_INERT
        hidden = hidden or "hidden" in node.attributes
        aria_hidden = aria_hidden or node.attributes.get("aria-hidden") == "true"
        parent_closed = parent.tag == "details" and "open" not in parent.attributes
        effective_hidden = hidden or closed_above_parent or (parent_closed and node.tag != "summary")
        visibility.append(int(effective_hidden) | (int(aria_hidden) << 1) | (int(inert) << 2))
        if node.children:
            ancestors.append((node, hidden, aria_hidden, closed_above_parent or parent_closed, inert))
        nodes.append(node)
        if not inert and node.attributes.get("id"):
            # Match the first live ID in document order for name observation.
            # The separate reference contract still reports duplicate IDs.
            ids.setdefault(node.attributes["id"], node)
    return nodes, ids, visibility


def _names_observe(html: str, url: str | None = None) -> dict:
    """1ページの操作要素・画像の名前の観測。records は DOM の順。

    flags（判断ではなく観測の区分。docs/antipatterns.md に対応）:
      empty_name          名前が付かない操作要素・画像
      emoji_only_name     名前が絵文字（と記号）だけ
      aria_hidden_control aria-hidden="true" の中にある操作要素（hidden 属性や閉じた <details> の中は木から外れるので数えない）
      image_without_alt   alt 属性のない img（alt="" は装飾として role なし）
      placeholder_only    名前が placeholder からしか付かない入力
    """
    return _names_from_nodes(*_accessibility_nodes(html), url)


def _live_labels(nodes, ids, visibility):
    return _associated_labels((node for index, node in enumerate(nodes)
                               if not visibility[index] & 4), ids)


def _names_from_nodes(nodes, ids, visibility, url, labels=None):
    if labels is None:
        labels = _live_labels(nodes, ids, visibility)
    report = new_report()
    for index, node in enumerate(nodes):
        if visibility[index] & 4:
            continue
        role = _role(node)
        if role is None:
            if node.tag == "img":
                report["counts"]["decorative_image"] += 1
            continue
        name, source = _name(node, role, ids, labels)
        hidden, aria_hidden = bool(visibility[index] & 1), bool(visibility[index] & 2)
        flags = []
        if not name:
            flags.append("empty_name")
        if _emoji_only(name):
            flags.append("emoji_only_name")
        if aria_hidden and not hidden and role != "img":
            flags.append("aria_hidden_control")
        if node.tag == "img" and "alt" not in node.attributes:
            flags.append("image_without_alt")
        if source == "placeholder":
            flags.append("placeholder_only")
        record = {"key": f"{url or ''}#{index}", "url": url, "role": role, "name": name, "name_source": source,
                  "element": _path(node), "href": node.attributes.get("href") if role == "link" else None,
                  "emoji": emoji_sequences(name), "hidden": hidden or aria_hidden, "flags": flags}
        report["records"].append(record)
        for flag in flags:
            report["counts"][flag] += 1
    by_name = {}
    for record in report["records"]:
        if record["role"] == "link" and record["name"] and not record["hidden"]:
            by_name.setdefault(record["name"].casefold(), set()).add(record["href"])
    report["counts"]["ambiguous_link_name"] = sum(1 for hrefs in by_name.values() if len(hrefs) > 1)
    return report


def _capture_html(capture: dict) -> str:
    """Read a saved DOM, checking the browser producer's HTML byte identity."""
    if (not isinstance(capture, dict) or capture.get("schema") not in ("btk-browser-dom/1", "html-snapshot/1")
            or not isinstance(capture.get("html"), str)):
        raise ValueError("expected btk-browser-dom/1 or html-snapshot/1")
    html = capture["html"]
    if capture["schema"] == "btk-browser-dom/1":
        if capture.get("source_kind") != "dom" or not isinstance(capture.get("url"), str) or not capture["url"]:
            raise ValueError("expected a browser DOM capture with a source URL")
        if hashlib.sha256(html.encode("utf-8")).hexdigest() != capture.get("html_sha256"):
            raise ValueError("browser DOM html_sha256 mismatch or missing")
    return html


def _names_observe_capture(capture: dict) -> dict:
    """btk-browser-dom/1 または html-snapshot/1。aria_snapshot があれば突き合わせ結果も付ける。"""
    return _compare_captured_names(_names_observe(_capture_html(capture), capture.get("url")), capture)


def _compare_captured_names(report, capture):
    if isinstance(capture.get("aria_snapshot"), str):
        report["aria_comparison"] = compare_aria_snapshot(report, capture["aria_snapshot"])
    return report


_ARIA_LINE = re.compile(r'^\s*- (\w+)(?: "((?:[^"\\]|\\.)*)")?')


def parse_aria_snapshot(text: str) -> list[tuple[str, str]]:
    """Playwright aria_snapshot の (role, name) を出現順に。名前のない行は name=""。"""
    out = []
    for line in text.splitlines():
        match = _ARIA_LINE.match(line)
        if match and match.group(1) in _ROLES | {"listbox"}:
            out.append((match.group(1), json.loads('"' + (match.group(2) or "") + '"')))
    return out


def compare_aria_snapshot(report: dict, snapshot: str) -> dict:
    """静的な近似と、ブラウザが計算した名前を役割ごとの出現順で突き合わせる。

    match           名前が同じ（空白の詰め方の差は無視）
    css_generated   ブラウザの名前が静的な名前を含み、前後が記号だけ（::before/::after の装飾など）
    mismatch        それ以外。browser_only / static_only は対応する相手がない数
    """
    browser = parse_aria_snapshot(snapshot)
    roles = _ROLES | {"listbox"}
    ours = [(r["role"], r["name"]) for r in report["records"] if not r["hidden"] and r["role"] in roles]
    result = Counter()
    mismatches = []
    for role in sorted({r for r, _ in browser} | {r for r, _ in ours}):
        left = [n for r, n in ours if r == role]
        right = [n for r, n in browser if r == role]
        for mine, theirs in zip(left, right):
            a, b = _flat(mine), _flat(theirs)
            if a == b:
                result["match"] += 1
            elif a and a in b and not re.sub(r"[\W_]", "", b.replace(a, "", 1)):
                result["css_generated"] += 1
            else:
                result["mismatch"] += 1
                mismatches.append({"role": role, "static": mine, "browser": theirs})
        result["browser_only"] += max(0, len(right) - len(left))
        result["static_only"] += max(0, len(left) - len(right))
    keys = ("match", "css_generated", "mismatch", "browser_only", "static_only")
    return {"counts": {k: result[k] for k in keys}, "mismatches": mismatches[:50]}


def _names_summarize(report: dict) -> dict:
    roles = Counter(r["role"] for r in report["records"])
    sources = Counter(r["name_source"] or "none" for r in report["records"])
    return {"controls": len(report["records"]), "roles": dict(roles), "name_sources": dict(sources),
            "flags": {k: v for k, v in report["counts"].items() if v}}


def _names_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py names", description="\U0001f3f7️ 保存済み HTML の操作要素・画像の名前を観測する（近似・ネットワークに出ない）")
    ap.add_argument("path", type=Path, help="HTML、または btk-browser-dom/1 / html-snapshot/1 の JSON")
    ap.add_argument("--format", choices=_FORMATS, default="text", help="📤 出力の形式（既定: text）")
    ap.add_argument("--json", action="store_const", const="json", dest="format", help="--format json の短い書き方。summary・records・aria_comparison を JSON で出す")
    args = ap.parse_args(argv)
    try:
        text = args.path.read_text(encoding="utf-8")
        report = _names_observe_capture(_read_data(text)) if args.path.suffix in _DATA_SUFFIXES else _names_observe(text)
    except (OSError, ValueError) as error:
        print(f"accessible_names: {error}", file=sys.stderr)
        return 2
    summary = _names_summarize(report)
    if args.format != "text":
        _print_report({"summary": summary, "records": report["records"],
                       "aria_comparison": report.get("aria_comparison")}, args.format, ensure_ascii=False, indent=1)
        return 0
    print(f"controls {summary['controls']} roles {summary['roles']}")
    print(f"name sources {summary['name_sources']}")
    for flag, count in sorted(summary["flags"].items()):
        print(f"  {flag}: {count}")
    for record in report["records"]:
        if record["flags"]:
            print(f"  [{','.join(record['flags'])}] {record['role']} {record['name']!r} at {record['element']}")
    if "aria_comparison" in report:
        print(f"browser comparison {report['aria_comparison']['counts']}")
    return 0


# ──── headings ────────────────────────────────────────────────────────────────────────────────────────────
# 保存済み HTML の見出し階層（<h1>〜<h6>）とランドマーク構造（<main>, <nav>, <header> 等）を観測する。
#
# 見出しのレベル、テキスト、要素の位置、包含するランドマーク、非表示状態、
# 構造上の不連続（階層のスキップ、空の見出し、複数の h1、メインランドマークの欠落、
# 未ラベルのランドマーク等）を記録する。判断はしない。数えるだけ。
#
# ネットワークには出ない。
#
#     python blueprobe.py headings page.html [--json]
#     python blueprobe.py headings capture.json  # btk-browser-dom/1 または html-snapshot/1

_HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
_LANDMARK_ROLES = {"main", "navigation", "banner", "contentinfo", "complementary", "region", "search"}
_SECTIONING_TAGS = {"article", "aside", "main", "nav", "section"}


def _is_inside_sectioning(node):
    cursor = node.parent
    while cursor is not None and cursor.tag != "#document":
        if cursor.tag in _SECTIONING_TAGS:
            return True
        cursor = cursor.parent
    return False


def _landmark_role(node, ids, labels):
    explicit = node.attributes.get("role", "").split()
    if explicit and explicit[0] in _LANDMARK_ROLES:
        return explicit[0]
    tag = node.tag
    if tag == "main":
        return "main"
    if tag == "nav":
        return "navigation"
    if tag == "aside":
        return "complementary"
    if tag == "header":
        return "banner" if not _is_inside_sectioning(node) else None
    if tag == "footer":
        return "contentinfo" if not _is_inside_sectioning(node) else None
    if tag == "section":
        return "region" if _landmark_label(node, ids, labels) else None
    return None


def _heading_level(node):
    """A valid aria-level (integer >= 1) wins. A missing, non-integer, zero or negative
    aria-level falls back to the HTML level (h1-h6), or to ARIA's default 2 for role=heading."""
    fallback = _HEADINGS.get(node.tag, 2)
    raw = node.attributes.get("aria-level", "").strip()
    if not raw:
        return fallback
    try:
        level = int(raw)
    except ValueError:
        return fallback
    return level if level >= 1 else fallback


def _landmark_label(node, ids, labels):
    """Same name computation as accessible_names (aria-labelledby, aria-label, then title)."""
    return _name(node, None, ids, labels)[0]


def _find_enclosing_landmark(node, ids, labels):
    cursor = node.parent
    while cursor is not None and cursor.tag != "#document":
        role = _landmark_role(cursor, ids, labels)
        if role is not None:
            label = _landmark_label(cursor, ids, labels)
            return {"tag": cursor.tag, "role": role, "label": label, "element": _path(cursor)}
        cursor = cursor.parent
    return None


def _headings_observe(html: str, url: str | None = None) -> dict:
    """1 ページの見出し階層とランドマーク構造の観測。

    flags (構造的な状態の観測区分):
      empty_heading            テキストが空の見出し
      skipped_heading_level    例: h1 の直後に h3 が出現（レベル2をスキップ）
      multiple_h1              ページ内に複数の h1 が存在
      missing_main_landmark    コンテンツが存在するのに <main> / role="main" が存在しない
      unlabelled_landmark      ラベルが付けられていないランドマーク（section / nav 等）
      heading_outside_landmark ランドマーク外にある見出し
    """
    return _headings_from_nodes(*_accessibility_nodes(html), url)


def _headings_from_nodes(nodes, ids, visibility, url, labels=None):
    if labels is None:
        labels = _live_labels(nodes, ids, visibility)
    report = new_report()

    last_visible_level = 0
    h1_count = 0
    has_main_landmark = False

    for index, node in enumerate(nodes):
        if visibility[index] & 4:
            continue
        is_hidden = bool(visibility[index])

        # Check if node is a landmark
        role = _landmark_role(node, ids, labels)
        if role is not None:
            if role == "main" and not is_hidden:
                has_main_landmark = True
            label = _landmark_label(node, ids, labels)
            landmark_flags = []
            if role in ("region", "navigation") and not label:
                landmark_flags.append("unlabelled_landmark")
            record = {"key": f"{url or ''}#landmark-{index}", "type": "landmark", "url": url,
                      "tag": node.tag, "role": role, "label": label, "element": _path(node),
                      "hidden": is_hidden, "flags": landmark_flags}
            report["records"].append(record)
            for flag in landmark_flags:
                report["counts"][flag] += 1

        # Check if node is a heading
        if node.tag in _HEADINGS or node.attributes.get("role") == "heading":
            level = _heading_level(node)
            text = _text(node, ids)
            enclosing = _find_enclosing_landmark(node, ids, labels)
            heading_flags = []
            if not text:
                heading_flags.append("empty_heading")
            if not is_hidden:
                if level == 1:
                    h1_count += 1
                    if h1_count > 1:
                        heading_flags.append("multiple_h1")
                if last_visible_level > 0 and level > last_visible_level + 1:
                    heading_flags.append("skipped_heading_level")
                last_visible_level = level
            if enclosing is None and not is_hidden:
                heading_flags.append("heading_outside_landmark")

            record = {"key": f"{url or ''}#heading-{index}", "type": "heading", "url": url,
                      "level": level, "tag": node.tag, "text": text, "element": _path(node),
                      "landmark": enclosing, "hidden": is_hidden, "flags": heading_flags}
            report["records"].append(record)
            for flag in heading_flags:
                report["counts"][flag] += 1

    headings = [r for r in report["records"] if r.get("type") == "heading" and not r["hidden"]]
    if headings and not has_main_landmark:
        report["counts"]["missing_main_landmark"] = 1
        report["records"].append({"key": f"{url or ''}#page", "type": "page", "url": url,
                                  "visible_headings": len(headings), "flags": ["missing_main_landmark"]})

    return report


def _headings_observe_capture(capture: dict) -> dict:
    """btk-browser-dom/1 または html-snapshot/1 の JSON キャプチャを観測する。"""
    return _headings_observe(_capture_html(capture), capture.get("url"))


def observe_accessibility(capture: dict) -> dict:
    """Reuse one validated saved capture and one tree for names and headings.

    Each value has exactly its existing observer's report contract. No live
    browser checks or CSS evaluation are implied; ARIA comparison uses only
    the optional recorded browser snapshot. The tree is not returned or cached.
    """
    html = _capture_html(capture)
    nodes, ids, visibility = _accessibility_nodes(html)
    url = capture.get("url")
    labels = _live_labels(nodes, ids, visibility)
    return {
        "names": _compare_captured_names(_names_from_nodes(nodes, ids, visibility, url, labels), capture),
        "headings": _headings_from_nodes(nodes, ids, visibility, url, labels),
    }


def _headings_summarize(report: dict) -> dict:
    headings = [r for r in report["records"] if r.get("type") == "heading"]
    landmarks = [r for r in report["records"] if r.get("type") == "landmark"]
    levels = Counter(f"h{r['level']}" for r in headings)
    return {"headings": len(headings), "landmarks": len(landmarks), "levels": dict(sorted(levels.items())),
            "flags": {k: v for k, v in report["counts"].items() if v}}


def _headings_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py headings", description="\U0001f9ed 保存済み HTML の見出し階層とランドマーク構造を観測する（ネットワークに出ない）")
    ap.add_argument("path", type=Path, help="HTML、または btk-browser-dom/1 / html-snapshot/1 の JSON")
    ap.add_argument("--format", choices=_FORMATS, default="text", help="📤 出力の形式（既定: text）")
    ap.add_argument("--json", action="store_const", const="json", dest="format", help="--format json の短い書き方。人向けの行の代わりに JSON で出す")
    args = ap.parse_args(argv)
    try:
        text = args.path.read_text(encoding="utf-8")
        report = _headings_observe_capture(_read_data(text)) if args.path.suffix in _DATA_SUFFIXES else _headings_observe(text)
    except (OSError, ValueError) as error:
        print(f"heading_observations: {error}", file=sys.stderr)
        return 2
    summary = _headings_summarize(report)
    if args.format != "text":
        _print_report({"summary": summary, "records": report["records"]}, args.format, ensure_ascii=False, indent=1)
        return 0
    print(f"headings {summary['headings']} levels {summary['levels']} landmarks {summary['landmarks']}")
    for flag, count in sorted(summary["flags"].items()):
        print(f"  {flag}: {count}")
    for record in report["records"]:
        if record.get("type") == "heading":
            lm = f" in {record['landmark']['role']}" if record.get("landmark") else " (outside landmark)"
            flags_str = f" [{','.join(record['flags'])}]" if record["flags"] else ""
            print(f"  {flags_str} h{record['level']} {record['text']!r}{lm} at {record['element']}")
        elif record.get("type") == "landmark":
            flags_str = f" [{','.join(record['flags'])}]" if record["flags"] else ""
            label_str = f" ({record['label']!r})" if record.get("label") else ""
            print(f"  {flags_str} landmark {record['role']}{label_str} at {record['element']}")
    return 0


# ──── web ─────────────────────────────────────────────────────────────────────────────────────────────────
# Read saved Web observations and source inventories, without a browser or SDK.
#
# This is an observation adapter, never a native-equivalence or integrity verifier.

WEB_SCHEMA = "web-portability-observations/1"
_WEB_LANGUAGES = {".dart": "dart", ".kt": "kotlin", ".swift": "swift"}
_WEB_EXCLUDED = {".git", ".dart_tool", ".venv", "node_modules", "build", "Pods", "vendor"}
_WEB_BUILD_FILES = {"pubspec.yaml", "pubspec.lock", "Podfile", "Podfile.lock",
               "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
               "gradle-wrapper.properties", "project.pbxproj", "Package.swift", "Package.resolved"}


def source_inventory(root: Path) -> list[dict]:
    """Hash source bytes; do not infer symbols, call graphs or executable behavior."""
    rows = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(part in _WEB_EXCLUDED for part in relative.parts) or path.is_symlink():
            continue
        if (path.suffix not in _WEB_LANGUAGES and path.name not in _WEB_BUILD_FILES) or not path.is_file():
            continue
        data = path.read_bytes()
        rows.append({"path": relative.as_posix(), "language": _WEB_LANGUAGES.get(path.suffix),
                     "kind": "build-config" if path.name in _WEB_BUILD_FILES else "source",
                     "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    return rows


def _web_controls(value):
    if not isinstance(value, list) or not value:
        raise ValueError("missing control inventory")
    for control in value:
        if not isinstance(control, dict) or not isinstance(control.get("label"), str):
            raise ValueError("invalid control label")
        if not isinstance(control.get("visible"), bool):
            raise ValueError("invalid visibility")
        box = control.get("box", {})
        if not isinstance(box, dict):
            raise ValueError("invalid box")
        for name in ("x", "y", "width", "height"):
            number = box.get(name)
            if type(number) not in (int, float) or not math.isfinite(number):
                raise ValueError("invalid box coordinate")
        if box["width"] < 0 or box["height"] < 0:
            raise ValueError("negative box size")
    return value


def _web_nonfinite(value):
    raise ValueError(f"non-finite JSON number: {value}")


def _web_observe(root: Path, *, source_root: Path | None = None) -> dict:
    """Preserve receipts verbatim beside derived geometry and action records.

    Consumer-specific catalogue coverage and screenshot verification remain with
    the producer's existing verifier. Source hashes are not route bindings.
    """
    root = Path(root)
    if not root.is_dir():
        raise ValueError("observation root must be a directory")
    report = new_report()
    builds = set()
    for path in sorted(root.rglob("web-observation.json")):
        key = path.relative_to(root).as_posix()
        raw = None
        try:
            data = path.read_bytes()
            raw = data.decode("utf-8")
            raw = json.loads(raw, parse_constant=_web_nonfinite)
            if not isinstance(raw, dict) or raw.get("schema") != "flutter-web-observation/1":
                raise ValueError("unsupported observation schema")
            build = raw.get("build_sha")
            if not isinstance(build, str) or len(build) != 40 or any(c not in "0123456789abcdef" for c in build):
                raise ValueError("missing immutable build SHA")
            display = raw["runtime"]["display"]
            controls = _web_controls(display["controls"])
            if not isinstance(raw.get("url"), str) or not raw["url"]:
                raise ValueError("missing observed URL")
            exploration_path = path.with_name("exploration.json")
            exploration = None
            if exploration_path.exists():
                exploration = json.loads(exploration_path.read_text(encoding="utf-8"), parse_constant=_web_nonfinite)
                if exploration.get("schema") != "flutter-web-exploration/1" or not isinstance(exploration.get("actions"), list):
                    raise ValueError("unsupported exploration receipt")
            builds.add(build)
            report["records"].append({"key": key, "raw": raw,
                "raw_exploration": exploration,
                "derived": {"url": raw["url"], "reported_build_sha": build,
                    "controls": controls, "viewport": display.get("viewport"),
                    "actions": None if exploration is None else exploration["actions"],
                    "producer_status": raw.get("status"),
                    "capture_errors": raw.get("capture_errors"),
                    "evidence_sha256": hashlib.sha256(data).hexdigest()}})
            report["counts"]["observations"] += 1
            if raw.get("status") != "passed" or raw.get("capture_errors"):
                report["counts"]["producer_failed_or_incomplete"] += 1
            if exploration is None:
                report["counts"]["missing_action_receipts"] += 1
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            report["counts"]["invalid"] += 1
            report["unknown"].append({"key": key, "raw": raw, "reason": str(error)})
    if not report["records"]:
        report["counts"]["invalid"] += 1
        report["unknown"].append({"key": ".", "raw": None, "reason": "no usable observations"})
    if len(builds) > 1:
        report["counts"]["invalid"] += 1
        report["unknown"].append({"key": ".", "raw": sorted(builds), "reason": "mixed reported build SHAs"})
    if source_root is not None and not Path(source_root).is_dir():
        raise ValueError("source root must be a directory")
    return {"schema": WEB_SCHEMA, "scope": "saved-web-observations",
        "current_code_executed": False, "native_equivalence_verified": False,
        "report": report,
        "sources": source_inventory(Path(source_root)) if source_root is not None else [],
        "unobserved": ["backend request/response bodies and state transitions",
            "full DOM/accessibility hierarchy and per-action geometry/state changes",
            "OS permissions, native plugins and device side effects",
            "source-to-route bindings and source/build correspondence",
            "independent Python/Node implementation conformance"]}


def _web_main(argv=None):
    parser = argparse.ArgumentParser(prog="blueprobe.py web", description="\U0001f310 Read saved Web observations and source inventories, without a browser or SDK.")
    parser.add_argument("observations", type=Path, help="directory searched for web-observation.json receipts")
    parser.add_argument("--source-root", type=Path, help="directory to inventory as sources (hashes only, not route bindings)")
    parser.add_argument("--format", choices=_FORMATS[1:], default="json", help="📤 output format (default: json)")
    args = parser.parse_args(argv)
    try:
        result = _web_observe(args.observations, source_root=args.source_root)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    _print_report(result, args.format, ensure_ascii=True, indent=2, allow_nan=False)
    return 2 if result["report"]["counts"]["invalid"] else 0


# ──── tools: python blueprobe.py <tool> … / blueprobe.<tool>.observe(…) ──────────────────────────────

# ──── explicit DOM ID references ────

_REFERENCE_HTML_LIMIT = 2 * 1024 * 1024
_REFERENCE_CAPTURE_LIMIT = 8 * 1024 * 1024
_OBSERVATION_RECORD_BYTE_LIMIT = 4 * 1024 * 1024


class _BoundedObservationRecords:
    """Keep a deterministic prefix under count and compact JSON array byte limits."""

    def __init__(self, max_records):
        self.records = []
        self.max_records = max_records
        self.remaining = _OBSERVATION_RECORD_BYTE_LIMIT - 2  # array brackets
        self.full = False

    def add(self, row):
        if self.full or len(self.records) >= self.max_records:
            return False
        size = len(json.dumps(row, ensure_ascii=True, separators=(",", ":"))) + bool(self.records)
        if size > self.remaining:
            self.full = True
            return False
        self.records.append(row)
        self.remaining -= size
        return True
_REFERENCE_LIST_ARIA = frozenset(("aria-labelledby", "aria-describedby", "aria-controls",
                                  "aria-owns", "aria-flowto", "aria-details"))
_REFERENCE_SINGLE_ARIA = frozenset(("aria-activedescendant", "aria-errormessage"))
_REFERENCE_SINGLE_HTML = {
    "for": frozenset(("label",)),
    "list": frozenset(("input",)),
    "form": frozenset(("button", "fieldset", "input", "object", "output", "select", "textarea")),
    "popovertarget": frozenset(("button", "input")),
}
_REFERENCE_LIST_HTML = {"for": frozenset(("output",)), "headers": frozenset(("td", "th"))}
_REFERENCE_INERT = frozenset(("template", "noscript", "iframe", "noembed", "noframes",
                              "textarea", "title", "xmp", "plaintext"))
_ASCII_ID_SPACE = re.compile(r"[ \t\r\n\f]")

# Explicit local fragment IRIs, not a general CSS parser or URL fetcher.
_SVG_HREF_TAGS = frozenset(("use", "textpath", "mpath", "lineargradient", "radialgradient",
                            "pattern", "filter", "feimage", "image", "animate", "animatemotion",
                            "animatetransform", "set"))
_SVG_IRI_ATTRIBUTES = frozenset(("clip-path", "mask", "filter", "fill", "stroke",
                                 "marker", "marker-start", "marker-mid", "marker-end", "cursor"))
_SVG_URL_START = re.compile(r"url\(", re.IGNORECASE)
_SVG_URL = re.compile(r"""url\([ \t\r\n\f]*(?:"([^"]*)"|'([^']*)'|([^'"() \t\r\n\f]*))[ \t\r\n\f]*\)""",
                      re.IGNORECASE)
_ASCII_SPACE = " \t\r\n\f"


def _svg_reference(node, attr, raw, *, base_uncertain):
    """Return (status, target) for an explicit SVG IRI, or None for unrelated values.

    A None status means the decoded fragment can use the shared document ID index.
    Do not guess CSS escapes, multiple URLs, fallback expressions or base resolution.
    """
    from urllib.parse import unquote

    value = raw.strip(_ASCII_SPACE)
    if attr in ("href", "xlink:href") and node.tag in _SVG_HREF_TAGS:
        if attr == "xlink:href" and "href" in node.attributes:
            return None  # SVG 2: href takes precedence, even if empty
    elif attr in _SVG_IRI_ATTRIBUTES and _SVG_URL_START.search(value):
        match = _SVG_URL.fullmatch(value)
        if match is None:
            return "unsupported_reference", raw
        value = next(group for group in match.groups() if group is not None)
    else:
        return None

    if not value or value == "#":
        return "empty_reference", value
    if "\\" in value or any(ord(ch) < 32 for ch in value):
        return "unsupported_reference", raw
    if not value.startswith("#"):
        return "external_reference", value
    if base_uncertain:
        return "unverified_base", value
    fragment = value[1:]
    if re.search(r"%(?![0-9a-fA-F]{2})", fragment):
        return "invalid_reference", value
    try:
        ident = unquote(fragment, encoding="utf-8", errors="strict")
    except UnicodeError:
        return "invalid_reference", value
    if not ident or _ASCII_ID_SPACE.search(ident):
        return "invalid_reference", value
    return None, ident


def _saved_records(text, max_records, label="HTML"):
    """Check one saved document and its positive record cap; return its bounded record list."""
    if type(max_records) is not int or max_records < 1:
        raise ValueError("max_records must be a positive integer")
    if not isinstance(text, str) or len(text.encode("utf-8")) > _REFERENCE_HTML_LIMIT:
        raise ValueError(f"saved {label} exceeds byte limit")
    return _BoundedObservationRecords(max_records)


def _resource_input(html, max_records):
    if not isinstance(html, str):
        raise ValueError("HTML must be a string of at most 2 MiB")
    data = html.encode("utf-8")
    if len(data) > _REFERENCE_HTML_LIMIT:
        raise ValueError("HTML must be a string of at most 2 MiB")
    if type(max_records) is not int or not 1 <= max_records <= 100_000:
        raise ValueError("max_records must be an integer in 1..100000")
    return data


def _static_reference_scope(html):
    """One saved light-tree approximation shared by ID and asset observations."""
    tree = HtmlTree(html)
    nodes = []
    excluded, svg_nodes, xml_base_nodes = set(), set(), set()
    document_base = False
    skipped = 0
    for index, node in enumerate(_walk_elements(tree.root)):
        if node.parent in excluded:
            excluded.add(node)
            skipped += 1
            continue
        if node.tag in _REFERENCE_INERT:
            excluded.add(node)
        # Only actual SVG subtrees, excluding HTML foreignObject descendants.
        if node.tag == "svg" or (node.parent in svg_nodes and node.parent.tag != "foreignobject"):
            svg_nodes.add(node)
        if "xml:base" in node.attributes or node.parent in xml_base_nodes:
            xml_base_nodes.add(node)
        if node.tag == "base" and node not in svg_nodes and "href" in node.attributes:
            document_base = True
        nodes.append((index, node))
    return nodes, svg_nodes, xml_base_nodes, document_base, skipped


def _references_observe(html: str, url: str | None = None, *, max_records: int = 5000) -> dict:
    """Observe explicit ID/IDREF attributes in the saved document's light-tree approximation.

    No network, JS evaluation, CSS matching or target-type/accessibility validation.
    IDs are case-sensitive and not Unicode-normalized. Inert/template descendants
    are counted but not used to resolve document IDs. Selected SVG href and url()
    attributes use the same index; external/unsupported IRIs and uncertain base
    resolution remain unverified. No navigation fragment, shadow-root or dynamic
    reference inference. Node indices are zero-based parsed DOM preorder.
    A complete report is complete only for this declared static observation scope.
    """
    source_sha256 = hashlib.sha256(_resource_input(html, max_records)).hexdigest()
    if url is not None and not isinstance(url, str):
        raise ValueError("url must be a string or None")
    return _references_from_scope(_static_reference_scope(html), url, source_sha256, max_records)


def _references_from_scope(scope, url, source_sha256, max_records):
    nodes, svg_nodes, xml_base_nodes, document_base, skipped = scope
    ids: dict[str, tuple[int, str, int]] = {}
    counts: Counter = Counter()
    bounded = _BoundedObservationRecords(max_records)
    records = bounded.records
    references_seen = omitted = valid_ids = 0

    def emit(kind, status, index, tag, attr, target, matches=0, target_node=None):
        nonlocal omitted
        counts[status] += 1
        if not bounded.add({"kind": kind, "status": status, "node": index, "tag": tag,
                            "attribute": attr, "target": target, "target_count": matches,
                            "target_node": target_node}):
            omitted += 1

    def resolve(index, node, attr, token, status=None):
        nonlocal references_seen
        references_seen += 1
        if status is not None:
            emit("reference", status, index, node.tag, attr, token)
            return
        first, _, count = ids.get(token, (None, "", 0))
        status = "resolved" if count == 1 else "ambiguous" if count else "missing"
        emit("reference", status, index, node.tag, attr, token, count,
             first if count == 1 else None)

    for index, node in nodes:
        if "id" not in node.attributes:
            continue
        ident = node.attributes["id"] or ""
        if not ident or _ASCII_ID_SPACE.search(ident):
            emit("id", "invalid_id", index, node.tag, "id", ident)
            continue
        valid_ids += 1
        first, tag, count = ids.get(ident, (index, node.tag, 0))
        ids[ident] = (first, tag, count + 1)

    for ident, (index, tag, count) in ids.items():
        if count > 1:
            emit("id", "duplicate_id", index, tag, "id", ident, count)

    for index, node in nodes:
        for attr, value in node.attributes.items():
            multi = attr in _REFERENCE_LIST_ARIA or node.tag in _REFERENCE_LIST_HTML.get(attr, ())
            aria_single = attr in _REFERENCE_SINGLE_ARIA
            html_single = node.tag in _REFERENCE_SINGLE_HTML.get(attr, ())
            raw = value or ""
            if not (multi or aria_single or html_single):
                if node in svg_nodes:
                    observed = _svg_reference(node, attr, raw,
                                              base_uncertain=document_base or node in xml_base_nodes)
                    if observed is not None:
                        status, token = observed
                        resolve(index, node, attr, token, status)
                continue
            if multi or aria_single:
                # Iterate IDREFs rather than retaining every token, including
                # those whose observation rows exceed the record budget.
                tokens = re.finditer(r"[^ \t\r\n\f]+", raw)
                first = next(tokens, None)
                if first is None:
                    resolve(index, node, attr, raw, "empty_reference")
                elif aria_single and next(tokens, None) is not None:
                    resolve(index, node, attr, raw, "invalid_reference")
                else:
                    resolve(index, node, attr, first.group())
                    for token in tokens:
                        resolve(index, node, attr, token.group())
                continue
            if not raw:
                resolve(index, node, attr, raw, "empty_reference")
            elif html_single and _ASCII_ID_SPACE.search(raw):
                resolve(index, node, attr, raw, "invalid_reference")
            else:
                resolve(index, node, attr, raw)

    return {"schema": "blueprobe-dom-references/1", "url": url,
            "scope": "static-light-tree-idrefs-svg-fragments", "source_sha256": source_sha256,
            "status": "truncated" if omitted else "observed" if records else "empty",
            "complete": omitted == 0, "omitted_records": omitted, "skipped_descendants": skipped,
            "id_declarations": valid_ids, "distinct_ids": len(ids), "references": references_seen,
            "counts": dict(counts), "records": records}


def _references_observe_capture(capture: dict, **kwargs) -> dict:
    if not isinstance(capture, dict):
        raise ValueError("expected a saved DOM capture object")
    return _references_observe(_capture_html(capture), capture.get("url"), **kwargs)


def _read_saved_dom(path: Path) -> tuple[str, str | None]:
    """Read bounded saved HTML/SVG or a supported DOM capture; never fetch."""
    capture = path.suffix.lower() in _DATA_SUFFIXES
    limit = _REFERENCE_CAPTURE_LIMIT if capture else _REFERENCE_HTML_LIMIT
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("saved input exceeds byte limit")
    text = data.decode("utf-8")
    if not capture:
        return text, None
    snapshot = _read_data(text)
    if not isinstance(snapshot, dict):
        raise ValueError("expected a saved DOM capture object")
    return _capture_html(snapshot), snapshot.get("url")


def _saved_dom_report(name, args, observe, show_text, *, ensure_ascii):
    """📥→📤 One saved-DOM subcommand: read ``args.path``, observe ``(html, url)``, print the report.

    An explicit ``--url`` must agree with a capture's own URL. Returns the report, or None after
    one ``<name>: <error>`` line on stderr (the caller exits 2)."""
    try:
        html, captured_url = _read_saved_dom(args.path)
        url = getattr(args, "url", None)
        if url is not None and captured_url is not None and url != captured_url:
            raise ValueError("explicit URL conflicts with saved capture URL")
        report = observe(html, captured_url if url is None else url)
    except (OSError, ValueError, RecursionError) as error:
        print(f"{name}: {error}", file=sys.stderr)
        return None
    if args.format != "text":
        _print_report(report, args.format, ensure_ascii=ensure_ascii, indent=1)
    else:
        show_text(report)
    return report


def _references_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py references", description="Observe explicit saved DOM ID references offline")
    ap.add_argument("path", type=Path, help="HTML/SVG or btk-browser-dom/1 / html-snapshot/1 JSON")
    ap.add_argument("--format", choices=_FORMATS, default="text")
    ap.add_argument("--against", type=Path, help="earlier saved HTML: report hygiene counter deltas instead")
    ap.add_argument("--max-records", type=int, default=5000)
    ap.add_argument("--strict", action="store_true", help="Require nonempty, complete and resolved static ID references with no ID anomalies")
    args = ap.parse_args(argv)

    def show_text(report):
        print(f"{report['status']}: IDs {report['id_declarations']}, references {report['references']}, "
              f"omitted {report['omitted_records']}, skipped descendants {report['skipped_descendants']}")
        for status, count in sorted(report["counts"].items()):
            print(f"  {status}: {count}")
        for row in report["records"]:
            if row["status"] != "resolved":
                print(f"  [{row['status']}] node {row['node']} {row['tag']} {row['attribute']} "
                      f"{ascii(row['target'])} ({row['target_count']} targets)")
    report = _saved_dom_report("references", args, lambda html, url: _references_observe(
        html, url, max_records=args.max_records), show_text, ensure_ascii=True)
    if report is None:
        return 2
    failed = (not report["complete"] or report["references"] == 0
              or any(status != "resolved" for status in report["counts"]))
    return int(args.strict and failed)



# ──── saved DOM structure comparison ────

def _structure_snapshot(html, url):
    if not isinstance(html, str) or len(html.encode("utf-8")) > _REFERENCE_HTML_LIMIT:
        raise ValueError("HTML must be a string of at most 2 MiB")
    if url is not None and not isinstance(url, str):
        raise ValueError("url must be a string or None")
    root = HtmlTree(html).root
    nodes = [root, *_walk_elements(root)]
    if len(nodes) > 100_001:
        raise ValueError("parsed document exceeds 100000 element limit")
    counts = Counter()
    invalid_ids = 0
    for node in nodes:
        if "id" in node.attributes:
            ident = node.attributes["id"] or ""
            if not ident or _ASCII_ID_SPACE.search(ident):
                invalid_ids += 1
            else:
                counts[ident] += 1
    digests = {}
    positions = {}
    # Bottom-up: one digest per subtree, not a serialized copy of every subtree.
    # Adjacent parsed text is coalesced; attribute order is not structural.
    for node in reversed(nodes):
        children = []
        text = []
        position = 0
        for child in node.children:
            if isinstance(child, _TextNode):
                text.append(child.data)
                continue
            if text:
                children.append(("text", "".join(text)))
                text.clear()
            children.append(("element", digests[child]))
            positions[child] = position
            position += 1
        if text:
            children.append(("text", "".join(text)))

        def fingerprint(attributes):
            payload = json.dumps([node.tag, sorted(attributes.items()), children],
                                 ensure_ascii=True, separators=(",", ":"))
            return hashlib.sha256(payload.encode("ascii")).hexdigest()

        digests[node] = fingerprint(node.attributes)
        ident = node.attributes.get("id")
        if ident and counts[ident] == 1:
            # Only the root ID is omitted. Descendant IDs, references, attributes,
            # ordered text and children stay exact; this is not a rename engine.
            neutral = {key: value for key, value in node.attributes.items() if key != "id"}
            positions[(node, "neutral")] = fingerprint(neutral)

    anchors = {}
    for index, node in enumerate(nodes[1:]):
        ident = node.attributes.get("id")
        if not ident or counts[ident] != 1:
            continue
        parent = node.parent
        parent_id = parent.attributes.get("id")
        if parent is root:
            parent_key = {"kind": "document"}
        elif parent_id and counts[parent_id] == 1:
            parent_key = {"kind": "id", "id": parent_id, "tag": parent.tag}
        else:
            parent_key = {"kind": "unidentified", "tag": parent.tag}
        anchors[ident] = {"node": index, "tag": node.tag, "parent": parent_key,
                          "element_position": positions[node], "subtree_sha256": digests[node],
                          "root_id_neutral_sha256": positions[(node, "neutral")]}
    summary = {"url": url, "source_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
               "structure_sha256": digests[root], "elements": len(nodes) - 1,
               "distinct_valid_ids": len(counts), "invalid_ids": invalid_ids,
               "duplicate_ids": sum(count > 1 for count in counts.values())}
    return summary, counts, anchors


def _structure_compare(before: str, after: str, *, before_url=None, after_url=None,
                       max_records: int = 5000) -> dict:
    """Compare saved parsed trees by explicit unique IDs, not historical node identity.

    Includes inert/template markup: this is structural source evidence, not a
    live light-DOM ID namespace. Parent/position changes are observations only.
    Equivalent subtrees with different root IDs are copy/rename candidates,
    never inferred transfer events or executable edits.
    """
    if type(max_records) is not int or not 1 <= max_records <= 100_000:
        raise ValueError("max_records must be an integer in 1..100000")
    old, old_counts, old_anchors = _structure_snapshot(before, before_url)
    new, new_counts, new_anchors = _structure_snapshot(after, after_url)
    equivalent = Counter()
    retained = Counter()
    retained_id = {}
    for ident, anchor in old_anchors.items():
        digest = anchor["root_id_neutral_sha256"]
        equivalent[digest] += 1
        if ident in new_anchors and new_anchors[ident]["root_id_neutral_sha256"] == digest:
            retained[digest] += 1
            retained_id[digest] = ident

    counts = Counter()
    changes = Counter()
    bounded = _BoundedObservationRecords(max_records)
    records = bounded.records
    for ident in sorted(old_counts.keys() | new_counts.keys()):
        a, b = old_counts[ident], new_counts[ident]
        left, right = old_anchors.get(ident), new_anchors.get(ident)
        row = {"id": ident, "before_count": a, "after_count": b, "before": left, "after": right,
               "parent_relation": None, "position_changed": None, "content_changed": None,
               "equivalent_before_count": None, "retained_equivalent_count": None,
               "unique_retained_equivalent_id": None}
        if a > 1 or b > 1:
            row["status"] = "ambiguous"
        elif not a:
            row["status"] = "added"
            digest = right["root_id_neutral_sha256"]
            row["equivalent_before_count"] = equivalent[digest]
            row["retained_equivalent_count"] = retained[digest]
            if retained[digest] == 1:
                row["unique_retained_equivalent_id"] = retained_id[digest]
            if retained[digest]:
                changes["retained_equivalent_candidate"] += 1
        elif not b:
            row["status"] = "removed"
        else:
            row["status"] = "paired_id"
            left_parent, right_parent = left["parent"], right["parent"]
            relation = ("unknown" if "unidentified" in (left_parent["kind"], right_parent["kind"])
                        else "same" if left_parent == right_parent else "different")
            row["parent_relation"] = relation
            row["content_changed"] = left["subtree_sha256"] != right["subtree_sha256"]
            if row["content_changed"]:
                changes["content_changed"] += 1
            if relation == "different":
                changes["parent_changed"] += 1
            elif relation == "same":
                row["position_changed"] = left["element_position"] != right["element_position"]
                if row["position_changed"]:
                    changes["position_changed"] += 1
            else:
                changes["parent_unknown"] += 1
        counts[row["status"]] += 1
        bounded.add(row)

    total = sum(counts.values())
    return {"schema": "blueprobe-dom-structure/1", "scope": "parsed-tree-including-inert-markup",
            "before": old, "after": new,
            "source_equal": old["source_sha256"] == new["source_sha256"],
            "structure_equal": old["structure_sha256"] == new["structure_sha256"],
            "status": "truncated" if total > len(records) else "observed" if total else "no_anchors",
            "complete": total == len(records), "omitted_records": total - len(records),
            "counts": dict(counts), "changes": dict(changes), "records": records}


def _structure_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py structure",
                                 description="Compare saved DOM trees by explicit IDs, offline")
    ap.add_argument("before", type=Path)
    ap.add_argument("after", type=Path)
    ap.add_argument("--format", choices=_FORMATS, default="text")
    ap.add_argument("--against", type=Path, help="earlier saved HTML: report hygiene counter deltas instead")
    ap.add_argument("--max-records", type=int, default=5000)
    ap.add_argument("--strict", action="store_true",
                    help="Require complete, nonempty, unambiguous anchor observations (not unchanged content)")
    args = ap.parse_args(argv)
    try:
        before, before_url = _read_saved_dom(args.before)
        after, after_url = _read_saved_dom(args.after)
        report = _structure_compare(before, after, before_url=before_url, after_url=after_url,
                                    max_records=args.max_records)
    except (OSError, ValueError, RecursionError) as error:
        print(f"structure: {error}", file=sys.stderr)
        return 2
    if args.format != "text":
        _print_report(report, args.format, ensure_ascii=True, indent=1)
    else:
        print(f"{report['status']}: source_equal={report['source_equal']} "
              f"structure_equal={report['structure_equal']} omitted={report['omitted_records']}")
        print(f"  counts: {report['counts']}")
        print(f"  changes: {report['changes']}")
        for row in report["records"]:
            print(f"  {ascii(row['id'])}: {row['status']} parent={row['parent_relation']} "
                  f"position_changed={row['position_changed']} content_changed={row['content_changed']}")
    failed = (not report["complete"] or not report["records"] or report["counts"].get("ambiguous")
              or report["before"]["invalid_ids"] or report["after"]["invalid_ids"])
    return int(bool(args.strict and failed))



# ──── explicit asset URL observations ────

_ASSET_ATTRIBUTES = {
    "script": ("src",), "img": ("src", "srcset"), "source": ("src", "srcset"),
    "audio": ("src",), "video": ("src", "poster"), "track": ("src",),
    "iframe": ("src",), "embed": ("src",), "object": ("data",),
}
_ASSET_LINK_RELS = frozenset(("stylesheet", "icon", "preload", "modulepreload", "manifest",
                             "apple-touch-icon", "mask-icon", "prefetch"))
_ASSET_URL_LIMIT = 8192


def _asset_url(value, base=None):
    """Conservative HTTP(S) URL identity, not a browser/WHATWG URL parser.

    Encode Unicode and spaces, preserve queries and escapes, strip fragments.
    Reject ambiguous host/path syntax rather than map to an assumed file.
    """
    from urllib.parse import quote, urljoin, urlsplit, urlunsplit

    if (not isinstance(value, str) or not value or len(value) > _ASSET_URL_LIMIT
            or "\\" in value or any(ord(ch) < 32 or ord(ch) == 127 for ch in value)
            or re.search(r"%(?![0-9a-fA-F]{2})", value)):
        raise ValueError("unsupported URL spelling")
    # urljoin treats a missing authority as a same-origin path, whereas
    # a browser may select another host or reject the reference altogether.
    if re.match(r"(?:https?:)?//(?:/|[?#]|$)", value, re.IGNORECASE):
        raise ValueError("unsupported URL authority")
    reference = urlsplit(value)
    # Scheme-only HTTP(S) references can still depend on the document base.
    if reference.scheme in ("http", "https") and not reference.netloc:
        raise ValueError("unsupported URL authority")
    # urljoin collapses empty segments in either relative paths or their base.
    if (base is not None and not reference.scheme and not reference.netloc
            and reference.path and not reference.path.startswith("/")
            and ("//" in reference.path or "//" in urlsplit(base).path)):
        raise ValueError("unsupported relative URL path")
    parts = urlsplit(urljoin(base, value) if base is not None else value)
    if (parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None
            or parts.password is not None or not parts.hostname.isascii()
            or not re.fullmatch(r"[A-Za-z0-9.-]+", parts.hostname)
            or re.search(r"%2e", parts.path, re.IGNORECASE)
            or any(segment in (".", "..") for segment in parts.path.split("/"))):
        raise ValueError("expected unambiguous absolute HTTP(S) URL")
    port = parts.port
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("invalid URL port")
    host = parts.hostname.lower()
    if port is not None and port != (443 if parts.scheme == "https" else 80):
        host += ":" + str(port)
    path = quote(parts.path or "/", safe="/:@!$&'()*+,;=-._~%")
    query = quote(parts.query, safe="/?:@!$&'()*+,;=-._~%[]")
    return urlunsplit((parts.scheme, host, path, query, ""))


def _asset_attributes(node, svg):
    attrs = node.attributes
    if svg:
        if node.tag in ("image", "feimage", "use"):
            for attr in ("href", "xlink:href"):
                if attr in attrs:
                    # Same SVG precedence as the ID reference observer.
                    if (attrs[attr] or "").strip(_ASCII_SPACE).startswith("#"):
                        return ()  # local fragments belong to references.observe
                    return (attr,)
        return ()
    if node.tag == "link":
        if _ASSET_LINK_RELS.intersection((attrs.get("rel") or "").lower().split()):
            return ("href",)
        return ()
    if node.tag == "input":
        return ("src",) if (attrs.get("type") or "").lower() == "image" else ()
    if node.tag == "iframe" and "srcdoc" in attrs:
        return ()  # inline content, not an observed external source
    return _ASSET_ATTRIBUTES.get(node.tag, ())


def _assets_observe(html: str, url: str, *, declared_urls=None, max_records: int = 5000) -> dict:
    """Compare explicit saved asset references against an optional declared URL set.

    An absent declaration is not evidence of a missing file or HTTP failure.
    No fetch, filesystem probing, CSS/JS parsing, responsive source selection,
    browser resource-loading or execution claims. Manifest URLs are caller evidence.
    """
    source_sha256 = hashlib.sha256(_resource_input(html, max_records)).hexdigest()
    page_url, declared = _asset_inventory(url, declared_urls)
    return _assets_from_scope(_static_reference_scope(html), page_url, declared, source_sha256, max_records)


def _asset_inventory(url, declared_urls):
    page_url = _asset_url(url)
    declared = None
    if declared_urls is not None:
        if not isinstance(declared_urls, (list, tuple)) or len(declared_urls) > 100_000:
            raise ValueError("declared_urls must be a list or tuple of at most 100000 URLs")
        declared = set()
        for value in declared_urls:
            item = _asset_url(value)
            if item in declared:
                raise ValueError("duplicate declared URL")
            declared.add(item)
    return page_url, declared


def _assets_from_scope(scope, page_url, declared, source_sha256, max_records):
    from urllib.parse import urlsplit

    origin = urlsplit(page_url)[:2]
    nodes, svg_nodes, xml_base_nodes, document_base, skipped = scope
    counts = Counter()
    bounded = _BoundedObservationRecords(max_records)
    records = bounded.records
    # Only inventory URLs can contribute to the unreferenced count. Keep
    # references to those existing strings, not newly resolved URL strings.
    unreferenced = declared.copy() if declared is not None else None
    for index, node in nodes:
        for attr in _asset_attributes(node, node in svg_nodes):
            if attr not in node.attributes:
                continue
            raw = node.attributes[attr] or ""
            value = raw.strip(_ASCII_SPACE)
            absolute = None
            if not value:
                status = "empty_reference"
            elif attr == "srcset" or len(value) > _ASSET_URL_LIMIT:
                status = "unsupported_reference"
            else:
                try:
                    parts = urlsplit(value)
                    if (document_base or node in xml_base_nodes) and not parts.scheme:
                        status = "unverified_base"
                    else:
                        absolute = _asset_url(value, page_url)
                        if declared is None:
                            status = "unverified_inventory"
                        elif absolute in declared:
                            unreferenced.discard(absolute)
                            status = "declared"
                        elif urlsplit(absolute)[:2] != origin:
                            status = "external_unverified"
                        else:
                            status = "not_declared"
                except ValueError:
                    status = "unsupported_reference"
            counts[status] += 1
            bounded.add({"node": index, "tag": node.tag, "attribute": attr,
                         "raw": raw[:_ASSET_URL_LIMIT], "raw_truncated": len(raw) > _ASSET_URL_LIMIT,
                         "url": absolute, "status": status})

    total = sum(counts.values())
    return {"schema": "blueprobe-dom-assets/1", "scope": "explicit-static-asset-attributes",
            "url": page_url, "source_sha256": source_sha256,
            "status": "truncated" if total > len(records) else "observed" if total else "empty",
            "complete": total == len(records), "omitted_records": total - len(records),
            "skipped_descendants": skipped, "references": total,
            "inventory_supplied": declared is not None,
            "declared_count": len(declared) if declared is not None else None,
            "unreferenced_declared_count": len(unreferenced) if unreferenced is not None else None,
            "counts": dict(counts), "records": records}


def _assets_observe_capture(capture: dict, **kwargs) -> dict:
    if not isinstance(capture, dict):
        raise ValueError("expected a saved DOM capture object")
    return _assets_observe(_capture_html(capture), capture.get("url"), **kwargs)


def observe_resources(capture: dict | str, url: str | None = None, *, declared_urls=None, max_records: int = 5000) -> dict:
    """Observe ID references and asset URLs using one static light-tree scope.

    Accept a saved capture, or generated HTML with its explicit document URL.
    A capture's URL cannot be overridden. Reports keep their independent record
    budgets, counts and existing contracts; raw HTML is not acquisition evidence.
    The captured browser HTML digest is checked before reuse. No runtime resource
    loading, target visibility or inventory completeness is inferred.
    """
    if isinstance(capture, str):
        html = capture
        source_sha256 = hashlib.sha256(_resource_input(html, max_records)).hexdigest()
    else:
        html = _capture_html(capture)
        if url is not None:
            raise ValueError("explicit URL is not allowed for a saved capture")
        url = capture.get("url")
        data = _resource_input(html, max_records)
        source_sha256 = (capture["html_sha256"] if capture["schema"] == "btk-browser-dom/1"
                         else hashlib.sha256(data).hexdigest())
        del data
    page_url, declared = _asset_inventory(url, declared_urls)
    scope = _static_reference_scope(html)
    return {
        "references": _references_from_scope(scope, url, source_sha256, max_records),
        "assets": _assets_from_scope(scope, page_url, declared, source_sha256, max_records),
    }


def _assets_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py assets",
                                 description="Compare explicit saved asset URLs against a declared inventory")
    ap.add_argument("path", type=Path)
    ap.add_argument("--url", help="Absolute HTTP(S) document URL; required for saved HTML/SVG, optional if a capture JSON already has a URL")
    ap.add_argument("--manifest", type=Path, help="📥 JSON or TOON array of declared absolute asset URLs")
    ap.add_argument("--format", choices=_FORMATS, default="text")
    ap.add_argument("--against", type=Path, help="earlier saved HTML: report hygiene counter deltas instead")
    ap.add_argument("--max-records", type=int, default=5000)
    ap.add_argument("--strict", action="store_true", help="Require complete, nonempty and declared asset observations")
    args = ap.parse_args(argv)

    def observe(html, url):
        declared = None
        if args.manifest is not None:
            with args.manifest.open("rb") as stream:
                data = stream.read(_REFERENCE_HTML_LIMIT + 1)
            if len(data) > _REFERENCE_HTML_LIMIT:
                raise ValueError("asset inventory exceeds byte limit")
            declared = _read_data(data)
            if not isinstance(declared, list):
                raise ValueError("asset inventory must be a JSON or TOON array")
        return _assets_observe(html, url, declared_urls=declared, max_records=args.max_records)

    def show_text(report):
        print(f"{report['status']}: references={report['references']} "
              f"inventory={report['declared_count']} omitted={report['omitted_records']}")
        for status, count in sorted(report["counts"].items()):
            print(f"  {status}: {count}")
        for row in report["records"]:
            if row["status"] != "declared":
                print(f"  [{row['status']}] node {row['node']} {row['tag']} "
                      f"{row['attribute']} {ascii(row['raw'])}")
    report = _saved_dom_report("assets", args, observe, show_text, ensure_ascii=True)
    if report is None:
        return 2
    failed = (not report["complete"] or not report["references"] or not report["inventory_supplied"]
              or any(status != "declared" for status in report["counts"]))
    return int(bool(args.strict and failed))


# ──── saved DOM marks seen in a browser inspector ────

_MARK_HOOKS = ("jsname", "jscontroller", "jsaction")
_MARK_PATH_NUM = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def _mark_text(node: _Element) -> str:
    parts = []
    stack = list(reversed(node.children))
    while stack:
        child = stack.pop()
        if isinstance(child, _TextNode):
            parts.append(child.data)
        elif isinstance(child, _Element) and child.tag not in ("script", "style", "template", "noscript"):
            stack.extend(reversed(child.children))
    return _content_text(parts)


def _mark_hooks(node: _Element) -> dict:
    return {name: node.attributes[name] for name in _MARK_HOOKS if name in node.attributes}


def _diamond_like(path: str) -> bool:
    """Observe a path whose points reach the four side midpoints of its box. Not an identity claim."""
    nums = [float(value) for value in _MARK_PATH_NUM.findall(path)]
    if len(nums) < 8 or len(nums) % 2:
        return False
    points = list(zip(nums[0::2], nums[1::2]))
    xs, ys = [point[0] for point in points], [point[1] for point in points]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    width, height = maxx - minx, maxy - miny
    if width <= 0 or height <= 0:
        return False
    cx, cy, tol = (minx + maxx) / 2, (miny + maxy) / 2, 0.28 * min(width, height)
    return (any(abs(x - cx) <= tol and abs(y - miny) <= tol for x, y in points)
            and any(abs(x - cx) <= tol and abs(y - maxy) <= tol for x, y in points)
            and any(abs(y - cy) <= tol and abs(x - minx) <= tol for x, y in points)
            and any(abs(y - cy) <= tol and abs(x - maxx) <= tol for x, y in points))


def _mark_neighbor(node: _Element | None) -> dict | None:
    if node is None:
        return None
    return {"tag": node.tag, "text": _mark_text(node), "hooks": _mark_hooks(node)}


def _marks_observe(html: str, *, url: str | None = None, max_records: int = 1000) -> dict:
    """Record inspector-visible DOM marks from saved HTML. No browser and no interpretation of the page."""
    source_sha256 = hashlib.sha256(_resource_input(html, max_records)).hexdigest()
    if url is not None and (not isinstance(url, str) or len(url) > _ASSET_URL_LIMIT):
        raise ValueError("url must be a string of at most 8192 characters or None")
    tree = HtmlTree(html)
    nodes = list(_walk_elements(tree.root))
    indexes = {node: index for index, node in enumerate(nodes)}
    counts = Counter()
    bounded = _BoundedObservationRecords(max_records)

    def emit(kind, node, **fields):
        counts[kind] += 1
        bounded.add({"kind": kind, "node": indexes[node], "tag": node.tag, "path": _path(node, 8), **fields})

    for node in nodes:
        hooks = _mark_hooks(node)
        if hooks:
            emit("hook", node, hooks=hooks)
        if node.tag == "strong":
            section = node.parent
            while section is not None and section.tag != "section":
                section = section.parent
            emit("strong", node, text=_mark_text(node), class_name=node.attributes.get("class") or "",
                 in_section=section is not None and section.tag == "section")
        if node.tag == "svg":
            section = node.parent
            while section is not None and section.tag != "section":
                section = section.parent
            if section is not None and section.tag == "section":
                paths = [child.attributes.get("d") or "" for child in _walk_elements(node) if child.tag == "path"]
                emit("section_svg", node, width=node.attributes.get("width"), height=node.attributes.get("height"),
                     view_box=node.attributes.get("viewbox"), role=node.attributes.get("role"),
                     paths=paths, diamond_like=any(_diamond_like(path) for path in paths))
        aioc = {name: value for name, value in node.attributes.items() if name == "data-aioc" or name.startswith("data-aioc-")}
        if aioc:
            siblings = [child for child in node.parent.children if isinstance(child, _Element)] if node.parent else []
            at = siblings.index(node) if node in siblings else -1
            parent = None if node.parent is None or node.parent.tag == "#document" else {
                "tag": node.parent.tag, "hooks": _mark_hooks(node.parent),
                "data": {name: value for name, value in node.parent.attributes.items() if name.startswith("data-")}}
            emit("aioc", node, attributes=aioc, text=_mark_text(node), hooks=hooks, parent=parent,
                 previous=_mark_neighbor(siblings[at - 1] if at > 0 else None),
                 next=_mark_neighbor(siblings[at + 1] if 0 <= at < len(siblings) - 1 else None))

    records = bounded.records
    omitted = sum(counts.values()) - len(records)
    return {"schema": "blueprobe-marks/1", "url": url, "source_sha256": source_sha256,
            "status": "truncated" if omitted else "observed" if records else "empty",
            "complete": bool(records) and not omitted, "omitted_records": omitted,
            "counts": dict(counts), "records": records}


def _marks_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py marks",
                                 description="Record jsname, jscontroller, jsaction, section svg, strong and data-aioc DOM from saved HTML")
    ap.add_argument("path", type=Path, help="HTML or btk-browser-dom/1 / html-snapshot/1 JSON")
    ap.add_argument("--url", help="Source URL; must agree with a saved capture URL")
    ap.add_argument("--max-records", type=int, default=1000)
    ap.add_argument("--format", choices=_FORMATS, default="text")
    args = ap.parse_args(argv)

    def show_text(report):
        print(f"{report['status']}: records={len(report['records'])} omitted={report['omitted_records']}")
        for row in report["records"]:
            detail = row.get("text") or row.get("hooks") or row.get("attributes") or row.get("role") or ""
            print(f"[{row['kind']}] {row['path']} {detail}")
    report = _saved_dom_report("marks", args, lambda html, url: _marks_observe(
        html, url=url, max_records=args.max_records), show_text, ensure_ascii=False)
    return 2 if report is None else 0


# ──── readable saved content ────

_CONTENT_INERT = frozenset(("script", "style", "template", "noscript"))
_CONTENT_UI = frozenset(("nav", "aside", "footer", "form", "button", "select", "textarea", "menu", "dialog"))
_CONTENT_UI_ROLES = frozenset(("navigation", "complementary", "contentinfo", "banner", "button",
                               "menu", "menubar", "toolbar", "dialog", "search"))
_CONTENT_BLOCKS = frozenset(("address", "article", "aside", "blockquote", "dd", "dialog", "div", "dl", "dt", "fieldset",
                            "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr",
                            "li", "main", "menu", "nav", "ol", "p", "pre", "section", "table", "tbody", "td", "th",
                            "thead", "tr", "ul"))
_CONTENT_MEDIA = frozenset(("img", "audio", "video", "track", "source", "iframe", "object", "embed"))
_CONTENT_NONBODY = frozenset(("head", "meta", "title", "link"))


def _content_text(parts, preserve=False):
    value = "".join(parts)
    if not value.strip():
        return ""
    if preserve:
        return value
    return re.sub(r"[ \t\r\n\f]+", " ", value).strip(_ASCII_SPACE)


def _content_observe(html: str, *, url: str | None = None, selector: str | None = None,
                     max_records: int = 1000) -> dict:
    """Read static content once, with source positions and separate evidence kinds.

    ``complete`` covers nonempty selected body text and retention of all static
    records, not fetched-page identity, rendered visibility or media contents.
    The caller owns acquisition, transcript/OCR observations and interpretation.
    """
    source_sha256 = hashlib.sha256(_resource_input(html, max_records)).hexdigest()
    if url is not None and (not isinstance(url, str) or len(url) > _ASSET_URL_LIMIT):
        raise ValueError("url must be a string of at most 8192 characters or None")
    if selector is not None and (not isinstance(selector, str) or len(selector) > 4096):
        raise ValueError("selector must be a string of at most 4096 characters or None")
    tree = HtmlTree(html)
    nodes = list(_walk_elements(tree.root))
    indexes = {node: index for index, node in enumerate(nodes)}
    indexes[tree.root] = -1
    excluded, media_descendants = set(), set()
    for node in nodes:
        attrs = node.attributes
        if (node.parent in excluded or node.tag in _CONTENT_INERT or _is_hidden_element(node)
                or (attrs.get("aria-hidden") or "").strip().lower() == "true"
                or (selector is None and (node.tag in _CONTENT_UI
                    or _CONTENT_UI_ROLES.intersection((attrs.get("role") or "").lower().split())))):
            excluded.add(node)
        if node.parent in media_descendants or node.parent.tag in _CONTENT_MEDIA:
            media_descendants.add(node)

    eligible = [node for node in nodes if node not in excluded and node not in media_descendants]
    if selector is not None:
        candidates = set(tree.css(selector)) - excluded - media_descendants
        strategy = "selector"
    else:
        candidates = {node for node in eligible if node.tag == "article"}
        strategy = "article"
        if not candidates:
            candidates = {node for node in eligible if node.tag == "main"
                          or "main" in (node.attributes.get("role") or "").lower().split()}
            strategy = "main"
        if not candidates:
            candidates = {node for node in eligible if node.tag == "body"}
            strategy = "body"
        if not candidates:
            candidates = {tree.root}
            strategy = "document"
    scopes, covered = [], set()
    for node in [tree.root, *nodes]:
        if node.parent in covered:
            covered.add(node)
        elif node in candidates:
            scopes.append(node)
            covered.add(node)

    counts = Counter()
    bounded = _BoundedObservationRecords(max_records)

    def emit(node, scope, kind, text, **fields):
        counts[kind] += 1
        bounded.add({"kind": kind, "text": text, "node": indexes[node], "tag": node.tag,
                     "scope": indexes[scope] if scope is not None else None, **fields})

    # Page metadata is declared context, never a substitute for body text.
    for node in eligible:
        attrs = node.attributes
        field = None
        if node.tag == "title" and node.parent.tag in ("head", "#document", "html"):
            title_parts, pending = [], list(reversed(node.children))
            while pending:
                child = pending.pop()
                if isinstance(child, _TextNode):
                    title_parts.append(child.data)
                elif child not in excluded:
                    pending.extend(reversed(child.children))
            field, value = "title", _content_text(title_parts)
        elif node.tag == "meta":
            name = (attrs.get("property") or attrs.get("name") or "").lower()
            if name == "description" or name.startswith("og:") or name in ("twitter:title", "twitter:description"):
                field, value = name, _content_text([attrs.get("content") or ""])
        if field is not None:
            emit(node, None, "metadata", value, field=field, status="declared")

    empty_scopes = 0
    for scope in scopes:
        text_before = counts["text"]
        parts, owners = [], []

        def flush():
            if parts:
                value = _content_text(parts, owners[-1][1])
                if value:
                    emit(owners[-1][0], scope, "text", value)
                parts.clear()

        stack = [(scope, False)]
        while stack:
            node, leaving = stack.pop()
            if isinstance(node, _TextNode):
                parts.append(node.data)
                continue
            block = node is scope or node.tag in _CONTENT_BLOCKS
            if leaving:
                if block:
                    flush()
                    owners.pop()
                continue
            if node in excluded or node.tag in _CONTENT_NONBODY:
                if block and owners:
                    flush()
                continue
            if node.tag == "br":
                flush()
                continue
            if node.tag in _CONTENT_MEDIA:
                flush()
                attrs = node.attributes
                fields = {name: attrs[name] for name in ("src", "srcset", "data", "poster", "kind", "srclang", "label")
                          if name in attrs}
                # Avoid colliding the track's HTML kind with the record kind.
                if "kind" in fields:
                    fields["media_kind"] = fields.pop("kind")
                emit(node, scope, "media", "", status="declared", **fields)
                if node.tag == "img" and attrs.get("alt"):
                    value = _content_text([attrs["alt"]])
                    if value:
                        emit(node, scope, "image_alt", value, status="attribute_text")
                if node.tag in ("audio", "video"):
                    stack.extend((child, False) for child in reversed(node.children)
                                 if isinstance(child, _Element) and child.tag in ("source", "track"))
                continue
            if block:
                if owners:
                    flush()
                owners.append((node, node.tag == "pre" or bool(owners and owners[-1][1])))
            stack.append((node, True))
            stack.extend((child, False) for child in reversed(node.children))
        empty_scopes += counts["text"] == text_before

    records = bounded.records
    omitted = sum(counts.values()) - len(records)
    body_observed = any(row["kind"] == "text" for row in records)
    status = ("selector_missing" if selector is not None and not scopes else
              "truncated" if omitted else "observed" if body_observed and not empty_scopes else "partial" if records else "empty")
    return {"schema": "blueprobe-content/1", "url": url, "source_sha256": source_sha256,
            "selector": selector, "scope_strategy": strategy, "scope_count": len(scopes),
            "status": status, "complete": body_observed and not omitted and not empty_scopes,
            "empty_scopes": empty_scopes,
            "omitted_records": omitted, "excluded_elements": len(excluded),
            "counts": dict(counts), "records": records}


def _content_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py content", description="Read saved HTML content without fetching or executing it")
    ap.add_argument("path", type=Path, help="HTML or btk-browser-dom/1 / html-snapshot/1 JSON")
    ap.add_argument("--url", help="Source URL; must agree with a saved capture URL")
    ap.add_argument("--selector", help="HtmlTree CSS subset; explicit scopes also allow UI text")
    ap.add_argument("--max-records", type=int, default=1000)
    ap.add_argument("--format", choices=_FORMATS, default="text")
    ap.add_argument("--strict", action="store_true", help="Require nonempty selected body text and no omitted records")
    args = ap.parse_args(argv)

    def show_text(report):
        print(f"{report['status']}: scopes={report['scope_count']} records={len(report['records'])} "
              f"omitted={report['omitted_records']}")
        for row in report["records"]:
            print(f"[{row['kind']}] scope={row['scope']} node={row['node']} {row['text']}")
    report = _saved_dom_report("content", args, lambda html, url: _content_observe(
        html, url=url, selector=args.selector, max_records=args.max_records), show_text, ensure_ascii=False)
    if report is None:
        return 2
    return int(bool(args.strict and not report["complete"]))


_NON_ENGLISH_RE = re.compile(
    r"[\u3000-\u303f\u3040-\u309f\u30a0-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff01-\uff60\uffe0-\uffef]+"
)
_LOCALE_SKIP_TAGS = frozenset({"script", "style", "noscript", "template", "code", "pre"})
_LOCALE_ATTRS = ("aria-label", "title", "placeholder", "alt")


def _is_hidden_element(node: _Element) -> bool:
    if "hidden" in node.attributes:
        return True
    style = (node.attributes.get("style") or "").lower().replace(" ", "")
    return "display:none" in style or "visibility:hidden" in style


def _matches_lang(lang_attr: str | None, target_lang: str) -> bool:
    if not lang_attr:
        return True
    norm = lang_attr.strip().lower().split("-", 1)[0]
    target = target_lang.strip().lower().split("-", 1)[0]
    return norm == target


def filter_locale_items(
    items: list[dict[str, Any]],
    *,
    allow_patterns: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Classify observed text/attributes for Japanese/CJK/fullwidth residue.

    An empty list denotes an observed empty scope, not a missing observation.
    The caller owns scope/visibility completeness. Document-language mismatch
    records are never exempted by textual allow patterns.
    """
    if not isinstance(items, list):
        raise ValueError("locale items must be an observed list")
    compiled = [re.compile(p) for p in allow_patterns]
    findings: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("locale item must be an object")
        kind, tag, attr, text = (item.get(key) for key in ("kind", "tag", "attr", "text"))
        if not isinstance(tag, str) or not tag or not isinstance(text, str):
            raise ValueError("locale item requires tag and text")
        if kind == "document_lang":
            expected = item.get("expected")
            if tag != "html" or attr != "lang" or not isinstance(expected, str) or not expected.strip():
                raise ValueError("invalid document language observation")
            if not text.strip() or not _matches_lang(text, expected):
                findings.append({"kind": kind, "tag": tag, "attr": attr, "text": text.strip(),
                                 "matches": [], "expected": expected})
            continue
        if not ((kind == "text" and attr is None) or (kind == "attr" and attr in _LOCALE_ATTRS)):
            raise ValueError("invalid locale item kind or attribute")
        text = text.strip()
        matches = _NON_ENGLISH_RE.findall(text)
        if matches and not any(rx.search(text) for rx in compiled):
            findings.append({"kind": kind, "tag": tag, "attr": attr, "text": text, "matches": matches})
    return findings


def find_non_english(
    html: str,
    *,
    target_lang: str = "en",
    allow_lang_subtrees: bool = True,
    allow_patterns: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Check an explicit document language, then scan Japanese/CJK/fullwidth residue."""
    if not isinstance(html, str):
        raise ValueError("html must be a string")
    if not isinstance(target_lang, str) or not target_lang.strip():
        raise ValueError("target_lang must be a nonblank string")
    tree = HtmlTree(html)
    items: list[dict[str, Any]] = []

    document = next((child for child in tree.root.children
                     if isinstance(child, _Element) and child.tag == "html"), None)
    if document is not None:
        declared = document.attributes.get("lang", "").strip()
        if not declared or not _matches_lang(declared, target_lang):
            return filter_locale_items(
                [{"kind": "document_lang", "tag": "html", "attr": "lang",
                  "text": declared, "expected": target_lang}],
                allow_patterns=allow_patterns,
            )

    def walk(node: _Element, target_confirmed: bool) -> None:
        if node.tag in _LOCALE_SKIP_TAGS or _is_hidden_element(node):
            return
        node_lang = node.attributes.get("lang")
        if node_lang and node_lang.strip():
            is_target = _matches_lang(node_lang, target_lang)
            if allow_lang_subtrees and target_confirmed and not is_target:
                return
            target_confirmed = is_target
        for attr in _LOCALE_ATTRS:
            val = node.attributes.get(attr)
            if val:
                items.append({"kind": "attr", "tag": node.tag, "attr": attr, "text": val})
        for child in node.children:
            if isinstance(child, _TextNode):
                text = child.data.strip()
                if text:
                    items.append({"kind": "text", "tag": node.tag, "attr": None, "text": text})
            elif isinstance(child, _Element):
                walk(child, target_confirmed)

    walk(tree.root, document is not None)
    return filter_locale_items(items, allow_patterns=allow_patterns)


def _locale_observe(
    html: str,
    *,
    target_lang: str = "en",
    allow_lang_subtrees: bool = True,
    allow_patterns: tuple[str, ...] = (),
) -> dict[str, Any]:
    findings = find_non_english(
        html,
        target_lang=target_lang,
        allow_lang_subtrees=allow_lang_subtrees,
        allow_patterns=allow_patterns,
    )
    return {
        "status": "clean" if not findings else "found",
        "target_lang": target_lang,
        "count": len(findings),
        "findings": findings,
    }


def _locale_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py locale",
                                 description="Check document language against --lang and find Japanese/CJK/fullwidth text or attributes in static HTML")
    ap.add_argument("path", help="HTML file path (or - for stdin)")
    ap.add_argument("--lang", default="en", help="Expected document language (default: en)")
    ap.add_argument("--allow", action="append", default=[], help="Regex pattern to allow")
    ap.add_argument("--format", choices=_FORMATS, default="text", help="📤 output format (default: text)")
    ap.add_argument("--json", action="store_const", const="json", dest="format", help="short for --format json")
    ap.add_argument("--strict", action="store_true", help="Exit 1 for a document language mismatch or text findings")
    args = ap.parse_args(argv)
    html = sys.stdin.read() if args.path == "-" else Path(args.path).read_text(encoding="utf-8")
    report = _locale_observe(html, target_lang=args.lang, allow_patterns=tuple(args.allow))
    if args.format != "text":
        _print_report(report, args.format, ensure_ascii=False, indent=2)
    else:
        print(f"{report['status']}: target_lang={report['target_lang']} count={report['count']}")
        for item in report["findings"]:
            where = f"{item['tag']}[{item['attr']}]" if item["attr"] else item["tag"]
            print(f"  [{item['kind']}] {where}: {item['text']}")
    return int(bool(args.strict and report["count"] > 0))


def _scripts_observe(html: str, *, max_records: int = 5000) -> dict:
    """Record script elements in saved HTML. Counts and bytes only; no verdict.

    Each script keeps its source order, ``src`` when the attribute is present,
    inline UTF-8 bytes when it is not, and whether ``defer``, ``async`` or
    ``nomodule`` is present. A repeated non-empty ``src`` is listed with the
    extra copies. Missing input stays an error. This does not fetch, execute,
    or decide that a script is unused.
    """
    bounded = _saved_records(html, max_records)
    tree = HtmlTree(html)
    src_nodes: dict[str, list[int]] = {}
    scripts = inline = external = inline_bytes = 0
    for node_index, node in enumerate(_walk_elements(tree.root)):
        if node.tag != "script":
            continue
        scripts += 1
        attrs = node.attributes
        has_src = "src" in attrs
        src = attrs.get("src") if has_src else None
        text = "" if has_src else node.text()
        nbytes = len(text.encode("utf-8"))
        if has_src:
            external += 1
            if isinstance(src, str) and src:
                src_nodes.setdefault(src, []).append(scripts - 1)
        else:
            inline += 1
            inline_bytes += nbytes
        bounded.add({
            "index": scripts - 1,
            "node": node_index,
            "src": src,
            "inline": not has_src,
            "inline_bytes": nbytes,
            "type": attrs.get("type"),
            "defer": "defer" in attrs,
            "async": "async" in attrs,
            "nomodule": "nomodule" in attrs,
        })
    duplicates = [{"src": src, "count": len(indexes), "extra": len(indexes) - 1, "indexes": indexes}
                  for src, indexes in src_nodes.items() if len(indexes) > 1]
    duplicates.sort(key=lambda row: row["src"])
    extra = sum(row["extra"] for row in duplicates)
    omitted = scripts - len(bounded.records)
    return {
        "schema": "blueprobe-dom-scripts/1",
        "scope": "static-script-elements",
        "source_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
        "status": "truncated" if omitted else "observed" if scripts else "empty",
        "complete": omitted == 0,
        "omitted_records": omitted,
        "scripts": scripts,
        "inline": inline,
        "external": external,
        "inline_bytes": inline_bytes,
        "duplicate_src_groups": len(duplicates),
        "duplicate_src_extra": extra,
        "duplicates": duplicates,
        "records": bounded.records,
    }


def _scripts_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py scripts",
                                 description="Observe script elements in saved HTML offline")
    ap.add_argument("path", type=Path, help="HTML or btk-browser-dom/1 / html-snapshot/1 JSON")
    ap.add_argument("--format", choices=_FORMATS, default="text")
    ap.add_argument("--against", type=Path, help="earlier saved HTML: report hygiene counter deltas instead")
    ap.add_argument("--max-records", type=int, default=5000)
    args = ap.parse_args(argv)

    def show_text(report):
        print(f"{report['status']}: scripts={report['scripts']} inline={report['inline']} "
              f"external={report['external']} inline_bytes={report['inline_bytes']} "
              f"duplicate_src_extra={report['duplicate_src_extra']} omitted={report['omitted_records']}")
        for row in report["duplicates"]:
            print(f"  duplicate src {row['src']!r}: {row['count']}")
    report = _saved_dom_report("scripts", args, lambda html, _url: _scripts_observe(
        html, max_records=args.max_records), show_text, ensure_ascii=True)
    return 2 if report is None else 0


# --- hygiene: CSS / HTML / inline-script facts for audit-time regressions (#737). Facts only; no verdict. ---
# Match real comments without consuming comment-like text inside quoted literals.
_CSS_COMMENT = re.compile(r"""(?P<comment>/\*.*?\*/)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\\.""", re.DOTALL)
_CSS_IMPORTANT = re.compile(r"!\s*important\b", re.IGNORECASE)
_CSS_BLOCK_AT = ("@media", "@supports", "@container", "@layer", "@scope", "@document", "@starting-style")


def _css_rules(css: str):
    """Yield (kind, prelude, body, context) for one stylesheet. ``context`` is the enclosing at-rule chain.

    A small brace walker over comment-stripped text; strings are honoured so ``content:"{"`` does not
    open a block. Declarations-only blocks are style rules; ``@keyframes``/``@font-face`` etc. keep their body
    whole. Unbalanced input ends at the last complete rule and is reported by the caller as ``unbalanced``.
    """
    # Keep the offsets into the original source for exact keyframe body identity.
    text = _CSS_COMMENT.sub(lambda match: " " * len(match[0]) if match["comment"] else match[0], css)
    stack: list[str] = []
    start = i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in "\"'":
            end = i + 1
            while end < n and text[end] != ch:
                end += 2 if text[end] == "\\" else 1
            i = end + 1
            continue
        if ch == ";" and text[start:i].lstrip().startswith("@"):
            statement = " ".join(text[start:i].split())
            if statement.lower().startswith("@layer"):
                yield "layer-statement", statement, "", tuple(stack)
            start = i + 1
        elif ch == "{":
            prelude = " ".join(_CSS_COMMENT.sub(
                lambda match: "" if match["comment"] else match[0], css[start:i]).split())
            low = prelude.lower()
            if low.startswith(_CSS_BLOCK_AT) or (low.startswith("@") and not low.startswith(("@keyframes", "@-webkit-keyframes", "@font-face", "@page", "@property", "@counter-style", "@font-feature-values"))):
                stack.append(prelude)
                start = i + 1
            else:
                depth, j = 1, i + 1
                while j < n and depth:
                    c = text[j]
                    if c in "\"'":
                        k = j + 1
                        while k < n and text[k] != c:
                            k += 2 if text[k] == "\\" else 1
                        j = k + 1
                        continue
                    depth += (c == "{") - (c == "}")
                    j += 1
                if depth:
                    yield "unbalanced", prelude, text[i + 1:], tuple(stack)
                    return
                kind = "keyframes" if "keyframes" in low.split(" ", 1)[0] else "at-rule" if low.startswith("@") else "style"
                body = css[i + 1:j - 1] if kind == "keyframes" else text[i + 1:j - 1]
                yield kind, prelude, body, tuple(stack)
                i = start = j
                continue
        elif ch == "}":
            if stack:
                stack.pop()
            else:
                yield "unbalanced", "}", "", ()
            start = i + 1
        i += 1
    if stack or text[start:].strip():
        yield "unbalanced", " ".join(text[start:].split())[:120], "", tuple(stack)


def _selector_list(prelude: str) -> list[str]:
    """Split a selector list at top-level commas (``:is(a, b)`` stays one selector)."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(prelude):
        depth += (ch in "([") - (ch in ")]")
        if ch == "," and depth == 0:
            parts.append(prelude[start:i].strip())
            start = i + 1
    parts.append(prelude[start:].strip())
    return [part for part in parts if part]


def _css_layer(context) -> str | None:
    for prelude in reversed(context):
        if prelude.lower().startswith("@layer"):
            return prelude[6:].strip() or "<anonymous>"
    return None


def observe_css_hygiene(html_or_css: str, *, max_records: int = 5000) -> dict:
    """Record duplicate selectors, keyframes and layered/unlayered overlap in inline CSS. Facts only.

    Input starting with ``<`` is HTML: every ``<style>`` element (outside ``template``) is one sheet in
    source order; otherwise the text is one sheet. ``<link rel=stylesheet>`` is not fetched. For each
    sheet: characters, style rules and ``!important`` count. Across sheets: the same selector repeated
    under the same at-rule chain (``duplicate_selectors``), ``@keyframes`` repeated by name and identical
    exact source bodies under different names (content SHA-256, ``duplicate_keyframes``), and selectors present both
    unlayered and inside ``@layer`` (``layer_overlaps``; unlayered rules win the cascade). Nothing is
    judged an error. Comments are ignored for structural scanning; keyframe identity retains every
    source character, including comments and whitespace. Formatting-only differences are not grouped.
    """
    bounded = _saved_records(html_or_css, max_records, "HTML/CSS")
    is_html = html_or_css.lstrip().startswith("<")
    if is_html:
        tree = HtmlTree(html_or_css)
        sheets = [node.text() for node in _walk_elements(tree.root)
                  if node.tag == "style" and not any(a.tag == "template" for a in _ancestors(node))]
    else:
        sheets = [html_or_css]
    seen: dict[tuple, list[int]] = {}
    layered: dict[str, set] = {}
    unlayered: dict[str, list[int]] = {}
    frames_by_name: dict[str, list[dict]] = {}
    frames_by_hash: dict[str, list[dict]] = {}
    unbalanced = 0
    for index, css in enumerate(sheets):
        rules = important = 0
        for kind, prelude, body, context in _css_rules(css):
            if kind == "unbalanced":
                unbalanced += 1
                continue
            if kind == "keyframes":
                name = prelude.split(None, 1)[1] if " " in prelude else ""
                digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
                row = {"name": name, "sheet": index, "sha256": digest}
                frames_by_name.setdefault(name, []).append(row)
                frames_by_hash.setdefault(digest, []).append(row)
                continue
            if kind != "style":
                continue
            rules += 1
            important += len(_CSS_IMPORTANT.findall(body))
            layer = _css_layer(context)
            for selector in _selector_list(prelude):
                if not selector:
                    continue
                seen.setdefault((selector, context), []).append(index)
                if layer is None:
                    unlayered.setdefault(selector, []).append(index)
                else:
                    layered.setdefault(selector, set()).add(layer)
        bounded.add({"index": index, "chars": len(css), "rules": rules, "important": important})
    duplicates = [{"selector": sel, "context": list(ctx), "count": len(where), "sheets": where}
                  for (sel, ctx), where in seen.items() if len(where) > 1]
    duplicates.sort(key=lambda row: (row["selector"], row["context"]))
    frame_rows = [{"by": "name", "key": name, "count": len(rows), "sheets": [r["sheet"] for r in rows],
                   "distinct_bodies": len({r["sha256"] for r in rows})}
                  for name, rows in frames_by_name.items() if len(rows) > 1]
    frame_rows += [{"by": "content", "key": digest, "count": len(rows), "names": sorted({r["name"] for r in rows}),
                    "sheets": [r["sheet"] for r in rows]}
                   for digest, rows in frames_by_hash.items() if len({r["name"] for r in rows}) > 1]
    overlaps = [{"selector": sel, "unlayered_sheets": unlayered[sel], "layers": sorted(layered[sel])}
                for sel in sorted(set(unlayered) & set(layered))]
    omitted = len(sheets) - len(bounded.records)
    return {
        "schema": "blueprobe-css-hygiene/1",
        "scope": "inline-style-elements" if is_html else "stylesheet-text",
        "source_sha256": hashlib.sha256(html_or_css.encode("utf-8")).hexdigest(),
        "status": "truncated" if omitted else "observed" if sheets else "empty",
        "complete": omitted == 0 and not unbalanced,
        "omitted_records": omitted,
        "sheets": len(sheets),
        "unbalanced": unbalanced,
        "duplicate_selectors": duplicates,
        "duplicate_selector_extra": sum(row["count"] - 1 for row in duplicates),
        "duplicate_keyframes": frame_rows,
        "layer_overlaps": overlaps,
        "records": bounded.records,
    }


def _ancestors(node):
    parent = node.parent
    while parent is not None:
        yield parent
        parent = parent.parent


_TITLE_URL = re.compile(r"^(?:#\S*|[a-z][a-z0-9+.-]*:\S+|/\S*|\.\.?/\S*)$", re.IGNORECASE)
_HYGIENE_LANDMARKS = ("header", "nav", "main", "footer")
_HYGIENE_META_NAMES = ("description", "theme-color", "twitter:card")
# HTML event-handler content attributes (on*): inline handlers bypass addEventListener wiring.
_HYGIENE_EVENT_HANDLERS = frozenset((
    "onabort", "onauxclick", "onbeforeinput", "onbeforematch", "onbeforetoggle", "onblur", "oncancel",
    "oncanplay", "oncanplaythrough", "onchange", "onclick", "onclose", "oncontextlost", "oncontextmenu",
    "oncontextrestored", "oncopy", "oncuechange", "oncut", "ondblclick", "ondrag", "ondragend",
    "ondragenter", "ondragleave", "ondragover", "ondragstart", "ondrop", "ondurationchange", "onemptied",
    "onended", "onerror", "onfocus", "onformdata", "oninput", "oninvalid", "onkeydown", "onkeypress",
    "onkeyup", "onload", "onloadeddata", "onloadedmetadata", "onloadstart", "onmousedown", "onmouseenter",
    "onmouseleave", "onmousemove", "onmouseout", "onmouseover", "onmouseup", "onpaste", "onpause", "onplay",
    "onplaying", "onprogress", "onratechange", "onreset", "onresize", "onscroll", "onscrollend",
    "onsecuritypolicyviolation", "onseeked", "onseeking", "onselect", "onslotchange", "onstalled",
    "onsubmit", "onsuspend", "ontimeupdate", "ontoggle", "onvolumechange", "onwaiting", "onwheel",
    "onanimationcancel", "onanimationend", "onanimationiteration", "onanimationstart", "ongotpointercapture",
    "onlostpointercapture", "onpointercancel", "onpointerdown", "onpointerenter", "onpointerleave",
    "onpointermove", "onpointerout", "onpointerover", "onpointerup", "ontransitioncancel", "ontransitionend",
    "ontransitionrun", "ontransitionstart",
))
# Subresource-bearing attributes: an absolute http(s) or protocol-relative URL here is fetched
# by the page itself (unlike <a href> navigation), so a new external dependency shows up here.
_HYGIENE_SUBRESOURCE_ATTRS = {
    "script": ("src",), "link": ("href",), "img": ("src", "srcset"), "iframe": ("src",),
    "video": ("src", "poster"), "audio": ("src",), "source": ("src", "srcset"),
    "track": ("src",), "embed": ("src",), "object": ("data",), "input": ("src",),
}
_HYGIENE_EXTERNAL_URL = re.compile(r"^(?:(https?):)?//([^/?#\s]+)", re.IGNORECASE)
# Device-capture / speech APIs whose mere reference a workshop page must justify (camera, mic, screen).
_HYGIENE_DEVICE_APIS = ("getUserMedia", "getDisplayMedia", "mediaDevices", "MediaRecorder",
                        "SpeechRecognition", "webkitSpeechRecognition", "speechSynthesis")


def observe_html_hygiene(html: str, *, max_records: int = 5000) -> dict:
    """Record title, landmark, button, title-attribute, image and head-metadata facts. Facts only.

    ``title``: each ``<title>`` text with characters, whitespace-only and emoji-only (xprobe's UTS #51
    grammar via ``emoji_sequences``). ``landmarks``: element counts of header/nav/main/footer.
    ``buttons_without_type``: ``<button>`` elements with no ``type`` attribute (they submit inside a form).
    ``inline_event_handlers``: ``on*`` event-handler content attributes (template content skipped).
    ``inline_style_attributes``: non-empty ``style`` attributes (value not kept, only its length).
    ``style_elements`` / ``duplicate_style_elements``: ``<style>`` elements, and how many repeat
    an earlier element's exact non-empty text (stripped; hash and length only, CSS not kept), so a
    generated page that embeds the same stylesheet twice is visible in the HTML part alone.
    ``external_subresources`` / ``external_subresource_origins``: subresource attributes
    (script/link/img/iframe/media/embed/object/input) whose value is an absolute http(s) or
    protocol-relative URL, counted per origin (scheme and host only, path not kept); relative,
    ``data:`` and ``blob:`` values and ``<a href>`` navigation are not counted, and a
    ``rel=canonical`` link is metadata, not a fetch.
    ``autoplay_media`` / ``autoplay_media_by_tag``: ``<video>``/``<audio>`` elements carrying the
    boolean ``autoplay`` attribute (presence counts, any value), with ``muted``/``playsinline``
    presence in each record — a live-preview-shaped element must be visible statically, since
    camera/mic use is explicit-only and raw video is not displayed. Facts only, no verdict.
    ``url_titles``: ``title`` attributes whose whole value is a fragment or URL (``#``, ``#x``, ``https:…``,
    ``/x``). ``images``: counts of missing ``width``/``height``, ``loading=lazy``, ``decoding=async``,
    ``alt=""`` and missing ``alt``. ``head``: description, ``og:*``, ``twitter:card``, canonical and
    theme-color as name→count, values not kept. Template content is skipped.
    """
    bounded = _saved_records(html, max_records)
    tree = HtmlTree(html)
    titles, landmarks, head = [], Counter(), Counter()
    buttons = untyped = 0
    images = Counter()
    url_titles = 0
    inline_handlers = 0
    inline_styles = 0
    style_elements = 0
    duplicate_style_elements = 0
    seen_styles = set()
    external_subresources = Counter()
    autoplay_media = Counter()
    for node_index, node in enumerate(_walk_elements(tree.root)):
        if any(a.tag == "template" for a in _ancestors(node)):
            continue
        tag, attrs = node.tag, node.attributes
        if tag == "title" and not any(a.tag == "svg" for a in _ancestors(node)):
            text = node.text()
            titles.append({"chars": len(text.strip()), "whitespace_only": not text.strip(),
                           "emoji_only": _emoji_only(text.strip())})
        if tag in _HYGIENE_LANDMARKS:
            landmarks[tag] += 1
        if tag == "button":
            buttons += 1
            if "type" not in attrs:
                untyped += 1
                bounded.add({"kind": "button-without-type", "node": node_index})
        style_value = attrs.get("style")
        if isinstance(style_value, str) and style_value.strip():
            inline_styles += 1
            bounded.add({"kind": "inline-style", "node": node_index, "tag": tag,
                         "chars": len(style_value.strip())})
        if tag == "style":
            style_elements += 1
            text = node.text().strip()
            if text:
                digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
                if digest in seen_styles:
                    duplicate_style_elements += 1
                    bounded.add({"kind": "duplicate-style-element", "node": node_index,
                                 "sha256": digest, "chars": len(text)})
                seen_styles.add(digest)
        for name in sorted(attrs):
            if name.lower() in _HYGIENE_EVENT_HANDLERS:
                inline_handlers += 1
                bounded.add({"kind": "inline-event-handler", "node": node_index, "tag": tag,
                             "attribute": name.lower()})
        if not (tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split()):
            for attr in _HYGIENE_SUBRESOURCE_ATTRS.get(tag, ()):
                raw = attrs.get(attr)
                if not isinstance(raw, str):
                    continue
                candidates = [part.strip().split()[0] for part in raw.split(",") if part.strip()] \
                    if attr == "srcset" else [raw.strip()]
                for candidate in candidates:
                    match = _HYGIENE_EXTERNAL_URL.match(candidate)
                    if match:
                        origin = f"{match.group(1).lower()}://{match.group(2).lower()}" \
                            if match.group(1) else f"//{match.group(2).lower()}"
                        external_subresources[origin] += 1
                        bounded.add({"kind": "external-subresource", "node": node_index,
                                     "tag": tag, "attribute": attr, "origin": origin})
        if tag in ("video", "audio") and any(name.lower() == "autoplay" for name in attrs):
            autoplay_media[tag] += 1
            lowered = {name.lower() for name in attrs}
            bounded.add({"kind": "autoplay-media", "node": node_index, "tag": tag,
                         "muted": "muted" in lowered, "playsinline": "playsinline" in lowered})
        value = attrs.get("title")
        if isinstance(value, str) and _TITLE_URL.match(value.strip()):
            url_titles += 1
            bounded.add({"kind": "url-title", "node": node_index, "tag": tag, "title": value.strip()[:200]})
        if tag == "img":
            images["total"] += 1
            images["missing_width"] += "width" not in attrs
            images["missing_height"] += "height" not in attrs
            images["loading_lazy"] += (attrs.get("loading") or "").strip().lower() == "lazy"
            images["decoding_async"] += (attrs.get("decoding") or "").strip().lower() == "async"
            images["alt_empty"] += attrs.get("alt") == "" or ("alt" in attrs and attrs.get("alt") is None)
            images["alt_missing"] += "alt" not in attrs
        if tag == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").strip().lower()
            if key in _HYGIENE_META_NAMES or key.startswith("og:"):
                head[key] += 1
        if tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split():
            head["canonical"] += 1
    omitted = untyped + url_titles + inline_handlers + inline_styles \
        + duplicate_style_elements + sum(external_subresources.values()) \
        + sum(autoplay_media.values()) - len(bounded.records)
    return {
        "schema": "blueprobe-html-hygiene/1",
        "scope": "static-html",
        "source_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
        "status": "truncated" if omitted else "observed",
        "complete": omitted == 0,
        "omitted_records": omitted,
        "titles": titles,
        "landmarks": {tag: landmarks[tag] for tag in _HYGIENE_LANDMARKS},
        "buttons": buttons,
        "buttons_without_type": untyped,
        "inline_event_handlers": inline_handlers,
        "inline_style_attributes": inline_styles,
        "style_elements": style_elements,
        "duplicate_style_elements": duplicate_style_elements,
        "external_subresources": sum(external_subresources.values()),
        "external_subresource_origins": dict(sorted(external_subresources.items())),
        "autoplay_media": sum(autoplay_media.values()),
        "autoplay_media_by_tag": dict(sorted(autoplay_media.items())),
        "url_titles": url_titles,
        "images": {key: images[key] for key in ("total", "missing_width", "missing_height", "loading_lazy",
                                                 "decoding_async", "alt_empty", "alt_missing")},
        "head": dict(sorted(head.items())),
        "records": bounded.records,
    }


_JS_COMMENT = re.compile(r"/\*.*?\*/|(?<![:\\\"'])//[^\n]*", re.DOTALL)
_JS_HELPER = re.compile(
    r"(?m)^[ \t]*(?:export[ \t]+)?(?:(?:async[ \t]+)?function\*?[ \t]+([A-Za-z_$][\w$]*)[ \t]*\("
    r"|(?:const|let|var)[ \t]+([A-Za-z_$][\w$]*)[ \t]*=[ \t]*(?:async[ \t]+)?(?:function\b|\([^()]*\)[ \t]*=>|[A-Za-z_$][\w$]*[ \t]*=>))")
_JS_SET_PROPERTY = re.compile(r"\.setProperty\(\s*(['\"`])(--[^'\"`]+)\1\s*,")


def _call_argument(text: str, start: int) -> str:
    depth, i = 1, start
    while i < len(text) and depth:
        depth += (text[i] in "([{") - (text[i] in ")]}")
        i += 1
    return text[start:i - 1] if depth == 0 else text[start:]


# HTML's script type selection uses exact JavaScript MIME essence matches,
# not MIME parameter parsing. Keep this declaration classification shared.
_JS_MIME_TYPES = frozenset((
    "application/ecmascript", "application/javascript",
    "application/x-ecmascript", "application/x-javascript",
    "text/ecmascript", "text/javascript", "text/javascript1.0",
    "text/javascript1.1", "text/javascript1.2", "text/javascript1.3",
    "text/javascript1.4", "text/javascript1.5", "text/jscript",
    "text/livescript", "text/x-ecmascript", "text/x-javascript",
))


def _inline_script_kind(node: _Element) -> str | None:
    """Classify inline JavaScript source declarations, not execution."""
    attrs = node.attributes
    if node.tag != "script" or "src" in attrs:
        return None
    # Match the existing saved light-tree scope; keep source-order indexes
    # in callers that enumerate all inline script declarations.
    if any(ancestor.tag in _REFERENCE_INERT for ancestor in _ancestors(node)):
        return None
    if "type" in attrs:
        value = attrs["type"] or ""
        if value == "":
            return "classic"
        if value.isascii() and value.lower() == "module":
            return "module"
        value = value.strip(" \t\r\n\f")
    else:
        language = attrs.get("language") or ""
        if not language:
            return "classic"
        value = "text/" + language
    return "classic" if value.isascii() and value.lower() in _JS_MIME_TYPES else None


def observe_inline_scripts(html: str, *, max_records: int = 5000) -> dict:
    """Record helpers defined in more than one inline module script and unrounded custom-property writes.

    ``duplicate_helpers``: names declared at line start by ``function``, or ``const/let/var`` bound to a
    function or arrow, in two or more inline ``<script type="module">`` elements (source order indexes).
    Inert descendants are excluded using the static light-tree scope; indexes retain their original
    positions among inline script declarations, including skipped declarations.
    ``set_property``: each ``.setProperty('--name', value)`` call in live inline JavaScript, with
    ``rounded`` true when its value expression contains ``.toFixed(`` or ``Math.round(``. Regex reading of
    comment-stripped source, so string contents can match; the code is not executed or parsed as JS.
    ``device_access_references``: name→count of camera/microphone/screen/speech API identifiers
    (``getUserMedia`` and kin) in live inline JavaScript; a reference is not a call, and external
    scripts are out of scope.
    """
    bounded = _saved_records(html, max_records)
    tree = HtmlTree(html)
    helpers: dict[str, list[int]] = {}
    modules = writes = unrounded = 0
    device_refs = Counter()
    for index, node in enumerate(n for n in _walk_elements(tree.root) if n.tag == "script" and "src" not in n.attributes):
        kind = _inline_script_kind(node)
        if kind is None:
            continue
        source = _JS_COMMENT.sub("", node.text())
        if kind == "module":
            modules += 1
            for name in {a or b for a, b in _JS_HELPER.findall(source)}:
                helpers.setdefault(name, []).append(index)
        for match in _JS_SET_PROPERTY.finditer(source):
            value = " ".join(_call_argument(source, match.end()).split())
            rounded = ".toFixed(" in value or "Math.round(" in value
            writes += 1
            unrounded += not rounded
            bounded.add({"kind": "set-property", "script": index, "property": match.group(2),
                         "rounded": rounded, "value": value[:200]})
        for api in _HYGIENE_DEVICE_APIS:
            for _match in re.finditer(rf"\b{api}\b", source):
                device_refs[api] += 1
                bounded.add({"kind": "device-access-reference", "script": index, "api": api})
    duplicates = [{"name": name, "count": len(where), "scripts": where}
                  for name, where in sorted(helpers.items()) if len(where) > 1]
    omitted = writes + sum(device_refs.values()) - len(bounded.records)
    return {
        "schema": "blueprobe-inline-scripts/1",
        "scope": "static-inline-scripts",
        "source_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
        "status": "truncated" if omitted else "observed",
        "complete": omitted == 0,
        "omitted_records": omitted,
        "module_scripts": modules,
        "duplicate_helpers": duplicates,
        "set_property_calls": writes,
        "set_property_unrounded": unrounded,
        "device_access_references": {api: device_refs[api] for api in _HYGIENE_DEVICE_APIS if device_refs[api]},
        "records": bounded.records,
    }


_HYGIENE_COMPARE_KEYS = ("buttons_without_type", "inline_event_handlers", "inline_style_attributes",
                         "duplicate_style_elements", "external_subresources", "autoplay_media", "url_titles")


def compare_hygiene(before: str, after: str, *, max_records: int = 5000) -> dict:
    """Before/after delta of the hygiene counters, so a page diff cannot grow them unnoticed.

    Each counter reports ``before`` / ``after`` / ``delta``; ``increased`` lists the counter
    names whose delta is positive (device-access APIs and external origins appear as
    ``device:<api>`` / ``origin:<origin>``). Facts only: whether an increase is a violation
    (a dial hole's position style) or a defect (a duplicated stylesheet) is the caller's call.
    """
    def counters(html):
        report = observe_html_hygiene(html, max_records=max_records)
        flat = {key: report[key] for key in _HYGIENE_COMPARE_KEYS}
        flat.update({f"origin:{origin}": count
                     for origin, count in report["external_subresource_origins"].items()})
        flat.update({f"device:{api}": count for api, count in
                     observe_inline_scripts(html, max_records=max_records)["device_access_references"].items()})
        return report, flat
    before_report, before_counts = counters(before)
    after_report, after_counts = counters(after)
    names = list(_HYGIENE_COMPARE_KEYS) + sorted((set(before_counts) | set(after_counts))
                                                 - set(_HYGIENE_COMPARE_KEYS))
    deltas = {name: {"before": before_counts.get(name, 0), "after": after_counts.get(name, 0),
                     "delta": after_counts.get(name, 0) - before_counts.get(name, 0)} for name in names}
    return {"schema": "blueprobe-hygiene-compare/1", "scope": "static-html",
            "before_sha256": before_report["source_sha256"], "after_sha256": after_report["source_sha256"],
            "counters": deltas,
            "increased": [name for name in names if deltas[name]["delta"] > 0]}


def _hygiene_main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="blueprobe.py hygiene",
                                 description="🧼 CSS / HTML / inline-script hygiene facts in saved HTML, offline")
    ap.add_argument("path", type=Path, help="HTML, CSS or btk-browser-dom/1 / html-snapshot/1 JSON")
    ap.add_argument("--part", choices=("css", "html", "scripts"), action="append",
                    help="observe only this part (repeatable; default all three)")
    ap.add_argument("--against", type=Path, help="earlier saved HTML: report hygiene counter deltas instead")
    ap.add_argument("--max-records", type=int, default=5000)
    ap.add_argument("--format", choices=_FORMATS[1:], default="json", help="📤 output format (default: json)")
    args = ap.parse_args(argv)
    observers = {"css": observe_css_hygiene, "html": observe_html_hygiene, "scripts": observe_inline_scripts}
    try:
        text, _url = _read_saved_dom(args.path)
        if args.against:
            before, _before_url = _read_saved_dom(args.against)
            report = compare_hygiene(before, text, max_records=args.max_records)
        else:
            report = {part: observers[part](text, max_records=args.max_records) for part in args.part or observers}
    except (OSError, ValueError, RecursionError, UnicodeDecodeError) as error:
        print(f"hygiene: {error}", file=sys.stderr)
        return 2
    _print_report(report, args.format, ensure_ascii=False, indent=1)
    return 0


marks = SimpleNamespace(observe=_marks_observe, main=_marks_main)
content = SimpleNamespace(observe=_content_observe, main=_content_main)
assets = SimpleNamespace(observe=_assets_observe, observe_capture=_assets_observe_capture, main=_assets_main)
scripts = SimpleNamespace(observe=_scripts_observe, main=_scripts_main)
structure = SimpleNamespace(compare=_structure_compare, main=_structure_main)
references = SimpleNamespace(observe=_references_observe, observe_capture=_references_observe_capture, main=_references_main)
emoji = SimpleNamespace(observe=_emoji_observe, observe_snapshot=_emoji_observe_snapshot, summarize=_emoji_summarize, emoji_sequences=emoji_sequences, main=_emoji_main)
names = SimpleNamespace(observe=_names_observe, observe_capture=_names_observe_capture, summarize=_names_summarize, parse_aria_snapshot=parse_aria_snapshot, compare_aria_snapshot=compare_aria_snapshot, main=_names_main)
headings = SimpleNamespace(observe=_headings_observe, observe_capture=_headings_observe_capture, summarize=_headings_summarize, main=_headings_main)
locale = SimpleNamespace(observe=_locale_observe, find_non_english=find_non_english, filter_items=filter_locale_items, main=_locale_main)
web = SimpleNamespace(observe=_web_observe, source_inventory=source_inventory, main=_web_main)
hygiene = SimpleNamespace(observe_css=observe_css_hygiene, observe_html=observe_html_hygiene, observe_scripts=observe_inline_scripts, compare=compare_hygiene, main=_hygiene_main)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    tool = globals().get(argv[0]) if argv else None
    if isinstance(tool, SimpleNamespace):  # names / headings / references / structure / assets / scripts / content / emoji / locale / web / hygiene
        return tool.main(argv[1:])
    ap = argparse.ArgumentParser(description="\U0001f50e URL を取得して分類する、保存済み HTML を分類する、DOM パターンを一覧する、または QueRyu キャッシュをオフラインで再解析する",
                                 epilog="\U0001f9f0 tools: \U0001f3f7️ names · \U0001f9ed headings · references · structure · assets · scripts · content · marks · \U0001f600 emoji · \U0001f310 locale · web · \U0001f9fc hygiene "
                                        "（python blueprobe.py <tool> --help）")
    ap.add_argument("url", nargs="?", help="HTTP(S) URL to fetch and classify with curl")
    ap.add_argument("--source", help="取得元モジュール名（例: html_source、probelib.<name>）")
    patterns = ap.add_mutually_exclusive_group()
    patterns.add_argument("--pattern", help="html_source 専用の DOM パターンキー（一覧: --list-patterns）")
    ap.add_argument("--cache", type=Path, help="QueRyu のキャッシュディレクトリ。--source 再解析では読み取り、URL 観測では任意の保存先")
    ap.add_argument("--out", type=Path, help="出力先。URL 観測は JSON（--format toon なら TOON）、--source と --cache の再解析は Markdown")
    ap.add_argument("--format", choices=_FORMATS[1:], default="json", help="📤 URL 観測と --classify の出力形式（既定: json）")
    ap.add_argument("--strict", action="store_true", help="未知の表記、または既知値と合わない group があれば終了コード1")
    patterns.add_argument("--list-patterns", action="store_true", help="利用可能な DOM パターンの一覧を表示する")
    patterns.add_argument("--classify", type=Path, metavar="HTML",
                          help="保存済み HTML ファイル1つを分類し、blueprobe-dom-classification/1 の JSON を表示する（ネットワークなし）")
    args = ap.parse_args(argv)

    if args.url:
        if args.source or args.pattern or args.list_patterns or args.classify or args.strict:
            ap.error("URL cannot be combined with source, pattern, classify, list-patterns or strict")
        return _observe_url(args.url, args.cache, args.out, args.format)

    if args.classify is not None:
        html = args.classify.read_text(encoding="utf-8", errors="replace")
        _print_report(classify_document(html), args.format, ensure_ascii=False, indent=2)
        return 0

    if args.list_patterns:
        patterns = list_patterns()
        print("利用可能な DOM パターン一覧 (Dropdown / Preset 指定用):")
        for p in patterns:
            print(f"  - {p['key']:<20} [{p['category']}] {p['label']}")
            print(f"      selector: {p['selector']}")
            print(f"      desc: {p['description']}")
        return 0

    if not args.source or not args.cache:
        ap.error("--source and --cache are required unless --list-patterns is specified")

    if args.pattern is not None:
        if args.source != "html_source":
            ap.error("--pattern requires --source html_source")
        try:
            source = HtmlSource(pattern=args.pattern)
        except ValueError as exc:
            ap.error(f"--pattern: {exc}. Use --list-patterns to see available presets")
    else:
        source = load_source(args.source)

    manifest = args.cache / "manifest.jsonl"
    if not manifest.exists():
        print(f"no cache manifest: {manifest}", file=sys.stderr)
        return 1
    try:
        from queryu import Cache
    except ModuleNotFoundError as error:
        if error.name != "queryu":
            raise
        print("--cache requires QueRyu: run from Aoi (python aoi.py blueprobe …; aoi.py puts queryu/ on the path) "
              "or put queryu on PYTHONPATH", file=sys.stderr)
        return 2
    records: list = []
    rows = inspect_queryu_cache(source, Cache(args.cache), records_out=records)
    checks = source.check(records) if hasattr(source, "check") else None
    md = to_markdown(rows, f"{args.source}: 観測された構造", checks)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
    print(md)
    n_unknown = sum(r["unknown"] for r in rows)
    if n_unknown:
        print(f"unknown: {n_unknown} 件。表記の変化を疑う（上の表を参照）", file=sys.stderr)
    failed = [c["group"] for c in checks or [] if not c["ok"]]
    if failed:
        print(f"既知値と合わない group: {', '.join(failed)}（取りこぼし・混入を疑う）", file=sys.stderr)
    return 1 if (args.strict and (n_unknown or failed)) else 0


if __name__ == "__main__":
    # Colocated optional components are enabled only for an explicit cache request.
    if any(arg == "--cache" or arg.startswith("--cache=") for arg in sys.argv[1:]):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
