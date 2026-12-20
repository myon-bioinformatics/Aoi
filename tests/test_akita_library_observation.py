"""Offline real-provider tests using synthetic HTML, not fabricated city evidence."""
import importlib.util
import json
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
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            m.observe(wrong, expected_sha256=wrong.latest()[m.KEY]["sha256"])
        missing = save(m, self.root / "missing", "<article><h2>別のページ</h2></article>")
        with self.assertRaisesRegex(ValueError, "missing expected"):
            m.observe(missing)
        absent = save(m, self.root / "404", "", status=404)
        with self.assertRaisesRegex(ValueError, "HTTP 200"):
            m.observe(absent)

    def test_lexical_candidates_keep_source_and_unknowns(self):
        m = self.m
        html = fixture_html(m).replace(
            "<li>同名業務</li>",
            "<li>ＡＢＣ：説明その１</li><li>ABC:説明その２</li><li>ラベルなし</li>",
            1,
        )
        result = m.observe(save(m, self.root, html))
        rows = m.dataset_rows(result)
        self.assertEqual(len(rows), len(result["records"]))
        self.assertEqual(len({row["key"] for row in rows}), len(rows))
        matches = [r for r in rows if r["label_normalized"] == "ABC"]
        self.assertEqual(len(matches), 2)
        # BlueProbe may normalize display whitespace; retain its actual text.
        self.assertEqual({r["label_raw"] for r in matches}, {"ＡＢＣ", "ABC"})
        self.assertEqual({r["duplicate_candidate_count"] for r in matches}, {2})
        self.assertEqual({r["mapping_status"] for r in matches}, {"unreviewed"})
        self.assertEqual({r["source_sha256"] for r in rows}, {result["source"]["sha256"]})
        unknown = next(r for r in rows if r["text"] == "ラベルなし")
        self.assertEqual(unknown["mapping_status"], "unknown")
        self.assertEqual(unknown["label_basis"], "whole_item")
        site = next(r for r in rows if r["section"] == "site_ui")
        self.assertIsNone(site["label_normalized"])
        self.assertEqual(site["mapping_status"], "not_applicable")
        for original, new in zip(result["records"], rows, strict=True):
            self.assertEqual(original, {k: new[k] for k in original})
        result["records"].append(result["records"][0])
        with self.assertRaisesRegex(ValueError, "duplicate observation key"):
            m.dataset_rows(result)

    def test_explicit_sha_replays_verified_history(self):
        m = self.m
        html_a = fixture_html(m)
        html_b = html_a.replace("目的", "別版の目的")
        cache = save(m, self.root, html_a)
        a = cache.latest()[m.KEY]
        # Equal digest, distinguishable receipts; last manifest position wins.
        second_a = cache.put(m.KEY, m.URL, m.GROUP, 200, html_a.encode(), {"etag": "second-a"})
        b = cache.put(m.KEY, m.URL, m.GROUP, 200, html_b.encode(), {})
        self.assertEqual(m.observe(cache)["source"], b)
        self.assertEqual(m.observe(cache, expected_sha256=a["sha256"])["source"], second_a)
        cache.put(m.KEY, m.URL, m.GROUP, 404, b"", {})
        with self.assertRaisesRegex(ValueError, "HTTP 200"):
            m.observe(cache)
        self.assertEqual(m.observe(cache, expected_sha256=a["sha256"])["source"], second_a)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            m.observe(cache, expected_sha256="0" * 64)
        # A bad newest matching receipt must not be bypassed by an earlier one.
        cache.record({**second_a, "bytes": second_a["bytes"] + 1})
        with self.assertRaises(m.queryu.CacheIntegrityError):
            m.observe(cache, expected_sha256=a["sha256"])
        cache.record(second_a)
        (cache.root / a["file"]).write_bytes(b"corrupt")
        with self.assertRaises(m.queryu.CacheIntegrityError):
            m.observe(cache, expected_sha256=a["sha256"])
        self.assertEqual(m.observe(cache, expected_sha256=b["sha256"])["source"], b)

    def test_refresh_requires_new_successful_body_not_historical_sha(self):
        m = self.m
        html_a = fixture_html(m)
        html_b = html_a.replace("目的", "別版の目的")
        cache = save(m, self.root, html_a)
        a = cache.latest()[m.KEY]
        b_sha = m.hashlib.sha256(html_b.encode()).hexdigest()
        fetch = m.queryu.PoliteFetcher
        responses = iter([
            m.queryu.Response(200, text=html_b, headers={"etag": "b"}),
            m.queryu.Response(200, text=html_b, headers={"etag": "b"}),
            m.queryu.Response(304),
            m.queryu.Response(404),
        ])
        client = m.queryu.HandlerClient(lambda request: next(responses))
        with patch.object(m.queryu, "PoliteFetcher", side_effect=lambda c: fetch(c, client=client)):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                m.observe(cache, refresh=True, expected_sha256=a["sha256"])
            self.assertEqual(m.observe(cache, refresh=True, expected_sha256=b_sha)["source"]["sha256"], b_sha)
            with self.assertRaisesRegex(ValueError, "HTTP 200"):
                m.observe(cache, refresh=True, expected_sha256=b_sha)
            with self.assertRaisesRegex(ValueError, "HTTP 200"):
                m.observe(cache, refresh=True, expected_sha256=a["sha256"])
        self.assertEqual(m.observe(cache, expected_sha256=a["sha256"])["source"], a)

    def test_sha_scoped_jsonl_and_rebuild(self):
        m = self.m
        html = fixture_html(m)
        first = m.observe(save(m, self.root / "first", html))
        second = m.observe(save(m, self.root / "second", html.replace("目的", "別の目的")))
        out = self.root / "out"
        path = m.write_observation_dataset(first, out)
        payload = path.read_bytes()
        second_path = m.write_observation_dataset(second, out)
        self.assertNotEqual(path, second_path)
        self.assertEqual(path.read_bytes(), payload)
        # Stale rows in the same materialized scope must not survive rebuilding.
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"key": "stale"}) + "\n")
        self.assertEqual(m.write_observation_dataset(first, out), path)
        self.assertEqual(path.read_bytes(), payload)
        manifest = json.loads(path.with_suffix(".manifest.json").read_text())
        self.assertEqual(manifest["records"], len(first["records"]))
        self.assertEqual(manifest["removed"], 1)
        self.assertEqual(manifest["source"]["sha256"], first["source"]["sha256"])
        self.assertEqual(manifest["sha256"], m.hashlib.sha256(payload).hexdigest())
        self.assertEqual(set(manifest["code_sha256"]), {"adapter", "queryu", "blueprobe"})
