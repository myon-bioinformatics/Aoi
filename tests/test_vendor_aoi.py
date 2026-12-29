"""The vendored polars shrink tools still cover research_digest.collect.

vendor.lock.json places Aoi's scripts/shrink_module.py and scripts/shrink_polars.py
and the parent's tools/polars_min.py under vendor/aoi/ (Aoi's layout,
which shrink_polars expects); tests/test_fleet.py checks the rows and bytes.
"""
from __future__ import annotations

import importlib.util, json, sys
from collections import Counter; from pathlib import Path

import pytest

from nagoyalib import research_digest as digest


from nagoyalib import load_cli_args


NAGOYA = Path(__file__).resolve().parents[1]
AOI = NAGOYA.parent
CYCLE = AOI / "cycles" / "c001-chunichi"
RUN = NAGOYA / "scripts" / "collect_with_polars_min.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


shrink_module = _load("vendored_shrink_module", NAGOYA / "vendor" / "aoi" / "scripts" / "shrink_module.py")
shrink_polars = _load("vendored_shrink_polars", NAGOYA / "vendor" / "aoi" / "scripts" / "shrink_polars.py")
run_collect = _load("collect_with_polars_min", RUN)


_cli_args = load_cli_args()



def test_collect_ast_uses_dataframe_and_col():
    used, visited = shrink_module.analyze("polars", ["nagoyalib/research_digest.py:collect"], NAGOYA)
    assert used == Counter({"DataFrame": 2, "col": 1})
    assert "nagoyalib/research_digest.py:collect" in visited
    survey = shrink_module.survey("polars", NAGOYA)
    assert survey["nagoyalib/research_digest.py"] == Counter({"DataFrame": 2, "col": 1})
    production = [
        name for name in survey
        if not name.startswith(("scripts/", "tests/", "vendor/"))
    ]
    assert production == ["nagoyalib/research_digest.py"]
    for name in (
        "DataFrame.explode",
        "DataFrame.filter",
        "DataFrame.join",
        "DataFrame.iter_rows",
        "Expr.is_not_null",
    ):
        assert name in shrink_polars.METHOD_SURFACE


@pytest.mark.parametrize("package", ["numpy", "polars"])
def test_bundled_min_loader_assignment_is_a_package_alias(package, tmp_path):
    source = tmp_path / "module.py"
    source.write_text(
        f"import {package} as direct\n"
        f"from {package} import zeros as make_zeros\n"
        f"first = second = _load_{package}_min()\n"
        f"wrong = _load_other_min()\n"
        f"attribute = loader._load_{package}_min()\n",
        encoding="utf-8",
    )
    _, modules, names = shrink_module._inspect(source, package)
    assert modules == {"direct", "first", "second"}
    assert names == {"make_zeros": "zeros"}




def _fixture(tmp_path: Path) -> Path:
    cycle = tmp_path / "cycle"
    (cycle / "research").mkdir(parents=True)
    (cycle / "outputs").mkdir()
    (cycle / "research" / "R2-plain.md").write_text(
        "# R2: 表のない記録\n\n記録: 2026-10-01\n\n本文だけ。\n",
        encoding="utf-8",
    )
    (cycle / "research" / "R18-example.md").write_text(
        "# R18: 2026年での確かめ（手順の事前登録）\n\n"
        "記録: 2026-10-04。計算を始める前に書いた。\n\n"
        "## 主に見る命題と、読み方（先に決める）\n\n"
        "| 命題 | 内容 | 読み方 |\n"
        "|---|---|---|\n"
        "| **P52**（式1） | 条件 | 逆の判例が**2件以上**、判例が**3件以上** |\n"
        "| P999 | unknown | 判例を記録 |\n",
        encoding="utf-8",
    )
    (cycle / "propositions.toml").write_text('[[proposition]]\nid = "P52"\n', encoding="utf-8")
    (cycle / "outputs" / "propositions.jsonl").write_text(
        '{"id": "P52", "judgement": {"code": 1}}\n',
        encoding="utf-8",
    )
    (cycle / "FINDINGS.md").write_text("# Findings\n\nP52: exit 1\n", encoding="utf-8")
    return cycle


def test_explicit_min_backend_does_not_replace_real_polars(tmp_path):
    import polars

    cycle = _fixture(tmp_path)
    module = run_collect._load_polars_min()
    assert module.__name__ == "nagoyaction_polars_min"
    assert run_collect.canonical(*digest.collect(cycle, polars_module=module)) == (
        run_collect.canonical(*digest.collect(cycle))
    )
    assert sys.modules["polars"] is polars


def test_fixture_collect_matches_polars_when_polars_is_absent(tmp_path):
    cycle = _fixture(tmp_path)
    out = tmp_path / "min.json"
    proc = _cli_args.run_cli(RUN, "--deps", "min", "--cycle", cycle, out, python_options=("-S",))
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert out.read_bytes() == run_collect.canonical(*digest.collect(cycle))
    payload = json.loads(out.read_text(encoding="utf-8"))
    by_id = {row["id"]: row["current_judgements"] for row in payload["notes"]}
    assert by_id["R2"] == []
    assert by_id["R18"] == [
        {"id": "P52", "exit_code": 1},
        {"id": "P999", "exit_code": None},
    ]


def test_real_cycle_collect_matches_polars_when_polars_is_absent(tmp_path):
    if not (CYCLE / "research").is_dir():
        pytest.skip("c001 cycle is on the Aoi checkout this test runs inside")
    out = tmp_path / "min.json"
    proc = _cli_args.run_cli(RUN, "--deps", "min", out, python_options=("-S",))
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert out.read_bytes() == run_collect.canonical(*digest.collect(CYCLE))
    assert "deps=min" in proc.stdout

@pytest.mark.parametrize("report, clone_rc, test_rc", [
    (None, 0, 0),
    ("reports/with space.xml", 0, 0),
    ("reports/with space.xml", 0, 7),
    ("reports/with space.xml", 9, 0),
])
def test_follow_main_junit_uses_candidate_output_path(tmp_path, monkeypatch, report, clone_rc, test_rc):
    from types import SimpleNamespace

    ci = _load("nagoya_ci_checks", NAGOYA / "scripts" / "ci_checks.py")
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    calls, overlays = [], []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=clone_rc if len(calls) == 1 else test_rc)

    monkeypatch.setattr(ci, "load_cli_args", lambda: SimpleNamespace(
        Command=lambda argv: argv, run_command=run))
    monkeypatch.setattr(ci.ghi, "overlay_checkout", lambda *a, **kw: overlays.append((a, kw)))
    argv = ["follow-main-check"]
    if report is not None:
        argv.extend(["--junitxml", report])
    assert ci.main(argv) == (clone_rc or test_rc)
    if clone_rc:
        assert len(calls) == 1 and not overlays
        return
    aoi = tmp_path / ".test-deps" / "aoi"
    assert overlays == [((tmp_path, aoi, "nagoyaction"), {"committed": False, "write": True})]
    assert len(calls) == 2
    expected = ["uv", "run", "--locked", "pytest", "-q", "-c", "pyproject.toml", "nagoyaction/tests"]
    if report is not None:
        expected.append(f"--junitxml={tmp_path / report}")
    assert calls[1] == (expected, {"cwd": aoi, "capture": False})
