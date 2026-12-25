"""Repository and workflow contracts: action uses, paths, vendor dispatch, DRAgoWing browser lanes and fonts, the lab lane, holdout parity, child entries and the shared tools lock.
"""

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import aoi_paths  # noqa: E402
import repo_checks  # noqa: E402
from dragowing import FONT  # noqa: E402

run_cli = aoi_paths.load_cli_args().run_cli


# ==== workflows

WORKFLOWS_ROOT = Path(__file__).resolve().parents[1]


SHA = "5fda3b95a4ea91299a34e894583c3862153e4b97"


def test_live_workflows_and_children_pass_the_nagoyaction_uses_policy():
    """The policy lives in NagoyAction (snapshot child); --nested covers every registered child."""
    done = subprocess.run([sys.executable, "-S", "nagoyaction/nagoyaction.py", "uses", "--root", ".", "--nested"],
                          cwd=WORKFLOWS_ROOT, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    heads = json.loads((WORKFLOWS_ROOT / "child-heads.json").read_text(encoding="utf-8"))["heads"]
    children = {entry["optional"]["subtree_prefix"] for entry in heads.values()}
    assert all((WORKFLOWS_ROOT / child / ".github" / "workflows").is_dir() for child in children)


def test_resolve_aoi_root_from_subproject_anchor():
    anchor = Path(__file__).resolve().parent.parent / "queryu" / "queryulib" / "ask.py"
    root = aoi_paths.resolve_aoi_root(anchor=anchor)
    assert (root / "cycles" / aoi_paths.DEFAULT_CYCLE).is_dir()


def test_aoi_root_env_overrides_inference(monkeypatch, tmp_path):
    fake = tmp_path / "fake-aoi"
    (fake / "cycles" / "c9").mkdir(parents=True)
    monkeypatch.setenv("AOI_ROOT", str(fake))
    got = aoi_paths.resolve_aoi_root(anchor=Path(__file__))
    assert got == fake.resolve()


def test_resolve_cycle_path_accepts_name_or_relative(tmp_path):
    root = tmp_path / "repo"
    (root / "cycles" / "c001-chunichi").mkdir(parents=True)
    assert aoi_paths.resolve_cycle_path(root, "c001-chunichi") == (root / "cycles" / "c001-chunichi").resolve()
    assert aoi_paths.resolve_cycle_path(root, Path("cycles/c001-chunichi")) == (root / "cycles" / "c001-chunichi").resolve()


def test_cycle_name_env(monkeypatch):
    monkeypatch.setenv("AOI_RESEARCH_CYCLE", "c9")
    assert aoi_paths.cycle_name() == "c9"
    monkeypatch.delenv("AOI_RESEARCH_CYCLE", raising=False)
    assert aoi_paths.cycle_name() == aoi_paths.DEFAULT_CYCLE


CI = WORKFLOWS_ROOT / ".github" / "workflows" / "ci.yml"


def _job(name: str, workflow: Path = CI) -> str:
    lines = workflow.read_text(encoding="utf-8").splitlines(keepends=True)
    start = lines.index(f"  {name}:\n")
    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if len(line) > 2 and line.startswith("  ") and not line.startswith("   "):
            end = index
            break
    return "".join(lines[start:end])


def test_retired_season_workflow_keeps_consumer_collection_and_six_matrix_contexts():
    """The shared CI must replace, not merely delete, the unique season gate."""
    import ci_checks
    import tomllib

    config = tomllib.loads((WORKFLOWS_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    season = "sakanalytics/tests/test_season_simulator.py"
    assert season in config["tool"]["pytest"]["ini_options"]["testpaths"]
    assert season in ci_checks.pytest_targets(WORKFLOWS_ROOT, "false", '["sakanalytics"]')
    assert season not in ci_checks.HEAVY_MODULES
    assert not CI.with_name("season-simulator.yml").exists()

    scope = _job("season-changes")
    assert "reusable-change-detection.yml@main" in scope
    assert "product_paths:" in scope
    for path in ("sakanalytics/sakalib/season*.py", "sakanalytics/npb/season*", season,
                 "scripts/ci_checks.py", ".github/workflows/season-simulator.yml",
                 ".github/workflows/ci.yml", "pyproject.toml", "uv.lock"):
        assert path in scope

    job = _job("season-test")
    assert "needs: season-changes" in job
    assert "needs.season-changes.outputs.product_changed == 'true'" in job
    assert "python: ['3.12', '3.13', '3.14']" in job and "solver: [stdlib, exact]" in job
    assert "fail-fast: false" in job
    assert "PYTHONPATH: sakanalytics" in job
    assert job.count("if: matrix.solver == 'stdlib'") == 2
    assert job.count("if: matrix.solver == 'exact'") == 2
    assert "scripts/ci_checks.py require-absent ortools" in job
    assert job.count(f"pytest -c pyproject.toml {season} -q") == 2
    assert job.count("--with-requirements sakanalytics/npb/season-requirements.txt") == 2
    assert "-m compileall -q sakanalytics/sakalib/season_simulator.py sakanalytics/sakalib/season_exact.py" in job
    assert "sakanalytics/sakalib/season_simulator.py sakanalytics/npb/season-example.toon" in job
    assert "--as-of 2022-01-01 --through 2022-01-04 --trials 100 --exact --output /tmp/season-example-output.json" in job


def test_stdlib_overlap_replay_does_not_cache_unused_packages():
    workflow = CI.with_name("stdlib-min.yml")
    lane = _job("without-polars", workflow)
    assert 'python: ["3.12", "3.15"]' in lane
    assert "enable-cache: false" in lane
    assert "save-cache:" not in lane and "prune-cache:" not in lane
    assert "uv sync" not in lane and "uv run" not in lane
    assert "python -I -S scripts/stdlib_min.py trace-drivers load_overlap" in lane
    for name in ("survey-and-trace", "without-packages"):
        job = _job(name, workflow)
        assert "enable-cache: true" in job and "uv sync --locked" in job


def test_vendor_dispatch_verifies_lock_without_recording():
    job = _job("vendor-dispatch")
    at = chr(64)
    assert f"actions/checkout{at}3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1" in job
    assert "actions/setup-python" not in job
    assert f"astral-sh/setup-uv{at}36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2" in job
    assert 'python-version: "3.15"' in job
    assert "activate-environment: true" in job
    assert "scripts/ci_checks.py resolve-parent" in job
    assert 'PARENT_REPOSITORY_ID: "638801160"' in job
    assert 'ref: ${{ steps.parent.outputs.sha }}' in job
    assert 'verify-checkout --checkout .vendor-dispatch-tools --sha "$PARENT_SHA"' in job
    assert "scripts/ci_checks.py verify-uv" in job
    assert "pilot/vendor_dispatch.py" in job and "tools/vendor_sync.py" in job
    local = "python3 -S .vendor-dispatch-tools/tools/vendor_sync.py check --manifest vendor.lock.json"
    assert local in job
    assert job.count("scripts/ci_checks.py resolve-parent") == 1
    assert job.count("verify-checkout --checkout .vendor-dispatch-tools") == 1
    assert "  vendor-lock:" not in CI.read_text()
    assert job.index("verify-checkout") < job.index(local) < job.index("astral-sh/setup-uv")
    command = "python .vendor-dispatch-tools/pilot/vendor_dispatch.py --manifest vendor.lock.json"
    assert command in job
    assert "--record" not in job
    assert "python -S .vendor-dispatch-tools/pilot/vendor_dispatch.py" not in job
    assert "needs:" not in job


def test_no_workflow_installs_a_browser_for_dragowing():
    """🖼️ DRAgoWing の SVG は DRAgoWing の static_svg が描く。Chromium の取得・起動の検査はどのワークフローにも無い。"""
    for path in sorted((WORKFLOWS_ROOT / ".github/workflows").glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        for word in ("install_ci_chromium", "DRAGOWING_REQUIRE_CHROME", "DRAGOWING_PINNED_PLOTLY_JS",
                     "observe_dragowing_startup", "dragowing_browser"):
            assert word not in text, (path.name, word)
    assert not (WORKFLOWS_ROOT / ".github/workflows/browser-startup-validation.yml").exists()


TIGHT = FONT.replace(" ", "")


def test_committed_research_reports_use_the_font():
    pages = sorted(WORKFLOWS_ROOT.glob("research/*/outputs/*.html"))
    assert pages  # 検証が空振りしない
    for path in pages:
        text = path.read_text(encoding="utf-8")
        if "Plotly.newPlot" in text:  # DRAgoWing の研究用レポート（取得した原本の HTML は対象外）
            assert f"font:16px/1.65 {TIGHT}" in text and f"family:'{FONT}'" in text, path
            assert "system-ui" not in text, path


class LabEnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.lock = {'package': [{'name': name, 'version': '1.0'}
                                for name in repo_checks.EXPECTED | repo_checks.OMITTED]}
        self.installed = [(name, '1.0') for name in repo_checks.EXPECTED]

    def test_matching_locked_environment(self):
        self.assertTrue(repo_checks.inspect_environment(self.lock, self.installed)['valid'])

    def test_missing_plugin_fails(self):
        self.assertFalse(repo_checks.inspect_environment(self.lock, [r for r in self.installed if r[0] != 'anyio'])['valid'])

    def test_newly_added_dependency_fails_even_when_locked(self):
        self.lock['package'].append({'name': 'future-runtime', 'version': '1.0'})
        self.assertFalse(repo_checks.inspect_environment(self.lock, self.installed + [('future-runtime', '1.0')])['valid'])

    def test_restored_heavy_package_fails(self):
        self.assertFalse(repo_checks.inspect_environment(self.lock, self.installed + [('numpy', '1.0')])['valid'])

    def test_unlocked_version_fails(self):
        self.installed = [(n, '2.0' if n == 'pytest' else v) for n, v in self.installed]
        self.assertFalse(repo_checks.inspect_environment(self.lock, self.installed)['valid'])

    def test_duplicate_distribution_fails(self):
        self.assertFalse(repo_checks.inspect_environment(self.lock, self.installed + [('pytest', '1.0')])['valid'])

    def test_package_name_normalization(self):
        rows = [('PyTest' if n == 'pytest' else n, v) for n, v in self.installed]
        self.assertTrue(repo_checks.inspect_environment(self.lock, rows)['valid'])

    def test_removed_lock_omission_requires_review(self):
        self.lock['package'] = [p for p in self.lock['package'] if p['name'] != 'numpy']
        self.assertFalse(repo_checks.inspect_environment(self.lock, self.installed)['valid'])

    def _run_cli(self, platform, python_version):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            lock_path = root / 'uv.lock'
            lock_path.write_text(''.join(
                f'[[package]]\nname = "{p["name"]}"\nversion = "{p["version"]}"\n'
                for p in self.lock['package']))
            output = root / 'evidence' / 'inventory.json'
            distributions = [SimpleNamespace(metadata={'Name': n}, version=v)
                             for n, v in self.installed]
            with patch.object(repo_checks.metadata, 'distributions', return_value=distributions), \
                 patch.object(repo_checks.sys, 'platform', platform), \
                 patch.object(repo_checks.sys, 'version_info', python_version), \
                 patch.object(repo_checks.sys, 'prefix', str(root / 'environment')), \
                 contextlib.redirect_stdout(io.StringIO()):
                status = repo_checks.lab_nano_environment(['--lock', str(lock_path), '--output', str(output)])
            return status, json.loads(output.read_text())

    def test_cli_writes_success_evidence(self):
        status, report = self._run_cli('linux', (3, 15))
        self.assertEqual(status, 0)
        self.assertTrue(report['valid'])
        self.assertEqual(len(report['lock_sha256']), 64)
        self.assertEqual(report['environment_regular_file_bytes'], 0)

    def test_cli_rejects_unreviewed_runtime_with_evidence(self):
        for platform, version in [('darwin', (3, 15)), ('linux', (3, 14))]:
            with self.subTest(platform=platform, version=version):
                status, report = self._run_cli(platform, version)
                self.assertEqual(status, 1)
                self.assertFalse(report['valid'])
                self.assertTrue(report['errors'])

    def test_workflow_locks_once_then_runs_without_resync(self):
        text = (WORKFLOWS_ROOT / '.github/workflows/ci.yml').read_text()
        lane = text.split('  lab-integration:', 1)[1].split('  failure-identity:', 1)[0]
        omitted = re.findall(r'--no-install-package ([\w-]+)', lane)
        self.assertEqual(set(omitted), repo_checks.OMITTED)
        self.assertEqual(len(omitted), len(repo_checks.OMITTED))
        self.assertEqual(lane.count('uv sync --locked --python 3.15'), 1)
        self.assertEqual(lane.count('uv run --locked --no-sync --python 3.15'), 1)
        self.assertIn('scripts/ci_checks.py pytest-junit', lane)
        self.assertIn('--serial', lane)
        self.assertNotIn('-c pyproject.toml', lane)
        self.assertIn('-p xdist', (WORKFLOWS_ROOT / 'scripts/ci_checks.py').read_text())
        self.assertNotIn('uv run --locked --python', lane)
        self.assertIn('--require-blueprobe-lab-integration', lane)
        for node in ('test_optional_real_lab_extractor_reuses_all_calendar_rows',
                     'test_real_saved_npb_fixture_coverage_and_css',
                     'test_real_saved_stylesheet_relocation_and_stale_references',
                     'test_verified_cache_real_lab_snapshot_replay'):
            self.assertIn('::' + node, lane)
        self.assertIn('scripts/repo_checks.py lab_nano_environment --output', lane)
        self.assertIn('uv pip check --offline', lane)
        self.assertLess(lane.index('uv sync'), lane.index('repo_checks.py lab_nano_environment'))
        self.assertLess(lane.index('repo_checks.py lab_nano_environment'), lane.index('uv run'))
        self.assertIn('timeout-minutes: 10', lane)
        self.assertEqual(len(re.findall(r'(?m)^ +AOI_LAB_SHA:', text)), 1)
        self.assertRegex(text, r'(?m)^  AOI_LAB_SHA: [0-9a-f]{40}(?: +#.*)?$')
        self.assertIn('repository: myon-bioinformatics/MAKIMONO\n          ref: ${{ env.AOI_LAB_SHA }}\n', lane)
        self.assertIn('AOI_LAB_SOURCE_ROOT: ${{ github.workspace }}/.test-deps/lab\n', lane)
        self.assertIn('PYTHONPATH: ${{ github.workspace }}/queryu:${{ github.workspace }}/.test-deps/lab\n', lane)
        self.assertNotIn('.test-deps/lab/src', lane)
        self.assertNotIn('verify-lab', lane)
        verify = 'scripts/ci_checks.py verify-checkout --checkout .test-deps/lab --sha "$AOI_LAB_SHA"\n'
        self.assertLess(lane.index(verify), lane.index('uv sync'))
        self.assertIn('if-no-files-found: error', lane)


def test_lab_junit_command_keeps_the_blueprobe_gate_node_ids(tmp_path):
    import ci_checks

    node = 'blueprobe/tests/test_blueprobe_html_source.py::test_optional_real_lab_extractor_reuses_all_calendar_rows'
    command = ci_checks.pytest_command(
        tmp_path / 'lab.xml', ['--collect-only', node], serial=True, config=None)
    assert '-c' not in command
    assert '-n' not in command
    collected = subprocess.run(
        command, cwd=WORKFLOWS_ROOT, check=True, capture_output=True, text=True)
    assert 'tests/test_blueprobe_html_source.py::test_optional_real_lab_extractor_reuses_all_calendar_rows' in collected.stdout
    assert 'blueprobe/tests/test_blueprobe_html_source.py::' not in collected.stdout
    forced = subprocess.run(
        [*command[:3], '-c', 'pyproject.toml', *command[3:]],
        cwd=WORKFLOWS_ROOT, check=True, capture_output=True, text=True)
    assert 'blueprobe/tests/test_blueprobe_html_source.py::test_optional_real_lab_extractor_reuses_all_calendar_rows' in forced.stdout


def test_junit_identity_labels_the_event_commit_checked_out_by_all_producers():
    workflow = (WORKFLOWS_ROOT / '.github/workflows/ci.yml').read_text()
    jobs = dict(re.findall(r'^  ([a-z][\w-]*):\n(.*?)(?=^  [a-z][\w-]*:\n|\Z)',
                           workflow, flags=re.MULTILINE | re.DOTALL))
    collector = jobs['failure-identity']
    _assert_aoi_repair_handoff(collector)
    assert re.findall(r'^      commit-sha: (.+)$', collector, re.MULTILINE) == ['${{ github.sha }}']
    assert '\'["junit-py3.15/pytest-3.15.xml"{0}{1}{2}]\'' in collector
    # Conditional producers contribute their exact report paths when selected.
    import ci_checks
    heavy_reports = ''.join(f',"junit-py3.15-heavy/pytest-3.15-heavy-{Path(module).stem}.xml"'
                            for module in ci_checks.HEAVY_MODULES)
    assert f"needs.changes.outputs.run_all != 'false' && '{heavy_reports}' || ''" in collector
    assert 'junit-py3.15-heavy/pytest-3.15-heavy.xml' not in collector
    assert ("needs.lab-integration.result != 'skipped' && "
            "',\"junit-lab-integration-py3.15/lab-integration-3.15.xml\"' || ''") in collector
    assert not re.search(r'junit-py3\.1[1-4]/', collector)
    for producer in ('test', 'lab-integration', 'vacuum-real-integration'):
        assert 'if-no-files-found: error' in jobs[producer]
        # The first checkout is the tested repository; later external
        # fixture/provider checkouts must not determine the report SHA.
        checkout = re.search(r'^      - uses: actions/checkout@.*\n((?:        .*\n)*)',
                             jobs[producer], re.MULTILINE)
        assert checkout is not None
        assert not re.search(r'^          (?:ref|repository|path):', checkout[1], re.MULTILINE)


def test_main_python_lane_selects_diff_suites_and_compares_older_commands():
    job = _job('test')
    assert 'name: pytest (Python 3.15, ${{ matrix.lane }})' in job
    # One full run, two runners: both lanes keep their own raw JUnit and the heavy lane never runs a subset.
    assert ("        include:\n          - lane: main\n            suffix: ''\n"
            "          - lane: heavy\n            suffix: '-heavy'\n") in job
    assert 'fail-fast: false' in job
    ran = "matrix.lane == 'main' || needs.changes.outputs.run_all != 'false'"
    assert f"      - name: Test with JUnit\n        if: {ran}\n" in job
    assert f"      - name: Preserve raw JUnit\n        if: ${{{{ always() && ({ran}) }}}}\n" in job
    assert ('          name: junit-py3.15${{ matrix.suffix }}\n'
            "          path: ${{ matrix.lane == 'heavy' && 'build/test-results/pytest-3.15-heavy-*.xml' "
            "|| 'build/test-results/pytest-3.15.xml' }}\n"
            '          if-no-files-found: error\n') in job
    # Every other full-run check stays once, in the main lane.
    conditions = re.findall(r"^        if: (.+)$", job, re.MULTILINE)
    provider_gate = "matrix.lane == 'main'"
    # 🐺🎭 The gate and its evidence follow the sentinel's facts on either lane, not the lane or the diff.
    observed = "${{ !cancelled() && hashFiles('build/sentinel/sentinel-facts.json') != '' }}"
    assert len(conditions) == 14 and sum(ran in condition for condition in conditions) == 2
    assert conditions.count(provider_gate) == 1 and conditions.count(observed) == 2
    assert all(condition.startswith("matrix.lane == 'main' && ") for condition in conditions
               if ran not in condition and condition not in (provider_gate, observed))
    # Aoi's Akita tests also run on selected main-lane changes; stage the
    # pinned provider once before pytest, not on the heavy runner.
    provider_step = "      - name: Check out the pinned ONTO graph provider for Akita integration"
    assert provider_step + "\n        if: " + provider_gate + "\n" in job
    assert job.index(provider_step) < job.index("      - name: Test with JUnit")
    assert "AOI_AKITA_ONTO_ROOT: ${{ github.workspace }}/.test-deps/akita-onto" in job
    assert 'python-version: "3.15"' in job
    assert 'matrix.python' not in job
    assert 'needs.changes.outputs.run_all' in job
    assert 'needs.changes.outputs.selected_suites' in job
    assert ('scripts/ci_checks.py pytest --lane ${{ matrix.lane }} '
            '--junitxml=build/test-results/pytest-3.15${{ matrix.suffix }}.xml') in job
    assert job.count('compare-python-results@main') == 4
    assert job.count("candidate-versions: '3.12 3.13 3.14'") == 4
    assert 'enforce-rfp: true' in _job('actionlint')
    assert 'node -e' not in job
    assert 'scripts/ci_checks.py node-floor' in job
    assert 'apt-get' not in job
    # Real NumPy (with its own BLAS) replaces numpy_min: no native LAPACK lane or apt installer.
    for retired in ('nano_apt', 'native-platform', 'native-paths', 'verify-backend', 'NUMPY_MIN', 'QUERYU_EXPECT_BACKEND'):
        assert retired not in job
    assert not (WORKFLOWS_ROOT / 'ci/apt-native.txt').exists()


def test_holdout_job_provisions_node_before_parity_tests():
    workflow = (Path(__file__).resolve().parents[1] /
                '.github/workflows/littlebit-holdout-drift.yml').read_text()
    job = workflow.split('\n  provenance:\n', 1)[1]
    setup = job.index('uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce')
    version = job.index("node-version: '26.15.1'", setup)
    guard = job.index('run: python -S scripts/ci_checks.py node-floor', version)
    suite = job.index('uv run --locked --python 3.14.8 python scripts/ci_checks.py pytest-junit')
    assert job.count("uses: actions/setup-node@") == 1
    assert setup < version < guard < suite
    assert '-c pyproject.toml -s pythdragoras/tests -k littlebit' in job[suite:]
    # Provisioning Node must not weaken the independent provenance guard.
    assert 'HOLDOUT_SOURCE_PROVENANCE:' not in job


# ═══ · child entries through aoi.py ══════════════════════════════════════════════════════════════════════
# `python aoi.py <name>` runs the child's same-named single file. AOI_ROOT and only that child's
# sibling directories come from aoi.py (appended after the caller's PYTHONPATH).

CHILDREN = ("blueprobe", "queryu", "nagoyaction", "sakanalytics", "pythdragoras", "dragowing")


class ChildEntriesThroughAoiTest(unittest.TestCase):
    def _root(self, temp: str) -> Path:
        root = Path(temp) / "aoi"
        root.mkdir()
        for name in ("aoi.py", "aoi_paths.py", "pyproject.toml"):
            shutil.copy2(WORKFLOWS_ROOT / name, root / name)
        runner = Path("vendor/cli_args.py")
        (root / runner).parent.mkdir()
        shutil.copy2(WORKFLOWS_ROOT / runner, root / runner)
        return root

    def test_forwards_argv_cwd_exit_code_and_the_sibling_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self._root(temp)
            work = Path(temp) / "work"
            work.mkdir()
            for name in CHILDREN:
                with self.subTest(child=name):
                    target = root / name / f"{name}.py"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text('import json, os, sys\nprint(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(), "AOI_ROOT": os.environ.get("AOI_ROOT"), "PYTHONPATH": os.environ.get("PYTHONPATH", ""), "path0": sys.path[0]}))\nsys.exit(7)\n')
                    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "PYTHONSAFEPATH")}
                    result = run_cli(root / "aoi.py", name, "x y", "--option", cwd=work, env=env)
                    self.assertEqual(result.returncode, 7, result.stderr)
                    seen = json.loads(result.stdout)
                    self.assertEqual((seen["args"], seen["cwd"], seen["AOI_ROOT"]), (["x y", "--option"], str(work), str(root.resolve())))
                    import aoi
                    expect = [str((root / rel).resolve()) for rel in aoi.SIBLINGS[name]]
                    got = [entry for entry in seen["PYTHONPATH"].split(os.pathsep) if entry]
                    self.assertEqual(got, expect)
                    # Aoi 直下は NagoyAction にだけ渡す（annual_scope と aoi_npb が根のファイル）
                    self.assertEqual(str(root.resolve()) in got, name == "nagoyaction")
                    dragowing_root = root / "dragowing"
                    self.assertEqual(str(dragowing_root.resolve()) in got, name == "dragowing")
                    self.assertNotIn(str((dragowing_root / "dragolib").resolve()), got)
                    self.assertEqual(seen["path0"], str((root / name).resolve()))

    def test_missing_child_has_actionable_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self._root(temp)
            result = run_cli(root / "aoi.py", "blueprobe", "--help")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("blueprobe.py", result.stderr)

    def test_import_aoi_adds_the_sibling_paths_after_what_is_already_first(self):
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "PYTHONSAFEPATH")}
        code = (
            "import sys\n"
            "first = sys.path[0]\n"
            "import aoi, blueprobe; from pythlib import propositions\n"
            "import dragowing; assert callable(dragowing.load_overlap)\n"
            "print(sys.path[0] == first, blueprobe.__file__)\n"
            "print(int(bool(getattr(dragowing, '__path__', None))))\n"
            f"print(int({str(WORKFLOWS_ROOT / 'dragowing')!r} in sys.path))\n"
        )
        run = subprocess.run([sys.executable, "-c", code], cwd=WORKFLOWS_ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        same_first, blueprobe_file = run.stdout.splitlines()[0].split()
        self.assertEqual((same_first, Path(blueprobe_file)), ("True", WORKFLOWS_ROOT / "blueprobe" / "blueprobe.py"))
        self.assertEqual(run.stdout.splitlines()[1:], ["0", "1"])

    def test_caller_pythonpath_beats_the_sibling_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self._root(temp)
            external = Path(temp) / "external"
            external.mkdir()
            (external / "blueprobe.py").write_text("ORIGIN = 'external'\n")
            (root / "blueprobe").mkdir()
            (root / "blueprobe" / "blueprobe.py").write_text("ORIGIN = 'aoi'\n")
            target = root / "queryu" / "queryu.py"
            target.parent.mkdir(parents=True)
            target.write_text("import blueprobe\nprint(blueprobe.ORIGIN)\n")
            work = Path(temp) / "work"
            work.mkdir()
            base = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "PYTHONSAFEPATH")}
            external_env = dict(base, PYTHONPATH=str(external))
            chosen = run_cli(root / "aoi.py", "queryu", cwd=work, env=external_env)
            self.assertEqual(chosen.stdout.strip(), "external", chosen.stderr)
            fallback = run_cli(root / "aoi.py", "queryu", cwd=work, env=base)
            self.assertEqual(fallback.stdout.strip(), "aoi", fallback.stderr)

    def test_isolated_flags_insert_siblings_without_applying_pythonpath(self):
        with tempfile.TemporaryDirectory() as temp:
            root = self._root(temp)
            sentinel = Path(temp) / "caller"
            sentinel.mkdir()
            (sentinel / "sentinel_marker.py").write_text("MARKER = True\n")
            (root / "blueprobe").mkdir()
            (root / "blueprobe" / "blueprobe.py").write_text("ORIGIN = 'aoi'\n")
            target = root / "queryu" / "queryu.py"
            target.parent.mkdir(parents=True)
            target.write_text(
                "import importlib.util, json, os, sys\n"
                "print(json.dumps({"
                "'isolated': int(sys.flags.isolated), 'no_site': int(sys.flags.no_site), "
                "'ignore': int(sys.flags.ignore_environment), 'safe': bool(sys.flags.safe_path), "
                "'path0': sys.path[0], 'path': sys.path, 'AOI_ROOT': os.environ.get('AOI_ROOT'), "
                "'argv': sys.argv[1:], "
                "'sentinel': importlib.util.find_spec('sentinel_marker') is not None, "
                "'blueprobe': importlib.util.find_spec('blueprobe') is not None}))\n"
            )
            work = Path(temp) / "work"
            work.mkdir()
            base = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AOI_ROOT", "AOI_RESEARCH_CYCLE", "PYTHONSAFEPATH")}
            base["PYTHONPATH"] = str(sentinel)
            script_dir = str((root / "queryu").resolve())
            sibling = str((root / "blueprobe").resolve())
            expect = {
                "-I": {"isolated": 1, "no_site": 0, "ignore": 1, "safe": True, "script_dir": False, "sentinel": False},
                "-S": {"isolated": 0, "no_site": 1, "ignore": 0, "safe": False, "script_dir": True, "sentinel": True},
                "-E": {"isolated": 0, "no_site": 0, "ignore": 1, "safe": False, "script_dir": True, "sentinel": False},
                "-P": {"isolated": 0, "no_site": 0, "ignore": 0, "safe": True, "script_dir": False, "sentinel": True},
            }
            for flag, wanted in expect.items():
                with self.subTest(flag=flag):
                    result = run_cli(root / "aoi.py", "queryu", "x", python_options=(flag,), cwd=work, env=base)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    seen = json.loads(result.stdout)
                    self.assertEqual(seen["argv"], ["x"])
                    self.assertEqual(seen["AOI_ROOT"], str(root.resolve()))
                    self.assertEqual(
                        (seen["isolated"], seen["no_site"], seen["ignore"], seen["safe"]),
                        (wanted["isolated"], wanted["no_site"], wanted["ignore"], wanted["safe"]))
                    self.assertEqual(seen["path0"] == script_dir, wanted["script_dir"])
                    self.assertNotEqual(seen["path0"], str(root.resolve()))
                    self.assertNotIn("", seen["path"])
                    self.assertNotIn(str(root.resolve()), seen["path"])
                    self.assertNotIn(str((root / "dragowing").resolve()), seen["path"])
                    self.assertIn(sibling, seen["path"])
                    self.assertEqual(seen["sentinel"], wanted["sentinel"])
                    self.assertTrue(seen["blueprobe"])
                    if wanted["sentinel"]:
                        self.assertLess(seen["path"].index(str(sentinel)), seen["path"].index(sibling))


# ==== pins
# Local rollout contract; adopted vendor locks are deliberately independent.


def _assert_sentinel_gate(job):
    # 🐺 Err-o-RoadRunner watches each lane's one suite run; 🎭 the NagoyAction subtree gates the declared propositions on it.
    deps, facts = ".test-deps/sentinel", "build/sentinel/sentinel-facts.json"
    suite = ("uv run --locked --python 3.15 python scripts/ci_checks.py pytest --lane ${{ matrix.lane }} "
             "--junitxml=build/test-results/pytest-3.15${{ matrix.suffix }}.xml")
    observed = "        if: ${{ !cancelled() && hashFiles('build/sentinel/sentinel-facts.json') != '' }}"
    steps = job.split("\n      - ")
    run = next(i for i, step in enumerate(steps) if "          " + suite in step.splitlines())
    folded = lambda step: " ".join(line.strip() for line in step.split("        run: >-\n", 1)[1].splitlines()
                                   if line.startswith("          "))
    assert folded(steps[run]) == (  # default --exit-mode child: the step's exit code is the suite's
        f"python -S {deps}/erroroadrunner/erroroadrunner.py run --timeout 720 --summary"
        " ${{ matrix.lane == 'main' && '--junit build/test-results/pytest-3.15.xml' || '' }}"
        f" --report-json build/sentinel/sentinel.json --facts-json {facts}"
        ' --require "finishes=timed_out == false" --require "not_hung=hung == false"'
        f' --expect "keeps_talking=longest_silence_seconds < 240" -- {suite}')
    gate, keep, raw = steps[run + 1], steps[run + 2], steps[run + 3]
    assert observed in gate.splitlines() and "continue-on-error" not in gate
    assert folded(gate) == (  # the gate and its judges are this checkout's synced subtrees
        f"python -S nagoyaction/nagoyaction.py role-report {facts} --observation run={facts}"
        ' --scope "${{ github.run_id }}/attempt-${{ github.run_attempt }}/py3.15-${{ matrix.lane }}"'
        f" --onto-source {deps}/onto/onto.py --pyth-source pythdragoras/pythlib/conditions.py"
        " --saka-source sakanalytics/sakalib/metrics.py --report build/sentinel/role-report.json")
    # Not junit-*: the collector's expected reports and artifact pattern stay exact.
    for expected in ("uses: actions/upload-artifact@", observed.strip(), "          name: sentinel-py3.15${{ matrix.suffix }}",
                     "          path: build/sentinel/", "          if-no-files-found: error", "          retention-days: 14"):
        assert expected in keep
    assert raw.startswith("name: Preserve raw JUnit\n")
    providers = {}
    for step in steps[:run]:
        if f"          path: {deps}/" in step:
            providers[step.split("          repository: ", 1)[1].splitlines()[0]] = step
    assert sorted(providers) == ["myon-bioinformatics/Err-o-RoadRunner", "myon-bioinformatics/ONTO"]
    for step in providers.values():  # 🔁 own sources follow main; only the files the two commands load
        for expected in ("          ref: main", "          sparse-checkout: |", "          sparse-checkout-cone-mode: false",
                         "          persist-credentials: false"):
            assert expected in step.splitlines()
        assert "\n        if: " not in step


def test_suite_runs_under_the_sentinel_and_its_propositions_gate_the_job():
    job = _job('test')
    _assert_sentinel_gate(job)
    assert ".test-deps/" in (WORKFLOWS_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "build/" in (WORKFLOWS_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert 'artifact-pattern: "junit-*"' in _job('failure-identity') and "timeout-minutes: 20" in job
    for path in ("nagoyaction/nagoyaction.py", "nagoyaction/nagoyalib/role_tests.py",
                 "pythdragoras/pythlib/conditions.py", "sakanalytics/sakalib/metrics.py"):
        assert (WORKFLOWS_ROOT / path).is_file()
    gate_if = ("      - name: Gate the suite observation on its declared propositions\n"
               "        if: ${{ !cancelled() && hashFiles('build/sentinel/sentinel-facts.json') != '' }}")
    for old, new in (
            (' --require "not_hung=hung == false"', ""),
            ("run --timeout 720 --summary", "run --timeout 720 --summary --exit-mode signal"),
            (gate_if, gate_if + "\n        continue-on-error: true"),
            ("--observation run=build/sentinel/sentinel-facts.json", "--observation run=build/other.json"),
            ("--pyth-source pythdragoras/pythlib/conditions.py", "--pyth-source .test-deps/other/conditions.py"),
            ("name: sentinel-py3.15", "name: junit-py3.15-sentinel"),
            ("--junitxml=build/test-results/pytest-3.15${{ matrix.suffix }}.xml\n",
             "--junitxml=build/test-results/pytest-3.15${{ matrix.suffix }}.xml || true\n"),
            ("repository: myon-bioinformatics/Err-o-RoadRunner\n          ref: main",
             "repository: myon-bioinformatics/Err-o-RoadRunner\n          ref: v1")):
        mutated = job.replace(old, new)
        assert mutated != job, old
        with unittest.TestCase().assertRaises((AssertionError, StopIteration)):
            _assert_sentinel_gate(mutated)


PARENT = "myon-bioinformatics/myon-bioinformatics"
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
PINS_ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".github/workflows").is_dir())


def test_reviewed_integration_checkouts_keep_their_intentional_pin_marker():
    """📌 prevents follow-main from temporarily rewriting reviewed integration fixtures."""
    reviewed = {
        "canonical-package-integration.yml": (
            ".integration/portfolio", ".integration/pswb", ".integration/btk",
        ),
        "ci.yml": (".test-deps/akita-onto", ".test-deps/olnm"),
    }
    for workflow, paths in reviewed.items():
        text = (PINS_ROOT / ".github/workflows" / workflow).read_text(encoding="utf-8")
        for path in paths:
            assert re.search(
                r"^          ref: [0-9a-f]{40} #[^\n]*📌[^\n]*\n"
                r"          path: " + re.escape(path) + r"$",
                text, re.MULTILINE,
            ), (workflow, path)


def test_parent_reusable_workflow_uses_are_one_full_sha():
    """Parent reusable-workflow uses refs are the reviewed 40-character SHA.

    Runtime tool checkouts are resolved separately and are outside this contract.
    """
    at = chr(64)
    pattern = re.compile(
        r"uses:\s*['\"]?"
        + re.escape(PARENT)
        + r"/\.github/workflows/[^\s'\"]+"
        + at
        + r"([^\s'\"]+)"
    )
    pins = []
    for path in sorted((PINS_ROOT / ".github/workflows").glob("*")):
        if path.suffix not in (".yml", ".yaml"):
            continue
        pins.extend(pattern.findall(path.read_text(encoding="utf-8")))
    assert pins, "parent reusable workflow uses must remain observable"
    assert set(pins) == {PARENT_WORKFLOW_PIN}, pins


def _assert_aoi_repair_handoff(collector):
    """Check setup-only and JUnit-producing jobs reach the existing parent."""
    expected = ('changes', 'vendor-dispatch', 'model-integration', 'test',
                'vacuum-real-integration', 'lab-integration', 'actionlint', 'research-digest', 'child-heads')
    assert 'needs: [' + ', '.join(expected) + ']' in collector
    assert "if: ${{ !cancelled() && contains(needs.*.result, 'failure') }}" in collector
    assert re.findall(r'^      producer-failed: (.+)$', collector, re.MULTILINE) == [
        "${{ contains(needs.*.result, 'failure') }}"
    ]
    assert '    permissions:\n      contents: read\n      actions: read\n' in collector
    assert ('uses: myon-bioinformatics/myon-bioinformatics/.github/workflows/'
            'reusable-junit-identity.yml@main') in collector


def test_aoi_repair_handoff_rejects_missing_upstream_job_and_masked_failures():
    workflow = (WORKFLOWS_ROOT / '.github/workflows/ci.yml').read_text()
    collector = workflow.split('  failure-identity:', 1)[1].split('  actionlint:', 1)[0]
    _assert_aoi_repair_handoff(collector)
    names = ('changes', 'vendor-dispatch', 'model-integration', 'test',
             'vacuum-real-integration', 'lab-integration', 'actionlint', 'research-digest', 'child-heads')
    original = 'needs: [' + ', '.join(names) + ']'
    mutated = [collector.replace(original, 'needs: [' +
               ', '.join(name for name in names if name != missing) + ']')
               for missing in names]
    mutated += [
        collector.replace("contains(needs.*.result, 'failure')", "needs.test.result == 'failure'"),
        collector.replace("producer-failed: ${{ contains(needs.*.result, 'failure') }}",
                          "producer-failed: false"),
        collector.replace("producer-failed: ${{ contains(needs.*.result, 'failure') }}", ""),
        collector.replace("contents: read\n      actions: read",
                          "contents: write\n      actions: read"),
    ]
    for broken in mutated:
        assert broken != collector
        with unittest.TestCase().assertRaises(AssertionError):
            _assert_aoi_repair_handoff(broken)



def _assert_c004_junit_handoff(workflow):
    lane = workflow.split('  vacuum-real-integration:', 1)[1].split('  model-integration:', 1)[0]
    collector = workflow.split('  failure-identity:', 1)[1].split('  actionlint:', 1)[0]
    assert "python: ['3.12', '3.15']" in lane
    assert 'fail-fast: false' in lane
    assert "AOI_C004_REAL_INTEGRATION: '1'" in lane
    assert 'uv run --locked --only-group dev' in lane
    assert 'python scripts/ci_checks.py pytest-junit' in lane
    assert '-c pyproject.toml --noconftest tests/test_ssis_vacuum_real_integration.py' in lane
    assert 'tests/test_physics_root_identities_2.py::PhysicsRootIdentities2Tests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_physics_root_identities_3.py::PhysicsRootIdentities3Tests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_wave_interface.py::WaveInterfaceTests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_physics_root_identities_4.py::PhysicsRootIdentities4Tests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_physics_root_identities_5.py::PhysicsRootIdentities5Tests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_entrance_exam_math.py::EntranceExamMathTests::test_ssis_problems_match_known_answers' in lane
    assert 'tests/test_faraday_induction.py::FaradayInductionTests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_symbolic_syntax.py::SymbolicSyntaxTests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_taut_string.py::TautStringTests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_tennis_racket.py::TennisRacketTests::test_ssis_crosscheck_passes' in lane
    assert 'tests/test_einstein_predictions_research.py::EinsteinPredictionsResearchTests::test_einstein_math_against_sibling_ssis' in lane
    assert 'tests/test_einstein_predictions_research.py::EinsteinPredictionsResearchTests::test_near_contour_residue_against_sibling_ssis' in lane
    assert 'tests/test_kelvin_wake.py::KelvinWakeTests::test_local_ssis_crosscheck_when_the_sibling_checkout_is_present' in lane
    assert 'tests/test_canonical_package_integration.py::NumericCacheIntegration' in lane
    assert 'research/residue-theorem/residue_math.py' not in lane
    # A passing rejection test still needs its real child-process diagnostic.
    assert '-o junit_logging=system-err' in lane
    assert '-o junit_log_passing_tests=true' in lane
    assert '--junitxml=build/test-results/c004/c004-${{ matrix.python }}.xml' in lane
    assert 'run: python -S scripts/ci_checks.py verify-c004 --junitxml=build/test-results/c004/c004-${{ matrix.python }}.xml' in lane
    upload = lane.split('      - name: Preserve raw C004 JUnit for failure identity', 1)[1].split('      - name:', 1)[0]
    assert "if: ${{ !cancelled() && steps.c004.outcome != 'skipped' }}" in upload
    assert 'name: junit-c004-py${{ matrix.python }}' in upload
    assert 'path: build/test-results/c004/c004-${{ matrix.python }}.xml' in upload
    assert 'if-no-files-found: error' in upload
    assert 'retention-days: 90' in upload
    assert 'overwrite: true' in upload
    raw = lane.split('      - name: Preserve original C004 receipts and analysis even on test failure', 1)[1]
    assert 'name: c004-evidence-py${{ matrix.python }}-attempt${{ github.run_attempt }}' in raw
    assert 'path: build/test-results/c004/' in raw
    assert 'retention-days: 90' in raw
    assert "needs.vacuum-real-integration.result != 'skipped' && ',\"junit-c004-py3.12/c004-3.12.xml\",\"junit-c004-py3.15/c004-3.15.xml\"' || ''" in collector
    assert 'artifact-pattern: "junit-*"' in collector


def test_c004_real_junit_handoff_keeps_both_matrix_reports_and_failure_evidence():
    workflow = CI.read_text(encoding="utf-8")
    _assert_c004_junit_handoff(workflow)
    for before, after in (
        ("python: ['3.12', '3.15']", "python: ['3.15']"),
        ('ci_checks.py verify-c004', 'ci_checks.py c004-refs'),
        ('tests/test_physics_root_identities_2.py::PhysicsRootIdentities2Tests::test_ssis_crosscheck_passes', ''),
        ('tests/test_physics_root_identities_3.py::PhysicsRootIdentities3Tests::test_ssis_crosscheck_passes', ''),
        ('tests/test_wave_interface.py::WaveInterfaceTests::test_ssis_crosscheck_passes', ''),
        ('tests/test_physics_root_identities_4.py::PhysicsRootIdentities4Tests::test_ssis_crosscheck_passes', ''),
        ('tests/test_physics_root_identities_5.py::PhysicsRootIdentities5Tests::test_ssis_crosscheck_passes', ''),
        ('tests/test_entrance_exam_math.py::EntranceExamMathTests::test_ssis_problems_match_known_answers', ''),
        ('tests/test_faraday_induction.py::FaradayInductionTests::test_ssis_crosscheck_passes', ''),
        ('tests/test_symbolic_syntax.py::SymbolicSyntaxTests::test_ssis_crosscheck_passes', ''),
        ('tests/test_taut_string.py::TautStringTests::test_ssis_crosscheck_passes', ''),
        ('tests/test_tennis_racket.py::TennisRacketTests::test_ssis_crosscheck_passes', ''),
        ('tests/test_einstein_predictions_research.py::EinsteinPredictionsResearchTests::test_einstein_math_against_sibling_ssis', ''),
        ('tests/test_einstein_predictions_research.py::EinsteinPredictionsResearchTests::test_near_contour_residue_against_sibling_ssis', ''),
        ('tests/test_kelvin_wake.py::KelvinWakeTests::test_local_ssis_crosscheck_when_the_sibling_checkout_is_present', ''),
        ('tests/test_canonical_package_integration.py::NumericCacheIntegration', ''),
        ('tests/test_einstein_predictions_research.py::EinsteinPredictionsResearchTests::test_near_contour_residue_against_sibling_ssis', 'tests/test_einstein_predictions_research.py::EinsteinPredictionsResearchTests::test_near_contour_residue_against_sibling_ssis research/residue-theorem/residue_math.py'),
        ("--junitxml=build/test-results/c004/c004-${{ matrix.python }}.xml", ""),
        ("-o junit_logging=system-err", "-o junit_logging=no"),
        ("-o junit_log_passing_tests=true", "-o junit_log_passing_tests=false"),
        ("!cancelled() && steps.c004.outcome != 'skipped'", "success()"),
        ('junit-c004-py3.12/c004-3.12.xml', 'missing-3.12.xml'),
        ('junit-c004-py3.15/c004-3.15.xml', 'missing-3.15.xml'),
        ("needs.vacuum-real-integration.result != 'skipped'", "needs.vacuum-real-integration.result == 'success'"),
        ('c004-evidence-py${{ matrix.python }}-attempt${{ github.run_attempt }}', 'c004-evidence'),
    ):
        broken = workflow.replace(before, after)
        assert broken != workflow
        with unittest.TestCase().assertRaises(AssertionError):
            _assert_c004_junit_handoff(broken)


def test_declarative_primary_ci_keeps_resolver_and_selected_suite_contract(tmp_path):
    import ci_checks

    ghi = repo_checks.github_identity()
    metadata = {"id": 638801160, "full_name": ci_checks.PARENT,
                "visibility": "public", "private": False, "archived": False,
                "default_branch": "main"}
    repo_path = "repos/" + ci_checks.PARENT
    ref_path = repo_path + "/git/ref/heads/main"
    ref = {"ref": "refs/heads/main", "object": {"type": "commit", "sha": SHA}}
    calls = []
    with ghi.request_stub({repo_path: metadata, ref_path: ref}, calls):
        assert ci_checks.resolve_parent(638801160) == SHA
    assert calls == [repo_path, ref_path]
    for changed in ({"id": 1}, {"full_name": "other/repo"}, {"private": True},
                    {"archived": True}, {"visibility": "private"}, {"default_branch": "dev"}):
        with ghi.request_stub({repo_path: {**metadata, **changed}, ref_path: ref}):
            with unittest.TestCase().assertRaises(ghi.Error):
                ci_checks.resolve_parent(638801160)
    for bad in (None, "invalid", "a" * 39):
        with ghi.request_stub({repo_path: metadata,
                               ref_path: {**ref, "object": {"type": "commit", "sha": bad}}}):
            with unittest.TestCase().assertRaises(ghi.Error):
                ci_checks.resolve_parent(638801160)
    workflow = CI.read_text(encoding="utf-8")
    assert "workflow_dispatch" not in workflow
    assert "PARENT_REF:" not in workflow
    assert not re.search(r"^\s+run:\s*\|", workflow, re.MULTILINE)

    retained = ["queryu/tests/test_ask.py", "queryu/tests/test_post.py"]
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\ntestpaths = ' + json.dumps(["tests", *retained]) + '\n', encoding="utf-8")
    (tmp_path / "queryu/tests").mkdir(parents=True)
    for name in retained:
        (tmp_path / name).write_text("", encoding="utf-8")
    assert ci_checks.pytest_targets(tmp_path, "false", '["queryu","queryu"]') == retained
    for value in (None, "[]", '["unknown"]', "invalid", '["--collect-only"]'):
        assert ci_checks.pytest_targets(tmp_path, "false", value) == []
    with patch.object(ci_checks, "ROOT", tmp_path), patch.dict(os.environ, {"RUN_ALL": "false", "SELECTED_SUITES": '["queryu"]'}):
        with patch.object(ci_checks.subprocess, "run", return_value=SimpleNamespace(returncode=7)) as run:
            assert ci_checks.run_pytest(tmp_path / "reports/junit.xml") == 7
            assert run.call_args.args[0][:3] == [sys.executable, "-m", "pytest"]
            assert "-p" in run.call_args.args[0] and "xdist" in run.call_args.args[0]
            assert run.call_args.args[0][-2:] == retained
            assert ci_checks.run_pytest(tmp_path / "reports/junit.xml", "main") == 7
            assert run.call_args.args[0][-2:] == retained
        calls = run.call_count
        try:
            ci_checks.run_pytest(tmp_path / "reports/junit.xml", "heavy")
        except ValueError as exc:
            assert "heavy lane" in str(exc) and run.call_count == calls
        else:
            raise AssertionError("the heavy lane must not run a diff-selected subset")
    # A full run is partitioned: main deselects exactly the modules the heavy lane targets.
    heavy = list(ci_checks.HEAVY_MODULES)
    assert heavy and all((WORKFLOWS_ROOT / path).is_file() for path in heavy)
    for run_all in (None, "true"):
        assert ci_checks.lane_targets(None, run_all, []) == []
        assert ci_checks.lane_targets("heavy", run_all, []) == heavy
        assert ci_checks.lane_targets("main", run_all, []) == [
            argument for path in heavy for argument in ("--deselect", path)]
    # RUN_ALL=false with an unusable selection falls back to the whole suite in main, heavy modules included.
    assert ci_checks.lane_targets("main", "false", []) == []


def test_heavy_junit_preserves_raw_reports_and_rejects_missing_shards(tmp_path):
    import ci_checks

    destination = tmp_path / "pytest-3.15-heavy.xml"
    reports = [destination.with_name(f"{destination.stem}-{Path(module).stem}.xml")
               for module in ci_checks.HEAVY_MODULES]
    assert len(set(reports)) == len(ci_checks.HEAVY_MODULES) == 4
    raw = [f'<testsuites><testsuite name="{i}" tests="1" time="0.123">'
           f'<properties><property name="shard" value="{i}"/></properties>'
           '<testcase name="case" time="0.123"/><system-err>suite diagnostic</system-err>'
           '</testsuite></testsuites>' for i in range(len(reports))]
    outcomes = [(0, None, None), (1, None, None), (1, 2, None), (0, None, 1)]
    for status, missing, malformed in outcomes:
        payload = raw.copy()
        if status:
            payload[0] = payload[0].replace('<testcase name="case" time="0.123"/>',
                                            '<testcase name="case" time="0.123"><failure>failed</failure></testcase>')
        if malformed is not None:
            payload[malformed] = "<testsuites>"
        # Simulate old files at each path; an unproduced shard must not reuse one.
        for report in reports:
            report.write_text("stale", encoding="utf-8")
        calls = []

        def run(item):
            module, output, extra = item
            index = ci_checks.HEAVY_MODULES.index(module)
            calls.append((module, Path(output), extra))
            assert not Path(output).exists()
            if index != missing:
                Path(output).write_text(payload[index], encoding="utf-8")
            return {"module": module, "returncode": status if index == 0 else 0,
                    "junitxml": output}

        def parallel_map(fn, items, *, mode, workers):
            assert mode == "process" and workers == 4
            return [fn(item) for item in items]

        with patch.object(ci_checks.sys, "version_info", (3, 15, 0)), \
                patch.object(ci_checks, "junit_workers", return_value=4), \
                patch.object(ci_checks, "load_parallel", return_value=SimpleNamespace(parallel_map=parallel_map)), \
                patch.object(ci_checks, "_run_heavy_module", side_effect=run):
            if missing is not None:
                with unittest.TestCase().assertRaisesRegex(RuntimeError, reports[missing].name):
                    ci_checks.run_heavy_pytest(destination, ["-x"])
            elif malformed is not None:
                with unittest.TestCase().assertRaises(ET.ParseError):
                    ci_checks.run_heavy_pytest(destination, ["-x"])
            else:
                assert ci_checks.run_heavy_pytest(destination, ["-x"]) == status
        assert calls == list(zip(ci_checks.HEAVY_MODULES, reports, [("-x",)] * len(reports)))
        assert not destination.exists()
        for index, report in enumerate(reports):
            if index == missing:
                assert not report.exists()
            else:
                assert report.read_bytes() == payload[index].encode("utf-8")


def test_child_heads_report_keeps_original_command_status_and_json(tmp_path):
    import ci_checks

    summary = tmp_path / "summary.md"
    for status in (0, 1, 2):
        summary.write_text("existing\n", encoding="utf-8")
        payload = b'{"children": []}\n' if status != 2 else b""
        stdout = io.BytesIO()
        with patch.object(ci_checks, "ROOT", tmp_path), patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary)}):
            with patch.object(ci_checks.sys, "stdout", new=SimpleNamespace(buffer=stdout)):
                with patch.object(ci_checks.subprocess, "run", return_value=SimpleNamespace(returncode=status, stdout=payload)) as run:
                    assert ci_checks.child_heads_report() == status
                    assert run.call_args.args[0] == [sys.executable, "-S", "scripts/check_child_heads.py", "--fail-on-diff"]
        assert (tmp_path / "build-child-heads.json").read_bytes() == payload == stdout.getvalue()
        assert ("## Child heads" in summary.read_text(encoding="utf-8")) == (status == 0)


def test_registry_git_environment_does_not_bootstrap_cli_args():
    import runpy

    with patch.object(aoi_paths, "load_cli_args", wraps=aoi_paths.load_cli_args) as load:
        checks = runpy.run_path(repo_checks.__file__)
        assert checks["_git_env"]()["GIT_TERMINAL_PROMPT"] == "0"
        load.assert_not_called()
        identity = checks["github_identity"]()
        load.assert_called_once_with()
    assert identity is repo_checks.github_identity()


def test_ci_node_floor_delegates_to_the_locked_resolver():
    import ci_checks

    cli = aoi_paths.load_cli_args()
    with patch.object(cli, "resolve_node", return_value="node") as resolve:
        assert ci_checks.main(["node-floor"]) == 0
        resolve.assert_called_once_with("node")
    for version in (b"v25.9.0", b"invalid"):
        outcome = SimpleNamespace(returncode=0, stdout=version, stderr=b"")
        with patch.object(ci_checks.subprocess, "run", return_value=outcome):
            with unittest.TestCase().assertRaises(cli.NodeNotFoundError):
                ci_checks.main(["node-floor"])


def test_ci_checkout_identity_uses_real_git(tmp_path):
    import ci_checks

    repo = tmp_path / "checkout"
    repo.mkdir()
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    git("init", "-q", "--initial-branch=main")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "fixture")
    sha = git("rev-parse", "HEAD")
    git("checkout", "-q", "--detach", sha)
    with patch.dict(os.environ, {"GITHUB_SHA": "0" * 40}):
        ci_checks.verify_checkout(repo, sha)
    for bad in ("invalid", "0" * 40):
        with unittest.TestCase().assertRaises(ValueError):
            ci_checks.verify_checkout(repo, bad)
    # A path with no Git checkout must fail, not inherit CI's GITHUB_SHA.
    outside = tmp_path / "outside"
    outside.mkdir()
    with patch.dict(os.environ, {"GITHUB_SHA": sha, "GIT_CEILING_DIRECTORIES": str(tmp_path)}):
        with unittest.TestCase().assertRaises(repo_checks.github_identity().GitInspectionError):
            ci_checks.verify_checkout(outside, sha)


def test_auxiliary_declarative_ci_preserves_absence_and_research_target_guards():
    import ci_checks

    with patch.object(ci_checks.importlib.util, "find_spec", return_value=None):
        ci_checks.require_absent(["numpy", "polars"])
    with patch.object(ci_checks.importlib.util, "find_spec", return_value=object()):
        with unittest.TestCase().assertRaises(ValueError):
            ci_checks.require_absent(["numpy"])
    for cycle in ("", ".", "..", "../x", "a/b"):
        with unittest.TestCase().assertRaises(ValueError):
            ci_checks.inbox_stage(cycle)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "cycles/c001/outputs").mkdir(parents=True)
        with patch.object(ci_checks, "ROOT", root), patch.object(
                repo_checks.github_identity(), "checkout_sha", return_value="a" * 40):
            with unittest.TestCase().assertRaises(ValueError):  # no results yet: stop, never an empty stage
                ci_checks.inbox_stage("c001")
            (root / "cycles/c001/outputs/sets.jsonl").write_text("{}\n", encoding="utf-8")
            assert ci_checks.inbox_stage("c001") == "a" * 40
        assert (root / ".aoi-results/c001/outputs/sets.jsonl").read_text(encoding="utf-8") == "{}\n"

    for name in ("stdlib-min.yml", "canonical-package-integration.yml", "c001-saved-inputs.yml", "littlebit-holdout-drift.yml", "nano-benchmark.yml", "research-inbox.yml", "shared-tools-lock.yml"):
        workflow = (WORKFLOWS_ROOT / ".github/workflows" / name).read_text()
        assert not re.search(r"^\s+(?:run|check|after):\s*\|", workflow, re.MULTILINE), name


if __name__ == "__main__":
    unittest.main()


def test_statistics_provider_uses_registered_public_api_and_real_source():
    script = (
        "import sys; from pathlib import Path; "
        "sys.path.insert(0, str(Path('scripts').resolve())); "
        "import ci_checks; "
        "module, source = ci_checks.statistics_provider(); "
        "assert module.observed_proportion(1, 2, 3)['rate'] == 0.5; "
        "assert source.is_relative_to(Path('sakanalytics').resolve()); "
        "assert source == Path(module.observed_proportion.__code__.co_filename).resolve()"
    )
    result = subprocess.run([sys.executable, "-S", "-c", script],
                            cwd=WORKFLOWS_ROOT, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    # An already imported module outside the registered subtree must fail.
    foreign = (
        "import sys, types; from pathlib import Path; "
        "sys.path.insert(0, str(Path('scripts').resolve())); "
        "import ci_checks; m = types.ModuleType('sakanalytics'); "
        "m.__file__ = str(Path('scripts/ci_checks.py').resolve()); "
        "sys.modules['sakanalytics'] = m; ci_checks.statistics_provider()"
    )
    rejected = subprocess.run([sys.executable, "-S", "-c", foreign],
                              cwd=WORKFLOWS_ROOT, capture_output=True, text=True, timeout=30)
    assert rejected.returncode != 0
    assert "statistics API is not from the registered subtree" in rejected.stderr


def test_real_model_uses_one_pinned_provider_and_scoped_receipt():
    model = _job('model-integration')
    assert "needs.vendor-dispatch.outputs.model == 'true'" in model
    assert 'ref: ${{ env.AOI_LAB_SHA }}' in model
    assert 'verify-checkout --checkout .test-deps/lab --sha "$AOI_LAB_SHA"' in model
    assert 'python3 scripts/model_integration.py measure' in model
    assert 'path: results/' in model
    from model_integration import model_scope
    workflow = CI.read_text(encoding="utf-8")
    expected = model_scope(workflow)
    assert expected == model_scope(workflow + "\n# unrelated change")
    for needle in ("  AOI_LAB_SHA: ", "model_integration.py measure"):
        assert expected != model_scope(workflow.replace(needle, needle + "changed"))


def test_onnx_observations_require_complete_bidirectional_scores():
    from model_integration import check_scores

    row = dict(id="same", input_tokens=12, score=0.4, p_entail_fwd=0.4, p_entail_bwd=0.7)
    check_scores([row], ["same"])
    for changes in ({"input_tokens": 0}, {"input_tokens": True}, {"score": 0.7},
                    {"p_entail_bwd": float("nan")}, {"p_entail_fwd": -1}, {"id": "wrong"}):
        with unittest.TestCase().assertRaises(ValueError):
            check_scores([{**row, **changes}], ["same"])
    with unittest.TestCase().assertRaises(ValueError):
        check_scores([], ["same"])
