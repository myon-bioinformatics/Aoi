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
    child, parent = tmp_path / "child", tmp_path / "parent"
    for root in (child, parent):
        root.mkdir()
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


def prepare(parent, child, *, identify=lambda name, **kw: (7, name)):
    report = {"schema": sync.SCHEMA, "status": "failed", "children": []}
    sync.prepare(parent, sync.registry(parent), report, identify=identify,
                 url_template=child.as_uri())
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


def test_wrong_repository_and_dirty_checkout_block(repositories):
    parent, child, _ = repositories
    head = git(parent, "rev-parse", "HEAD")
    with pytest.raises(ValueError, match="identity mismatch"):
        prepare(parent, child, identify=lambda name, **kw: (9, name))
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



@pytest.mark.parametrize("case", ["ok", "wrong_commit", "wrong_tree", "wrong_source", "wrong_previous"])
def test_reviewed_holdout_transition_changes_only_current_source_record(repositories, case):
    parent, _, _ = repositories
    source = "pythdragoras/pythdragoras.py"
    (parent / source).parent.mkdir()
    old = commit(parent, source, "old reviewed source")
    tip = commit(parent, source, "new reviewed source")
    tree = git(parent, "rev-parse", "HEAD:pythdragoras")
    digest = lambda value: hashlib.sha256(value.encode()).hexdigest()
    pending = {"repository": "myon-bioinformatics/PythDRagoras",
               "commit_sha": tip, "tree_sha": tree,
               "previous_sha256": digest("old reviewed source"),
               "current_sha256": digest("new reviewed source"), "reason": "Reviewed fixture."}
    manifest = {"schema": "littlebit-holdout-provenance/1",
                "source_reference": "frozen source commit",
                "source_sha256": {source: digest("historical source")},
                "inputs_sha256": {"input": "frozen input"},
                "artifacts_sha256": {"artifact": "frozen artifact"},
                "source_divergence": [{"path": source,
                    "evidence_sha256": digest("historical source"),
                    "current_sha256": pending["previous_sha256"],
                    "artifacts_regenerated": False, "inputs_regenerated": False,
                    "reason": "Prior review."}],
                "source_relocation_note": "Prior tree.",
                "pending_source_transition": pending}
    report = {"schema": sync.SCHEMA, "status": "ready", "source_sha": old,
              "children": [{"repository": pending["repository"], "prefix": "pythdragoras",
                            "status": "merged", "commit_sha": tip, "tree_sha": tree}]}
    if case == "wrong_commit":
        report["children"][0]["commit_sha"] = "a" * 40
    elif case == "wrong_tree":
        report["children"][0]["tree_sha"] = "a" * 40
    elif case == "wrong_source":
        (parent / source).write_text("unreviewed mutation", encoding="utf-8")
    elif case == "wrong_previous":
        report["source_sha"] = tip
    path = parent / sync.HOLDOUT_PROVENANCE
    path.parent.mkdir(parents=True)
    raw = json.dumps(manifest)
    path.write_text(raw, encoding="utf-8")
    if case != "ok":
        with pytest.raises(ValueError, match="holdout transition"):
            sync.promote_reviewed_holdout_transition(parent, report)
        assert path.read_text(encoding="utf-8") == raw
        return
    assert sync.promote_reviewed_holdout_transition(parent, report)
    updated = json.loads(path.read_text(encoding="utf-8"))
    assert "pending_source_transition" not in updated
    assert updated["source_divergence"][0]["current_sha256"] == pending["current_sha256"]
    assert updated["source_divergence"][0]["reason"] == "Prior review. Reviewed fixture."
    for key in ("source_reference", "source_sha256", "inputs_sha256", "artifacts_sha256"):
        assert updated[key] == manifest[key]
    assert not sync.promote_reviewed_holdout_transition(parent, report)
    assert json.loads(path.read_text(encoding="utf-8")) == updated


def test_schedule_uses_one_existing_follow_main_and_handoff():
    workflow = (ROOT / ".github/workflows/shared-tools-lock.yml").read_text()
    assert workflow.count("reusable-follow-main.yml@main") == 1
    assert "before: python -S scripts/sync_child_heads.py" in workflow
    assert 'check: python -S scripts/ci_checks.py follow-main-check' in workflow
    helper = (ROOT / "scripts/ci_checks.py").read_text()
    assert '"--verify", str(temp / "follow-main-before.json")' in helper
    assert '"--junitxml=" + str(temp / "follow-main-junit.xml")' in helper
    assert "needs: [follow-main]" in workflow
    assert "producer-failed:" in workflow
    assert "workflow_dispatch:" not in workflow
    assert 'cron: "17 4 * * *"' in workflow
    assert 'cron: "17 0-3,5-23 * * *"' in workflow
    assert "scripts/sync_child_heads.py --preview" in workflow
    assert "subtree-preview-${{ github.run_attempt }}" in workflow
