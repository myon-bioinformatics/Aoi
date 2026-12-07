"""DRAgoWing は Aoi の兄弟サブプロジェクト（pythdragoras など）と Aoi の scripts/ を import しない。

使ってよいのは、標準ライブラリ、pyproject の dev の依存（polars / numpy）と pytest、このリポジトリの
モジュール（checkout root の dragowing.py と draglib）だけ。
既知の例外は KNOWN_EXCEPTIONS に (ファイル, 対象) で書く。
例外が使われなくなったら、このテストが落ちるので消す。Aoi の dragowing/ でも同じ結果になる。
"""
import ast, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", ".test-deps", "build", "__pycache__"}
THIRD_PARTY = {"polars", "numpy", "pytest"}
# Aoi の pyproject の pythonpath にある兄弟と、Aoi の scripts/。dragowing 自身は含めない。
SIBLING_DIRS = ("blueprobe", "queryu", "pythdragoras", "nagoyaction", "sakanalytics", "scripts")
KNOWN_EXCEPTIONS = {
    # The parent's fleet_check.check_scripts globs this repository's own scripts/ (not Aoi's scripts/).
    ("vendor/fleet_check.py", "path:scripts/*"),
    # The benchmark regressions load this repository's own scripts helpers.
    ("tests/test_fleet.py", "path:scripts/benchmark_overlap.py"),
    ("tests/test_fleet.py", "path:scripts/ci_checks.py"),
    # The locked pages dependency is used only by the heatmap builder and its direct regression.
    ("scripts/build_heatmap_page.py", "import:pysaiyanweboo"),
    ("tests/test_heatmap_page.py", "import:pysaiyanweboo"),
    ("tests/test_heatmap_page.py", "path:scripts/build_heatmap_page.py"),
    # This fixture is only run with BrowserTestKit’s locked browser test group.
    ("tests/graph_browser_fixture.py", "import:btk"),
    ("tests/graph_browser_fixture.py", "import:btklib"),
    ("tests/graph_browser_fixture.py", "import:playwright"),
    ("tests/check_heatmap_png.py", "import:btk"),
    ("tests/check_heatmap_png.py", "import:btklib"),
    ("tests/check_heatmap_png.py", "import:playwright"),
    # The CI-only evidence review uses the same provider's locked pages group.
    ("tests/graph_browser_fixture.py", "import:pysaiyanweboo"),
    # The declarative CI entry point (scripts/ci_checks.py) runs this repository's own scripts helpers.
    ("scripts/ci_checks.py", "path:scripts/build_heatmap_page.py"),
    ("scripts/ci_checks.py", "path:scripts/run_stdlib_paths.py"),
    # PythDRagoras の propositions と rule_search、QueRyu の queryulib.ask。場所は Aoi の aoi.py が入れる（conftest.py）
    ("tests/test_forms.py", "import:pythlib"),
    ("tests/test_figures.py", "import:pythlib"),
    ("tests/test_figures.py", "import:queryulib"),
    ("tests/test_forms.py", "import:queryulib"),
    # 上のテストが import する兄弟の path は、AOI_ROOT の Aoi の aoi.py（environment()）に聞く
    ("conftest.py", "import:aoi"),
    ("tests/test_dragowing.py", "path:scripts"),
    # テストのデータの場所は AOI_ROOT の Aoi の aoi_paths に聞く（conftest.py が AOI_ROOT を sys.path に足す）
    ("tests/test_figures.py", "import:aoi_paths"),
    ("tests/test_forms.py", "import:aoi_paths"),
    # 実験の入口。本番のモジュールは Aoi の scripts/ を import しない。
    ("tests/test_stdlib_paths.py", "path:scripts"),
}


def _sources():
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT)
        # このファイルは検出用の名前を文字列で持つので、自分は対象にしない
        if not SKIP_DIRS.intersection(rel.parts[:-1]) and path != Path(__file__).resolve():
            yield rel.as_posix(), path


def _local_modules():
    names = {p.stem for p in ROOT.glob("*.py")} | {p.stem for p in (ROOT / "tests").glob("*.py")}
    # dragowing.py と draglib/・reports/ は同梱。
    names.add("dragowing")
    if (ROOT / "draglib").is_dir():
        names.add("draglib")
    if (ROOT / "reports").is_dir():
        names.add("reports")
    return names


def _uses(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield "import:" + alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield "import:" + node.module.split(".")[0]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value.strip("/")
            if any(value == d or value.startswith(d + "/") for d in SIBLING_DIRS):
                yield "path:" + value


def find_uses():
    allowed = set(sys.stdlib_module_names) | THIRD_PARTY | _local_modules()
    found = set()
    for rel, path in _sources():
        for use in _uses(ast.parse(path.read_text(encoding="utf-8"), filename=rel)):
            if use.startswith("path:") or use[len("import:"):] not in allowed:
                found.add((rel, use))
    return found


def test_no_sibling_subproject_imports():
    unexpected = find_uses() - KNOWN_EXCEPTIONS
    assert not unexpected, f"Aoi の兄弟サブプロジェクトか scripts/ を使っている: {sorted(unexpected)}"


def test_known_exceptions_are_still_used():
    stale = KNOWN_EXCEPTIONS - find_uses()
    assert not stale, f"使われなくなった例外を KNOWN_EXCEPTIONS から消す: {sorted(stale)}"


def test_detector_catches_imports_and_paths():
    code = ("import sakanalytics.x\nfrom queryu import a\nfrom . import b\nimport json\n"
            "p = 'scripts/x.py'\nq = '/pythdragoras/'\nr = 'cycles/c001'\ns = 'scriptsx'\n")
    uses = set(_uses(ast.parse(code)))
    assert {"import:sakanalytics", "import:queryu", "import:json", "path:scripts/x.py", "path:pythdragoras"} == uses


def test_benchmark_exception_is_limited_to_the_local_helper():
    local_test = "tests/test_fleet.py"
    assert (local_test, "path:scripts/benchmark_overlap.py") in KNOWN_EXCEPTIONS
    for rel, code in (
        (local_test, "from scripts import benchmark_overlap"),
        (local_test, "path = 'scripts/other.py'"),
        ("tests/other.py", "path = 'scripts/benchmark_overlap.py'"),
    ):
        uses = {(rel, use) for use in _uses(ast.parse(code))}
        assert uses and not uses.intersection(KNOWN_EXCEPTIONS)


def test_stdlib_entry_does_not_eagerly_import_native_overlap(tmp_path):
    """The generic renderer must not import optional scientific engines on entry."""
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(ROOT)!r})\n"
        "import dragowing\n"
        "assert callable(dragowing.render_report)\n"
        "assert not any(name == 'draglib' or name.startswith('draglib.') for name in sys.modules)\n"
        "assert 'polars' not in sys.modules and 'numpy' not in sys.modules\n"
        "print('native overlap stays opt-in')\n"
    )
    proc = subprocess.run([sys.executable, "-I", "-S", "-c", code],
                          cwd=tmp_path, text=True, capture_output=True, timeout=20, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "native overlap stays opt-in" in proc.stdout


def test_canonical_dragowing_import_has_no_synthetic_package(tmp_path):
    code = (
        "import sys; import dragowing; from draglib import overlap; "
        "assert dragowing.__name__ == 'dragowing'; "
        "assert not hasattr(dragowing, '__path__'); "
        "assert overlap._dragowing is dragowing; "
        "assert 'dragowing.dragowing' not in sys.modules; "
        "assert '_dragowing_alpha' not in sys.modules"
    )
    import os
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    proc = subprocess.run([sys.executable, "-S", "-c", code], cwd=tmp_path,
                          env=env, capture_output=True, text=True, timeout=20)
    assert proc.returncode == 0, proc.stderr
