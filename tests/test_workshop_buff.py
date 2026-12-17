import unittest
from unittest.mock import patch

from scripts import workshop_buff as buff, buff_spell


class WorkshopBuffTest(unittest.TestCase):
    def test_tension_never_supplies_evidence(self):
        token = buff.issue()
        request = dict(repair=True)
        sent = dict(request, sent=True, reply="DEMO-042", photo=True, timely=True)
        ok = dict(sent, ref="DEMO-042", event="2026-12-23/workshop", confirmed=True)
        for facts, expected in [
            (request, "verify"), (dict(request, sent=False), "reply"),
            (sent, "await_result"), (dict(sent, photo=False), "verify"),
            (dict(sent, timely=False), "verify"), (dict(sent, reply="OTHER"), "verify"),
            (dict(ok, ref="OTHER"), "await_result"), (dict(ok, event="OTHER"), "await_result"),
            (dict(ok, confirmed=False), "declined"), (ok, "booked"),
        ]:
            before = buff.inspect_case(facts)
            for level, count in zip(buff.LEVELS, (0, 1, 3, 5, 7), strict=True):
                row = buff.inspect_case(facts, token, level)
                self.assertEqual(row["state"], expected)
                self.assertEqual(len(row["hypotheses"]), count)
            self.assertEqual(buff.inspect_case(facts), before)
        self.assertIn("sent", buff.inspect_case(request, token, 20)["unknown"])
        self.assertEqual(buff.inspect_case(ok, token, 100)["contrast"]["ref"], "await_result")

    def test_invalid_or_unrelated_spells(self):
        token = buff.issue()
        with buff_spell.codec().temporary_compressed() as other:
            other.write(b"Z" * len(buff._RAW))
            foreign = other.spell(buff_spell.ALPHABET)
        for bad, level in [(None, 5), (token, 99), (token, False), (token[:-4], 20),
                           (foreign, 100), ("x" * 4097, 100)]:
            with self.assertRaises(ValueError):
                buff.inspect_case({}, bad, level)

    def test_zero_budget_or_settled_skips_codec_and_model(self):
        with patch.object(buff, "issue", side_effect=AssertionError):
            for facts, pairs in [({}, 0), ({"repair": True, "sent": False}, 7)]:
                row = buff.budgeted_case(facts, max_pairs=pairs, max_bytes=4096, score=self.fail)
                self.assertEqual(row["cost"]["spell_bytes"], 0)
                self.assertIsNone(row["cost"]["inference_ns"])

    def test_budget_boundaries_and_advisory_scores(self):
        args = dict(max_pairs=7, max_bytes=4096)
        auto = buff.budgeted_case({"repair": True}, **args)
        self.assertEqual(auto["cost"]["selected"], 20)
        token = buff.issue()
        for level, count, lower in [(5, 1, 0), (20, 3, 5), (50, 5, 20), (100, 7, 50)]:
            local = buff.budgeted_case({}, detail=level, **args)
            cost = local.pop("cost")
            self.assertEqual(local, buff.inspect_case({}, token, level))
            n = cost["hypothesis_bytes"]
            for pairs, size, expected in [(count, n, level), (count - 1, n, lower),
                                          (count, n - 1, lower)]:
                row = buff.budgeted_case({}, detail=100, max_pairs=pairs, max_bytes=size,
                                         score=lambda h: {k: 1.0 for k in h})
                self.assertEqual(row["cost"]["selected"], expected)
                self.assertEqual(row["state"], "verify")
                self.assertEqual("scores" in row, bool(expected))
                self.assertIsNone(row["cost"]["joules"])
        for invalid in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                buff.budgeted_case({}, max_pairs=invalid)
