#!/usr/bin/env python3
"""Math quiz contract: generate and grade simulation-workshop problems.

Aoi owns this input/output contract and the generation/validation route.
PythDRagoras evaluates declared comparison conditions. Ironmate reads JSON
and TOON. Aoi triglib supplies named trigonometric calls. PySaiyanWeBoo
renders the projected ``study`` question and does not recompute the math.
FluidFullSpeedSimulation model identifiers pass through as opaque references.

  python -S scripts/math_quiz.py validate tests/fixtures/math-quiz/numeric-wave.json
  python -S scripts/math_quiz.py generate tests/fixtures/math-quiz/numeric-wave.json --seed 1
  python -S scripts/math_quiz.py grade ITEM.json --submission 6
  python -S scripts/math_quiz.py study tests/fixtures/math-quiz/pack.json --seed 0
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import operator
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "pythdragoras"):
    _text = str(_path)
    if _text not in sys.path:
        sys.path.insert(0, _text)

from aoi_paths import load_cli_args
from pythlib.conditions import compare_condition, ConditionError
from triglib import angle_to_trig, nfold, trig_to_angle

TEMPLATE_SCHEMA = "aoi-math-quiz-template/1"
ITEM_SCHEMA = "aoi-math-quiz-item/1"
PACK_SCHEMA = "aoi-math-quiz-pack/1"
GRADE_SCHEMA = "aoi-math-quiz-grade/1"
KINDS = ("numeric", "boundary", "symbolic")
RESPONSES = ("choice", "numeric", "expression")
MAX_TEXT = 4096
MAX_EXPR = 400
MAX_SAMPLES = 32
MAX_HINTS = 8
MAX_CHOICES = 8
MAX_PACK = 64
MAX_SAMPLE_TRIES = 64
_TEMPLATE_KEYS = {
    "schema", "id", "kind", "prompt", "parameters", "compute", "explanation",
    "conditions", "tolerance", "hints", "formula", "example", "bound",
    "model_ref", "choices", "response", "unit",
}
_ITEM_KEYS = {
    "schema", "id", "kind", "seed", "parameters", "prompt", "formula",
    "example", "hints", "explanation", "bound", "unit", "response",
    "expected", "tolerance", "choices", "study", "model_ref", "template_id",
}
_STUDY_KEYS = {
    "question", "choices", "answer", "example", "formula", "hint", "explain", "bound",
}
_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_FUNCS = {"abs": abs, "sqrt": math.sqrt}
_CALLS = {
    "trig.angle_to_trig": angle_to_trig,
    "trig.trig_to_angle": trig_to_angle,
    "trig.nfold": nfold,
}


class QuizError(ValueError):
    """The quiz document, generation, or submission is outside the contract."""


def json_structure():
    """Ironmate JSON/TOON reader and writer, loaded from the pinned vendor copy."""
    return load_cli_args().load_vendored(
        "aoi_json_structure", ROOT / "vendor/json_structure.py")


def load_document(source):
    """Read one JSON or TOON quiz document. Schema checks stay with the caller."""
    if not isinstance(source, str) or not source.strip():
        raise QuizError("quiz document is empty")
    try:
        return json_structure().parse_json_or_toon(source)
    except ValueError as exc:
        raise QuizError(f"quiz document is not valid JSON or TOON: {exc}") from exc


def dump_document(value, *, to="json"):
    """Write a quiz value as JSON or TOON without changing its meaning."""
    if to == "json":
        return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if to == "toon":
        return json_structure().dump_toon(value)
    raise QuizError("output format must be json or toon")


def validate(document):
    """Return a normalized template or pack. Unknown keys and kinds are rejected."""
    if not isinstance(document, dict):
        raise QuizError("quiz document must be an object")
    schema = document.get("schema")
    if schema == PACK_SCHEMA:
        return _validate_pack(document)
    if schema == TEMPLATE_SCHEMA:
        return _validate_template(document)
    if schema == ITEM_SCHEMA:
        return _validate_item(document)
    raise QuizError("schema must be aoi-math-quiz-template/1, pack/1, or item/1")


def generate(document, *, seed=0):
    """Bind parameters, compute the expected answer, and project a study question."""
    checked = validate(document)
    if checked["schema"] == ITEM_SCHEMA:
        return checked
    if checked["schema"] == PACK_SCHEMA:
        return {
            "schema": PACK_SCHEMA,
            "id": checked["id"],
            "items": [generate(template, seed=seed) for template in checked["templates"]],
        }
    return _generate_template(checked, seed=_seed(seed))


def grade(item, submission):
    """Compare a learner submission with the generated item.

    Missing or blank submissions stay undetermined. A wrong value is incorrect.
    """
    item = _validate_item(item if isinstance(item, dict) else validate(item))
    if submission is None or (isinstance(submission, str) and not submission.strip()):
        return _grade_result(item, None, "undetermined", None)
    response = item["response"]
    if response == "choice":
        return _grade_choice(item, submission)
    if response == "numeric":
        return _grade_numeric(item, submission)
    return _grade_expression(item, submission)


def study_block(document, *, seed=0, block_id=None):
    """Project generated items onto the current PySaiyanWeBoo study question fields."""
    generated = generate(document, seed=seed)
    if generated["schema"] == PACK_SCHEMA:
        items = generated["items"]
        ident = block_id or generated["id"]
    else:
        items = [generated]
        ident = block_id or generated["id"]
    questions = [item["study"] for item in items]
    return {"type": "study", "id": ident, "questions": questions}


def _validate_pack(document):
    extra = set(document) - {"schema", "id", "templates"}
    if extra:
        raise QuizError(f"unknown pack keys: {sorted(extra)}")
    ident = _ident(document.get("id"), "pack id")
    templates = document.get("templates")
    if not isinstance(templates, list) or not templates or len(templates) > MAX_PACK:
        raise QuizError("pack templates must be a non-empty list of at most 64 items")
    checked = [_validate_template(item) for item in templates]
    ids = [item["id"] for item in checked]
    if len(set(ids)) != len(ids):
        raise QuizError("pack template ids must be unique")
    return {"schema": PACK_SCHEMA, "id": ident, "templates": checked}


def _validate_template(document):
    if not isinstance(document, dict):
        raise QuizError("template must be an object")
    extra = set(document) - _TEMPLATE_KEYS
    if extra:
        raise QuizError(f"unknown template keys: {sorted(extra)}")
    if document.get("schema") != TEMPLATE_SCHEMA:
        raise QuizError("template schema must be aoi-math-quiz-template/1")
    kind = document.get("kind")
    if kind not in KINDS:
        raise QuizError("kind must be numeric, boundary, or symbolic")
    response = document.get("response") or _default_response(kind)
    if response not in RESPONSES:
        raise QuizError("response must be choice, numeric, or expression")
    if kind == "numeric" and response == "expression":
        raise QuizError("numeric problems accept choice or numeric responses")
    if kind == "boundary" and response == "expression":
        raise QuizError("boundary problems accept choice or numeric responses")
    if kind == "symbolic" and response == "numeric":
        raise QuizError("symbolic problems accept choice or expression responses")
    parameters = _parameters(document.get("parameters"))
    conditions = _conditions(document.get("conditions", []), parameters)
    compute = _compute(kind, document.get("compute"), parameters)
    tolerance = _tolerance(document.get("tolerance"), required=kind != "boundary")
    hints = _text_list(document.get("hints", []), "hints", MAX_HINTS)
    choices = document.get("choices")
    if choices is not None:
        choices = _choice_list(choices)
    model_ref = _model_ref(document.get("model_ref"))
    return {
        "schema": TEMPLATE_SCHEMA,
        "id": _ident(document.get("id"), "template id"),
        "kind": kind,
        "prompt": _text(document.get("prompt"), "prompt"),
        "parameters": parameters,
        "conditions": conditions,
        "compute": compute,
        "explanation": _text(document.get("explanation"), "explanation"),
        "tolerance": tolerance,
        "hints": hints,
        "formula": _optional_text(document.get("formula"), "formula"),
        "example": _optional_text(document.get("example"), "example"),
        "bound": _optional_text(document.get("bound"), "bound"),
        "model_ref": model_ref,
        "choices": choices,
        "response": response,
        "unit": _optional_text(document.get("unit"), "unit"),
    }


def _validate_item(document):
    if not isinstance(document, dict):
        raise QuizError("item must be an object")
    extra = set(document) - _ITEM_KEYS
    if extra:
        raise QuizError(f"unknown item keys: {sorted(extra)}")
    if document.get("schema") != ITEM_SCHEMA:
        raise QuizError("item schema must be aoi-math-quiz-item/1")
    kind = document.get("kind")
    if kind not in KINDS:
        raise QuizError("kind must be numeric, boundary, or symbolic")
    response = document.get("response")
    if response not in RESPONSES:
        raise QuizError("response must be choice, numeric, or expression")
    study = document.get("study")
    _study_question(study)
    expected = document.get("expected")
    if not isinstance(expected, dict) or "value" not in expected:
        raise QuizError("expected must be an object with a value")
    choices = _choice_list(document.get("choices"))
    if study["choices"] != choices:
        raise QuizError("study choices must match the item choices")
    label = _choice_label(expected, response, document.get("unit"))
    if label not in choices or study["answer"] != choices.index(label):
        raise QuizError("study answer index must point at the expected choice")
    return {
        "schema": ITEM_SCHEMA,
        "id": _ident(document.get("id"), "item id"),
        "template_id": _ident(document.get("template_id"), "template id"),
        "kind": kind,
        "seed": _seed(document.get("seed")),
        "parameters": _bound_parameters(document.get("parameters")),
        "prompt": _text(document.get("prompt"), "prompt"),
        "formula": _optional_text(document.get("formula"), "formula"),
        "example": _optional_text(document.get("example"), "example"),
        "hints": _text_list(document.get("hints", []), "hints", MAX_HINTS),
        "explanation": _text(document.get("explanation"), "explanation"),
        "bound": _optional_text(document.get("bound"), "bound"),
        "unit": _optional_text(document.get("unit"), "unit"),
        "response": response,
        "expected": expected,
        "tolerance": _tolerance(document.get("tolerance"), required=kind != "boundary"),
        "choices": choices,
        "study": study,
        "model_ref": _model_ref(document.get("model_ref")),
    }


def _generate_template(template, *, seed):
    rng = random.Random(seed)
    last_error = None
    for _ in range(MAX_SAMPLE_TRIES):
        try:
            bound = _bind_parameters(template["parameters"], rng)
            facts = {name: spec["value"] for name, spec in bound.items()}
            _require_conditions(facts, template["conditions"])
            expected = _expected(template, facts)
            prompt = _fill(template["prompt"], facts)
            explanation = _fill(template["explanation"], facts)
            formula = _fill_optional(template["formula"], facts)
            example = _fill_optional(template["example"], facts)
            bound_text = _fill_optional(template["bound"], facts)
            hints = [_fill(hint, facts) for hint in template["hints"]]
            unit = template["unit"]
            choices = template["choices"] or _default_choices(
                template["kind"], template["response"], expected, unit, facts)
            label = _choice_label(expected, template["response"], unit)
            if label not in choices:
                choices = [label, *[choice for choice in choices if choice != label]]
            choices = _choice_list(choices)
            study = _study_question({
                "question": prompt,
                "choices": choices,
                "answer": choices.index(label),
                **({"formula": formula} if formula else {}),
                **({"example": example} if example else {}),
                **({"hint": hints[0]} if hints else {}),
                **({"explain": explanation} if explanation else {}),
                **({"bound": bound_text} if bound_text else {}),
            })
            item = {
                "schema": ITEM_SCHEMA,
                "id": f"{template['id']}:{seed}",
                "template_id": template["id"],
                "kind": template["kind"],
                "seed": seed,
                "parameters": bound,
                "prompt": prompt,
                "formula": formula,
                "example": example,
                "hints": hints,
                "explanation": explanation,
                "bound": bound_text,
                "unit": unit,
                "response": template["response"],
                "expected": expected,
                "tolerance": template["tolerance"],
                "choices": choices,
                "study": study,
                "model_ref": template["model_ref"],
            }
            return _validate_item(item)
        except QuizError as exc:
            last_error = exc
            continue
    raise QuizError(f"could not generate a valid item: {last_error}")


def _expected(template, facts):
    kind = template["kind"]
    compute = template["compute"]
    if kind == "numeric":
        value = _compute_numeric(compute, facts)
        return {"value": value, "unit": template["unit"]}
    if kind == "boundary":
        verdicts = [_check_condition(facts, condition) for condition in compute["conditions"]]
        if any(verdict is None for verdict in verdicts):
            raise QuizError("boundary conditions must be determinate for the bound parameters")
        holds = all(verdicts) if compute["ask"] == "all" else any(verdicts)
        return {"value": holds, "ask": compute["ask"]}
    left = compute["left"]
    right = compute["right"]
    samples = compute["samples"] or _samples_from_facts(facts)
    equivalent = _expressions_agree(left, right, samples, template["tolerance"])
    if not equivalent:
        raise QuizError("symbolic left and right expressions are not equivalent on the declared samples")
    return {
        "value": right,
        "equivalent": True,
        "left": left,
        "right": right,
        "samples": samples,
    }


def _compute_numeric(compute, facts):
    if "expression" in compute:
        return _finite(_eval_expr(compute["expression"], facts), "computed value")
    call = compute["call"]
    arguments = {key: _resolve_argument(value, facts) for key, value in compute["arguments"].items()}
    try:
        result = _CALLS[call](**arguments)
    except (TypeError, ValueError) as exc:
        raise QuizError(f"{call} rejected its arguments: {exc}") from exc
    select = compute.get("select")
    if select is None:
        if isinstance(result, dict) and len(result) == 1:
            result = next(iter(result.values()))
        else:
            raise QuizError(f"{call} returns several fields; select one")
    else:
        if not isinstance(result, dict) or select not in result:
            raise QuizError(f"{call} has no field {select}")
        result = result[select]
    return _finite(result, "computed value")


def _grade_choice(item, submission):
    choices = item["choices"]
    if type(submission) is bool:
        raise QuizError("choice submission must be an index or a choice string")
    if type(submission) is int:
        if submission < 0 or submission >= len(choices):
            raise QuizError("choice index is outside the item choices")
        chosen = choices[submission]
    elif isinstance(submission, str):
        chosen = submission.strip()
        if chosen not in choices:
            raise QuizError("choice submission is not one of the item choices")
    else:
        raise QuizError("choice submission must be an index or a choice string")
    expected = _choice_label(item["expected"], item["response"], item["unit"])
    verdict = "correct" if chosen == expected else "incorrect"
    return _grade_result(item, chosen, verdict, None)


def _grade_numeric(item, submission):
    try:
        value = _parse_number(submission)
    except QuizError:
        return _grade_result(item, submission, "incorrect", None)
    expected = item["expected"]["value"]
    if item["kind"] == "boundary":
        expected_number = 1.0 if expected else 0.0
        residual = abs(value - expected_number)
        verdict = "correct" if residual == 0.0 else "incorrect"
        return _grade_result(item, value, verdict, residual)
    residual = abs(value - float(expected))
    verdict = "correct" if _within(value, float(expected), item["tolerance"]) else "incorrect"
    return _grade_result(item, value, verdict, residual)


def _grade_expression(item, submission):
    if not isinstance(submission, str):
        raise QuizError("expression submission must be text")
    samples = item["expected"]["samples"]
    left = item["expected"]["left"]
    try:
        agrees = _expressions_agree(left, submission, samples, item["tolerance"])
    except QuizError:
        return _grade_result(item, submission, "incorrect", None)
    return _grade_result(item, submission, "correct" if agrees else "incorrect", None)


def _grade_result(item, submission, verdict, residual):
    return {
        "schema": GRADE_SCHEMA,
        "id": item["id"],
        "kind": item["kind"],
        "verdict": verdict,
        "expected": item["expected"],
        "submission": submission,
        "residual": residual,
        "tolerance": item["tolerance"],
    }


def _default_response(kind):
    return {"numeric": "numeric", "boundary": "choice", "symbolic": "expression"}[kind]


def _default_choices(kind, response, expected, unit, facts):
    label = _choice_label(expected, response, unit)
    if kind == "boundary":
        return ["false", "true"]
    if kind == "symbolic":
        left = expected["left"]
        right = expected["right"]
        wrong = left if left != right else f"({right})+1"
        extra = f"({right})*0"
        return _unique_choices([right, wrong, extra])
    value = float(expected["value"])
    distractors = [value * 2.0, value + 1.0, 0.0 if value != 0.0 else 1.0]
    labels = [_format_number(value, unit)]
    for candidate in distractors:
        text = _format_number(candidate, unit)
        if text not in labels:
            labels.append(text)
        if len(labels) == 3:
            break
    return labels


def _choice_label(expected, response, unit):
    value = expected["value"]
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _format_number(float(value), unit)
    if isinstance(value, str):
        return value
    raise QuizError("expected value cannot be projected onto a study choice")


def _unique_choices(choices):
    seen = []
    for choice in choices:
        text = _text(choice, "choice")
        if text not in seen:
            seen.append(text)
    if len(seen) < 2:
        raise QuizError("study choices must contain at least two distinct strings")
    return seen


def _study_question(study):
    if not isinstance(study, dict):
        raise QuizError("study question must be an object")
    extra = set(study) - _STUDY_KEYS
    if extra:
        raise QuizError(f"unknown study keys: {sorted(extra)}")
    question = _text(study.get("question"), "study question")
    choices = _choice_list(study.get("choices"))
    answer = study.get("answer")
    if type(answer) is bool or type(answer) is not int or answer < 0 or answer >= len(choices):
        raise QuizError("study answer must be an index into choices")
    projected = {"question": question, "choices": choices, "answer": answer}
    for key in ("example", "formula", "hint", "explain", "bound"):
        if key in study and study[key] is not None:
            projected[key] = _text(study[key], f"study {key}")
    return projected


def _parameters(parameters):
    if not isinstance(parameters, dict) or not parameters:
        raise QuizError("parameters must be a non-empty object")
    checked = {}
    for name, spec in parameters.items():
        if not isinstance(name, str) or not name.isidentifier():
            raise QuizError("parameter names must be identifiers")
        if not isinstance(spec, dict):
            raise QuizError(f"parameter {name} must be an object")
        extra = set(spec) - {"value", "sample", "unit"}
        if extra:
            raise QuizError(f"unknown parameter keys for {name}: {sorted(extra)}")
        unit = _optional_text(spec.get("unit"), f"{name} unit")
        if "value" in spec and "sample" in spec:
            raise QuizError(f"parameter {name} cannot have both value and sample")
        if "value" in spec:
            checked[name] = {"value": _finite(spec["value"], name), "unit": unit}
            continue
        sample = spec.get("sample")
        if not isinstance(sample, dict):
            raise QuizError(f"parameter {name} needs a value or a sample")
        checked[name] = {"sample": _sample_spec(sample, name), "unit": unit}
    return checked


def _sample_spec(sample, name):
    extra = set(sample) - {"values", "min", "max", "step"}
    if extra:
        raise QuizError(f"unknown sample keys for {name}: {sorted(extra)}")
    if "values" in sample:
        values = sample["values"]
        if not isinstance(values, list) or not values:
            raise QuizError(f"sample values for {name} must be a non-empty list")
        return {"values": [_finite(value, name) for value in values]}
    lower = _finite(sample.get("min"), f"{name} min")
    upper = _finite(sample.get("max"), f"{name} max")
    step = _finite(sample.get("step", 1), f"{name} step")
    if step <= 0 or upper < lower:
        raise QuizError(f"sample range for {name} is empty")
    return {"min": lower, "max": upper, "step": step}


def _bind_parameters(parameters, rng):
    bound = {}
    for name, spec in parameters.items():
        if "value" in spec:
            value = spec["value"]
        else:
            sample = spec["sample"]
            if "values" in sample:
                value = rng.choice(sample["values"])
            else:
                steps = int(math.floor((sample["max"] - sample["min"]) / sample["step"]))
                value = sample["min"] + rng.randint(0, steps) * sample["step"]
                if value > sample["max"]:
                    value = sample["max"]
        bound[name] = {"value": _finite(value, name), "unit": spec["unit"]}
    return bound


def _bound_parameters(parameters):
    if not isinstance(parameters, dict) or not parameters:
        raise QuizError("bound parameters must be a non-empty object")
    bound = {}
    for name, spec in parameters.items():
        if not isinstance(name, str) or not name.isidentifier() or not isinstance(spec, dict):
            raise QuizError("bound parameters must map identifiers to objects")
        extra = set(spec) - {"value", "unit"}
        if extra:
            raise QuizError(f"unknown bound parameter keys for {name}: {sorted(extra)}")
        bound[name] = {
            "value": _finite(spec.get("value"), name),
            "unit": _optional_text(spec.get("unit"), f"{name} unit"),
        }
    return bound


def _conditions(conditions, parameters):
    if conditions is None:
        return []
    if not isinstance(conditions, list):
        raise QuizError("conditions must be a list")
    checked = []
    for condition in conditions:
        checked.append(_condition(condition, parameters))
    return checked


def _condition(condition, parameters):
    if not isinstance(condition, dict) or set(condition) != {"col", "op", "value"}:
        raise QuizError("condition must be {col, op, value}")
    col = condition["col"]
    if col not in parameters:
        raise QuizError(f"condition column {col} is not a declared parameter")
    value = condition["value"]
    if isinstance(value, dict):
        if set(value) != {"param"} or value["param"] not in parameters:
            raise QuizError("condition value param must name a declared parameter")
    else:
        _finite(value, "condition value")
    if not isinstance(condition["op"], str):
        raise QuizError("condition op must be text")
    return {"col": col, "op": condition["op"], "value": value}


def _compute(kind, compute, parameters):
    if not isinstance(compute, dict):
        raise QuizError("compute must be an object")
    if kind == "numeric":
        extra = set(compute) - {"expression", "call", "arguments", "select"}
        if extra:
            raise QuizError(f"unknown numeric compute keys: {sorted(extra)}")
        if ("expression" in compute) == ("call" in compute):
            raise QuizError("numeric compute needs exactly one of expression or call")
        if "expression" in compute:
            _parse_expr(compute["expression"], set(parameters) | {"pi"})
            return {"expression": compute["expression"]}
        call = compute["call"]
        if call not in _CALLS:
            raise QuizError(f"unsupported compute call {call}")
        arguments = compute.get("arguments")
        if not isinstance(arguments, dict) or not arguments:
            raise QuizError("compute call arguments must be a non-empty object")
        for key, value in arguments.items():
            if not isinstance(key, str) or not key.isidentifier():
                raise QuizError("compute argument names must be identifiers")
            if isinstance(value, dict):
                if set(value) != {"param"} or value["param"] not in parameters:
                    raise QuizError("compute argument param must name a declared parameter")
            else:
                _finite(value, key)
        select = compute.get("select")
        if select is not None and (not isinstance(select, str) or not select.isidentifier()):
            raise QuizError("compute select must be an identifier")
        return {"call": call, "arguments": arguments, "select": select}
    if kind == "boundary":
        extra = set(compute) - {"conditions", "ask"}
        if extra:
            raise QuizError(f"unknown boundary compute keys: {sorted(extra)}")
        ask = compute.get("ask", "all")
        if ask not in ("all", "any"):
            raise QuizError("boundary ask must be all or any")
        conditions = compute.get("conditions")
        if not isinstance(conditions, list) or not conditions:
            raise QuizError("boundary compute needs a non-empty conditions list")
        return {"ask": ask, "conditions": [_condition(item, parameters) for item in conditions]}
    extra = set(compute) - {"left", "right", "samples"}
    if extra:
        raise QuizError(f"unknown symbolic compute keys: {sorted(extra)}")
    names = set(parameters) | {"pi"}
    left = compute.get("left")
    right = compute.get("right")
    _parse_expr(left, names)
    _parse_expr(right, names)
    samples = compute.get("samples", [])
    if samples is None:
        samples = []
    if not isinstance(samples, list) or len(samples) > MAX_SAMPLES:
        raise QuizError("symbolic samples must be a list of at most 32 assignments")
    checked_samples = []
    for sample in samples:
        if not isinstance(sample, dict) or not sample:
            raise QuizError("each symbolic sample must be a non-empty object")
        row = {}
        for name, value in sample.items():
            if name not in parameters:
                raise QuizError(f"sample name {name} is not a declared parameter")
            row[name] = _finite(value, name)
        checked_samples.append(row)
    return {"left": left, "right": right, "samples": checked_samples}


def _tolerance(tolerance, *, required):
    if tolerance is None:
        if required:
            raise QuizError("numeric and symbolic problems need a tolerance")
        return None
    if not isinstance(tolerance, dict):
        raise QuizError("tolerance must be an object")
    extra = set(tolerance) - {"abs", "rel"}
    if extra:
        raise QuizError(f"unknown tolerance keys: {sorted(extra)}")
    absolute = _finite(tolerance.get("abs", 0.0), "tolerance abs")
    relative = _finite(tolerance.get("rel", 0.0), "tolerance rel")
    if absolute < 0 or relative < 0:
        raise QuizError("tolerance values must be >= 0")
    return {"abs": absolute, "rel": relative}


def _model_ref(model_ref):
    if model_ref is None:
        return None
    if not isinstance(model_ref, dict) or set(model_ref) != {"repository", "id"}:
        raise QuizError("model_ref must be {repository, id}")
    return {
        "repository": _text(model_ref.get("repository"), "model_ref repository"),
        "id": _text(model_ref.get("id"), "model_ref id"),
    }


def _require_conditions(facts, conditions):
    for condition in conditions:
        verdict = _check_condition(facts, condition)
        if verdict is not True:
            raise QuizError("bound parameters do not satisfy the declared conditions")


def _check_condition(facts, condition):
    value = condition["value"]
    if isinstance(value, dict):
        value = facts[value["param"]]
    try:
        return compare_condition(facts, {"col": condition["col"], "op": condition["op"], "value": value})
    except ConditionError as exc:
        raise QuizError(str(exc)) from exc


def _samples_from_facts(facts):
    return [{name: facts[name] for name in facts}]


def _expressions_agree(left, right, samples, tolerance):
    if not samples:
        raise QuizError("symbolic comparison needs at least one sample")
    for sample in samples:
        env = dict(sample)
        left_value = _finite(_eval_expr(left, env), "left value")
        right_value = _finite(_eval_expr(right, env), "right value")
        if not _within(left_value, right_value, tolerance):
            return False
    return True


def _eval_expr(expr, env):
    tree = _parse_expr(expr, set(env) | {"pi"})
    return _eval_node(tree, env)


def _parse_expr(expr, names):
    if not isinstance(expr, str) or not expr.strip() or len(expr) > MAX_EXPR:
        raise QuizError("expression is empty or too long")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise QuizError("expression is not valid") from exc
    _check_node(tree.body, names)
    return tree.body


def _check_node(node, names):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float) and not isinstance(node.value, bool):
        _finite(node.value, "expression constant")
        return
    if isinstance(node, ast.Name):
        if node.id not in names:
            raise QuizError(f"unknown name {node.id}")
        return
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        _check_node(node.operand, names)
        return
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        _check_node(node.left, names)
        _check_node(node.right, names)
        return
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        if node.keywords or len(node.args) != 1:
            raise QuizError("expression functions take one positional argument")
        _check_node(node.args[0], names)
        return
    raise QuizError("expression uses an unsupported form")


def _eval_node(node, env):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id == "pi":
            return math.pi
        if node.id not in env:
            raise QuizError(f"unknown name {node.id}")
        return env[node.id]
    if isinstance(node, ast.UnaryOp):
        value = _eval_node(node.operand, env)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, env)
        right = _eval_node(node.right, env)
        if isinstance(node.op, ast.Pow) and abs(right) > 12:
            raise QuizError("expression exponent is too large")
        try:
            return _BINOPS[type(node.op)](left, right)
        except ZeroDivisionError as exc:
            raise QuizError("expression divided by zero") from exc
    if isinstance(node, ast.Call):
        argument = _eval_node(node.args[0], env)
        try:
            return _FUNCS[node.func.id](argument)
        except ValueError as exc:
            raise QuizError(f"{node.func.id} rejected its argument") from exc
    raise QuizError("expression uses an unsupported form")


def _resolve_argument(value, facts):
    if isinstance(value, dict):
        return facts[value["param"]]
    return value


def _fill(text, facts):
    try:
        return text.format(**{name: _format_number(value, None) for name, value in facts.items()})
    except (KeyError, IndexError, ValueError) as exc:
        raise QuizError(f"text placeholder is not a bound parameter: {exc}") from exc


def _fill_optional(text, facts):
    return None if text is None else _fill(text, facts)


def _format_number(value, unit):
    number = float(value)
    if number.is_integer():
        text = str(int(number))
    else:
        text = format(number, ".12g")
    return text if not unit else f"{text} {unit}"


def _parse_number(submission):
    if type(submission) is bool:
        raise QuizError("numeric submission must be a finite number")
    if type(submission) in (int, float):
        return _finite(submission, "submission")
    if isinstance(submission, str):
        token = submission.strip().split()[0]
        try:
            return _finite(float(token), "submission")
        except ValueError as exc:
            raise QuizError("numeric submission must be a finite number") from exc
    raise QuizError("numeric submission must be a finite number")


def _within(actual, expected, tolerance):
    delta = abs(actual - expected)
    scale = max(abs(actual), abs(expected))
    return delta <= tolerance["abs"] or (scale > 0 and delta / scale <= tolerance["rel"])


def _choice_list(choices):
    if not isinstance(choices, list) or not (2 <= len(choices) <= MAX_CHOICES):
        raise QuizError("choices must be a list of 2 to 8 strings")
    checked = [_text(choice, "choice") for choice in choices]
    stripped = [choice.strip() for choice in checked]
    if len(set(stripped)) != len(stripped):
        raise QuizError("choices must be unique")
    return checked


def _text_list(values, name, limit):
    if not isinstance(values, list) or len(values) > limit:
        raise QuizError(f"{name} must be a list of at most {limit} strings")
    return [_text(value, name) for value in values]


def _optional_text(value, name):
    return None if value is None else _text(value, name)


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
        raise QuizError(f"{name} must be a non-empty string of at most {MAX_TEXT} characters")
    return value


def _ident(value, name):
    text = _text(value, name)
    if any(char.isspace() for char in text):
        raise QuizError(f"{name} must not contain whitespace")
    return text


def _finite(value, name):
    if type(value) is bool or type(value) not in (int, float):
        raise QuizError(f"{name} must be a finite real number")
    number = float(value)
    if not math.isfinite(number):
        raise QuizError(f"{name} must be a finite real number")
    return number if type(value) is float else value if type(value) is int else number


def _seed(seed):
    if type(seed) is bool or type(seed) is not int or seed < 0:
        raise QuizError("seed must be a non-negative integer")
    return seed


def _read_path(path):
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("validate", "generate", "grade", "study"))
    parser.add_argument("path", help="JSON or TOON document, or - for stdin")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--to", choices=("json", "toon"), default="json")
    parser.add_argument("--submission", help="learner answer for grade")
    args = parser.parse_args(argv)
    try:
        document = load_document(_read_path(args.path))
        if args.action == "validate":
            result = validate(document)
        elif args.action == "generate":
            result = generate(document, seed=args.seed)
        elif args.action == "study":
            result = study_block(document, seed=args.seed)
        else:
            item = document if document.get("schema") == ITEM_SCHEMA else generate(document, seed=args.seed)
            submission = args.submission
            if submission is not None and item["response"] == "choice" and submission.isdigit():
                submission = int(submission)
            elif submission is not None and item["response"] == "numeric":
                submission = _parse_number(submission)
            result = grade(item, submission)
        sys.stdout.write(dump_document(result, to=args.to))
        return 0
    except QuizError as exc:
        print(f"math_quiz: {exc}", file=sys.stderr)
        return 65


if __name__ == "__main__":
    raise SystemExit(main())
