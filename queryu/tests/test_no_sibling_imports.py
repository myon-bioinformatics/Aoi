"""QueRyu は隣のディレクトリ（../blueprobe など）を読まない。兄弟の場所は呼び出し側が入れる。

Aoi では aoi.py（``python aoi.py queryu …``、``import aoi``）が入れ、単独では BlueProbe の最新 main の
checkout を PYTHONPATH で渡す。QueRyu の中に兄弟を探す処理は置かない。
"""
import ast, os, subprocess, sys
from pathlib import Path

import pytest

import queryu

ROOT = Path(__file__).resolve().parents[1]
SOURCES = sorted(p for p in ROOT.rglob("*.py")
                 if not {"tests", "vendor", ".test-deps", ".venv", "build"} & set(p.relative_to(ROOT).parts))
SIBLINGS = {"blueprobe", "sakanalytics", "pythdragoras", "nagoyaction", "dragowing"}


def _sibling_path_uses(path: Path):
    """``.parent`` / ``.parents[...]`` と兄弟名の文字列を ``/`` でつなぐ式、と sys.path の操作を探す。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            text = ast.unparse(node)
            if ".parent" in text and any(f"'{s}'" in text or f'"{s}"' in text for s in SIBLINGS):
                yield node.lineno, text
        if isinstance(node, ast.Call) and "sys.path" in ast.unparse(node.func):
            text = ast.unparse(node)
            if any(s in text for s in SIBLINGS) or "parents[" in text or ".parent" in text:
                yield node.lineno, text


def test_sources_do_not_reach_siblings_by_relative_path():
    found = {str(p.relative_to(ROOT)): list(_sibling_path_uses(p)) for p in SOURCES}
    assert {k: v for k, v in found.items() if v} == {}


def test_blueprobe_modules_come_from_the_expected_checkout(aoi_root):
    import blueprobe
    from probelib import npb_calendar
    from probelib import npb_team_annual
    pinned = [Path(p).resolve() for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
    for module in (blueprobe, npb_calendar, npb_team_annual):
        origin = Path(module.__file__).resolve()
        if ROOT == aoi_root / "queryu":
            expected = aoi_root / "blueprobe" / (module.__name__.replace(".", "/") + ".py")
            assert origin == expected.resolve()
        else:
            assert origin.parent != (ROOT.parent / "blueprobe").resolve(), origin
            assert (origin.parent if module is blueprobe else origin.parent.parent) in pinned, (origin, pinned)


def test_cli_entry_point_does_not_add_a_sibling(tmp_path, aoi_root):
    # __main__ の経路（python queryu.py）でも、隣の ../blueprobe を足さずに PYTHONPATH の BlueProbe を使う
    code = (
        "import runpy, sys\n"
        f"sys.argv = [{str(ROOT / 'queryu.py')!r}, '--help']\n"
        "try:\n"
        "    runpy.run_path(sys.argv[0], run_name='__main__')\n"
        "except SystemExit:\n"
        "    pass\n"
        "import blueprobe\n"
        "print('BLUEPROBE=' + blueprobe.__file__)\n"
        "print('\\n'.join(sys.path))\n"
    )
    env = os.environ.copy()
    embedded = ROOT == aoi_root / "queryu"
    if embedded:
        env["PYTHONPATH"] = str(aoi_root / "blueprobe")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=tmp_path, env=env)
    lines = out.stdout.splitlines()
    if embedded:
        assert "BLUEPROBE=" + str(aoi_root / "blueprobe" / "blueprobe.py") in lines
    else:
        assert str(ROOT.parent / "blueprobe") not in lines
    origin = Path(next(l for l in lines if l.startswith("BLUEPROBE="))[len("BLUEPROBE="):]).resolve()
    if not embedded:
        assert origin.parent != (ROOT.parent / "blueprobe").resolve()


def _conftest_guard():
    """The root conftest.py as a separate module, to call its origin guards directly."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("queryu_conftest_guard", ROOT / "conftest.py")
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    return guard


def test_import_guard_preserves_standalone_and_embedded_contracts(aoi_root):
    check = _conftest_guard()._blueprobe_origin_is_allowed
    root = Path("/example/aoi")
    own = root / "blueprobe" / "blueprobe.py"
    external = Path("/example/pinned-blueprobe/blueprobe.py")
    assert check(own, root, root / "queryu")
    assert not check(external, root, root / "queryu")
    assert not check(root / "wrong" / "blueprobe.py", root, root / "queryu")
    assert check(external, root, Path("/example/QueRyu"))
    assert not check(own, root, Path("/example/QueRyu"))


def test_own_module_origin_must_be_this_checkout(tmp_path):
    check = _conftest_guard()._own_module_origin_is_allowed
    root = tmp_path / "aoi"
    here = root / "queryu"
    assert check(here / "queryulib" / "ask.py", here)
    assert not check(root / "pythdragoras" / "ask.py", here)


def test_origin_guard_covers_new_modules_without_a_fixed_name_list(monkeypatch, tmp_path):
    from types import SimpleNamespace

    guard = _conftest_guard()
    modules = {"queryu": SimpleNamespace(__file__=str(ROOT / "queryu.py")),
               "queryulib.emoji": SimpleNamespace(__file__=str(ROOT / "queryulib/emoji.py")),
               "other_package": SimpleNamespace(__file__=str(tmp_path / "other.py"))}
    monkeypatch.setattr(guard, "sys", SimpleNamespace(modules=modules))
    def unexpected_aoi_lookup():
        pytest.fail("QueRyu's own origin guard must not resolve AOI_ROOT")

    monkeypatch.setattr(guard, "_root", unexpected_aoi_lookup)
    session = SimpleNamespace(exitstatus=pytest.ExitCode.OK, config=SimpleNamespace(
        pluginmanager=SimpleNamespace(get_plugin=lambda name: None)))
    guard.pytest_sessionfinish(session, pytest.ExitCode.OK)
    assert session.exitstatus == pytest.ExitCode.OK
    modules["queryulib.future_feature"] = SimpleNamespace(__file__=str(tmp_path / "foreign.py"))
    guard.pytest_sessionfinish(session, pytest.ExitCode.OK)
    assert session.exitstatus == pytest.ExitCode.TESTS_FAILED


def test_no_aoi_layout_files_or_default_cycle():
    assert not (ROOT / "aoi_paths.py").exists()
    assert not (ROOT / "queryulib" / "aoi_layout.py").exists()
    for path in SOURCES:
        if path.name == "conftest.py":  # テストの土台は Aoi の場所を AOI_ROOT で受け取る
            continue
        text = path.read_text(encoding="utf-8")
        assert "c001-chunichi" not in text, path
        assert "aoi_layout" not in text and "aoi_paths" not in text, path


def test_canonical_imports_do_not_register_legacy_names():
    from queryulib import ask, bank, suggest
    from nagoyalib import inbox
    assert inbox.answer_results is ask.answer_results
    assert inbox.cache_key is bank.cache_key
    assert all(name not in sys.modules for name in ("ask", "bank", "suggest", "inbox"))
    assert suggest.__name__ == "queryulib.suggest"

def test_query_modules_have_no_flat_import_fallback():
    root = Path(__file__).resolve().parents[1]
    for name in ("ask.py", "bank.py"):
        tree = ast.parse((root / "queryulib" / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                assert node.module not in {"ask", "bank", "suggest"}
            elif isinstance(node, ast.Import):
                assert all(alias.name not in {"ask", "bank", "suggest"} for alias in node.names)
            elif isinstance(node, ast.If):
                assert "__package__" not in ast.unparse(node.test)
