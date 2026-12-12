"""Offline checks for `scripts/stdlib_min.py survey`.
"""

import json
import subprocess
import sys
import textwrap
from difflib import unified_diff
from itertools import islice
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vendor"))
from cli_args import run_cli  # noqa: E402


# ==== survey

ROOT = Path(__file__).resolve().parents[1]
SURVEY = ROOT / "scripts" / "stdlib_min.py"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")


def _project(tmp: Path) -> None:
    _write(tmp / "pyproject.toml", """
        [project]
        name = "sample"
        version = "0"
        dependencies = ["polars>=1", "Markdown>=3"]
        [dependency-groups]
        dev = ["pytest>=8"]
    """)
    _write(tmp / "app.py", """
        import polars as pl
        import localmod

        def build(frame):
            return frame.select(pl.col("a") > 1)
    """)
    _write(tmp / "localmod.py", """
        def ready():
            return True
    """)
    _write(tmp / "markdown.py", """
        # A project file that happens to share the distribution's import name.
        def local():
            return "not-the-pypi-package"
    """)
    _write(tmp / "dyn.py", """
        import importlib
        markdown = importlib.import_module("markdown")
        def render(text):
            return markdown.markdown(text)
    """)
    _write(tmp / "child" / "use_pl.py", """
        import polars as pl
        pl.read_ndjson("x.jsonl")
    """)
    _write(tmp / "odd.py", """
        import importlib
        importlib.import_module(module_name)
    """)


def test_survey_counts_aliases_dynamic_imports_and_declared_names(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    _project(tmp_path)
    _write(tmp_path / ".deps" / "hidden.py", "import unwanted")
    _write(tmp_path / "scripts" / "stdlib_min.py", "import unwanted")
    _write(tmp_path / "odd.py", "import importlib\nimportlib.import_module(module_name)\n__import__('markdown.extra')\n__import__(unknown)\n__import__('markdown')\n")
    data = survey.survey_survey(tmp_path)
    assert set(data["packages"]) == {"polars", "markdown"}
    polars = data["packages"]["polars"]
    assert polars["files"] == 2
    assert polars["import_sites"] == 2
    assert polars["attributes"] == {"col": 1, "read_ndjson": 1}
    assert polars["by_tree"]["child"]["attributes"] == {"read_ndjson": 1}
    assert polars["by_tree"]["aoi"]["attributes"] == {"col": 1}
    assert data["packages"]["markdown"]["dynamic_import_sites"] == 3
    assert [row["dynamic_lines"] for row in data["sites"] if row["package"] == "markdown"] == [[2], [3, 5]]
    # ``markdown = import_module("markdown"); markdown.markdown`` is not an import alias.
    assert data["packages"]["markdown"]["attributes"] == {}
    assert data["packages"]["markdown"]["declared"][0]["name"] == "Markdown"
    assert any(row["name"] == "pytest" for row in data["declared_without_imports"])
    assert data["dynamic_nonliteral"] == [{"file": "odd.py", "line": 2}, {"file": "odd.py", "line": 4}]
    assert "localmod" not in data["packages"]


def test_import_inventory_static_and_dynamic_in_one_walk(monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    tree = survey.ast.parse(
        "import numpy.linalg as la, numpy\n"
        "from numpy.linalg import svd as decompose, norm\n"
        "from numpy import *\n"
        "from .numpy import ignored\n"
        "from . import ignored_too\n"
        "import polars as pl\n"
        "__import__('numpy.linalg')\n"
        "importlib.import_module('polars.io')\n"
        "importlib.import_module(module_name)\n"
        "__import__('')\n"
        "__import__()\n"
        "importlib.import_module(name='ignored')\n"
        "other_call('ignored')\n"
        "if enabled:\n"
        "    __import__('nested')\n"
        "__import__('last')\n"
        "__import__('numpy.random')\n"
        "__import__(unknown)\n"
        "la.solve(a, b)\n"
        "decompose(a)\n"
        "late.Client.send\n"
        "import httpx as late\n"
    )
    walk = survey.ast.walk
    calls = []

    def counted(node):
        calls.append(node)
        return walk(node)

    monkeypatch.setattr(survey.ast, "walk", counted)
    modules, names, counts, dynamic, references = survey._import_inventory(tree)
    assert calls == [tree]
    assert modules == {"la": ("numpy", "linalg"), "numpy": ("numpy", ""),
                       "pl": ("polars", ""), "late": ("httpx", "")}
    assert names == {"decompose": ("numpy", "linalg.svd"),
                     "norm": ("numpy", "linalg.norm")}
    assert counts == {"numpy": 4, "polars": 1, "httpx": 1}
    assert dynamic == {"numpy": [7, 17], "polars": [8], "*": [9, 10, 18],
                       "last": [16], "nested": [15]}
    assert tree.body[-2].value.value._parent is tree.body[-2].value
    assert survey.survey__uses(references, modules, names) == {
        "numpy": {"linalg.solve": 1, "linalg.svd": 1},
        "httpx": {"Client.send": 1},
    }
    assert calls == [tree]
    assert all(isinstance(node, (survey.ast.Attribute, survey.ast.Name))
               and not isinstance(getattr(node, "_parent", None), survey.ast.Attribute)
               for node in references)


def test_third_party_trace_counts_outermost_chains(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    monkeypatch.setattr(survey, "ROOT", tmp_path)
    _write(tmp_path / "app.py", "h.Client.send\nP()\nother.Client\nh[0].ignored\n"
           "import httpx as h\nfrom selectolax.lexbor import LexborHTMLParser as P\n"
           "h.Client.send\nP(text=html, **options)\n"
           "import importlib\nimportlib.import_module('fake.mod')\nimport localpkg\n")
    _write(tmp_path / "localpkg" / "child.py", "x = (")
    _write(tmp_path / ".venv" / "hidden.py", "import unwanted")
    calls = []
    discover = survey.survey_files

    def counted(root, skip):
        calls.append((root, skip))
        return discover(root, skip)

    monkeypatch.setattr(survey, "survey_files", counted)
    walks = []
    walk = survey.ast.walk

    def counted_walk(tree):
        walks.append(tree)
        return walk(tree)

    monkeypatch.setattr(survey.ast, "walk", counted_walk)
    found = survey.trace_third_party_survey()
    assert calls == [(tmp_path, survey.TRACE_THIRD_PARTY_SKIP)]
    assert len(walks) == 1
    assert found["attrs"] == {"httpx": {"Client.send": 2},
                             "selectolax": {"call P()": 1, "call P(text, **)": 1}}
    assert set(found["imports"]) == {"httpx", "selectolax"}
    assert found["dynamic"] == ["app.py:10 import_module('fake.mod')"]


def test_python_discovery_prunes_exclusions_and_rejects_incomplete(tmp_path, monkeypatch):
    import pytest

    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    _write(tmp_path / "z.py", "")
    _write(tmp_path / ".hidden" / "a.py", "")
    _write(tmp_path / ".venv" / "nested" / "excluded.py", "")
    assert survey.survey_files(tmp_path, {".venv"}) == [
        tmp_path / ".hidden" / "a.py", tmp_path / "z.py",
    ]

    from aoi_paths import load_cli_args
    probe = load_cli_args().load_vendored("aoi_stdlib_xprobe", ROOT / "vendor/xprobe.py")
    walk = probe.os.walk
    visited = []

    def checked_walk(*args, **kwargs):
        for directory, dirs, files in walk(*args, **kwargs):
            visited.append(Path(directory))
            yield directory, dirs, files

    monkeypatch.setattr(probe.os, "walk", checked_walk)
    assert len(survey.survey_files(tmp_path, {".venv"})) == 2
    assert tmp_path in visited and tmp_path / ".hidden" in visited
    assert not any(".venv" in p.relative_to(tmp_path).parts for p in visited)

    for field, value in (("truncated", True), ("errors", [{"path": "unreadable"}]),
                         ("skipped", [{"path": "link.py"}])):
        report = {"files": ["z.py"], "truncated": False, "errors": [], "skipped": []}
        report[field] = value
        monkeypatch.setattr(probe, "discover_files", lambda *a, **kw: report)
        with pytest.raises(ValueError, match="incomplete survey file discovery"):
            survey.survey_files(tmp_path, {".venv"})


def test_project_names_prunes_excluded_subtrees_without_changing_classification(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    _write(tmp_path / "app.py", "import namespace")
    _write(tmp_path / ".venv" / "private" / "ignored.py", "")
    _write(tmp_path / "child" / "node_modules" / "nested" / "hidden.py", "")
    _write(tmp_path / "child" / "local.py", "")
    _write(tmp_path / ".hidden" / "visible.py", "")
    (tmp_path / "namespace").mkdir()
    (tmp_path / "dotted.name").mkdir()
    (tmp_path / "directory.py").mkdir()
    (tmp_path / ".py").touch()
    walk = survey.os.walk
    visited = []

    def counted(*args, **kwargs):
        for directory, dirs, files in walk(*args, **kwargs):
            visited.append(Path(directory).relative_to(tmp_path).as_posix())
            yield directory, dirs, files

    monkeypatch.setattr(survey.os, "walk", counted)
    assert survey.project_names(tmp_path) == {
        "app", "child", "local", ".hidden", "visible", "namespace", "dotted.name", "directory",
    }
    assert set(visited) == {".", "child", ".hidden", "namespace", "dotted.name", "directory.py"}
    assert "namespace" not in survey.survey_survey(tmp_path)["packages"]


def test_shared_discovery_preserves_selection_declaration_basename_and_order(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    _write(tmp_path / "z" / "pyproject.toml", '[project]\ndependencies = ["Demo>=1"]')
    _write(tmp_path / "a" / "dev-requirements.txt", "demo>=2\n")
    _write(tmp_path / ".hidden" / "requirements.txt", "hidden-pkg\n")
    _write(tmp_path / ".venv" / "requirements.txt", "excluded\n")
    _write(tmp_path / "requirements" / "notes.txt", "not-a-declaration\n")
    _write(tmp_path / "requirements-dir" / "notes.txt", "not-a-declaration\n")
    _write(tmp_path / "app.py", "import demo\ndemo.call()")
    _write(tmp_path / ".hidden" / "extra.py", "import hidden_pkg")
    _write(tmp_path / ".py", "import demo")
    _write(tmp_path / ".venv" / "ignored.py", "import excluded")
    _write(tmp_path / "scripts" / "stdlib_min.py", "import ignored")
    calls = []
    discover = survey.survey_files

    def counted(root, skip, **kwargs):
        calls.append(kwargs.get("include", ("*.py",)))
        return discover(root, skip, **kwargs)

    monkeypatch.setattr(survey, "survey_files", counted)
    result = survey.survey_survey(tmp_path, matches=("app.py",))
    assert calls == [("*.py", "pyproject.toml", "*requirements*.txt")]
    assert set(result["packages"]) == {"demo"}
    assert [site["file"] for site in result["sites"]] == ["app.py"]
    assert result["packages"]["demo"]["attributes"] == {"call": 1}
    assert result["declared_without_imports"] == [
        {"name": "hidden_pkg", "declared": [
            {"file": ".hidden/requirements.txt", "kind": "requirements", "name": "hidden-pkg"},
        ]},
    ]
    assert result["packages"]["demo"]["declared"] == [
        {"file": "z/pyproject.toml", "kind": "runtime", "name": "Demo"},
        {"file": "a/dev-requirements.txt", "kind": "requirements", "name": "demo"},
    ]
    calls.clear()
    full = survey.survey_survey(tmp_path)
    assert calls == [("*.py", "pyproject.toml", "*requirements*.txt")]
    assert {site["file"] for site in full["sites"]} == {"app.py", ".hidden/extra.py", ".py"}
    calls.clear()
    assert [path.name for path in survey.selected_files(tmp_path, matches=("app.py",))] == ["app.py"]
    assert calls == [("*.py",)]


def test_check_fails_when_the_inventory_is_stale(tmp_path):
    _project(tmp_path)
    target = tmp_path / "inventory.json"
    target.write_text("{}\n", encoding="utf-8")
    proc = run_cli(
        SURVEY, "survey", "--root", str(tmp_path), "--check", str(target),
    )
    assert proc.returncode == 1
    result = run_cli(
        SURVEY, "survey", "--root", str(tmp_path), "--json", str(target),
    )
    assert result.returncode == 0, result.stderr
    proc = run_cli(
        SURVEY, "survey", "--root", str(tmp_path), "--check", str(target),
    )
    assert proc.returncode == 0, proc.stderr
    json.loads(target.read_text(encoding="utf-8"))



def test_source_refactor_invalidates_inventory_until_regenerated(tmp_path):
    """Replay a stale inventory caused by real source moves, deletes and additions."""
    _project(tmp_path)
    target = tmp_path / "inventory.json"

    def survey(*args):
        return run_cli(SURVEY, "survey", "--root", str(tmp_path), *args,
                       python_options=("-S",), timeout=30)

    def refresh(expected_files):
        generated = survey("--json", str(target))
        assert generated.returncode == 0, generated.stderr
        checked = survey("--check", str(target))
        assert checked.returncode == 0, checked.stderr
        data = json.loads(target.read_text(encoding="utf-8"))
        assert {row["file"] for row in data["sites"] if row["package"] == "polars"} == expected_files
        assert data["packages"]["polars"]["files"] == len(expected_files)

    def reject_and_refresh(expected_files):
        stale = target.read_bytes()
        checked = survey("--check", str(target))
        assert checked.returncode == 1, checked.stderr
        assert "is stale" in checked.stderr
        assert target.read_bytes() == stale, "--check must not repair or overwrite evidence"
        refresh(expected_files)
        assert target.read_bytes() != stale

    original = tmp_path / "child/use_pl.py"
    source = original.read_bytes()
    refresh({"app.py", "child/use_pl.py"})
    baseline = target.read_bytes()

    # Same dependency and source bytes, different file name.
    moved = original.with_name("relocated.py")
    original.rename(moved)
    reject_and_refresh({"app.py", "child/relocated.py"})
    assert moved.read_bytes() == source

    # Refactoring away the old implementation changes the observed inventory.
    moved.unlink()
    reject_and_refresh({"app.py"})

    # Reintroduce the same source: the original inventory must be reproducible.
    original.write_bytes(source)
    reject_and_refresh({"app.py", "child/use_pl.py"})
    assert target.read_bytes() == baseline


def test_pep701_fstring_quotes_parse_and_keep_import_counts(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    nested = "shown = f'{row['team']}-{row['season']}'\n"
    same_line = (
        "print(f\"（{', '.join(f'{r['team']}-{r['season']}' for r in big if r['upper_half'])}）\")\n"
    )
    for source in (nested, same_line):
        survey.ast.parse(source)

    _write(tmp_path / "pyproject.toml", """
        [project]
        name = "sample"
        version = "0"
        dependencies = ["polars>=1"]
    """)
    _write(tmp_path / "nested.py", """
        import polars as pl

        def label(row):
            shown = f'{row['team']}-{row['season']}'
            return pl.col(shown)
    """)
    data = survey.survey_survey(tmp_path)
    assert data["unparsed"] == []
    assert data["packages"]["polars"]["attributes"] == {"col": 1}
    _write(tmp_path / "broken.py", "shown = f'{row['team']}' }\n")
    invalid = survey.survey_survey(tmp_path)
    assert invalid["unparsed"] == ["broken.py"]
    assert invalid["packages"]["polars"]["attributes"] == {"col": 1}


def test_committed_inventory_matches_the_tree(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import stdlib_min as survey

    # One canonical live observation; compare exact serialization and use
    # the same result for the retired-package contract. CLI stale/refresh
    # and no-write behavior are independently covered by the fixture tests.
    actual = survey.survey_survey(ROOT)
    saved = (ROOT / "docs/evidence/third-party-survey.json").read_text(encoding="utf-8")
    generated = survey.dumps(actual)
    assert saved == generated, "first 80 inventory diff lines:\n" + "\n".join(islice(
        unified_diff(saved.splitlines(), generated.splitlines(),
                     fromfile="committed", tofile="generated", lineterm=""), 80))
    retired = {"requests", "tqdm", "bio", "biopython"}
    assert not retired.intersection(name.lower() for name in actual["packages"])
    assert not retired.intersection(row["name"].lower() for row in actual["declared_without_imports"])


def test_general_inventory_detects_packages_from_retired_surface_study(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    _write(tmp_path / "pyproject.toml", '[project]\nname = "sample"\ndependencies = ["requests>=2", "biopython>=1"]\n')
    _write(tmp_path / "app.py", 'import requests\nfrom tqdm import tqdm\nfrom Bio.SeqIO import parse\nimport importlib\nimportlib.import_module("biopython")\nrequests.get("url")\n')
    found = survey.survey_survey(tmp_path)
    assert {"requests", "tqdm", "Bio", "biopython"} <= found["packages"].keys()
    assert found["packages"]["requests"]["attributes"]["get"] == 1
    assert found["packages"]["requests"]["declared"][0]["name"] == "requests"
    assert found["packages"]["biopython"]["dynamic_import_sites"] == 1
    assert found["packages"]["biopython"]["declared"][0]["name"] == "biopython"


def test_selection_keeps_whole_root_classification(tmp_path):
    sys.path.insert(0, str(ROOT / 'scripts'))
    import stdlib_min as survey
    _project(tmp_path)
    data = survey.survey_survey(tmp_path, matches=['app.py', 'child/*'], excludes=['child/*'])
    assert {row['file'] for row in data['sites']} == {'app.py'}
    assert set(data['packages']) == {'polars'}  # excluded localmod is still local
    assert data['packages']['polars']['declared']
    assert data['selection']['files'] == 1
    assert data['selection']['declared_without_imports_scope'] == 'selected_sources'
    assert 'selected sources' in survey.render(data)


def test_list_does_not_read_source_or_declarations(tmp_path, monkeypatch, capsys):
    sys.path.insert(0, str(ROOT / 'scripts'))
    import stdlib_min as survey
    _project(tmp_path)
    def forbidden(*a, **k):
        raise AssertionError('content was read')
    monkeypatch.setattr(Path, 'read_text', forbidden)
    assert survey.survey(['--root', str(tmp_path), '--match', 'child/*', '--list']) == 0
    assert json.loads(capsys.readouterr().out) == ['child/use_pl.py']


def test_selection_errors_and_scoped_check(tmp_path):
    _project(tmp_path)
    for args in (['--match', 'missing*'], ['--exclude', '*.py'], ['--match', ''],
                 ['--list', '--json', str(tmp_path / 'never.json')]):
        proc = run_cli(SURVEY, "survey", "--root", str(tmp_path), *args, python_options=("-S",))
        assert proc.returncode == 2, proc.stderr
    target = tmp_path / 'selected.json'
    args = ['--match', 'app.py']
    result = run_cli(SURVEY, "survey", "--root", str(tmp_path), *args, '--json', str(target), python_options=("-S",))
    assert result.returncode == 0, result.stderr
    proc = run_cli(SURVEY, "survey", "--root", str(tmp_path), *args, '--check', str(target), python_options=("-S",))
    assert proc.returncode == 0, proc.stderr
    proc = run_cli(SURVEY, "survey", "--root", str(tmp_path), '--check', str(target), python_options=("-S",))
    assert proc.returncode == 1


def test_list_ignores_directories_with_python_suffix(tmp_path, capsys):
    sys.path.insert(0, str(ROOT / 'scripts'))
    import stdlib_min as survey
    (tmp_path / 'directory.py').mkdir()
    assert survey.survey(['--root', str(tmp_path), '--list']) == 0
    assert json.loads(capsys.readouterr().out) == []
    assert survey.survey(['--root', str(tmp_path), '--match', '*.py', '--list']) == 2


# ==== trace
# Offline checks for `scripts/stdlib_min.py trace-surface`, using a tiny stand-in package.


TRACE = ROOT / "scripts" / "stdlib_min.py"


def _tree(tmp: Path) -> None:
    _write(tmp / "fakeutil.py", """
        class Box:
            def __init__(self, n):
                self.n = n
            def beta(self):
                return self.n
        def alpha(n):
            return Box(n)
    """)
    _write(tmp / "driver.py", """
        import fakeutil
        box = fakeutil.alpha(2)
        got = box.beta()
        if got != 2:
            raise SystemExit("bad value")
    """)
    _write(tmp / "pyproject.toml", """
        [project]
        name = "sample"
        version = "0"
        dependencies = ["fakeutil"]
    """)


def _run(tmp: Path, mode: str, out: Path):
    return run_cli(
        TRACE, "trace-surface", mode, "fakeutil", "--root", str(tmp), "--out", str(out),
        "--", sys.executable, str(tmp / "driver.py"),
        cwd=tmp,
    )


def test_absent_blocks_an_installed_module_and_keeps_the_traceback(tmp_path):
    _tree(tmp_path)
    out = tmp_path / "absent.json"
    proc = _run(tmp_path, "absent", out)
    assert proc.returncode == 0, proc.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["status"] == 1
    assert "ModuleNotFoundError" in data["traceback"]
    assert "driver.py" in data["traceback"]
    assert data["missed_by_ast"] == []


def test_stub_records_the_attribute_chain_until_it_needs_a_real_value(tmp_path):
    _tree(tmp_path)
    out = tmp_path / "stub.json"
    proc = _run(tmp_path, "stub", out)
    assert proc.returncode == 0, proc.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "StubGap" in data["traceback"]
    names = set(data["dynamic_attributes"])
    assert {"alpha", "beta", "__ne__"} <= names or {"alpha", "beta", "__eq__"} <= names
    assert "beta" in data["missed_by_ast"]
    assert "alpha" not in data["missed_by_ast"]


def test_wrap_delegates_and_reports_methods_the_ast_did_not_count(tmp_path):
    _tree(tmp_path)
    out = tmp_path / "wrap.json"
    proc = _run(tmp_path, "wrap", out)
    assert proc.returncode == 0, proc.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["status"] == 0
    assert data["traceback"] is None
    assert "beta" in data["missed_by_ast"]
    assert "alpha" in data["ast_attributes"]
    assert any(event["name"] == "beta" and event["file"] == "driver.py" for event in data["events"])


def test_trace_result_observes_each_surface_once_and_never_reuses_stale_source(tmp_path, monkeypatch):
    from types import SimpleNamespace

    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    _tree(tmp_path)
    counts = []
    original = survey.surface_names

    def observe(events, package):
        counts.append(package)
        return original(events, package)

    monkeypatch.setattr(survey, "surface_names", observe)
    log = SimpleNamespace(payload=lambda: [{"op": "getattr", "name": "alpha"},
                                           {"op": "getattr", "name": "beta"}])
    before = survey._result("wrap", "fakeutil", [], log, 0, None, tmp_path)
    _write(tmp_path / "driver.py", "import fakeutil\nfakeutil.beta()")
    after = survey._result("wrap", "fakeutil", [], log, 0, None, tmp_path)
    assert counts == ["fakeutil", "fakeutil"]
    assert before["ast_attributes"] == ["alpha"] and before["missed_by_ast"] == ["beta"]
    assert after["ast_attributes"] == ["beta"] and after["missed_by_ast"] == ["alpha"]


def test_fixed_trace_collection_shares_fresh_static_inventory(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    _tree(tmp_path)
    original_survey = survey.survey_survey
    original_launch = survey._launch
    surveyed = []

    def count_survey(root):
        surveyed.append(root)
        return original_survey(root)

    def launch(mode, package, command, out, root, inventory):
        return original_launch(mode, package, [sys.executable, str(root / "driver.py")],
                               out, root, inventory)

    monkeypatch.setattr(survey, "survey_survey", count_survey)
    monkeypatch.setattr(survey, "_launch", launch)
    monkeypatch.setattr(survey, "COLLECT",
                        [("wrap", "fakeutil", "driver"), ("stub", "fakeutil", "driver")])
    out = tmp_path / "collected.json"
    assert survey.trace_surface_collect(out, tmp_path) == 0
    before = json.loads(out.read_text(encoding="utf-8"))["runs"]
    assert surveyed == [tmp_path]
    assert [row["ast_attributes"] for row in before] == [["alpha"], ["alpha"]]
    for row in before:
        direct = original_launch(row["mode"], "fakeutil", [sys.executable, str(tmp_path / "driver.py")],
                                 tmp_path / "direct.json", tmp_path)
        assert row == {"driver": "driver", **survey._summary(direct)}

    _write(tmp_path / "driver.py", "import fakeutil\nbox = fakeutil.Box(2)\nassert box.beta() == 2")
    assert survey.trace_surface_collect(out, tmp_path) == 0
    after = json.loads(out.read_text(encoding="utf-8"))["runs"]
    assert surveyed == [tmp_path, tmp_path]
    assert [row["ast_attributes"] for row in after] == [["Box"], ["Box"]]
    assert all("beta" in row["missed_by_ast"] for row in after)


def test_raw_batch_observation_does_not_claim_static_verdict(tmp_path, monkeypatch):
    from types import SimpleNamespace

    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    def unexpected_survey(root):
        raise AssertionError("raw observations and empty shared inventory must not rescan")

    monkeypatch.setattr(survey, "survey_survey", unexpected_survey)
    log = SimpleNamespace(payload=lambda: [{"op": "getattr", "name": "alpha"}])
    result = survey._result("wrap", "fakeutil", [], log, 0, None, tmp_path, observe_only=True)
    assert "ast_attributes" not in result and "missed_by_ast" not in result
    survey._attach_static_surface(result, survey.ast_names("fakeutil", tmp_path, inventory={}))
    assert result["ast_attributes"] == []
    assert result["missed_by_ast"] == ["alpha"]


def test_fixed_trace_failure_never_publishes_partial_collection(tmp_path, monkeypatch):
    import pytest
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    _tree(tmp_path)
    out = tmp_path / "collection.json"
    prior = b'{"schema": 1, "runs": []}\n'
    out.write_bytes(prior)
    monkeypatch.setattr(survey, "COLLECT", [("wrap", "fakeutil", "driver")])

    def failed(*args):
        raise SystemExit(1)

    monkeypatch.setattr(survey, "_launch", failed)
    with pytest.raises(SystemExit):
        survey.trace_surface_collect(out, tmp_path)
    assert out.read_bytes() == prior


def test_trace_check_preserves_original_and_exports_exact_fresh_candidate(tmp_path, monkeypatch):
    import pytest
    sys.path.insert(0, str(ROOT / "scripts"))
    import stdlib_min as survey

    row = {"mode": "wrap", "package": "fakeutil", "command": ["driver.py"], "status": 0,
           "exception": None, "events": [], "dynamic_attributes": ["alpha"],
           "ast_attributes": [], "missed_by_ast": ["alpha"]}
    monkeypatch.setattr(survey, "COLLECT", [("wrap", "fakeutil", "driver")])
    monkeypatch.setattr(survey, "_launch", lambda *args: row)
    frozen = tmp_path / "committed.json"
    frozen.write_text('{"schema": 1, "runs": []}\n', encoding="utf-8")
    prior = frozen.read_bytes()
    candidate = tmp_path / "fresh.json"
    assert survey.trace_surface_collect(frozen, tmp_path, check=True, candidate=candidate) == 1
    assert frozen.read_bytes() == prior
    expected = tmp_path / "generated.json"
    assert survey.trace_surface_collect(expected, tmp_path) == 0
    assert candidate.read_bytes() == expected.read_bytes()
    with pytest.raises(FileExistsError):
        survey.trace_surface_collect(frozen, tmp_path, check=True, candidate=candidate)
    assert candidate.read_bytes() == expected.read_bytes()
    assert frozen.read_bytes() == prior
    assert survey.trace_surface_collect(expected, tmp_path, check=True,
                                        candidate=tmp_path / "unused.json") == 0
    assert not (tmp_path / "unused.json").exists()


def test_committed_traces_keep_the_names_the_report_cites():
    """The live re-run is the workflow. This locks the names that note depends on."""
    data = json.loads((ROOT / "docs" / "evidence" / "trace-surfaces.json").read_text(encoding="utf-8"))
    runs = {(row["mode"], row["package"], row["driver"]): row for row in data["runs"]}

    polars = runs[("wrap", "polars", "load_overlap")]
    assert {"height", "columns", "select", "to_list", "__gt__"} <= set(polars["missed_by_ast"])
    assert polars["status"] == 0

    numpy_overlap = runs[("wrap", "numpy", "load_overlap")]
    assert {"reshape", "astype", "__getitem__"} <= set(numpy_overlap["missed_by_ast"])
    suggest = runs[("wrap", "numpy", "suggest_index")]
    assert suggest["status"] == 0 and suggest["exception"] is None
    # Check the provider in this worktree, including scheduled subtree candidates.
    if (ROOT / "queryu/vendor/numpy_min.py").is_file():
        assert suggest["dynamic_attributes"] == [] and suggest["first_events"] == []
    else:
        assert "svd" in suggest["dynamic_attributes"]
        assert suggest["first_events"]
    history = json.loads((ROOT / "docs/evidence/suggest-numpy-trace-history.json").read_text())
    assert "svd" in history["runs"][0]["dynamic_attributes"]
    assert "lstsq" in runs[("wrap", "numpy", "littlebit_svd")]["dynamic_attributes"]

    assert {"css", "text", "attributes", "tag"} <= set(runs[("wrap", "selectolax", "selectolax_css")]["missed_by_ast"])
    assert {"get", "status_code", "content", "headers"} <= set(runs[("wrap", "httpx", "httpx_get")]["missed_by_ast"])
    assert "ModuleNotFoundError" in runs[("absent", "polars", "load_overlap")]["exception"]
    assert "StubGap" in runs[("stub", "polars", "load_overlap")]["exception"]
