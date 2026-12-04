"""Declarative CI verification and setup helpers for SakAnalytics."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AOI_REPO = "myon-bioinformatics/Aoi"
PARENT_REPO = "myon-bioinformatics/myon-bioinformatics"


def _run(
    cmd: list[str],
    *,
    env: dict[str, str] | None = None,
    capture: bool = False,
) -> subprocess.CompletedProcess[str]:
    merged = {**os.environ, **(env or {})}
    return subprocess.run(cmd, env=merged, text=True, capture_output=capture, check=True)


def _append_file(env_name: str, text: str) -> None:
    target = os.environ.get(env_name)
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text)


def _github_repo_metadata(repo: str, user_agent: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": user_agent,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}", headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def _resolve_git_sha(repo: str, ref: str) -> tuple[str, str]:
    if not re.fullmatch(r"[0-9a-fA-F]{40}|refs/[A-Za-z0-9._/-]+|[A-Za-z0-9._/-]+", ref):
        raise SystemExit(f"invalid ref for {repo}")
    if re.fullmatch(r"[0-9a-fA-F]{40}", ref):
        return ref.lower(), ref.lower()
    full_ref = ref if ref.startswith("refs/") else f"refs/heads/{ref}"
    out = _run(
        ["git", "ls-remote", f"https://github.com/{repo}", full_ref],
        env={"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
        capture=True,
    ).stdout
    lines = [line for line in out.splitlines() if line.strip()]
    if len(lines) != 1:
        raise SystemExit(f"could not resolve a single ref {full_ref} for {repo}")
    sha = lines[0].split()[0]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise SystemExit(f"resolved ref is not a commit SHA: {sha!r}")
    return sha, full_ref


def cmd_resolve_aoi(*, ref: str, repo_id: int) -> int:
    data = _github_repo_metadata(AOI_REPO, "sakanalytics-ci")
    if data.get("id") != repo_id or data.get("full_name") != AOI_REPO:
        raise SystemExit("Aoi repository identity mismatch")
    sha, shown_ref = _resolve_git_sha(AOI_REPO, ref)
    _append_file("GITHUB_OUTPUT", f"sha={sha}\n")
    _append_file(
        "GITHUB_STEP_SUMMARY",
        f"### Aoi\n- ref: `{shown_ref}`\n- sha: `{sha}`\n- repository_id: {repo_id}\n",
    )
    return 0


def cmd_resolve_parent(*, ref: str, repo_id: int) -> int:
    data = _github_repo_metadata(PARENT_REPO, "sakanalytics-ci")
    if data.get("id") != repo_id or data.get("full_name") != PARENT_REPO:
        raise SystemExit("parent repository identity mismatch")
    sha, shown_ref = _resolve_git_sha(PARENT_REPO, ref)
    _append_file("GITHUB_OUTPUT", f"sha={sha}\n")
    _append_file(
        "GITHUB_STEP_SUMMARY",
        f"### Parent\n- ref: `{shown_ref}`\n- sha: `{sha}`\n- repository_id: {repo_id}\n",
    )
    return 0


def cmd_checkout_parent(*, parent_dir: Path, expected_sha: str) -> int:
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise SystemExit(f"invalid PARENT_SHA: {expected_sha}")
    if parent_dir.exists():
        raise SystemExit(f"unexpected parent checkout: {parent_dir}")
    env = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    _run(["git", "init", "-q", str(parent_dir)], env=env)
    _run(
        ["git", "-C", str(parent_dir), "remote", "add", "origin", f"https://github.com/{PARENT_REPO}.git"],
        env=env,
    )
    _run(["git", "-C", str(parent_dir), "fetch", "--depth", "1", "origin", expected_sha], env=env)
    _run(["git", "-C", str(parent_dir), "checkout", "-q", "FETCH_HEAD"], env=env)
    actual = _run(["git", "-C", str(parent_dir), "rev-parse", "HEAD"], capture=True).stdout.strip()
    if actual != expected_sha:
        raise SystemExit(f"fetched parent SHA mismatch: {actual} != {expected_sha}")
    dispatch = parent_dir / "pilot" / "vendor_dispatch.py"
    if not dispatch.is_file():
        raise SystemExit(f"missing {dispatch}")
    return 0


def cmd_verify_parent_runtime(*, parent_dir: Path, expected_sha: str) -> int:
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise SystemExit(f"invalid PARENT_SHA: {expected_sha}")
    actual = _run(["git", "-C", str(parent_dir), "rev-parse", "HEAD"], capture=True).stdout.strip()
    if actual != expected_sha:
        raise SystemExit(f"fetched parent SHA mismatch: {actual} != {expected_sha}")
    if sys.version_info < (3, 11):
        raise SystemExit(f"python >= 3.11 required, got {sys.version_info}")
    node_ver = _run(["node", "-p", "process.versions.node.split('.')[0]"], capture=True).stdout.strip()
    if not node_ver.isdigit() or int(node_ver) < 26:
        raise SystemExit(f"node >= 26 required, got {node_ver!r}")
    _run(["uv", "--version"])
    return 0


def cmd_follow_main_check() -> int:
    aoi_dir = ROOT / ".test-deps" / "aoi"
    if not aoi_dir.exists():
        aoi_dir.parent.mkdir(parents=True, exist_ok=True)
        _run(
            ["git", "clone", "-q", "--depth", "1", f"https://github.com/{AOI_REPO}", str(aoi_dir)],
            env={"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
        )
    _run(["uv", "run", "--locked", "pytest", "-q"], env={"AOI_ROOT": str(aoi_dir)})
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_aoi = subparsers.add_parser("resolve-aoi", help="Resolve verified Aoi commit SHA.")
    p_aoi.add_argument("--ref", default=os.environ.get("AOI_REF", "refs/heads/main"))
    p_aoi.add_argument("--repo-id", type=int, default=int(os.environ.get("AOI_REPOSITORY_ID", "1402862784")))

    p_parent = subparsers.add_parser("resolve-parent", help="Resolve verified parent commit SHA.")
    p_parent.add_argument("--ref", default=os.environ.get("PARENT_REF", "refs/heads/main"))
    p_parent.add_argument(
        "--repo-id",
        type=int,
        default=int(os.environ.get("PARENT_REPOSITORY_ID", "638801160")),
    )

    p_co = subparsers.add_parser("checkout-parent", help="Fetch and verify parent at PARENT_SHA.")
    p_co.add_argument("--dir", type=Path, required=True)
    p_co.add_argument("--sha", default=os.environ.get("PARENT_SHA", ""))

    p_rt = subparsers.add_parser("verify-parent-runtime", help="Verify runtime tools and parent checkout SHA.")
    p_rt.add_argument("--dir", type=Path, required=True)
    p_rt.add_argument("--sha", default=os.environ.get("PARENT_SHA", ""))

    subparsers.add_parser("follow-main-check", help="Clone Aoi and run pytest for follow-main verification.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "resolve-aoi":
        return cmd_resolve_aoi(ref=args.ref, repo_id=args.repo_id)
    if args.command == "resolve-parent":
        return cmd_resolve_parent(ref=args.ref, repo_id=args.repo_id)
    if args.command == "checkout-parent":
        return cmd_checkout_parent(parent_dir=args.dir, expected_sha=args.sha)
    if args.command == "verify-parent-runtime":
        return cmd_verify_parent_runtime(parent_dir=args.dir, expected_sha=args.sha)
    if args.command == "follow-main-check":
        return cmd_follow_main_check()
    return 1


if __name__ == "__main__":
    sys.exit(main())
