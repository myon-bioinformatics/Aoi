#!/usr/bin/env python3
"""依存の重いパッケージを、プロジェクトが実際に使う分だけの pure-Python `<pkg>_min.py` に縮める（実験）。

標準ライブラリだけで動く。ast で次を数える。

- survey: ソース全体で ``import <pkg> as X`` / ``from <pkg> import y`` を探し、``X.attr`` の参照をファイルごとに数える。
- analyze: 入口の関数かクラス（``path.py:func``）から、同じモジュールの関数呼び出しと、``mod.func(...)``
  （``mod`` がプロジェクトのモジュール名）と関数内の明示的な from import 呼び出しをたどり、到達した関数の中の ``X.attr`` だけを集める。
- generate: 集めた名前ごとに、下の実装表から pure-Python の実装を取り出して ``<pkg>_min.py`` を書く。
  numpy は C なので、実装表（shrink/numpy_linalg_min.py）は標準ライブラリでの忠実な書き直し。
  使う名前から ast で依存をたどり、必要なトップレベルの定義だけを切り出す。表にない名前があれば失敗して名前を出す。

    python scripts/shrink_module.py survey numpy
    python scripts/shrink_module.py analyze numpy dragowing/dragowing.py:load_overlap
    python scripts/shrink_module.py generate numpy dragowing/dragowing.py:load_overlap queryu/queryulib/suggest.py:suggest \\
        --out shrink/numpy_min.py [--check]

制限: 配列のメソッドや演算子（``a.sum()``、``~a``、``a[i, j]``）は型がわからないので ast では拾えない。
それらは ndarray（1 次元と 2 次元）にまとめて常に入れる。クラスは中のメソッド全体をたどる。動的な import や getattr は追わない。
"""
from __future__ import annotations

import argparse
import ast
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".venv", ".git", ".test-deps", "node_modules", "__pycache__", ".pytest_cache"}


def _py_files(root: Path):
    for p in sorted(root.rglob("*.py")):
        if not SKIP & set(p.relative_to(root).parts):
            yield p


def _inspect(path: Path, pkg: str) -> tuple[ast.Module, set[str], dict[str, str]]:
    """Parse once, attaching parents and collecting package aliases in one walk."""
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    mods, names = set(), {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            child._parent = node  # 連鎖の途中の Attribute を二重に数えない
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == pkg:
                    mods.add(a.asname or pkg)
        elif isinstance(node, ast.ImportFrom) and node.module == pkg:
            for a in node.names:
                names[a.asname or a.name] = a.name
        elif (
            isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and (node.value.func.id == f"_load_{pkg}_min" or _vendored_min_call(node.value, pkg))
        ):
            # 同梱の最小版を読む `np = _load_numpy_min()` と、正本の
            # `np = load_vendored("…", "vendor/numpy_min.py")` も pkg の別名として扱う。
            for t in node.targets:
                if isinstance(t, ast.Name):
                    mods.add(t.id)
    return tree, mods, names


def _vendored_min_call(call: ast.Call, pkg: str) -> bool:
    """``load_vendored(<名前>, "…/<pkg>_min.py")``（cli_args / queryu の正本の読み込み）か。"""
    return (call.func.id == "load_vendored" and len(call.args) == 2 and not call.keywords
            and all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in call.args)
            and call.args[1].value.endswith(f"/{pkg}_min.py"))


def _attr_chain(node: ast.AST) -> list[str] | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return [node.id, *reversed(parts)]
    return None


def _uses(node: ast.AST, mods: set[str], names: dict[str, str]) -> Counter:
    found = Counter()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute) and not isinstance(getattr(sub, "_parent", None), ast.Attribute):
            chain = _attr_chain(sub)
            if chain and chain[0] in mods and len(chain) > 1:
                found[".".join(chain[1:])] += 1
        elif isinstance(sub, ast.Name) and sub.id in names:
            found[names[sub.id]] += 1
    return found


def survey(pkg: str, root: Path = ROOT) -> dict[str, Counter]:
    out = {}
    for p in _py_files(root):
        try:
            tree, mods, names = _inspect(p, pkg)
        except SyntaxError:
            continue
        if mods or names:
            out[str(p.relative_to(root))] = _uses(tree, mods, names)
    return out


def _module_index(root: Path) -> dict[str, list[Path]]:
    index: dict[str, list[Path]] = {}
    for p in _py_files(root):
        index.setdefault(p.stem, []).append(p)
    return index


def analyze(pkg: str, entries: list[str], root: Path = ROOT) -> tuple[Counter, list[str]]:
    """入口から到達する関数で使う属性と、たどった関数の一覧。"""
    root = root.resolve()
    index = _module_index(root)
    modules: dict[Path, tuple[dict[str, ast.AST], set[str], dict[str, str]]] = {}

    def module_of(path: Path):
        if path not in modules:
            tree, mods, names = _inspect(path, pkg)
            definitions = {n.name: n for n in tree.body
                           if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
            modules[path] = definitions, mods, names
        return modules[path]

    def funcs(path: Path) -> dict[str, ast.AST]:
        return module_of(path)[0]

    def local_imports(path: Path, fn: ast.AST):
        """Resolve explicit function-local imports against the caller's source tree."""
        bindings = {}
        for node in ast.walk(fn):
            if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
                continue
            for directory in (path.parent, *path.parent.parents):
                if not directory.is_relative_to(root):
                    break
                candidate = directory.joinpath(*node.module.split(".")).with_suffix(".py")
                if not candidate.is_file():
                    continue
                candidate = candidate.resolve()
                if not candidate.is_relative_to(root):
                    raise ValueError(f"import source outside analysis root: {candidate}")
                definitions = funcs(candidate)
                for alias in node.names:
                    if alias.name in definitions:
                        bindings.setdefault(alias.asname or alias.name, set()).add((candidate, alias.name))
                break
        return bindings

    todo = []
    for e in entries:
        file, sep, func = e.partition(":")
        path = (root / file).resolve()
        if not sep or not path.is_relative_to(root) or not path.is_file() or func not in funcs(path):
            raise ValueError(f"analysis entry not found: {e}")
        todo.append((path, func))
    seen, used = set(), Counter()
    while todo:
        path, name = todo.pop()
        if (path, name) in seen:
            continue
        seen.add((path, name))
        local, mods, names = module_of(path)
        fn = local.get(name)
        if fn is None:
            continue
        used += _uses(fn, mods, names)
        imported = local_imports(path, fn)
        for sub in ast.walk(fn):
            if not isinstance(sub, ast.Call):
                continue
            f = sub.func
            if isinstance(f, ast.Name) and f.id in imported:
                todo.extend(sorted(imported[f.id]))
            elif isinstance(f, ast.Name) and f.id in local:
                todo.append((path, f.id))
            elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in index:
                for cand in index[f.value.id]:
                    if f.attr in funcs(cand):
                        todo.append((cand.resolve(), f.attr))
    visited = sorted(f"{p.relative_to(root)}:{n}" for p, n in seen if n in funcs(p))
    return used, visited


# ---- numpy の実装表は shrink/numpy_linalg_min.py（親の tools/stdlib_min から同梱）。名前 -> トップレベルの定義 ----
# generate は使う名前から ast で依存をたどり、必要な定義だけを切り出す。ndarray は配列のメソッドや
# 演算子を ast で拾えないので常に入れる。``linalg.X`` は使う X だけを持つ ``class linalg`` を組み立てる。
NUMPY_TABLE = ROOT / "shrink" / "numpy_linalg_min.py"
_TABLE_SURFACE = {"linalg", "__all__", "__version__"}   # 表の公開面。生成物は自分で組み立てる
ALWAYS = ["ndarray", "BACKEND"]  # メソッドや演算子は ast で拾えない。BACKEND は lapack か stdlib かを示す


def _top_defs(tree: ast.Module) -> list[tuple[set[str], ast.stmt]]:
    out = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            out.append(({node.name}, node))
        elif isinstance(node, ast.Assign):
            out.append(({t.id for t in node.targets if isinstance(t, ast.Name)}, node))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            out.append(({node.target.id}, node))
        else:
            out.append((set(), node))  # import や docstring
    return out


def generate_numpy(names: list[str], sources: list[str], impls: str | None = None) -> str:
    text = NUMPY_TABLE.read_text(encoding="utf-8") if impls is None else impls
    tree = ast.parse(text)
    defs = _top_defs(tree)
    by_name = {n: node for ns, node in defs for n in ns if n not in _TABLE_SURFACE}
    linalg = sorted(n.split(".", 1)[1] for n in names if n.startswith("linalg."))
    roots = [n for n in names if not n.startswith("linalg.")] + linalg + ALWAYS
    missing = sorted(n for n in names if n != "linalg" and (n.split(".", 1)[1] if n.startswith("linalg.") else n) not in by_name)
    if "linalg" in names and not linalg:
        missing.append("linalg")
    if missing:
        raise SystemExit(f"numpy_min の実装表にない名前: {missing}")
    keep: set[str] = set()
    todo = [n for n in roots if n in by_name]
    while todo:
        n = todo.pop()
        if n in keep:
            continue
        keep.add(n)
        for sub in ast.walk(by_name[n]):
            if isinstance(sub, ast.Name) and sub.id in by_name and sub.id not in keep:
                todo.append(sub.id)
    lines = text.splitlines(keepends=True)
    chunks = []
    for ns, node in defs:
        if isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant):
            continue  # 実装表の docstring
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            continue
        if ns and not ns & keep:
            continue
        start = node.decorator_list[0].lineno if getattr(node, "decorator_list", None) else node.lineno
        chunks.append("".join(lines[start - 1:node.end_lineno]).rstrip() + "\n")
    if linalg:
        chunks.append("class linalg:\n" + "".join(f"    {n} = staticmethod({n})\n" for n in linalg))
    head = (
        '"""numpy の最小版。scripts/shrink_module.py が生成した。手で直さない。\n\n'
        "入口: " + ", ".join(sources) + "\n"
        "使う名前: " + ", ".join(sorted(names)) + '\n"""\n'
        "from __future__ import annotations\n\n"
    )
    exported = sorted({n for n in names if "." not in n} | {"ndarray"} | ({"linalg"} if linalg else set()))
    return head + "\n\n".join(chunks) + "\n\n__all__ = " + repr(exported) + "\n__version__ = \"0+min\"\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("command", choices=["survey", "analyze", "generate"])
    p.add_argument("package")
    p.add_argument("entries", nargs="*")
    p.add_argument("--out")
    p.add_argument("--check", action="store_true")
    a = p.parse_args(argv)
    if a.command == "survey":
        total = Counter()
        for f, c in survey(a.package).items():
            total += c
            print(f"{f}: {sum(c.values())} uses, {len(c)} names: " + ", ".join(f"{k}×{v}" for k, v in c.most_common()))
        print(f"TOTAL: {sum(total.values())} uses of {len(total)} names")
        return 0
    used, visited = analyze(a.package, a.entries)
    if a.command == "analyze":
        print("reached:", *visited, sep="\n  ")
        print("uses:", ", ".join(f"{k}×{v}" for k, v in sorted(used.items())))
        return 0
    if a.package != "numpy":
        raise SystemExit("generate は今は numpy だけ")
    text = generate_numpy(sorted(used), a.entries)
    out = Path(a.out)
    if a.check:
        if not out.exists() or out.read_text(encoding="utf-8") != text:
            print(f"{out} が生成結果と違う。generate し直す", file=sys.stderr)
            return 1
        print(f"{out} ok")
        return 0
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out}: {', '.join(sorted(used))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
