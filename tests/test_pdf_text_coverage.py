"""Coverage is textual evidence, not an inferred application/compliance verdict."""
import copy
import json
import unittest

from research.pdf_text_coverage import audit_text_coverage

SHA = "a" * 64


def region(key, kind, text):
    return {"id": key, "kind": kind, "text": text}


def observation(key, native=None, ocr=(), reviewed=None, rendered=None):
    return {"id": key, "native": native, "ocr_candidates": list(ocr),
            "reviewed_text": reviewed, "rendered": rendered}


def fixture():
    expected = {"source_sha256": SHA, "pages": [
        {"number": 1, "inventory_verified": True, "regions": [
            region("title", "heading", "試験様式"),
            region("name", "field-label", "申請者氏名"),
            region("date", "field-label", "日付"),
            region("note", "instruction", "記入内容を確認してください。"),
            region("revision", "other", "改訂 2026-12-30")]},
        {"number": 2, "inventory_verified": True, "regions": [
            region("signature", "field-label", "署名"),
            region("note", "instruction", "記入もれのないようにしてください。")]},
        {"number": 3, "inventory_verified": True, "regions": []},
    ]}
    observed = {"source_sha256": SHA, "pages": [
        {"number": 1, "inventory_checked": True, "regions": [
            observation(r["id"], native=r["text"], rendered=r["text"]) for r in expected["pages"][0]["regions"]]},
        {"number": 2, "inventory_checked": True, "regions": [
            observation("signature", ocr=("署各", "署名"), reviewed="署名", rendered="署名"),
            observation("note", ocr=("記入もれのないようにして下さい。",),
                        reviewed="記入もれのないようにしてください。", rendered="記入もれのないようにしてください。")]},
        {"number": 3, "inventory_checked": True, "regions": []},
    ]}
    return expected, observed


class TextCoverage(unittest.TestCase):
    def test_complete_native_reviewed_ocr_and_manual_correction(self):
        expected, observed = fixture()
        before = copy.deepcopy((expected, observed))
        result = audit_text_coverage(expected, observed)
        self.assertTrue(result["coverage_complete"])
        self.assertTrue(result["page_sequence_matches"])
        self.assertEqual(result["source_counts"],
                         {"native-match": 5, "reviewed-ocr-match": 1, "manual-transcription": 1})
        self.assertEqual(result["output_counts"], {"match": 7})
        self.assertEqual(result["counts_by_kind"]["field-label"],
                         {"expected": 3, "source_verified": 3, "output_matched": 3, "covered": 3})
        self.assertEqual(result["counts_by_kind"]["instruction"]["covered"], 2)
        self.assertEqual((expected, observed), before)
        receipt = json.dumps(result, ensure_ascii=False)
        for page in expected["pages"]:
            for row in page["regions"]:
                self.assertNotIn(row["text"], receipt)
        self.assertNotIn("署各", receipt)

    def test_unreviewed_ocr_even_when_exact_is_not_verified(self):
        expected, observed = fixture()
        row = observed["pages"][1]["regions"][0]
        row["reviewed_text"] = None
        result = audit_text_coverage(expected, observed)
        self.assertFalse(result["coverage_complete"])
        self.assertEqual(result["pages"][1]["regions"][0]["source"], "ocr-review-needed")
        self.assertEqual(result["pages"][1]["regions"][0]["output"], "match")
        self.assertFalse(result["pages"][1]["regions"][0]["covered"])

    def test_output_errors_do_not_get_credit_for_successful_extraction(self):
        for value, status in ((None, "missing"), ("", "missing"), ("記入してください。", "mismatch")):
            with self.subTest(value=value):
                expected, observed = fixture()
                observed["pages"][0]["regions"][3]["rendered"] = value
                result = audit_text_coverage(expected, observed)
                self.assertFalse(result["coverage_complete"])
                self.assertEqual(result["pages"][0]["regions"][3]["source"], "native-match")
                self.assertEqual(result["pages"][0]["regions"][3]["output"], status)
                self.assertEqual(result["counts_by_kind"]["instruction"]["covered"], 1)

    def test_unreadable_native_requires_explicit_review(self):
        expected, observed = fixture()
        row = observed["pages"][0]["regions"][1]
        row.update(native="申請者\ufffd名", ocr_candidates=["申請者氏名"])
        result = audit_text_coverage(expected, observed)
        self.assertFalse(result["coverage_complete"])
        self.assertEqual(result["pages"][0]["regions"][1]["source"], "ocr-review-needed")
        row["reviewed_text"] = "申請者氏名"
        self.assertTrue(audit_text_coverage(expected, observed)["coverage_complete"])

    def test_wrong_review_does_not_get_credit_from_native(self):
        expected, observed = fixture()
        observed["pages"][0]["regions"][1]["reviewed_text"] = "申請者住所"
        result = audit_text_coverage(expected, observed)
        self.assertFalse(result["coverage_complete"])
        self.assertEqual(result["pages"][0]["regions"][1]["source"], "review-conflict")

    def test_missing_pages_regions_and_unclassified_text_are_not_complete(self):
        for mutate in (
            lambda observed: observed["pages"].pop(2),  # intentionally blank but still a real page
            lambda observed: observed["pages"][0]["regions"].pop(3),
            lambda observed: observed["pages"][0]["regions"].append(observation("extra", native="NOT EXPECTED")),
            lambda observed: observed["pages"].append({"number": 4, "inventory_checked": True, "regions": []}),
        ):
            with self.subTest(mutate=mutate):
                expected, observed = fixture()
                mutate(observed)
                self.assertFalse(audit_text_coverage(expected, observed)["coverage_complete"])

    def test_page_order_is_checked_separately_from_text_completeness(self):
        expected, observed = fixture()
        observed["pages"].reverse()
        result = audit_text_coverage(expected, observed)
        self.assertFalse(result["page_sequence_matches"])
        self.assertFalse(result["coverage_complete"])
        self.assertEqual(result["output_counts"], {"match": 7})
        self.assertTrue(all(page["complete"] for page in result["pages"]))
        self.assertEqual(result["extra_page_numbers"], [])
        observed["pages"].reverse()
        self.assertTrue(audit_text_coverage(expected, observed)["coverage_complete"])
        # An intentionally blank physical page is part of the required order.
        observed["pages"].insert(0, observed["pages"].pop())
        self.assertFalse(audit_text_coverage(expected, observed)["page_sequence_matches"])
        observed["pages"].pop(0)
        self.assertFalse(audit_text_coverage(expected, observed)["page_sequence_matches"])
        expected["pages"].reverse()
        with self.assertRaisesRegex(ValueError, "original page sequence"):
            audit_text_coverage(expected, observed)

    def test_required_option_and_note_text_cannot_be_omitted_or_rewritten(self):
        expected, observed = fixture()
        # Synthetic, deliberately similar options are distinct regions. Required
        # notes are instruction text, not a placeholder for entered values.
        for key, text in (("option-yes", "□ 希望する"), ("option-no", "□ 希望しない"),
                          ("footnote", "※ 選択は一つだけ。")):
            expected["pages"][1]["regions"].append(region(key, "instruction", text))
            observed["pages"][1]["regions"].append(observation(key, native=text, rendered=text))
        self.assertTrue(audit_text_coverage(expected, observed)["coverage_complete"])
        for key in ("option-no", "footnote"):
            changed = copy.deepcopy(observed)
            next(row for row in changed["pages"][1]["regions"] if row["id"] == key)["rendered"] = None
            result = audit_text_coverage(expected, changed)
            self.assertFalse(result["coverage_complete"])
            self.assertEqual(result["counts_by_kind"]["instruction"]["expected"], 5)
            self.assertEqual(result["counts_by_kind"]["instruction"]["covered"], 4)
        changed = copy.deepcopy(observed)
        next(row for row in changed["pages"][1]["regions"] if row["id"] == "option-no")["rendered"] = "□ 希望する"
        self.assertFalse(audit_text_coverage(expected, changed)["coverage_complete"])

    def test_inventory_scope_is_independent_of_matching_strings(self):
        for side in ("expected", "observed"):
            expected, observed = fixture()
            rows = expected if side == "expected" else observed
            rows["pages"][1]["inventory_verified" if side == "expected" else "inventory_checked"] = False
            self.assertFalse(audit_text_coverage(expected, observed)["coverage_complete"])

    def test_distinct_same_name_label_and_instructions_on_each_page(self):
        expected, observed = fixture()
        # Same region identifier on different pages cannot supply the other page's wording.
        observed["pages"][1]["regions"][1]["rendered"] = observed["pages"][0]["regions"][3]["rendered"]
        self.assertFalse(audit_text_coverage(expected, observed)["coverage_complete"])

    def test_nfc_only_not_nfkc_or_whitespace_punctuation_rewrites(self):
        expected, observed = fixture()
        expected["pages"][0]["regions"][0]["text"] = "カ\u3099イド １．０\nAB"
        row = observed["pages"][0]["regions"][0]
        row.update(native="ガイド １．０\r\nAB", rendered="ガイド １．０\nAB")
        self.assertTrue(audit_text_coverage(expected, observed)["coverage_complete"])
        for changed in ("ガイド 1.0\nAB", "ガイド１．０\nAB", "ガイド １，０\nAB", "ガイド １．０AB"):
            with self.subTest(changed=changed):
                row["rendered"] = changed
                self.assertFalse(audit_text_coverage(expected, observed)["coverage_complete"])

    def test_existing_toon_examples_and_receipt(self):
        from pathlib import Path
        from aoi_paths import load_cli_args

        root = Path(__file__).resolve().parents[1]
        codec = load_cli_args().load_vendored("aoi_pdf_coverage_test_toon", root / "vendor/json_structure.py")
        document = (root / "research/pdf_text_coverage.md").read_text(encoding="utf-8")
        blocks = document.split("```toon\n")[1:]
        expected, observed = (codec.parse_toon(block.split("\n```", 1)[0]) for block in blocks)
        for value in (expected, observed):
            self.assertEqual(codec.parse_toon(codec.dump_toon(value)), value)
        self.assertFalse(audit_text_coverage(expected, observed)["coverage_complete"])
        observed["pages"][0]["regions"][0]["reviewed_text"] = "試験用の氏名欄"
        result = audit_text_coverage(expected, observed)
        self.assertTrue(result["coverage_complete"])
        self.assertEqual(codec.parse_toon(codec.dump_toon(result)), result)

    def test_negative_contracts_fail_closed(self):
        cases = [
            lambda e, o: o.update(source_sha256="b"*64),
            lambda e, o: o.update(source_sha256="a"*63),
            lambda e, o: e["pages"].pop(1),  # gap in manifest
            lambda e, o: e["pages"].append(e["pages"][0]),
            lambda e, o: o["pages"].append(o["pages"][0]),
            lambda e, o: e["pages"][0]["regions"].append(e["pages"][0]["regions"][0]),
            lambda e, o: o["pages"][0]["regions"].append(o["pages"][0]["regions"][0]),
            lambda e, o: e["pages"][0]["regions"][0].update(text="\ufffd"),
            lambda e, o: e["pages"][0]["regions"][0].update(text="\u200b\ufeff"),
            lambda e, o: e.update(pages=[]),
            lambda e, o: e["pages"][0]["regions"][0].update(kind="unknown"),
            lambda e, o: o["pages"][0].update(inventory_checked="true"),
            lambda e, o: o["pages"][0]["regions"][0].update(ocr_candidates="氏名"),
            lambda e, o: o["pages"][0]["regions"][0].update(ocr_candidates=[None]),
            lambda e, o: o["pages"][0]["regions"][0].update(rendered=False),
            lambda e, o: o["pages"][0]["regions"][0].update(id="unclassified value"),
            lambda e, o: o["pages"].append({"number": 4, "inventory_checked": True,
                                           "regions": [{"id": "invalid"}]}),
        ]
        for mutate in cases:
            with self.subTest(mutate=mutate):
                expected, observed = fixture()
                mutate(expected, observed)
                with self.assertRaises(ValueError):
                    audit_text_coverage(expected, observed)


if __name__ == "__main__":
    unittest.main()
