"""Declarative CI helper commands for SakAnalytics workflows.

Uses gh_identity for verified external repository refs,
and executes the follow-main test check with a fresh Aoi checkout.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))
from sakalib import load_cli_args


def _identity():
    return load_cli_args().load_vendored("sakanalytics_ci_gh_identity", ROOT / "vendor/gh_identity.py")


def _cmd_follow_main_check(args: argparse.Namespace) -> int:
    cli_args = load_cli_args()
    aoi_dir = (ROOT / args.aoi_dir).resolve()
    if aoi_dir.exists():
        shutil.rmtree(aoi_dir)
    aoi_dir.parent.mkdir(parents=True, exist_ok=True)
    clone_res = cli_args.run_command(
        cli_args.Command(["git", "clone", "-q", "--depth", "1", "https://github.com/myon-bioinformatics/Aoi", str(aoi_dir)]),
        cwd=ROOT,
        env=cli_args.build_env({"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}),
        capture=False,
    )
    if clone_res.returncode != 0:
        return int(clone_res.returncode or 1)
    env = cli_args.build_env({"AOI_ROOT": str(aoi_dir)})
    test_res = cli_args.run_command(
        cli_args.Command(["uv", "run", "--locked", "pytest", "-q", "--junitxml=" + args.junitxml]),
        cwd=ROOT,
        env=env,
        capture=False,
    )
    return int(test_res.returncode if test_res.returncode is not None else 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Declarative CI helpers for SakAnalytics")
    sub = parser.add_subparsers(dest="command", required=True)


    p_follow = sub.add_parser("follow-main-check", help="Clone Aoi shallow and run locked pytest")
    p_follow.add_argument("--aoi-dir", default=".test-deps/aoi", help="Destination path for Aoi clone")
    p_follow.add_argument("--junitxml", required=True)
    p_follow.set_defaults(func=_cmd_follow_main_check)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
