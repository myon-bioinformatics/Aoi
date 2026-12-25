
def test_root_pipeline_does_not_import_optional_nagoyalib(tmp_path):
    """The canonical stdlib pipeline entry must remain standalone and general."""
    import subprocess
    repo = Path(__file__).resolve().parents[1]
    (tmp_path / "nagoyaction.py").write_bytes((repo / "nagoyaction.py").read_bytes())
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(tmp_path)!r})\n"
        "import nagoyaction\n"
        "assert callable(nagoyaction.main)\n"
        "assert all(callable(getattr(nagoyaction, name)) for name in "
        "('pipeline_step_ids', 'pipeline_execution_conformance', 'checkpoint_input_identity', "
        "'restore_checkpoint', 'workflow_cache_plan', 'workflow_cache_replay', "
        "'pipeline_diagram_data', 'pipeline_xray'))\n"
        "import json\n"
        "from pathlib import Path\n"
        "plan = json.loads(nagoyaction.show({'_root': Path.cwd(), "
        "'step': [{'name': 'local', 'run': ['echo']}]}, json_output=True))\n"
        "assert nagoyaction.pipeline_diagram_data(plan)['nodes'][0]['label'] == 'local'\n"
        "from unittest.mock import Mock\n"
        "graph = Mock()\n"
        "provider = Mock(return_value=dict(total_duration=2.0, missing_duration_nodes=[], "
        "earliest_start={'local': 0.0}, earliest_finish={'local': 2.0}, "
        "slack={'local': 0.0}, critical_nodes=['local'], shadowed_nodes=[], "
        "critical_edges=[], critical_path_count=1))\n"
        "assert nagoyaction.pipeline_xray({'local': {'duration_s': 2}}, graph_factory=Mock(return_value=graph), "
        "critical_path=provider)['total_duration_s'] == 2\n"
        "provider.assert_called_once_with(graph, durations={'local': 2}, predicates=['depends'], direction='in')\n"
        "assert not any(name == 'onto' or name.startswith('ontolib') for name in sys.modules)\n"
        "assert not any(name == 'nagoyalib' or name.startswith('nagoyalib.') for name in sys.modules)\n"
        "print('standalone pipeline entry')\n"
    )
    result = subprocess.run([sys.executable, "-I", "-S", "-c", code], cwd=tmp_path,
                            capture_output=True, text=True, timeout=20, check=False)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "standalone pipeline entry"


import json, os, sys
from pathlib import Path

import pytest

import nagoyaction as na


from nagoyalib import load_cli_args


ROOT = Path(__file__).resolve().parents[2]
CYCLE = ROOT / "cycles" / "c001-chunichi" / "pipeline.toml"


def write(tmp_path, text):
    p = tmp_path / "pipeline.toml"
    p.write_text(text, encoding="utf-8")
    return p


BASIC = """
name = "t"
[requires]
python = "3.12"
tools = ["git"]
optional = ["gh"]
[vars]
x = "hello"
[[step]]
name = "net"
run = ["fetch", "{x}"]
network = true
outputs = ["out.txt"]
[[step]]
name = "local"
run = ["echo", "{x}"]
"""


class Done:
    def __init__(self, rc):
        self.returncode = rc


def test_cycle_pipeline_is_valid():
    p = na.load(CYCLE)
    assert [s["name"] for s in p["step"]] == ["fetch", "observe", "inspect", "fetch_batting", "observe_batting",
                                              "inspect_batting", "measure", "question", "search", "search_r21", "judge", "digest"]
    assert [s["name"] for s in p["step"] if s.get("network")] == ["fetch", "fetch_batting"]  # 外に出るのは取得だけ
    names = [s["name"] for s in p["step"]]
    for s in p["step"]:  # 構造の確認は --strict で、測る前に止まれる位置にある
        if s["name"].startswith("inspect"):
            assert "--strict" in s["run"] and names.index(s["name"]) < names.index("measure")
    assert p["_root"] == ROOT
    for s in p["step"]:
        na._expand(s["run"], {k: str(v) for k, v in p["vars"].items()})  # 未定義の変数がない


@pytest.mark.parametrize("text,msg", [
    ('name="t"', "step"),
    ('[[step]]\nname="a"\nrun=["x"]\n[[step]]\nname="a"\nrun=["y"]', "一意"),
    ('[[step]]\nrun=["x"]', "一意"),
    ('[[step]]\nname="a"\nrun="echo x"', "配列"),
])
def test_invalid_pipelines(tmp_path, text, msg):
    with pytest.raises(na.PipelineError, match=msg):
        na.load(write(tmp_path, text))


def test_doctor_reports_missing_required_and_optional(tmp_path):
    p = na.load(write(tmp_path, BASIC))
    checks = {c["check"]: c["level"] for c in na.doctor(p, which=lambda t: None)}
    assert checks == {"python": "ok", "git": "fail", "gh": "warn"}


def test_doctor_offline_needs_outputs_of_network_steps(tmp_path):
    p = na.load(write(tmp_path, BASIC))
    assert {c["check"]: c["level"] for c in na.doctor(p, offline=True, which=lambda t: "/bin/" + t)}["offline:net"] == "fail"
    (tmp_path / "out.txt").write_text("x")
    assert {c["check"]: c["level"] for c in na.doctor(p, offline=True, which=lambda t: "/bin/" + t)}["offline:net"] == "ok"


def test_doctor_python_version_gate(tmp_path):
    p = na.load(write(tmp_path, BASIC.replace('python = "3.12"', 'python = "99.0"')))
    assert na.doctor(p, which=lambda t: "/x")[0]["level"] == "fail"


def test_run_expands_vars_records_receipt_and_skips_network_offline(tmp_path):
    p = na.load(write(tmp_path, BASIC))
    calls = []
    rc = na.run(p, offline=True, receipt=tmp_path / "r.jsonl",
                runner=lambda argv, cwd, check: calls.append((argv, cwd)) or Done(0))
    assert rc == 0 and calls == [(["echo", "hello"], tmp_path)]
    rec = [json.loads(line) for line in (tmp_path / "r.jsonl").read_text().splitlines()]
    assert [(r["step"], r.get("skipped", False), r.get("returncode")) for r in rec] == [("net", True, None), ("local", False, 0)]


def test_run_stops_at_first_failure(tmp_path):
    p = na.load(write(tmp_path, BASIC))
    calls = []
    assert na.run(p, runner=lambda argv, cwd, check: calls.append(argv) or Done(3)) == 3
    assert calls == [["fetch", "hello"]]


def test_only_from_and_unknown_step(tmp_path):
    p = na.load(write(tmp_path, BASIC))
    calls = []
    runner = lambda argv, cwd, check: calls.append(argv[0]) or Done(0)  # noqa: E731
    na.run(p, only=["local"], runner=runner)
    na.run(p, start="local", runner=runner)
    assert calls == ["echo", "echo"]
    with pytest.raises(na.PipelineError):
        na.run(p, only=["nope"], runner=runner)


def test_until_and_range_selection(tmp_path):
    p = na.load(write(tmp_path, BASIC))
    calls = []
    runner = lambda argv, cwd, check: calls.append(argv[0]) or Done(0)  # noqa: E731
    na.run(p, until="net", runner=runner)
    assert calls == ["fetch"]
    calls.clear()
    na.run(p, start="net", until="local", runner=runner)
    assert calls == ["fetch", "echo"]
    with pytest.raises(na.PipelineError, match="より前"):
        na.run(p, start="local", until="net", runner=runner)


def test_var_overrides_and_invalid_var(tmp_path, capsys):
    p = na.load(write(tmp_path, BASIC))
    calls = []
    runner = lambda argv, cwd, check: calls.append(argv) or Done(0)  # noqa: E731
    na.run(p, var_overrides={"x": "world"}, runner=runner)
    assert calls[0] == ["fetch", "world"]
    assert calls[1] == ["echo", "world"]

    out_text = na.show(p, var_overrides={"x": "custom"})
    assert "x = custom" in out_text
    assert "command: fetch custom" in out_text

    with pytest.raises(na.PipelineError, match="KEY=VALUE"):
        na._parse_override_vars(["invalid_format"])

    with pytest.raises(na.PipelineError, match="空"):
        na._parse_override_vars(["=val"])

    assert na.main(["run", str(p["_path"]), "-v", "x=cli_override", "--dry-run"]) == 0
    captured = capsys.readouterr().out
    assert "[dry-run] net: fetch cli_override" in captured
    assert "[dry-run] local: echo cli_override" in captured


def test_undefined_variable_is_an_error(tmp_path):
    p = na.load(write(tmp_path, BASIC.replace("{x}", "{y}")))
    with pytest.raises(na.PipelineError, match="y"):
        na.run(p, dry_run=True)


def test_show_formatting_text_and_json(tmp_path, capsys):
    p = na.load(write(tmp_path, BASIC))

    out_text = na.show(p)
    assert "Pipeline: t" in out_text
    assert "Requires:" in out_text
    assert "Tools: git" in out_text
    assert "Vars:" in out_text
    assert "x = hello" in out_text
    assert "1. [net] (network)" in out_text
    assert "command: fetch hello" in out_text
    assert "outputs: out.txt" in out_text
    assert "2. [local]" in out_text
    assert "command: echo hello" in out_text

    out_json_str = na.show(p, json_output=True)
    data = json.loads(out_json_str)
    assert data["name"] == "t"
    assert data["requires"]["tools"] == ["git"]
    assert data["vars"]["x"] == "hello"
    assert len(data["steps"]) == 2
    assert data["steps"][0]["name"] == "net"
    assert data["steps"][0]["network"] is True
    assert data["steps"][0]["expanded_run"] == ["fetch", "hello"]
    assert data["steps"][0]["outputs"] == ["out.txt"]
    assert data["steps"][1]["name"] == "local"
    assert data["steps"][1]["network"] is False
    assert data["steps"][1]["expanded_run"] == ["echo", "hello"]

    assert na.main(["show", str(p["_path"])]) == 0
    captured = capsys.readouterr().out
    assert "Pipeline: t" in captured

    assert na.main(["show", str(p["_path"]), "--json"]) == 0
    captured_json = capsys.readouterr().out
    assert json.loads(captured_json)["name"] == "t"

    # --format json is the canonical spelling; --json stays as shorthand, before or after the subcommand.
    for argv in (["show", str(p["_path"]), "--format", "json"], ["--format=json", "show", str(p["_path"])]):
        assert na.main(argv) == 0
        assert json.loads(capsys.readouterr().out) == json.loads(captured_json)
    assert na.main(["show", str(p["_path"]), "--format", "text"]) == 0
    assert "Pipeline: t" in capsys.readouterr().out
    with pytest.raises(SystemExit) as usage:  # a usage error under --format json is one JSON object on stderr
        na.main(["--format", "json", "show"])
    assert usage.value.code == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "usage"
    # 📜 --format toon: the same documents through Ironmate's vendored json_structure (show / doctor / run).
    from nagoyalib import load_json_structure
    toon = load_json_structure()
    for argv in (["show", str(p["_path"])], ["doctor", str(p["_path"])], ["run", str(p["_path"]), "--dry-run"]):
        assert na.main([*argv, "--json"]) in (0, 1)
        as_json = json.loads(capsys.readouterr().out)
        assert na.main(["--format=toon", *argv]) in (0, 1)
        out = capsys.readouterr().out
        # The two runs read the clock separately, so "started" may fall on either side of a second boundary.
        timeless = lambda doc: {**doc, "steps": [{k: v for k, v in step.items() if k != "started"}  # noqa: E731
                                                 for step in doc.get("steps", [])]} if "steps" in doc else doc
        assert not out.lstrip().startswith("{") and timeless(toon.parse_toon(out)) == timeless(as_json)
    import random
    rng = random.Random()
    values = [rng.randint(1, 9) * 10 ** -rng.randint(1, 12) for _ in range(5)]  # 🎲 A×10^-N, not hand-picked steps
    assert toon.parse_toon(na._doc_text({"values": values}, "toon")) == {"values": values}
    assert na._doc_value(na._doc_text({"values": values}, "toon")) == na._doc_value(na._doc_text({"values": values}, "json"))


def test_toon_loads_lazily_so_a_single_file_keeps_json(tmp_path):
    """Isolated single file (no nagoyalib/, no vendor/): JSON works, TOON is one structured io error."""
    import subprocess
    (tmp_path / "nagoyaction.py").write_bytes((Path(na.__file__).resolve()).read_bytes())
    pipeline = write(tmp_path, BASIC)
    env = dict(os.environ, PYTHONPATH=str(Path(na.__file__).resolve().parent))
    # Local CI exposes the Aoi checkout through PYTHONPATH. That must not supply
    # the optional package to this single-file negative case.
    run = lambda fmt: subprocess.run([sys.executable, "-I", "-S", str(tmp_path / "nagoyaction.py"), "show", str(pipeline),
                                      "--format", fmt], cwd=tmp_path, env=env,
                                     capture_output=True, text=True, timeout=20, check=False)
    assert json.loads(run("json").stdout)["schema"] == "nagoyaction-pipeline/1"
    refused = run("toon")
    assert (refused.returncode, refused.stdout) == (2, "")
    assert json.loads(refused.stderr)["error"]["code"] == "io" and "TOON" in refused.stderr


def test_cli_is_stdlib_only_and_runs_from_another_directory(tmp_path):
    # 1ファイルをコピーすれば使える: 別ディレクトリから python -S（site-packages なし）で実行できる
    out = _cli_args.run_cli(ROOT / "nagoyaction" / "nagoyaction.py", "run", CYCLE, "--dry-run",
                            python_options=("-S",), cwd=tmp_path)
    assert out.returncode in (0, 1), out.stderr  # 1 = 手元に uv がない環境では doctor が止める
    assert ("[dry-run] fetch" in out.stdout) or ("uv" in out.stdout and "✗" in out.stdout)


NAGOYA = Path(__file__).resolve().parents[1] / "nagoyaction.py"


_cli_args = load_cli_args()


def run_nagoyaction(args, *, cwd=None, env=None):
    # run_cli decodes stdout/stderr as UTF-8; force the child to emit UTF-8
    # even when the parent locale or PYTHONIOENCODING is not UTF-8.
    # A provided env replaces the environment, as with subprocess.run(env=...).
    child_env = dict(os.environ if env is None else env)
    for key in list(child_env):
        if key.upper() == "PYTHONIOENCODING":
            del child_env[key]
    child_env["PYTHONIOENCODING"] = "utf-8"
    return _cli_args.run_cli(
        NAGOYA, *args, python_options=("-S",), cwd=cwd, env=child_env,
    )


def write_pipeline(directory: Path, text: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "pipeline.toml"
    path.write_text(text, encoding="utf-8")
    return path


OK_PIPELINE = """
name = "t"
[requires]
python = "3.12"
tools = ["git"]
[[step]]
name = "local"
run = ["python", "-c", "print(1)"]
"""


def test_run_nagoyaction_decodes_japanese_help_under_a_non_utf8_parent_encoding():
    # The child must still emit UTF-8 so run_cli can decode 終了コード: when the
    # inherited environment would otherwise use a non-UTF-8 stdio encoding.
    # PYTHONIOENCODING=latin-1 is portable (Windows / macOS / Linux).
    hostile = dict(os.environ)
    for key in list(hostile):
        if key.upper() in {"PYTHONIOENCODING", "PYTHONUTF8"}:
            del hostile[key]
    hostile["PYTHONIOENCODING"] = "latin-1"
    hostile["PYTHONUTF8"] = "0"
    proc = run_nagoyaction(["--help"], env=hostile)
    assert proc.returncode == 0, proc.stderr
    assert "終了コード:" in proc.stdout


def test_help_documents_every_flag_and_exit_codes():
    top = run_nagoyaction(["--help"])
    assert top.returncode == 0, top.stderr
    assert "doctor" in top.stdout and "show" in top.stdout and "run" in top.stdout
    assert "--format" in top.stdout and "--json" in top.stdout and "nagoyaction-error/1" in top.stdout
    assert "終了コード:" in top.stdout and "error.code" in top.stdout

    expected = {
        "doctor": ["pipeline", "--offline", "--json", "nagoyaction-doctor/1", "終了コード:"],
        "show": ["pipeline", "--var", "--json", "nagoyaction-pipeline/1", "KEY=VALUE", "終了コード:"],
        "run": ["pipeline", "--offline", "--only", "--from", "--until", "--var",
                "--dry-run", "--receipt", "--json", "nagoyaction-run/1", "終了コード:"],
    }
    for cmd, needles in expected.items():
        proc = run_nagoyaction([cmd, "--help"])
        assert proc.returncode == 0, proc.stderr
        for needle in needles:
            assert needle in proc.stdout, cmd + " missing " + needle


def test_cli_json_doctor_show_run_and_errors(tmp_path):
    ok = write_pipeline(tmp_path, OK_PIPELINE)
    shown = run_nagoyaction(["show", str(ok), "--json"], cwd=Path("/"))
    assert shown.returncode == 0 and shown.stderr == ""
    body = json.loads(shown.stdout)
    assert body["schema"] == "nagoyaction-pipeline/1" and body["name"] == "t"

    for args in (["doctor", str(ok), "--json"], ["--json", "doctor", str(ok)], ["doctor", "--json", str(ok)]):
        doctor = run_nagoyaction(args)
        assert doctor.returncode == 0, (args, doctor.stderr)
        doc = json.loads(doctor.stdout)
        assert doc["schema"] == "nagoyaction-doctor/1" and doc["ok"] is True and doc["exit"] == 0
        assert doctor.stderr == ""

    dry = run_nagoyaction(["run", str(ok), "--dry-run", "--json"])
    assert dry.returncode == 0, dry.stderr
    ran = json.loads(dry.stdout)
    assert ran["schema"] == "nagoyaction-run/1" and ran["exit"] == 0 and ran["dry_run"] is True
    assert ran["steps"][0]["step"] == "local" and ran["steps"][0]["reason"] == "dry-run"
    assert ran["checks"][0]["check"] == "python"
    assert "[dry-run]" not in dry.stdout

    missing_tool = write_pipeline(tmp_path / "badtool", """
name = "t"
[requires]
python = "3.12"
tools = ["nagoyaction-missing-tool"]
[[step]]
name = "local"
run = ["python", "-c", "print(1)"]
""")
    failed = run_nagoyaction(["--json", "run", str(missing_tool)])
    assert failed.returncode == 1, failed.stdout
    stopped = json.loads(failed.stdout)
    err = json.loads(failed.stderr)
    assert stopped["schema"] == "nagoyaction-doctor/1" and stopped["ok"] is False
    assert err["schema"] == "nagoyaction-error/1" and err["error"]["code"] == "doctor" and err["exit"] == 1
    assert "nagoyaction-run/1" not in failed.stdout

    step = write_pipeline(tmp_path / "step", """
name = "t"
[requires]
python = "3.12"
[[step]]
name = "fail"
run = %s
""" % json.dumps([sys.executable, "-c", "import sys; raise SystemExit(5)"]))
    broke = run_nagoyaction(["run", str(step), "--json"])
    assert broke.returncode == 5, broke.stderr
    ran = json.loads(broke.stdout)
    err = json.loads(broke.stderr)
    assert ran["schema"] == "nagoyaction-run/1" and ran["exit"] == 5
    assert ran["steps"][0]["returncode"] == 5
    assert err["error"]["code"] == "step" and err["exit"] == 5 and "fail" in err["error"]["message"]

    invalid = write_pipeline(tmp_path / "invalid", 'name = "t"\n')
    pipeline = run_nagoyaction(["show", str(invalid), "--json"])
    assert pipeline.returncode == 2 and pipeline.stdout == ""
    assert json.loads(pipeline.stderr)["error"]["code"] == "pipeline"

    broken_toml = write_pipeline(tmp_path / "toml", "[\n")
    toml_err = run_nagoyaction(["--json", "doctor", str(broken_toml)])
    assert toml_err.returncode == 2 and toml_err.stdout == ""
    assert json.loads(toml_err.stderr)["error"]["code"] == "toml"

    missing = run_nagoyaction(["doctor", str(tmp_path / "nope.toml"), "--json"])
    assert missing.returncode == 2 and missing.stdout == ""
    assert json.loads(missing.stderr)["error"]["code"] == "io"

    usage = run_nagoyaction(["--json"])
    assert usage.returncode == 2 and usage.stdout == ""
    assert json.loads(usage.stderr)["error"]["code"] == "usage"

    text_usage = run_nagoyaction(["run"])
    assert text_usage.returncode == 2
    assert "nagoyaction-error" not in text_usage.stderr
    assert "pipeline" in text_usage.stderr

# Fail-collect: explicit graph, real process exits, append-only boundaries.
def _collect_plan(tmp_path):
    steps = [
        ("first", [], "raise SystemExit(7)"),
        ("dependent", ["first"], "raise SystemExit(99)"),
        ("independent", [], "raise SystemExit(9)"),
        ("later", [], "pass"),
        ("transitive", ["dependent"], "raise SystemExit(99)"),
    ]
    text = 'name = "collect"\nfailure_policy = "collect"\n'
    for name, needs, code in steps:
        text += "\n[[step]]\n" + 'name = ' + json.dumps(name) + "\n"
        text += "needs = " + json.dumps(needs) + "\ntimeout_seconds = 5\n"
        text += "run = " + json.dumps([sys.executable, "-c", code]) + "\n"
    return na.load(write(tmp_path, text))


def test_collect_retains_multiple_errors_and_blocks_only_dependents(tmp_path):
    p = _collect_plan(tmp_path)
    receipt = tmp_path / "receipt.jsonl"
    records = []
    assert na.run(p, receipt=receipt, records=records) == 7
    assert [r["status"] for r in records] == ["failed", "blocked", "failed", "completed", "blocked"]
    assert records[1]["blocked_by"] == ["first"]
    assert records[4]["blocked_by"] == ["dependent"]
    assert [r["effective_exit_code"] for r in records if r["status"] == "failed"] == [7, 9]
    saved = [json.loads(line) for line in receipt.read_text().splitlines()]
    assert len({r["run_id"] for r in saved}) == 1
    assert [r["step"] for r in saved if r["status"] == "started"] == ["first", "independent", "later"]
    assert [r for r in saved if r["status"] != "started"] == records
    # Repeating a run cannot erase the first failure.
    assert na.run(p, receipt=receipt) == 7
    repeated = [json.loads(line) for line in receipt.read_text().splitlines()]
    assert repeated[:len(saved)] == saved
    assert len({r["run_id"] for r in repeated}) == 2


def test_collect_timeout_is_a_recorded_failure_and_unproven_termination_blocks(tmp_path):
    import subprocess
    p = _collect_plan(tmp_path)
    records, calls = [], []
    def runner(argv, **kw):
        calls.append(kw["timeout"])
        raise subprocess.TimeoutExpired(argv, kw["timeout"])
    assert na.run(p, receipt=tmp_path / "r.jsonl", runner=runner, records=records) == 124
    assert calls == [5]
    assert records[0]["failure_kind"] == "timeout"
    assert "returncode" not in records[0]
    assert records[0]["effective_exit_code"] == 124
    assert all(r["status"] == "blocked" for r in records[1:])
    assert all("first" in r["blocked_by"] for r in records[1:])


def test_collect_records_launch_error_and_continues_independent(tmp_path):
    p = _collect_plan(tmp_path)
    calls = []
    def runner(argv, **kw):
        calls.append(argv)
        if len(calls) == 1:
            raise FileNotFoundError("missing")
        return Done(0)
    records = []
    assert na.run(p, receipt=tmp_path / "r.jsonl", runner=runner, records=records) == 127
    assert records[0]["failure_kind"] == "launch_error"
    assert records[0]["exception_type"] == "FileNotFoundError"
    assert records[2]["status"] == records[3]["status"] == "completed"


@pytest.mark.parametrize("change", [
    {"needs": ["later"]}, {"needs": ["first", "first"]}, {"needs": None},
    {"timeout_seconds": 0}, {"timeout_seconds": True}, {"timeout_seconds": None},
])
def test_collect_rejects_unknown_or_invalid_dependencies_before_execution(tmp_path, change):
    p = _collect_plan(tmp_path)
    p["step"][1].update(change)
    with pytest.raises(na.PipelineError):
        na.run(p, receipt=tmp_path / "r.jsonl", runner=lambda *a, **kw: pytest.fail("ran"))


def test_collect_requires_receipt_full_plan_and_explicit_projection(tmp_path):
    p = _collect_plan(tmp_path)
    for options in ({}, {"receipt": tmp_path / "r.jsonl", "start": "later"},
                    {"receipt": tmp_path / "r.jsonl", "offline": True},
                    {"receipt": tmp_path / "r.jsonl", "quiet": True}):
        with pytest.raises(na.PipelineError):
            na.run(p, runner=lambda *a, **kw: pytest.fail("ran"), **options)
    plan = json.loads(na.show(p, json_output=True))
    assert plan["failure_policy"] == "collect"
    assert plan["steps"][1]["needs"] == ["first"]
    assert plan["steps"][0]["timeout_seconds"] == 5
    with pytest.raises(ValueError, match="serial"):
        na.pipeline_step_ids(plan)

def test_collect_real_timeout_and_unobserved_process_control(tmp_path):
    import subprocess
    p = _collect_plan(tmp_path)
    p["step"][0]["run"] = [sys.executable, "-c", "import time; time.sleep(30)"]
    p["step"][0]["timeout_seconds"] = 1
    records = []
    receipt = tmp_path / "real-timeout.jsonl"
    assert na.run(p, receipt=receipt, records=records) == 124
    saved = [json.loads(line) for line in receipt.read_text().splitlines()]
    assert saved[0]["status"] == "started"
    assert saved[1]["failure_kind"] == "timeout"
    assert saved[1]["elapsed_ms"] >= 0
    assert all(r["status"] == "blocked" for r in records[1:])

    def failed_runner(*args, **kwargs):
        raise subprocess.SubprocessError("wait could not establish termination")
    records.clear()
    assert na.run(p, receipt=receipt, runner=failed_runner, records=records) == 125
    assert records[0]["failure_kind"] == "process_control_error"
    assert all(r["status"] == "blocked" for r in records[1:])
