"""🌐 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): vendor lock, parent pins, and frozen measurement evidence.
共通の処理は親の fleet_check.py が持ち、ここには BlueProbe 固有の期待値（pin・メッセージ）だけを置く。
"""
import sys
import unittest
import re
import json
from pathlib import Path


from probelib import load_cli_args


# Aoi は子を subtree で並べて 1 回の pytest で回すので、`from vendor import …` は子同士でぶつかる。ファイルパスで読む。
fleet = load_cli_args().load_vendored("blueprobe_fleet_check", Path(__file__).resolve().parents[1] / "vendor/fleet_check.py")

ROOT = fleet.repo_root(__file__)
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
ACCEPTED = {
    "vendor/cli_args.py",
    "vendor/fleet_check.py",
    "AGENTS.md",  # 📜 the parent's canonical template
    "vendor/xprobe.py",
    "tests/cases/emoji_corpus.txt",  # xprobe's emoji corpus fixture
}  # Locked destinations; own sources follow main.
ACTION_PINS = {
    "actions/setup-node": "8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0",
    "astral-sh/setup-uv": "36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2",
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
}


def _workflow_text():
    return (ROOT / ".github/workflows" / "ci.yml").read_text(encoding="utf-8")


# ==== vendor lock: 親の fleet_check

def test_vendor_lock_matches_checked_in_bytes_and_accepted_commits():
    rows = fleet.check_lock(ROOT)
    assert set(rows) == set(ACCEPTED)
    row = rows["vendor/fleet_check.py"]
    assert (row["repository"], row["source"]) == (fleet.PARENT, "tools/fleet_check.py")
    row = rows["vendor/xprobe.py"]
    assert (row["repository"], row["source"]) == ("myon-bioinformatics/xprobe", "xprobe.py")
    assert row["ref"] == "main"  # 🔁 own sources follow main


# ==== parent pins: local rollout contract; adopted vendor locks are deliberately independent

def test_parent_workflow_references_use_reviewed_rollout_commit():
    refs = fleet.parent_refs(ROOT)  # mutable and shortened references are captured too
    assert refs, "shared parent references must remain observable"
    assert set(refs) == {PARENT_WORKFLOW_PIN}, refs
    # 親を checkout して lock を照合するジョブは持たない（lock はこのテストがオフラインで照合する）。
    workflows = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / ".github/workflows").glob("*.y*ml")))
    assert not re.search(r"repository:\s*['\"]?" + re.escape(fleet.PARENT) + r"['\"]?\s*$", workflows, re.M)


def test_no_vendor_dispatch_job_remains():
    text = _workflow_text()
    assert "vendor-dispatch" not in text
    assert "vendor_dispatch.py" not in text
    assert "vendor.lock.json" not in text
    assert "--record" not in text
    assert "vendor_sync.py" not in text
    assert "python -S" not in text
    assert "uv sync" not in text
    assert "matrix.python == '3.x'" not in text
    assert 'uv run --locked --python "${{ matrix.python }}" pytest' in text
    assert "pytest" in text
    assert "actions/setup-python" not in text
    job = fleet.workflow_job(ROOT, "test")
    assert "--require-blueprobe-lab-integration" in job
    assert "AOI_LAB_SOURCE_ROOT: ${{ github.workspace }}/.test-deps/lab" in job
    assert "repository: myon-bioinformatics/MAKIMONO\n          ref: 1b0687778467147615eb5e2558cd032167d3728d" in job
    assert ".test-deps/lab/src" not in job
    assert "QUERYU_ROOT: ${{ github.workspace }}/.test-deps/queryu" in job
    assert "AOI_ROOT: ${{ github.workspace }}/.test-deps/aoi" in job
    collector = fleet.workflow_job(ROOT, "failure-identity")
    assert "needs: [resolve-vendor, test, actionlint, python-result-parity, follow-main]" in collector
    assert "producer-failed: ${{ contains(needs.*.result, 'failure') }}" in collector
    assert "artifact-pattern: junit-py*" in collector  # 追従候補の JUnit（junit-follow-main-*）は製品の報告に混ぜない
    follow = fleet.workflow_job(ROOT, "follow-main")
    assert "junit-report: true" in follow
    assert '--junitxml="$RUNNER_TEMP/follow-main-junit.xml"' in follow
    candidate = fleet.workflow_job(ROOT, "follow-main-failure-identity")
    assert "needs: [follow-main]" in candidate
    assert "producer-failed: ${{ contains(needs.*.result, 'failure') }}" in candidate
    assert "junit-follow-main-{0}/follow-main-junit.xml" in candidate
    assert "commit-sha: ${{ needs.follow-main.outputs.tested-commit-sha }}" in candidate


def test_actions_use_reviewed_full_shas_and_version_comments():
    assert fleet.check_actions(ROOT, ACTION_PINS)  # 全 uses: が 40 桁 SHA + 版コメント、かつレビュー済みの pin


def _managed_retired_benchmarks(root):
    cli = load_cli_args()
    result = cli.run_command(
        cli.Command(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "."]),
        cwd=root, check=True,
    )
    return [name for name in result.stdout.split("\0") if Path(name).name == "benchmark_accessible_walk.py"]


def test_retired_benchmark_scan_excludes_dependency_checkouts_but_detects_moved_sources(tmp_path):
    cli = load_cli_args()
    cli.run_command(cli.Command(["git", "init", "-q"]), cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".test-deps/\n", encoding="utf-8")
    external = tmp_path / ".test-deps/aoi/blueprobe/scripts/benchmark_accessible_walk.py"
    external.parent.mkdir(parents=True)
    external.touch()
    assert _managed_retired_benchmarks(tmp_path) == []
    moved = tmp_path / "tools/benchmark_accessible_walk.py"
    moved.parent.mkdir()
    moved.touch()
    assert _managed_retired_benchmarks(tmp_path) == ["tools/benchmark_accessible_walk.py"]


# Historical benchmark evidence is data, not an executable alternative walker.
def test_accessible_walk_evidence_is_retained_without_old_benchmark():
    assert not _managed_retired_benchmarks(ROOT)
    report = json.loads((ROOT / "docs/accessible-walk-measurement.json").read_text(encoding="utf-8"))
    rows = report["records"]
    assert [row["depth"] for row in rows] == [16, 512]
    for row in rows:
        assert set(row["samples_ns"]) == {"recursive", "iterative"}
        assert all(len(samples) == 7 and all(type(value) is int and value >= 0 for value in samples)
                   for samples in row["samples_ns"].values())
        assert all(type(row["one_run_peak_bytes"][mode]) is int and
                   row["one_run_peak_bytes"][mode] > 0 for mode in ("recursive", "iterative"))
    assert rows[0]["median_ns"]["recursive"] == 3836
    assert rows[1]["median_ns"]["iterative"] == 117437


# 🧰 Scripts: 📝 each one describes itself and ⌨️ one that reads sys.argv declares its arguments (argparse /
# cli_args). Read with ast, never run; the portfolio's script catalog reads the same facts.

class ScriptsDescribeThemselves(unittest.TestCase):
    def test_every_script_has_a_description_and_declared_arguments(self):
        fleet.check_scripts(fleet.repo_root(__file__))

    def test_pull_request_ci_stays_quick(self):
        # ⏱ push limited to branches, superseded PR runs cancelled, every job timed (fleet_check.check_ci)
        fleet.check_ci(fleet.repo_root(__file__))

    def test_root_scripts_import_only_the_standard_library(self):
        root = fleet.repo_root(__file__)
        for path in sorted(root.glob("*.py")):
            if path.name != "conftest.py":
                fleet.check_imports(root, path.name)

    def test_no_top_level_vendor_package_imports(self):
        assert fleet.check_no_vendor_package_imports(ROOT) == []


def test_ci_checkout_verification_preserves_raw_git_bytes(tmp_path, monkeypatch):
    import pytest
    import subprocess

    cli = load_cli_args()
    helper = cli.load_vendored("blueprobe_ci_checks_test", ROOT / "scripts/ci_checks.py")
    root = tmp_path / "workspace"
    sha = "a" * 40
    data = b"\xff\x00line\r\n"
    source = root / ".test-deps/queryu/queryu.py"
    source.parent.mkdir(parents=True)
    source.write_bytes(data)
    seen = []

    def head(command, **kwargs):
        assert kwargs["check"] is True
        assert command.argv[-2:] == ("rev-parse", "HEAD")
        seen.append(command.argv)
        return cli.CommandResult(command.argv, 0, sha + "\n", "", True)

    def blob(command, **kwargs):
        assert command.argv[-2:] == ("show", "HEAD:queryu.py")
        seen.append(command.argv)
        return subprocess.CompletedProcess(command.argv, 0, data, b"")

    monkeypatch.setattr(cli, "run_command", head)
    monkeypatch.setattr(cli, "run_command_bytes", blob)
    assert helper.cmd_verify_checkouts(root, aoi_sha=sha, lab_sha=sha, queryu_sha=sha) == 0
    assert len(seen) == 4
    source.write_bytes(b"\xfe\x00line\n")
    with pytest.raises(SystemExit):
        helper.cmd_verify_checkouts(root, aoi_sha=sha, lab_sha=sha, queryu_sha=sha)
    seen.clear()
    with pytest.raises(SystemExit):
        helper.cmd_verify_checkouts(root, aoi_sha="b" * 40, lab_sha=sha, queryu_sha=sha)
    assert len(seen) == 1
    seen.clear()
    with pytest.raises(SystemExit):
        helper.cmd_verify_checkouts(root, aoi_sha=sha, lab_sha="b" * 40, queryu_sha=sha)
    assert len(seen) == 2
    for bad_sha in ("", "b" * 40):
        seen.clear()
        with pytest.raises(SystemExit):
            helper.cmd_verify_checkouts(root, aoi_sha=sha, lab_sha=sha, queryu_sha=bad_sha)
        assert len(seen) == 3


def test_aoi_resolver_checkout_follows_main_and_precedes_resolution():
    job = fleet.workflow_job(ROOT, "resolve-vendor")
    assert "repository: myon-bioinformatics/gh_identity" in job
    assert "repository: myon-bioinformatics/gh_identity\n          ref: main" in job
    assert "GH_TOKEN: ${{ github.token }}" in job
    assert job.index("Check out gh_identity resolver") < job.index("Resolve Aoi ref")
    assert 'python3 -S .test-deps/gh-identity/gh_identity.py repo-identity myon-bioinformatics/Aoi --expected-id 1402862784 --expected-branch main --head-only --github-output "$GITHUB_OUTPUT"' in job


def test_full_schedule_lanes_use_one_synchronized_checkout_and_dependency_resolution():
    for name in ("resolve-vendor", "test", "python-result-parity"):
        job = fleet.workflow_job(ROOT, name)
        assert "needs.follow-main.result == 'success'" in job
        assert "github.event.schedule == '0 7 * * *'" in job
        assert "ref: ${{ github.event_name != 'schedule' && github.sha || needs.follow-main.outputs.result-commit-sha }}" in job
        assert "steps.checkout.outputs.commit != needs.follow-main.outputs.result-commit-sha" in job
        assert "EXPECTED_TREE: ${{ needs.follow-main.outputs.result-tree-sha }}" in job
        assert "git diff --exit-code" in job
    resolve = fleet.workflow_job(ROOT, "resolve-vendor")
    assert "queryu_sha: ${{ steps.queryu.outputs.sha }}" in resolve
    assert "repo-identity myon-bioinformatics/QueRyu --expected-id 1423051557" in resolve
    test = fleet.workflow_job(ROOT, "test")
    assert "repository: myon-bioinformatics/QueRyu\n          ref: ${{ needs.resolve-vendor.outputs.queryu_sha }}" in test
    assert '--queryu-sha "${{ needs.resolve-vendor.outputs.queryu_sha }}"' in test
    collector = fleet.workflow_job(ROOT, "failure-identity")
    assert "commit-sha: ${{ github.event_name == 'schedule' && needs.follow-main.outputs.result-commit-sha" in collector

    lint = fleet.workflow_job(ROOT, "actionlint", "ci.yml")
    assert "needs: [resolve-vendor, follow-main]" in lint
    assert "needs.resolve-vendor.result == 'success'" in lint
    assert "github.event_name != 'schedule' && needs.resolve-vendor.outputs.workflow_changed == 'true'" in lint
    assert "github.event.schedule == '0 7 * * *' && needs.follow-main.result == 'success'" in lint
    assert "require-synchronized-checkout: ${{ github.event_name == 'schedule' }}" in lint
    for kind in ("commit", "tree"):
        assert f"checkout-{kind}-sha: ${{{{ github.event_name == 'schedule' && needs.follow-main.outputs.result-{kind}-sha || '' }}}}" in lint
