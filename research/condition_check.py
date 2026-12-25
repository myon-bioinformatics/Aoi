"""Bounded -if and -iff checks for entrance-exam verification.

-if premise conclusion holds when every assignment that satisfies the
premise also satisfies the conclusion.
-iff left right holds when both sides are equal on every assignment.
Equality is exact for integers and booleans. Floats use a tight tolerance.
The expression language is intentionally small: arithmetic, comparisons,
and/or/not, and a short list of integer functions. It does not execute
arbitrary Python.
"""

from __future__ import annotations

import ast
import math
import operator
from math import comb, gcd


_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_CMP = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}
_FUNCS = {
    "abs": abs,
    "gcd": gcd,
    "comb": comb,
    "min": min,
    "max": max,
}
_MAX_ASSIGNMENTS = 200_000
_MAX_EXPR = 400


class ConditionError(ValueError):
    """The condition text or range is outside the checker."""


def parse_range(text: str) -> tuple[str, range]:
    name, sep, bounds = text.partition("=")
    if not sep or not name.isidentifier():
        raise ConditionError("range must look like n=1..20")
    start_text, dots, stop_text = bounds.partition("..")
    if dots != "..":
        raise ConditionError("range must look like n=1..20")
    try:
        start = int(start_text)
        stop = int(stop_text)
    except ValueError as exc:
        raise ConditionError("range bounds must be integers") from exc
    if stop < start:
        raise ConditionError("range stop must be at least the start")
    return name, range(start, stop + 1)


def assignments(ranges: list[str]) -> list[dict[str, int]]:
    parsed = [parse_range(item) for item in ranges]
    names = [name for name, _ in parsed]
    if len(set(names)) != len(names):
        raise ConditionError("each range name may appear once")
    rows = [{}]
    for name, values in parsed:
        rows = [dict(row, **{name: value}) for row in rows for value in values]
        if len(rows) > _MAX_ASSIGNMENTS:
            raise ConditionError("too many assignments")
    return rows or [{}]


def evaluate(expr: str, env: dict[str, int]):
    if not isinstance(expr, str) or not expr.strip() or len(expr) > _MAX_EXPR:
        raise ConditionError("expression is empty or too long")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise ConditionError("expression is not valid") from exc
    return _eval(tree.body, env)


def _eval(node, env):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, bool)):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise ConditionError(f"unknown name {node.id}")
        return env[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub, ast.Not)):
        value = _eval(node.operand, env)
        if isinstance(node.op, ast.Not):
            return not _truth(value)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval(node.left, env), _eval(node.right, env))
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        values = [_truth(_eval(item, env)) for item in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _CMP:
        left = _eval(node.left, env)
        right = _eval(node.comparators[0], env)
        return _CMP[type(node.ops[0])](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        if node.keywords:
            raise ConditionError("keyword arguments are not allowed")
        return _FUNCS[node.func.id](*[_eval(arg, env) for arg in node.args])
    raise ConditionError("expression uses an unsupported form")


def _truth(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    raise ConditionError("condition did not produce a truth value")


def same(left, right) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return _truth(left) == _truth(right)
    if isinstance(left, int) and isinstance(right, int):
        return left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return math.isclose(float(left), float(right), rel_tol=1e-12, abs_tol=1e-12)
    return left == right


def check_if(premise: str, conclusion: str, ranges: list[str]) -> dict:
    checked = 0
    for env in assignments(ranges):
        if not _truth(evaluate(premise, env)):
            continue
        checked += 1
        if not _truth(evaluate(conclusion, env)):
            return {"ok": False, "checked": checked, "counterexample": env}
    return {"ok": True, "checked": checked, "counterexample": None}


def check_iff(left: str, right: str, ranges: list[str]) -> dict:
    checked = 0
    for env in assignments(ranges):
        checked += 1
        if not same(evaluate(left, env), evaluate(right, env)):
            return {"ok": False, "checked": checked, "counterexample": env}
    return {"ok": True, "checked": checked, "counterexample": None}


def check_contra(premise: str, ranges: list[str]) -> dict:
    """Succeed when no assignment satisfies the premise.

    This is the bounded form of a contradiction: the assumed condition
    has no witness in the stated ranges.
    """
    checked = 0
    for env in assignments(ranges):
        checked += 1
        if _truth(evaluate(premise, env)):
            return {"ok": False, "checked": checked, "counterexample": env}
    return {"ok": True, "checked": checked, "counterexample": None}


def check_induct(claim: str, var: str, start: int, stop: int) -> dict:
    """Check the base case and the step claim(n) implies claim(n+1)."""
    if not var.isidentifier():
        raise ConditionError("induction variable must be a name")
    if stop < start:
        raise ConditionError("induction stop must be at least the start")
    if not _truth(evaluate(claim, {var: start})):
        return {"ok": False, "checked": 1, "counterexample": {var: start, "phase": "base"}}
    checked = 1
    for value in range(start, stop):
        checked += 1
        if _truth(evaluate(claim, {var: value})) and not _truth(evaluate(claim, {var: value + 1})):
            return {"ok": False, "checked": checked, "counterexample": {var: value, "phase": "step"}}
        # The claim itself must hold at the next index, which is the induction conclusion.
        if not _truth(evaluate(claim, {var: value + 1})):
            return {"ok": False, "checked": checked, "counterexample": {var: value + 1, "phase": "claim"}}
    return {"ok": True, "checked": checked, "counterexample": None}
