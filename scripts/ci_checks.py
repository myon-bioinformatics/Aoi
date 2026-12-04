"""Aoi's declared primary-CI adapters; use existing repo checks and canonical CLIs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

import repo_checks

ROOT = Path(__file__).resolve().parents[1]
PARENT = "myon-bioinformatics/myon-bioinformatics"
SHA = re.compile(r"[0-9a-f]{40}")
NATIVE_VERSION = "3.12.1-7ubuntu1"


def append(path, value):
    with Path(path).open("a", encoding="utf-8") as stream:
        stream.write(value)


def resolve_parent(ref, expected_id):
    """Reuse the existing repository identity check and vendored cli_args.ls_remote."""
    ref = (ref or "main").removeprefix("refs/heads/")
    if SHA.fullmatch(ref):
        sha = ref
    elif re.fullmatch(r"[A-Za-z0-9._/-]+", ref):
        sha = repo_checks._shared_ls_remote(PARENT, "refs/heads/" + ref, timeout=60)
    else:
        raise ValueError("parent ref contains unsupported characters")
    if not isinstance(sha, str) or not SHA.fullmatch(sha):
        raise ValueError("could not resolve parent main")
    repository_id, name = repo_checks._repository_id(PARENT, require_public_active=True)
    if (repository_id, name) != (expected_id, PARENT):
        raise ValueError("parent repository identity mismatch")
    return sha


def checkout_sha(checkout):
    return subprocess.check_output(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"], cwd=ROOT, text=True,
    ).strip()


def verify_checkout(checkout, sha):
    if not SHA.fullmatch(sha) or checkout_sha(checkout) != sha:
        raise ValueError("tool checkout is not the resolved SHA")


def native_platform():
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines()
                   if "=" in line and not line.startswith("#"))
    arch = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    if (release.get("ID", "").strip('"'), release.get("VERSION_ID", "").strip('"'), arch) != ("ubuntu", "26.04", "amd64"):
        raise ValueError("expected Ubuntu 26.04 amd64 for the pinned native runtime")


def native_paths():
    for name in ("lapack", "blas"):
        package = f"lib{name}3"
        version = subprocess.check_output(["dpkg-query", "-W", "-f=${Version}", package], text=True)
        paths = [Path(line) for line in subprocess.check_output(["dpkg-query", "-L", package], text=True).splitlines()
                 if line.endswith(f"/lib{name}.so.3")]
        if version != NATIVE_VERSION or len(paths) != 1 or not paths[0].is_file():
            raise ValueError(f"unexpected pinned native library: {package}")
        append(os.environ["GITHUB_ENV"], f"NUMPY_MIN_{name.upper()}={paths[0]}\n")


def verify_backend():
    sys.path.insert(0, str(ROOT / "queryu"))
    from queryulib import suggest

    module = suggest.np
    source = Path(module.__file__).resolve()
    expected = (ROOT / "queryu/vendor/aoi/shrink/numpy_min.py").resolve()
    if (source != expected or module.BACKEND != "lapack"
            or module._lapack._name != os.environ["NUMPY_MIN_LAPACK"]
            or module._blas._name != os.environ["NUMPY_MIN_BLAS"]):
        raise ValueError("unexpected shipped mini backend or native library")
    print(json.dumps({"backend": module.BACKEND, "source": str(source),
                      "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                      "lapack": module._lapack._name, "blas": module._blas._name}))


def pytest_targets(root, run_all, selected_suites):
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    testpaths = config["tool"]["pytest"]["ini_options"]["testpaths"]
    targets = {path.split("/", 1)[0]: path for path in testpaths if "/" in path}
    targets.update(aoi="tests", distributions="tests/test_distributions.py", unitcalc="tests/test_unitcalc.py")
    if run_all != "false":
        return []
    try:
        suites = json.loads(selected_suites)
    except (TypeError, ValueError):
        return []
    if not isinstance(suites, list) or not all(isinstance(suite, str) and suite in targets for suite in suites):
        return []
    selected = list(dict.fromkeys(targets[suite] for suite in suites))
    if "tests" in selected:
        selected = [path for path in selected if not path.startswith("tests/")]
        contracts = ("tests/test_ci_status_label.py", "tests/test_vendor_tools.py", "tests/test_workflows.py")
        diff = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", "HEAD^1", "HEAD"],
                              cwd=root, capture_output=True)
        changed = set(diff.stdout.rstrip(b"\0").split(b"\0"))
        if diff.returncode == 0 and changed <= {os.fsencode(path) for path in contracts}:
            selected = list(contracts)
    return selected if all((root / path).exists() for path in selected) else []


def run_pytest(junitxml):
    selected = pytest_targets(ROOT, os.environ.get("RUN_ALL"), os.environ.get("SELECTED_SUITES"))
    junitxml.parent.mkdir(parents=True, exist_ok=True)
    print(f"pytest targets: {selected or 'full suite'}", flush=True)
    # A module entry (not Python stdin/pytest.main) permits multiprocessing spawn.
    return subprocess.run([sys.executable, "-m", "pytest", "-c", "pyproject.toml", "-q",
                           "--junitxml=" + str(junitxml), *selected], cwd=ROOT).returncode


def verify_lab():
    verify_checkout(ROOT / ".test-deps/lab", os.environ["LAB_SHA"])
    from mcp_toolcall_lab.adapters import css_inspect, html_snapshot
    from mcp_toolcall_lab import source_access

    root = Path(os.environ["AOI_LAB_SOURCE_ROOT"]).resolve()
    for module in (html_snapshot, css_inspect, source_access):
        expected = root.joinpath(*module.__name__.split(".")).with_suffix(".py")
        if Path(module.__file__).resolve() != expected:
            raise ValueError(f"unexpected source origin: {module.__file__}")
        print(module.__name__, module.__file__)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("resolve-parent", "verify-uv", "native-platform", "native-paths", "verify-backend",
                 "verify-lab", "cache-size"):
        sub.add_parser(name)
    checkout = sub.add_parser("verify-checkout")
    checkout.add_argument("--checkout", type=Path, required=True)
    checkout.add_argument("--sha", required=True)
    tests = sub.add_parser("pytest")
    tests.add_argument("--junitxml", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "resolve-parent":
        expected_id = int(os.environ["PARENT_REPOSITORY_ID"])
        sha = resolve_parent(os.environ.get("PARENT_REF"), expected_id)
        append(os.environ["GITHUB_OUTPUT"], f"sha={sha}\n")
        append(os.environ["GITHUB_STEP_SUMMARY"], f"## Resolved parent\n{PARENT} {sha}\nrepository_id {expected_id}\n")
    elif args.command == "verify-checkout":
        verify_checkout(args.checkout, args.sha)
    elif args.command == "verify-uv":
        if sys.version_info < (3, 11) or sys.flags.no_site or shutil.which("uv") is None:
            raise ValueError("uv lane requires Python 3.11+ with site and uv")
        print("python", ".".join(map(str, sys.version_info[:3])))
    elif args.command == "native-platform":
        native_platform()
    elif args.command == "native-paths":
        native_paths()
    elif args.command == "verify-backend":
        verify_backend()
    elif args.command == "pytest":
        return run_pytest(args.junitxml)
    elif args.command == "verify-lab":
        verify_lab()
    elif args.command == "cache-size":
        cache = subprocess.check_output(["uv", "cache", "dir"], text=True).strip()
        subprocess.run(["du", "-sk", ".venv", cache], cwd=ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
