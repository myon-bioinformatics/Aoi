"""Prepare registered Aoi subtrees for the existing scheduled follow-main gate.

Only local, non-squash Git merges are made; this adapter never pushes.
The common gate owns vendor synchronization, final checks and publication.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from check_child_heads import URL_TEMPLATE, _git, _git_bytes, _reject_legacy_vendor_consumers, validate_heads
from repo_checks import load_cli_args, resolve_main


SCHEMA = "aoi-subtree-sync/1"
PREVIEW_PATHS = (
    ".github/workflows/shared-tools-lock.yml", "child-heads.json",
    "scripts/sync_child_heads.py", "scripts/check_child_heads.py",
    "scripts/repo_checks.py", "tests/test_sync_child_heads.py",
)


def preview_requested(root: Path) -> bool:
    """Inspect the PR merge's exact first-parent diff without fetching child trees."""
    return bool(_git("diff", "--name-only", "-z", "HEAD^1", "HEAD", "--",
                     *PREVIEW_PATHS, cwd=root))


def prepare_preview(root: Path, heads: dict, report: dict) -> None:
    """The existing read-only audit can exercise the real local sync on a PR."""
    if not preview_requested(root):
        report["status"] = "not_requested"
        return
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write("attempted=true\n")
    source = _git("rev-parse", "HEAD", cwd=root).strip()
    if _git("rev-parse", "--is-shallow-repository", cwd=root).strip() == "true":
        _git("fetch", "-q", "--unshallow", "--no-tags", "--no-recurse-submodules",
             "origin", source, cwd=root, timeout=600)
    if _git("rev-parse", "HEAD", cwd=root).strip() != source:
        raise ValueError("preview checkout identity changed")
    prepare(root, heads, report)
    verify(root, heads, report)


def registry(root: Path) -> dict:
    _reject_legacy_vendor_consumers(root)
    heads = validate_heads(json.loads((root / "child-heads.json").read_text(encoding="utf-8")))
    if heads["ref"] != "main":
        raise ValueError("automatic subtree sync requires main")
    prefixes = set()
    for name, entry in heads["heads"].items():
        prefix = entry["optional"]["subtree_prefix"]
        # Aoi's registered children are distinct top-level directories.
        if (not name.startswith("myon-bioinformatics/")
                or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", prefix)
                or prefix in prefixes or (root / prefix).is_symlink()):
            raise ValueError("invalid automatic subtree registry")
        prefixes.add(prefix)
    return heads


def matching_commit(root: Path, tip: str, tree: str, original: str) -> str | None:
    if original == tree:
        return tip
    history = _git("log", "--first-parent", "--format=%H %T", tip, cwd=root)
    return next((sha for sha, sha_tree in (line.split() for line in history.splitlines())
                 if sha_tree == original), None)


def merge_git(root: Path, *args: str) -> str:
    return _git("-c", "user.name=github-actions[bot]", "-c",
                "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                *args, cwd=root, timeout=600)


def resolve_snapshot_conflict(root: Path, before: str, tip: str, prefix: str,
                              baseline: str, row: dict) -> bool:
    """Finish an actual non-squash merge only for an exact historical snapshot."""
    try:
        merge_head = _git("rev-parse", "--verify", "MERGE_HEAD", cwd=root).strip()
    except RuntimeError:
        return False
    if merge_head != tip or _git("rev-parse", "HEAD", cwd=root).strip() != before:
        return False
    conflicts = _git("diff", "--name-only", "--diff-filter=U", "-z", cwd=root)
    row["conflicting_paths"] = sorted(path for path in conflicts.split("\0") if path)
    if not row["conflicting_paths"]:
        return False
    # A matching baseline not present in the parent ancestry is a byte-identical
    # snapshot, not an independent Aoi edit. Normal merge conflicts stay blocked.
    if _git("merge-base", before, baseline, cwd=root).strip() == baseline:
        return False
    changed = (
        _git("diff", "--cached", "--no-renames", "--name-only", "-z", before, cwd=root)
        + _git("diff", "--no-renames", "--name-only", "-z", cwd=root)
        + _git("ls-files", "--others", "--exclude-standard", "-z", cwd=root)
    )
    if any(not path.startswith(prefix + "/")
           for path in [*row["conflicting_paths"], *changed.split("\0")] if path):
        return False
    # Git already owns the merge state and MERGE_HEAD. Replace only that proven
    # prefix in the index/worktree and finish the native merge; never synthesize
    # a two-parent commit or rewrite a ref.
    _git("rm", "-rf", "--ignore-unmatch", "--", prefix, cwd=root)
    _git("read-tree", "-u", "--prefix=" + prefix + "/", tip + "^{tree}", cwd=root)
    staged = _git("write-tree", cwd=root).strip()
    if _git("rev-parse", staged + ":" + prefix, cwd=root).strip() != row["tree_sha"]:
        raise ValueError("resolved subtree tree mismatch: " + prefix)
    merge_git(root, "commit", "--no-edit")
    row["conflict_resolution"] = "exact_historical_snapshot"
    return True


def provider_gate():
    """Use the same trusted parent snapshot as the scheduled vendor gate."""
    tools = Path(os.environ["RUNNER_TEMP"]) / "follow-main-tools" / "tools"
    cli = load_cli_args()
    cli.load_vendored("repo_cli", tools / "repo_cli.py")
    status = cli.load_vendored("aoi_parent_ci_status", tools / "ci_status.py")
    vendor = cli.load_vendored("vendor_sync", tools / "vendor_sync.py")
    return status.verify_provider_adoption, vendor._provider_ci_admits, status.verify_provider_parent


def prepare(root: Path, heads: dict, report: dict, *,
            identify=resolve_main, url_template=URL_TEMPLATE, provider_ci=None) -> None:
    """Prepare exact child trees; only the disposable preview omits provider CI."""
    report["provider_ci_policy"] = "required" if provider_ci is not None else "preview"
    if _git("rev-parse", "--is-shallow-repository", cwd=root).strip() != "false":
        raise ValueError("subtree synchronization requires complete Git history")
    if _git("status", "--porcelain=v1", "--untracked-files=all", cwd=root).strip():
        raise ValueError("subtree synchronization requires a clean checkout")
    report["source_sha"] = _git("rev-parse", "HEAD", cwd=root).strip()
    for name, entry in sorted(heads["heads"].items()):
        prefix = entry["optional"]["subtree_prefix"]
        row = {"repository": name, "prefix": prefix, "repository_id": entry["repository_id"],
               "status": "unverified"}
        report["children"].append(row)
        expected_tip = identify(name, entry["repository_id"])
        url = url_template.format(repository=name)
        _git("fetch", "-q", "--no-tags", "--no-recurse-submodules", url, "refs/heads/main",
             cwd=root, timeout=600)
        tip = _git("rev-parse", "FETCH_HEAD^{commit}", cwd=root).strip()
        if tip != expected_tip:
            raise ValueError("repository main changed between identity and fetch: " + name)
        target = _git("rev-parse", tip + "^{tree}", cwd=root).strip()
        row.update(commit_sha=tip, tree_sha=target)
        before = _git("rev-parse", "HEAD", cwd=root).strip()
        original = _git("rev-parse", before + ":" + prefix, cwd=root).strip()
        row["previous_tree_sha"] = original
        baseline = matching_commit(root, tip, target, original)
        if baseline is None:
            raise ValueError("unreconciled Aoi subtree change: " + name)
        row["baseline_commit_sha"] = baseline
        if _git("merge-base", before, tip, cwd=root).strip() == tip:
            if original != target:
                raise ValueError("reachable child commit does not match prefix: " + name)
            row["status"] = "unchanged"
        else:
            if provider_ci is not None:
                observe, admit, select_parent = provider_ci
                proof = observe(name, tip)
                if (isinstance(proof, dict)
                        and (proof.get("repository"), proof.get("head_sha"), proof.get("event"),
                             proof.get("state"), proof.get("reason"))
                        == (name, tip, "push", "unknown", "provider_run_missing")):
                    selection = select_parent(name, tip, [baseline], verify=observe)
                    if selection["state"] == "success" and admit(
                            selection["verification"], name, selection["parent_sha"]):
                        selected = selection["parent_sha"]
                        # The API admits a candidate; the fetched Git history must
                        # independently prove its exact native merge target.
                        if (_git("show", "-s", "--format=%P", tip, cwd=root).split() != [selected]
                                or selected == baseline
                                or _git("merge-base", selected, baseline, cwd=root).strip() != baseline):
                            raise ValueError("invalid verified provider parent: " + name)
                        row["requested_ci"] = proof
                        row["parent_selection"] = {k: v for k, v in selection.items() if k != "verification"}
                        tip = selected
                        target = _git("rev-parse", tip + "^{tree}", cwd=root).strip()
                        row.update(commit_sha=tip, tree_sha=target)
                        proof = selection["verification"]
                    else:
                        row["parent_hold_reason"] = (selection["reason"] if selection["state"] != "success"
                                                     else "parent_ci_not_admitted")
                row["upstream_ci"] = proof
                if not admit(proof, name, tip):
                    # Keep only an exact, already reachable historical tree.
                    # A pending or failed provider does not block unrelated children.
                    retained = baseline
                    if _git("merge-base", before, baseline, cwd=root).strip() != baseline:
                        common = _git("merge-base", before, tip, cwd=root).strip()
                        common_tree = _git("rev-parse", common + "^{tree}", cwd=root).strip()
                        retained = matching_commit(root, common, common_tree, original)
                    if retained is None:
                        raise ValueError("cannot hold an unverified historical subtree: " + name)
                    row.update(status="held", requested_head_sha=tip, requested_tree_sha=target,
                               commit_sha=retained, tree_sha=original, baseline_commit_sha=retained)
                    continue
            try:
                merge_git(root, "subtree", "merge", "--prefix=" + prefix,
                          "-m", "Sync " + prefix + " at " + tip, tip)
            except RuntimeError:
                if not resolve_snapshot_conflict(root, before, tip, prefix, baseline, row):
                    raise
            merged = _git("rev-parse", "HEAD", cwd=root).strip()
            if _git("show", "-s", "--format=%P", merged, cwd=root).split() != [before, tip]:
                raise ValueError("non-squash merge parents not preserved: " + name)
            changed = _git("diff", "--no-renames", "--name-only", "-z", before, merged, cwd=root)
            if any(not path.startswith(prefix + "/") for path in changed.split("\0") if path):
                raise ValueError("subtree merge changed outside prefix: " + name)
            row.update(status="merged", merge_sha=merged)
        if _git("rev-parse", "HEAD:" + prefix, cwd=root).strip() != target:
            raise ValueError("subtree tree mismatch: " + name)
    report["prepared_sha"] = _git("rev-parse", "HEAD", cwd=root).strip()
    report["status"] = "ready"


def verify(root: Path, heads: dict, report: dict, *, admit=None) -> None:
    if report.get("schema") != SCHEMA or report.get("status") != "ready":
        raise ValueError("subtree preparation was not complete")
    if report.get("provider_ci_policy") != ("required" if admit is not None else "preview"):
        raise ValueError("wrong provider CI policy for subtree evidence")
    rows = report["children"]
    if [row["repository"] for row in rows] != sorted(heads["heads"]):
        raise ValueError("incomplete or unordered subtree preparation evidence")
    prepared, previous = report["prepared_sha"], report["source_sha"]
    if not all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (prepared, previous)):
        raise ValueError("invalid prepared or source commit")
    if _git("merge-base", "HEAD", prepared, cwd=root).strip() != prepared:
        raise ValueError("final candidate lost prepared history")
    for row in rows:
        entry = heads["heads"][row["repository"]]
        prefix = entry["optional"]["subtree_prefix"]
        if (row["status"] not in ("merged", "unchanged", "held") or row["prefix"] != prefix
                or row["repository_id"] != entry["repository_id"]):
            raise ValueError("invalid subtree preparation row")
        tip, tree = row["commit_sha"], row["tree_sha"]
        if not all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (tip, tree)):
            raise ValueError("invalid child SHA")
        if (_git("rev-parse", tip + "^{tree}", cwd=root).strip() != tree
                or _git("rev-parse", "HEAD:" + prefix, cwd=root).strip() != tree
                or _git("merge-base", "HEAD", tip, cwd=root).strip() != tip):
            raise ValueError("final candidate lost child tree or history: " + prefix)
        if _git("rev-parse", previous + ":" + prefix, cwd=root).strip() != row["previous_tree_sha"]:
            raise ValueError("previous subtree tree mismatch: " + prefix)
        if matching_commit(root, tip, tree, row["previous_tree_sha"]) != row["baseline_commit_sha"]:
            raise ValueError("invalid historical subtree baseline: " + prefix)
        if "parent_selection" in row or "requested_ci" in row:
            selection, requested_ci = row.get("parent_selection"), row.get("requested_ci")
            requested = selection.get("requested_head_sha") if isinstance(selection, dict) else None
            if (admit is None or row["status"] != "merged"
                    or not isinstance(requested, str) or not re.fullmatch(r"[0-9a-f]{40}", requested)
                    or not isinstance(requested_ci, dict)
                    or (requested_ci.get("repository"), requested_ci.get("head_sha"), requested_ci.get("event"),
                        requested_ci.get("state"), requested_ci.get("reason"))
                    != (row["repository"], requested, "push", "unknown", "provider_run_missing")
                    or (selection.get("repository"), selection.get("parent_sha"), selection.get("state"),
                        selection.get("reason"))
                    != (row["repository"], tip, "success", "verified_direct_parent")
                    or _git("show", "-s", "--format=%P", requested, cwd=root).split() != [tip]
                    or tip == row["baseline_commit_sha"]
                    or _git("merge-base", tip, row["baseline_commit_sha"], cwd=root).strip()
                    != row["baseline_commit_sha"]):
                raise ValueError("invalid verified parent evidence: " + prefix)
        if row.get("conflict_resolution") is not None:
            if (row["status"] != "merged" or row["conflict_resolution"] != "exact_historical_snapshot"
                    or not row.get("conflicting_paths")
                    or any(not path.startswith(prefix + "/") for path in row["conflicting_paths"])
                    or _git("merge-base", previous, row["baseline_commit_sha"], cwd=root).strip()
                    == row["baseline_commit_sha"]):
                raise ValueError("invalid snapshot resolution evidence: " + prefix)
        if row["status"] == "held":
            requested, requested_tree = row["requested_head_sha"], row["requested_tree_sha"]
            proof = row.get("upstream_ci")
            if (admit is None or not all(re.fullmatch(r"[0-9a-f]{40}", value)
                                       for value in (requested, requested_tree))
                    or requested == tip
                    or not isinstance(proof, dict)
                    or (proof.get("repository"), proof.get("head_sha"), proof.get("event"))
                    != (row["repository"], requested, "push")
                    or admit(proof, row["repository"], requested)
                    or _git("rev-parse", requested + "^{tree}", cwd=root).strip() != requested_tree
                    or _git("merge-base", requested, tip, cwd=root).strip() != tip):
                raise ValueError("invalid held provider CI evidence: " + prefix)
        elif row.get("requested_head_sha") is not None or row.get("requested_tree_sha") is not None:
            raise ValueError("unexpected held provider evidence: " + prefix)
        if row["status"] == "merged":
            if admit is not None:
                proof = row.get("upstream_ci")
                if not admit(proof, row["repository"], tip):
                    raise ValueError("unverified merged provider CI: " + prefix)
                if proof.get("event") == "schedule" and (
                        (proof.get("tree_sha"), proof.get("repository_id")) != (tree, row["repository_id"])
                        or _git("show", "-s", "--format=%P", tip, cwd=root).split() != [proof.get("source_sha")]):
                    raise ValueError("scheduled provider publication identity mismatch: " + prefix)
            merged = row["merge_sha"]
            if (not re.fullmatch(r"[0-9a-f]{40}", merged)
                    or _git("show", "-s", "--format=%P", merged, cwd=root).split() != [previous, tip]
                    or _git("rev-parse", merged + ":" + prefix, cwd=root).strip() != tree):
                raise ValueError("invalid recorded non-squash merge: " + prefix)
            previous = merged
        elif (row.get("merge_sha") is not None
              or row["previous_tree_sha"] != tree
              or _git("merge-base", previous, tip, cwd=root).strip() != tip):
            raise ValueError("invalid unchanged or held subtree evidence: " + prefix)
        elif row["status"] == "unchanged" and row.get("upstream_ci") is not None:
            raise ValueError("unchanged subtree should not repeat provider CI: " + prefix)
    if previous != prepared:
        raise ValueError("subtree merge chain does not reach prepared commit")



def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--preview", action="store_true")
    parser.add_argument("--output", type=Path, help="preserve the same preparation or preview JSON")
    args = parser.parse_args(argv)
    if args.verify and args.output:
        parser.error("--output is for preparation or preview")
    root = args.root.resolve()
    report = {"schema": SCHEMA, "status": "failed", "children": []}
    try:
        heads = registry(root)
        if args.preview:
            prepare_preview(root, heads, report)
        else:
            observe, admit, select_parent = provider_gate()
            if args.verify:
                verify(root, heads, json.loads(args.verify.read_text(encoding="utf-8")), admit=admit)
            else:
                prepare(root, heads, report, provider_ci=(observe, admit, select_parent))
                verify(root, heads, report, admit=admit)
        return 0
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError, KeyError, TypeError, ImportError) as error:
        report.update(status="failed", error=str(error))
        print("subtree sync: " + str(error), file=sys.stderr)
        return 1
    finally:
        if not args.verify:
            payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            sys.stdout.write(payload)
            if args.output is not None:
                args.output.write_text(payload, encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
