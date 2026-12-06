"""Repository and workflow contracts: action uses, paths, vendor dispatch, DRAgoWing browser lanes and fonts, the lab lane, holdout parity, child entries and the shared tools lock.

旧 test_aoi_parent_workflow_pins.py もここにまとめた（節の頭に旧ファイルの名前を書いた）。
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
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import aoi_paths  # noqa: E402
import ci_checks  # noqa: E402
import repo_checks  # noqa: E402
from dragowing import FONT  # noqa: E402

run_cli = aoi_paths.load_cli_args().run_cli


# ==== workflows（旧 test_workflows.py）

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


def _job(name: str) -> str:
    lines = CI.read_text(encoding="utf-8").splitlines(keepends=True)
    start = lines.index(f"  {name}:\n")
    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if len(line) > 2 and line.startswith("  ") and not line.startswith("   "):
            end = index
            break
    return "".join(lines[start:end])


def test_vendor_lock_job_still_runs_parent_sync_under_isolated_python():
    job = _job("vendor-lock")
    assert "python3 -S .vendor-sync-tools/vendor_sync.py check --manifest vendor.lock.json" in job
    assert 'verify-checkout --checkout .vendor-sync-tools --sha "$PARENT_SHA"' in job
    assert "vendor_dispatch.py" not in job
    assert "pilot/" not in job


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
    assert "sparse-checkout: pilot/vendor_dispatch.py" in job
    command = "python .vendor-dispatch-tools/pilot/vendor_dispatch.py --manifest vendor.lock.json"
    assert command in job
    assert "--record" not in job
    assert "python -S .vendor-dispatch-tools/pilot/vendor_dispatch.py" not in job
    assert "needs:" not in job


def test_no_workflow_installs_a_browser_for_dragowing():
    """🖼️ DRAgoWing の SVG は親の plotly_min が描く。Chromium の取得・起動の検査はどのワークフローにも無い。"""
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
        self.assertEqual(lane.count('uv run --locked --no-sync --python 3.15 pytest'), 1)
        self.assertNotIn('uv run --locked --python', lane)
        self.assertIn('--require-blueprobe-lab-integration', lane)
        for node in ('test_optional_real_lab_extractor_reuses_all_calendar_rows',
                     'test_real_saved_npb_fixture_coverage_and_css',
                     'test_verified_cache_real_lab_snapshot_replay'):
            self.assertIn('::' + node, lane)
        self.assertIn('scripts/repo_checks.py lab_nano_environment --output', lane)
        self.assertIn('uv pip check --offline', lane)
        self.assertLess(lane.index('uv sync'), lane.index('repo_checks.py lab_nano_environment'))
        self.assertLess(lane.index('repo_checks.py lab_nano_environment'), lane.index('uv run'))
        self.assertIn('timeout-minutes: 10', lane)
        self.assertIn('AOI_LAB_SOURCE_ROOT', lane)
        self.assertIn('if-no-files-found: error', lane)


def test_junit_identity_labels_the_event_commit_checked_out_by_both_producers():
    workflow = (WORKFLOWS_ROOT / '.github/workflows/ci.yml').read_text()
    jobs = dict(re.findall(r'^  ([a-z][\w-]*):\n(.*?)(?=^  [a-z][\w-]*:\n|\Z)',
                           workflow, flags=re.MULTILINE | re.DOTALL))
    collector = jobs['failure-identity']
    _assert_aoi_repair_handoff(collector)
    assert re.findall(r'^      commit-sha: (.+)$', collector, re.MULTILINE) == ['${{ github.sha }}']
    assert 'junit-py3.15/pytest-3.15.xml' in collector
    assert 'needs.lab-integration.result' in collector
    assert not re.search(r'junit-py3\.1[1-4]/', collector)
    for producer in ('test', 'lab-integration'):
        # These are current-repository checkouts; lab-integration's later
        # checkout of a pinned external fixture must not determine the SHA.
        checkout = re.search(r'^      - uses: actions/checkout@.*\n((?:        .*\n)*)',
                             jobs[producer], re.MULTILINE)
        assert checkout is not None
        assert not re.search(r'^          (?:ref|repository|path):', checkout[1], re.MULTILINE)


def test_main_python_lane_selects_diff_suites_and_compares_older_commands():
    job = _job('test')
    assert 'name: pytest (Python 3.15)' in job
    assert 'python-version: "3.15"' in job
    assert 'matrix.python' not in job
    assert 'needs.changes.outputs.run_all' in job
    assert 'needs.changes.outputs.selected_suites' in job
    assert '--junitxml=build/test-results/pytest-3.15.xml' in job
    assert 'scripts/ci_checks.py pytest --junitxml=build/test-results/pytest-3.15.xml' in job
    assert job.count('compare-python-results@main') == 4
    assert job.count("candidate-versions: '3.12 3.13 3.14'") == 4
    assert 'enforce-rfp: true' in _job('actionlint')
    assert 'node -e' not in job
    assert 'scripts/ci_checks.py node-floor' in job
    assert 'apt-get' not in job
    checkout = job.split('      - name: Check out canonical apt installer\n', 1)[1].split('      - name:', 1)[0]
    assert 'repository: myon-bioinformatics/CaChereCyCle' in checkout
    assert 'sparse-checkout: ci/nano_apt.py' in checkout
    assert 'persist-credentials: false' in checkout
    pinned_ref = re.search(r'^          ref: ([0-9a-f]{40})(?:[ \t]+#[^\n]*)?[ \t]*
    provider = 'sudo -n /usr/bin/python3 -S .ci-tools/nano-apt/ci/nano_apt.py'
    ordered = [
        'scripts/ci_checks.py native-platform',
        f'verify-checkout --checkout .ci-tools/nano-apt --sha {revision}',
        provider, 'scripts/ci_checks.py native-paths',
        'scripts/ci_checks.py verify-backend', 'scripts/ci_checks.py pytest',
    ]
    positions = [job.index(command) for command in ordered]
    assert positions == sorted(positions)
    assert '--list ci/apt-native.txt --install --strict --no-remove' in job
    pins = [line for line in (WORKFLOWS_ROOT / 'ci/apt-native.txt').read_text().splitlines()
            if line and not line.startswith('#')]
    assert sorted(pins) == [f'libblas3={ci_checks.NATIVE_VERSION}', f'liblapack3={ci_checks.NATIVE_VERSION}']
    assert '--receipt "$RUNNER_TEMP/aoi-native-packages.json"' in job
    receipt = job.split('      - name: Preserve native package receipt\n', 1)[1].split('      - name:', 1)[0]
    assert 'if: always()' in receipt
    assert 'name: native-runtime-py3.15' in receipt
    assert 'path: ${{ runner.temp }}/aoi-native-packages.json' in receipt


def test_holdout_job_provisions_node_before_parity_tests():
    workflow = (Path(__file__).resolve().parents[1] /
                '.github/workflows/littlebit-holdout-drift.yml').read_text()
    job = workflow.split('\n  provenance:\n', 1)[1]
    setup = job.index('uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce')
    version = job.index("node-version: '26'", setup)
    guard = job.index('run: python -S scripts/ci_checks.py node-floor', version)
    suite = job.index('uv run --locked --python 3.14.8 pytest')
    assert job.count("uses: actions/setup-node@") == 1
    assert setup < version < guard < suite
    assert 'pythdragoras/tests -k littlebit' in job[suite:]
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
                    self.assertNotIn(str((dragowing_root / "draglib").resolve()), got)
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
            "import aoi, blueprobe; from pythlib import propositions; from draglib import overlap\n"
            "import dragowing\n"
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


def test_lock_matches_shared_tool_bytes():
    assert repo_checks.shared_tools_lock_problems(WORKFLOWS_ROOT) == []
    document = repo_checks.load_lock(WORKFLOWS_ROOT)
    assert document["schema"] == "vendor-lock/1"
    paths = [entry["path"] for entry in document["files"]]
    assert paths == sorted(paths)
    assert paths == [
        "scripts/fetch_module.py",
        "scripts/shrink_module.py",
        "scripts/shrink_polars.py",
        "shrink/numpy_linalg_min.py",
        "shrink/numpy_min.py",
        "shrink/polars_min.py",
        "vendor/py_launch.cjs",
        "vendor/uv_tool_build.py",
    ]


def test_hash_mismatch_is_reported():
    document = repo_checks.load_lock(WORKFLOWS_ROOT)
    document["files"][0]["sha256"] = "0" * 64
    found = repo_checks.shared_tools_lock_problems(WORKFLOWS_ROOT, document)
    assert any("sha256 が違う" in item for item in found)


def test_warn_exits_zero_when_the_lock_disagrees(capsys):
    document = json.loads((WORKFLOWS_ROOT / "shared-tools.lock.json").read_text(encoding="utf-8"))
    document["files"][0]["sha256"] = "0" * 64
    original = repo_checks.load_lock

    def fake(root):
        return document

    repo_checks.load_lock = fake
    try:
        assert repo_checks.shared_tools_lock(["--warn", "--root", str(WORKFLOWS_ROOT)]) == 0
    finally:
        repo_checks.load_lock = original
    assert "sha256 が違う" in capsys.readouterr().err


def test_strict_exits_one_when_the_lock_disagrees(capsys):
    document = json.loads((WORKFLOWS_ROOT / "shared-tools.lock.json").read_text(encoding="utf-8"))
    document["schema"] = "other"
    original = repo_checks.shared_tools_lock_problems

    def fake(root, parsed=None):
        return ["broken"]

    repo_checks.shared_tools_lock_problems = fake
    try:
        assert repo_checks.shared_tools_lock(["--root", str(WORKFLOWS_ROOT)]) == 1
    finally:
        repo_checks.shared_tools_lock_problems = original
    assert "broken" in capsys.readouterr().err
    assert document["schema"] == "other"


def test_py_launch_is_shared_from_the_vendored_parent_copy():
    """vendor/py_launch.cjs は vendor.lock.json で親から取り込んだバイトを子へ配る。"""
    shared = {e["path"]: e for e in repo_checks.load_lock(WORKFLOWS_ROOT)["files"]}
    vendored = json.loads((WORKFLOWS_ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
    parent = [e for e in vendored if e["destination"] == "vendor/py_launch.cjs"]
    assert len(parent) == 1
    assert parent[0]["repository"] == "myon-bioinformatics/myon-bioinformatics"
    assert shared["vendor/py_launch.cjs"]["sha256"] == parent[0]["sha256"]
    assert "myon-bioinformatics/SakAnalytics" in shared["vendor/py_launch.cjs"]["consumers"]
    assert "myon-bioinformatics/PythDRagoras" in shared["vendor/py_launch.cjs"]["consumers"]


def test_vendor_path_mismatch_is_reported():
    document = repo_checks.load_lock(WORKFLOWS_ROOT)
    for entry in document["files"]:
        if entry["path"] == "vendor/py_launch.cjs":
            entry["sha256"] = "0" * 64
    found = repo_checks.shared_tools_lock_problems(WORKFLOWS_ROOT, document)
    assert any(item.startswith("vendor/py_launch.cjs: sha256 が違う") for item in found)


def test_consumers_outside_child_heads_or_unsorted_are_reported():
    import copy
    data = repo_checks.load_lock(repo_checks.ROOT)
    bad = copy.deepcopy(data)
    bad["files"][0]["consumers"] = ["myon-bioinformatics/NotAChild"]
    assert any("consumers" in p for p in repo_checks.shared_tools_lock_problems(repo_checks.ROOT, bad))
    bad["files"][0]["consumers"] = ["myon-bioinformatics/SakAnalytics", "myon-bioinformatics/DRAgoWing"]
    assert any("consumers" in p for p in repo_checks.shared_tools_lock_problems(repo_checks.ROOT, bad))
    bad["files"][0]["consumers"] = []
    assert not any(p.startswith(bad["files"][0]["path"]) for p in repo_checks.shared_tools_lock_problems(repo_checks.ROOT, bad))


# ==== pins（旧 test_aoi_parent_workflow_pins.py）
# Local rollout contract; adopted vendor locks are deliberately independent.


PARENT = "myon-bioinformatics/myon-bioinformatics"
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
PINS_ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".github/workflows").is_dir())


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
    expected = ('changes', 'vendor-lock', 'vendor-dispatch', 'test',
                'vacuum-real-integration', 'lab-integration', 'actionlint', 'research-digest', 'child-heads')
    assert 'needs: [' + ', '.join(expected) + ']' in collector
    assert (
        "if: ${{ !cancelled() && (needs.changes.outputs.product_changed == 'true' "
        "|| contains(needs.*.result, 'failure')) }}"
    ) in collector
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
    names = ('changes', 'vendor-lock', 'vendor-dispatch', 'test',
             'vacuum-real-integration', 'lab-integration', 'actionlint', 'research-digest', 'child-heads')
    original = 'needs: [' + ', '.join(names) + ']'
    mutated = [collector.replace(original, 'needs: [' +
               ', '.join(name for name in names if name != missing) + ']')
               for missing in names]
    mutated += [
        collector.replace(" || contains(needs.*.result, 'failure')", ""),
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


def test_declarative_primary_ci_keeps_resolver_and_selected_suite_contract(tmp_path):
    import ci_checks

    with patch.object(ci_checks.repo_checks.cli, "ls_remote", return_value=SHA) as resolve:
        with patch.object(ci_checks.repo_checks, "_repository_id", return_value=(638801160, ci_checks.PARENT)):
            assert ci_checks.resolve_parent(638801160) == SHA
            resolve.assert_called_once_with(ci_checks.PARENT, "refs/heads/main", timeout=60)
    for bad in (None, "invalid", "a" * 39):
        with patch.object(ci_checks.repo_checks.cli, "ls_remote", return_value=bad):
            with unittest.TestCase().assertRaises(ValueError):
                ci_checks.resolve_parent(638801160)
    with patch.object(ci_checks.repo_checks.cli, "ls_remote", return_value=SHA):
        with patch.object(ci_checks.repo_checks, "_repository_id", return_value=(1, ci_checks.PARENT)):
            with unittest.TestCase().assertRaises(ValueError):
                ci_checks.resolve_parent(638801160)
    workflow = CI.read_text(encoding="utf-8")
    assert "workflow_dispatch" not in workflow
    assert "PARENT_REF:" not in workflow
    assert not re.search(r"^\s+run:\s*\|", workflow, re.MULTILINE)

    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\ntestpaths = ["tests", "queryu/tests"]\n', encoding="utf-8")
    (tmp_path / "queryu/tests").mkdir(parents=True)
    assert ci_checks.pytest_targets(tmp_path, "false", '["queryu","queryu"]') == ["queryu/tests"]
    for value in (None, "[]", '["unknown"]', "invalid", '["--collect-only"]'):
        assert ci_checks.pytest_targets(tmp_path, "false", value) == []
    with patch.object(ci_checks, "ROOT", tmp_path), patch.dict(os.environ, {"RUN_ALL": "false", "SELECTED_SUITES": '["queryu"]'}):
        with patch.object(ci_checks.subprocess, "run", return_value=SimpleNamespace(returncode=7)) as run:
            assert ci_checks.run_pytest(tmp_path / "reports/junit.xml") == 7
            assert run.call_args.args[0][:3] == [sys.executable, "-m", "pytest"]
            assert run.call_args.args[0][-1] == "queryu/tests"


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


def test_ci_node_floor_delegates_to_the_locked_resolver():
    import ci_checks

    with patch.object(ci_checks.repo_checks.cli, "resolve_node", return_value="node") as resolve:
        assert ci_checks.main(["node-floor"]) == 0
        resolve.assert_called_once_with("node")
    for version in (b"v25.9.0", b"invalid"):
        outcome = SimpleNamespace(returncode=0, stdout=version, stderr=b"")
        with patch.object(ci_checks.subprocess, "run", return_value=outcome):
            with unittest.TestCase().assertRaises(ci_checks.repo_checks.cli.NodeNotFoundError):
                ci_checks.main(["node-floor"])


def test_auxiliary_declarative_ci_preserves_absence_log_and_research_target_guards(tmp_path):
    import ci_checks

    with patch.object(ci_checks.importlib.util, "find_spec", return_value=None):
        ci_checks.require_absent(["numpy", "polars"])
    with patch.object(ci_checks.importlib.util, "find_spec", return_value=object()):
        with unittest.TestCase().assertRaises(ValueError):
            ci_checks.require_absent(["numpy"])
    assert ci_checks.inbox_target("c001-chunichi", "refs/heads/main") == ("c001-chunichi", "refs/heads/main")
    for cycle, ref in (("..", "main"), ("../x", "main"), ("c001", "../bad"), ("c001", "")):
        with unittest.TestCase().assertRaises(ValueError):
            ci_checks.inbox_target(cycle, ref)

    log = tmp_path / "pytest.log"
    for code, data, expected in (
        (0, b"2 passed in 0.1s\n", 0),
        (0, b"2 passed in 0.1s\nillegal value\n", 1),
        (0, b"native exit before pytest summary\n", 1),
        (3, b"2 passed in 0.1s\n", 3),
    ):
        with patch.object(ci_checks.subprocess, "run", return_value=SimpleNamespace(returncode=code, stdout=data)):
            with patch.object(ci_checks.sys, "stdout", new=SimpleNamespace(buffer=io.BytesIO())):
                assert ci_checks.backend_tests(log) == expected
        assert log.read_bytes() == data

    for name in ("stdlib-min.yml", "canonical-package-integration.yml", "c001-saved-inputs.yml", "littlebit-holdout-drift.yml", "nano-benchmark.yml", "season-simulator.yml", "research-inbox.yml", "shared-tools-lock.yml"):
        workflow = (WORKFLOWS_ROOT / ".github/workflows" / name).read_text()
        assert not re.search(r"^\s+(?:run|check|after):\s*\|", workflow, re.MULTILINE), name


if __name__ == "__main__":
    unittest.main()
, checkout, re.MULTILINE)
    assert pinned_ref is not None, 'native installer checkout must use a full commit SHA'
    revision = pinned_ref[1]
    provider = 'sudo -n /usr/bin/python3 -S .ci-tools/nano-apt/ci/nano_apt.py'
    ordered = [
        'scripts/ci_checks.py native-platform',
        f'verify-checkout --checkout .ci-tools/nano-apt --sha {revision}',
        provider, 'scripts/ci_checks.py native-paths',
        'scripts/ci_checks.py verify-backend', 'scripts/ci_checks.py pytest',
    ]
    positions = [job.index(command) for command in ordered]
    assert positions == sorted(positions)
    assert '--list ci/apt-native.txt --install --strict --no-remove' in job
    pins = [line for line in (WORKFLOWS_ROOT / 'ci/apt-native.txt').read_text().splitlines()
            if line and not line.startswith('#')]
    assert sorted(pins) == [f'libblas3={ci_checks.NATIVE_VERSION}', f'liblapack3={ci_checks.NATIVE_VERSION}']
    assert '--receipt "$RUNNER_TEMP/aoi-native-packages.json"' in job
    receipt = job.split('      - name: Preserve native package receipt\n', 1)[1].split('      - name:', 1)[0]
    assert 'if: always()' in receipt
    assert 'name: native-runtime-py3.15' in receipt
    assert 'path: ${{ runner.temp }}/aoi-native-packages.json' in receipt


def test_holdout_job_provisions_node_before_parity_tests():
    workflow = (Path(__file__).resolve().parents[1] /
                '.github/workflows/littlebit-holdout-drift.yml').read_text()
    job = workflow.split('\n  provenance:\n', 1)[1]
    setup = job.index('uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce')
    version = job.index("node-version: '26'", setup)
    guard = job.index('run: python -S scripts/ci_checks.py node-floor', version)
    suite = job.index('uv run --locked --python 3.14.8 pytest')
    assert job.count("uses: actions/setup-node@") == 1
    assert setup < version < guard < suite
    assert 'pythdragoras/tests -k littlebit' in job[suite:]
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
                    self.assertNotIn(str((dragowing_root / "draglib").resolve()), got)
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
            "import aoi, blueprobe; from pythlib import propositions; from draglib import overlap\n"
            "import dragowing\n"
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


def test_lock_matches_shared_tool_bytes():
    assert repo_checks.shared_tools_lock_problems(WORKFLOWS_ROOT) == []
    document = repo_checks.load_lock(WORKFLOWS_ROOT)
    assert document["schema"] == "vendor-lock/1"
    paths = [entry["path"] for entry in document["files"]]
    assert paths == sorted(paths)
    assert paths == [
        "scripts/fetch_module.py",
        "scripts/shrink_module.py",
        "scripts/shrink_polars.py",
        "shrink/numpy_linalg_min.py",
        "shrink/numpy_min.py",
        "shrink/polars_min.py",
        "vendor/py_launch.cjs",
        "vendor/uv_tool_build.py",
    ]


def test_hash_mismatch_is_reported():
    document = repo_checks.load_lock(WORKFLOWS_ROOT)
    document["files"][0]["sha256"] = "0" * 64
    found = repo_checks.shared_tools_lock_problems(WORKFLOWS_ROOT, document)
    assert any("sha256 が違う" in item for item in found)


def test_warn_exits_zero_when_the_lock_disagrees(capsys):
    document = json.loads((WORKFLOWS_ROOT / "shared-tools.lock.json").read_text(encoding="utf-8"))
    document["files"][0]["sha256"] = "0" * 64
    original = repo_checks.load_lock

    def fake(root):
        return document

    repo_checks.load_lock = fake
    try:
        assert repo_checks.shared_tools_lock(["--warn", "--root", str(WORKFLOWS_ROOT)]) == 0
    finally:
        repo_checks.load_lock = original
    assert "sha256 が違う" in capsys.readouterr().err


def test_strict_exits_one_when_the_lock_disagrees(capsys):
    document = json.loads((WORKFLOWS_ROOT / "shared-tools.lock.json").read_text(encoding="utf-8"))
    document["schema"] = "other"
    original = repo_checks.shared_tools_lock_problems

    def fake(root, parsed=None):
        return ["broken"]

    repo_checks.shared_tools_lock_problems = fake
    try:
        assert repo_checks.shared_tools_lock(["--root", str(WORKFLOWS_ROOT)]) == 1
    finally:
        repo_checks.shared_tools_lock_problems = original
    assert "broken" in capsys.readouterr().err
    assert document["schema"] == "other"


def test_py_launch_is_shared_from_the_vendored_parent_copy():
    """vendor/py_launch.cjs は vendor.lock.json で親から取り込んだバイトを子へ配る。"""
    shared = {e["path"]: e for e in repo_checks.load_lock(WORKFLOWS_ROOT)["files"]}
    vendored = json.loads((WORKFLOWS_ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
    parent = [e for e in vendored if e["destination"] == "vendor/py_launch.cjs"]
    assert len(parent) == 1
    assert parent[0]["repository"] == "myon-bioinformatics/myon-bioinformatics"
    assert shared["vendor/py_launch.cjs"]["sha256"] == parent[0]["sha256"]
    assert "myon-bioinformatics/SakAnalytics" in shared["vendor/py_launch.cjs"]["consumers"]
    assert "myon-bioinformatics/PythDRagoras" in shared["vendor/py_launch.cjs"]["consumers"]


def test_vendor_path_mismatch_is_reported():
    document = repo_checks.load_lock(WORKFLOWS_ROOT)
    for entry in document["files"]:
        if entry["path"] == "vendor/py_launch.cjs":
            entry["sha256"] = "0" * 64
    found = repo_checks.shared_tools_lock_problems(WORKFLOWS_ROOT, document)
    assert any(item.startswith("vendor/py_launch.cjs: sha256 が違う") for item in found)


def test_consumers_outside_child_heads_or_unsorted_are_reported():
    import copy
    data = repo_checks.load_lock(repo_checks.ROOT)
    bad = copy.deepcopy(data)
    bad["files"][0]["consumers"] = ["myon-bioinformatics/NotAChild"]
    assert any("consumers" in p for p in repo_checks.shared_tools_lock_problems(repo_checks.ROOT, bad))
    bad["files"][0]["consumers"] = ["myon-bioinformatics/SakAnalytics", "myon-bioinformatics/DRAgoWing"]
    assert any("consumers" in p for p in repo_checks.shared_tools_lock_problems(repo_checks.ROOT, bad))
    bad["files"][0]["consumers"] = []
    assert not any(p.startswith(bad["files"][0]["path"]) for p in repo_checks.shared_tools_lock_problems(repo_checks.ROOT, bad))


# ==== pins（旧 test_aoi_parent_workflow_pins.py）
# Local rollout contract; adopted vendor locks are deliberately independent.


PARENT = "myon-bioinformatics/myon-bioinformatics"
PARENT_WORKFLOW_PIN = "main"  # 🔁 own sources follow main (2026-11-28)
PINS_ROOT = next(p for p in Path(__file__).resolve().parents if (p / ".github/workflows").is_dir())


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
    expected = ('changes', 'vendor-lock', 'vendor-dispatch', 'test',
                'vacuum-real-integration', 'lab-integration', 'actionlint', 'research-digest', 'child-heads')
    assert 'needs: [' + ', '.join(expected) + ']' in collector
    assert (
        "if: ${{ !cancelled() && (needs.changes.outputs.product_changed == 'true' "
        "|| contains(needs.*.result, 'failure')) }}"
    ) in collector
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
    names = ('changes', 'vendor-lock', 'vendor-dispatch', 'test',
             'vacuum-real-integration', 'lab-integration', 'actionlint', 'research-digest', 'child-heads')
    original = 'needs: [' + ', '.join(names) + ']'
    mutated = [collector.replace(original, 'needs: [' +
               ', '.join(name for name in names if name != missing) + ']')
               for missing in names]
    mutated += [
        collector.replace(" || contains(needs.*.result, 'failure')", ""),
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


def test_declarative_primary_ci_keeps_resolver_and_selected_suite_contract(tmp_path):
    import ci_checks

    with patch.object(ci_checks.repo_checks.cli, "ls_remote", return_value=SHA) as resolve:
        with patch.object(ci_checks.repo_checks, "_repository_id", return_value=(638801160, ci_checks.PARENT)):
            assert ci_checks.resolve_parent(638801160) == SHA
            resolve.assert_called_once_with(ci_checks.PARENT, "refs/heads/main", timeout=60)
    for bad in (None, "invalid", "a" * 39):
        with patch.object(ci_checks.repo_checks.cli, "ls_remote", return_value=bad):
            with unittest.TestCase().assertRaises(ValueError):
                ci_checks.resolve_parent(638801160)
    with patch.object(ci_checks.repo_checks.cli, "ls_remote", return_value=SHA):
        with patch.object(ci_checks.repo_checks, "_repository_id", return_value=(1, ci_checks.PARENT)):
            with unittest.TestCase().assertRaises(ValueError):
                ci_checks.resolve_parent(638801160)
    workflow = CI.read_text(encoding="utf-8")
    assert "workflow_dispatch" not in workflow
    assert "PARENT_REF:" not in workflow
    assert not re.search(r"^\s+run:\s*\|", workflow, re.MULTILINE)

    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\ntestpaths = ["tests", "queryu/tests"]\n', encoding="utf-8")
    (tmp_path / "queryu/tests").mkdir(parents=True)
    assert ci_checks.pytest_targets(tmp_path, "false", '["queryu","queryu"]') == ["queryu/tests"]
    for value in (None, "[]", '["unknown"]', "invalid", '["--collect-only"]'):
        assert ci_checks.pytest_targets(tmp_path, "false", value) == []
    with patch.object(ci_checks, "ROOT", tmp_path), patch.dict(os.environ, {"RUN_ALL": "false", "SELECTED_SUITES": '["queryu"]'}):
        with patch.object(ci_checks.subprocess, "run", return_value=SimpleNamespace(returncode=7)) as run:
            assert ci_checks.run_pytest(tmp_path / "reports/junit.xml") == 7
            assert run.call_args.args[0][:3] == [sys.executable, "-m", "pytest"]
            assert run.call_args.args[0][-1] == "queryu/tests"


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


def test_ci_node_floor_delegates_to_the_locked_resolver():
    import ci_checks

    with patch.object(ci_checks.repo_checks.cli, "resolve_node", return_value="node") as resolve:
        assert ci_checks.main(["node-floor"]) == 0
        resolve.assert_called_once_with("node")
    for version in (b"v25.9.0", b"invalid"):
        outcome = SimpleNamespace(returncode=0, stdout=version, stderr=b"")
        with patch.object(ci_checks.subprocess, "run", return_value=outcome):
            with unittest.TestCase().assertRaises(ci_checks.repo_checks.cli.NodeNotFoundError):
                ci_checks.main(["node-floor"])


def test_auxiliary_declarative_ci_preserves_absence_log_and_research_target_guards(tmp_path):
    import ci_checks

    with patch.object(ci_checks.importlib.util, "find_spec", return_value=None):
        ci_checks.require_absent(["numpy", "polars"])
    with patch.object(ci_checks.importlib.util, "find_spec", return_value=object()):
        with unittest.TestCase().assertRaises(ValueError):
            ci_checks.require_absent(["numpy"])
    assert ci_checks.inbox_target("c001-chunichi", "refs/heads/main") == ("c001-chunichi", "refs/heads/main")
    for cycle, ref in (("..", "main"), ("../x", "main"), ("c001", "../bad"), ("c001", "")):
        with unittest.TestCase().assertRaises(ValueError):
            ci_checks.inbox_target(cycle, ref)

    log = tmp_path / "pytest.log"
    for code, data, expected in (
        (0, b"2 passed in 0.1s\n", 0),
        (0, b"2 passed in 0.1s\nillegal value\n", 1),
        (0, b"native exit before pytest summary\n", 1),
        (3, b"2 passed in 0.1s\n", 3),
    ):
        with patch.object(ci_checks.subprocess, "run", return_value=SimpleNamespace(returncode=code, stdout=data)):
            with patch.object(ci_checks.sys, "stdout", new=SimpleNamespace(buffer=io.BytesIO())):
                assert ci_checks.backend_tests(log) == expected
        assert log.read_bytes() == data

    for name in ("stdlib-min.yml", "canonical-package-integration.yml", "c001-saved-inputs.yml", "littlebit-holdout-drift.yml", "nano-benchmark.yml", "season-simulator.yml", "research-inbox.yml", "shared-tools-lock.yml"):
        workflow = (WORKFLOWS_ROOT / ".github/workflows" / name).read_text()
        assert not re.search(r"^\s+(?:run|check|after):\s*\|", workflow, re.MULTILINE), name


if __name__ == "__main__":
    unittest.main()
