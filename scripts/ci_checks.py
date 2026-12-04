"""Declarative CI entry points for BlueProbe Aoi ref resolution and dependency checkout verification."""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AOI_EXPECTED_ID = 1402862784
AOI_EXPECTED_NWO = "myon-bioinformatics/Aoi"
LAB_EXPECTED_SHA = "81b1150d633d5c6aaedc893c951c8f584ba877e3"
QUERYU_EXPECTED_SHA = "38109f1890a9c44d0510de0394f9a2a0488044aa"
SHA_RE = re.compile(r"[0-9a-f]{40}")


def _fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def _load_gh_identity(path: Path):
    """Load the reviewed standalone CI tool without changing the import path."""
    spec = importlib.util.spec_from_file_location("blueprobe_ci_gh_identity", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def cmd_resolve_aoi(gh_identity_path: Path) -> int:
    """Resolve Aoi's canonical main through gh_identity's strict identity contract."""
    ghi = _load_gh_identity(gh_identity_path)
    identity = ghi.repo_identity(
        AOI_EXPECTED_NWO, expected_id=AOI_EXPECTED_ID,
        expected_branch="main", transport="urllib", timeout=60,
    )
    sha = identity["head"]
    if not isinstance(sha, str) or not SHA_RE.fullmatch(sha):
        _fail("could not resolve a single Aoi SHA for refs/heads/main")

    github_output = os.environ.get("GITHUB_OUTPUT", "").strip()
    if github_output:
        with open(github_output, "a", encoding="utf-8") as handle:
            handle.write("sha=" + sha + "\n")
    summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("## Aoi checkout\n\n")
            handle.write(f"Repository id `{AOI_EXPECTED_ID}` matched `{AOI_EXPECTED_NWO}`.\n\n")
            handle.write(f"Resolved `refs/heads/main` to `{sha}`.\n")
    print(sha)
    return 0


def _git_head(repo_dir: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def cmd_verify_checkouts(root: Path, *, aoi_sha: str, lab_sha: str, queryu_sha: str) -> int:
    """Confirm exact HEAD SHAs of Aoi, mcp-toolcall-lab, and canonical QueRyu source."""
    deps = root / ".test-deps"
    got_aoi = _git_head(deps / "aoi")
    if got_aoi != aoi_sha:
        _fail(f"Aoi HEAD mismatch: expected {aoi_sha}, got {got_aoi}")
    got_lab = _git_head(deps / "lab")
    if got_lab != lab_sha:
        _fail(f"lab HEAD mismatch: expected {lab_sha}, got {got_lab}")
    got_queryu = _git_head(deps / "queryu")
    if got_queryu != queryu_sha:
        _fail(f"QueRyu HEAD mismatch: expected {queryu_sha}, got {got_queryu}")
    blob = subprocess.run(
        ["git", "-C", str(deps / "queryu"), "show", "HEAD:queryu.py"],
        check=True, capture_output=True,
    ).stdout
    disk = (deps / "queryu/queryu.py").read_bytes()
    if blob != disk:
        _fail("QueRyu HEAD:queryu.py does not match working tree bytes")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    resolve = sub.add_parser("resolve-aoi", help="Resolve and verify Aoi main with gh_identity.")
    resolve.add_argument("--gh-identity", type=Path, required=True, help="Path to reviewed gh_identity.py.")
    verify = sub.add_parser("verify-checkouts", help="Verify exact Aoi, lab, and QueRyu checkouts.")
    verify.add_argument("--aoi-sha", required=True, help="Expected Aoi commit SHA.")
    verify.add_argument("--lab-sha", default=LAB_EXPECTED_SHA, help="Expected mcp-toolcall-lab commit SHA.")
    verify.add_argument("--queryu-sha", default=QUERYU_EXPECTED_SHA, help="Expected QueRyu commit SHA.")
    args = parser.parse_args(argv)
    if args.command == "resolve-aoi":
        return cmd_resolve_aoi(args.gh_identity)
    if args.command == "verify-checkouts":
        return cmd_verify_checkouts(ROOT, aoi_sha=args.aoi_sha, lab_sha=args.lab_sha, queryu_sha=args.queryu_sha)
    raise SystemExit(2)


if __name__ == "__main__":
    raise SystemExit(main())
