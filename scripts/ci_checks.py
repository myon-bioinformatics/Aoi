"""Declarative CI helper commands for SakAnalytics workflows.

Executes the follow-main test check with a fresh Aoi checkout.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))
from sakalib import load_cli_args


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


def _restore_season_validation(markdown: str) -> bytes:
    """Restore the historical computed receipt without re-running observations."""
    marker = "## Historical 2022 validation receipt (native TOON)\n\n```toon\n"
    if markdown.count(marker) != 1:
        raise ValueError("expected one historical season validation TOON receipt")
    _before, _marker, rest = markdown.partition(marker)
    block, closer, suffix = rest.partition("\n```\n")
    if not closer or not suffix.startswith("\n## Historical pre-implementation plan\n"):
        raise ValueError("invalid historical TOON fence")
    codec = load_cli_args().load_vendored(
        "sakanalytics_validation_json", ROOT / "vendor/json_structure.py")
    document = codec.parse_toon(block)
    value = codec.restore_typed_json(document)
    # Same formatter as Aoi scripts/season_verify_2022.py, preserving its SHA.
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    codec.verify_projected_json(document, text)
    return text.encode("utf-8")


def _cmd_restore_season_validation(args: argparse.Namespace) -> int:
    source = ROOT / "docs/season-simulator.md"
    output = _restore_season_validation(source.read_text(encoding="utf-8"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(output)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Declarative CI helpers for SakAnalytics")
    sub = parser.add_subparsers(dest="command", required=True)

    p_follow = sub.add_parser("follow-main-check", help="Clone Aoi shallow and run locked pytest")
    p_follow.add_argument("--aoi-dir", default=".test-deps/aoi", help="Destination path for Aoi clone")
    p_follow.add_argument("--junitxml", required=True)
    p_follow.set_defaults(func=_cmd_follow_main_check)

    p_restore = sub.add_parser("restore-season-validation", help="Restore the historical 2022 computed receipt without a new observation")
    p_restore.add_argument("--output", type=Path, required=True)
    p_restore.set_defaults(func=_cmd_restore_season_validation)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
