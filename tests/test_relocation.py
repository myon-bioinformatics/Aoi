"""NagoyAction delegates relocation staging and process execution to providers."""
import hashlib
import subprocess

import pytest

import nagoyaction as na


def manifest():
    return {"entry": "scripts/tool.py",
            "files": {"scripts/tool.py": "talklib/tool.py", "data.txt": "assets/data.txt"},
            "args": ["@file:data.txt", "literal"], "stdin": "input"}


def test_declared_observer_uses_real_subprocess_and_no_ambient_env(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "ambient")
    monkeypatch.setenv("PROBE_SENTINEL", "ambient")
    source = (
        "import os, pathlib, sys\n"
        "assert 'PROBE_SENTINEL' not in os.environ\n"
        "assert 'PYTHONPATH' not in os.environ\n"
        "assert not list(pathlib.Path.cwd().iterdir())\n"
        "assert sys.argv[2] == 'literal'\n"
        "sys.stdout.buffer.write(pathlib.Path(sys.argv[1]).read_bytes() + sys.stdin.buffer.read())\n"
    )
    outputs = []

    def probe(root, files, *, observe):
        # Test double for xprobe; real provider integration requires its accepted SHA.
        for index, layout in enumerate(({name: name for name in files}, files)):
            workspace = root / str(index)
            placements = {}
            for name, dest in layout.items():
                path = workspace / dest
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source if name.endswith(".py") else "data", encoding="utf-8")
                placements[name] = path
            outputs.append(observe(workspace, placements))
        digest = hashlib.sha256(b"datainput").hexdigest()
        return {"schema": "xprobe-relocation/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64, "status": "pass",
                "baseline_sha256": digest, "relocated_sha256": digest,
                "candidate_attempted": True, "error_type": None,
                "mutation_plan": {"relative_paths_changed": 2, "contents_changed": 0}}

    def run_bytes(argv, *, cwd, env, stdin, timeout, max_output_bytes):
        assert max_output_bytes == 1024 * 1024
        assert timeout == 30
        return subprocess.run(argv, cwd=cwd, env=env, input=stdin, timeout=timeout,
                              capture_output=True, check=True)

    def build_env(env, *, inherit):
        assert not inherit
        return env

    result = na.relocation_check(tmp_path, manifest(), probe=probe, command=tuple,
                                 run_bytes=run_bytes, build_env=build_env)
    assert outputs == [b"datainput", b"datainput"]
    assert result["status"] == "pass"
    assert [row["returncode"] for row in result["observations"]] == [0, 0]
    assert [row["cwd"] for row in result["observations"]] == ["empty", "empty"]
    assert result["cwd_contract"] == {"baseline": "empty", "candidate": "empty"}


@pytest.mark.parametrize("overrides", [
    {"extra": True}, {"entry": "unknown"}, {"args": ["@file:unknown"]},
    {"args": "text"}, {"stdin": 4}, {"cwd": "ambient"}, {"timeout": 0},
])
def test_invalid_manifest(overrides):
    with pytest.raises(ValueError):
        na.relocation_check(".", {**manifest(), **overrides}, probe=None,
                            command=None, run_bytes=None, build_env=None)


def test_failed_child_keeps_exit_code_without_raw_output(tmp_path):
    workspace = tmp_path / "stage"
    workspace.mkdir()

    def probe(root, files, *, observe):
        with pytest.raises(subprocess.CalledProcessError):
            observe(workspace, {"scripts/tool.py": workspace / "tool.py",
                                "data.txt": workspace / "data.txt"})
        return {"schema": "xprobe-relocation/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64, "status": "baseline_failed",
                "baseline_sha256": None, "relocated_sha256": None,
                "candidate_attempted": False, "error_type": "CalledProcessError"}

    def run_bytes(*args, **kwargs):
        raise subprocess.CalledProcessError(7, args, stderr=b"private text")

    report = na.relocation_check(tmp_path, manifest(), probe=probe, command=tuple,
                                 run_bytes=run_bytes, build_env=lambda env, **_: env)
    assert report["status"] == "baseline_failed"
    assert report["cwd_contract"] == {"baseline": "empty", "candidate": "empty"}
    assert report["observations"] == [{"cwd": "empty", "error_type": "CalledProcessError",
                                       "returncode": 7}]
    assert "private text" not in str(report)


def test_missing_provider_is_not_a_pass(tmp_path, capsys):
    config = tmp_path / "relocation.toml"
    config.write_text('entry = "tool.py"\n[files]\n"tool.py" = "other/tool.py"\n', encoding="utf-8")
    assert na.main(["relocation", str(config), "--root", str(tmp_path),
                    "--xprobe-source", str(tmp_path / "missing.py"),
                    "--cli-args-source", str(tmp_path / "missing.py")]) == 2
    assert "nagoyaction-relocation-error/1" in capsys.readouterr().err


def test_declared_rename_plan_passes_to_canonical_probe():
    plan = {"scripts/tool.py": {"calculate": "probe_fn", "Worker": "ProbeClass",
                               "instance": "probe_obj"}}
    seen = []

    def probe(root, files, *, observe, python_renames):
        seen.append(python_renames)
        assert files == manifest()["files"]
        return {"status": "pass", "renamed_files": 1, "rename_rules": 3}

    report = na.relocation_check(".", {**manifest(), "python_renames": plan},
                                 probe=probe, command=None, run_bytes=None, build_env=None)
    assert seen == [plan]
    assert report["rename_rules"] == 3


def test_declared_deletion_plan_delegates_to_xprobe():
    plan = {"entry": "check.py", "files": {"check.py": "check.py",
                                         "old.py": "old.py", "provider.py": "provider.py"},
            "delete_files": ["old.py"], "python_deletions": {"provider.py": ["old_fn"]},
            "python_import_deletions": {"check.py": ["old_binding"]}}
    seen = []

    def probe(root, files, *, observe, delete_files, python_deletions, python_import_deletions):
        seen.append((delete_files, python_deletions, python_import_deletions))
        assert files == plan["files"]
        return {"schema": "xprobe-deletion/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64, "status": "deletion_failed"}

    report = na.relocation_check(".", plan, probe=probe, command=None, run_bytes=None, build_env=None)
    assert seen == [(["old.py"], {"provider.py": ["old_fn"]}, {"check.py": ["old_binding"]})]
    assert report["provider_status"] == "deletion_failed"
    assert report["status"] == "invalid_evidence"  # plan delegation is not execution


@pytest.mark.parametrize("removed", [["scripts/tool.py"], ["data.txt"], "data.txt"])
def test_deletion_cannot_remove_explicit_command_bindings(removed):
    with pytest.raises(ValueError, match="deletion must retain|delete_files must be an array"):
        na.relocation_check(".", {**manifest(), "delete_files": removed}, probe=None,
                            command=None, run_bytes=None, build_env=None)


@pytest.mark.parametrize("condition,match", [
    ({"candidate_cwd": "entry"}, "unchanged cwd"),
    ({"candidate_environment": {"RFP_PROBE_INPUT": "changed"}}, "unchanged declared environment"),
])
def test_import_deletion_rejects_combined_execution_conditions(condition, match):
    def forbidden(*args, **kwargs):
        pytest.fail("invalid deletion plan reached the provider")

    plan = {"entry": "tool.py", "files": {"tool.py": "tool.py"},
            "python_import_deletions": {"tool.py": ["old_binding"]}, **condition}
    with pytest.raises(ValueError, match=match):
        na.relocation_check(".", plan, probe=forbidden, command=None,
                            run_bytes=None, build_env=None)


def test_declared_scope_plan_delegates_to_xprobe():
    names = {"scripts/tool.py": {"value": "probe_local"}}
    scopes = {"scripts/tool.py": "calculate"}

    def probe(root, files, *, observe, python_renames, python_rename_scopes):
        assert python_renames == names
        assert python_rename_scopes == scopes
        return {"status": "pass", "rename_scopes": python_rename_scopes}

    report = na.relocation_check(".", {**manifest(), "python_renames": names,
                                        "python_rename_scopes": scopes},
                                 probe=probe, command=None, run_bytes=None, build_env=None)
    assert report["rename_scopes"] == scopes


def test_missing_scoped_capability_never_silently_passes():
    def old_probe(root, files, *, observe, python_renames):
        pytest.fail("scope option was silently removed")

    with pytest.raises(TypeError):
        na.relocation_check(".", {**manifest(),
                                    "python_renames": {"scripts/tool.py": {"value": "probe"}},
                                    "python_rename_scopes": {"scripts/tool.py": "calculate"}},
                            probe=old_probe, command=None, run_bytes=None, build_env=None)

def _fixture_cardinality(n, *, min_order, max_order):
    # Known small test inputs only; deliberately not a second counting algorithm.
    assert min_order == 1
    return {(1, 2): 1, (2, 1): 2, (2, 2): 3}[n, max_order]


def test_suite_rejects_overlapping_factor_assignments_before_execution():
    def plan(names, **kwargs):
        return {"cases": [{"id": "a+b", "factors": ["a", "b"]}]}

    def forbidden(*args, **kwargs):
        pytest.fail("invalid combination executed an observer")

    with pytest.raises(ValueError, match="overlapping factor"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {"tool.py": "tool.py"},
            "factors": {"a": {"files": {"tool.py": "a.py"}},
                        "b": {"files": {"tool.py": "b.py"}}}},
            planner=plan, count_candidates=_fixture_cardinality, probe=forbidden, command=None, run_bytes=None, build_env=None)


@pytest.mark.parametrize("returncodes,paths,provider_status,expected", [
    ([], 1, "pass", "invalid_evidence"),
    ([0], 1, "pass", "invalid_evidence"),
    ([0, 7], 1, "pass", "invalid_evidence"),
    ([0, False], 1, "pass", "invalid_evidence"),
    ([], 1, "output_changed", "invalid_evidence"),
    ([], 1, "baseline_failed", "invalid_evidence"),
    ([0], 1, "baseline_failed", "invalid_evidence"),
    ([0, 0], True, "pass", "insufficient_mutation"),
    ([0, 0], 0, "pass", "insufficient_mutation"),
    ([0, 0], 0, "output_changed", "insufficient_mutation"),
    ([], 1, "relocated_failed", "invalid_evidence"),
    ([0], 1, "relocated_failed", "invalid_evidence"),
    ([0, 0], 1, "relocated_failed", "invalid_evidence"),
    ([0, 0], 1, "unrecognized_status", "invalid_evidence"),
    ([0, 0], 1, "pass", "pass"),
    ([0, 0], 1, "output_changed", "failed"),
])
def test_suite_requires_successful_observations_and_effective_mutation(
        tmp_path, returncodes, paths, provider_status, expected):
    def plan(names, **kwargs):
        return {"schema": "xprobe-relocation-factors/1", **kwargs,
                "cases": [{"id": "a", "factors": ["a"]}],
                "all_candidates_selected": True, "selected_count": 1, "candidate_total": 1}

    calls = []

    def run_bytes(argv, **kwargs):
        code = returncodes[len(calls)]
        stdout = b"changed" if provider_status == "output_changed" and calls else b"same"
        calls.append(argv)
        return subprocess.CompletedProcess(argv, code, stdout=stdout, stderr=b"")

    def probe(root, files, *, observe):
        for index in range(len(returncodes)):
            workspace = root / str(index)
            workspace.mkdir()
            observe(workspace, {"tool.py": workspace / ("tool.py" if not index else "moved.py")})
        return {"schema": "xprobe-relocation/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64, "status": provider_status,
                "candidate_attempted": True, "error_type": None,
                "baseline_sha256": hashlib.sha256(b"same").hexdigest(),
                "relocated_sha256": hashlib.sha256(
                    b"changed" if provider_status == "output_changed" else b"same").hexdigest(),
                "mutation_plan": {"relative_paths_changed": paths, "contents_changed": 0}}

    result = na.relocation_suite(tmp_path, {
        "entry": "tool.py", "files": {"tool.py": "tool.py"},
        "factors": {"a": {"files": {"tool.py": "moved.py"}}}},
        planner=plan, count_candidates=_fixture_cardinality, probe=probe, command=tuple,
        run_bytes=run_bytes, build_env=lambda env, **_: env)
    assert result["status"] == ("incomplete" if expected == "insufficient_mutation" else expected)
    assert result["passed"] is (expected == "pass")
    assert result["complete"] is (expected in ("pass", "failed"))
    row = result["results"][0]
    assert row["status"] == ("output_changed" if expected == "failed" else expected)
    assert row["report"]["provider_status"] == provider_status
    assert [item["returncode"] for item in row["report"]["observations"]] == returncodes
    assert len(calls) == len(returncodes)
    if expected == "failed":
        baseline, candidate = row["report"]["observations"]
        assert baseline["stdout_sha256"] != candidate["stdout_sha256"]

@pytest.mark.parametrize("deletion", [False, True])
@pytest.mark.parametrize("effective", [False, True])
def test_suite_candidate_failure_requires_effective_mutation_and_real_child_error(
        tmp_path, deletion, effective):
    # Use a real subprocess, not a provider's claimed verdict alone.
    source = "import pathlib, sys\nsys.exit(0 if pathlib.Path(__file__).name == 'tool.py' and pathlib.Path(__file__).with_name('required.txt').is_file() else 7)\n"
    files = {name: name for name in ("tool.py", "required.txt")}
    factor = {"delete_files": ["required.txt"]} if deletion else {"files": {"tool.py": "moved.py"}}

    def plan(names, **kwargs):
        return {"schema": "xprobe-relocation-factors/1", **kwargs,
                "cases": [{"id": "a", "factors": ["a"]}],
                "all_candidates_selected": True, "selected_count": 1, "candidate_total": 1}

    def probe(root, files, *, observe, **options):
        for phase in ("base", "candidate"):
            workspace = root / phase
            workspace.mkdir()
            placements = {}
            for name in files:
                if phase == "candidate" and deletion and name == "required.txt":
                    continue
                path = workspace / ("moved.py" if phase == "candidate" and not deletion and name == "tool.py" else name)
                path.write_text(source if name == "tool.py" else "", encoding="utf-8")
                placements[name] = path
            if phase == "base":
                assert observe(workspace, placements) == b""
            else:
                with pytest.raises(subprocess.CalledProcessError) as error:
                    observe(workspace, placements)
                assert error.value.returncode == 7
        return {"schema": "xprobe-deletion/1" if deletion else "xprobe-relocation/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64,
                "status": "deletion_failed" if deletion else "relocated_failed",
                "candidate_attempted": True, "error_type": "CalledProcessError",
                "baseline_sha256": hashlib.sha256(b"").hexdigest(),
                "candidate_sha256" if deletion else "relocated_sha256": None,
                "deleted_files": ["required.txt"] if deletion else [],
                "mutation_plan": {"relative_paths_changed": int(effective and not deletion),
                                  "contents_changed": 0, "files_removed": int(effective and deletion)}}

    def run_bytes(argv, **kwargs):
        return subprocess.run(argv, cwd=kwargs["cwd"], env=kwargs["env"],
                              input=kwargs["stdin"], timeout=kwargs["timeout"],
                              capture_output=True, check=True)

    result = na.relocation_suite(tmp_path, {
        "entry": "tool.py", "files": files, "factors": {"a": factor}},
        planner=plan, count_candidates=_fixture_cardinality, probe=probe,
        command=tuple, run_bytes=run_bytes, build_env=lambda env, **_: env)
    assert result["status"] == ("failed" if effective else "incomplete")
    assert result["complete"] is effective
    assert not result["passed"]
    row = result["results"][0]
    assert row["status"] == (("deletion_failed" if deletion else "relocated_failed")
                             if effective else "insufficient_mutation")
    assert [item["returncode"] for item in row["report"]["observations"]] == [0, 7]


def test_evidence_inventory_allows_reordering_but_not_omissions_or_duplicate_receipts():
    exact = na.reconcile_evidence_ids(["alpha", "beta"], ["beta", "alpha"])
    assert exact == {"expected_count": 2, "observed_count": 2, "missing": [],
                     "unexpected": [], "duplicates": [], "complete": True}
    # Even a matching row count is insufficient.
    duplicate = na.reconcile_evidence_ids(["alpha", "beta"], ["alpha", "alpha"])
    assert duplicate["missing"] == ["beta"]
    assert duplicate["duplicates"] == ["alpha"]
    assert not duplicate["complete"]
    replaced = na.reconcile_evidence_ids(["alpha", "beta"], ["alpha", "gamma"])
    assert replaced["missing"] == ["beta"]
    assert replaced["unexpected"] == ["gamma"]
    assert not replaced["complete"]
    assert not na.reconcile_evidence_ids([], [])["complete"]


@pytest.mark.parametrize("planned,observed", [
    (["a", "a"], []), ("a", ["a"]), ([""], []), (["a"], [None]),
    (["a"], {"a"}), (["a"], [" "]),
])
def test_evidence_inventory_rejects_invalid_declarations_and_ids(planned, observed):
    with pytest.raises(ValueError):
        na.reconcile_evidence_ids(planned, observed)


@pytest.mark.parametrize("cases,count", [
    ([{"id": "a", "factors": ["a"]}, {"id": "a", "factors": ["b"]}], 2),
    ([{"id": "a", "factors": ["a"]}], 2),
    ([], 0),
])
def test_relocation_suite_rejects_bad_plan_inventory_before_observation(cases, count):
    def plan(names, **kwargs):
        return {"cases": cases, "selected_count": count, "all_candidates_selected": True}

    def forbidden(*args, **kwargs):
        pytest.fail("invalid plan executed an observer")

    with pytest.raises(ValueError, match="evidence ID|plan inventory"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {"tool.py": "tool.py"},
            "factors": {"a": {"files": {"tool.py": "a.py"}},
                        "b": {"files": {"tool.py": "b.py"}}}},
            planner=plan, count_candidates=_fixture_cardinality, probe=forbidden, command=None, run_bytes=None, build_env=None)


def test_relocation_suite_reports_missing_ids_after_baseline_failure(tmp_path):
    def plan(names, **kwargs):
        return {"schema": "xprobe-relocation-factors/1", **kwargs,
                "cases": [{"id": name, "factors": [name]} for name in names],
                "selected_count": len(names), "candidate_total": len(names),
                "all_candidates_selected": True}

    calls = []

    def probe(root, files, *, observe):
        calls.append(files)
        workspace = root / "base"
        workspace.mkdir()
        source = workspace / "tool.py"
        source.write_text("raise SystemExit(7)\n", encoding="utf-8")
        with pytest.raises(subprocess.CalledProcessError) as exc:
            observe(workspace, {"tool.py": source})
        assert exc.value.returncode == 7
        return {"schema": "xprobe-relocation/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64, "status": "baseline_failed",
                "baseline_sha256": None, "relocated_sha256": None,
                "candidate_attempted": False, "error_type": "CalledProcessError"}

    def run_bytes(argv, **kwargs):
        return subprocess.run(argv, cwd=kwargs["cwd"], env=kwargs["env"],
                              input=kwargs["stdin"], timeout=kwargs["timeout"],
                              capture_output=True, check=True)

    result = na.relocation_suite(tmp_path, {
        "entry": "tool.py", "files": {"tool.py": "tool.py"}, "max_order": 1,
        "factors": {"a": {"files": {"tool.py": "a.py"}},
                    "b": {"files": {"tool.py": "b.py"}}}},
        planner=plan, count_candidates=_fixture_cardinality, probe=probe, command=tuple,
        run_bytes=run_bytes, build_env=lambda env, **_: env)
    assert len(calls) == 1
    assert result["status"] == "baseline_failed" and not result["complete"]
    assert result["evidence_inventory"]["missing"] == ["b"]
    assert not result["evidence_inventory"]["complete"]



@pytest.mark.parametrize("cases", [
    # A planner can return self-consistent IDs/counts but omit a declared factor.
    [{"id": "a", "factors": ["a"]}],
    # A combination does not substitute for either mandatory singleton.
    [{"id": "a+b", "factors": ["a", "b"]}],
    [{"id": "a", "factors": ["a"]}, {"id": "b", "factors": ["a"]}],
    [{"id": "a", "factors": ["a"]}, {"id": "b", "factors": ["b"]},
     {"id": "alias", "factors": ["a", "b"]}],
    [{"id": "a", "factors": []}],
    [{"id": "a", "factors": ["undeclared"]}],
    [{"id": "a", "factors": ["a", "a"]}],
    [{"id": "a", "factors": ["a"]}, {"id": "a+b", "factors": ["a", "b"]},
     {"id": "b", "factors": ["b"]}],
])
def test_relocation_suite_rejects_factor_inventory_substitution(cases):
    def plan(names, **kwargs):
        return {"cases": cases, "selected_count": len(cases), "all_candidates_selected": True}

    def forbidden(*args, **kwargs):
        pytest.fail("invalid factor inventory executed an observer")

    with pytest.raises(ValueError, match="plan inventory"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {"tool.py": "tool.py", "data.txt": "data.txt"},
            "factors": {"a": {"files": {"tool.py": "a.py"}},
                        "b": {"files": {"data.txt": "b.txt"}}}},
            planner=plan, count_candidates=_fixture_cardinality, probe=forbidden, command=None, run_bytes=None, build_env=None)


@pytest.mark.parametrize("budget, order, groups, total, complete", [
    (1, 2, ["a", "b"], 2, True),  # falsely shrink the candidate universe
    (1, 2, ["a", "b"], 3, False),  # omit a required selected combination
    (1, 2, ["a", "b", "a+b"], 2, True),  # forged total
    (1, 2, ["a", "b", "a+b"], 3, False),  # forged completeness
    (0, 2, ["a", "b", "a+b"], 3, True),  # exceed budget
    (1, 1, ["a", "b", "a+b"], 3, True),  # exceed declared order
    (0, 2, ["a", "b"], True, False),  # boolean is not a count
])
def test_relocation_suite_rejects_combination_inventory_substitution(
        budget, order, groups, total, complete):
    def plan(names, **kwargs):
        return {"cases": [{"id": ident, "factors": ident.split("+")} for ident in groups],
                "selected_count": len(groups), "candidate_total": total,
                "all_candidates_selected": complete}

    def forbidden(*args, **kwargs):
        pytest.fail("invalid combination inventory executed an observer")

    with pytest.raises(ValueError, match="plan inventory"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {"tool.py": "tool.py", "data.txt": "data.txt"},
            "max_order": order, "combination_count": budget,
            "factors": {"a": {"files": {"tool.py": "a.py"}},
                        "b": {"files": {"data.txt": "b.txt"}}}},
            planner=plan, count_candidates=_fixture_cardinality, probe=forbidden, command=None, run_bytes=None, build_env=None)

@pytest.mark.parametrize("supplied", [2, 1, True, None])
def test_suite_consumes_independent_cardinality_before_observation(supplied):
    calls = []

    def count_candidates(n, *, min_order, max_order):
        calls.append((n, min_order, max_order))
        return supplied

    def plan(names, **kwargs):
        return {"cases": [{"id": ident, "factors": ident.split("+")}
                          for ident in ("a", "b", "a+b")],
                "selected_count": 3, "candidate_total": 3, "all_candidates_selected": True}

    def forbidden(*args, **kwargs):
        pytest.fail("invalid independent count executed an observer")

    with pytest.raises(ValueError, match="plan inventory"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {"tool.py": "tool.py", "data.txt": "data.txt"},
            "factors": {"a": {"files": {"tool.py": "a.py"}},
                        "b": {"files": {"data.txt": "b.txt"}}}},
            planner=plan, count_candidates=count_candidates, probe=forbidden,
            command=None, run_bytes=None, build_env=None)
    assert calls == [(2, 1, 2)]


@pytest.mark.parametrize("field,value", [
    ("seed", 42), ("seed", True), ("max_order", 1),
    ("combination_count", 0), ("combination_count", True),
    ("schema", "unknown/1"), ("seed", None),
])
def test_suite_rejects_plan_from_different_selection_conditions(field, value):
    def plan(names, **kwargs):
        # IDs and counts are valid, but the receipt describes another selection.
        return {"schema": "xprobe-relocation-factors/1", **kwargs,
                "cases": [{"id": ident, "factors": ident.split("+")}
                          for ident in ("a", "b", "a+b")],
                "selected_count": 3, "candidate_total": 3,
                "all_candidates_selected": True, field: value}

    def forbidden(*args, **kwargs):
        pytest.fail("unbound selection executed an observer")

    with pytest.raises(ValueError, match="selection conditions"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {"tool.py": "tool.py", "data.txt": "data.txt"},
            "seed": 1, "max_order": 2, "combination_count": 1,
            "factors": {"a": {"files": {"tool.py": "a.py"}},
                        "b": {"files": {"data.txt": "b.txt"}}}},
            planner=plan, count_candidates=_fixture_cardinality,
            probe=forbidden, command=None, run_bytes=None, build_env=None)


@pytest.mark.parametrize("seed", [True, 1.0, 2**63, -(2**63)-1, None])
def test_suite_rejects_invalid_declared_seed_before_provider(seed):
    def forbidden(*args, **kwargs):
        pytest.fail("invalid seed reached a provider")

    with pytest.raises(ValueError, match="plan inventory: seed"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {"tool.py": "tool.py"},
            "seed": seed, "factors": {"a": {"files": {"tool.py": "a.py"}}}},
            planner=forbidden, count_candidates=forbidden,
            probe=forbidden, command=None, run_bytes=None, build_env=None)


@pytest.mark.parametrize("bad", ["mixed", "bound", "duplicate", "overlap", "empty"])
def test_file_removal_suite_rejects_invalid_declarations_before_observation(bad):
    def plan(names, **kwargs):
        return {"schema": "xprobe-relocation-factors/1", **kwargs,
                "cases": [{"id": "a", "factors": ["a"]},
                          {"id": "b", "factors": ["b"]},
                          {"id": "a+b", "factors": ["a", "b"]}],
                "all_candidates_selected": True, "selected_count": 3, "candidate_total": 3}

    factors = {"a": {"delete_files": ["a.py"]}, "b": {"delete_files": ["b.py"]}}
    factors["b"] = {
        "mixed": {"files": {"b.py": "moved.py"}},
        "bound": {"delete_files": ["tool.py"]},
        "duplicate": {"delete_files": ["b.py", "b.py"]},
        "overlap": {"delete_files": ["a.py"]},
        "empty": {"delete_files": []},
    }[bad]

    def forbidden(*args, **kwargs):
        pytest.fail("invalid removal plan executed an observer")

    with pytest.raises(ValueError, match="removal"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {name: name for name in ("tool.py", "a.py", "b.py")},
            "factors": factors}, planner=plan, count_candidates=_fixture_cardinality,
            probe=forbidden, command=None, run_bytes=None, build_env=None)


@pytest.mark.parametrize("fault,expected", [
    (None, "pass"), ("count", "incomplete"), ("identity", "invalid_evidence"),
])
@pytest.mark.parametrize("single_trial", [False, True])
def test_file_removal_suite_checks_declared_combinations_and_receipts(tmp_path, fault, expected, single_trial):
    def plan(names, **kwargs):
        return {"schema": "xprobe-relocation-factors/1", **kwargs,
                "cases": [{"id": "a", "factors": ["a"]},
                          {"id": "b", "factors": ["b"]},
                          {"id": "a+b", "factors": ["a", "b"]}],
                "all_candidates_selected": True, "selected_count": 3, "candidate_total": 3}

    calls = []
    observed = []

    def probe(root, files, *, observe, delete_files):
        calls.append(delete_files)
        for phase in ("base", "candidate"):
            workspace = root / f"{len(calls)}-{phase}"
            workspace.mkdir()
            names = files if phase == "base" else set(files) - set(delete_files)
            placements = {}
            for name in names:
                path = workspace / name
                path.write_text("print('stable')\n" if name == "tool.py" else "", encoding="utf-8")
                placements[name] = path
            assert observe(workspace, placements) == b"stable\n"
        digest = hashlib.sha256(b"stable\n").hexdigest()
        return {"schema": "xprobe-deletion/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64, "status": "pass", "candidate_attempted": True,
                "error_type": None, "baseline_sha256": digest, "candidate_sha256": digest,
                "deleted_files": [] if fault == "identity" else sorted(delete_files),
                "mutation_plan": {"relative_paths_changed": 0, "contents_changed": 0,
                                  "files_removed": 0 if fault == "count" else len(delete_files)}}

    def run_bytes(argv, **kwargs):
        observed.append(argv)
        return subprocess.run(argv, cwd=kwargs["cwd"], env=kwargs["env"], input=kwargs["stdin"],
                              timeout=kwargs["timeout"], capture_output=True, check=True)

    base = {"entry": "tool.py", "files": {name: name for name in ("tool.py", "a.py", "b.py")}}
    if single_trial:
        result = na.relocation_check(tmp_path, {**base, "delete_files": ["b.py", "a.py"]},
                                     probe=probe, command=tuple, run_bytes=run_bytes,
                                     build_env=lambda env, **_: env)
        assert calls == [["b.py", "a.py"]]
        assert len(observed) == 2
        assert result["status"] == ("insufficient_mutation" if expected == "incomplete" else expected)
        return
    result = na.relocation_suite(tmp_path, {
        **base, "factors": {"a": {"delete_files": ["a.py"]}, "b": {"delete_files": ["b.py"]}}},
        planner=plan, count_candidates=_fixture_cardinality, probe=probe, command=tuple,
        run_bytes=run_bytes, build_env=lambda env, **_: env)
    assert calls == [["a.py"], ["b.py"], ["a.py", "b.py"]]
    assert len(observed) == 6
    assert result["status"] == expected
    assert result["passed"] is (expected == "pass")
    assert result["complete"] is (expected == "pass")


@pytest.mark.parametrize("factor_b", [
    {"python_import_deletions": {"a.py": ["old"]}},
    {"delete_files": ["a.py"]},
    {"python_deletions": {"a.py": []}},
    {"python_import_deletions": {"a.py": ["old", "old"]}},
    {"python_import_deletions": {"unknown.py": ["old"]}},
    {"candidate_cwd": "entry"},
])
def test_statement_removal_suite_rejects_invalid_combinations_before_observation(factor_b):
    def plan(names, **kwargs):
        return {"schema": "xprobe-relocation-factors/1", **kwargs,
                "cases": [{"id": ident, "factors": ident.split("+")}
                          for ident in ("a", "b", "a+b")],
                "all_candidates_selected": True, "selected_count": 3, "candidate_total": 3}

    def forbidden(*args, **kwargs):
        pytest.fail("invalid removal plan reached observer")

    with pytest.raises(ValueError, match="removal"):
        na.relocation_suite(".", {
            "entry": "tool.py", "files": {"tool.py": "tool.py", "a.py": "a.py"},
            "factors": {"a": {"python_import_deletions": {"a.py": ["old"]}},
                        "b": factor_b}},
            planner=plan, count_candidates=_fixture_cardinality,
            probe=forbidden, command=None, run_bytes=None, build_env=None)


@pytest.mark.parametrize("fault", [None, "wrong_baseline", "wrong_candidate",
                                   "false_pass", "wrong_schema", "not_attempted",
                                   "missing_error", "stdout_only", "fake_baseline_failure",
                                   "missing_plan", "unchanged_paths", "boolean_count",
                                   "missing_snapshot", "invalid_snapshot", "boolean_snapshot"])
def test_relocation_receipt_binds_real_framed_observations(tmp_path, fault):
    """Two real child runs; never rerun to authenticate the returned receipt."""
    calls = []

    def run_bytes(argv, **kwargs):
        calls.append(argv)
        return subprocess.run(argv, cwd=kwargs["cwd"], env=kwargs["env"],
                              input=kwargs["stdin"], timeout=kwargs["timeout"],
                              capture_output=True, check=True)

    def probe(root, files, *, observe):
        for directory, name, code in (
            ("base", "tool.py", "import sys; sys.stdout.write('ab'); sys.stderr.write('c')"),
            ("moved", "other.py", "import sys; sys.stdout.write('a'); sys.stderr.write('bc')"),
        ):
            workspace = root / directory
            workspace.mkdir()
            path = workspace / name
            path.write_text(code, encoding="utf-8")
            observe(workspace, {"tool.py": path})
        # Expected bytes are independent of the observer's receipt.
        first = hashlib.sha256((2).to_bytes(8, "big") + b"abc").hexdigest()
        second = hashlib.sha256((1).to_bytes(8, "big") + b"abc").hexdigest()
        report = {"schema": "xprobe-relocation/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64, "status": "output_changed",
                  "candidate_attempted": True, "baseline_sha256": first,
                  "relocated_sha256": second, "error_type": None,
                  "mutation_plan": {"relative_paths_changed": 1, "contents_changed": 0}}
        if fault == "missing_snapshot":
            del report["baseline_snapshot_sha256"]
        elif fault == "invalid_snapshot":
            report["candidate_snapshot_sha256"] = "g" * 64
        elif fault == "boolean_snapshot":
            report["baseline_snapshot_sha256"] = True
        elif fault == "missing_plan":
            del report["mutation_plan"]
        elif fault == "unchanged_paths":
            report["mutation_plan"]["relative_paths_changed"] = 0
        elif fault == "boolean_count":
            report["mutation_plan"]["relative_paths_changed"] = True
        elif fault == "wrong_baseline":
            report["baseline_sha256"] = second
        elif fault == "wrong_candidate":
            report["relocated_sha256"] = first
        elif fault == "false_pass":
            report["status"] = "pass"
        elif fault == "wrong_schema":
            report["schema"] = "xprobe-deletion/1"
        elif fault == "not_attempted":
            report["candidate_attempted"] = False
        elif fault == "missing_error":
            del report["error_type"]
        elif fault == "stdout_only":
            report["baseline_sha256"] = hashlib.sha256(b"ab").hexdigest()
            report["relocated_sha256"] = hashlib.sha256(b"a").hexdigest()
        elif fault == "fake_baseline_failure":
            report.update(status="baseline_failed", candidate_attempted=False,
                          baseline_sha256=None, relocated_sha256=None, error_type="OSError")
        return report

    result = na.relocation_check(tmp_path, {
        "entry": "tool.py", "files": {"tool.py": "other.py"}, "compare_stderr": True,
    }, probe=probe, command=tuple, run_bytes=run_bytes, build_env=lambda env, **_: env)
    expected = ("output_changed" if fault is None else
                "insufficient_mutation" if fault in ("missing_plan", "unchanged_paths", "boolean_count")
                else "invalid_evidence")
    assert result["status"] == expected
    assert len(calls) == 2
    assert len(result["observations"]) == 2
    assert result["observations"][0]["comparison_sha256"] != result["observations"][1]["comparison_sha256"]

@pytest.mark.parametrize("deletion", [False, True])
@pytest.mark.parametrize("drift,compare_stderr,expected", [
    ("none", False, "pass"),
    ("stdout", False, "baseline_changed"),
    ("stderr", False, "pass"),
    ("stderr", True, "baseline_changed"),
])
def test_suite_rejects_drifting_baseline_without_reexecution(
        tmp_path, deletion, drift, compare_stderr, expected):
    """Real children with per-trial matched output but a drifting reference."""
    cases = ("a", "b", "a+b")

    def plan(names, **kwargs):
        return {"schema": "xprobe-relocation-factors/1", **kwargs,
                "cases": [{"id": ident, "factors": ident.split("+")} for ident in cases],
                "all_candidates_selected": True, "selected_count": 3, "candidate_total": 3}

    trials, calls = [], []

    def probe(root, files, *, observe, **options):
        # Simulate a changing input/source snapshot in an otherwise valid
        # provider receipt. Do not alter the original repository.
        index = len(trials)
        trials.append(index)
        stdout = b"other" if drift == "stdout" and index else b"stable"
        stderr = b"other" if drift == "stderr" and index else b"stable"
        for phase in ("base", "candidate"):
            workspace = root / f"{index}-{phase}"
            workspace.mkdir()
            path = workspace / "tool.py"
            path.write_text(
                f"import sys; sys.stdout.buffer.write({stdout!r}); "
                f"sys.stderr.buffer.write({stderr!r})", encoding="utf-8")
            observe(workspace, {"tool.py": path})
        compared = len(stdout).to_bytes(8, "big") + stdout + stderr if compare_stderr else stdout
        digest = hashlib.sha256(compared).hexdigest()
        removed = options.get("delete_files", [])
        return {"schema": "xprobe-deletion/1" if deletion else "xprobe-relocation/1",
                "baseline_snapshot_sha256": "a" * 64, "candidate_snapshot_sha256": "b" * 64,
                "status": "pass", "candidate_attempted": True, "error_type": None,
                "baseline_sha256": digest,
                "candidate_sha256" if deletion else "relocated_sha256": digest,
                "deleted_files": sorted(removed),
                "mutation_plan": {"relative_paths_changed": sum(a != b for a, b in files.items()),
                                  "contents_changed": 0, "files_removed": len(removed)}}

    def run_bytes(argv, **kwargs):
        calls.append(argv)
        return subprocess.run(argv, cwd=kwargs["cwd"], env=kwargs["env"],
                              input=kwargs["stdin"], timeout=kwargs["timeout"],
                              capture_output=True, check=True)

    files = {name: name for name in ("tool.py", "a.txt", "b.txt")}
    factors = {name: ({"delete_files": [name + ".txt"]} if deletion else
                      {"files": {name + ".txt": name + "-moved.txt"}})
               for name in ("a", "b")}
    result = na.relocation_suite(tmp_path, {
        "entry": "tool.py", "files": files, "factors": factors, "compare_stderr": compare_stderr},
        planner=plan, count_candidates=_fixture_cardinality, probe=probe, command=tuple,
        run_bytes=run_bytes, build_env=lambda env, **_: env)
    assert result["status"] == expected
    assert result["passed"] is (expected == "pass")
    assert result["complete"] is (expected == "pass")
    assert all(row["status"] == "pass" for row in result["results"])
    if expected == "baseline_changed":
        assert trials == [0, 1] and len(calls) == 4
        assert result["evidence_inventory"]["missing"] == ["a+b"]
        drift_receipt = result["baseline_drift"]
        assert drift_receipt["reference"]["id"] == "a"
        assert drift_receipt["different"]["id"] == "b"
        assert drift_receipt["reference"]["sha256"] != drift_receipt["different"]["sha256"]
        for key, row in zip(("reference", "different"), result["results"]):
            assert drift_receipt[key]["sha256"] == row["report"]["observations"][0]["comparison_sha256"]
    else:
        assert trials == [0, 1, 2] and len(calls) == 6
        assert result["baseline_drift"] is None
        assert result["evidence_inventory"]["missing"] == []
