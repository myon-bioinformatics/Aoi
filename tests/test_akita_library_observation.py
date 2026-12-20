"""Offline real-provider tests using synthetic HTML, not fabricated city evidence."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_observation():
    spec = importlib.util.spec_from_file_location(
        "akita_library_observe", ROOT / "research/akita-library-ontology/observe.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    with patch.object(sys, "path", [*map(str, (ROOT / "blueprobe", ROOT / "queryu")), *sys.path]):
        spec.loader.exec_module(module)
    return module


def fixture_html(module):
    sections = "".join(
        f"<h2>{heading}</h2><h3>業務群</h3><ul><li>同名業務</li></ul>"
        for heading in module.SECTIONS
    )
    return (
        "<html><head><title>合成試験</title></head><body><article>"
        + sections
        + "<h2>図書館の仕事は、試験用の説明</h2><p>目的</p>"
        + "<h2>未知見出し</h2><p>未分類</p>"
        + "<h2>このページに関するお問い合わせ</h2><p>案内</p>"
        + "</article></body></html>"
    )


def save(module, directory, html, *, url=None, status=200):
    cache = module.queryu.Cache(directory, source_version="synthetic-test")
    cache.put(module.KEY, url or module.URL, module.GROUP, status, html.encode(), {})
    return cache


class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.m = load_observation()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_same_labels_keep_distinct_context_and_evidence(self):
        m = self.m
        cache = save(m, self.root, fixture_html(m))
        first = m.observe(cache)
        self.assertEqual(first, m.observe(cache, expected_sha256=first["source"]["sha256"]))
        self.assertEqual(first["source"]["sha256"], first["observation"]["source_sha256"])
        rows = first["records"]
        same = [r for r in rows if r["text"] == "同名業務"]
        self.assertEqual({r["section"] for r in same}, set(m.SECTIONS.values()))
        self.assertEqual(len({r["ordinal"] for r in same}), 4)
        self.assertEqual(first["section_counts"]["unknown"], 2)
        self.assertEqual(first["section_counts"]["site_ui"], 2)
        self.assertEqual(sum(first["section_counts"].values()), len(rows))

    def test_bad_inputs_fail_closed(self):
        m = self.m
        with self.assertRaises(m.queryu.OfflineMiss):
            m.observe(m.queryu.Cache(self.root / "empty"))
        cache = save(m, self.root / "valid", fixture_html(m))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            m.observe(cache, expected_sha256="0" * 64)
        blob = cache.root / cache.latest()[m.KEY]["file"]
        blob.write_bytes(b"corrupt")
        with self.assertRaises(m.queryu.CacheIntegrityError):
            m.observe(cache)
        wrong = save(m, self.root / "wrong", fixture_html(m), url="https://example.org/")
        with self.assertRaisesRegex(ValueError, "different source"):
            m.observe(wrong)
        missing = save(m, self.root / "missing", "<article><h2>別のページ</h2></article>")
        with self.assertRaisesRegex(ValueError, "missing expected"):
            m.observe(missing)
        absent = save(m, self.root / "404", "", status=404)
        with self.assertRaisesRegex(ValueError, "HTTP 200"):
            m.observe(absent)
