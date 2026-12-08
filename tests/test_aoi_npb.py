"""Aoi-side NPB config and layout that the children no longer hold.
"""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import aoi_npb
import aoi_paths
import pytest
from annual_scope import primary_cache, PRIMARY_YEARS
from probelib.npb_team_annual import pages
from queryu import Cache

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vendor"))
from cli_args import run_cli  # noqa: E402


# ==== npb

def test_npb_rules_presets_live_in_aoi():
    with pytest.raises(ValueError):
        aoi_npb.npb_rules(2020, 'CL', tuple('ABCDEF'), tuple('ABCDEF'))
    assert aoi_npb.npb_rules(2022, 'PL', tuple('ABCDEF'), tuple('ABCDEF')).wins_before_h2h is False
    assert aoi_npb.npb_rules(2025, 'CL', tuple('ABCDEF'), tuple('ABCDEF')).cs_slots == 3


def test_team_table_order_and_month_key_cover_the_same_codes():
    import re
    codes = set(aoi_npb.TEAMS.values())
    assert codes == set(aoi_npb.TEAM_ORDER) and len(aoi_npb.TEAM_ORDER) == 12
    assert aoi_npb.TEAM_ORDER[0] == "d"
    assert {"year", "month"} <= set(re.compile(aoi_npb.CALENDAR_MONTH_KEY).groupindex)
    assert set(aoi_npb.ANNUAL_AUDIT_RULES["opponents"].values()) == codes


def test_write_json_for_child_clis(tmp_path):
    path = aoi_npb.write_json("teams", tmp_path / "teams.json")
    assert json.loads(path.read_text(encoding="utf-8")) == aoi_npb.TEAMS
    rules = json.loads(aoi_npb.write_json("annual-audit-rules", tmp_path / "rules.json").read_text(encoding="utf-8"))
    assert rules["fixed_members"] == 6 and rules["extended_rounding"] == "truncate"


def test_results_dir_is_not_replaced_by_another_directory(tmp_path):
    root = tmp_path / "repo"
    configured = root / "cycles" / "c001-chunichi"
    configured.mkdir(parents=True)
    (configured / "pipeline.toml").write_text('out = "cycles/c001-chunichi/outputs"\n', encoding="utf-8")
    (root / "cycles" / "c001-chunichi" / "outputs").mkdir()
    missing = tmp_path / "missing"
    with pytest.raises(FileNotFoundError, match="結果が読めない"):
        aoi_paths.resolve_results_dir(root, cycle="c001-chunichi", results_dir=str(missing))
    isolated = root / ".aoi-results" / "c001-chunichi" / "outputs"
    isolated.mkdir(parents=True)
    got = aoi_paths.resolve_results_dir(root, cycle="c001-chunichi", results_dir=str(isolated))
    assert got == isolated
    explicit = tmp_path / "explicit"
    explicit.mkdir()
    assert aoi_paths.resolve_results_dir(root, explicit=explicit, cycle="other", results_dir=str(isolated)) == explicit
    assert aoi_paths.resolve_results_dir(root, cycle="c001-chunichi") == root / "cycles/c001-chunichi/outputs"


def test_ask_wrapper_passes_results_cycle_and_teams(capsys, monkeypatch):
    monkeypatch.delenv("AOI_RESULTS_DIR", raising=False)
    code = aoi_paths.ask_main(["中日が判例の命題", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert "d" in payload["query"]["about"]
    assert code in (0, 1)


def test_npb_child_commands_receive_parent_defaults_and_keep_exit_status(monkeypatch):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if "--rules" in argv:
            rules = Path(argv[argv.index("--rules") + 1])
            assert json.loads(rules.read_text())["fixed_members"] == 6
        return subprocess.CompletedProcess(argv, 7)

    monkeypatch.setattr(aoi_npb.subprocess, "run", run)
    assert aoi_npb.main(["calendar", "--years", "2026", "--plan"]) == 7
    assert calls[-1][0][2:] == ["queryu", "--source", "probelib.npb_calendar", "--month-key",
                                  aoi_npb.CALENDAR_MONTH_KEY, "--years", "2026", "--plan"]
    assert aoi_npb.main(["draw", "saved", "--out", "build"]) == 7
    argv, kwargs = calls[-1]
    assert argv[1:5] == ["-m", "dragowing", "--team-order", ",".join(aoi_npb.TEAM_ORDER)]
    assert argv[5:] == ["saved", "--out", "build"]
    assert kwargs["env"]["PYTHONPATH"].split(os.pathsep)[0] == str(aoi_npb.ROOT)
    assert aoi_npb.main(["annual-audit", "--years", "2026-2026"]) == 7
    assert not Path(calls[-1][0][3]).exists()  # temporary rules removed after the child exits


def test_npb_annual_cli_enforces_leagues_that_generic_cli_does_not(tmp_path):
    """An empty year must fail the NPB standings checks, even under python -S."""
    observed = tmp_path / "records.jsonl"
    observed.write_text("")
    observed.with_suffix(".manifest.json").write_text(json.dumps({
        "unknown": 0, "sha256": hashlib.sha256(b"").hexdigest(),
    }))
    out, annual = tmp_path / "audit.json", tmp_path / "annual.jsonl"
    result = run_cli(aoi_npb.ROOT / "aoi_npb.py", "annual-audit",
                     "--observations", str(observed), "--years", "2026-2026",
                     "--out", str(out), "--annual-out", str(annual),
                     python_options=("-I", "-S"), cwd=tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    audit = json.loads(out.read_text())
    assert sum(c["check"] == "standings_present" for c in audit["failures"]) == 4


def test_parent_calendar_pipeline_uses_shared_npb_settings():
    import tomllib

    pipeline = tomllib.loads((aoi_npb.ROOT / "cycles/c001-chunichi/pipeline.toml").read_text())
    for step in pipeline["step"]:
        if step["name"] in ("fetch", "observe"):
            assert step["run"][3:5] == ["aoi_npb.py", "calendar"]
            assert "--month-key" not in step["run"]


def test_aoi_entry_appends_only_the_siblings_a_child_needs(tmp_path):
    import shlex
    import aoi
    root = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
    union = ("queryu", "blueprobe", "pythdragoras", "sakanalytics", "sakanalytics/sakalib", "dragowing")
    assert aoi.SIBLINGS == {
        "blueprobe": ("queryu", "blueprobe"),
        "queryu": ("blueprobe", "queryu"),
        "sakanalytics": ("pythdragoras", "sakanalytics", "sakanalytics/sakalib"),
        "pythdragoras": ("pythdragoras", "sakanalytics", "sakanalytics/sakalib"),
        "dragowing": ("dragowing", "pythdragoras", "queryu"),
        "nagoyaction": ("nagoyaction", "queryu", "sakanalytics", "sakanalytics/sakalib", "blueprobe", "."),
    }
    assert tuple(dict.fromkeys(rel for name, rels in aoi.SIBLINGS.items() if name != "nagoyaction" for rel in rels)) == union
    assert "." not in {rel for name, rels in aoi.SIBLINGS.items() if name != "nagoyaction" for rel in rels}
    nagoya = aoi.SIBLINGS["nagoyaction"]
    workflow = aoi.environment({"PYTHONPATH": "kept"}, child="nagoyaction")["PYTHONPATH"].split(os.pathsep)
    assert workflow == ["kept", *(str((root / rel).resolve()) for rel in nagoya)]
    env = aoi.environment({"PYTHONPATH": "kept"}, child="queryu")
    assert env["PYTHONPATH"].split(os.pathsep) == ["kept", str((root / "blueprobe").resolve()), str((root / "queryu").resolve())]
    bare = aoi.environment({"PYTHONPATH": "kept"})
    assert bare["PYTHONPATH"].split(os.pathsep) == ["kept", *(str((root / rel).resolve()) for rel in union)]
    assert str(root) not in bare["PYTHONPATH"].split(os.pathsep)
    assert str((root / "dragowing").resolve()) in bare["PYTHONPATH"].split(os.pathsep)
    assert (env["AOI_ROOT"], env["AOI_RESEARCH_CYCLE"]) == (str(root), aoi_paths.DEFAULT_CYCLE)
    assert "Supported: Ubuntu/POSIX" in aoi.__doc__
    assert "Windows: not supported yet / untested" in aoi.__doc__
    assert aoi.command(["QueRyu", "--help"]) == [sys.executable, str(root / "queryu/queryu.py"), "--help"]
    assert aoi.command(["-m", "dragowing"]) == [sys.executable, "-m", "dragowing"]
    with pytest.raises(SystemExit):
        aoi.command(["no_such_child"])
    # 子プロセス: 別の作業フォルダから、PYTHONPATH なしで起動しても兄弟（blueprobe）を import できる
    clean = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "AOI_RESEARCH_CYCLE", "PYTHONSAFEPATH")}
    run = run_cli(root / "aoi.py", "queryu", "--source", "probelib.npb_calendar", "--years", "2024",
                  "--cache", str(tmp_path / "cache"), "--offline", "--plan",
                  cwd=tmp_path, env=clean)
    assert run.returncode == 0, run.stderr
    # 引数なし: このシェルだけに効く POSIX の export を出す（保存はしない）。Aoi の根は入れない。DRAgoWing の checkout root は入れる
    shown_result = run_cli(root / "aoi.py", env=clean)
    assert shown_result.returncode == 0, shown_result.stderr
    shown = shown_result.stdout
    assert shown.splitlines()[0] == f"export AOI_ROOT={shlex.quote(str(root))}"
    exported = dict(item.split("=", 1) for item in (shlex.split(line)[1] for line in shown.splitlines()))
    exported_paths = [entry for entry in exported["PYTHONPATH"].split(os.pathsep) if entry]
    assert str(root) not in exported_paths
    assert str((root / "dragowing").resolve()) in exported_paths
    assert str((root / "blueprobe").resolve()) in exported_paths
    assert str((root / "pythdragoras").resolve()) in exported_paths


def test_import_aoi_uses_the_canonical_dragowing_module():
    """The real module and native overlap share one identity; no synthetic package."""
    root = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
    code = (
        "import sys\n"
        "first = sys.path[0]\n"
        "import aoi, dragowing; from draglib import overlap\n"
        "import dragowing\n"
        "assert sys.path[0] == first, sys.path[0]\n"
        "assert not hasattr(dragowing, '__path__'); assert overlap._dragowing is dragowing\n"
        f"assert {str(root / 'dragowing')!r} in sys.path\n"
        "assert 'dragowing.dragowing' not in sys.modules\n"
        "print(overlap.__file__)\n"
    )
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "PYTHONSAFEPATH")}
    run = subprocess.run([sys.executable, "-c", code], cwd=root, env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert run.stdout.strip() == str(root / "dragowing" / "draglib" / "overlap.py")


def test_dragowing_script_path_and_name_run_the_same_main(tmp_path):
    """🐉 dragowing.py は 1 ファイルで、-m も同じ main（レポート・--forms・--ffss・要素数）。"""
    root = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "AOI_RESEARCH_CYCLE", "PYTHONSAFEPATH")}
    report = run_cli(root / "aoi.py", "-m", "dragowing", "--help", cwd=tmp_path, env=env)
    assert report.returncode == 0, report.stderr
    assert "記録された結果を HTML" in report.stdout and "--ffss" in report.stdout
    counter = run_cli(root / "aoi.py", "dragowing", "--help", cwd=tmp_path, env=env)
    assert counter.returncode == 0, counter.stderr
    assert "記録された結果を HTML" in counter.stdout and "--forms" in counter.stdout and "--ffss" in counter.stdout


@pytest.mark.parametrize("flag", ["-I", "-S", "-E", "-P"])
def test_launcher_flags_still_run_dragowing_py(flag):
    root = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "AOI_RESEARCH_CYCLE", "PYTHONSAFEPATH")}
    run = run_cli(root / "aoi.py", "dragowing", "--help", python_options=(flag,), cwd=root, env=env)
    assert run.returncode == 0, run.stderr
    assert "記録された結果を HTML" in run.stdout


def test_nagoyaction_report_and_inbox_import_through_aoi(tmp_path):
    """annual_history_report and inbox import their siblings when aoi.py launches them.

    The same flags as the element-counter launch, including -I and -S.
    """
    root = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "AOI_RESEARCH_CYCLE", "PYTHONSAFEPATH")}
    for flag in (None, "-I", "-S", "-E", "-P"):
        options = () if flag is None else (flag,)
        report = run_cli(root / "aoi.py", "-m", "nagoyalib.annual_history_report", "--help",
                         python_options=options, cwd=tmp_path, env=env)
        assert report.returncode == 0, (flag, report.stderr)
        assert "--observations" in report.stdout
        inbox = run_cli(root / "aoi.py", "-m", "nagoyalib.inbox", "--help",
                        python_options=options, cwd=tmp_path, env=env)
        assert inbox.returncode == 0, (flag, inbox.stderr)
        assert "intake" in inbox.stdout


# ==== scope

def test_only_primary_cache_is_copied_and_reference_input_is_unchanged(tmp_path):
    cache = Cache(tmp_path/'reference')
    for year in (2012, *PRIMARY_YEARS):
        for lg in ('c', 'p'):
            for cat in ('std', 'tmb', 'tmp', 'tmf', 'archive'):
                key=f'{year}_{lg}_{cat}'
                url=next(url for k,url,_ in pages([year]) if k==key)
                cache.put(key,url,str(year),200,b'<html>team</html>',{})
    original = cache.manifest.read_bytes()
    out = tmp_path/'primary'
    assert primary_cache(cache.root, out) == 140
    assert cache.manifest.read_bytes() == original
    selected = Cache(out).latest()
    assert len(selected) == 140
    assert all(int(e['group']) in PRIMARY_YEARS for e in selected.values())
    for entry in selected.values():assert Cache(out).body_bytes(entry) == b'<html>team</html>'
    with pytest.raises(ValueError, match='empty'):primary_cache(cache.root, out)


def test_missing_primary_year_is_not_filled_from_reference_years(tmp_path):
    cache = Cache(tmp_path/'reference')
    cache.put('2012_c_std', 'https://npb.jp/2012', '2012', 200, b'<html></html>', {})
    with pytest.raises(ValueError, match='140'):primary_cache(cache.root, tmp_path/'primary')

def test_pythlib_canonical_launcher_and_native_engines(tmp_path):
    """Real packages, not PYTHONPATH interiors or fabricated aliases."""
    import aoi
    root = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
    assert aoi._child_key([sys.executable, "-m", "pythlib.season_sensitivity"]) == "pythdragoras"
    assert not {"pythdragoras/core", "pythdragoras/npb", "pythdragoras/pythlib"} & {
        rel for rels in aoi.SIBLINGS.values() for rel in rels
    }
    assert not (root / "pythdragoras/core").exists()
    assert not (root / "pythdragoras/npb").exists()
    clean = {k: v for k, v in os.environ.items() if k not in
             ("PYTHONPATH", "AOI_ROOT", "AOI_RESEARCH_CYCLE", "PYTHONSAFEPATH")}
    result = subprocess.run([sys.executable, "-I", str(root / "aoi.py"), "-m",
                             "pythlib.season_sensitivity", "--help"],
                            cwd=tmp_path, env=clean, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout.lower()
    code = (
        "import sys; from pathlib import Path; "
        "sys.path.insert(0, sys.argv[1]); import aoi; "
        "from pythlib import propositions, rule_search; from draglib import overlap; "
        "assert overlap._engines() == (rule_search, propositions); "
        "assert Path(propositions.__file__).resolve() == Path(sys.argv[1]) / 'pythdragoras/pythlib/propositions.py'; "
        "assert 'propositions' not in sys.modules and 'rule_search' not in sys.modules"
    )
    result = subprocess.run([sys.executable, "-I", "-c", code, str(root)],
                            cwd=tmp_path, env=clean, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr



def test_ask_wrapper_resolves_results_from_results_dir_env_and_cycle(tmp_path, monkeypatch):
    from queryulib import ask

    seen = {}

    def fake_resolve(root, **kwargs):
        seen["kwargs"] = kwargs
        return tmp_path / "resolved"

    monkeypatch.setattr(aoi_paths, "resolve_results_dir", fake_resolve)
    monkeypatch.setattr(ask, "main", lambda argv: seen.setdefault("argv", argv) and 0)
    monkeypatch.setenv("AOI_RESULTS_DIR", str(tmp_path / "env-results"))
    monkeypatch.setenv("AOI_RESEARCH_CYCLE", "c001-chunichi")
    assert aoi_paths.ask_main(["問い", "--json"]) == 0
    assert seen["kwargs"] == {"cycle": "c001-chunichi", "results_dir": str(tmp_path / "env-results")}
    argv = seen["argv"]
    assert argv[argv.index("--results") + 1] == str(tmp_path / "resolved")


def test_ask_wrapper_stops_when_the_env_results_dir_is_missing(tmp_path, monkeypatch, capsys):
    """Fail closed: an explicit AOI_RESULTS_DIR that does not exist never falls back to cycles/."""
    from queryulib import ask

    root = tmp_path / "repo"
    configured = root / "cycles" / "c001-chunichi"
    (configured / "outputs").mkdir(parents=True)
    (configured / "pipeline.toml").write_text('out = "cycles/c001-chunichi/outputs"\n', encoding="utf-8")
    called = []
    monkeypatch.setattr(aoi_paths, "resolve_aoi_root", lambda root=None, anchor=None: root)
    monkeypatch.setattr(ask, "main", lambda argv: called.append(argv) or 0)
    monkeypatch.setenv("AOI_RESEARCH_CYCLE", "c001-chunichi")
    monkeypatch.setenv("AOI_RESULTS_DIR", str(root / ".aoi-results" / "c001-chunichi" / "outputs"))
    assert aoi_paths.ask_main(["問い"], root=root) == 1
    assert "結果が読めない" in capsys.readouterr().err
    assert called == []


def test_ask_wrapper_leaves_results_to_the_caller_when_argv_names_them(tmp_path, monkeypatch):
    from queryulib import ask

    called = []
    monkeypatch.setattr(aoi_paths, "resolve_aoi_root", lambda root=None, anchor=None: root)
    monkeypatch.setattr(ask, "main", lambda argv: called.append(argv) or 0)
    monkeypatch.setenv("AOI_RESEARCH_CYCLE", "c001-chunichi")
    monkeypatch.setenv("AOI_RESULTS_DIR", str(tmp_path / "missing"))
    assert aoi_paths.ask_main(["問い", "--results", str(tmp_path)], root=tmp_path) == 0
    assert "--results" not in called[0][: called[0].index("問い")]
