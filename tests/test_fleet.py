"""🌐 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): locks, parent pins, action pins, Node entry, benchmark guard.

旧 test_nagoyaction_parent_workflow_pins.py・test_nagoyaction_node_entry.py・test_benchmark_optimization_guard.py をここにまとめた。
検査の本体は親の fleet_check.py。ここに残すのは NagoyAction の期待値（pin・ケース・文言）だけ。
"""
import sys
import json, unittest
from pathlib import Path

import pytest


from nagoyalib import load_cli_args


ROOT = Path(__file__).resolve().parents[1]
# Aoi は子を全部 1 回の pytest で回す。トップの vendor パッケージは子どうしでぶつかるので、ファイルの場所から固有の名前で読む。
fleet = load_cli_args().load_vendored("nagoyaction_fleet_check", ROOT / "vendor/fleet_check.py")

AOI = "myon-bioinformatics/Aoi"
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
ACCEPTED = {
    "vendor/fleet_check.py",
    "vendor/cli_args.py",
    "vendor/cli_args-LICENSE",
}  # 🔁 locked destinations; they follow main
TOOL, ENV_VAR = "nagoyaction.py", "NAGOYACTION_PYTHON"
CASES = [
    {"id": "help", "args": ["--help"], "rc": 0},
    {"id": "bogus", "args": ["--bogus"], "rc": 2},
    {"id": "show", "args": ["show", "pipelines/inbox.toml"], "rc": 0},
    {"id": "dry-run", "args": ["run", "pipelines/inbox.toml", "--dry-run", "--offline"], "rc": 0},
    {"id": "missing-pipeline", "args": ["show", "no-such.toml"], "rc": 2},
    {"id": "missing-pipeline-json", "args": ["--json", "show", "no-such.toml"], "rc": 2},
]
needs_node = pytest.mark.skipif(fleet.node() is None, reason="Node 26+ not available (set NODE)")


# ==== vendor lock: bytes and commits (fleet.check_lock); where each file comes from stays here

def test_ci_and_tests_share_the_locked_cli_args_provider():
    from unittest.mock import patch

    provider = load_cli_args()
    helper = provider.load_vendored("nagoyaction_ci_helper_test", ROOT / "scripts/ci_checks.py")
    assert helper.load_cli_args() is provider
    with patch.object(provider, "load_vendored", wraps=provider.load_vendored) as delegate:
        assert provider.load_vendored("nagoyaction_fleet_check", ROOT / "vendor/fleet_check.py") is fleet
        delegate.assert_called_once_with("nagoyaction_fleet_check", ROOT / "vendor/fleet_check.py")


def test_vendor_lock_matches_checked_in_bytes_and_accepted_commits():
    sources = {
        "vendor/aoi-LICENSE": (AOI, "LICENSE"),
        "vendor/py_launch.cjs": (AOI, "vendor/py_launch.cjs"),
        "vendor/fleet_check.py": (fleet.PARENT, "fleet_check.py"),
        "vendor/cli_args.py": ("myon-bioinformatics/cli_args", "cli_args.py"),
        "vendor/cli_args-LICENSE": ("myon-bioinformatics/cli_args", "LICENSE"),
        "vendor/gh_identity.py": ("myon-bioinformatics/gh_identity", "gh_identity.py"),
        "vendor/gh_identity-LICENSE": ("myon-bioinformatics/gh_identity", "LICENSE"),
        "vendor/queryu.py": ("myon-bioinformatics/QueRyu", "queryu.py"),
        "vendor/QueRyu-LICENSE": ("myon-bioinformatics/QueRyu", "LICENSE"),
        "vendor/cacherecycle.py": ("myon-bioinformatics/CaChereCyCle", "cacherecycle.py"),
        "vendor/CaChereCyCle-LICENSE": ("myon-bioinformatics/CaChereCyCle", "LICENSE"),
    }
    rows = fleet.check_lock(ROOT, sources=sources)
    assert set(rows) == set(sources)  # no row from any other repository either
    launcher = rows["vendor/py_launch.cjs"]["commit"]
    assert rows["vendor/aoi-LICENSE"]["commit"] == launcher
    for source, license_path in (
        ("vendor/gh_identity.py", "vendor/gh_identity-LICENSE"),
        ("vendor/queryu.py", "vendor/QueRyu-LICENSE"),
        ("vendor/cacherecycle.py", "vendor/CaChereCyCle-LICENSE"),
    ):
        assert rows[source]["commit"] == rows[license_path]["commit"]
    assert (ROOT / "vendor/aoi-LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()
    assert not (ROOT / "vendor/uv_tool_build.py").exists()  # 📦 the root pyproject.toml is the uv tool (uv tool install .)


# ==== parent pins: local rollout contract; adopted vendor locks are deliberately independent

def test_parent_workflow_references_use_reviewed_rollout_commit():
    pins = fleet.parent_refs(ROOT)
    assert pins, "shared parent references must remain observable"
    assert set(pins) == {PARENT_WORKFLOW_PIN}, pins


# ==== action pins: full SHA + version comment on every uses: (fleet.check_actions); the reviewed pins stay here

def test_every_action_is_pinned_to_its_reviewed_commit():
    pins = {
        "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
        "actions/setup-node": "8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0",
        "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
        "astral-sh/setup-uv": "36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2",
    }
    assert {action for action, _, version in fleet.check_actions(ROOT, pins=pins) if version} == set(pins)


# ==== Node entry: the vendored shared py_launch.cjs, called directly (no per-tool wrapper)

def test_ci_requires_node_for_node_entry_parity():
    # The test job must set up Node 26 before running its pytest suite. The separate local-ci job
    # deliberately samples the stdlib-only runner; fleet.node() fails in the Actions "test" job when Node 26+ is missing.
    job = fleet.workflow_job(ROOT, "test")
    assert "actions/setup-node@" in job
    assert "node-version: '26'" in job
    assert "node_major=" not in job
    assert "enforce-rfp: true" in fleet.workflow_job(ROOT, "actionlint")


def test_no_per_tool_wrapper_and_readme_documents_the_direct_command():
    assert not (ROOT / "nagoyaction.cjs").exists()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"node vendor/py_launch.cjs --env-var {ENV_VAR} -- {TOOL}" in readme
    pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["engines"]["node"] == ">=26"


@needs_node
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_node_matches_python(case):
    via_node, via_python = fleet.node_parity(ROOT, TOOL, ENV_VAR, *case["args"])
    assert via_python[0] == case["rc"]
    assert via_node == via_python


@needs_node
def test_vendored_launcher_keeps_its_contract():
    fleet.launcher_contract(ROOT, ENV_VAR)


# ==== benchmark guard: parity guards must execute without requiring git history, even under -O

class OptimizedBenchmarkTests(unittest.TestCase):
    def test_mismatch_stops_without_success_json(self):
        patch = ("g['subprocess'].check_output = lambda *a, **kw: b'def check_local(*a, **kw): return [1]'\n"
                 "g['linkcheck'].check_local = lambda *a, **kw: []")
        for optimized in (False, True):
            with self.subTest(optimized=optimized):
                result = fleet.run_main(ROOT, "scripts/benchmark_link_case_index.py", patch, optimized=optimized, timeout=30)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("link report mismatch", result.stderr)
                self.assertEqual(result.stdout, "")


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


class SharedFailureHandoffTests(unittest.TestCase):
    def test_all_ci_prerequisites_reach_parent_collector(self):
        with self.subTest(collector="failure-identity"):
            job = fleet.workflow_job(ROOT, "failure-identity", "ci.yml")
            self.assertIn("needs: [rfp-contract, real-local-forge, changes, resolve-vendor, vendor-aoi, test, polars-min, actionlint, local-ci, python-result-parity]", job)
            self.assertIn("if: ${{ !cancelled() && (needs.changes.outputs.product_changed == 'true' || github.event_name == 'schedule' || contains(needs.*.result, 'failure')) }}", job)
            self.assertIn("producer-failed: ${{ contains(needs.*.result, 'failure') }}", job)
            self.assertIn("reusable-junit-identity.yml@main", job)
            self.assertIn("contents: read", job)
            self.assertIn("actions: read", job)
            self.assertNotIn(": write", job)
            for version in ("3.12", "3.15"):
                self.assertIn(f"junit-role-py{version}/role-tests.xml", job)

    def test_role_contract_runs_once_with_native_evidence_after_independent_failure(self):
        job = fleet.workflow_job(ROOT, "rfp-contract", "ci.yml")
        self.assertEqual(job.count("tests/test_role_tests.py --junitxml=reports/role-tests.xml"), 1)
        self.assertNotIn("-p test_role_tests.py", job)
        self.assertIn("id: rfp_python", job)
        self.assertIn("if: ${{ !cancelled() && steps.rfp_python.outcome == 'success' }}", job)
        self.assertIn("path: reports/role-tests.xml", job)
        self.assertIn("name: junit-role-py${{ matrix.python }}", job)
        self.assertNotIn("continue-on-error: true", job)


def test_ci_checkout_and_overlay_use_one_verified_git_provider(tmp_path, monkeypatch):
    provider = load_cli_args()
    helper = provider.load_vendored("nagoyaction_ci_helper_test", ROOT / "scripts/ci_checks.py")
    identity = provider.load_vendored("nagoyaction_ci_gh_identity", ROOT / "vendor/gh_identity.py")
    assert helper.ghi is identity
    expected = "a" * 40
    calls = []
    monkeypatch.setattr(identity, "checkout_sha", lambda path: calls.append(path) or expected)
    helper._verify_aoi_sha(tmp_path, expected, strict=True)
    assert calls == [tmp_path]
    with pytest.raises(SystemExit):
        helper._verify_aoi_sha(tmp_path, "b" * 40, strict=True)
    def missing(path):
        raise identity.GitInspectionError("unverified checkout")
    monkeypatch.setattr(identity, "checkout_sha", missing)
    with pytest.raises(SystemExit, match="failed to read Aoi HEAD"):
        helper._verify_aoi_sha(tmp_path, expected, strict=False)


def test_vendor_check_never_accepts_missing_exit_status(tmp_path, monkeypatch):
    from argparse import Namespace
    from types import SimpleNamespace
    provider = load_cli_args()
    helper = provider.load_vendored("nagoyaction_ci_helper_test", ROOT / "scripts/ci_checks.py")
    monkeypatch.setattr(helper, "_verify_aoi_sha", lambda *args, **kwargs: None)
    statuses = iter((0, None))
    monkeypatch.setattr(provider, "run_command", lambda *args, **kwargs:
                        SimpleNamespace(returncode=next(statuses)))
    assert helper._cmd_verify_vendor_aoi(Namespace(aoi=str(tmp_path),
        expected_sha="a" * 40, strict=True, repo_id="1402862784")) == 1


def test_all_aoi_checkout_jobs_use_the_same_resolved_main_sha():
    expected = "${{ needs.resolve-vendor.outputs.sha }}"
    for name in ("vendor-aoi", "test", "polars-min"):
        job = fleet.workflow_job(ROOT, name, "ci.yml")
        assert "resolve-vendor" in job.split("steps:", 1)[0]
        assert f"repository: {AOI}\n          ref: {expected}" in job
        checks = [line for line in job.splitlines()
                  if "scripts/ci_checks.py verify-vendor-aoi" in line
                  or "scripts/ci_checks.py check-aoi-checkout" in line]
        assert len(checks) == 1
        assert f'--expected-sha "{expected}"' in checks[0]
