"""Declarative CI entry point for BlueProbe dependency checkout verification (gh_identity repo-identity resolves Aoi)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))
from probelib import load_cli_args


def cmd_verify_checkouts(root: Path, *, aoi_sha: str, lab_sha: str, queryu_sha: str) -> int:
    """Confirm resolved Aoi and QueRyu HEADs, pinned MAKIMONO, and clean QueRyu source."""
    deps = root / ".test-deps"
    cli = load_cli_args()
    for directory, name, expected in (("aoi", "Aoi", aoi_sha), ("lab", "MAKIMONO", lab_sha),
                                      ("queryu", "QueRyu", queryu_sha)):
        got = cli.run_command(cli.Command(["git", "-C", str(deps / directory), "rev-parse", "HEAD"]), check=True).stdout.strip()
        if not expected or got != expected:
            _fail(f"{name} HEAD mismatch: expected {expected}, got {got}")
        print(f"{name} {got}")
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
    verify = sub.add_parser("verify-checkouts", help="Verify the Aoi, pinned MAKIMONO and QueRyu checkouts.")
    verify.add_argument("--aoi-sha", required=True, help="Expected Aoi commit SHA.")
    verify.add_argument("--lab-sha", required=True, help="Expected MAKIMONO commit SHA.")
    verify.add_argument("--queryu-sha", required=True, help="Expected QueRyu commit SHA.")
    args = parser.parse_args(argv)
    if args.command == "verify-checkouts":
        return cmd_verify_checkouts(ROOT, aoi_sha=args.aoi_sha, lab_sha=args.lab_sha, queryu_sha=args.queryu_sha)
    raise SystemExit(2)


if __name__ == "__main__":
    raise SystemExit(main())
