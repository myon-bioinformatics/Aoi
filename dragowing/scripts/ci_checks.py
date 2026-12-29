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
from dragolib import load_vendored

cli_args = load_vendored("dragowing_cli_args", "vendor/cli_args/cli_args.py")
ghi = load_vendored("dragowing_ci_gh_identity", "vendor/gh_identity/gh_identity.py")
AOI_REPO = "myon-bioinformatics/Aoi"


def _append_file(env_name: str, text: str) -> None:
    target = os.environ.get(env_name)
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text)


def cmd_verify_aoi(*, aoi_dir: Path, expected_sha: str) -> int:
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        raise SystemExit(f"invalid AOI_SHA: {expected_sha}")
    got = ghi.checkout_sha(aoi_dir)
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


def _onto_graph_ref() -> str:
    # The pinned ONTO SHA lives only in ci.yml (the test job's checkout); read it, never restate it.
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    refs = re.findall(r"repository: myon-bioinformatics/ONTO\n\s+ref: (\S+)", workflow)
    if len(refs) != 1 or not re.fullmatch(r"[0-9a-f]{40}", refs[0]):
        raise SystemExit(f"ci.yml must pin exactly one full ONTO SHA, found {refs}")
    return refs[0]


def cmd_follow_main_check(*, junitxml: Path | None = None) -> int:
    # Stage the same sparse files the ci.yml test job stages, so the ONTO graph and CCCC distribution tests run before the push.
    deps = ROOT / ".test-deps"
    def git(*args: str, cwd: Path = ROOT) -> None:
        cli_args.run_command(cli_args.Command(["git", *args]), check=True, capture=False, cwd=cwd)
    aoi_dir, onto_dir, cccc_dir = deps / "aoi", deps / "onto-graph", deps / "cccc"
    if not aoi_dir.exists():
        git("clone", "-q", "--depth", "1", f"https://github.com/{AOI_REPO}", str(aoi_dir))
    onto_sha = _onto_graph_ref()
    if not onto_dir.exists():
        git("init", "-q", str(onto_dir))
        git("sparse-checkout", "set", "--no-cone", "ontolib/knowledgegraph.py", "ontolib/graph_algorithms.py", cwd=onto_dir)
        git("fetch", "-q", "--depth", "1", "--filter=blob:none", "https://github.com/myon-bioinformatics/ONTO", onto_sha, cwd=onto_dir)
        git("checkout", "-q", "--detach", "FETCH_HEAD", cwd=onto_dir)
    got = ghi.checkout_sha(onto_dir)
    if got != onto_sha:
        raise SystemExit(f"{onto_dir} HEAD {got} != ci.yml ONTO pin {onto_sha}")
    if not cccc_dir.exists():
        git("clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", "https://github.com/myon-bioinformatics/CaChereCyCle", str(cccc_dir))
        git("sparse-checkout", "set", "--no-cone", "cccclib/distribution.py", cwd=cccc_dir)
    env = cli_args.build_env({
        "AOI_ROOT": str(aoi_dir),
        "DRAGOWING_ONTO_ROOT": str(onto_dir / "ontolib"),
        "DRAGOWING_DISTRIBUTION_AUDIT": str(cccc_dir / "cccclib" / "distribution.py"),
    })
    command = ["uv", "run", "--locked", "pytest", "-q"]
    if junitxml is not None:
        command.append(f"--junitxml={(ROOT / junitxml).resolve()}")
    cli_args.run_command(cli_args.Command(command), check=True, capture=False, cwd=ROOT, env=env)
    return 0


def cmd_build_ffss_gallery(*, output: Path) -> int:
    """Publish static figures from the existing frozen, verified FFSS records."""
    from dragowing import FFSS_FIGURES, _json_structure, ffss_figures, read_ffss, write_svg

    source = ROOT / "tests" / "ffss_records.jsonl"
    receipt = _json_structure().parse_toon(source.with_suffix(".source.toon").read_text(encoding="utf-8"))  # 📜 TOON receipt
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != receipt["sha256"]:
        raise ValueError("FFSS record digest differs from the frozen receipt")
    records = read_ffss(source)
    if sum(map(len, records.values())) != receipt["rows"] or sorted(map(list, records)) != receipt["selected_runs"]:
        raise ValueError("FFSS record inventory differs from the frozen receipt")
    figures = ffss_figures(records)
    expected = [f"F{i:02d}_{name}" for i, (name, _) in enumerate(FFSS_FIGURES, 1)]
    if list(figures) != expected:
        raise ValueError("FFSS figure inventory is incomplete")
    output.mkdir(parents=True, exist_ok=True)
    for name, spec in figures.items():
        write_svg(spec, output / f"{name}.svg")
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
    # 🎞️ The README's GIF, re-recorded from its receipt's plan (docs/evidence/heatmap.json) by BTK's evidence_gif into the
    # evidence; on a main push the workflow's evidence job commits heatmap-evidence/heatmap.gif and .json to docs/evidence/.
    cli_args.run_command(cli_args.Command([
        "uv", "run", "--project", str(btk_dir), "--locked", "--only-group", "browser", "--only-group", "pages",
        "python", "-m", "btklib.evidence_gif", str((runner_temp / "heatmap-evidence" / "heatmap.gif").resolve()),
        "--serve", str(ROOT / "site"), "--plan", str(ROOT / "docs" / "evidence" / "heatmap.json"), "--force",
        *(("--sha", os.environ["GITHUB_SHA"]) if os.environ.get("GITHUB_SHA") else ()),
    ]), check=True, capture=False, cwd=btk_dir)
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

    vq = sub.add_parser("verify-queryu-source", help="Verify pinned QueRyu source blob.")
    vq.add_argument("--dir", type=Path, default=Path(".test-deps/queryu"), help="QueRyu checkout directory.")


    fm = sub.add_parser("follow-main-check", help="Stage Aoi main, the ONTO pin from ci.yml and CCCC distribution, then run the full pytest suite for follow-main.")
    fm.add_argument("--junitxml", type=Path)
    sub.add_parser("build-heatmap", help="Build heatmap HTML and check scene export.")
    ff = sub.add_parser("build-ffss-gallery", help="Publish SVGs from the frozen FFSS records.")
    ff.add_argument("--out", type=Path, required=True)
    ch = sub.add_parser("check-heatmap-chrome", help="Check heatmap exports and SVG readability through BrowserTestKit.")
    ch.add_argument("--btk-dir", type=Path, default=Path(".test-deps/browser-test-kit"), help="BrowserTestKit directory.")

    cg = sub.add_parser("check-graph-chrome", help="Verify graph SVG fixture in Chrome via BrowserTestKit.")
    cg.add_argument("--btk-dir", type=Path, default=Path(".test-deps/browser-test-kit"), help="BrowserTestKit directory.")

    args = parser.parse_args(argv)
    if args.command == "verify-aoi":
        return cmd_verify_aoi(aoi_dir=args.aoi, expected_sha=args.expected)
    if args.command == "verify-queryu-source":
        return cmd_verify_queryu_source(queryu_dir=args.dir)
    if args.command == "follow-main-check":
        return cmd_follow_main_check(junitxml=args.junitxml)
    if args.command == "build-ffss-gallery":
        return cmd_build_ffss_gallery(output=args.out)
    if args.command == "build-heatmap":
        return cmd_build_heatmap()
    if args.command == "check-heatmap-chrome":
        return cmd_check_heatmap_chrome(btk_dir=args.btk_dir)
    if args.command == "check-graph-chrome":
        return cmd_check_graph_chrome(btk_dir=args.btk_dir)
    raise SystemExit(2)


if __name__ == "__main__":
    raise SystemExit(main())
