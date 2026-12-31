"""Local, offline regression for scheduled non-squash subtree preparation."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_child_heads as sync
from check_child_heads import _git

NAME = "myon-bioinformatics/fixture"


def git(root, *args):
    return _git(*args, cwd=root).strip()


def commit(root, path, text):
    (root / path).write_text(text, encoding="utf-8")
    git(root, "add", "--", path)
    git(root, "commit", "-qm", path)
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def repositories(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    child, parent = tmp_path / NAME, tmp_path / "parent"
    for root in (child, parent):
        root.mkdir(parents=True)
        git(root, "init", "-q", "--initial-branch=main")
        git(root, "config", "user.name", "Test")
        git(root, "config", "user.email", "test@example.invalid")
    initial = commit(child, "child.txt", "old")
    commit(parent, "root.txt", "root")
    heads = {"schema": "child-heads/1", "ref": "main", "heads": {
        NAME: {"repository_id": 7, "optional": {"subtree_prefix": "sub"}}}}
    commit(parent, "child-heads.json", json.dumps(heads))
    git(parent, "subtree", "add", "--prefix=sub", child.as_uri(), "refs/heads/main")
    assert git(parent, "rev-parse", "HEAD^2") == initial
    tip = commit(child, "child.txt", "new")
    return parent, child, tip


def no_parent(*args, **kwargs):
    pytest.fail("parent selection must not run without an exact missing push observation")


def prepare(parent, child, *, identify=None, provider_ci=None):
    if identify is None:
        def identify(name, expected_id):
            assert (name, expected_id) == (NAME, 7)
            return git(child, "rev-parse", "refs/heads/main")
    report = {"schema": sync.SCHEMA, "status": "failed", "children": []}
    sync.prepare(parent, sync.registry(parent), report, identify=identify,
                 url_template=child.as_uri(), provider_ci=provider_ci)
    return report


def test_merge_and_vendor_candidate_are_exact_and_second_parent_survives(repositories):
    parent, child, tip = repositories
    before = git(parent, "rev-parse", "HEAD")
    report = prepare(parent, child)
    assert report["status"] == "ready"
    assert report["children"][0]["status"] == "merged"
    assert git(parent, "show", "-s", "--format=%P", "HEAD").split() == [before, tip]
    assert git(parent, "rev-parse", "HEAD:sub") == git(child, "rev-parse", "HEAD^{tree}")
    commit(parent, "vendor.txt", "ordinary vendor sync")
    sync.verify(parent, sync.registry(parent), report)
    after = git(parent, "rev-parse", "HEAD")
    again = prepare(parent, child)
    assert again["children"][0]["status"] == "unchanged"
    assert git(parent, "rev-parse", "HEAD") == after
    commit(parent, "sub/child.txt", "unexpected mutation")
    with pytest.raises(ValueError, match="lost child tree"):
        sync.verify(parent, sync.registry(parent), report)


@pytest.mark.parametrize("state", ["unknown", "failed"])
def test_provider_ci_holds_exact_subtree_until_verified(repositories, state):
    parent, child, tip = repositories
    before = git(parent, "rev-parse", "HEAD")
    original = git(parent, "rev-parse", "HEAD:sub")
    calls = []

    # Stub only the shared verifier's contract; no network or new job policy.
    def proof(name, sha):
        calls.append((name, sha))
        return {"repository": name, "head_sha": sha, "event": "push", "state": state}

    def admit(receipt, name, sha):
        return receipt == {"repository": name, "head_sha": sha, "event": "push", "state": "success"}

    held = prepare(parent, child, provider_ci=(proof, admit, no_parent))
    row = held["children"][0]
    assert row["status"] == "held" and row["requested_head_sha"] == tip
    assert row["upstream_ci"]["state"] == state
    assert git(parent, "rev-parse", "HEAD") == before
    assert git(parent, "rev-parse", "HEAD:sub") == original
    sync.verify(parent, sync.registry(parent), held, admit=admit)
    assert calls == [(NAME, tip)]
    forged = copy.deepcopy(held)
    forged["children"][0]["upstream_ci"]["head_sha"] = "0" * 40
    with pytest.raises(ValueError, match="invalid held provider CI"):
        sync.verify(parent, sync.registry(parent), forged, admit=admit)

    state = "success"
    merged = prepare(parent, child, provider_ci=(proof, admit, no_parent))
    assert merged["children"][0]["status"] == "merged"
    assert git(parent, "show", "-s", "--format=%P", "HEAD").split() == [before, tip]
    sync.verify(parent, sync.registry(parent), merged, admit=admit)
    forged = copy.deepcopy(merged)
    forged["children"][0].pop("upstream_ci")
    with pytest.raises(ValueError, match="unverified merged provider CI"):
        sync.verify(parent, sync.registry(parent), forged, admit=admit)
    preview = copy.deepcopy(merged)
    preview["provider_ci_policy"] = "preview"
    with pytest.raises(ValueError, match="wrong provider CI policy"):
        sync.verify(parent, sync.registry(parent), preview, admit=admit)

    again = prepare(parent, child, provider_ci=(proof, admit, no_parent))
    assert again["children"][0]["status"] == "unchanged"
    sync.verify(parent, sync.registry(parent), again, admit=admit)
    assert calls == [(NAME, tip), (NAME, tip)]


def test_missing_push_adopts_only_verified_direct_parent(repositories):
    parent, child, selected = repositories
    before = git(parent, "rev-parse", "HEAD")
    baseline = git(parent, "rev-parse", "HEAD^2")
    requested = commit(child, "child.txt", "untested generated update")
    calls = []

    def observe(name, sha):
        calls.append((name, sha))
        row = {"repository": name, "head_sha": sha, "event": "push"}
        if sha == requested:
            return dict(row, state="unknown", reason="provider_run_missing")
        assert sha == selected
        return dict(row, state="success")

    def admit(receipt, name, sha):
        return receipt == {"repository": name, "head_sha": sha, "event": "push", "state": "success"}

    def select_parent(name, sha, locked, *, verify):
        assert (name, sha, locked) == (NAME, requested, [baseline])
        return {"repository": name, "requested_head_sha": sha, "parent_sha": selected,
                "state": "success", "reason": "verified_direct_parent",
                "verification": verify(name, selected)}

    report = prepare(parent, child, provider_ci=(observe, admit, select_parent))
    row = report["children"][0]
    assert row["status"] == "merged" and row["commit_sha"] == selected
    assert row["requested_ci"]["head_sha"] == requested
    assert calls == [(NAME, requested), (NAME, selected)]
    assert git(parent, "show", "-s", "--format=%P", "HEAD").split() == [before, selected]
    assert git(parent, "rev-parse", "HEAD:sub") == git(child, "rev-parse", selected + "^{tree}")
    sync.verify(parent, sync.registry(parent), report, admit=admit)
    for field, key, value in (
        ("requested_ci", "reason", "provider_run_ambiguous"),
        ("parent_selection", "parent_sha", baseline),
        ("parent_selection", "requested_head_sha", selected),
    ):
        forged = copy.deepcopy(report)
        forged["children"][0][field][key] = value
        with pytest.raises(ValueError, match="invalid verified parent evidence"):
            sync.verify(parent, sync.registry(parent), forged, admit=admit)

    # Once the parent is already incorporated, the shared gate holds rather
    # than advancing to an unverified child or synthesizing merge history.
    def already_locked(name, sha, locked, *, verify):
        assert locked == [selected]
        return {"state": "unknown", "reason": "parent_already_locked"}

    head = git(parent, "rev-parse", "HEAD")
    def unadmitted(name, sha, locked, *, verify):
        assert locked == [selected]
        return {"state": "success", "reason": "verified_direct_parent",
                "parent_sha": selected, "verification": {"state": "success"}}

    for selection, reason in ((already_locked, "parent_already_locked"),
                              (unadmitted, "parent_ci_not_admitted")):
        held = prepare(parent, child, provider_ci=(observe, admit, selection))
        row = held["children"][0]
        assert row["status"] == "held" and row["parent_hold_reason"] == reason
        assert row["upstream_ci"]["head_sha"] == requested
        assert "parent_selection" not in row and "requested_ci" not in row
        assert git(parent, "rev-parse", "HEAD") == head
        sync.verify(parent, sync.registry(parent), held, admit=admit)


def test_held_child_does_not_prevent_another_verified_child(repositories):
    parent, child, tip = repositories
    second_name = NAME + "2"
    other = child.with_name(child.name + "2")
    other.mkdir()
    git(other, "init", "-q", "--initial-branch=main")
    git(other, "config", "user.name", "Test")
    git(other, "config", "user.email", "test@example.invalid")
    commit(other, "child.txt", "independent second child")
    git(parent, "subtree", "add", "--prefix=other", other.as_uri(), "refs/heads/main")
    heads = sync.registry(parent)
    heads["heads"][second_name] = {"repository_id": 8, "optional": {"subtree_prefix": "other"}}
    before = commit(parent, "child-heads.json", json.dumps(heads))
    next_tip = commit(other, "child.txt", "verified second child")
    original = git(parent, "rev-parse", "HEAD:sub")
    report = {"schema": sync.SCHEMA, "status": "failed", "children": []}

    def observe(name, sha):
        return {"repository": name, "head_sha": sha, "event": "push",
                "state": "success" if name == second_name else "unknown"}

    def admit(receipt, name, sha):
        return receipt == {"repository": name, "head_sha": sha, "event": "push", "state": "success"}

    def identify(name, expected_id):
        assert expected_id == (7 if name == NAME else 8)
        return git(child if name == NAME else other, "rev-parse", "refs/heads/main")

    sync.prepare(parent, sync.registry(parent), report,
                 identify=identify,
                 url_template=child.parent.parent.as_uri() + "/{repository}",
                 provider_ci=(observe, admit, no_parent))
    assert [row["status"] for row in report["children"]] == ["held", "merged"]
    assert report["children"][0]["requested_head_sha"] == tip
    assert git(parent, "rev-parse", "HEAD:sub") == original
    assert git(parent, "show", "-s", "--format=%P", "HEAD").split() == [before, next_tip]
    sync.verify(parent, sync.registry(parent), report, admit=admit)


def test_provider_gate_uses_only_staged_parent_tools(tmp_path, monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    calls = []
    observe, admit, select_parent = object(), object(), object()

    def load(name, source):
        calls.append((name, source))
        return SimpleNamespace(verify_provider_adoption=observe, _provider_ci_admits=admit,
                               verify_provider_parent=select_parent)

    monkeypatch.setattr(sync, "load_cli_args", lambda: SimpleNamespace(load_vendored=load))
    assert sync.provider_gate() == (observe, admit, select_parent)
    tools = tmp_path / "follow-main-tools" / "tools"
    assert calls == [
        ("repo_cli", tools / "repo_cli.py"),
        ("aoi_parent_ci_status", tools / "ci_status.py"),
        ("vendor_sync", tools / "vendor_sync.py"),
    ]


def test_scheduled_provider_proof_is_bound_to_git_objects(repositories):
    parent, child, tip = repositories
    tree = git(child, "rev-parse", "HEAD^{tree}")
    source = git(child, "rev-parse", "HEAD^")
    proof = dict(repository=NAME, head_sha=tip, event="schedule", state="success",
                 repository_id=7, tree_sha=tree, source_sha=source)

    def admit(receipt, repository, sha):
        return receipt["repository"] == repository and receipt["head_sha"] == sha

    report = prepare(parent, child, provider_ci=(lambda *_: proof.copy(), admit, no_parent))
    sync.verify(parent, sync.registry(parent), report, admit=admit)
    for key, value in (("source_sha", "a"*40), ("tree_sha", "b"*40), ("repository_id", 8)):
        bad = copy.deepcopy(report)
        bad["children"][0]["upstream_ci"][key] = value
        with pytest.raises(ValueError, match="scheduled provider publication identity mismatch"):
            sync.verify(parent, sync.registry(parent), bad, admit=admit)


def test_exact_snapshot_conflict_finishes_native_merge(repositories):
    parent, child, baseline = repositories
    snapshot = commit(parent, "sub/child.txt", "new")
    tip = commit(child, "child.txt", "newer")
    report = prepare(parent, child)
    row = report["children"][0]
    assert row["status"] == "merged"
    assert row["baseline_commit_sha"] == baseline
    assert row["conflicting_paths"] == ["sub/child.txt"]
    assert row["conflict_resolution"] == "exact_historical_snapshot"
    assert git(parent, "show", "-s", "--format=%P", "HEAD").split() == [snapshot, tip]
    assert git(parent, "rev-parse", "HEAD:sub") == git(child, "rev-parse", "HEAD^{tree}")
    sync.verify(parent, sync.registry(parent), report)


def test_snapshot_resolution_rejects_outside_prefix(repositories):
    parent, child, baseline = repositories
    snapshot = commit(parent, "sub/child.txt", "new")
    tip = commit(child, "child.txt", "newer")
    git(parent, "fetch", child.as_uri(), "refs/heads/main")
    try:
        sync.merge_git(parent, "subtree", "merge", "--prefix=sub", "-m", "sync", tip)
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected native merge conflict")
    (parent / "outside.txt").write_text("preserve", encoding="utf-8")
    row = {"tree_sha": git(child, "rev-parse", "HEAD^{tree}")}
    assert not sync.resolve_snapshot_conflict(parent, snapshot, tip, "sub", baseline, row)
    assert git(parent, "rev-parse", "HEAD") == snapshot
    assert git(parent, "rev-parse", "MERGE_HEAD") == tip
    assert (parent / "outside.txt").read_text() == "preserve"


def test_divergence_is_not_overwritten(repositories):
    parent, child, _ = repositories
    head = commit(parent, "sub/child.txt", "Aoi-only change")
    with pytest.raises(ValueError, match="unreconciled"):
        prepare(parent, child)
    assert git(parent, "rev-parse", "HEAD") == head
    assert (parent / "sub/child.txt").read_text() == "Aoi-only change"


def test_changed_repository_main_and_dirty_checkout_block(repositories):
    parent, child, _ = repositories
    head = git(parent, "rev-parse", "HEAD")
    with pytest.raises(ValueError, match="main changed between identity and fetch"):
        prepare(parent, child, identify=lambda name, expected_id: "0" * 40)
    assert git(parent, "rev-parse", "HEAD") == head
    (parent / "untracked").write_text("x")
    with pytest.raises(ValueError, match="clean checkout"):
        prepare(parent, child)


def test_incomplete_or_forged_evidence_blocks(repositories):
    parent, child, _ = repositories
    report = prepare(parent, child)
    missing = copy.deepcopy(report)
    missing["children"] = []
    with pytest.raises(ValueError, match="incomplete"):
        sync.verify(parent, sync.registry(parent), missing)
    for field, value, message in (
        ("tree_sha", "a" * 40, "lost child tree"),
        ("merge_sha", report["source_sha"], "invalid recorded non-squash merge"),
        ("previous_tree_sha", "a" * 40, "previous subtree tree mismatch"),
        ("baseline_commit_sha", "a" * 40, "invalid historical subtree baseline"),
    ):
        forged = copy.deepcopy(report)
        forged["children"][0][field] = value
        with pytest.raises(ValueError, match=message):
            sync.verify(parent, sync.registry(parent), forged)


def test_preview_is_scoped_to_synchronization_changes(repositories, monkeypatch):
    parent, _, _ = repositories
    assert not sync.preview_requested(parent)
    (parent / "scripts").mkdir()
    commit(parent, "scripts/sync_child_heads.py", "# sync change")
    assert sync.preview_requested(parent)
    observed = []
    monkeypatch.setattr(sync, "prepare", lambda root, heads, report: observed.append("prepare"))
    monkeypatch.setattr(sync, "verify", lambda root, heads, report: observed.append("verify"))
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    sync.prepare_preview(parent, sync.registry(parent), {})
    assert observed == ["prepare", "verify"]
    commit(parent, "root.txt", "unrelated change")
    report = {}
    sync.prepare_preview(parent, sync.registry(parent), report)
    assert report == {"status": "not_requested"}
    assert observed == ["prepare", "verify"]



@pytest.mark.parametrize("change", ["none", "commit", "staged", "unstaged", "untracked", "invalid-source", "missing-source", "git-error"])
def test_follow_main_regenerates_only_a_candidate(repositories, tmp_path, monkeypatch, change):
    import ci_checks

    parent, _, _ = repositories
    temp = tmp_path / "runner"
    temp.mkdir()
    source = temp / "follow-main-source.txt"
    source.write_text(git(parent, "rev-parse", "HEAD") + "\n", encoding="utf-8")
    monkeypatch.setenv("RUNNER_TEMP", str(temp))
    monkeypatch.setattr(ci_checks, "ROOT", parent)
    observed = []
    monkeypatch.setattr(ci_checks, "checked", observed.append)
    if change == "commit":
        commit(parent, "root.txt", "changed")
    elif change in {"staged", "unstaged"}:
        (parent / "root.txt").write_text("changed", encoding="utf-8")
        if change == "staged":
            git(parent, "add", "--", "root.txt")
    elif change == "untracked":
        (parent / "new.txt").write_text("new", encoding="utf-8")
    elif change == "invalid-source":
        source.write_text("unknown", encoding="utf-8")
        with pytest.raises(ValueError, match="invalid follow-main source SHA"):
            ci_checks.follow_main_after()
        assert observed == []
        return
    elif change == "missing-source":
        source.unlink()
        with pytest.raises(FileNotFoundError):
            ci_checks.follow_main_after()
        assert observed == []
        return
    elif change == "git-error":
        (parent / ".git" / "index").write_bytes(b"invalid index")
        with pytest.raises(ci_checks.repo_checks.github_identity().GitInspectionError):
            ci_checks.follow_main_after()
        assert observed == []
        return
    ci_checks.follow_main_after()
    expected = [
        [sys.executable, "-S", "scripts/stdlib_min.py", "survey", "--json", "docs/evidence/third-party-survey.json"],
        ["uv", "run", "--locked", "python", "scripts/stdlib_min.py", "trace-surface", "collect",
         "--out", "docs/evidence/trace-surfaces.json"],
    ]
    assert observed == ([] if change == "none" else expected)


def test_schedule_uses_one_existing_follow_main_and_handoff():
    workflow = (ROOT / ".github/workflows/shared-tools-lock.yml").read_text()
    assert workflow.count("reusable-follow-main.yml@main") == 1
    assert "before: python -S scripts/sync_child_heads.py" in workflow
    assert 'check: python -S scripts/ci_checks.py follow-main-check' in workflow
    helper = (ROOT / "scripts/ci_checks.py").read_text()
    assert '"--verify", str(temp / "follow-main-before.json")' in helper
    assert '"scripts/research_inputs.py", "provenance"' in helper
    assert "needs: [follow-main]" in workflow
    assert "producer-failed:" in workflow
    assert "workflow_dispatch:" not in workflow
    assert 'cron: "17 4 * * *"' in workflow
    assert 'cron: "17 0-3,5-23 * * *"' in workflow
    assert "scripts/sync_child_heads.py --preview" in workflow
    assert "subtree-preview-${{ github.run_attempt }}" in workflow


def test_c004_sync_uses_verified_matrix_sources_and_separate_attempts(repositories, monkeypatch, tmp_path):
    import ci_checks
    import check_child_heads

    parent, child, tip = repositories
    monkeypatch.setattr(ci_checks, "ROOT", parent)
    monkeypatch.setattr(check_child_heads, "URL_TEMPLATE", child.as_uri())
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    lane = workflow.split("  vacuum-real-integration:", 1)[1].split("  lab-integration:", 1)[0]
    assert "run: python3 -S scripts/ci_checks.py c004-refs" in lane
    assert set(ci_checks.C004_SOURCES) == {"SSIS", "FFSS", "ONTO", "TALK"}
    for key, (name, revision) in ci_checks.C004_SOURCES.items():
        assert ci_checks.SHA.fullmatch(revision)
        assert (f"repository: myon-bioinformatics/{name}\n"
                f"          ref: ${{{{ steps.sources.outputs.{key} }}}}") in lane
        env_key = "AOI_SSIS_ROOT" if key == "SSIS" else f"AOI_C004_{key}_ROOT"
        assert f"{env_key}: ${{{{ github.workspace }}}}/.integration/{name}" in lane
    monkeypatch.setattr(ci_checks, "C004_SOURCES", {"SSIS": ("fixture", tip)})
    first = ci_checks.c004_environment(tmp_path)
    assert first["AOI_C004_REAL_INTEGRATION"] == "1"
    assert git(first["AOI_SSIS_ROOT"], "rev-parse", "HEAD") == tip
    path = Path(first["AOI_C004_EVIDENCE_ROOT"])
    assert path.parent == tmp_path / "follow-main-attempts"
    assert git(parent, "rev-parse", "HEAD") in path.name
    assert ci_checks.c004_environment(tmp_path)["AOI_C004_EVIDENCE_ROOT"] != str(path)
    staged = Path(first["AOI_SSIS_ROOT"])
    (staged / "child.txt").write_text("modified")
    with pytest.raises(ValueError, match="dirty C004"):
        ci_checks.c004_environment(tmp_path)
    git(staged, "checkout", "--", "child.txt")
    git(staged, "config", "user.name", "Test")
    git(staged, "config", "user.email", "test@example.invalid")
    commit(staged, "child.txt", "unexpected")
    with pytest.raises(ValueError, match="resolved SHA"):
        ci_checks.c004_environment(tmp_path)


def test_full_sync_enables_real_cases_in_the_reporting_process(tmp_path, monkeypatch):
    import ci_checks

    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setattr(ci_checks, "checked", lambda argv: None)
    monkeypatch.setattr(ci_checks, "c004_environment", lambda temp: {
        "AOI_C004_REAL_INTEGRATION": "1", "AOI_C004_EVIDENCE_ROOT": str(temp)})
    with monkeypatch.context() as patch:
        def inspect(argv, *, env, **kwargs):
            assert env["AOI_C004_REAL_INTEGRATION"] == "1"
            assert env["AOI_C004_EVIDENCE_ROOT"] == str(tmp_path)
            assert "--junitxml=" + str(tmp_path / "follow-main-junit.xml") in argv
            assert all("vacuum" not in arg for arg in argv)
            return ci_checks.subprocess.CompletedProcess(argv, 7)
        patch.setattr(ci_checks.subprocess, "run", inspect)
        assert ci_checks.follow_main_check() == 7

    from scripts import c004_evidence
    from unittest.mock import patch
    with (patch.object(ci_checks.subprocess, "run", return_value=ci_checks.subprocess.CompletedProcess([], 0)),
          patch.object(c004_evidence, "verify", side_effect=ValueError("missing receipts")) as gate,
          pytest.raises(ValueError, match="missing receipts")):
        ci_checks.follow_main_check()
    assert gate.call_args.args[0] == tmp_path / "follow-main-junit.xml"
