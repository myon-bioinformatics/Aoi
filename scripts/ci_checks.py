"""Declarative CI helper commands for SakAnalytics workflows.

Uses gh_identity for verified external repository refs,
invokes the parent vendor-dispatch verifier, and executes
the follow-main test check with a fresh Aoi checkout.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from runpy import run_path
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SHA_CI_RE = re.compile(r"^[0-9a-fA-F]{40}$")


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))
from sakalib import load_cli_args


def _git_env() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    return env


def _cmd_resolve_repo(args: argparse.Namespace) -> int:
    ghi = run_path(str(ROOT / "vendor/gh_identity.py"))
    ref = args.ref
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._/-]*", ref) or ".." in ref:
        raise SystemExit("expected a branch or full commit SHA")
    try:
        identity = ghi["repo_identity"](args.repo, expected_id=args.repo_id, expected_branch="main")
        if SHA_CI_RE.fullmatch(ref):
            sha = ghi["resolve_ref"](args.repo, ref.lower())["sha"]
            if sha != ref.lower():
                raise SystemExit("resolved commit SHA differs from requested SHA")
        else:
            if ref.startswith("refs/") and not ref.startswith("refs/heads/"):
                raise SystemExit("only branch refs and full commit SHAs are accepted")
            branch = ref.removeprefix("refs/heads/")
            if not branch or any(part in ("", ".", "..") for part in branch.split("/")):
                raise SystemExit("invalid branch")
            if branch == "main":
                sha = identity["head"]
            else:
                resolved = ghi["branch_ref"](args.repo, branch)
                if resolved["exists"] is not True:
                    raise SystemExit(f"branch not found: {branch}")
                sha = resolved["sha"]
    except (ghi["Error"], ValueError) as exc:
        raise SystemExit(f"repository/ref verification failed: {exc}") from exc
    if not isinstance(sha, str) or not SHA_RE.fullmatch(sha):
        raise SystemExit(f"invalid resolved SHA for {args.repo} {ref}")

    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as handle:
            handle.write(f"sha={sha}\n")
    else:
        print(f"sha={sha}")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(
                f"### {args.heading}\n"
                f"- ref: `{ref}`\n"
                f"- sha: `{sha}`\n"
                f"- repository_id: {args.repo_id}\n"
            )
    return 0


def _cmd_verify_vendor_dispatch(args: argparse.Namespace) -> int:
    cli_args = load_cli_args()
    if sys.version_info < (3, 12):
        raise SystemExit(f"Python >= 3.12 required, got {sys.version_info[:3]}")

    node_res = cli_args.run_command(
        cli_args.Command(["node", "-p", "process.versions.node.split('.')[0]"]),
        cwd=ROOT,
        capture=True,
    )
    if node_res.returncode != 0:
        raise SystemExit("node is unavailable")
    node_major = int((node_res.stdout or "0").strip())
    if node_major < 26:
        raise SystemExit(f"node {node_major} is older than 26")

    if shutil.which("uv") is None:
        raise SystemExit("uv is not on PATH")

    parent_dir = (ROOT / args.parent_dir).resolve()
    head_res = cli_args.run_command(
        cli_args.Command(["git", "-C", str(parent_dir), "rev-parse", "HEAD"]),
        cwd=ROOT,
        env=_git_env(),
        capture=True,
    )
    actual_sha = (head_res.stdout or "").strip()
    if head_res.returncode != 0 or actual_sha != args.expected_parent_sha:
        raise SystemExit(f"fetched parent SHA mismatch: {actual_sha!r} != {args.expected_parent_sha!r}")

    dispatch_script = parent_dir / "pilot/vendor_dispatch.py"
    if not dispatch_script.is_file():
        raise SystemExit(f"missing {dispatch_script}")

    dispatch_res = cli_args.run_command(
        cli_args.Command([
            sys.executable, str(dispatch_script),
            "--manifest", str((ROOT / args.manifest).resolve()),
        ]),
        cwd=ROOT,
        capture=False,
    )
    return int(dispatch_res.returncode if dispatch_res.returncode is not None else 1)


def _cmd_follow_main_check(args: argparse.Namespace) -> int:
    cli_args = load_cli_args()
    aoi_dir = (ROOT / args.aoi_dir).resolve()
    if aoi_dir.exists():
        shutil.rmtree(aoi_dir)
    aoi_dir.parent.mkdir(parents=True, exist_ok=True)
    clone_res = cli_args.run_command(
        cli_args.Command(["git", "clone", "-q", "--depth", "1", "https://github.com/myon-bioinformatics/Aoi", str(aoi_dir)]),
        cwd=ROOT,
        env=_git_env(),
        capture=False,
    )
    if clone_res.returncode != 0:
        return int(clone_res.returncode or 1)
    env = dict(os.environ)
    env["AOI_ROOT"] = str(aoi_dir)
    test_res = cli_args.run_command(
        cli_args.Command(["uv", "run", "--locked", "pytest", "-q"]),
        cwd=ROOT,
        env=env,
        capture=False,
    )
    return int(test_res.returncode if test_res.returncode is not None else 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Declarative CI helpers for SakAnalytics")
    sub = parser.add_subparsers(dest="command", required=True)

    p_resolve = sub.add_parser("resolve-repo", help="Verify repository identity and resolve branch or exact commit through gh_identity")
    p_resolve.add_argument("--repo", required=True, help="owner/repo")
    p_resolve.add_argument("--repo-id", required=True, type=int, help="Expected GitHub repository ID")
    p_resolve.add_argument("--ref", default="refs/heads/main", help="Branch ref or 40-char commit SHA")
    p_resolve.add_argument("--heading", required=True, help="Markdown heading for GITHUB_STEP_SUMMARY")
    p_resolve.set_defaults(func=_cmd_resolve_repo)

    p_dispatch = sub.add_parser("verify-vendor-dispatch", help="Verify vendor.lock.json via parent vendor_dispatch.py")
    p_dispatch.add_argument("--parent-dir", default=".parent-dispatch", help="Checked-out parent repository path")
    p_dispatch.add_argument("--manifest", default="vendor.lock.json", help="Vendor manifest path")
    p_dispatch.add_argument("--expected-parent-sha", required=True, help="Expected parent commit SHA")
    p_dispatch.set_defaults(func=_cmd_verify_vendor_dispatch)

    p_follow = sub.add_parser("follow-main-check", help="Clone Aoi shallow and run locked pytest")
    p_follow.add_argument("--aoi-dir", default=".test-deps/aoi", help="Destination path for Aoi clone")
    p_follow.set_defaults(func=_cmd_follow_main_check)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
