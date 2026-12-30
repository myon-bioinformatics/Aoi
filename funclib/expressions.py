"""Bounded real expressions and inclusive samples (stdlib only).

An expression is a finite number, a name, or a one-key operation. Text is
never executed. Sine and cosine come from ``triglib.angle_to_trig``.
Undefined points stay missing; they are not replaced.
"""

from __future__ import annotations

import math
import unicodedata

from triglib import angle_to_trig

MAX_STEPS = 240
MAX_DEPTH = 16
MAX_NODES = 128
MAX_NAME = 32
_FUNCTIONS = frozenset(("sin", "cos", "tan", "exp", "log", "log1p", "sqrt", "abs"))
_BINARY = frozenset(("+", "-", "*", "/", "^", "frac"))
_CONSTANTS = {"pi": math.pi, "e": math.e}

MAX_FORMULA = 240

__all__ = (
    "MAX_STEPS",
    "evaluate_expression",
    "formula_variable",
    "parse_formula",
    "sample_expression",
    "sample_named_function",
)


class _Undefined(Exception):
    """The expression has no real value at this binding."""


def _finite(value, name):
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def _grid(start, stop, steps):
    start = _finite(start, "start")
    stop = _finite(stop, "stop")
    if type(steps) is not int or not 1 <= steps <= MAX_STEPS:
        raise ValueError(f"steps must be an integer in 1..{MAX_STEPS}")
    if start == stop:
        raise ValueError("start and stop must differ")
    abscissa = [start + (stop - start) * index / steps for index in range(steps + 1)]
    abscissa[0] = start
    abscissa[-1] = stop
    if not all(math.isfinite(value) for value in abscissa):
        raise ValueError("sample grid must stay finite")
    return abscissa


def _greek_letter(char):
    """Greek capital and small letters, including letter variants such as ϑ."""
    if unicodedata.category(char) not in ("Lu", "Ll"):
        return False
    try:
        return unicodedata.name(char).startswith("GREEK ")
    except ValueError:
        return False


def _name_start(char):
    return char == "_" or "A" <= char <= "Z" or "a" <= char <= "z" or _greek_letter(char)


def _identifier(value):
    if (type(value) is not str or not 1 <= len(value) <= MAX_NAME
            or not _name_start(value[0])
            or not all(_name_start(char) or "0" <= char <= "9" for char in value[1:])):
        raise ValueError("expression name must be an identifier")
    return value


def _children(argument, count=None):
    if type(argument) not in (list, tuple) or not argument:
        raise ValueError("operation requires child expressions")
    if count is not None and len(argument) != count:
        raise ValueError("incorrect operation child count")
    if count is None and len(argument) < 2:
        raise ValueError("operation requires at least two children")
    return argument


def _check(spec, depth, budget):
    if depth > MAX_DEPTH or budget[0] <= 0:
        raise ValueError("expression structural limit exceeded")
    budget[0] -= 1
    if type(spec) in (int, float):
        _finite(spec, "expression")
        return
    if type(spec) is str:
        _identifier(spec)
        return
    if type(spec) is not dict or len(spec) != 1:
        raise ValueError("expression requires a scalar or one operation")
    name, argument = next(iter(spec.items()))
    if type(name) is not str:
        raise ValueError("expression operation must be a name")
    if name in _FUNCTIONS or name == "neg":
        _check(argument, depth + 1, budget)
        return
    if name in _BINARY:
        for child in _children(argument, 2):
            _check(child, depth + 1, budget)
        return
    if name in ("sum", "product"):
        for child in _children(argument):
            _check(child, depth + 1, budget)
        return
    raise ValueError("unsupported expression operation")


def _number(value):
    if not math.isfinite(value):
        raise _Undefined
    return float(value)


def _apply(name, values):
    if name == "sin":
        return angle_to_trig(theta=values[0])["sin"]
    if name == "cos":
        return angle_to_trig(theta=values[0])["cos"]
    if name == "tan":
        pair = angle_to_trig(theta=values[0])
        if pair["cos"] == 0.0:
            raise _Undefined
        return _number(pair["sin"] / pair["cos"])
    if name == "exp":
        try:
            return _number(math.exp(values[0]))
        except OverflowError as exc:
            raise _Undefined from exc
    if name == "log":
        if values[0] <= 0.0:
            raise _Undefined
        return math.log(values[0])
    if name == "log1p":
        if values[0] <= -1.0:
            raise _Undefined
        return math.log1p(values[0])
    if name == "sqrt":
        if values[0] < 0.0:
            raise _Undefined
        return math.sqrt(values[0])
    if name == "abs":
        return abs(values[0])
    if name == "neg":
        return -values[0]
    if name in ("+", "sum"):
        try:
            return _number(math.fsum(values))
        except OverflowError as exc:
            raise _Undefined from exc
    if name == "*":
        product = 1.0
        for value in values:
            product *= value
        return _number(product)
    if name == "product":
        return _apply("*", values)
    left, right = values
    if name == "-":
        return _number(left - right)
    if name in ("/", "frac"):
        if right == 0.0:
            raise _Undefined
        return _number(left / right)
    if name == "^":
        if left < 0.0 and not float(right).is_integer():
            raise _Undefined
        try:
            return _number(left ** right)
        except (OverflowError, ValueError, ZeroDivisionError) as exc:
            raise _Undefined from exc
    raise ValueError("unsupported expression operation")


def _evaluate(spec, bindings):
    if type(spec) in (int, float):
        return _finite(spec, "expression")
    if type(spec) is str:
        if spec in bindings:
            return bindings[spec]
        if spec in _CONSTANTS:
            return _CONSTANTS[spec]
        raise ValueError(f"unbound name: {spec}")
    name, argument = next(iter(spec.items()))
    if name in _FUNCTIONS or name == "neg":
        return _apply(name, (_evaluate(argument, bindings),))
    children = argument if name in ("sum", "product") or name in _BINARY else None
    if children is None:
        raise ValueError("unsupported expression operation")
    return _apply(name, tuple(_evaluate(child, bindings) for child in children))


def evaluate_expression(spec, bindings=None):
    """Return the real value of one expression, or raise if it is undefined."""
    if bindings is None:
        bindings = {}
    if type(bindings) is not dict:
        raise ValueError("bindings must be an object")
    bound = {_identifier(name): _finite(value, name) for name, value in bindings.items()}
    _check(spec, 1, [MAX_NODES])
    try:
        return _evaluate(spec, bound)
    except _Undefined as exc:
        raise ValueError("expression is undefined") from exc


def _sample(spec, variable, start, stop, steps):
    variable = _identifier(variable)
    _check(spec, 1, [MAX_NODES])
    abscissa = _grid(start, stop, steps)
    ordinates = []
    for value in abscissa:
        try:
            ordinates.append(_evaluate(spec, {variable: value}))
        except _Undefined:
            ordinates.append(None)
    return abscissa, ordinates


def sample_named_function(name, *, variable="x", start, stop, steps):
    """Sample one named real function of ``variable``."""
    if name not in _FUNCTIONS:
        raise ValueError("unknown function")
    abscissa, ordinates = _sample({name: variable}, variable, start, stop, steps)
    return {
        "schema": "aoi-function-samples/1",
        "function": name,
        "variable": variable,
        "steps": steps,
        "x": abscissa,
        "y": ordinates,
    }


def parse_formula(text):
    """Read one short formula into the expression tree. Text is never executed."""
    if type(text) is not str or not text.strip() or len(text) > MAX_FORMULA:
        raise ValueError("formula must be short text")
    if any(ord(char) < 32 for char in text):
        raise ValueError("formula must be short text")
    parser = _Formula(text)
    tree = parser.expression()
    parser.skip()
    if parser.index != len(text):
        raise ValueError("formula has trailing text")
    _check(tree, 1, [MAX_NODES])
    return tree


def formula_variable(spec):
    """Return the one free name in a formula, or ``None`` when it is constant."""
    names = []

    def walk(node):
        if type(node) is str:
            if node not in _CONSTANTS and node not in names:
                names.append(node)
            return
        if type(node) in (int, float):
            return
        if type(node) is dict and len(node) == 1:
            argument = next(iter(node.values()))
            if type(argument) in (list, tuple):
                for child in argument:
                    walk(child)
            else:
                walk(argument)
            return
        raise ValueError("formula must be an expression")

    walk(spec)
    if len(names) > 1:
        raise ValueError("formula must use one variable")
    return names[0] if names else None


class _Formula:
    """Bounded reader for the same operations the expression tree already allows."""

    def __init__(self, text):
        self.text = text
        self.index = 0

    def skip(self):
        while self.index < len(self.text) and self.text[self.index] == " ":
            self.index += 1

    def expression(self):
        node = self.term()
        while True:
            self.skip()
            if self.index < len(self.text) and self.text[self.index] in "+-":
                op = self.text[self.index]
                self.index += 1
                node = {op: [node, self.term()]}
            else:
                return node

    def term(self):
        node = self.unary()
        while True:
            self.skip()
            if self.index < len(self.text) and self.text[self.index] in "*/":
                op = self.text[self.index]
                self.index += 1
                node = {op: [node, self.unary()]}
            else:
                return node

    def power(self):
        node = self.primary()
        self.skip()
        if self.index < len(self.text) and self.text[self.index] == "^":
            self.index += 1
            return {"^": [node, self.unary()]}
        return node

    def unary(self):
        self.skip()
        if self.index < len(self.text) and self.text[self.index] == "-":
            self.index += 1
            return {"neg": self.unary()}
        if self.index < len(self.text) and self.text[self.index] == "+":
            self.index += 1
            return self.unary()
        return self.power()

    def primary(self):
        self.skip()
        if self.index >= len(self.text):
            raise ValueError("formula ended early")
        char = self.text[self.index]
        if char == "(":
            self.index += 1
            node = self.expression()
            self.skip()
            if self.index >= len(self.text) or self.text[self.index] != ")":
                raise ValueError("formula parenthesis is not closed")
            self.index += 1
            return node
        if char.isdigit() or char == ".":
            return self.number()
        if _name_start(char):
            name = self.name()
            self.skip()
            if self.index < len(self.text) and self.text[self.index] == "(":
                if name not in _FUNCTIONS:
                    raise ValueError("unknown function")
                self.index += 1
                argument = self.expression()
                self.skip()
                if self.index >= len(self.text) or self.text[self.index] != ")":
                    raise ValueError("formula parenthesis is not closed")
                self.index += 1
                return {name: argument}
            return name
        raise ValueError("formula has an unsupported character")

    def number(self):
        start = self.index
        seen_digit = False
        seen_dot = False
        while self.index < len(self.text):
            char = self.text[self.index]
            if char.isdigit():
                seen_digit = True
                self.index += 1
            elif char == "." and not seen_dot:
                seen_dot = True
                self.index += 1
            else:
                break
        if not seen_digit:
            raise ValueError("formula number is incomplete")
        return _finite(float(self.text[start:self.index]), "formula")

    def name(self):
        start = self.index
        self.index += 1
        while self.index < len(self.text):
            char = self.text[self.index]
            if _name_start(char) or "0" <= char <= "9":
                self.index += 1
            else:
                break
        return _identifier(self.text[start:self.index])


def sample_expression(spec, *, variable="x", start, stop, steps):
    """Sample one expression of ``variable`` on an inclusive grid."""
    abscissa, ordinates = _sample(spec, variable, start, stop, steps)
    return {
        "schema": "aoi-function-samples/1",
        "expression": spec,
        "variable": variable,
        "steps": steps,
        "x": abscissa,
        "y": ordinates,
    }
