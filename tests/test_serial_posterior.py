"""research/serial-posterior: latent serial estimation from chapter observations."""

from __future__ import annotations

import runpy
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/serial_posterior_math.py"
MATH = runpy.run_path(str(SCRIPT))


class SerialPosteriorTests(unittest.TestCase):
    def test_check_passes(self):
        proc = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for marker in ("OK P1", "OK P3", "OK P6", "OK P8", "OK P11", "OK P12"):
            self.assertIn(marker, proc.stdout)

    def test_always_win_stops_and_central_question_continues(self):
        always = MATH["watch"](MATH["ALWAYS_WIN"], "always_win")
        central = MATH["watch"](MATH["CENTRAL"], "central")
        self.assertEqual(always["history"][2]["next_entropy_bits"], 0.0)
        self.assertFalse(always["history"][2]["continues"])
        self.assertEqual(central["history"][2]["goal_entropy_bits"], 1.0)
        self.assertTrue(central["history"][2]["continues"])
        self.assertEqual(central["goal_entropy_bits"], 0.0)

    def test_secret_gap_and_irony_and_prior(self):
        jump = MATH["watch"](MATH["JUMP"], "jump")
        narou = MATH["watch"](MATH["NAROU"], "narou")
        prior = MATH["watch"]((), "prior_only")
        self.assertEqual(jump["history"][0]["secret_entropy_bits"], 2.0)
        self.assertEqual(jump["history"][5]["secret_entropy_bits"], 0.0)
        self.assertGreater(narou["history"][2]["irony_kl_bits"], 0.0)
        self.assertEqual(narou["history"][4]["irony_kl_bits"], 0.0)
        self.assertEqual(prior["goal"], (0.5, 0.5))
        self.assertEqual(prior["chapters_seen"], 0)

    def test_bayes_matches_canonical_and_rejects_bad_inputs(self):
        bayes = MATH["bayes_update"]((0.5, 0.5), (0.8, 0.2))
        mapped = MATH["canonical_from_bayes"]((0.5, 0.5), (0.8, 0.2))
        self.assertAlmostEqual(bayes[0], mapped[0])
        self.assertAlmostEqual(bayes[1], mapped[1])
        with self.assertRaises(ValueError):
            MATH["secret_entropy_bits"](1, False)
        with self.assertRaises(ValueError):
            MATH["canonical_probabilities"]((0.0, 1.0), 0.0)
        with self.assertRaises(ValueError):
            MATH["watch"](MATH["ALWAYS_WIN"], "elsewhere")
        with self.assertRaises(ValueError):
            MATH["watch"]((), "jump")


if __name__ == "__main__":
    unittest.main()
