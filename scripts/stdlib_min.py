"""stdlib_min: 標準ライブラリだけの代わり（*_min.py）で Aoi の本物のコードを動かし、使う面を数える実験の入口。

  python scripts/stdlib_min.py COMMAND [ARGS...]   # COMMAND の説明は各関数

"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.machinery
import importlib.util
import inspect
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import threading
import tomllib
import traceback
import types
from collections import Counter, defaultdict
from fnmatch import fnmatchcase
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


# ==== 共通


def survey_files(root: Path, skip: set[str], *, include=("*.py",)):
    """Use the pinned xprobe scanner; incomplete discovery cannot certify a survey."""
    checkout = Path(__file__).resolve().parents[1]
    if str(checkout) not in sys.path:
        sys.path.insert(0, str(checkout))
    from aoi_paths import load_cli_args

    probe = load_cli_args().load_vendored("aoi_stdlib_xprobe", checkout / "vendor/xprobe.py")
    report = probe.discover_files(root, include=include, exclude_dirs=sorted(skip),
                                  include_hidden=True, max_files=100_000)
    if report["truncated"] or report["errors"] or report["skipped"]:
        raise ValueError("incomplete survey file discovery: "
                         f"errors={len(report['errors'])}, skipped={len(report['skipped'])}, "
                         f"truncated={report['truncated']}")
    return sorted(root / path for path in report["files"])


def inject(name: str, filename: Path) -> None:
    """標準ライブラリだけの代わり（filename）を、本物の name として sys.modules に置く。"""
    spec = importlib.util.spec_from_file_location(name, filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)


# ==== survey

SURVEY_DOC = """Count third-party imports across Aoi and its child subtrees.

Standard library only. The count is static: ``import`` / ``from`` and string
literals passed to ``importlib.import_module`` or ``__import__``. Attribute
uses are ``alias.attr`` chains and names brought in with ``from pkg import``.
Methods on values (``frame.height``, ``series.to_list()``, ``a > b``) are not
visible here; ``scripts/stdlib_min.py trace-surface`` records those from a live run.

    python scripts/stdlib_min.py survey
    python scripts/stdlib_min.py survey --json docs/evidence/third-party-survey.json
    python scripts/stdlib_min.py survey --check docs/evidence/third-party-survey.json

A name is third-party when it is not in the standard library and either it is
declared in a pyproject/requirements file, or no project file or directory has
that name. Declared dependencies win over a same-named project file
(``vendor/markdown.py`` is not the PyPI package ``markdown``).

Python 3.12+ parses PEP 701 f-strings directly. Invalid source is recorded
as unparsed without rewriting its syntax.
"""

ROOT = Path(__file__).resolve().parents[1]
SKIP_PARTS = {".venv", ".git", ".test-deps", "node_modules", "__pycache__", "build", ".cdn-cache", ".deps"}
# Harnesses import the packages on purpose. Leave them out of the inventory so
# the counts stay the product tree, not the measurement scripts.
# scripts/stdlib_min.py holds the study's own commands (survey, trace-surface,
# trace-drivers) and the sibling experiments merged with it (#91 selectolax /
# httpx / coverage and the polars_min overlap run). #92 polars_min keeps its own files.
SKIP_FILES = {
    "scripts/stdlib_min.py",
    "scripts/shrink_polars.py",
    "tests/test_survey_third_party.py",
    "tests/test_shrink_polars.py",
    "tests/test_third_party_min.py",
}
REQ_NAME = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)")
SCHEMA = 1


def norm(name: str) -> str:
    return name.lower().replace("-", "_")


def project_names(root: Path) -> set[str]:
    """File stems and directory names that a local import could refer to."""
    names = set()
    for _, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if name not in SKIP_PARTS]
        names.update(Path(name).stem if Path(name).suffix == ".py" else name for name in dirs)
        names.update(Path(name).stem for name in files if Path(name).suffix == ".py")
    return names


def _dep_list(text: str) -> list[str]:
    # PEP 735 `{include-group = "..."}` tables are not requirement strings.
    if not isinstance(text, str):
        return []
    names = []
    for line in text.splitlines():
        body = line.split("#", 1)[0].strip()
        if not body:
            continue
        body = body.split(";", 1)[0].strip().strip("\"'")
        match = REQ_NAME.match(body)
        if match:
            names.append(match.group(1))
    return names


def declared_dependencies(root: Path, paths: list[Path]) -> dict[str, list[dict]]:
    """Normalized distribution name -> where it was declared."""
    found: dict[str, list[dict]] = {}

    def add(name: str, file: str, kind: str) -> None:
        found.setdefault(norm(name), []).append({"file": file, "kind": kind, "name": name})

    for path in (p for p in paths if p.name == "pyproject.toml"):
        rel = path.relative_to(root)
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError:
            continue
        project = data.get("project") or {}
        rel_s = rel.as_posix()
        for spec in project.get("dependencies") or []:
            for name in _dep_list(spec):
                add(name, rel_s, "runtime")
        for group, specs in (data.get("dependency-groups") or {}).items():
            for spec in specs or []:
                for name in _dep_list(spec):
                    add(name, rel_s, f"group:{group}")
        for group, specs in (project.get("optional-dependencies") or {}).items():
            for spec in specs or []:
                for name in _dep_list(spec):
                    add(name, rel_s, f"optional:{group}")
    for path in (p for p in paths if fnmatchcase(p.name, "*requirements*.txt")):
        rel = path.relative_to(root)
        for name in _dep_list(path.read_text(encoding="utf-8")):
            add(name, rel.as_posix(), "requirements")
    return found


def _walk_with_parents(tree: ast.AST):
    """Yield breadth-first nodes while tagging parents for later resolution."""
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            child._parent = node  # type: ignore[attr-defined]
        yield node


def _attr_chain(node: ast.AST) -> list[str] | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return [node.id, *reversed(parts)]
    return None


def _import_inventory(tree: ast.AST) -> tuple[dict[str, tuple[str, str]], dict[str, tuple[str, str]], Counter, dict[str, list[int]], list[ast.Attribute | ast.Name]]:
    """Collect imports, dynamic observations and unresolved use sites in one walk.

    ``import numpy.linalg as la`` maps ``la`` to ``("numpy", "linalg")``.
    ``from numpy.linalg import svd`` maps ``svd`` to ``("numpy", "linalg.svd")``.
    """
    modules: dict[str, tuple[str, str]] = {}
    names: dict[str, tuple[str, str]] = {}
    tops: Counter = Counter()
    dynamic: dict[str, list[int]] = defaultdict(list)
    references: list[ast.Attribute | ast.Name] = []
    for node in _walk_with_parents(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                tops[top] += 1
                rest = alias.name[len(top) + 1:]
                if alias.asname:
                    modules[alias.asname] = (top, rest)
                else:
                    modules[top] = (top, "")
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            top = node.module.split(".", 1)[0]
            tops[top] += 1
            rest = node.module[len(top) + 1:]
            for alias in node.names:
                if alias.name == "*":
                    continue
                full = f"{rest}.{alias.name}" if rest else alias.name
                names[alias.asname or alias.name] = (top, full)
        elif isinstance(node, ast.Call) and node.args:
            func = node.func
            is_dynamic = (isinstance(func, ast.Name) and func.id == "__import__") or (
                isinstance(func, ast.Attribute) and func.attr == "import_module"
            )
            if not is_dynamic:
                continue
            arg = node.args[0]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value:
                dynamic[arg.value.split(".", 1)[0]].append(node.lineno)
            else:
                dynamic["*"].append(node.lineno)
        elif isinstance(node, (ast.Attribute, ast.Name)) and not isinstance(getattr(node, "_parent", None), ast.Attribute):
            references.append(node)
    return modules, names, tops, dynamic, references


def survey__uses(references: list[ast.Attribute | ast.Name], modules: dict[str, tuple[str, str]], names: dict[str, tuple[str, str]]) -> dict[str, Counter]:
    # Resolve only after the full import pass, including aliases declared later.
    found: dict[str, Counter] = {}
    for node in references:
        if isinstance(node, ast.Attribute):
            chain = _attr_chain(node)
            if not chain or chain[0] not in modules or len(chain) < 2:
                continue
            top, prefix = modules[chain[0]]
            attrs = ".".join(part for part in (prefix, *chain[1:]) if part)
            found.setdefault(top, Counter())[attrs] += 1
        elif node.id in names:
            # ``from pkg import name`` counts when ``name`` is used, not when it is only stored.
            if isinstance(getattr(node, "_parent", None), ast.alias):
                continue
            top, full = names[node.id]
            found.setdefault(top, Counter())[full] += 1
    return found


def tree_of(rel: Path) -> str:
    return rel.parts[0] if len(rel.parts) > 1 else "aoi"


def selected_files(root: Path, matches=(), excludes=(), *, paths=None) -> list[Path]:
    """Select eligible sources by root-relative POSIX glob; excludes win."""
    if not root.is_dir():
        raise ValueError(f"not a directory: {root}")
    if any(not pattern.strip() for pattern in (*matches, *excludes)):
        raise ValueError("patterns must not be empty")
    if paths is None:
        paths = survey_files(root, SKIP_PARTS)
    paths = [p for p in paths if p.name.endswith(".py") and p.is_file()
             and p.relative_to(root).as_posix() not in SKIP_FILES
             if (not matches or any(fnmatchcase(p.relative_to(root).as_posix(), pat)
                                    for pat in matches))
             and not any(fnmatchcase(p.relative_to(root).as_posix(), pat)
                         for pat in excludes)]
    if not paths and (matches or excludes):
        raise ValueError("no eligible Python sources selected")
    return paths


def survey_survey(root: Path = ROOT, *, matches=(), excludes=()) -> dict:
    if not root.is_dir():
        raise ValueError(f"not a directory: {root}")
    discovered = survey_files(root, SKIP_PARTS, include=("*.py", "pyproject.toml", "*requirements*.txt"))
    paths = selected_files(root, matches, excludes, paths=discovered)
    declared = declared_dependencies(root, discovered)
    declared_norms = set(declared)
    stems = project_names(root)
    stdlib = sys.stdlib_module_names
    sites = []
    unparsed = []
    nonliteral = []
    for path in paths:
        rel = path.relative_to(root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), rel)
        except SyntaxError:
            unparsed.append(rel)
            continue
        modules, names, imports, dynamic, references = _import_inventory(tree)
        uses = survey__uses(references, modules, names)
        for line in dynamic.pop("*", []):
            nonliteral.append({"file": rel, "line": line})
        tops = set(imports) | set(uses) | dynamic.keys()
        for top in sorted(tops):
            kind = "stdlib" if top in stdlib else (
                "third_party" if norm(top) in declared_norms or top not in stems else "local"
            )
            if kind != "third_party":
                continue
            attrs = uses.get(top, Counter())
            sites.append({
                "file": rel,
                "tree": tree_of(Path(rel)),
                "package": top,
                "import_sites": imports.get(top, 0),
                "dynamic_lines": dynamic.get(top, []),
                "attributes": dict(sorted(attrs.items())),
            })
    result = {
        "schema": SCHEMA,
        "packages": _rollup(sites, declared),
        "declared_without_imports": _undeclared_unused(declared, sites),
        "dynamic_nonliteral": nonliteral,
        "unparsed": unparsed,
        "sites": sites,
    }
    if matches or excludes:
        result["selection"] = {"match": list(matches), "exclude": list(excludes),
                               "files": len(paths), "context": "whole_root",
                               "declared_without_imports_scope": "selected_sources"}
    return result


def _undeclared_unused(declared: dict, sites: list[dict]) -> list[dict]:
    used = {norm(site["package"]) for site in sites}
    rows = []
    for key in sorted(set(declared) - used):
        rows.append({"name": key, "declared": declared[key]})
    return rows


def _rollup(sites: list[dict], declared: dict) -> dict:
    packages: dict[str, dict] = {}
    for site in sites:
        pkg = packages.setdefault(site["package"], {
            "import_sites": 0,
            "dynamic_import_sites": 0,
            "attribute_uses": 0,
            "attributes": Counter(),
            "files": set(),
            "by_tree": {},
        })
        pkg["import_sites"] += site["import_sites"]
        pkg["dynamic_import_sites"] += len(site["dynamic_lines"])
        pkg["files"].add(site["file"])
        attrs = Counter(site["attributes"])
        pkg["attributes"] += attrs
        pkg["attribute_uses"] += sum(attrs.values())
        tree = pkg["by_tree"].setdefault(site["tree"], {
            "import_sites": 0, "dynamic_import_sites": 0, "attribute_uses": 0,
            "attributes": Counter(), "files": set(),
        })
        tree["import_sites"] += site["import_sites"]
        tree["dynamic_import_sites"] += len(site["dynamic_lines"])
        tree["attribute_uses"] += sum(attrs.values())
        tree["attributes"] += attrs
        tree["files"].add(site["file"])
    out = {}
    for name in sorted(packages):
        pkg = packages[name]
        out[name] = {
            "attribute_uses": pkg["attribute_uses"],
            "attributes": dict(sorted(pkg["attributes"].items())),
            "by_tree": {
                tree: {
                    "attribute_uses": row["attribute_uses"],
                    "attributes": dict(sorted(row["attributes"].items())),
                    "dynamic_import_sites": row["dynamic_import_sites"],
                    "files": len(row["files"]),
                    "import_sites": row["import_sites"],
                }
                for tree, row in sorted(pkg["by_tree"].items())
            },
            "declared": declared.get(norm(name), []),
            "distinct_attributes": len(pkg["attributes"]),
            "dynamic_import_sites": pkg["dynamic_import_sites"],
            "files": len(pkg["files"]),
            "import_sites": pkg["import_sites"],
        }
    return out


def dumps(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def render(data: dict) -> str:
    lines = []
    for name, pkg in data["packages"].items():
        lines.append(
            f"{name}: files={pkg['files']} import_sites={pkg['import_sites']} "
            f"dynamic={pkg['dynamic_import_sites']} attr_uses={pkg['attribute_uses']} "
            f"names={pkg['distinct_attributes']}"
        )
        trees = ", ".join(
            f"{tree} files={row['files']} uses={row['attribute_uses']}"
            for tree, row in pkg["by_tree"].items()
        )
        lines.append(f"  trees: {trees}")
        top = ", ".join(f"{key}×{pkg['attributes'][key]}" for key in list(pkg["attributes"])[:12])
        if top:
            lines.append(f"  attrs: {top}")
    if data["declared_without_imports"]:
        lines.append("declared but never imported: " + ", ".join(row["name"] for row in data["declared_without_imports"]))
    if data["dynamic_nonliteral"]:
        lines.append(f"non-literal import_module/__import__: {len(data['dynamic_nonliteral'])}")
    if data["unparsed"]:
        lines.append("unparsed: " + ", ".join(data["unparsed"]))
    if "selection" in data:
        lines.insert(0, f"selected sources: {data['selection']['files']} (declarations and local names: whole root)")
        lines = [line.replace("declared but never imported:", "declared but not imported in selected sources:") for line in lines]
    return "\n".join(lines)


def survey(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=SURVEY_DOC.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", type=Path, help="write the inventory")
    parser.add_argument("--check", type=Path, help="fail if this file differs from a fresh survey")
    parser.add_argument("--match", action="append", default=[], help="root-relative POSIX glob (repeat: OR; * includes /)")
    parser.add_argument("--exclude", action="append", default=[], help="exclude glob (repeat: OR; overrides --match)")
    parser.add_argument("--list", action="store_true", help="print selected source paths as JSON without reading source or declarations")
    args = parser.parse_args(argv)
    if args.list and (args.json or args.check):
        parser.error("--list cannot be combined with --json or --check")
    try:
        if args.list:
            print(json.dumps([p.relative_to(args.root).as_posix()
                              for p in selected_files(args.root, args.match, args.exclude)], indent=2))
            return 0
        data = survey_survey(args.root, matches=args.match, excludes=args.exclude)
    except (ValueError, OSError) as error:
        print(f"survey: {error}", file=sys.stderr)
        return 2
    text = dumps(data)
    if args.check:
        current = args.check.read_text(encoding="utf-8") if args.check.exists() else ""
        if current != text:
            print(f"{args.check} is stale. Re-run with --json {args.check}", file=sys.stderr)
            return 1
        print(f"{args.check} ok ({len(data['packages'])} packages)")
        return 0
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text, encoding="utf-8")
        print(f"wrote {args.json}")
    print(render(data))
    return 0


# ==== trace-surface

TRACE_SURFACE_DOC = """Run a command with a third-party import blocked, stubbed, or wrapped.

AST surveys only see ``pkg.attr`` written on the import alias. This tool runs
the real call and records what that survey cannot see.

absent
    A meta-path finder raises ``ModuleNotFoundError`` for the package and its
    submodules. The traceback is the same import failure a missing wheel gives.
stub
    ``import pkg`` succeeds. Every attribute is another stub. The first
    operation that needs a real value (truth, length, iteration, a number)
    raises ``StubGap``. The events are the prefix of the surface; the
    traceback is the first hole.
wrap
    The installed package is delegated to. Attribute access is logged only
    when the nearest caller outside this file is project code, and only
    objects that belong to the package stay wrapped. The command can finish.
    Names logged here but absent from ``survey_third_party.py`` are the ones
    the AST missed (methods and operators on returned objects).

    python scripts/stdlib_min.py trace-surface collect --out docs/evidence/trace-surfaces.json

``--apply`` is the in-process hook used by the commands above. Exit status of
``wrap`` is the command's status. ``absent`` and ``stub`` exit 0 when they
captured a traceback.
"""
TOOL = Path(__file__).resolve()

# Live observations only. Retired DRAgoWing native traces are archived in the report.
COLLECT = [
    ("wrap", "numpy", "suggest_index"),
    ("wrap", "numpy", "littlebit_svd"),
    ("absent", "selectolax", "selectolax_css"),
    ("stub", "selectolax", "selectolax_css"),
    ("wrap", "selectolax", "selectolax_css"),
    ("absent", "httpx", "httpx_get"),
    ("stub", "httpx", "httpx_get"),
    ("wrap", "httpx", "httpx_get"),
    ("absent", "ortools", "ortools_import"),
    ("stub", "ortools", "ortools_import"),
    ("absent", "pandas", "pandas_surface"),
    ("stub", "pandas", "pandas_surface"),
]


class StubGap(TypeError):
    """The stub proxy was asked for a real value."""


class Log:
    def __init__(self, package: str, root: Path):
        self.package = package
        self.root = str(root)
        self.counts: Counter = Counter()
        self.first: list[dict] = []
        self._seen: set[tuple] = set()

    def project_caller(self) -> str | None:
        """Nearest frame that is neither this tool nor an import bootstrap."""
        frame = sys._getframe(1)
        while frame is not None:
            filename = frame.f_code.co_filename
            if frame.f_globals is globals() or filename.startswith("<"):
                frame = frame.f_back
                continue
            if filename.startswith(self.root) and "site-packages" not in filename:
                rel = os.path.relpath(filename, self.root)
                return f"{rel}:{frame.f_lineno}"
            return None
        return None

    def record(self, op: str, qual: str, name: str) -> None:
        where = self.project_caller()
        if where is None:
            return
        key = (op, qual, name)
        self.counts[key] += 1
        if key in self._seen:
            return
        self._seen.add(key)
        file, line = where.rsplit(":", 1)
        self.first.append({"op": op, "qual": qual, "name": name, "file": file, "line": int(line)})

    def payload(self) -> list[dict]:
        rows = []
        for row in self.first:
            key = (row["op"], row["qual"], row["name"])
            rows.append({**row, "count": self.counts[key]})
        return rows


def _from_package(obj, package: str) -> bool:
    if isinstance(obj, (bool, int, float, str, bytes, type(None))):
        return False
    module = getattr(obj, "__module__", None)
    if not isinstance(module, str):
        module = getattr(type(obj), "__module__", "") or ""
    if not (module == package or module.startswith(package + ".")):
        return False
    # A numpy 0-d scalar stays bare so ``1 + np.log(x)`` does not need a proxy.
    # Do not probe ``ndim`` on other packages: a Polars Expr treats ``==`` as data.
    if package == "numpy":
        try:
            ndim = getattr(obj, "ndim", None)
        except Exception:
            ndim = None
        if ndim == 0:
            return False
    return True


class Proxy:
    """Delegates to a real package object and logs project-side access."""

    __slots__ = ("_obj", "_qual", "_log")

    def __init__(self, obj, qual: str, log: Log):
        object.__setattr__(self, "_obj", obj)
        object.__setattr__(self, "_qual", qual)
        object.__setattr__(self, "_log", log)

    def __getattr__(self, name):
        self._log.record("getattr", self._qual, name)
        value = getattr(self._obj, name)
        # Bound methods of extension types often report a non-package __module__.
        # Wrap every callable so the call still unwraps proxies before delegation.
        if callable(value):
            return Proxy(value, f"{self._qual}.{name}", self._log)
        return expose(value, f"{self._qual}.{name}", self._log)

    def __call__(self, *args, **kwargs):
        self._log.record("call", self._qual, "")
        out = self._obj(*[_unwrap(arg) for arg in args], **{key: _unwrap(value) for key, value in kwargs.items()})
        return expose(out, f"{self._qual}()", self._log)

    def __repr__(self):
        return repr(self._obj)

    def __str__(self):
        return str(self._obj)


def _bind(name: str):
    def op(self, *args, **kwargs):
        self._log.record("dunder", self._qual, name)
        fn = getattr(self._obj, name)
        out = fn(*[_unwrap(arg) for arg in args], **{key: _unwrap(value) for key, value in kwargs.items()})
        if name in {"__bool__", "__int__", "__float__", "__index__", "__len__", "__hash__", "__exit__"}:
            return out
        return expose(out, f"{self._qual}.{name}", self._log)

    op.__name__ = name
    return op


for _name in (
    "__lt__", "__le__", "__eq__", "__ne__", "__gt__", "__ge__",
    "__add__", "__radd__", "__sub__", "__rsub__", "__mul__", "__rmul__",
    "__truediv__", "__rtruediv__", "__floordiv__", "__rfloordiv__",
    "__mod__", "__rmod__", "__matmul__", "__rmatmul__", "__pow__", "__rpow__",
    "__and__", "__rand__", "__or__", "__ror__", "__xor__", "__rxor__",
    "__invert__", "__neg__", "__pos__", "__abs__",
    "__getitem__", "__setitem__", "__contains__",
    "__len__", "__bool__", "__int__", "__float__", "__index__",
    "__enter__", "__exit__",
):
    setattr(Proxy, _name, _bind(_name))


def __iter__(self):
    self._log.record("dunder", self._qual, "__iter__")
    for item in self._obj:
        yield expose(item, f"{self._qual}[]", self._log)


Proxy.__iter__ = __iter__  # type: ignore[method-assign]


def _unwrap(obj):
    if isinstance(obj, Proxy):
        return obj._obj
    if type(obj) is list:
        return [_unwrap(item) for item in obj]
    if type(obj) is tuple:
        return tuple(_unwrap(item) for item in obj)
    if type(obj) is dict:
        return {key: _unwrap(value) for key, value in obj.items()}
    return obj


_CACHE: dict[int, Proxy] = {}
_ARMED: set[int] = set()


def expose(obj, qual: str, log: Log):
    if type(obj) is list:
        return [expose(item, qual, log) for item in obj]
    if type(obj) is tuple:
        return tuple(expose(item, qual, log) for item in obj)
    if isinstance(obj, Proxy) or not _from_package(obj, log.package):
        return obj
    if inspect.ismodule(obj):
        return arm_module(obj, log)
    cached = _CACHE.get(id(obj))
    if cached is None:
        cached = Proxy(obj, qual, log)
        _CACHE[id(obj)] = cached
    return cached


def arm_module(module, log: Log):
    if id(module) in _ARMED:
        return module
    _ARMED.add(id(module))
    package = log.package
    origin = module.__class__

    class Logged(origin):
        def __getattribute__(self, name, _log=log, _pkg=package):
            value = super().__getattribute__(name)
            if name.startswith("_") or not _log.project_caller():
                return value
            _log.record("getattr", self.__name__, name)
            return expose(value, f"{self.__name__}.{name}", _log)

    try:
        module.__class__ = Logged
    except TypeError:
        for key, value in list(vars(module).items()):
            if key.startswith("_"):
                continue
            wrapped = expose(value, f"{module.__name__}.{key}", log)
            if wrapped is not value:
                try:
                    setattr(module, key, wrapped)
                except (AttributeError, TypeError):
                    pass
    return module


class AbsentLoader:
    def __init__(self, fullname: str):
        self.fullname = fullname

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        raise ModuleNotFoundError(
            f"No module named {self.fullname!r} (trace_surface absent: import blocked)"
        )


class Stub:
    def __init__(self, qual: str, log: Log):
        object.__setattr__(self, "_qual", qual)
        object.__setattr__(self, "_log", log)

    def __getattr__(self, name):
        self._log.record("getattr", self._qual, name)
        return Stub(f"{self._qual}.{name}", self._log)

    def __call__(self, *args, **kwargs):
        self._log.record("call", self._qual, "")
        return Stub(f"{self._qual}()", self._log)

    def __getitem__(self, key):
        self._log.record("dunder", self._qual, "__getitem__")
        return Stub(f"{self._qual}[]", self._log)

    def __setitem__(self, key, value):
        self._log.record("dunder", self._qual, "__setitem__")
        raise StubGap(f"stub proxy cannot perform __setitem__ on {self._qual}")

    def __iter__(self):
        self._log.record("dunder", self._qual, "__iter__")
        raise StubGap(f"stub proxy cannot iterate {self._qual}")

    def __enter__(self):
        self._log.record("dunder", self._qual, "__enter__")
        return self

    def __exit__(self, *args):
        self._log.record("dunder", self._qual, "__exit__")
        return False

    def __repr__(self):
        return f"Stub({self._qual})"

    def __str__(self):
        return self._qual


def _stub_gap(name: str):
    def op(self, *args, **kwargs):
        self._log.record("dunder", self._qual, name)
        raise StubGap(f"stub proxy cannot perform {name} on {self._qual}")

    return op


def _stub_chain(name: str):
    def op(self, *args, **kwargs):
        self._log.record("dunder", self._qual, name)
        return Stub(f"{self._qual}.{name}", self._log)

    return op


for _gap_name in ("__bool__", "__len__", "__int__", "__float__", "__index__", "__hash__"):
    setattr(Stub, _gap_name, _stub_gap(_gap_name))
for _chain_name in (
    "__lt__", "__le__", "__eq__", "__ne__", "__gt__", "__ge__",
    "__add__", "__radd__", "__sub__", "__rsub__", "__mul__", "__rmul__",
    "__truediv__", "__matmul__", "__and__", "__rand__", "__or__", "__ror__",
    "__invert__", "__neg__", "__contains__",
):
    setattr(Stub, _chain_name, _stub_chain(_chain_name))


class StubModule(types.ModuleType):
    def __getattr__(self, name):
        if name in {"_log", "_qual"}:
            raise AttributeError(name)
        log = self.__dict__["_log"]
        qual = self.__dict__["_qual"]
        log.record("getattr", qual, name)
        return Stub(f"{qual}.{name}", log)


class StubLoader:
    def __init__(self, log: Log):
        self.log = log

    def create_module(self, spec):
        module = StubModule(spec.name)
        module.__dict__["_log"] = self.log
        module.__dict__["_qual"] = spec.name
        # Submodule imports (``selectolax.lexbor``, ``ortools.sat``) require a package.
        module.__path__ = []
        module.__package__ = spec.name.rpartition(".")[0] or spec.name
        return module

    def exec_module(self, module):
        return None


class WrapLoader:
    def __init__(self, real, log: Log):
        self.real = real
        self.log = log

    def create_module(self, spec):
        create = getattr(self.real, "create_module", None)
        return None if create is None else create(spec)

    def exec_module(self, module):
        self.real.exec_module(module)
        name = module.__name__
        if name == self.log.package or name.startswith(self.log.package + "."):
            arm_module(module, self.log)


class Finder:
    def __init__(self, mode: str, package: str, log: Log):
        self.mode = mode
        self.package = package
        self.log = log
        self._busy: set[str] = set()

    def find_spec(self, fullname, path, target=None):
        if fullname != self.package and not fullname.startswith(self.package + "."):
            return None
        if fullname in self._busy:
            return None
        if self.mode == "absent":
            return importlib.machinery.ModuleSpec(fullname, AbsentLoader(fullname))
        if self.mode == "stub":
            return importlib.machinery.ModuleSpec(fullname, StubLoader(self.log))
        self._busy.add(fullname)
        try:
            spec = None
            for finder in sys.meta_path:
                if finder is self:
                    continue
                find = getattr(finder, "find_spec", None)
                if find is None:
                    continue
                spec = find(fullname, path, target)
                if spec is not None:
                    break
        finally:
            self._busy.discard(fullname)
        if spec is None or spec.loader is None:
            return None
        spec.loader = WrapLoader(spec.loader, self.log)
        return spec


def install(mode: str, package: str, root: Path) -> Log:
    log = Log(package, root)
    for name in list(sys.modules):
        if name == package or name.startswith(package + "."):
            del sys.modules[name]
    sys.meta_path.insert(0, Finder(mode, package, log))
    return log


def surface_names(events: list[dict], package: str) -> list[str]:
    """Attribute and operator names touched from project code.

    Call paths (``read_ndjson().select``) stay in the event log. The name set
    is the attribute itself, which is what an AST survey would have to count.
    """
    del package
    names = {event["name"] for event in events if event["op"] in {"getattr", "dunder"} and event["name"]}
    return sorted(names)


def ast_names(package: str, root: Path, *, inventory: dict | None = None) -> list[str]:
    packages = survey_survey(root)["packages"] if inventory is None else inventory
    pkg = packages.get(package)
    return sorted(pkg["attributes"]) if pkg else []


def _explained(token: str, known: set[str]) -> bool:
    """``svd`` is already counted when the AST saw ``linalg.svd``."""
    if token in known:
        return True
    return any(key == token or key.endswith("." + token) or key.startswith(token + ".") for key in known)


def _attach_static_surface(data: dict, static: list[str]) -> dict:
    known = set(static)
    data["ast_attributes"] = static
    data["missed_by_ast"] = [name for name in data["dynamic_attributes"] if not _explained(name, known)]
    return data


def _result(mode: str, package: str, command: list[str], log: Log, status: int, error: str | None, root: Path,
            *, observe_only: bool = False) -> dict:
    events = log.payload()
    dynamic = surface_names(events, package)
    data = {
        "mode": mode,
        "package": package,
        "command": command,
        "status": status,
        "exception": (error.splitlines()[-1] if error else None),
        "traceback": error,
        "events": events,
        "dynamic_attributes": dynamic,
    }
    if observe_only:
        return data
    return _attach_static_surface(data, ast_names(package, root))


def _split_dd(argv: list[str]) -> tuple[list[str], list[str]]:
    """Options stay on the left of ``--``. argparse REMAINDER swallows them."""
    if "--" not in argv:
        return argv, []
    index = argv.index("--")
    return argv[:index], argv[index + 1:]


def apply_main(argv: list[str]) -> int:
    left, command = _split_dd(argv)
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("mode", choices=["absent", "stub", "wrap"])
    parser.add_argument("package")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    # Internal batch protocol: raw observations deliberately omit static verdicts.
    parser.add_argument("--observe-only", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(left)
    kind, target, rest = _split_command(command)
    log = install(args.mode, args.package, args.root)
    status = 0
    error = None
    try:
        if kind == "c":
            sys.argv = ["-c", *rest]
            exec(compile(target, "<trace>", "exec"), {"__name__": "__main__"})
        elif kind == "m":
            sys.argv = [target, *rest]
            runpy.run_module(target, run_name="__main__")
        else:
            sys.argv = [target, *rest]
            # ``python script.py`` puts the script directory on sys.path. runpy does not.
            script_dir = str(Path(target).resolve().parent)
            if script_dir not in sys.path:
                sys.path.insert(0, script_dir)
            runpy.run_path(target, run_name="__main__")
    except SystemExit as exc:
        status = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    except BaseException:
        status = 1
        error = traceback.format_exc()
    data = _result(args.mode, args.package, command, log, status, error, args.root,
                   observe_only=args.observe_only)
    args.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return status


def _split_command(command: list[str]) -> tuple[str, str, list[str]]:
    if not command:
        raise SystemExit("trace_surface: command is missing (use -- python script.py)")
    parts = list(command)
    if Path(parts[0]).name.startswith("python"):
        parts = parts[1:]
    if not parts:
        raise SystemExit("trace_surface: command is missing")
    if parts[0] == "-c":
        return "c", parts[1], parts[2:]
    if parts[0] == "-m":
        return "m", parts[1], parts[2:]
    return "path", str(Path(parts[0]).resolve()), parts[1:]


def _launch(mode: str, package: str, command: list[str], out: Path, root: Path,
            inventory: dict | None = None) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, str(TOOL), "trace-surface", "--apply", mode, package,
            "--out", str(out), "--root", str(root)]
    if inventory is not None:
        argv.append("--observe-only")
    proc = subprocess.run([*argv, "--", *command], cwd=root)
    if not out.exists():
        raise SystemExit(f"trace_surface: no output from {mode} {package} (status {proc.returncode})")
    data = json.loads(out.read_text(encoding="utf-8"))
    if inventory is not None:
        _attach_static_surface(data, ast_names(package, root, inventory=inventory))
    data["launcher_status"] = proc.returncode
    if mode == "wrap" and proc.returncode != 0:
        tail = (data.get("traceback") or "")[-1500:]
        print(tail, file=sys.stderr)
        raise SystemExit(proc.returncode)
    if mode == "absent" and not data.get("traceback"):
        print(f"absent {package} finished without a traceback", file=sys.stderr)
        raise SystemExit(proc.returncode or 1)
    if mode == "stub" and not data.get("traceback") and not data.get("events"):
        print(f"stub {package} recorded neither events nor a traceback", file=sys.stderr)
        raise SystemExit(proc.returncode or 1)
    _print_summary(data)
    return data


def _print_summary(data: dict) -> None:
    missed_names = ", ".join(data.get("missed_by_ast") or []) or "(none)"
    print(
        f"{data['mode']} {data['package']}: status={data['status']} "
        f"events={len(data['events'])} missed_by_ast={missed_names}"
    )
    if data.get("exception"):
        print(f"  {data['exception']}")


def _summary(data: dict) -> dict:
    """Drop per-event rows so the committed evidence stays a surface, not a log."""
    command = list(data["command"])
    if command and Path(command[0]).name.startswith("python"):
        command = ["python", *command[1:]]
    return {
        "mode": data["mode"],
        "package": data["package"],
        "command": command,
        "status": data["status"],
        "exception": data["exception"],
        "dynamic_attributes": data["dynamic_attributes"],
        "ast_attributes": data["ast_attributes"],
        "missed_by_ast": data["missed_by_ast"],
        "first_events": [
            {"op": event["op"], "qual": event["qual"], "name": event["name"], "file": event["file"], "line": event["line"]}
            for event in data["events"]
        ],
    }


def _comparable(payload: dict) -> list[dict]:
    rows = []
    for run in payload["runs"]:
        exception = run.get("exception") or ""
        rows.append({
            "driver": run["driver"],
            "dynamic_attributes": run["dynamic_attributes"],
            "exception_type": exception.split(":", 1)[0],
            "missed_by_ast": run["missed_by_ast"],
            "mode": run["mode"],
            "package": run["package"],
            "status": run["status"],
        })
    return rows


def trace_surface_collect(out: Path, root: Path, check: bool = False, *, candidate: Path | None = None) -> int:
    saved = root / "docs" / "evidence" / "trace-surfaces.json"
    history = json.loads(saved.read_text(encoding="utf-8"))["runs"] if saved.is_file() else []
    # Carry the four original observations forward verbatim; never run them against new code.
    retired = [run for run in history if run["driver"] == "load_overlap"]
    runs = retired.copy()
    # Registered drivers are read-only with respect to the surveyed source tree.
    # Share one fresh static inventory for this batch, never across invocations.
    # A standalone arbitrary command still surveys after executing that command.
    inventory = survey_survey(root)["packages"]
    with tempfile.TemporaryDirectory(prefix="trace-surface-") as directory:
        work = Path(directory)
        for mode, package, driver in COLLECT:
            target = work / f"{mode}-{package}-{driver}.json"
            command = [sys.executable, "scripts/stdlib_min.py", "trace-drivers", driver]
            data = _launch(mode, package, command, target, root, inventory)
            runs.append({"driver": driver, **_summary(data)})
    payload = {"schema": 1, "runs": runs}
    if check:
        previous = json.loads(out.read_text(encoding="utf-8"))
        if _comparable(previous) != _comparable(payload):
            if candidate is not None:
                candidate.parent.mkdir(parents=True, exist_ok=True)
                with candidate.open("x", encoding="utf-8") as stream:
                    stream.write(json.dumps(payload, indent=2) + "\n")
                print(f"fresh trace candidate: {candidate}", file=sys.stderr)
            print(f"{out} does not match a fresh collect. Re-run without --check.", file=sys.stderr)
            return 1
        print(f"{out} ok ({len(runs) - len(retired)} live, {len(retired)} historical)")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(runs)} runs)")
    return 0


def trace_surface(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--apply"]:
        return apply_main(argv)
    left, command = _split_dd(argv)
    parser = argparse.ArgumentParser(description=TRACE_SURFACE_DOC.splitlines()[0])
    parser.add_argument("mode", choices=["absent", "stub", "wrap", "collect"])
    parser.add_argument("package", nargs="?")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check", action="store_true", help="re-run collect and compare surfaces to --out")
    parser.add_argument("--candidate", type=Path, help="create a separate fresh candidate on collect --check mismatch")
    args = parser.parse_args(left)
    if args.candidate is not None and (args.mode != "collect" or not args.check):
        parser.error("--candidate requires collect --check")
    if args.mode == "collect":
        return trace_surface_collect(args.out or (args.root / "docs" / "evidence" / "trace-surfaces.json"),
                                     args.root, check=args.check, candidate=args.candidate)
    if not args.package:
        raise SystemExit("package is required")
    out = args.out or (args.root / "docs" / "evidence" / f"trace-{args.mode}-{args.package}.json")
    _launch(args.mode, args.package, command, out, args.root)
    return 0


# ==== trace-drivers

def load_overlap() -> None:
    """Replay the canonical overlap against DRAgoWing’s frozen c001 benchmark."""
    sys.path[:0] = [str(ROOT), str(ROOT / "dragowing"), str(ROOT / "pythdragoras")]
    from dragowing import default_conditions, load_overlap as overlap
    from dragowing import read_jsonl

    season = ROOT / "cycles/c001-chunichi/outputs/season.jsonl"
    props = ROOT / "cycles/c001-chunichi/outputs/propositions.jsonl"
    rows = read_jsonl(season)
    evidence_path = ROOT / "dragowing" / "docs" / "evidence" / "overlap-stdlib-benchmark.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    for name, path in (("season.jsonl", season), ("propositions.jsonl", props)):
        if hashlib.sha256(path.read_bytes()).hexdigest() != evidence["input_sha256"][name]:
            raise SystemExit(f"load_overlap: frozen input differs: {name}")
    result = overlap(season, default_conditions(read_jsonl(props), rows))
    encoded = json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()
    digest = hashlib.sha256(encoded).hexdigest()
    if {sample["canonical_sha256"] for sample in evidence["samples"]} != {digest}:
        raise SystemExit("load_overlap: output differs from frozen benchmark")
    if {"polars", "numpy"} & sys.modules.keys():
        raise SystemExit("load_overlap imported a retired dependency")
    if not result["regions"] or sum(region["count"] for region in result["regions"]) != len(rows):
        raise SystemExit("load_overlap regions do not cover the rows")
    print(f"load_overlap rows={len(rows)} regions={len(result['regions'])} sha256={digest}")


def suggest_index() -> None:
    """Production QueRyu Index uses private shipped mini; installed NumPy stays untouched."""
    sys.path[:0] = [str(ROOT / "queryu")]
    from queryulib.suggest import Index

    docs = [
        ("P1", "得点順位が低い球団は失点順位も低いか"),
        ("P2", "ピタゴラス勝率との差が残るか"),
        ("E3", "順位が上がった年の得点"),
    ]
    found = Index(docs, dim=8)
    if found.P.shape[0] < 1:
        raise SystemExit("suggest index has no projection")
    print(f"suggest_index vocab={len(found.vocab)} rank={found.P.shape[1]}")


def littlebit_svd() -> None:
    """PythDRagoras littlebit_prune.littlebit: svd, lstsq, norm."""
    sys.path[:0] = [str(ROOT), str(ROOT / "pythdragoras")]
    import numpy as np
    from pythlib.littlebit_prune import littlebit

    matrix = np.array([[(i * 5 + j) / 40 for j in range(5)] for i in range(8)], dtype=float)
    parts = littlebit(matrix, rank=2, stages=1, als_iters=1)
    if not parts:
        raise SystemExit("littlebit returned no parts")
    print(f"littlebit parts={len(parts)}")


def selectolax_css() -> None:
    """The Lexbor calls BlueProbe's parity tests make: css, text, attributes, tag."""
    from selectolax.lexbor import LexborHTMLParser

    html = "<table><tbody><tr><td><a id='n' href='/x'>A</a></td></tr></tbody></table>"
    parser = LexborHTMLParser(html)
    nodes = list(parser.css("a"))
    if len(nodes) != 1:
        raise SystemExit(f"expected one anchor, got {len(nodes)}")
    node = nodes[0]
    href = (node.attributes or {}).get("href")
    text = node.text(deep=True)
    if href != "/x" or text != "A" or node.tag != "a":
        raise SystemExit(f"unexpected node {href!r} {text!r} {node.tag!r}")
    if len(parser.css("tr")) != 1 or len(parser.css("tbody")) != 1:
        raise SystemExit("row or body selector missed")
    print("selectolax_css ok")


def httpx_get() -> None:
    """PoliteFetcher.get with an httpx.Client, against a local response."""
    import tempfile
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    sys.path[:0] = [str(ROOT), str(ROOT / "queryu")]
    import httpx
    from queryu import Cache, PoliteFetcher

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("ETag", "abc")
            self.send_header("Last-Modified", "Mon, 01 Jan 2024 00:00:00 GMT")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            return None

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            with httpx.Client(headers={"User-Agent": "aoi-trace"}, timeout=5, follow_redirects=True) as client:
                fetcher = PoliteFetcher(Cache(Path(tmp)), wait=0, client=client)
                body = fetcher.get("k", f"http://127.0.0.1:{port}/page", "g")
            if body != "ok" or fetcher.requests != 1:
                raise SystemExit(f"httpx_get failed: {body!r} requests={fetcher.requests}")
    finally:
        server.shutdown()
    print("httpx_get ok")


def ortools_import() -> None:
    """The optional exact solver imported inside sakanalytics.season_exact.solve."""
    import ortools
    from ortools.sat.python import cp_model

    if not hasattr(cp_model, "CpModel"):
        raise SystemExit("cp_model.CpModel is missing")
    print(f"ortools {ortools.__version__}")


def pandas_surface() -> None:
    """Operations from research/.../verify_prediction_independent.py, without its files.

    That script parses arguments and reads a season file at import time, so the
    trace runs the same method chain on a tiny frame instead of executing it.
    """
    import pandas as pd

    frame = pd.DataFrame({
        "season": [2013, 2013, 2014],
        "league": ["c", "c", "c"],
        "team": ["d", "g", "d"],
        "bat_iso": [0.1, 0.2, 0.15],
        "bat_obp": [0.3, 0.4, 0.35],
        "inn_R": [10.0, 12.0, 11.0],
        "inn_S": [20.0, 18.0, 19.0],
    })
    frame = frame[frame.season >= 2013].copy()
    grouped = frame.groupby(["season", "league"])
    size = grouped.team.transform("size")
    frame["iso"] = frame.bat_iso - (grouped.bat_iso.transform("sum") - frame.bat_iso) / (size - 1)
    values = frame.team.to_numpy()
    row = frame.iloc[0]
    if len(values) != 3 or row.team != "d":
        raise SystemExit("pandas_surface drifted from the research script's operations")
    print(f"pandas_surface rows={len(frame)}")


DRIVERS = {
    "load_overlap": load_overlap,
    "suggest_index": suggest_index,
    "littlebit_svd": littlebit_svd,
    "selectolax_css": selectolax_css,
    "httpx_get": httpx_get,
    "ortools_import": ortools_import,
    "pandas_surface": pandas_surface,
}


def drivers(argv: list[str] | None = None) -> int:
    """Real call paths for scripts/stdlib_min.py trace-surface.

    Each driver is a function the study runs with a package blocked, stubbed, or
    wrapped. They call project code (or, where that code cannot start without
    extra inputs, the same operations the project file performs). They are not
    part of a pipeline.
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1 or argv[0] not in DRIVERS:
        names = ", ".join(sorted(DRIVERS))
        raise SystemExit(f"usage: stdlib_min.py trace-drivers <{'|'.join(sorted(DRIVERS))}>\nknown: {names}")
    DRIVERS[argv[0]]()
    return 0


# ==== trace-third-party

TRACE_THIRD_PARTY_DOC = """selectolax / httpx / そのほかの第三者 import を ast と「パッケージが無い」実行で見る（実験）。

polars と numpy のlinalg、調査レポートは別の作業。ここでは残りを数える。

    python scripts/stdlib_min.py trace-third-party
"""
TRACE_THIRD_PARTY_SKIP = {".venv", ".git", ".test-deps", "node_modules", "__pycache__", ".cdn-cache", ".venv-min"}
STDLIB = set(sys.stdlib_module_names) | {"__future__"}


def trace_third_party_survey() -> dict:
    """第三者の import と、selectolax / httpx の静的な属性参照。"""
    paths = survey_files(ROOT, TRACE_THIRD_PARTY_SKIP)
    local = set()
    for path in paths:
        local.add(path.stem)
        local.update(path.relative_to(ROOT).parts[:-1])
    imports: dict[str, list[str]] = defaultdict(list)
    attrs = {"selectolax": Counter(), "httpx": Counter()}
    dynamic = []
    for path in paths:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
        except SyntaxError:
            continue
        rel = str(path.relative_to(ROOT))
        aliases, candidates = {}, []
        for node in _walk_with_parents(tree):
            if ((isinstance(node, ast.Call) and isinstance(node.func, ast.Name))
                    or (isinstance(node, ast.Attribute) and not isinstance(getattr(node, "_parent", None), ast.Attribute))):
                candidates.append(node)
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    if top not in STDLIB and top not in local:
                        imports[top].append(f"{rel}:{node.lineno}")
                    if top in attrs:
                        aliases[alias.asname or alias.name.split(".", 1)[0]] = top
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".", 1)[0]
                if top not in STDLIB and top not in local:
                    names = ", ".join(alias.name for alias in node.names)
                    imports[top].append(f"{rel}:{node.lineno} from {node.module} import {names}")
                if top in attrs:
                    for alias in node.names:
                        aliases[alias.asname or alias.name] = top
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                func = node.func
                if isinstance(func.value, ast.Name) and func.value.id == "importlib" and func.attr == "import_module":
                    if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                        dynamic.append(f"{rel}:{node.lineno} import_module({node.args[0].value!r})")
        # Bind only after the original module-wide alias inventory is complete.
        for node in candidates:
            if isinstance(node, ast.Call) and node.func.id in aliases:
                origin = aliases[node.func.id]
                keys = [kw.arg or "**" for kw in node.keywords]
                attrs[origin][f"call {node.func.id}({', '.join(keys)})"] += 1
            elif isinstance(node, ast.Attribute):
                parts = _attr_chain(node)
                if parts and parts[0] in aliases and len(parts) > 1:
                    attrs[aliases[parts[0]]][".".join(parts[1:])] += 1
    return {"imports": {key: imports[key] for key in sorted(imports)},
            "attrs": {key: dict(attrs[key]) for key in attrs},
            "dynamic": dynamic}


def absent_traces() -> dict[str, str]:
    """パッケージを塞いで研究スクリプトを import し、出た例外の先頭を返す。"""
    targets = {
        "selectolax": [
            "research/gpt-r001-score-allocation/fetch.py",   # observe・verify・inning_pilot
            "blueprobe/tests/test_blueprobe_html_parity.py",
        ],
        "httpx": [
            "research/gpt-r001-score-allocation/fetch.py",   # collect・verify・inning_pilot
        ],
    }
    code = r"""
import builtins, sys
from pathlib import Path
root = Path(sys.argv[1])
blocked, target = sys.argv[2], sys.argv[3]
sys.path[:0] = [str(root), str(root / "blueprobe"), str(root / "queryu"), str(root / "research/gpt-r001-score-allocation")]
real = builtins.__import__
def hook(name, globals=None, locals=None, fromlist=(), level=0):
    if name.split(".", 1)[0] == blocked:
        raise ModuleNotFoundError("No module named %r" % name)
    return real(name, globals, locals, fromlist, level)
builtins.__import__ = hook
import runpy
try:
    runpy.run_path(str(root / target), run_name="trace_not_main")
except ModuleNotFoundError as exc:
    sys.stderr.write("ModuleNotFoundError: %s\n" % exc)
    raise SystemExit(0)
print("imported")
"""
    out = {}
    for blocked, files in targets.items():
        for rel in files:
            proc = subprocess.run([sys.executable, "-c", code, str(ROOT), blocked, rel],
                                  capture_output=True, text=True)
            line = (proc.stderr or proc.stdout).strip().splitlines()
            out[f"{blocked}:{rel}"] = line[-1] if line else f"exit {proc.returncode}"
    return out


def reject_fetch() -> None:
    """PyPI に聞いて、compiled と実行時依存を fetch_module が拒むことを確かめる。"""
    import fetch_module as fm

    expect = {
        "httpx": "依存",
        "selectolax": "pure-Python",
        "ortools": "依存",
        "pandas": "依存",
        "numpy": "pure-Python",
        "polars": "依存",
    }
    for package, needle in expect.items():
        try:
            spec = fm.resolve(package)
        except SystemExit as exc:
            text = str(exc)
            if needle not in text:
                raise SystemExit(f"{package}: {text}")
            print(package, text)
        else:
            raise SystemExit(f"{package} resolved unexpectedly: {spec['filename']}")
    coverage = fm.resolve("coverage", _locked_coverage_version())  # 拒まれない側（pure wheel、依存なし）
    print("coverage", coverage["version"], coverage["filename"])


def trace_third_party(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=TRACE_THIRD_PARTY_DOC.splitlines()[0])
    parser.add_argument("--resolve", action="store_true", help="PyPI で fetch_module の拒否を確かめる")
    args = parser.parse_args(argv)
    found = trace_third_party_survey()
    print("imports:")
    for name, sites in found["imports"].items():
        print(f"  {name}: {len(sites)}")
        for site in sites[:6]:
            print(f"    {site}")
    print("dynamic:", *found["dynamic"], sep="\n  ")
    print("selectolax attrs:", found["attrs"]["selectolax"])
    print("httpx attrs:", found["attrs"]["httpx"])
    print("absent:")
    for key, line in absent_traces().items():
        print(f"  {key}: {line}")
    if args.resolve:
        reject_fetch()
    return 0


# ==== selectolax

SELECTOLAX_DOC = """selectolax を使う研究コードを、本物か selectolax_min で走らせて JSON を書く（実験）。

    python scripts/stdlib_min.py selectolax --impl real out.json
    python scripts/stdlib_min.py selectolax --impl min  out.json   # selectolax が入っていない環境

--impl min では、本物の selectolax が import できる環境なら失敗する。
fetch.py は import 時に httpx も読むので、httpx が無いときだけ httpx_min を先に置く。
"""
RESEARCH = ROOT / "research" / "gpt-r001-score-allocation"


def _selectolax_paths() -> None:
    """selectolax 実験の sys.path（研究コード・min を読む関数の頭で呼ぶ）。"""
    sys.path[:0] = [
        str(ROOT), str(ROOT / "mindeps"), str(ROOT / "scripts"),
        str(ROOT / "blueprobe"), str(ROOT / "queryu"), str(RESEARCH),
    ]


def selectolax_install_httpx_min() -> None:
    if importlib.util.find_spec("httpx") is not None:
        return
    inject("httpx", ROOT / "mindeps" / "httpx_min.py")


def install_selectolax_min() -> None:
    if importlib.util.find_spec("selectolax") is not None:
        raise SystemExit("selectolax が入っている。--impl min は selectolax なしの環境で動かす")
    selectolax_install_httpx_min()
    spec = importlib.util.spec_from_file_location("selectolax.lexbor", ROOT / "mindeps" / "selectolax_min.py")
    module = importlib.util.module_from_spec(spec)
    package = types.ModuleType("selectolax")
    package.__path__ = []
    package.lexbor = module
    sys.modules["selectolax"] = package
    sys.modules["selectolax.lexbor"] = module
    spec.loader.exec_module(module)


def use_min_parser() -> None:
    """既に import 済みの研究モジュール（fetch.py の observe・inning_pilot・verify）の LexborHTMLParser を min に差し替える。"""
    _selectolax_paths()
    import fetch
    import selectolax_min

    fetch.LexborHTMLParser = selectolax_min.LexborHTMLParser


def _jsonable(value):
    if isinstance(value, Counter):
        return dict(value)
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value


def _call(name, fn):
    try:
        return {"name": name, "value": _jsonable(fn())}
    except ValueError as exc:
        return {"name": name, "error": f"ValueError: {exc}"}


def _score_row(name, values):
    return '<tr><td class="gmscoreteam">' + name + "</td>" + "".join(
        '<td class="gmscore">' + value + "</td>" for value in values) + "</tr>"


def _cells(values):
    parts = []
    for index, value in enumerate(values):
        parts.append('<td class="gmscore">' + value + "</td>")
        if index in (2, 5):
            parts.append('<td class="gmscspan"><br /></td>')
    return "".join(parts)


def _annual_page() -> str:
    teams = [
        ("読売<br>ジャイアンツ", 143, 80, 60, 3, 520, 400),
        ("東京ヤクルトスワローズ", 143, 70, 70, 3, 500, 480),
        ("横浜DeNAベイスターズ", 143, 75, 65, 3, 510, 470),
        ("中日ドラゴンズ", 143, 60, 80, 3, 430, 560),
        ("阪神タイガース", 143, 88, 52, 3, 600, 390),
        ("広島東洋カープ", 143, 65, 75, 3, 470, 510),
    ]
    rows = []
    for name, games, wins, losses, draws, runs, runs_allowed in teams:
        rows.append(
            f"<tr><td>{name}</td><td>{games}</td><td>{wins}</td><td>{losses}</td><td>{draws}</td></tr>"
            f"<tr><td>{name}</td><td>.250</td><td>{games}</td><td>0</td><td>{runs}</td></tr>"
            f"<tr><td>{name}</td><td>0</td><td>{games}</td><td>{wins}</td><td>{losses}</td><td>{runs_allowed}</td></tr>"
        )
    return "<table>" + "".join(rows) + "</table>"


def selectolax_outcomes() -> list:
    _selectolax_paths()
    from fetch import annual, inning_pilot_parse, observe_parse

    url = "https://npb.jp/bis/2013/calendar/index_10.html"
    observe_pages = {
        "label": '''<div class="stvsteam"><div class="tescheaten">CS ファーストS</div>
        <div><a href="/bis/2013/games/s2013101200001.html">神 2 - 1 広</a></div></div>
        <div class="stvsteam"><div><a href="/bis/2013/games/s2013101200002.html">楽 3 - 2 オ</a></div></div>''',
        "allstar": '''<div class="stvsteam"><div class="tescheaten">オールスター</div>
        <div><a href="/bis/2013/games/s2013071900001.html">パ 2 - 2 セ</a></div></div>''',
        "unknown_label": '''<div class="stvsteam"><div class="tescheaten">未知大会</div>
        <div><a href="/bis/2013/games/s2013101200001.html">神 2 - 1 広</a></div></div>''',
        "climax": '''<div class="stvsteam"><div class="tescheaten">クライマックスS</div>
        <div><a href="/bis/2020/games/s2020111400001.html">ソ 2 - 1 ロ</a></div></div>''',
        "calendar_fixture": (ROOT / "blueprobe/tests/fixtures/npb_calendar_sample.html").read_text(encoding="utf-8"),
    }
    inning_pages = {
        "wrong_total": (
            '<div id="gmdivresult"><table>'
            + _score_row("中日", ["0"] * 9 + ["-", "1", "0", "0"])
            + _score_row("東京ヤクルト", ["0"] * 8 + ["X", "-", "0", "0", "0"])
            + "</table></div>",
            {"away": "d", "home": "s", "as": 1, "hs": 0},
        ),
        "board": (
            '<div id="gmdivresult"><table>'
            '<tr><td class="gmscorettl" colspan="13"><br /></td><td class="gmscorettl">Ｒ</td></tr>'
            '<tr><td class="gmscoreteam">阪　神</td>' + _cells(["0"] * 9)
            + '<td align="center" class="gmscore">-</td><td align="center" class="gmscore">0</td>'
            '<td class="gmscore">4</td><td class="gmscore">0</td></tr>'
            '<tr><td class="gmscoreteam">読　売</td>' + _cells(["0", "0", "0", "0", "3", "0", "0", "1", "X"])
            + '<td align="center" class="gmscore">-</td><td align="center" class="gmscore">4</td>'
            '<td class="gmscore">10</td><td class="gmscore">1</td></tr></table></div>',
            {"away": "t", "home": "g", "as": 0, "hs": 4},
        ),
        "marked": (
            '<div id="gmdivresult"><table>'
            '<tr><td class="gmscoreteam">中　日</td>' + _cells([" 0 ", "\n1\n", "２", "0", "0", "0", "0", "0", "<span>0</span>"])
            + '<td class="gmscore">-</td><td class="gmscore">3</td><td class="gmscore">8</td><td class="gmscore">1</td></tr>'
            '<tr><td class="gmscoreteam"> 東京ヤクルト </td>' + _cells(["0"] * 8 + ["２ｘ"])
            + '<td class="gmscore">-</td><td class="gmscore">2</td><td class="gmscore">9</td><td class="gmscore">0</td></tr>'
            "</table></div>",
            {"away": "d", "home": "s", "as": 3, "hs": 2},
        ),
    }
    calls = [_call(name, lambda html=html: observe_parse(html, url)) for name, html in observe_pages.items()]
    calls += [
        _call(name, lambda html=html, game=game: inning_pilot_parse(html, game))
        for name, (html, game) in inning_pages.items()
    ]
    calls.append(_call("annual_synthetic", lambda: annual(_annual_page())))
    fixture = (ROOT / "blueprobe/tests/fixtures/npb_annual/2005_c_std.html").read_text(encoding="utf-8")
    calls.append(_call("annual_fixture", lambda: annual(fixture)))
    return calls


def run_selectolax(argv=None) -> int:
    _selectolax_paths()
    parser = argparse.ArgumentParser(description=SELECTOLAX_DOC.splitlines()[0])
    parser.add_argument("--impl", choices=["real", "min"], required=True)
    parser.add_argument("out")
    args = parser.parse_args(argv)
    if args.impl == "min":
        install_selectolax_min()
    elif importlib.util.find_spec("selectolax") is None:
        raise SystemExit("selectolax が無い。--impl real は selectolax のある環境で動かす")
    result = selectolax_outcomes()
    text = json.dumps(result, ensure_ascii=False, sort_keys=True)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"selectolax={args.impl} cases={len(result)} bytes={len(text)}")
    return 0


# ==== httpx

HTTPX_DOC = """research/gpt-r001-score-allocation/fetch.py（collect・verify・inning_pilot）と同じ httpx.Client で PoliteFetcher を動かす（実験）。

    python scripts/stdlib_min.py httpx --impl real out.json
    python scripts/stdlib_min.py httpx --impl min  out.json   # httpx が入っていない環境

外のネットワークには出ない。127.0.0.1 の一時サーバーだけを使う。
"""
def _httpx_paths() -> None:
    """httpx 実験の sys.path。"""
    sys.path[:0] = [str(ROOT), str(ROOT / "mindeps"), str(ROOT / "blueprobe"), str(ROOT / "queryu"),
                    str(ROOT / "research" / "gpt-r001-score-allocation")]


def httpx_install_httpx_min() -> None:
    if importlib.util.find_spec("httpx") is not None:
        raise SystemExit("httpx が入っている。--impl min は httpx なしの環境で動かす")
    inject("httpx", ROOT / "mindeps" / "httpx_min.py")


def install_selectolax_min_for_fetch() -> None:
    """fetch.py は import 時に selectolax も読む（まとめる前の collect.py は読まなかった）。selectolax が無いときだけ min を置く。"""
    if importlib.util.find_spec("selectolax") is None:
        install_selectolax_min()


class _Handler(BaseHTTPRequestHandler):
    seen: list[str] = []

    def do_GET(self):
        type(self).seen.append(self.headers.get("User-Agent") or "")
        if self.path.startswith("/redir"):
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        if self.path.startswith("/missing"):
            self.send_response(404)
            self.send_header("ETag", '"no"')
            self.end_headers()
            self.wfile.write(b"missing")
            return
        if self.path.startswith("/err"):
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"boom")
            return
        if self.headers.get("If-None-Match") == '"v1"':
            self.send_response(304)
            self.send_header("ETag", '"v1"')
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("ETag", '"v1"')
        self.send_header("Last-Modified", "Mon, 01 Jan 2024 00:00:00 GMT")
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("<p>ok</p>".encode())

    def log_message(self, fmt, *args):
        return None


def httpx_outcomes() -> dict:
    """fetch.py の collect の with httpx.Client(...) as client を、ローカル URL に対して実行する。"""
    _httpx_paths()
    import httpx
    from queryu import Cache, PoliteFetcher, UA

    # 研究スクリプトの import が、この Client で通ることを確かめる。main は npb.jp へ行くので呼ばない。
    import fetch  # noqa: F401

    _Handler.seen = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        import tempfile
        cache = Cache(Path(tempfile.mkdtemp(prefix="httpx-min-")))
        # fetch.py の collect・verify・inning_pilot と同じ引数。
        with httpx.Client(headers={"User-Agent": UA}, timeout=45, follow_redirects=True) as client:
            fetcher = PoliteFetcher(cache, wait=0, client=client)
            pages = {
                "ok": fetcher.get("k", base + "/ok", "g"),
                "redir": fetcher.get("r", base + "/redir", "g"),
                "missing": fetcher.get("m", base + "/missing", "g"),
            }
            try:
                fetcher.get("e", base + "/err", "g")
                raised = None
            except Exception as exc:
                response = getattr(exc, "response", None)
                raised = getattr(response, "status_code", None)
            pages["conditional"] = fetcher.get("k", base + "/ok", "g", live=True)
        entry = cache.latest()["k"]
        return {
            "pages": pages,
            "requests": fetcher.requests,
            "error_status": raised,
            "etag": entry.get("etag"),
            "last_modified": entry.get("last_modified"),
            "user_agents": sorted(set(_Handler.seen)),
            "collect_imports": True,
        }
    finally:
        server.shutdown()
        thread.join(timeout=2)


def run_httpx(argv=None) -> int:
    _httpx_paths()
    parser = argparse.ArgumentParser(description=HTTPX_DOC.splitlines()[0])
    parser.add_argument("--impl", choices=["real", "min"], required=True)
    parser.add_argument("out")
    args = parser.parse_args(argv)
    if args.impl == "min":
        httpx_install_httpx_min()
        install_selectolax_min_for_fetch()
    elif importlib.util.find_spec("httpx") is None:
        raise SystemExit("httpx が無い。--impl real は httpx のある環境で動かす")
    result = httpx_outcomes()
    text = json.dumps(result, ensure_ascii=False, sort_keys=True)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"httpx={args.impl} requests={result['requests']} error={result['error_status']}")
    return 0


# ==== coverage

COVERAGE_DOC = """check_child_heads.validate_heads を coverage で測る（実験）。

    python scripts/stdlib_min.py coverage --impl real out.json   # 入っている coverage
    python scripts/stdlib_min.py coverage --impl cdn  out.json   # fetch_module の pure wheel。coverage は入れない

pure wheel（py3-none-any）には C tracer が無い。Python tracer でも
analysis2 と json_report の数は、この呼び出しでは C tracer と一致する。
"""
def _coverage_paths() -> None:
    """coverage 実験の sys.path。"""
    sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "mindeps")]

_SUMMARY = (
    "num_statements", "missing_lines", "num_branches", "covered_branches",
    "missing_branches", "num_partial_branches",
)


def exercise() -> None:
    _coverage_paths()
    import check_child_heads as heads

    good = {
        "schema": "child-heads/1", "ref": "main",
        "heads": {"myon-bioinformatics/BlueProbe": {
            "repository_id": 1,
            "optional": {"subtree_prefix": "blueprobe", "mirrored_from_parent": {"README.md": "README.md"}},
        }},
    }
    heads.validate_heads(good)
    samples = [
        {"schema": "no", "ref": "main", "heads": {"a/b": {}}},
        {"schema": "child-heads/1", "ref": "", "heads": {"a/b": {}}},
        {"schema": "child-heads/1", "ref": "m\n", "heads": {"a/b": {}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {}},
        {"schema": "child-heads/1", "ref": "main", "heads": {"a/b": "not-an-object"}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "bad": {"repository_id": 1, "optional": {"subtree_prefix": "x"}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"sha": "a" * 40, "repository_id": 1, "optional": {"subtree_prefix": "x"}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"repository_id": 0, "optional": {"subtree_prefix": "x"}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"repository_id": True, "optional": {"subtree_prefix": "x"}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"repository_id": 1, "optional": {}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"repository_id": 1, "optional": {"subtree_prefix": "/abs"}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"repository_id": 1, "optional": {"subtree_prefix": "a/../b"}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"repository_id": 1, "optional": {"subtree_prefix": "x", "not_in_parent": []}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"repository_id": 1, "optional": {"subtree_prefix": "x", "mirrored_from_parent": []}}}},
        {"schema": "child-heads/1", "ref": "main", "heads": {
            "a/b": {"repository_id": 1, "optional": {"subtree_prefix": "x", "mirrored_from_parent": {"": "a"}}}}},
    ]
    for doc in samples:
        try:
            heads.validate_heads(doc)
        except ValueError:
            pass
    row = {"drift": True, "mirrors": {"README.md": "differs"}, "identical": False, "error": "x"}
    heads.failed({"children": [row]}, fail_on_drift=True, fail_on_diff=True)
    heads.failed(
        {"children": [{"drift": False, "mirrors": {"README.md": "identical"}, "identical": True}]},
        fail_on_drift=False, fail_on_diff=False,
    )


def measure(coverage_module) -> dict:
    directory = Path(tempfile.mkdtemp(prefix="coverage-min-"))
    data_file = directory / "coverage.dat"
    json_path = directory / "coverage.json"
    cov = coverage_module.Coverage(data_file=str(data_file), branch=True, config_file=False)
    cov.start()
    try:
        exercise()
    finally:
        cov.stop()
        cov.save()
    loaded = coverage_module.Coverage(data_file=str(data_file), branch=True, config_file=False)
    loaded.load()
    measured = [path for path in loaded.get_data().measured_files() if path.endswith("check_child_heads.py")]
    if len(measured) != 1:
        raise SystemExit(f"check_child_heads.py が測れていない: {measured}")
    _fn, statements, excluded, missing, _formatted = loaded.analysis2(measured[0])
    loaded.json_report(outfile=str(json_path), include=["*check_child_heads.py"])
    summary = json.loads(json_path.read_text(encoding="utf-8"))["files"]
    file_summary = next(iter(summary.values()))["summary"]
    return {
        "statements": list(statements),
        "missing": list(missing),
        "excluded": list(excluded),
        "summary": {key: file_summary[key] for key in _SUMMARY},
    }


def _locked_coverage_version() -> str:
    """uv.lock に書いてある版の pure wheel を取る。下限を足すのではなく、入っている版と比べる。"""
    name = None
    for line in (ROOT / "uv.lock").read_text(encoding="utf-8").splitlines():
        if line.startswith("name = "):
            name = line.split("=", 1)[1].strip().strip('"')
        elif line.startswith("version = ") and name == "coverage":
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("uv.lock に coverage が無い")


def _load_cdn():
    _coverage_paths()
    if importlib.util.find_spec("coverage") is not None:
        raise SystemExit("coverage が入っている。--impl cdn は coverage なしの環境で動かす")
    import fetch_module

    spec = fetch_module.resolve("coverage", _locked_coverage_version())
    wheel = fetch_module.fetch(spec, ROOT / ".cdn-cache")
    sys.path.insert(0, str(wheel))
    return importlib.import_module("coverage")


def run_coverage(argv=None) -> int:
    _coverage_paths()
    parser = argparse.ArgumentParser(description=COVERAGE_DOC.splitlines()[0])
    parser.add_argument("--impl", choices=["real", "cdn"], required=True)
    parser.add_argument("out")
    args = parser.parse_args(argv)
    if args.impl == "cdn":
        module = _load_cdn()
    else:
        if importlib.util.find_spec("coverage") is None:
            raise SystemExit("coverage が無い。--impl real は coverage のある環境で動かす")
        import coverage as module
    result = measure(module)
    text = json.dumps(result, ensure_ascii=False, sort_keys=True)
    Path(args.out).write_text(text, encoding="utf-8")
    origin = Path(module.__file__).as_posix()
    print(f"coverage={args.impl} statements={len(result['statements'])} missing={len(result['missing'])} from {origin}")
    return 0


# ==== 入口
COMMANDS = {
    "survey": survey,
    "trace-surface": trace_surface,
    "trace-drivers": drivers,
    "trace-third-party": trace_third_party,
    "selectolax": run_selectolax,
    "httpx": run_httpx,
    "coverage": run_coverage,
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="scripts/stdlib_min.py", description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=COMMANDS, help="どの処理を走らせるか")
    ap.add_argument("args", nargs=argparse.REMAINDER, help="その処理に渡す引数")
    a = ap.parse_args(argv)
    sys.argv[0] = f"scripts/stdlib_min.py {a.command}"   # 各処理の argparse の使い方の行に、ファイルと処理の名前を出す
    return COMMANDS[a.command](a.args)


if __name__ == "__main__":
    raise SystemExit(main())
