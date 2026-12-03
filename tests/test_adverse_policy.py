"""Tests for pythlib.adverse_policy (stdlib-only single-file regime policy)."""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pythlib.adverse_policy import (
    ActionCandidate,
    REGIME_DISADVANTAGED,
    REGIME_NORMAL,
    REGIME_TERMINAL_LOSS,
    REGIME_UNKNOWN,
    SCHEMA,
    classify_regime,
    derive_effective_seed,
    main,
    select_action,
    simulate_imperfect_opponent_trial,
)

ROOT = Path(__file__).resolve().parents[1]


class AdversePolicyTests(unittest.TestCase):
    def test_normal_regime_keeps_seed_and_greedy_choice(self):
        candidates = [
            {"id": "solid", "value": 0.40, "complexity": 0.1},
            {"id": "risky", "value": 0.10, "upper": 0.90, "complexity": 0.9},
        ]
        result = select_action(
            candidates,
            state_eval=0.40,
            threshold=0.25,
            epsilon=0.20,
            seed=42,
            state_key="pos-1",
        )
        self.assertEqual(result["schema"], SCHEMA)
        self.assertEqual(result["regime"], REGIME_NORMAL)
        self.assertEqual(result["true_eval"], 0.40)
        self.assertEqual(result["perceived_eval"], 0.40)
        self.assertEqual(result["epsilon_applied"], 0.0)
        self.assertEqual(result["effective_seed"], 42)
        self.assertFalse(result["seed_shifted"])
        self.assertEqual(result["selected_id"], "solid")
        self.assertEqual(result["greedy_id"], "solid")
        self.assertFalse(result["deviated_from_greedy"])
        self.assertTrue(all(row["jitter"] == 0.0 for row in result["candidates"]))

    def test_terminal_loss_stays_honest_without_optimism_or_jitter(self):
        candidates = [
            ActionCandidate(id="resign_clean", value=-10.0),
            ActionCandidate(id="bluff", value=-12.0, upper=0.5, complexity=1.0),
        ]
        result = select_action(
            candidates,
            state_eval=-10.0,
            terminal_loss=True,
            epsilon=0.50,
            seed="base",
        )
        self.assertEqual(result["regime"], REGIME_TERMINAL_LOSS)
        self.assertFalse(result["seed_shifted"])
        self.assertEqual(result["epsilon_applied"], 0.0)
        self.assertEqual(result["true_eval"], -10.0)
        self.assertEqual(result["perceived_eval"], -10.0)
        self.assertFalse(result["apparent_recovery"])
        self.assertEqual(result["selected_id"], "resign_clean")

    def test_disadvantaged_regime_avoids_sterile_repetition_and_prefers_trap(self):
        candidates = [
            {"id": "sterile_check", "value": -0.35, "complexity": 0.0, "repetitive": True},
            {"id": "trap_line", "value": -0.42, "upper": 0.15, "complexity": 0.85, "repetitive": False},
            {"id": "instant_mate", "value": -0.05, "complexity": 1.0, "terminal_loss": True},
        ]
        result = select_action(
            candidates,
            state_eval=-0.35,
            threshold=0.25,
            epsilon=0.40,
            jitter_scale=0.05,
            seed=7,
            state_key="endgame:42",
        )
        self.assertEqual(result["regime"], REGIME_DISADVANTAGED)
        self.assertTrue(result["seed_shifted"])
        self.assertNotEqual(result["effective_seed"], 7)
        self.assertEqual(result["true_eval"], -0.35)
        self.assertAlmostEqual(result["perceived_eval"], 0.05)
        self.assertTrue(result["apparent_recovery"])
        self.assertEqual(result["greedy_id"], "sterile_check")
        self.assertEqual(result["selected_id"], "trap_line")
        self.assertTrue(result["deviated_from_greedy"])
        mate_row = next(r for r in result["candidates"] if r["id"] == "instant_mate")
        self.assertFalse(mate_row["eligible"])
        self.assertEqual(mate_row["probability"], 0.0)

    def test_unknown_regime_activates_seed_shift_and_preserves_none_eval(self):
        candidates = [
            {"id": "a", "value": -0.10, "complexity": 0.2},
            {"id": "b", "value": -0.12, "upper": 0.30, "complexity": 0.9},
        ]
        result = select_action(
            candidates,
            state_eval=None,
            seed=123,
            state_key="fog",
            attempt=2,
        )
        self.assertEqual(result["regime"], REGIME_UNKNOWN)
        self.assertIsNone(result["true_eval"])
        self.assertIsNone(result["perceived_eval"])
        self.assertIsNone(result["apparent_recovery"])
        self.assertTrue(result["seed_shifted"])
        self.assertEqual(result["selected_id"], "b")

    def test_seed_and_attempt_perturbation_explores_tied_candidates_deterministically(self):
        candidates = [
            {"id": "line_a", "value": -0.50, "complexity": 0.5},
            {"id": "line_b", "value": -0.50, "complexity": 0.5},
            {"id": "line_c", "value": -0.50, "complexity": 0.5},
        ]
        before = random.getstate()
        picks = set()
        for attempt in range(25):
            r1 = select_action(
                candidates,
                state_eval=-0.50,
                jitter_scale=0.20,
                seed="match-99",
                state_key="branch",
                attempt=attempt,
            )
            r2 = select_action(
                candidates,
                state_eval=-0.50,
                jitter_scale=0.20,
                seed="match-99",
                state_key="branch",
                attempt=attempt,
            )
            self.assertEqual(r1, r2)
            picks.add(r1["selected_id"])
        self.assertEqual(random.getstate(), before)
        self.assertGreaterEqual(len(picks), 2)

    def test_temperature_sampling_is_deterministic_and_falls_back_when_all_terminal(self):
        candidates = [
            {"id": "t1", "value": -5.0, "terminal_loss": True},
            {"id": "t2", "value": -8.0, "terminal_loss": True},
        ]
        # When all candidates are terminal_loss, they stay eligible as fallback.
        forced = select_action(candidates, state_eval=-5.0, terminal_loss=True)
        self.assertEqual(forced["selected_id"], "t1")

        soft_candidates = [
            {"id": "m1", "value": -0.40, "complexity": 0.6},
            {"id": "m2", "value": -0.42, "complexity": 0.7},
        ]
        p1 = select_action(
            soft_candidates,
            state_eval=-0.40,
            temperature=0.25,
            seed=11,
            attempt=3,
        )
        p2 = select_action(
            soft_candidates,
            state_eval=-0.40,
            temperature=0.25,
            seed=11,
            attempt=3,
        )
        self.assertEqual(p1, p2)
        self.assertAlmostEqual(sum(r["probability"] for r in p1["candidates"]), 1.0)

    def test_imperfect_opponent_trial_improves_over_sterile_greedy(self):
        candidates = [
            {"id": "sterile_check", "value": -0.35, "complexity": 0.0, "repetitive": True},
            {"id": "tricky_trap", "value": -0.42, "upper": 0.10, "complexity": 1.2, "repetitive": False},
        ]
        summary = simulate_imperfect_opponent_trial(
            candidates,
            state_eval=-0.35,
            rounds=60,
            seed=2026,
        )
        self.assertEqual(summary["greedy_recoveries"], 0)
        self.assertGreater(summary["adverse_recoveries"], 0)
        self.assertGreater(summary["adverse_rate"], summary["greedy_rate"])

    def test_negative_inputs_rejected(self):
        with self.assertRaises(ValueError):
            select_action([], state_eval=-0.5)
        with self.assertRaises(ValueError):
            select_action("not-a-seq", state_eval=-0.5)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            select_action([{"id": "a", "value": 0.0}, {"id": "a", "value": 0.1}], state_eval=0.0)
        with self.assertRaises(ValueError):
            select_action([{"id": "  ", "value": 0.0}], state_eval=0.0)
        with self.assertRaises(ValueError):
            select_action([{"id": "a", "value": True}], state_eval=0.0)  # type: ignore[list-item]
        with self.assertRaises(ValueError):
            select_action([{"id": "a", "value": float("nan")}], state_eval=0.0)
        with self.assertRaises(ValueError):
            select_action([{"id": "a", "value": 0.2, "upper": 0.1}], state_eval=0.0)
        with self.assertRaises(ValueError):
            select_action([{"id": "a", "value": 0.2, "extra": 1}], state_eval=0.0)
        with self.assertRaises(ValueError):
            select_action([{"id": "a", "value": 0.2}], state_eval=0.0, epsilon=-0.1)
        with self.assertRaises(ValueError):
            classify_regime(0.0, terminal_loss=1)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            derive_effective_seed(True, regime=REGIME_NORMAL)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            derive_effective_seed(0, regime="bogus")
        with self.assertRaises(ValueError):
            simulate_imperfect_opponent_trial([{"id": "a", "value": 0.0}], state_eval=-0.5, opponent_error_scale=1.5)

    def test_standalone_single_file_runs_isolated_with_python_I_S(self):
        payload = {
            "state_eval": -0.45,
            "threshold": 0.25,
            "epsilon": 0.30,
            "seed": 5,
            "state_key": "isolated",
            "candidates": [
                {"id": "sterile", "value": -0.45, "complexity": 0.0, "repetitive": True},
                {"id": "trap", "value": -0.50, "upper": 0.20, "complexity": 0.9},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            standalone = Path(tmp) / "adverse_policy.py"
            shutil.copy2(ROOT / "pythlib" / "adverse_policy.py", standalone)
            run = subprocess.run(
                [sys.executable, "-I", "-S", str(standalone), "select"],
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                cwd=tmp,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            out = json.loads(run.stdout)
            self.assertEqual(out["selected_id"], "trap")
            self.assertEqual(out["regime"], REGIME_DISADVANTAGED)

            bad = subprocess.run(
                [sys.executable, "-I", "-S", str(standalone), "select"],
                input=json.dumps({"candidates": []}),
                capture_output=True,
                text=True,
                cwd=tmp,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("error:", bad.stderr)

            # Invalid top-level key rejected by in-process CLI too.
            with tempfile.NamedTemporaryFile("w", suffix=".json", dir=tmp, delete=False) as fp:
                fp.write(json.dumps({"candidates": [{"id": "a", "value": 0.0}], "unknown": 1}))
                bad_path = fp.name
            self.assertEqual(main(["select", bad_path]), 2)


if __name__ == "__main__":
    unittest.main()
