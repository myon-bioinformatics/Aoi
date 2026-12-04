"""Declarative CI helper commands for SakAnalytics workflows.

Resolves external repository heads with GitHub repository-ID verification,
runs vendor-dispatch lock verification with summary reporting, and executes
the follow-main test check with a fresh Aoi checkout.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
REF_RE = re.compile(r"^refs/[A-Za-z0-9._/-]+$")


def _load_cli_args():
    name = "sakanalytics_ci_checks_cli_args"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, ROOT / "vendor/cli_args.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _git_env() -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    return env


def _verify_repo_identity(repo: str, expected_id: int) -> None:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "sakanalytics-ci",
    }
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        meta = json.loads(resp.read().decode("utf-8"))
    if meta.get("id") != expected_id or meta.get("full_name") != repo:
        raise SystemExit(f"{repo} repository identity mismatch: got {meta.get('id')} {meta.get('full_name')}")


def _cmd_resolve_repo(args: argparse.Namespace) -> int:
    cli_args = _load_cli_args()
    _verify_repo_identity(args.repo, args.repo_id)

    ref = args.ref
    if SHA_RE.fullmatch(ref):
        sha = ref
    elif REF_RE.fullmatch(ref):
        url = f"https://github.com/{args.repo}"
        res = cli_args.run_command(
            cli_args.Command(["git", "ls-remote", url, ref]),
            cwd=ROOT,
            env=_git_env(),
            capture=True,
            timeout=60,
        )
        if res.returncode != 0:
            if res.stderr:
                sys.stderr.write(res.stderr)
            return int(res.returncode or 1)
        lines = [line for line in (res.stdout or "").splitlines() if line.strip()]
        if len(lines) != 1:
            raise SystemExit(f"Could not resolve a single ref for {args.repo} {ref}")
        parts = lines[0].split("\t")
        if len(parts) != 2 or parts[1] != ref:
            raise SystemExit(f"Resolved ref does not match {ref}")
        sha = parts[0]
        if not SHA_RE.fullmatch(sha):
            raise SystemExit(f"Resolved ref for {args.repo} is not a commit SHA: {sha}")
    else:
        raise SystemExit(f"ref must be refs/... or a 40-character SHA: {ref}")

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
    cli_args = _load_cli_args()
    if sys.version_info < (3, 11):
        raise SystemExit(f"Python >= 3.11 required, got {sys.version_info[:3]}")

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
    if args.expected_parent_sha:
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

    print(f"parent_sha={args.expected_parent_sha or 'unspecified'}")
    dispatch_res = cli_args.run_command(
        cli_args.Command([
            sys.executable, str(dispatch_script),
            "--manifest", str((ROOT / args.manifest).resolve()),
        ]),
        cwd=ROOT,
        capture=True,
    )
    if dispatch_res.stdout:
        sys.stdout.write(dispatch_res.stdout)
    if dispatch_res.stderr:
        sys.stderr.write(dispatch_res.stderr)

    report = json.loads(dispatch_res.stdout or "{}")
    entries = report.get("entries", [])
    skips = [row for row in entries if row.get("action") == "skip"]
    errors = [row for row in entries if row.get("action") == "error"]
    print(f"skip_count={len(skips)}")
    for row in skips:
        print(f"skip\t{row['repository']}\t{row['source']}\t{row['reason']}")
    print(f"error_count={len(errors)}")
    for row in errors:
        print(f"error\t{row['repository']}\t{row['source']}\t{row['reason']}")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        lines = ["", "### Vendor dispatch skips", ""]
        if skips:
            for row in skips:
                lines.append(f"- {row['repository']} {row['source']}: {row['reason']}")
        else:
            lines.append("- none")
        lines.extend(["", f"error_count={len(errors)}"])
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")

    return int(dispatch_res.returncode if dispatch_res.returncode is not None else 1)


def _cmd_follow_main_check(args: argparse.Namespace) -> int:
    cli_args = _load_cli_args()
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


def _cmd_checkout_parent(args: argparse.Namespace) -> int:
    cli_args = _load_cli_args()
    if not SHA_RE.fullmatch(args.sha):
        raise SystemExit(f"expected 40-char parent SHA, got: {args.sha!r}")
    dest = (ROOT / args.dest).resolve()
    if dest.exists():
        raise SystemExit(f"unexpected parent checkout at {dest}")
    env = _git_env()
    for argv in (
        ["git", "init", "-q", str(dest)],
        ["git", "-C", str(dest), "remote", "add", "origin", f"https://github.com/{args.repo}"],
        ["git", "-C", str(dest), "fetch", "--depth", "1", "origin", args.sha],
        ["git", "-C", str(dest), "checkout", "-q", "FETCH_HEAD"],
    ):
        res = cli_args.run_command(cli_args.Command(argv), cwd=ROOT, env=env, capture=False)
        if res.returncode != 0:
            return int(res.returncode or 1)
    head = cli_args.run_command(
        cli_args.Command(["git", "-C", str(dest), "log", "-1", "--format=%H"]),
        cwd=ROOT,
        env=env,
        capture=True,
    )
    if head.returncode != 0 or (head.stdout or "").strip() != args.sha:
        raise SystemExit(f"fetched parent SHA mismatch: {(head.stdout or '').strip()!r} != {args.sha!r}")
    if not (dest / "pilot/vendor_dispatch.py").is_file():
        raise SystemExit(f"missing pilot/vendor_dispatch.py in {dest}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Declarative CI helpers for SakAnalytics")
    sub = parser.add_subparsers(dest="command", required=True)

    p_resolve = sub.add_parser("resolve-repo", help="Verify repo ID and resolve ref via git ls-remote")
    p_resolve.add_argument("--repo", required=True, help="owner/repo")
    p_resolve.add_argument("--repo-id", required=True, type=int, help="Expected GitHub repository ID")
    p_resolve.add_argument("--ref", default="refs/heads/main", help="Git ref or 40-char commit SHA")
    p_resolve.add_argument("--heading", required=True, help="Markdown heading for GITHUB_STEP_SUMMARY")
    p_resolve.set_defaults(func=_cmd_resolve_repo)

    p_checkout = sub.add_parser("checkout-parent", help="Shallow-checkout parent repository at verified commit SHA")
    p_checkout.add_argument("--repo", default="myon-bioinformatics/myon-bioinformatics", help="owner/repo")
    p_checkout.add_argument("--sha", required=True, help="Verified 40-char commit SHA")
    p_checkout.add_argument("--dest", default=".parent-dispatch", help="Destination checkout directory")
    p_checkout.set_defaults(func=_cmd_checkout_parent)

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
