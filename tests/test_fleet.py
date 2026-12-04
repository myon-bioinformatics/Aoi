"""🌐 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): vendor lock, parent pins, CI jobs,
Node entries through the vendored py_launch.cjs, the launcher contract and the benchmark -O guard.

共通の検査（ロックのバイト列・親のピン・ジョブの本文・Node 26 の解決・Node と Python の一致・ランチャーの契約・
アクションのピン・vendor-dispatch の中身・ベンチマークの -O ガード）は親の vendor/fleet_check.py を呼ぶ。
ここに残すのは、このリポジトリの期待値（ピン・ツール・ケース・文言）だけ。

Node entry: `node vendor/py_launch.cjs --env-var <TOOL>_PYTHON -- sakalib/<tool>.py ARGS` (no per-tool wrapper).
"""
from __future__ import annotations
import sys
import unittest

import json
from pathlib import Path

import pytest


from sakalib import load_cli_args


ROOT = Path(__file__).resolve().parents[1]
# Aoi は子をまとめて 1 回の pytest で動かす。トップの vendor パッケージは子どうしでぶつかるので、場所から固有の名前で読む
fleet = load_cli_args().load_vendored("sakanalytics_fleet_check", ROOT / "vendor/fleet_check.py")

PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
ACCEPTED = {
    "vendor/cli_args.py",
    "vendor/py_launch.cjs",
    "vendor/fleet_check.py",
    "vendor/gh_identity.py",
    "vendor/gh_identity-LICENSE",
}  # 🔁 locked destinations; they follow main
ACTION_PINS = {
    "actions/setup-node": "8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0",
    "astral-sh/setup-uv": "2a39bcff78b189a5800d31cfcf0205c7a3e8381e # v10.4.1",
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
}
# Node 入口: ツール名 -> 本体（トップには汎用版だけ。ツールは sakalib/ にいる）。環境変数は <TOOL>_PYTHON
TOOLS = {"annual_audit": "sakalib/annual_audit.py", "synthetic_league": "sakalib/synthetic_league.py"}
CASES = [{"id": "help", "args": ["--help"], "rc": 0}, {"id": "bogus", "args": ["--bogus"], "rc": 2}]
BENCHMARK = "scripts/benchmark_neighbor_retention.py"
# GitHub Actions の test ジョブでは、Node 26 が無いと fleet.node() が AssertionError で止める（skip にしない）
NODE = fleet.node()
needs_node = pytest.mark.skipif(NODE is None, reason="Node 26+ not available (set NODE)")


def _env_var(tool: str) -> str:
    return f"{tool.upper()}_PYTHON"


# ==== vendor lock と親のピン: local rollout contract; adopted vendor locks are deliberately independent

def test_vendor_lock_matches_checked_in_bytes_and_accepted_commits():
    rows = fleet.check_lock(ROOT, sources={
        "vendor/gh_identity.py": ("myon-bioinformatics/gh_identity", "gh_identity.py"),
        "vendor/gh_identity-LICENSE": ("myon-bioinformatics/gh_identity", "LICENSE"),
    })
    assert set(rows) == ACCEPTED
    launcher = rows["vendor/py_launch.cjs"]
    assert (launcher["repository"], launcher["source"]) == ("myon-bioinformatics/Aoi", "vendor/py_launch.cjs")


def test_parent_workflow_references_use_reviewed_rollout_commit():
    refs = fleet.parent_refs(ROOT)
    live = "${{ steps.parent.outputs.sha }}"
    assert refs.count(live) == 1
    assert {ref for ref in refs if ref != live} == {PARENT_WORKFLOW_PIN}


# ==== action pins: 親の reusable workflow は 40 桁 SHA、ほかは SHA と版のコメント（ここの表と一字一句同じ）

def test_all_actions_are_pinned_to_reviewed_shas():
    used = {action for action, _sha, version in fleet.check_actions(ROOT, ACTION_PINS) if version}
    assert used == set(ACTION_PINS)


# ==== CI のジョブ: vendor-dispatch は vendor.lock.json の検証のまま、test は pytest の前に Node 26 を入れる

def test_vendor_dispatch_verifies_the_lock_behind_the_node_floor():
    job = fleet.workflow_job(ROOT, "vendor-dispatch", node_floor=26)
    assert "actions/setup-node" + AT + ACTION_PINS["actions/setup-node"] in job
    assert 'node-version: "26"' in job
    assert "scripts/ci_checks.py resolve-repo --repo myon-bioinformatics/myon-bioinformatics --repo-id 638801160 --ref refs/heads/main --heading Parent" in job
    assert "repository: myon-bioinformatics/myon-bioinformatics" in job
    assert "ref: ${{ steps.parent.outputs.sha }}" in job
    assert "sparse-checkout: pilot" in job
    assert "checkout-parent" not in job
    assert "scripts/ci_checks.py verify-vendor-dispatch --parent-dir .parent-dispatch --manifest vendor.lock.json" in job


AT = chr(64)


def test_ci_requires_node_for_node_entry_parity():
    job = fleet.workflow_job(ROOT, "test", node_floor=26)
    assert "actions/setup-node" + AT + ACTION_PINS["actions/setup-node"] in job
    assert "node-version: '26'" in job
    assert "Require supported Node in parity CI" not in job
    lint = fleet.workflow_job(ROOT, "actionlint")
    assert "enforce-rfp: true" in lint


# ==== Node entry: parity with sakalib/<tool>.py, and the vendored launcher's contract

@pytest.mark.parametrize("tool", TOOLS)
def test_no_per_tool_wrapper_and_readme_documents_the_direct_command(tool):
    assert not (ROOT / f"{tool}.cjs").exists()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"node vendor/py_launch.cjs --env-var {_env_var(tool)} -- {TOOLS[tool]}" in readme
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["engines"]["node"] == ">=26"


@needs_node
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
@pytest.mark.parametrize("tool", TOOLS)
def test_node_matches_python(tool, case):
    via_node, via_python = fleet.node_parity(ROOT, TOOLS[tool], _env_var(tool), *case["args"])
    assert via_python[0] == case["rc"]
    assert via_node == via_python


@needs_node
@pytest.mark.parametrize("tool", TOOLS)
def test_vendored_launcher_keeps_its_contract(tool):
    # 無いインタープリタは終了コード 2、argv・stdin・終了コードは -S のまま素通し、探索でも sitecustomize を読まない。
    # ライブラリの resolvePython / run / main のフラグと、両方向のシグナル（直接・繰り返し、text・JSON）も親が見る
    fleet.launcher_contract(ROOT, _env_var(tool))


# ==== -O ガード（旧 test_neighbor_retention.py の BenchmarkGuardTests）: assert を外す -O でも不一致の検査が効く

def test_benchmark_mismatch_exits_under_optimization_without_reporting_success():
    patch = ("g['subprocess'].check_output = lambda *args, **kwargs: b'def discover(rows): return {\"reference\": True}'\n"
             "g['neighbors'].discover = lambda rows: {}")
    result = fleet.run_main(ROOT, BENCHMARK, patch, optimized=True, timeout=30)
    assert result.returncode != 0, result.stdout
    assert "report mismatch" in result.stderr
    assert result.stdout == ""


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


def test_shared_failure_handoff_declarations():
    # Repository-specific expectations using the existing shared job reader.
    job = fleet.workflow_job(ROOT, "failure-identity")
    assert "    needs: [resolve-vendor, vendor-dispatch, test, actionlint, python-result-parity, follow-main]" in job
    assert "    if: ${{ !cancelled() && (needs.resolve-vendor.outputs.product_changed == 'true' || github.event_name == 'schedule' || contains(needs.*.result, 'failure')) }}" in job
    assert "      producer-failed: ${{ contains(needs.*.result, 'failure') }}" in job
    assert "      contents: read" in job
    assert "      actions: read" in job

def test_vendor_provider_is_shared_by_ci_and_tests():
    provider = load_cli_args()
    assert provider.load_vendored("sakanalytics_fleet_check", ROOT / "vendor/fleet_check.py") is fleet
    helper = provider.load_vendored("sakanalytics_ci_helper_test", ROOT / "scripts/ci_checks.py")
    assert helper.load_cli_args() is provider


def test_ci_ref_resolution_uses_canonical_identity_and_fails_closed(monkeypatch, tmp_path):
    from argparse import Namespace

    helper = load_cli_args().load_vendored("sakanalytics_ci_helper_test", ROOT / "scripts/ci_checks.py")
    sha = "a" * 40
    calls = []

    class IdentityError(Exception):
        pass

    def identity(repo, *, expected_id, expected_branch):
        calls.append((repo, expected_id, expected_branch))
        return {"head": sha}

    def reject(*args, **kwargs):
        raise IdentityError("repository_identity_mismatch")

    ghi = {
        "repo_identity": identity,
        "Error": IdentityError,
        "branch_ref": lambda repo, branch: {"exists": False, "sha": None},
        "resolve_ref": lambda repo, ref: {"sha": sha},
    }
    def load(path):
        assert Path(path) == ROOT / "vendor/gh_identity.py"
        return ghi
    monkeypatch.setattr(helper, "run_path", load)
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    args = Namespace(repo="myon-bioinformatics/Aoi", repo_id=1402862784,
                     ref="refs/heads/main", heading="Aoi")
    for bad in ("refs/tags/example", "../other", "-option", "topic", "b" * 40):
        args.ref = bad
        with pytest.raises(SystemExit):
            helper._cmd_resolve_repo(args)
        assert not output.exists()
    args.ref = "refs/heads/main"
    ghi["repo_identity"] = reject
    with pytest.raises(SystemExit):
        helper._cmd_resolve_repo(args)
    assert not output.exists()
    ghi["repo_identity"] = identity
    assert helper._cmd_resolve_repo(args) == 0
    assert calls[-1] == ("myon-bioinformatics/Aoi", 1402862784, "main")
    assert output.read_text(encoding="utf-8") == f"sha={sha}\n"
