"""Math quiz contract: generation, grading, JSON/TOON, and study projection."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from aoi_paths import load_cli_args
from scripts import math_quiz

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/math-quiz"
SCRIPT = ROOT / "scripts/math_quiz.py"


def _load(name):
    return math_quiz.load_document((FIXTURES / name).read_text(encoding="utf-8"))


class MathQuizContractTests(unittest.TestCase):
    def test_numeric_generation_is_deterministic_and_grades_tolerance(self):
        template = _load("numeric-wave.json")
        first = math_quiz.generate(template, seed=1)
        second = math_quiz.generate(template, seed=1)
        self.assertEqual(first, second)
        self.assertEqual(first["schema"], math_quiz.ITEM_SCHEMA)
        self.assertEqual(first["kind"], "numeric")
        speed = first["parameters"]["frequency_hz"]["value"] * first["parameters"]["wavelength_m"]["value"]
        self.assertEqual(first["expected"]["value"], speed)
        self.assertEqual(first["expected"]["unit"], "m/s")
        self.assertEqual(first["model_ref"]["id"], "wave-speed")
        self.assertEqual(math_quiz.grade(first, speed)["verdict"], "correct")
        self.assertEqual(math_quiz.grade(first, speed + 1e-13)["verdict"], "correct")
        self.assertEqual(math_quiz.grade(first, speed + 1)["verdict"], "incorrect")
        self.assertEqual(math_quiz.grade(first, "  ")["verdict"], "undetermined")
        self.assertEqual(math_quiz.grade(first, f"{speed} m/s")["verdict"], "correct")

    def test_boundary_uses_pythdragoras_and_keeps_false_distinct_from_missing(self):
        template = _load("boundary-wavelength.json")
        seen = {math_quiz.generate(template, seed=seed)["expected"]["value"] for seed in range(12)}
        self.assertTrue(seen <= {True, False})
        self.assertEqual(seen, {True, False})
        item = math_quiz.generate(template, seed=0)
        expected = item["expected"]["value"]
        self.assertEqual(math_quiz.grade(item, "true" if expected else "false")["verdict"], "correct")
        self.assertEqual(math_quiz.grade(item, "false" if expected else "true")["verdict"], "incorrect")
        self.assertEqual(math_quiz.grade(item, None)["verdict"], "undetermined")
        self.assertEqual(item["study"]["choices"], ["false", "true"])

    def test_symbolic_accepts_equivalent_expression_and_rejects_wrong_form(self):
        item = math_quiz.generate(_load("symbolic-square.json"), seed=2)
        self.assertTrue(item["expected"]["equivalent"])
        self.assertEqual(math_quiz.grade(item, "x**2 + 2*x + 1")["verdict"], "correct")
        self.assertEqual(math_quiz.grade(item, "2*x + 1 + x**2")["verdict"], "correct")
        self.assertEqual(math_quiz.grade(item, "x**2 + 1")["verdict"], "incorrect")
        self.assertEqual(math_quiz.grade(item, "")["verdict"], "undetermined")

    def test_trig_call_reuses_triglib_angle_to_trig(self):
        item = math_quiz.generate(_load("trig-sine.json"), seed=0)
        self.assertEqual(item["expected"]["value"], 0)
        self.assertEqual(math_quiz.grade(item, 0)["verdict"], "correct")

    def test_study_projection_matches_pysaiyanweboo_fields_only(self):
        block = math_quiz.study_block(_load("pack.json"), seed=0)
        self.assertEqual(block["type"], "study")
        self.assertEqual(block["id"], "workshop-sample")
        self.assertEqual(len(block["questions"]), 2)
        allowed = {"question", "choices", "answer", "example", "formula", "hint", "explain", "bound"}
        for question in block["questions"]:
            self.assertTrue(set(question) <= allowed)
            self.assertTrue(question["choices"][question["answer"]])
            stripped = [choice.strip() for choice in question["choices"]]
            self.assertEqual(len(set(stripped)), len(stripped))
            self.assertIs(type(question["answer"]), int)

    def test_json_and_toon_round_trip_the_same_template(self):
        source = (FIXTURES / "numeric-wave.json").read_text(encoding="utf-8")
        document = math_quiz.load_document(source)
        toon = math_quiz.dump_document(document, to="toon")
        restored = math_quiz.load_document(toon)
        self.assertEqual(math_quiz.validate(restored), math_quiz.validate(document))
        dump_toon = load_cli_args().load_vendored(
            "aoi_json_structure", ROOT / "vendor/json_structure.py").dump_toon
        self.assertEqual(math_quiz.load_document(dump_toon(document))["id"], "wave-speed")

    def test_validate_rejects_invalid_templates(self):
        cases = [
            (lambda doc: doc.update(kind="proof"), "kind must be"),
            (lambda doc: doc.update(extra=1), "unknown template keys"),
            (lambda doc: doc.update(tolerance=None), "tolerance"),
            (lambda doc: doc["parameters"].update(wavelength_m={"value": True}), "finite real number"),
            (lambda doc: doc["compute"].update(expression="__import__('os')"), "unsupported form"),
            (lambda doc: doc.update(schema="aoi-math-quiz-template/0"), "schema must be"),
        ]
        for change, match in cases:
            document = json.loads((FIXTURES / "numeric-wave.json").read_text(encoding="utf-8"))
            change(document)
            with self.assertRaisesRegex(math_quiz.QuizError, match):
                math_quiz.validate(document)

    def test_symbolic_rejects_non_equivalent_declared_forms(self):
        document = json.loads((FIXTURES / "symbolic-square.json").read_text(encoding="utf-8"))
        document["compute"]["right"] = "x**2 + 1"
        with self.assertRaisesRegex(math_quiz.QuizError, "not equivalent"):
            math_quiz.generate(document, seed=0)

    def test_cli_validate_generate_and_grade(self):
        validate = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "validate", str(FIXTURES / "numeric-wave.json")],
            cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(validate.returncode, 0, validate.stderr)
        generated = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "generate", str(FIXTURES / "numeric-wave.json"), "--seed", "1"],
            cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(generated.returncode, 0, generated.stderr)
        item = json.loads(generated.stdout)
        grade = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "grade", "-", "--seed", "1",
             "--submission", str(item["expected"]["value"])],
            cwd=ROOT, input=generated.stdout, capture_output=True, text=True, check=False)
        self.assertEqual(grade.returncode, 0, grade.stderr)
        self.assertEqual(json.loads(grade.stdout)["verdict"], "correct")
        bad = subprocess.run(
            [sys.executable, "-S", str(SCRIPT), "validate", "-"],
            cwd=ROOT, input="{", capture_output=True, text=True, check=False)
        self.assertEqual(bad.returncode, 65)


if __name__ == "__main__":
    unittest.main()
