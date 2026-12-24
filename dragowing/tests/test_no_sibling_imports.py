"""DRAgoWing は Aoi の兄弟サブプロジェクト（pythdragoras など）と Aoi の scripts/ を import しない。

使ってよいのは、標準ライブラリ、pytest、このリポジトリの
モジュール（checkout root の dragowing.py と dragolib）だけ。
既知の例外は KNOWN_EXCEPTIONS に (ファイル, 対象) で書く。
例外が使われなくなったら、このテストが落ちるので消す。Aoi の dragowing/ でも同じ結果になる。
"""
import subprocess, sys
from pathlib import Path

from dragolib import load_vendored

ROOT = Path(__file__).resolve().parents[1]
fleet = load_vendored("dragowing_fleet_check", "vendor/fleet_check.py")
SKIP_DIRS = {".git", ".venv", ".test-deps", "build", "__pycache__"}
THIRD_PARTY = {"pytest"}
# Aoi の pyproject の pythonpath にある兄弟と、Aoi の scripts/。dragowing 自身は含めない。
SIBLING_DIRS = ("blueprobe", "queryu", "pythdragoras", "nagoyaction", "sakanalytics", "scripts")
KNOWN_EXCEPTIONS = {
    # The parent's fleet_check.check_scripts globs this repository's own scripts/ (not Aoi's scripts/).
    ("vendor/fleet_check.py", "path:scripts/*"),
    # The benchmark regressions load this repository's own scripts helpers.
    ("tests/test_fleet.py", "path:scripts/benchmark_overlap.py"),
    ("tests/test_fleet.py", "path:scripts/ci_checks.py"),
    # Explicit cross-repository replay of Aoi’s one recorded consumer, in a disposable checkout.
    ("tests/test_overlap_stdlib.py", "path:scripts/stdlib_min.py"),
    # Ironmate is an immutable reviewed source bundle in the browser room;
    # only its own modules can import the vendored package name.
    ("vendor/ironmate/ironlib/xlsx_ooxml.py", "import:ironlib"),
    ("vendor/ironmate/ironlib/xml_structure.py", "import:ironlib"),
    # 📜 json_structure's own CLI (ironmate.py toon); DRAgoWing calls only its readers and dump_toon.
    ("vendor/ironmate/ironlib/json_structure.py", "import:ironlib"),
    # 🖼️ plotly.py is only a reference for static_svg's figure JSON; the test skips when it is absent.
    ("tests/test_static_svg.py", "import:plotly"),
    # The locked pages dependency is used only by the heatmap builder and its direct regression.
    ("scripts/build_heatmap_page.py", "import:pysaiyanweboo"),
    # Shared inspector from the same locked pages package; not Aoi’s sibling checkout.
    ("scripts/build_heatmap_page.py", "import:pswlib"),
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
    # The line chart's scroll strip is checked under the same host CSS that PySaiyanWeBoo gives a figure.
    ("tests/graph_browser_fixture.py", "import:pswlib"),
    # The declarative CI entry point (scripts/ci_checks.py) runs this repository's own scripts helpers.
    ("scripts/ci_checks.py", "path:scripts/build_heatmap_page.py"),
    # QueRyu の queryulib.ask。場所は Aoi の aoi.py が入れる（conftest.py）
    ("tests/test_figures.py", "import:queryulib"),
    ("tests/test_forms.py", "import:queryulib"),
    # 上のテストが import する兄弟の path は、AOI_ROOT の Aoi の aoi.py（environment()）に聞く
    ("conftest.py", "import:aoi"),
    ("tests/test_dragowing.py", "path:scripts"),
    # テストのデータの場所は AOI_ROOT の Aoi の aoi_paths に聞く（conftest.py が AOI_ROOT を sys.path に足す）
    ("tests/test_figures.py", "import:aoi_paths"),
    ("tests/test_forms.py", "import:aoi_paths"),
}


def _local_modules():
    names = {p.stem for p in ROOT.glob("*.py")} | {p.stem for p in (ROOT / "tests").glob("*.py")}
    # dragowing.py と dragolib/・reports/ は同梱。
    names.add("dragowing")
    if (ROOT / "dragolib").is_dir():
        names.add("dragolib")
    if (ROOT / "reports").is_dir():
        names.add("reports")
    return names


def find_uses():
    # The parent's fleet_check.sibling_uses reads every file; this file names the patterns, so it is left out.
    return fleet.sibling_uses(ROOT, SIBLING_DIRS, allowed=THIRD_PARTY | _local_modules(), skip_dirs=SKIP_DIRS,
                              exclude=(Path(__file__),))


def test_no_sibling_subproject_imports():
    found = find_uses()
    unexpected, stale = found - KNOWN_EXCEPTIONS, KNOWN_EXCEPTIONS - found
    assert not (unexpected or stale), (
        f"Aoi の兄弟サブプロジェクトか scripts/ を使っている: {sorted(unexpected)}; "
        f"使われなくなった例外を KNOWN_EXCEPTIONS から消す: {sorted(stale)}"
    )


def test_script_exceptions_are_limited_to_exact_files(tmp_path):
    local_test = "tests/test_fleet.py"
    assert (local_test, "path:scripts/benchmark_overlap.py") in KNOWN_EXCEPTIONS
    for index, (rel, code) in enumerate((
        (local_test, "from scripts import benchmark_overlap"),
        (local_test, "path = 'scripts/other.py'"),
        ("tests/other.py", "path = 'scripts/benchmark_overlap.py'"),
        ("tests/test_overlap_stdlib.py", "from scripts import stdlib_min"),
        ("tests/test_overlap_stdlib.py", "path = 'scripts/other.py'"),
        ("tests/other.py", "path = 'scripts/stdlib_min.py'"),
    )):
        case = tmp_path / str(index)
        (case / rel).parent.mkdir(parents=True)
        (case / rel).write_text(code + "\n", encoding="utf-8")
        uses = fleet.sibling_uses(case, SIBLING_DIRS)
        assert uses and not uses.intersection(KNOWN_EXCEPTIONS)


def test_stdlib_entry_does_not_eagerly_import_optional_engines(tmp_path):
    """The generic renderer must not import optional scientific engines on entry."""
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(ROOT)!r})\n"
        "import dragowing\n"
        "assert callable(dragowing.render_report)\n"
        "assert not any(name == 'dragolib' or name.startswith('dragolib.') for name in sys.modules)\n"
        "assert 'polars' not in sys.modules and 'numpy' not in sys.modules\n"
        "print('scientific engines absent')\n"
    )
    proc = subprocess.run([sys.executable, "-I", "-S", "-c", code],
                          cwd=tmp_path, text=True, capture_output=True, timeout=20, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "scientific engines absent" in proc.stdout


def test_canonical_dragowing_import_has_no_synthetic_package(tmp_path):
    code = (
        "import sys, importlib.util; import dragowing; "
        "assert dragowing.__name__ == 'dragowing'; "
        "assert not hasattr(dragowing, '__path__'); "
        "assert importlib.util.find_spec('dragolib.overlap') is None; "
        "assert 'dragowing.dragowing' not in sys.modules; "
        "assert '_dragowing_alpha' not in sys.modules"
    )
    import os
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    proc = subprocess.run([sys.executable, "-S", "-c", code], cwd=tmp_path,
                          env=env, capture_output=True, text=True, timeout=20)
    assert proc.returncode == 0, proc.stderr
