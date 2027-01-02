"""🌐 Fleet contracts through the parent's shared checks (vendor/fleet_check.py): locks, parent pins, action pins, Node entry, benchmark guard.
検査の本体は親の fleet_check.py。ここに残すのは NagoyAction の期待値（pin・ケース・文言）だけ。
"""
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
        "vendor/aoi/scripts/shrink_module.py": (AOI, "scripts/shrink_module.py"),
        "vendor/aoi/scripts/shrink_polars.py": (AOI, "scripts/shrink_polars.py"),
        "vendor/aoi/shrink/polars_min.py": (fleet.PARENT, "tools/polars_min.py"),
        "vendor/py_launch.cjs": (fleet.PARENT, "tools/py_launch.cjs"),
        "vendor/fleet_check.py": (fleet.PARENT, "tools/fleet_check.py"),
        "AGENTS.md": (fleet.PARENT, "templates/agents/NagoyAction.md"),
        "vendor/cli_args.py": ("myon-bioinformatics/cli_args", "cli_args.py"),
        "vendor/cli_args-LICENSE": ("myon-bioinformatics/cli_args", "LICENSE"),
        "vendor/gh_identity.py": ("myon-bioinformatics/gh_identity", "gh_identity.py"),
        "vendor/gh_identity-LICENSE": ("myon-bioinformatics/gh_identity", "LICENSE"),
        "vendor/queryu.py": ("myon-bioinformatics/QueRyu", "queryu.py"),
        "vendor/QueRyu-LICENSE": ("myon-bioinformatics/QueRyu", "LICENSE"),
        "vendor/makimonolib/_cacherecycle.py": ("myon-bioinformatics/CaChereCyCle", "cccc.py"),
        "vendor/CaChereCyCle-LICENSE": ("myon-bioinformatics/CaChereCyCle", "LICENSE"),
        "vendor/makimonolib/__init__.py": ("myon-bioinformatics/MAKIMONO", "makimonolib/__init__.py"),
        "vendor/makimonolib/model_runtime.py": ("myon-bioinformatics/MAKIMONO", "makimonolib/model_runtime.py"),
        "vendor/makimonolib/model_prepare.py": ("myon-bioinformatics/MAKIMONO", "makimonolib/model_prepare.py"),
        "vendor/MAKIMONO-LICENSE": ("myon-bioinformatics/MAKIMONO", "LICENSE"),
        "vendor/yourself.py": ("myon-bioinformatics/yourself", "yourself.py"),
        "vendor/yourself-LICENSE": ("myon-bioinformatics/yourself", "LICENSE"),
        "vendor/ironlib/json_structure.py": ("myon-bioinformatics/Ironmate", "ironlib/json_structure.py"),  # 📜 TOON
        "vendor/Ironmate-LICENSE": ("myon-bioinformatics/Ironmate", "LICENSE"),
        **{f"vendor/toon_format/{name}": ("toon-format/toon-python", ("" if name == "LICENSE" else "src/toon_format/") + name)
           for name in ("__init__.py", "_api.py", "_decoder.py", "_encoder.py", "_errors.py", "_text.py", "LICENSE")},
    }
    rows = fleet.check_lock(ROOT, sources=sources)
    assert set(rows) == set(sources)  # no row from any other repository either
    for source, license_path in (
        ("vendor/gh_identity.py", "vendor/gh_identity-LICENSE"),
        ("vendor/queryu.py", "vendor/QueRyu-LICENSE"),
        ("vendor/makimonolib/_cacherecycle.py", "vendor/CaChereCyCle-LICENSE"),
        ("vendor/makimonolib/__init__.py", "vendor/MAKIMONO-LICENSE"),
        ("vendor/makimonolib/model_runtime.py", "vendor/MAKIMONO-LICENSE"),
        ("vendor/makimonolib/model_prepare.py", "vendor/MAKIMONO-LICENSE"),
        ("vendor/yourself.py", "vendor/yourself-LICENSE"),
        ("vendor/ironlib/json_structure.py", "vendor/Ironmate-LICENSE"),
        ("vendor/toon_format/__init__.py", "vendor/toon_format/LICENSE"),
    ):
        assert rows[source]["commit"] == rows[license_path]["commit"]
    assert (ROOT / "vendor/aoi-LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()


def test_every_vendor_locked_destination_is_text_pinned():
    # 🪟 A Windows checkout must not CRLF-rewrite a digest-pinned vendor copy:
    # every vendor.lock.json destination is covered by a `-text` rule in
    # .gitattributes, the ones outside vendor/ included.
    import fnmatch, json
    rules = [line.split() for line in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.startswith("#")]
    patterns = [pattern for pattern, *attrs in rules if "-text" in attrs]
    destinations = [entry["destination"] for entry in
                    json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]]
    uncovered = [path for path in destinations
                 if not any(fnmatch.fnmatch(path, pattern)
                            or fnmatch.fnmatch(path, pattern.removesuffix("/**") + "/*")
                            for pattern in patterns)]
    assert uncovered == [], uncovered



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
    assert "node-version: '26.15.1'" in job
    assert "node_major=" not in job
    assert "enforce-rfp: true" in fleet.workflow_job(ROOT, "actionlint")


def test_no_per_tool_wrapper_and_readme_documents_the_direct_command():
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
        fleet.check_imports(fleet.repo_root(__file__), "*.py")

    def test_no_top_level_vendor_package_imports(self):
        assert fleet.check_no_vendor_package_imports(ROOT) == []


class SharedFailureHandoffTests(unittest.TestCase):
    def test_all_ci_prerequisites_reach_parent_collector(self):
        with self.subTest(collector="failure-identity"):
            job = fleet.workflow_job(ROOT, "failure-identity", "ci.yml")
            self.assertIn("needs: [rfp-contract, real-local-forge, changes, resolve-vendor, test, polars-min, actionlint, local-ci, python-result-parity, heartbeat, follow-main]", job)
            self.assertIn("if: ${{ !cancelled() && (((github.event_name != 'schedule' || (github.event.schedule == '30 7 * * *' && needs.follow-main.result == 'success')) && (needs.changes.outputs.product_changed == 'true' || github.event_name == 'schedule') && github.event.schedule != '30 0-6,8-23 * * *') || contains(needs.*.result, 'failure')) }}", job)
            self.assertIn("producer-failed: ${{ contains(needs.*.result, 'failure') }}", job)
            self.assertIn("reusable-junit-identity.yml@main", job)
            self.assertIn("contents: read", job)
            self.assertIn("actions: read", job)
            self.assertNotIn(": write", job)
            for version in ("3.12", "3.15"):
                for report in ("role-tests", "rfp-workflow", "parallel"):
                    self.assertIn(f"junit-role-py{version}/{report}.xml", job)

    def test_daily_heartbeat_reuses_the_parent_in_plan_only_mode(self):
        job = fleet.workflow_job(ROOT, "heartbeat", "ci.yml")
        self.assertIn("if: github.event_name == 'schedule' && github.event.schedule == '30 7 * * *'", job)
        self.assertIn("reusable-repo-heartbeat.yml@main", job)
        self.assertIn("      write: false", job.splitlines())
        self.assertNotIn("      write: true", job.splitlines())
        self.assertIn("energy-workflow-id: 387765446", job)
        self.assertIn("energy-event: push", job)
        self.assertNotIn("needs:", job)
        self.assertNotIn("steps:", job)
        self.assertNotIn("contents: write", job)
        for permission in ("contents: read", "actions: read", "issues: write", "pull-requests: read"):
            self.assertIn(permission, job)
        collector = fleet.workflow_job(ROOT, "failure-identity", "ci.yml")
        self.assertIn("needs.heartbeat.result != 'skipped'", collector)
        self.assertIn("needs.local-ci.result != 'skipped'", collector)
        for payload in ('["localci-budget/localci-budget.json","repo-heartbeat/repo-heartbeat.json"]',
                        '["repo-heartbeat/repo-heartbeat.json"]',
                        '["localci-budget/localci-budget.json"]', "'[]'"):
            self.assertIn(payload, collector)

    def test_role_contract_runs_once_with_native_evidence_after_independent_failure(self):
        job = fleet.workflow_job(ROOT, "rfp-contract", "ci.yml")
        self.assertEqual(job.count("tests/test_role_tests.py --junitxml=reports/role-tests.xml"), 1)
        self.assertNotIn("-p test_role_tests.py", job)
        self.assertIn("id: rfp_python", job)
        self.assertIn("if: ${{ !cancelled() && steps.rfp_python.outcome == 'success' }}", job)
        for report in ("role-tests", "rfp-workflow", "parallel"):
            self.assertEqual(job.count(f"--junitxml=reports/{report}.xml"), 1)
            self.assertIn(f"reports/{report}.xml\n", job)
        self.assertNotIn("python -S -m unittest", job)  # the tests start nagoyaction.py with -S themselves
        self.assertIn("name: junit-role-py${{ matrix.python }}", job)
        self.assertNotIn("continue-on-error: true", job)


def test_ci_checkout_and_overlay_use_one_verified_git_provider(tmp_path, monkeypatch):
    provider = load_cli_args()
    helper = provider.load_vendored("nagoyaction_ci_helper_test", ROOT / "scripts/ci_checks.py")
    identity = provider.load_vendored("nagoyaction_ci_gh_identity", ROOT / "vendor/gh_identity.py")
    assert helper.ghi is identity
    expected = "a" * 40
    calls = []
    monkeypatch.setattr(identity, "checkout_sha", lambda path: calls.append(("verify", path)) or expected)
    monkeypatch.setattr(identity, "overlay_checkout", lambda root, path, name, *, write: calls.append(("overlay", root, path, name, write)))
    argv = ["overlay-aoi", "--aoi", str(tmp_path), "--expected-sha"]
    assert helper.main([*argv, expected, "--strict"]) == 0
    assert calls == [("verify", tmp_path), ("overlay", ROOT, tmp_path, "nagoyaction", True)]
    calls.clear()
    with pytest.raises(SystemExit):
        helper.main([*argv, "b" * 40, "--strict"])
    assert calls == [("verify", tmp_path)]
    def missing(path):
        raise identity.GitInspectionError("unverified checkout")
    monkeypatch.setattr(identity, "checkout_sha", missing)
    calls.clear()
    with pytest.raises(SystemExit, match="failed to read Aoi HEAD"):
        helper.main([*argv, expected])
    assert calls == []



def test_all_aoi_checkout_jobs_use_the_same_resolved_main_sha():
    expected = "${{ needs.resolve-vendor.outputs.sha }}"
    for name in ("test", "polars-min"):
        job = fleet.workflow_job(ROOT, name, "ci.yml")
        assert "resolve-vendor" in job.split("steps:", 1)[0]
        assert f"repository: {AOI}\n          ref: {expected}" in job
        checks = [line for line in job.splitlines()
                  if "scripts/ci_checks.py overlay-aoi" in line]
        assert len(checks) == 1
        assert f'--expected-sha "{expected}"' in checks[0]


def test_historical_polars_environment_receipt_is_frozen():
    """Protect the original historical measurement after consolidating its JSON."""
    import hashlib

    assert not (ROOT / "docs/polars-min-ci-environment.json").exists()
    assert not (ROOT / "docs/polars-min-ci-environment.md").exists()
    doc = (ROOT / "docs/ci-environments.md").read_text(encoding="utf-8")
    assert "## Smaller dependencies for the existing Polars comparison job\n" in doc
    assert "[smaller locked environment](docs/ci-environments.md#smaller-dependencies-for-the-existing-polars-comparison-job)" in (ROOT / "README.md").read_text(encoding="utf-8")
    marker = "### Polars historical measurement receipt\n"
    assert doc.count(marker) == 1
    _, _, rest = doc.partition(marker)
    _, opening, rest = rest.partition("\n~~~toon\n")
    evidence, closing, _ = rest.partition("\n~~~\n")
    assert opening and closing
    assert hashlib.sha256(evidence.encode("utf-8")).hexdigest() == (
        "15e61747fd299890eca1f3be9d6e80548c3ca4f269a92ffdb1fff3ce7107c266"
    )


def test_historical_nano_localci_receipt_is_frozen():
    """Keep the measured inventories and all six ordered test runs together."""
    import hashlib

    assert not (ROOT / "docs/nano-localci-measurement.json").exists()
    assert not (ROOT / "docs/nano-localci-tests.md").exists()
    doc = (ROOT / "docs/ci-environments.md").read_text(encoding="utf-8")
    assert "## Optional locked localci self-test environment\n" in doc
    assert "[optional locked pytest-only environment](docs/ci-environments.md#optional-locked-localci-self-test-environment)" in (ROOT / "README.md").read_text(encoding="utf-8")
    marker = "### Localci historical measurement receipt\n"
    assert doc.count(marker) == 1
    assert "[historical measurement receipt](#localci-historical-measurement-receipt)" in doc
    _, _, rest = doc.partition(marker)
    _, opening, rest = rest.partition("\n~~~toon\n")
    evidence, closing, _ = rest.partition("\n~~~\n")
    assert opening and closing
    assert hashlib.sha256(evidence.encode("utf-8")).hexdigest() == (
        "4ce4bc3a26f8a0e92b9f70e08cb220431c2e804e6e7bac744bd6410e690a618f"
    )


def test_project_artwork_provenance_lives_once_in_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert not (ROOT / "docs/brand/README.md").exists()
    assert readme.count("## Project artwork") == 1
    assert "docs/brand/manifest.toon" in readme
    for claim in ("cropped directly from the user-supplied project artwork sheet (2026-10-23)",
                  "same background colour (#fafafa)",
                  "A README cannot change GitHub’s browser-tab favicon",
                  "NagoyAction.icon", "NagoyAction.favicon"):
        assert claim in readme
