"""Declarative CI entry point for BlueProbe dependency checkout verification (gh_identity repo-identity resolves Aoi)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB_EXPECTED_SHA = "81b1150d633d5c6aaedc893c951c8f584ba877e3"


def _fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))
from probelib import load_cli_args


def cmd_verify_checkouts(root: Path, *, aoi_sha: str, lab_sha: str) -> int:
    """Confirm exact HEAD SHAs of Aoi and MAKIMONO, and a clean QueRyu (main) source."""
    deps = root / ".test-deps"
    cli = load_cli_args()
    got_aoi = cli.run_command(cli.Command(["git", "-C", str(deps / "aoi"), "rev-parse", "HEAD"]), check=True).stdout.strip()
    if got_aoi != aoi_sha:
        _fail(f"Aoi HEAD mismatch: expected {aoi_sha}, got {got_aoi}")
    got_lab = cli.run_command(cli.Command(["git", "-C", str(deps / "lab"), "rev-parse", "HEAD"]), check=True).stdout.strip()
    if got_lab != lab_sha:
        _fail(f"lab HEAD mismatch: expected {lab_sha}, got {got_lab}")
    blob = cli.run_command_bytes(
        cli.Command(["git", "-C", str(deps / "queryu"), "show", "HEAD:queryu.py"]),
    ).stdout
    disk = (deps / "queryu/queryu.py").read_bytes()
    if blob != disk:
        _fail("QueRyu HEAD:queryu.py does not match working tree bytes")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify-checkouts", help="Verify exact Aoi, lab, and QueRyu checkouts.")
    verify.add_argument("--aoi-sha", required=True, help="Expected Aoi commit SHA.")
    verify.add_argument("--lab-sha", default=LAB_EXPECTED_SHA, help="Expected MAKIMONO commit SHA.")
    args = parser.parse_args(argv)
    if args.command == "verify-checkouts":
        return cmd_verify_checkouts(ROOT, aoi_sha=args.aoi_sha, lab_sha=args.lab_sha)
    raise SystemExit(2)


if __name__ == "__main__":
    raise SystemExit(main())
