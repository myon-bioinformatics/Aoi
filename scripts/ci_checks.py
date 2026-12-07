"""CI helper commands for DRAgoWing declarative workflows."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from draglib import load_vendored

cli_args = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
AOI_REPO = "myon-bioinformatics/Aoi"


def _append_file(env_name: str, text: str) -> None:
    target = os.environ.get(env_name)
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text)


def cmd_verify_aoi(*, aoi_dir: Path, expected_sha: str, summary_heading: str) -> int:
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise SystemExit(f"invalid AOI_SHA: {expected_sha}")
    got = cli_args.run_command(cli_args.Command(["git", "-C", str(aoi_dir), "rev-parse", "HEAD"]), check=True, capture=True).stdout.strip()
    if got != expected_sha:
        raise SystemExit(f"{aoi_dir} HEAD {got} != expected {expected_sha}")
    cli_args.run_command(cli_args.Command(["uv", "--version"]), check=True, capture=False)
    _append_file("GITHUB_STEP_SUMMARY", f"Aoi {expected_sha}\n")
    return 0


def cmd_verify_queryu_source(*, queryu_dir: Path) -> int:
    blob = cli_args.run_command_bytes(
        cli_args.Command(["git", "-C", str(queryu_dir), "show", "HEAD:queryulib/ask.py"]),
    ).stdout
    disk = (queryu_dir / "queryulib" / "ask.py").read_bytes()
    if blob != disk:
        raise SystemExit("queryulib/ask.py differs from the checked-out blob")
    return 0


def _aoi_env(aoi_dir: Path) -> dict[str, str]:
    venv_py = ROOT / ".venv" / "bin" / "python"
    py = str(venv_py) if venv_py.exists() else sys.executable
    exports = cli_args.run_command(cli_args.Command([py, str(aoi_dir / "aoi.py")]), check=True, cwd=ROOT, capture=True).stdout
    extra: dict[str, str] = {}
    for line in exports.splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[len("export "):]
        if "=" in line:
            key, val = line.split("=", 1)
            val = val.strip().strip("'\"")
            extra[key.strip()] = val
    return extra


def cmd_stdlib_real(*, aoi_dir: Path, out: Path) -> int:
    venv_py = str(ROOT / ".venv" / "bin" / "python")
    cli_args.run_command(cli_args.Command(["uv", "sync", "--locked", "--no-install-package", "pysaiyanweboo", "--python", "3.15"]), check=True, capture=False, cwd=ROOT)
    cli_args.run_command(cli_args.Command(["uv", "run", "--no-sync", "pytest", "-q", "tests/test_stdlib_paths.py"]), check=True, capture=False, cwd=ROOT)
    env = _aoi_env(aoi_dir)
    cli_args.run_command(cli_args.Command([venv_py, "scripts/run_stdlib_paths.py", "--deps", "real", str(out)]), check=True, capture=False, cwd=ROOT, env=cli_args.build_env(env))
    return 0


def cmd_stdlib_verify_imports() -> int:
    venv_py = str(ROOT / ".venv" / "bin" / "python")
    has_numpy = cli_args.run_command(cli_args.Command([venv_py, "-c", "import numpy"])).returncode == 0
    if has_numpy:
        raise SystemExit("numpy must not be installed in minimal lane")
    cli_args.run_command(cli_args.Command([venv_py, "-c", "import polars"]), check=True, capture=False)
    return 0


def cmd_stdlib_min(*, aoi_dir: Path, out: Path, reference: Path) -> int:
    venv_py = str(ROOT / ".venv" / "bin" / "python")
    env = _aoi_env(aoi_dir)
    cli_args.run_command(cli_args.Command([venv_py, "scripts/run_stdlib_paths.py", "--deps", "min", str(out)]), check=True, capture=False, cwd=ROOT, env=cli_args.build_env(env))
    if reference.read_bytes() != out.read_bytes():
        raise SystemExit(f"{out} is not byte-identical to {reference}")
    return 0


def cmd_follow_main_check() -> int:
    aoi_dir = ROOT / ".test-deps" / "aoi"
    if not aoi_dir.exists():
        cli_args.run_command(cli_args.Command(["git", "clone", "-q", "--depth", "1", f"https://github.com/{AOI_REPO}", str(aoi_dir)]), check=True, capture=False, cwd=ROOT)
    cli_args.run_command(cli_args.Command(["uv", "run", "--locked", "pytest", "-q"]), check=True, capture=False, cwd=ROOT, env=cli_args.build_env({"AOI_ROOT": str(aoi_dir)}))
    return 0


def cmd_build_heatmap() -> int:
    site_dir = ROOT / "site" / "heatmap"
    site_dir.mkdir(parents=True, exist_ok=True)
    html = cli_args.run_command(
        cli_args.Command(["uv", "run", "--locked", "--only-group", "pages", "python", "scripts/build_heatmap_page.py"]), check=True,
        cwd=ROOT, capture=True,
    ).stdout
    (site_dir / "index.html").write_text(html, encoding="utf-8")
    out = cli_args.run_command(
        cli_args.Command([sys.executable, "-S", "dragowing.py", "--heatmap", "-"]), check=True,
        cwd=ROOT, stdin="[[0,null]]\n", capture=True,
    ).stdout
    payload = json.loads(out)
    if payload["layers"][0]["z"] != [[0, None]]:
        raise SystemExit(f"unexpected heatmap scene payload: {payload}")
    return 0


def cmd_check_heatmap_chrome(*, btk_dir: Path) -> int:
    runner_temp = Path(os.environ.get("RUNNER_TEMP", str(ROOT / "tmp")))
    runner_temp.mkdir(parents=True, exist_ok=True)
    # BTK owns the browser test runtime and executable discovery; DRAgoWing owns
    # matrix semantics and policy. --only-group also excludes the BTK project install.
    btk_dir = btk_dir.resolve()
    cli_args.run_command(cli_args.Command([
        "uv", "run", "--project", str(btk_dir), "--locked", "--only-group", "browser",
        "python", str(ROOT / "tests" / "check_heatmap_png.py"), str(ROOT / "site" / "heatmap" / "index.html"),
        "--btk-dir", str(btk_dir), "--out", str((runner_temp / "heatmap-evidence").resolve()),
    ]), check=True, capture=False, cwd=ROOT)
    return 0


def cmd_check_graph_chrome(*, btk_dir: Path) -> int:
    runner_temp = Path(os.environ.get("RUNNER_TEMP", str(ROOT / "tmp")))
    evidence_dir = runner_temp / "graph-evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    btk_dir = btk_dir.resolve()
    # Use BTK's already locked test-only browser group, not a second dependency declaration.
    cli_args.run_command(
        cli_args.Command(["uv", "run", "--project", str(btk_dir), "--locked", "--only-group", "browser",
                          "--only-group", "pages", "--python", "3.15", "python",
                          str(ROOT / "tests/graph_browser_fixture.py"), str(evidence_dir.resolve())]),
        check=True, capture=False, cwd=ROOT,
        env=cli_args.build_env({"PYTHONPATH": os.pathsep.join((str(btk_dir), str(ROOT)))}),
    )
    btk = str(btk_dir / "btk.py")
    captures = ["graph-desktop.png", "graph-mobile.png", "graph-desktop-dark.png", "graph-mobile-dark.png"]
    cli_args.run_command(cli_args.Command([sys.executable, "-S", btk, "check-png",
          *[str(evidence_dir / name) for name in captures]]), check=True, capture=False)
    sha = os.environ.get("GITHUB_SHA", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    cli_args.run_command(cli_args.Command([sys.executable, "-S", btk, "write-capture-evidence", str(evidence_dir),
          "--project", "graph", "--captures", ",".join(captures),
          "--sha", sha, "--run-id", run_id, "--run-attempt", run_attempt, "--stage", "complete"]), check=True, capture=False)
    cli_args.run_command(cli_args.Command([sys.executable, "-S", btk, "check-capture-evidence", str(evidence_dir),
          "--expect", "graph", "--captures", ",".join(captures),
          "--sha", sha, "--run-id", run_id, "--run-attempt", run_attempt]), check=True, capture=False)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    va = sub.add_parser("verify-aoi", help="Verify Aoi checkout SHA and emit step summary.")
    va.add_argument("--aoi", type=Path, default=Path(".test-deps/aoi"), help="Aoi checkout directory.")
    va.add_argument("--expected", default=os.environ.get("AOI_SHA", ""), help="Expected Aoi SHA.")
    va.add_argument("--summary-heading", default="Aoi", help="Summary format selector.")

    vq = sub.add_parser("verify-queryu-source", help="Verify pinned QueRyu source blob.")
    vq.add_argument("--dir", type=Path, default=Path(".test-deps/queryu"), help="QueRyu checkout directory.")


    sr = sub.add_parser("stdlib-real", help="Run stdlib comparison tests with real packages.")
    sr.add_argument("--aoi", type=Path, default=Path(".test-deps/aoi"), help="Aoi checkout directory.")
    sr.add_argument("--out", type=Path, default=Path("reference.json"), help="Reference output JSON.")

    sub.add_parser("stdlib-verify-imports", help="Assert numpy is absent and polars is present.")

    sm = sub.add_parser("stdlib-min", help="Run numpy_min comparison and verify byte equality.")
    sm.add_argument("--aoi", type=Path, default=Path(".test-deps/aoi"), help="Aoi checkout directory.")
    sm.add_argument("--out", type=Path, default=Path("minimal.json"), help="Minimal output JSON.")
    sm.add_argument("--reference", type=Path, default=Path("reference.json"), help="Reference output JSON.")

    sub.add_parser("follow-main-check", help="Clone Aoi main and run full pytest suite for follow-main.")
    sub.add_parser("build-heatmap", help="Build heatmap HTML and check scene export.")
    ch = sub.add_parser("check-heatmap-chrome", help="Check heatmap exports and SVG readability through BrowserTestKit.")
    ch.add_argument("--btk-dir", type=Path, default=Path(".test-deps/browser-test-kit"), help="BrowserTestKit directory.")

    cg = sub.add_parser("check-graph-chrome", help="Verify graph SVG fixture in Chrome via BrowserTestKit.")
    cg.add_argument("--btk-dir", type=Path, default=Path(".test-deps/browser-test-kit"), help="BrowserTestKit directory.")

    args = parser.parse_args(argv)
    if args.command == "verify-aoi":
        return cmd_verify_aoi(aoi_dir=args.aoi, expected_sha=args.expected, summary_heading=args.summary_heading)
    if args.command == "verify-queryu-source":
        return cmd_verify_queryu_source(queryu_dir=args.dir)
    if args.command == "stdlib-real":
        return cmd_stdlib_real(aoi_dir=args.aoi, out=args.out)
    if args.command == "stdlib-verify-imports":
        return cmd_stdlib_verify_imports()
    if args.command == "stdlib-min":
        return cmd_stdlib_min(aoi_dir=args.aoi, out=args.out, reference=args.reference)
    if args.command == "follow-main-check":
        return cmd_follow_main_check()
    if args.command == "build-heatmap":
        return cmd_build_heatmap()
    if args.command == "check-heatmap-chrome":
        return cmd_check_heatmap_chrome(btk_dir=args.btk_dir)
    if args.command == "check-graph-chrome":
        return cmd_check_graph_chrome(btk_dir=args.btk_dir)
    raise SystemExit(2)


if __name__ == "__main__":
    raise SystemExit(main())
