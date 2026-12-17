"""Turn a captured argparse help surface into a bounded math proposition.

Aoi owns this evidence projection; OLNM launches tools, cli_args captures the
process, and math_buff/PythDRagoras evaluate the resulting collection condition.
This is not a general CLI parser, intent detector, or command executor.
"""
from __future__ import annotations

import hashlib
import json
import re

_MAX_HELP_BYTES = 32768
_MAX_OPTIONS = 128
_LONG_OPTION = re.compile(r"--[A-Za-z0-9][A-Za-z0-9_-]*\Z")


def _option_rows(stdout, usage):
    lines = stdout.splitlines()
    if not lines or not (lines[0] == "usage: " + usage
                         or lines[0].startswith("usage: " + usage + " ")):
        raise ValueError("help usage does not match the requested surface")
    headings = [i for i, line in enumerate(lines) if line in ("options:", "optional arguments:")]
    if len(headings) != 1:
        raise ValueError("expected one recognized argparse options section")
    rows = {}
    active = []
    for line in lines[headings[0] + 1:]:
        if line and not line[0].isspace():
            break
        if not line.startswith("  -"):
            if line.startswith("    ") and active:
                for name in active:
                    rows[name]["description"] += " " + line.strip()
            continue  # wrapped prose, positional arguments and epilog are not declarations
        parts = re.split(r"\s{2,}", line[2:], maxsplit=1)
        declaration = parts[0]
        active = []
        for part in declaration.split(", "):
            tokens = part.split()
            if tokens and _LONG_OPTION.fullmatch(tokens[0]):
                name = tokens[0]
                active.append(name)
                rows[name] = {"syntax": part, "description": parts[1] if len(parts) > 1 else ""}
    if "--help" not in rows or len(rows) > _MAX_OPTIONS:
        raise ValueError("unsupported or incomplete argparse option surface")
    return {name: {**rows[name], "description": rows[name]["description"].strip()}
            for name in sorted(rows)}


def _options(stdout, usage):
    return list(_option_rows(stdout, usage))


def option_cards(**observation):
    """Project actual declaration syntax and positional prose; no semantic inference."""
    compiled = compile_help(**observation)
    return {"scope": compiled["request"]["scope"], "help_sha256": compiled["help_sha256"],
            "options": _option_rows(observation["stdout"], observation["usage"])}


def compile_help(*, id, scope, argv, usage, stdout, exit_code, complete, required_options):
    """Build a collection.contains_all request from observed help, not from prose.

    Caller reports the argv, capture completeness and provenance scope. The
    returned hash binds the supplied text and command; it does not authenticate
    the capture. False means not declared in that surface, not unsupported.
    """
    if (type(id) is not str or not id.strip() or len(id) > 256
            or type(scope) is not str or not scope.strip() or len(scope) > 1024
            or type(argv) is not list or not 2 <= len(argv) <= 32
            or any(type(arg) is not str or not arg or len(arg) > 1024 for arg in argv)
            or argv[-1] != "--help" or type(usage) is not str or not usage.strip()
            or "\n" in usage or "\r" in usage or len(usage) > 1024):
        raise ValueError("expected bounded argv ending in --help and explicit usage/scope")
    if type(exit_code) is not int or exit_code != 0 or complete is not True:
        raise ValueError("help capture must be successful and complete")
    if (type(stdout) is not str or not stdout.endswith("\n")
            or len(stdout.encode("utf-8")) > _MAX_HELP_BYTES):
        raise ValueError("expected bounded complete help text")
    if (type(required_options) is not list or not 1 <= len(required_options) <= _MAX_OPTIONS
            or any(type(option) is not str or len(option) > 128 or not _LONG_OPTION.fullmatch(option)
                   for option in required_options)
            or len(set(required_options)) != len(required_options)):
        raise ValueError("required_options must be a nonempty unique set of long option names")
    declared = _options(stdout, usage)
    help_sha = hashlib.sha256(stdout.encode("utf-8")).hexdigest()
    identity = json.dumps([argv, usage, help_sha], ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")
    request = dict(id=id, scope=scope + "/help/" + hashlib.sha256(identity).hexdigest(),
                   capability="collection.condition",
                   arguments={"facts": {"declared_options": declared},
                              "condition": {"col": "declared_options", "op": "contains_all",
                                            "value": sorted(required_options)}})
    return {"request": request, "argv": list(argv), "usage": usage,
            "help_sha256": help_sha, "declared_options": declared,
            "statement": "All required long options are declared in the captured help surface.",
            "scope_verified": False}
