"""research/uncertain-reveal: repeated judgment while the reveal end is unknown."""

from __future__ import annotations

import runpy
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/uncertain-reveal/uncertain_reveal_math.py"
MATH = runpy.run_path(str(SCRIPT))


class UncertainRevealTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for marker in ("OK U1", "OK U3", "OK U4", "OK U6", "OK U7", "OK U8"):
            self.assertIn(marker, proc.stdout)

    def test_unknown_costs_more_than_announced(self):
        tokens = MATH["load_tokens"]()
        unknown = MATH["watch"](tokens, "unknown")
        announced = MATH["watch"](tokens, "announced")
        self.assertGreater(unknown["work_units"], announced["work_units"])
        self.assertEqual(unknown["inferences"], len(tokens))
        self.assertEqual(announced["inferences"], 1)
        self.assertTrue(unknown["resolved"])
        self.assertTrue(announced["resolved"])

    def test_give_up_misses_the_reveal(self):
        tokens = MATH["load_tokens"]()
        stopped = MATH["watch"](tokens, "give_up", give_up_k=3)
        self.assertIsNotNone(stopped["stopped_at"])
        self.assertFalse(stopped["resolved"])
        self.assertIsNone(stopped["answer"])
        self.assertLess(stopped["tokens_seen"], len(tokens))

    def test_rejects_bad_inputs(self):
        tokens = MATH["load_tokens"]()
        with self.assertRaises(ValueError):
            MATH["watch"]((), "unknown")
        with self.assertRaises(ValueError):
            MATH["watch"](tokens, "elsewhere")
        with self.assertRaises(ValueError):
            MATH["watch"](tokens, "give_up", give_up_k=0)
        with self.assertRaises(ValueError):
            MATH["entropy_bits"](())


if __name__ == "__main__":
    unittest.main()
