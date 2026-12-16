"""Replay a deletion-minimal witness of incomplete static observation."""
from pathlib import Path
import unittest

import blueprobe


class EmojiLimit(unittest.TestCase):
    def test_minimal_truncation(self):
        def truncated(text):
            report = blueprobe.emoji.observe(text, max_records=1)
            self.assertEqual(len(report["records"]), min(1, len(text)))
            return [row["reason"] for row in report["unknown"]] == ["truncated after 1 emoji"]

        text = "😀🙂😀"
        self.assertTrue(truncated(text))
        text = text[1:]
        self.assertTrue(truncated(text))
        for i in range(len(text)):
            self.assertFalse(truncated(text[:i] + text[i + 1:]))
        provider = blueprobe._xprobe()
        case = dict(id="emoji-limit-1", category="html", value=text, reason="truncated after 1 emoji")
        wire = provider.corpus_to_json([case], jsonl=True)
        fixture = Path(__file__).with_name("emoji_limit.jsonl")
        self.assertEqual(wire.encode(), fixture.read_bytes())
        restored, = provider.corpus_from_json(wire, jsonl=True)
        self.assertEqual(restored, case)
        self.assertTrue(truncated(restored["value"]))
