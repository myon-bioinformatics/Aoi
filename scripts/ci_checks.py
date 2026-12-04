"""CI helper commands for DRAgoWing declarative workflows."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from draglib import load_vendored

cli_args = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
AOI_REPO = "myon-bioinformatics/Aoi"
AOI_REPO_ID = 1402862784
PARENT_REPO = "myon-bioinformatics/myon-bioinformatics"
PARENT_REPO_ID = 638801160
QUERYU_PIN = "8363a539353b45e0134e44ccbf771d2f494624de"
ONTO_PIN = "408f3905f0177f2cb408c559c9586bedb19af81f"
ONTO_GRAPH_BLOB = "4e759d96dbad485c405f0d8f94bc63315f2d11d8"
BTK_PIN = "e787027a0a8e5dc952ec99184b1ee0b1ed923653"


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
        return ref.lower(), "commit"
    full_ref = ref if ref.startswith("refs/") else f"refs/heads/{ref}"
    sha = cli_args.ls_remote(repo, full_ref)
    if sha is None or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise SystemExit(f"could not resolve {repo} SHA from {full_ref}")
    return sha, full_ref


def cmd_resolve_aoi(*, ref: str, repo_id: int) -> int:
    sha, shown_ref = _resolve_git_sha(AOI_REPO, ref)
    data = _github_repo_metadata(AOI_REPO, "dragowing-ci")
    got = data.get("id")
    name = data.get("full_name")
    if got != repo_id or name != AOI_REPO:
        raise SystemExit(f"Aoi repository identity mismatch: id={got} name={name}")
    _append_file("GITHUB_OUTPUT", f"sha={sha}\n")
    _append_file(
        "GITHUB_STEP_SUMMARY",
        f"## Aoi\n\n- ref: {shown_ref}\n- sha: {sha}\n- repository_id: {repo_id}\n",
    )
    return 0


def cmd_verify_aoi(*, aoi_dir: Path, expected_sha: str, summary_heading: str) -> int:
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise SystemExit(f"invalid AOI_SHA: {expected_sha}")
    got = cli_args.run_command(cli_args.Command(["git", "-C", str(aoi_dir), "rev-parse", "HEAD"]), check=True, capture=True).stdout.strip()
    if got != expected_sha:
        raise SystemExit(f"{aoi_dir} HEAD {got} != expected {expected_sha}")
    cli_args.run_command(cli_args.Command(["uv", "--version"]), check=True, capture=False)
    if summary_heading == "Vendor lock":
        _append_file(
            "GITHUB_STEP_SUMMARY",
            f"## Vendor lock\n\n- sha: {expected_sha}\n- repository_id: {AOI_REPO_ID}\n",
        )
    else:
        _append_file("GITHUB_STEP_SUMMARY", f"Aoi {expected_sha}\n")
    return 0


def cmd_resolve_parent(*, repo_id: int) -> int:
    sha, _ = _resolve_git_sha(PARENT_REPO, "refs/heads/main")
    data = _github_repo_metadata(PARENT_REPO, "dragowing-ci")
    got = data.get("id")
    name = data.get("full_name")
    if got != repo_id or name != PARENT_REPO:
        raise SystemExit(f"parent repository identity mismatch: id={got} name={name}")
    _append_file("GITHUB_OUTPUT", f"sha={sha}\n")
    _append_file(
        "GITHUB_STEP_SUMMARY",
        f"## Parent\n\n- ref: refs/heads/main\n- sha: {sha}\n- repository_id: {repo_id}\n",
    )
    return 0


def cmd_checkout_parent(*, parent_dir: Path, expected_sha: str) -> int:
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise SystemExit(f"invalid PARENT_SHA: {expected_sha}")
    env = {"GIT_TERMINAL_PROMPT": "0"}
    cli_args.run_command(cli_args.Command(["git", "init", "-q", str(parent_dir)]), check=True, capture=False, env=cli_args.build_env(env))
    cli_args.run_command(cli_args.Command(["git", "-C", str(parent_dir), "remote", "add", "origin", f"https://github.com/{PARENT_REPO}.git"]), check=True, capture=False, env=cli_args.build_env(env))
    cli_args.run_command(cli_args.Command(["git", "-C", str(parent_dir), "fetch", "--depth", "1", "origin", expected_sha]), check=True, capture=False, env=cli_args.build_env(env))
    cli_args.run_command(cli_args.Command(["git", "-C", str(parent_dir), "checkout", "-q", "FETCH_HEAD"]), check=True, capture=False, env=cli_args.build_env(env))
    got = cli_args.run_command(cli_args.Command(["git", "-C", str(parent_dir), "rev-parse", "HEAD"]), check=True, capture=True).stdout.strip()
    if got != expected_sha:
        raise SystemExit(f"{parent_dir} HEAD {got} != expected {expected_sha}")
    dispatch = parent_dir / "pilot" / "vendor_dispatch.py"
    if not dispatch.is_file():
        raise SystemExit(f"missing {dispatch}")
    _append_file("GITHUB_STEP_SUMMARY", f"## Parent checkout\n\n- sha: {expected_sha}\n")
    return 0


def cmd_verify_parent_runtime(*, parent_dir: Path, expected_sha: str) -> int:
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise SystemExit(f"invalid PARENT_SHA: {expected_sha}")
    got = cli_args.run_command(cli_args.Command(["git", "-C", str(parent_dir), "rev-parse", "HEAD"]), check=True, capture=True).stdout.strip()
    if got != expected_sha:
        raise SystemExit(f"{parent_dir} HEAD {got} != expected {expected_sha}")
    cli_args.run_command(cli_args.Command(["uv", "--version"]), check=True, capture=False)
    if sys.version_info < (3, 11):
        raise SystemExit(f"python >= 3.11 required, got {sys.version_info}")
    node_ver = cli_args.run_command(cli_args.Command(["node", "-p", "process.versions.node.split('.')[0]"]), check=True, capture=True).stdout.strip()
    if not node_ver.isdigit() or int(node_ver) < 26:
        raise SystemExit(f"node >= 26 required, got {node_ver!r}")
    return 0


def cmd_verify_queryu_source(*, queryu_dir: Path) -> int:
    got = cli_args.run_command(cli_args.Command(["git", "-C", str(queryu_dir), "rev-parse", "HEAD"]), check=True, capture=True).stdout.strip()
    if got != QUERYU_PIN:
        raise SystemExit(f"QueRyu HEAD {got} != {QUERYU_PIN}")
    blob = subprocess.run(
        ["git", "-C", str(queryu_dir), "show", "HEAD:queryulib/ask.py"],
        capture_output=True, check=True,
    ).stdout
    disk = (queryu_dir / "queryulib" / "ask.py").read_bytes()
    if blob != disk:
        raise SystemExit("queryulib/ask.py differs from pinned blob")
    return 0


def cmd_verify_onto_source(*, onto_dir: Path) -> int:
    got = cli_args.run_command(cli_args.Command(["git", "-C", str(onto_dir), "rev-parse", "HEAD"]), check=True, capture=True).stdout.strip()
    if got != ONTO_PIN:
        raise SystemExit(f"ONTO HEAD {got} != {ONTO_PIN}")
    blob_sha = cli_args.run_command(
        cli_args.Command(["git", "hash-object", "--no-filters", str(onto_dir / "knowledgegraph.py")]), check=True,
        capture=True,
    ).stdout.strip()
    if blob_sha != ONTO_GRAPH_BLOB:
        raise SystemExit(f"knowledgegraph.py blob {blob_sha} != {ONTO_GRAPH_BLOB}")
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
    cli_args.run_command(cli_args.Command(["uv", "run", "--no-sync", "pytest", "-q", "tests/test_vendor_lock.py", "tests/test_stdlib_paths.py"]), check=True, capture=False, cwd=ROOT)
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


def cmd_check_heatmap_chrome() -> int:
    runner_temp = Path(os.environ.get("RUNNER_TEMP", str(ROOT / "tmp")))
    runner_temp.mkdir(parents=True, exist_ok=True)
    dom_path = runner_temp / "heatmap-dom.html"
    index_url = f"file://{(ROOT / 'site' / 'heatmap' / 'index.html').resolve()}"
    dom = cli_args.run_command(
        cli_args.Command(["google-chrome", "--headless", "--no-sandbox", "--disable-gpu", "--dump-dom", index_url]), check=True,
        capture=True,
    ).stdout
    dom_path.write_text(dom, encoding="utf-8")
    for expected in ("2行 × 3列", 'download="scene.json"'):
        if expected not in dom:
            raise SystemExit(f"missing {expected!r} in Chrome heatmap DOM")
    cli_args.run_command(cli_args.Command([sys.executable, "-S", "tests/check_heatmap_png.py", "site/heatmap/index.html"]), check=True, capture=False, cwd=ROOT)
    return 0


def cmd_check_graph_chrome(*, btk_dir: Path) -> int:
    got = cli_args.run_command(cli_args.Command(["git", "-C", str(btk_dir), "rev-parse", "HEAD"]), check=True, capture=True).stdout.strip()
    if got != BTK_PIN:
        raise SystemExit(f"BrowserTestKit HEAD {got} != {BTK_PIN}")
    runner_temp = Path(os.environ.get("RUNNER_TEMP", str(ROOT / "tmp")))
    evidence_dir = runner_temp / "graph-evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    fixture_html = evidence_dir / "fixture.html"
    cli_args.run_command(
        cli_args.Command([sys.executable, "-S", "tests/graph_browser_fixture.py", str(fixture_html)]), check=True, capture=False,
        cwd=ROOT,
        env=cli_args.build_env({"PYTHONPATH": str(ROOT)}),
    )
    fixture_url = f"file://{fixture_html.resolve()}"
    for profile, size in (("desktop", "960,720"), ("mobile", "390,844")):
        dom = cli_args.run_command(
            cli_args.Command(["google-chrome", "--headless", "--no-sandbox", "--disable-gpu",
             f"--window-size={size}", "--virtual-time-budget=3000", "--dump-dom", fixture_url]), check=True,
            capture=True,
        ).stdout
        (evidence_dir / f"{profile}.html").write_text(dom, encoding="utf-8")
        if 'data-graph-result="pass"' not in dom:
            raise SystemExit(f'missing data-graph-result="pass" in {profile} DOM')
        cli_args.run_command(
            cli_args.Command(["google-chrome", "--headless", "--no-sandbox", "--disable-gpu",
             f"--window-size={size}", "--virtual-time-budget=3000",
             f"--screenshot={evidence_dir / f'graph-{profile}.png'}", fixture_url]), check=True, capture=False,
        )
    btk = str(btk_dir / "btk.py")
    cli_args.run_command(cli_args.Command([sys.executable, "-S", btk, "check-png",
          str(evidence_dir / "graph-desktop.png"), str(evidence_dir / "graph-mobile.png")]), check=True, capture=False)
    sha = os.environ.get("GITHUB_SHA", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    cli_args.run_command(cli_args.Command([sys.executable, "-S", btk, "write-capture-evidence", str(evidence_dir),
          "--project", "graph", "--captures", "graph-desktop.png,graph-mobile.png",
          "--sha", sha, "--run-id", run_id, "--run-attempt", run_attempt, "--stage", "complete"]), check=True, capture=False)
    cli_args.run_command(cli_args.Command([sys.executable, "-S", btk, "check-capture-evidence", str(evidence_dir),
          "--expect", "graph", "--captures", "graph-desktop.png,graph-mobile.png",
          "--sha", sha, "--run-id", run_id, "--run-attempt", run_attempt]), check=True, capture=False)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    ra = sub.add_parser("resolve-aoi", help="Resolve Aoi SHA and verify repository ID.")
    ra.add_argument("--ref", default=os.environ.get("AOI_REF_INPUT", "refs/heads/main"), help="Aoi ref or commit.")
    ra.add_argument("--repo-id", type=int, default=int(os.environ.get("AOI_REPOSITORY_ID", str(AOI_REPO_ID))), help="Expected repository ID.")

    va = sub.add_parser("verify-aoi", help="Verify Aoi checkout SHA and emit step summary.")
    va.add_argument("--aoi", type=Path, default=Path(".test-deps/aoi"), help="Aoi checkout directory.")
    va.add_argument("--expected", default=os.environ.get("AOI_SHA", ""), help="Expected Aoi SHA.")
    va.add_argument("--summary-heading", default="Aoi", help="Summary format selector.")

    rp = sub.add_parser("resolve-parent", help="Resolve parent main SHA and verify repository ID.")
    rp.add_argument("--repo-id", type=int, default=int(os.environ.get("PARENT_REPOSITORY_ID", str(PARENT_REPO_ID))), help="Expected parent repository ID.")

    cp = sub.add_parser("checkout-parent", help="Shallow checkout parent repository at expected SHA.")
    cp.add_argument("--dir", type=Path, default=Path(".test-deps/parent"), help="Destination directory.")
    cp.add_argument("--expected", default=os.environ.get("PARENT_SHA", ""), help="Expected parent SHA.")

    vp = sub.add_parser("verify-parent-runtime", help="Verify parent checkout SHA and Python/Node floors.")
    vp.add_argument("--dir", type=Path, default=Path(".test-deps/parent"), help="Parent checkout directory.")
    vp.add_argument("--expected", default=os.environ.get("PARENT_SHA", ""), help="Expected parent SHA.")

    vq = sub.add_parser("verify-queryu-source", help="Verify pinned QueRyu source blob.")
    vq.add_argument("--dir", type=Path, default=Path(".test-deps/queryu"), help="QueRyu checkout directory.")

    vo = sub.add_parser("verify-onto-source", help="Verify pinned ONTO knowledgegraph blob.")
    vo.add_argument("--dir", type=Path, default=Path(".test-deps/onto-graph"), help="ONTO checkout directory.")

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
    sub.add_parser("check-heatmap-chrome", help="Exercise generated heatmap page in headless Chrome.")

    cg = sub.add_parser("check-graph-chrome", help="Verify graph SVG fixture in Chrome via BrowserTestKit.")
    cg.add_argument("--btk-dir", type=Path, default=Path(".test-deps/browser-test-kit"), help="BrowserTestKit directory.")

    args = parser.parse_args(argv)
    if args.command == "resolve-aoi":
        return cmd_resolve_aoi(ref=args.ref, repo_id=args.repo_id)
    if args.command == "verify-aoi":
        return cmd_verify_aoi(aoi_dir=args.aoi, expected_sha=args.expected, summary_heading=args.summary_heading)
    if args.command == "resolve-parent":
        return cmd_resolve_parent(repo_id=args.repo_id)
    if args.command == "checkout-parent":
        return cmd_checkout_parent(parent_dir=args.dir, expected_sha=args.expected)
    if args.command == "verify-parent-runtime":
        return cmd_verify_parent_runtime(parent_dir=args.dir, expected_sha=args.expected)
    if args.command == "verify-queryu-source":
        return cmd_verify_queryu_source(queryu_dir=args.dir)
    if args.command == "verify-onto-source":
        return cmd_verify_onto_source(onto_dir=args.dir)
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
        return cmd_check_heatmap_chrome()
    if args.command == "check-graph-chrome":
        return cmd_check_graph_chrome(btk_dir=args.btk_dir)
    raise SystemExit(2)


if __name__ == "__main__":
    raise SystemExit(main())
