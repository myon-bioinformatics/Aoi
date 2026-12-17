"""Regression for compiling actual CLI help into math_buff propositions."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import aoi
from aoi_paths import load_cli_args
from scripts import buff_spell, math_buff
from scripts.help_propositions import compile_help, option_cards

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["--retry-ledger", "--diagnose-with", "--json"]


class HelpPropositionsTest(unittest.TestCase):
    def capture(self, command, required=None):
        runner = load_cli_args()
        args = [sys.executable, "-S", "-B", str(ROOT / "nagoyaction/nagoyaction.py"), command, "--help"]
        result = runner.run_command(runner.Command(tuple(args)), cwd=ROOT, timeout=30)
        self.assertFalse(result.timed_out or result.output_limited, result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        return dict(id=command, scope="aoi/bundled/nagoyaction", argv=args,
                    usage="nagoyaction.py " + command, stdout=result.stdout,
                    exit_code=result.returncode, complete=True,
                    required_options=REQUIRED if required is None else required)

    def test_real_help_compiles_and_checks_all_tensions(self):
        for command in ("show", "run"):
            observation = self.capture(command)
            with patch.object(math_buff, "_load", side_effect=AssertionError("provider loaded")), \
                 patch.object(buff_spell, "codec", side_effect=AssertionError("codec loaded")):
                compiled = compile_help(**observation)
            self.assertFalse(compiled["scope_verified"])
            self.assertIn("--var", compiled["declared_options"])  # long alias to -v
            self.assertEqual(compiled["request"]["capability"], "collection.condition")
            for tension in math_buff.LEVELS:
                with self.subTest(command=command, tension=tension):
                    options = dict(tension=tension)
                    plan = math_buff.prepare([compiled["request"]], portable=True, **options)
                    result = math_buff.run([compiled["request"]], spell=plan["spell"], **options)
                    row = result["rows"][0]
                    self.assertEqual(result["cost"]["model_calls"], 0)
                    self.assertEqual(result["cost"]["actual_calls"], int(tension >= 20))
                    if tension >= 20:
                        self.assertTrue(result["spell_verified"])
                        self.assertIs(row["value"], True)
                    else:
                        self.assertEqual(row["status"], "blocked_tension")

    def test_option_cards_preserve_real_wrapped_descriptions(self):
        capture = self.capture("run")
        cards = option_cards(**capture)
        self.assertEqual(list(cards["options"]), compile_help(**capture)["declared_options"])
        self.assertEqual(cards["help_sha256"], compile_help(**capture)["help_sha256"])
        self.assertEqual(cards["options"]["--only"]["syntax"], "--only STEP [STEP ...]")
        self.assertIn("定義の順", cards["options"]["--only"]["description"])
        self.assertIn("nagoyaction-error/1", cards["options"]["--json"]["description"])
        # Epilog mentions options but is never returned as a declaration or description.
        self.assertNotIn("終了コード:", cards["options"]["--diagnose-with"]["description"])

    def test_only_declarations_not_prose_and_exact_scope(self):
        observation = self.capture("show", ["--only"])
        rejected = compile_help(**observation)
        result = math_buff.run([rejected["request"]], tension=20)
        self.assertIs(result["rows"][0]["value"], False)
        run = compile_help(**self.capture("run", ["--only"]))
        self.assertIs(math_buff.run([run["request"]], tension=20)["rows"][0]["value"], True)
        self.assertNotEqual(rejected["request"]["scope"], run["request"]["scope"])
        # Mentioning a name in a description or epilog is not a declaration.
        modified = {**observation, "stdout": observation["stdout"] + "\n  --only STEP\n"}
        epilog = compile_help(**modified)
        self.assertNotIn("--only", epilog["declared_options"])
        self.assertNotEqual(rejected["help_sha256"], epilog["help_sha256"])
        self.assertNotEqual(rejected["request"]["scope"], epilog["request"]["scope"])
        self.assertNotEqual(rejected["request"]["scope"],
                            compile_help(**{**observation, "argv": ["olnm", *observation["argv"][3:]]})["request"]["scope"])

    def test_rejects_failed_incomplete_mismatched_or_empty_capture(self):
        observation = self.capture("run")
        invalid = ({"exit_code": 2}, {"complete": False}, {"usage": "nagoyaction.py show"},
                   {"argv": ["olnm", "nagoyaction", "run"]}, {"required_options": []},
                   {"required_options": ["--json", "--json"]}, {"stdout": "not argparse\n"},
                   {"stdout": observation["stdout"].rstrip()},
                   {"stdout": observation["stdout"].replace("options:\n", "other:\n")})
        for mismatch in invalid:
            with self.subTest(mismatch=mismatch), self.assertRaises(ValueError):
                compile_help(**{**observation, **mismatch})

    def test_saved_olnm_evidence_replays_with_separate_scopes(self):
        path = ROOT / "docs/evidence/olnm-help-propositions-20261217.jsonl"
        source, show, run, runtime = map(json.loads, path.read_text().splitlines())
        self.assertEqual(source["kind"], "evaluation_source")
        help_scopes = set()
        for row in (show, run):
            observation = row["observation"]
            self.assertEqual(row["compiled"][0], compile_help(**observation))
            self.assertEqual(row["compiled"][1], compile_help(**{
                **observation, "id": observation["id"] + "-only", "required_options": ["--only"]}))
            requests = [item["request"] for item in row["compiled"]]
            help_scopes.update(req["scope"] for req in requests)
            result = math_buff.run(requests, tension=20)
            self.assertEqual([r["value"] for r in result["rows"]],
                             [True, observation["id"] == "run"])
        self.assertEqual(len(help_scopes), 2)
        self.assertEqual(runtime["kind"], "historical_runtime")
        self.assertTrue(help_scopes.isdisjoint(req["scope"] for req in runtime["requests"]))
        result = math_buff.run(runtime["requests"], tension=5)
        self.assertEqual([r["value"] for r in result["rows"]], [True] * 6)

    def test_jsonl_compilation_preserves_same_request(self):
        observation = self.capture("show")
        runner = load_cli_args()
        payload = json.dumps({"action": "compile_help", **observation}) + "\n"
        result = runner.run_command(runner.Command((sys.executable, "-S", "-m", "scripts.math_buff")),
                                    cwd=ROOT, stdin=payload, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), compile_help(**observation))


if __name__ == "__main__":
    unittest.main()
