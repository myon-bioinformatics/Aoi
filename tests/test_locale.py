"""Tests for blueprobe.locale non-English text detection."""

import unittest

import blueprobe


class LocaleProbeTests(unittest.TestCase):
    def test_detects_japanese_text_and_attrs_while_ignoring_lang_subtrees_and_code(self) -> None:
        html = """<!doctype html>
        <html lang="en">
          <head><title>English Page</title></head>
          <body>
            <h1>Welcome</h1>
            <p>未翻訳のテキスト</p>
            <button aria-label="閉じる">Close</button>
            <select data-lang>
              <option value="en" selected>English</option>
              <option value="ja" lang="ja">日本語</option>
            </select>
            <code>日本語サンプル</code>
            <p hidden>非表示の日本語</p>
          </body>
        </html>"""
        report = blueprobe.locale.observe(html)
        self.assertEqual(report["status"], "found")
        self.assertEqual(report["count"], 2)
        texts = [(f["kind"], f["attr"], f["text"]) for f in report["findings"]]
        self.assertIn(("text", None, "未翻訳のテキスト"), texts)
        self.assertIn(("attr", "aria-label", "閉じる"), texts)

    def test_wrong_or_missing_document_language_cannot_be_exempted(self) -> None:
        for declaration, observed in ((' lang="ja"', "ja"), ("", "")):
            html = f'<html{declaration}><body><button>未翻訳</button></body></html>'
            for allow in (True, False):
                with self.subTest(declaration=declaration, allow=allow):
                    findings = blueprobe.locale.observe(html, allow_lang_subtrees=allow)["findings"]
                    self.assertEqual([(f["kind"], f["text"], f["expected"]) for f in findings],
                                     [("document_lang", observed, "en")])
        html = '<html lang="en-GB"><body><span lang="ja">日本語</span></body></html>'
        self.assertEqual(blueprobe.locale.observe(html)["status"], "clean")
        self.assertEqual(blueprobe.locale.observe('<span lang="ja">未翻訳</span>')["status"], "found")

    def test_clean_english_html_and_allow_patterns(self) -> None:
        html = '<html lang="en"><body><p>Hello world</p><span aria-label="Search">Go</span></body></html>'
        self.assertEqual(blueprobe.locale.observe(html)["status"], "clean")

        with_brand = '<html lang="en"><body><p>myon-bioinformatics（公式）</p></body></html>'
        clean = blueprobe.locale.observe(with_brand, allow_patterns=(r"^myon-bioinformatics（公式）$",))
        self.assertEqual(clean["status"], "clean")


if __name__ == "__main__":
    unittest.main()
