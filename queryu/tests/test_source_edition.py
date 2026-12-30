"""Offline tests for per-(rule, edition) source-edition tracking and re-verification."""

from __future__ import annotations

import copy
import hashlib
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import queryu
from queryulib import source_edition as se

_AS_OF_RE = re.compile(r'<meta name="as-of" content="([^"]*)">')
_BODY_RE = re.compile(r'<main id="contents">(.*?)</main>', re.DOTALL)


def _html_extractor(raw: bytes, source: dict) -> dict:
    """Minimal caller-supplied extractor separating as-of banner from body region."""
    text = raw.decode("utf-8")
    body_match = _BODY_RE.search(text)
    if body_match is None:
        raise ValueError("missing contents region")
    normalized = " ".join(body_match.group(1).split())
    as_of_match = _AS_OF_RE.search(text)
    return {
        "content_sha256": hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
        "revision": as_of_match.group(1) if as_of_match else None,
    }


def _page(as_of: str, body: str, *, footer: str = "footer-v1", script: str = "1") -> bytes:
    return (
        f'<html><head><meta name="as-of" content="{as_of}"></head>'
        f'<body><main id="contents">{body}</main>'
        f'<script>{script}</script><footer>{footer}</footer></body></html>'
    ).encode("utf-8")


def _med_calc(example: dict) -> dict:
    """Minimal caller-supplied worksheet A-G oracle for test cases."""
    paid = example["paid"]
    reimb = min(example["reimb"], paid)
    c = paid - reimb
    income = example["income"]
    f = min(100_000, income // 20)
    g = min(2_000_000, max(0, c - f))
    return {"C": c, "F": f, "G": g}


def _med_calc_changed(example: dict) -> dict:
    """Simulate a rule-output mismatch (e.g., deduction cap or threshold changed)."""
    out = _med_calc(example)
    return {**out, "G": out["G"] + 1}


class SourceEditionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache = queryu.Cache(Path(self.tmp.name) / "cache")
        self.examples = [
            {
                "id": "ordinary-1500k",
                "paid": 120_000,
                "reimb": 0,
                "income": 1_500_000,
                "expected": {"C": 120_000, "F": 75_000, "G": 45_000},
            },
            {
                "id": "capped-reimb-2000k",
                "paid": 120_000,
                "reimb": 20_000,
                "income": 2_000_000,
                "expected": {"C": 100_000, "F": 100_000, "G": 0},
            },
        ]

    def _put_page(self, key: str, url: str, body: bytes, status: int = 200) -> dict:
        return self.cache.put(key, url, "nta", status, body, {"etag": '"v1"'})

    def _record_medical(self, edition: int = 2026, *, as_of: str = "令和7年4月1日現在法令等") -> dict:
        p1 = self._put_page(
            f"nta:1120:{edition}",
            f"https://www.nta.go.jp/taxes/1120-{edition}.htm",
            _page(as_of, "医療費控除 算式 A-G"),
        )
        p2 = self._put_page(
            f"nta:tebiki:{edition}",
            f"https://www.nta.go.jp/taxes/tebiki-{edition}.htm",
            _page(f"令和{edition - 2018}年分", "計算欄 A-G"),
        )
        return se.record_edition(
            self.cache,
            rule_id="jp-medical-expense-deduction-ordinary",
            edition=edition,
            sources=[
                {
                    "id": "taxanswer",
                    "cache_key": p1["key"],
                    "url": p1["url"],
                    "region": "contents",
                },
                {
                    "id": "worksheet",
                    "cache_key": p2["key"],
                    "url": p2["url"],
                    "region": "contents",
                },
            ],
            verified_at="2026-12-30",
            extract=_html_extractor,
        )

    def test_record_edition_happy_and_fail_closed(self) -> None:
        rec = self._record_medical()
        self.assertEqual(rec["schema"], se.SCHEMA)
        self.assertEqual(rec["source_state"], "verified")
        self.assertTrue(rec["estimate_allowed"])
        self.assertEqual(len(rec["sources"]), 2)
        self.assertEqual(rec["sources"][0]["revision"], "令和7年4月1日現在法令等")
        self.assertEqual(rec["sources"][0]["region"], "contents")
        self.assertEqual(len(rec["sources"][0]["content_sha256"]), 64)
        self.assertEqual(len(rec["sources"][0]["raw_sha256"]), 64)
        self.assertIsInstance(rec["sources"][0]["fetched_at"], str)

        # Missing cache entry fails closed.
        with self.assertRaises(ValueError):
            se.record_edition(
                self.cache,
                rule_id="r",
                edition=2026,
                sources=[{"id": "missing"}],
                verified_at="2026-12-30",
            )

        # HTTP 404 cache entry fails closed.
        self._put_page("gone", "https://example.test/gone", b"not found", status=404)
        with self.assertRaises(ValueError):
            se.record_edition(
                self.cache,
                rule_id="r",
                edition=2026,
                sources=[{"id": "gone"}],
                verified_at="2026-12-30",
            )

        # Corrupted gzip body fails closed with CacheIntegrityError.
        entry = self._put_page("corrupt", "https://example.test/corrupt", _page("r1", "ok"))
        (self.cache.root / entry["file"]).write_bytes(b"tampered")
        with self.assertRaises(queryu.CacheIntegrityError):
            se.record_edition(
                self.cache,
                rule_id="r",
                edition=2026,
                sources=[{"id": "corrupt"}],
                verified_at="2026-12-30",
            )

        # Invalid extractor return values fail closed.
        self._put_page("good", "https://example.test/good", _page("r1", "good-body"))
        for bad_extractor in (
            lambda raw, src: "not-a-hex-digest",
            lambda raw, src: {"revision": "r1"},
            lambda raw, src: 123,
            lambda raw, src: {"content_sha256": "a" * 64, "revision": 42},
        ):
            with self.subTest(bad_extractor=bad_extractor):
                with self.assertRaises(ValueError):
                    se.record_edition(
                        self.cache,
                        rule_id="r",
                        edition=2026,
                        sources=[{"id": "good"}],
                        verified_at="2026-12-30",
                        extract=bad_extractor,
                    )

    def test_unchanged_and_irrelevant_outside_region_edit(self) -> None:
        rec = self._record_medical()
        # Change footer, script, and whitespace inside content region only.
        self._put_page(
            "nta:1120:2026",
            "https://www.nta.go.jp/taxes/1120-2026.htm",
            _page("令和7年4月1日現在法令等", "医療費控除   算式\nA-G", footer="footer-v2", script="2"),
        )
        receipt = se.reverify_edition(
            rec,
            self.cache,
            extract=_html_extractor,
            checked_at="2026-12-31",
        )
        self.assertEqual(receipt["schema"], se.CHECK_SCHEMA)
        self.assertEqual(receipt["change_kind"], "unchanged")
        self.assertEqual(receipt["status"], "unchanged")
        self.assertEqual(receipt["source_state"], "verified")
        self.assertTrue(receipt["estimate_allowed"])
        self.assertFalse(receipt["reverification"]["ran"])
        self.assertEqual(receipt["sources"][0]["status"], "unchanged")
        self.assertNotEqual(receipt["sources"][0]["raw_sha256"], rec["sources"][0]["raw_sha256"])

    def test_revision_only_change_pass_and_fail(self) -> None:
        rec = self._record_medical(as_of="令和7年4月1日現在法令等")
        self._put_page(
            "nta:1120:2026",
            "https://www.nta.go.jp/taxes/1120-2026.htm",
            _page("令和8年4月1日現在法令等", "医療費控除 算式 A-G"),
        )

        # Passing official calculation examples promote the new revision label.
        ok = se.reverify_edition(
            rec,
            self.cache,
            examples=self.examples,
            verifier=_med_calc,
            extract=_html_extractor,
            checked_at="2026-12-31",
        )
        self.assertEqual(ok["change_kind"], "revision_only")
        self.assertEqual(ok["status"], "reverified")
        self.assertEqual(ok["source_state"], "verified")
        self.assertTrue(ok["estimate_allowed"])
        self.assertTrue(ok["reverification"]["ran"])
        self.assertEqual(ok["reverification"]["passed"], 2)
        self.assertEqual(ok["record"]["sources"][0]["revision"], "令和8年4月1日現在法令等")
        self.assertEqual(ok["record"]["verified_at"], "2026-12-31")

        # Failing example fails closed and preserves previously verified digests/revision.
        bad = se.reverify_edition(
            rec,
            self.cache,
            examples=self.examples,
            verifier=_med_calc_changed,
            extract=_html_extractor,
            checked_at="2026-12-31",
        )
        self.assertEqual(bad["change_kind"], "revision_only")
        self.assertEqual(bad["status"], "unverified")
        self.assertEqual(bad["source_state"], "changed")
        self.assertFalse(bad["estimate_allowed"])
        self.assertEqual(bad["reverification"]["passed"], 0)
        self.assertEqual(len(bad["reverification"]["failures"]), 2)
        self.assertEqual(bad["record"]["sources"][0]["revision"], "令和7年4月1日現在法令等")
        self.assertEqual(bad["record"]["verified_at"], "2026-12-30")

    def test_content_change_reverify_require_same_and_failures(self) -> None:
        rec = self._record_medical()
        self._put_page(
            "nta:1120:2026",
            "https://www.nta.go.jp/taxes/1120-2026.htm",
            _page("令和8年4月1日現在法令等", "医療費控除 算式 A-G 改正追記"),
        )

        # Without require_same_content, matching examples allow reverification.
        ok = se.reverify_edition(
            rec,
            self.cache,
            examples=self.examples,
            verifier=_med_calc,
            extract=_html_extractor,
            checked_at="2027-01-05",
        )
        self.assertEqual(ok["change_kind"], "content_changed")
        self.assertEqual(ok["status"], "reverified")
        self.assertTrue(ok["estimate_allowed"])

        # With require_same_content=True, content change stays needs-review / disabled.
        review = se.reverify_edition(
            rec,
            self.cache,
            examples=self.examples,
            verifier=_med_calc,
            extract=_html_extractor,
            checked_at="2027-01-05",
            require_same_content=True,
        )
        self.assertEqual(review["change_kind"], "content_changed")
        self.assertEqual(review["status"], "needs-review")
        self.assertEqual(review["source_state"], "changed")
        self.assertFalse(review["estimate_allowed"])
        self.assertEqual(
            review["record"]["sources"][0]["content_sha256"],
            rec["sources"][0]["content_sha256"],
        )

        # Missing examples or verifier fails closed.
        for kwargs in (
            {"examples": (), "verifier": _med_calc},
            {"examples": self.examples, "verifier": None},
        ):
            res = se.reverify_edition(rec, self.cache, extract=_html_extractor, **kwargs)
            self.assertEqual(res["status"], "unverified")
            self.assertEqual(res["source_state"], "changed")
            self.assertFalse(res["estimate_allowed"])
            self.assertEqual(res["reverification"]["reason"], "no-verification-examples")

        # Verifier exception is recorded and fails closed.
        def _boom(example: dict) -> dict:
            raise RuntimeError("rule engine failed")

        errored = se.reverify_edition(
            rec,
            self.cache,
            examples=self.examples,
            verifier=_boom,
            extract=_html_extractor,
        )
        self.assertEqual(errored["status"], "unverified")
        self.assertEqual(errored["source_state"], "changed")
        self.assertFalse(errored["estimate_allowed"])
        self.assertIn("RuntimeError: rule engine failed", errored["reverification"]["failures"][0]["error"])

    def test_reverify_catalog_isolates_editions(self) -> None:
        rec_2025 = self._record_medical(2025, as_of="令和7年4月1日現在法令等")
        rec_2026 = self._record_medical(2026, as_of="令和8年4月1日現在法令等")

        # 2025 gets a revision-only bump that passes; 2026 content changes and fails.
        self._put_page(
            "nta:1120:2025",
            "https://www.nta.go.jp/taxes/1120-2025.htm",
            _page("令和7年10月1日現在法令等", "医療費控除 算式 A-G"),
        )
        self._put_page(
            "nta:1120:2026",
            "https://www.nta.go.jp/taxes/1120-2026.htm",
            _page("令和9年4月1日現在法令等", "医療費控除 改定後テキスト"),
        )

        rule_id = "jp-medical-expense-deduction-ordinary"
        out = se.reverify_catalog(
            [rec_2025, rec_2026],
            self.cache,
            examples_by_edition={
                (rule_id, 2025): self.examples,
                (rule_id, 2026): self.examples,
            },
            verifiers={
                (rule_id, 2025): _med_calc,
                (rule_id, 2026): _med_calc_changed,
            },
            extract=_html_extractor,
            checked_at="2027-01-10",
        )
        self.assertEqual(out["schema"], se.CATALOG_CHECK_SCHEMA)
        self.assertEqual(
            out["summary"],
            {
                "total": 2,
                "verified": 1,
                "unverified": 1,
                "unavailable": 0,
                "reverified": 1,
                "unchanged": 0,
                "needs_review": 0,
            },
        )
        updated_2025, updated_2026 = out["records"]
        self.assertEqual(updated_2025["edition"], 2025)
        self.assertEqual(updated_2025["source_state"], "verified")
        self.assertTrue(updated_2025["estimate_allowed"])
        self.assertEqual(updated_2025["sources"][0]["revision"], "令和7年10月1日現在法令等")

        self.assertEqual(updated_2026["edition"], 2026)
        self.assertEqual(updated_2026["source_state"], "changed")
        self.assertFalse(updated_2026["estimate_allowed"])
        self.assertEqual(updated_2026["sources"][0]["revision"], "令和8年4月1日現在法令等")

    def test_negative_unavailable_integrity_validation_and_type_strictness(self) -> None:
        rec = self._record_medical()

        # Tampered gzip blob fails closed as unavailable without raising.
        latest = self.cache.latest()["nta:1120:2026"]
        blob_path = self.cache.root / latest["file"]
        original_blob = blob_path.read_bytes()
        blob_path.write_bytes(b"corrupted-bytes")
        res = se.reverify_edition(rec, self.cache, extract=_html_extractor)
        self.assertEqual(res["change_kind"], "unavailable")
        self.assertEqual(res["status"], "unverified")
        self.assertEqual(res["source_state"], "unavailable")
        self.assertFalse(res["estimate_allowed"])
        self.assertEqual(res["sources"][0]["reason"], "cache-integrity-error")
        blob_path.write_bytes(original_blob)

        # HTTP 503 fails closed as unavailable.
        self._put_page("nta:1120:2026", "https://www.nta.go.jp/taxes/1120-2026.htm", b"busy", status=503)
        self.assertEqual(
            se.observe_source(self.cache, rec["sources"][0], entry={"key": "x", "status": 503})["reason"],
            "http-status-503",
        )
        self.assertEqual(
            se.observe_source(self.cache, {"id": "absent", "content_sha256": "0" * 64})["reason"],
            "missing-cache-entry",
        )

        # Extractor exception fails closed as unavailable.
        def _bad_extract(raw: bytes, source: dict) -> dict:
            raise ValueError("broken html")

        obs = se.observe_source(self.cache, rec["sources"][1], extract=_bad_extract)
        self.assertEqual(obs["status"], "unavailable")
        self.assertEqual(obs["reason"], "extract-failed")

        # Already-unverified record does NOT auto-promote when sources are unchanged.
        stale = copy.deepcopy(rec)
        stale["source_state"] = "changed"
        stale["estimate_allowed"] = False
        rechecked = se.reverify_edition(stale, self.cache, extract=_html_extractor)
        self.assertEqual(rechecked["change_kind"], "unchanged")
        self.assertEqual(rechecked["status"], "unverified")
        self.assertEqual(rechecked["source_state"], "changed")
        self.assertFalse(rechecked["estimate_allowed"])

        # Exact JSON type check: True must not equal 1.
        self._put_page(
            "nta:1120:2026",
            "https://www.nta.go.jp/taxes/1120-2026.htm",
            _page("令和8年4月1日現在法令等", "医療費控除 算式 A-G"),
        )
        strict = se.reverify_edition(
            rec,
            self.cache,
            examples=[{"id": "bool-vs-int", "expected": 1}],
            verifier=lambda ex: True,
            extract=_html_extractor,
        )
        self.assertEqual(strict["status"], "unverified")
        self.assertFalse(strict["estimate_allowed"])
        self.assertEqual(strict["reverification"]["failures"][0]["actual"], True)

        # Validation rejects forged/malformed records and duplicate catalog keys.
        bad_cases = []
        forged = copy.deepcopy(rec)
        forged["source_state"] = "changed"
        forged["estimate_allowed"] = True
        bad_cases.append(forged)

        bad_hex = copy.deepcopy(rec)
        bad_hex["sources"][0]["content_sha256"] = "ABCDEF"
        bad_cases.append(bad_hex)

        bool_ed = copy.deepcopy(rec)
        bool_ed["edition"] = True
        bad_cases.append(bool_ed)

        dup_src = copy.deepcopy(rec)
        dup_src["sources"].append(copy.deepcopy(dup_src["sources"][0]))
        bad_cases.append(dup_src)

        for case in bad_cases:
            with self.subTest(case=case):
                with self.assertRaises(ValueError):
                    se.validate_edition_record(case)

        with self.assertRaises(ValueError):
            se.reverify_catalog([rec, copy.deepcopy(rec)], self.cache)

    def test_catalog_json_and_toon_roundtrip(self) -> None:
        rec_2025 = self._record_medical(2025, as_of="令和7年4月1日現在法令等")
        rec_2026 = self._record_medical(2026, as_of="令和8年4月1日現在法令等")
        base = Path(self.tmp.name)

        json_path = se.save_edition_catalog(base / "editions.json", [rec_2025, rec_2026], fmt="json")
        self.assertEqual(se.load_edition_catalog(json_path), [rec_2025, rec_2026])

        toon_path = se.save_edition_catalog(base / "editions.toon", [rec_2025, rec_2026], fmt="toon")
        self.assertEqual(se.load_edition_catalog(toon_path), [rec_2025, rec_2026])

        # Wrong schema fails closed on load.
        bad_path = base / "bad.json"
        bad_path.write_text('{"schema":"other/1","records":[]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            se.load_edition_catalog(bad_path)

        # Duplicate (rule_id, edition) fails closed on save.
        with self.assertRaises(ValueError):
            se.save_edition_catalog(base / "dup.json", [rec_2026, copy.deepcopy(rec_2026)])


if __name__ == "__main__":
    unittest.main()
