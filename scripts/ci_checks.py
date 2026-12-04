"""Declarative CI helper commands for NagoyAction workflows.

Owns multi-step Aoi checkout provenance verification, repository overlay into
Aoi's nagoyaction/ subtree, polars_min real-vs-minimal harness steps, local CI
budget probe execution, and follow-main test checks.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def _load_cli_args():
    name = "nagoyaction_ci_checks_cli_args"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, ROOT / "vendor/cli_args.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _is_strict(force_strict: bool = False) -> bool:
    if force_strict:
        return True
    event = os.environ.get("EVENT_NAME", "")
    ref = os.environ.get("GITHUB_REF", "")
    return event == "schedule" or (event == "push" and ref == "refs/heads/main")


def _verify_aoi_sha(aoi_dir: Path, expected_sha: str, *, strict: bool, summary_repo_id: str | None = None) -> None:
    cli_args = _load_cli_args()
    if not SHA_RE.fullmatch(expected_sha):
        raise SystemExit("resolved Aoi SHA missing")
    res = cli_args.run_command(
        cli_args.Command(["git", "-C", str(aoi_dir), "rev-parse", "HEAD"]),
        cwd=ROOT,
        capture=True,
    )
    actual = (res.stdout or "").strip()
    if res.returncode != 0:
        raise SystemExit(f"failed to read Aoi HEAD: {res.stderr}")
    mode = "strict" if strict else "report-only"
    if summary_repo_id is not None:
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            with open(summary_path, "a", encoding="utf-8") as handle:
                handle.write(
                    f"## Aoi source\n"
                    f"Resolved `{expected_sha}`.\n"
                    f"Repository id `{summary_repo_id}`.\n"
                    f"Vendor hash check: {mode}.\n"
                )
    if actual != expected_sha:
        print(f"Aoi checkout {actual} does not match resolved {expected_sha}", file=sys.stderr)
        if strict:
            raise SystemExit(1)
        print("::warning::Aoi checkout does not match the resolved source commit (report-only for this event)")


def _cmd_verify_vendor_aoi(args: argparse.Namespace) -> int:
    cli_args = _load_cli_args()
    uv_res = cli_args.run_command(cli_args.Command(["uv", "--version"]), cwd=ROOT, capture=False)
    if uv_res.returncode != 0:
        return int(uv_res.returncode or 1)
    aoi_dir = (ROOT / args.aoi).resolve()
    strict = _is_strict(args.strict)
    _verify_aoi_sha(aoi_dir, args.expected_sha, strict=strict, summary_repo_id=args.repo_id)
    argv = [sys.executable, "-S", str(ROOT / "scripts/check_vendor_aoi.py"), "--aoi", str(aoi_dir)]
    if not strict:
        argv.append("--warn")
    res = cli_args.run_command(cli_args.Command(argv), cwd=ROOT, capture=False)
    return int(res.returncode or 0)


def _cmd_check_aoi_checkout(args: argparse.Namespace) -> int:
    aoi_dir = (ROOT / args.aoi).resolve()
    _verify_aoi_sha(aoi_dir, args.expected_sha, strict=_is_strict(args.strict))
    return 0


def _overlay_tree_into_aoi(aoi_dir: Path, *, verify_head_tree: bool) -> None:
    cli_args = _load_cli_args()
    target = aoi_dir / "nagoyaction"
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    if verify_head_tree:
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "head.tar"
            arc = cli_args.run_command(
                cli_args.Command(["git", "archive", "--format=tar", "--output", str(archive_path), "HEAD"]),
                cwd=ROOT,
                capture=False,
            )
            if arc.returncode != 0:
                raise SystemExit(int(arc.returncode or 1))
            with tarfile.open(archive_path, "r:") as tf:
                tf.extractall(target, filter="data")
    else:
        ls_res = cli_args.run_command(cli_args.Command(["git", "ls-files", "-z"]), cwd=ROOT, capture=True)
        if ls_res.returncode != 0:
            raise SystemExit(int(ls_res.returncode or 1))
        for rel in (ls_res.stdout or "").split("\0"):
            if not rel:
                continue
            src = ROOT / rel
            dst = target / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    add_res = cli_args.run_command(
        cli_args.Command(["git", "-C", str(aoi_dir), "add", "-A", "nagoyaction"]),
        cwd=ROOT,
        capture=False,
    )
    if add_res.returncode != 0:
        raise SystemExit(int(add_res.returncode or 1))
    if verify_head_tree:
        wt = cli_args.run_command(
            cli_args.Command(["git", "-C", str(aoi_dir), "write-tree", "--prefix=nagoyaction/"]),
            cwd=ROOT,
            capture=True,
        )
        ht = cli_args.run_command(
            cli_args.Command(["git", "rev-parse", "HEAD^{tree}"]),
            cwd=ROOT,
            capture=True,
        )
        if wt.returncode != 0 or ht.returncode != 0 or (wt.stdout or "").strip() != (ht.stdout or "").strip():
            raise SystemExit("overlaid nagoyaction/ tree does not match HEAD^{tree}")


def _cmd_overlay_aoi(args: argparse.Namespace) -> int:
    _overlay_tree_into_aoi((ROOT / args.aoi).resolve(), verify_head_tree=True)
    return 0


def _cmd_polars_real(args: argparse.Namespace) -> int:
    cli_args = _load_cli_args()
    aoi_dir = (ROOT / args.aoi).resolve()
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = (ROOT / out_path).resolve()

    # Keep Aoi's lock and pytest plugins, but omit five unused direct packages.
    sync_res = cli_args.run_command(
        cli_args.Command([
            "uv", "sync", "--locked", "--python", "3.15",
            "--no-install-package", "numpy",
            "--no-install-package", "httpx",
            "--no-install-package", "coverage",
            "--no-install-package", "selectolax",
            "--no-install-package", "markdown",
        ]),
        cwd=aoi_dir,
        capture=False,
    )
    if sync_res.returncode != 0:
        return int(sync_res.returncode or 1)

    for rel in (
        "nagoyaction/vendor/aoi/shrink/polars_min.py",
        "nagoyaction/vendor/aoi/scripts/shrink_module.py",
        "nagoyaction/vendor/aoi/scripts/shrink_polars.py",
    ):
        if not (aoi_dir / rel).is_file():
            raise SystemExit(f"missing expected vendored file: {rel}")

    test_res = cli_args.run_command(
        cli_args.Command([
            "uv", "run", "--locked", "--no-sync", "--python", "3.15",
            "pytest", "-q", "-c", "pyproject.toml", "nagoyaction/tests/test_vendor_aoi.py",
        ]),
        cwd=aoi_dir,
        capture=False,
    )
    if test_res.returncode != 0:
        return int(test_res.returncode or 1)

    collect_res = cli_args.run_command(
        cli_args.Command([
            "uv", "run", "--locked", "--no-sync", "--python", "3.15",
            "python", "nagoyaction/scripts/collect_with_polars_min.py", "--deps", "real", str(out_path),
        ]),
        cwd=aoi_dir,
        capture=False,
    )
    return int(collect_res.returncode or 0)


def _cmd_assert_unimportable(args: argparse.Namespace) -> int:
    cli_args = _load_cli_args()
    # A venv's Python can be a symlink; resolving it would bypass pyvenv.cfg.
    py_path = (ROOT / args.python).absolute()
    probe = (
        "import importlib.util, sys; "
        "print('absent' if importlib.util.find_spec(sys.argv[1]) is None else 'present')"
    )
    res = cli_args.run_command(
        cli_args.Command([str(py_path), "-c", probe, args.module]),
        cwd=(ROOT / args.cwd).resolve(),
        capture=True,
    )
    if res.returncode != 0 or (res.stdout or "").strip() != "absent":
        print(f"Cannot establish absence of {args.module}: {res.stdout!r} {res.stderr!r}",
              file=sys.stderr)
        return 1
    return 0


def _cmd_verify_localci_budgets(args: argparse.Namespace) -> int:
    cli_args = _load_cli_args()
    t0 = time.monotonic()
    sync_res = cli_args.run_command(
        cli_args.Command(["uv", "sync", "--project", "tools/localci-env", "--locked", "--python", "3.12"]),
        cwd=ROOT,
        capture=False,
    )
    if sync_res.returncode != 0:
        return int(sync_res.returncode or 1)
    prep_seconds = int(time.monotonic() - t0)

    env = dict(os.environ)
    env["LOCALCI_PROBE_PREP_SECONDS"] = str(prep_seconds)
    env["UV_OFFLINE"] = "1"
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"

    pytest_res = cli_args.run_command(
        cli_args.Command([
            "uv", "run", "--project", "tools/localci-env", "--locked", "--no-sync",
            "python", "-m", "pytest", "-q", "tests/test_localci.py",
            "-k", "budget_probe or test_timeout_preserves",
            f"--junitxml={args.faults_junit}",
        ]),
        cwd=ROOT,
        env=env,
        capture=False,
    )
    if pytest_res.returncode != 0:
        return int(pytest_res.returncode or 1)

    probe_res = cli_args.run_command(
        cli_args.Command([
            "uv", "run", "--project", "tools/localci-env", "--locked", "--no-sync",
            "python", "scripts/localci_budget_probe.py", args.budget_json,
        ]),
        cwd=ROOT,
        env=env,
        capture=False,
    )
    return int(probe_res.returncode or 0)


def _cmd_follow_main_check(args: argparse.Namespace) -> int:
    cli_args = _load_cli_args()
    aoi_dir = (ROOT / args.aoi).resolve()
    if aoi_dir.exists():
        shutil.rmtree(aoi_dir)
    aoi_dir.parent.mkdir(parents=True, exist_ok=True)
    clone_res = cli_args.run_command(
        cli_args.Command(["git", "clone", "-q", "--depth", "1", "https://github.com/myon-bioinformatics/Aoi", str(aoi_dir)]),
        cwd=ROOT,
        capture=False,
    )
    if clone_res.returncode != 0:
        return int(clone_res.returncode or 1)
    _overlay_tree_into_aoi(aoi_dir, verify_head_tree=False)
    test_res = cli_args.run_command(
        cli_args.Command(["uv", "run", "--locked", "pytest", "-q", "-c", "pyproject.toml", "nagoyaction/tests"]),
        cwd=aoi_dir,
        capture=False,
    )
    return int(test_res.returncode or 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Declarative CI helpers for NagoyAction")
    sub = parser.add_subparsers(dest="command", required=True)

    p_va = sub.add_parser("verify-vendor-aoi", help="Verify Aoi checkout SHA and vendored Aoi hashes")
    p_va.add_argument("--aoi", default=".test-deps/aoi")
    p_va.add_argument("--expected-sha", required=True)
    p_va.add_argument("--repo-id", default="1402862784")
    p_va.add_argument("--strict", action="store_true")
    p_va.set_defaults(func=_cmd_verify_vendor_aoi)

    p_ca = sub.add_parser("check-aoi-checkout", help="Verify Aoi checkout HEAD matches resolved SHA")
    p_ca.add_argument("--aoi", default=".test-deps/aoi")
    p_ca.add_argument("--expected-sha", required=True)
    p_ca.add_argument("--strict", action="store_true")
    p_ca.set_defaults(func=_cmd_check_aoi_checkout)

    p_ov = sub.add_parser("overlay-aoi", help="Replace Aoi nagoyaction/ with HEAD tree and verify write-tree")
    p_ov.add_argument("--aoi", default=".test-deps/aoi")
    p_ov.set_defaults(func=_cmd_overlay_aoi)

    p_pr = sub.add_parser("polars-real", help="Sync trimmed Aoi env, test vendor_aoi, and record real polars collect")
    p_pr.add_argument("--aoi", default=".test-deps/aoi")
    p_pr.add_argument("--out", default="reference.json")
    p_pr.set_defaults(func=_cmd_polars_real)

    p_un = sub.add_parser("assert-unimportable", help="Assert that a Python module cannot be imported")
    p_un.add_argument("--python", required=True)
    p_un.add_argument("--module", required=True)
    p_un.add_argument("--cwd", default=".")
    p_un.set_defaults(func=_cmd_assert_unimportable)

    p_bd = sub.add_parser("verify-localci-budgets", help="Sync localci-env and run same-seed budget probe")
    p_bd.add_argument("--faults-junit", required=True)
    p_bd.add_argument("--budget-json", required=True)
    p_bd.set_defaults(func=_cmd_verify_localci_budgets)

    p_fm = sub.add_parser("follow-main-check", help="Clone Aoi shallow, overlay nagoyaction/, and run pytest")
    p_fm.add_argument("--aoi", default=".test-deps/aoi")
    p_fm.set_defaults(func=_cmd_follow_main_check)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
